# transcode.py - converts videos to VP8, VP9, H.265 and AV1.
#
# Each codec is a small class that only says what is different about it. The
# FFmpeg command is written once, in convert().
#
# These jobs work on big files, so the video does not travel inside the job as
# in ffmpeg.py. It stays in DATA_DIR/transcodes/<id>/, which both containers
# see, and FFmpeg reads and writes there directly.

import os

from services import ffmpeg

TIMEOUT = 1800      # seconds; AV1 on a slow computer can really need minutes
AUDIO_KBPS = 128
# 4:2:0 needs even dimensions: add one row or column if necessary
EVEN_SIZE = "pad=ceil(iw/2)*2:ceil(ih/2)*2:0:0"


class VideoEncoder:
    """What convert() needs to know about a codec. Subclasses fill it in."""

    codec = ""              # name used in the API
    encoder = ""            # FFmpeg encoder
    container = "mp4"
    audio_encoder = "aac"
    passes = 1
    speed = []              # how much time it spends looking for a better result
    options = []            # any other flag of this encoder
    fixed_gop = []          # turns off the extra keyframes at scene cuts

    @property
    def output_name(self):
        return f"{self.codec}.{self.container}"

    def video_args(self, bitrate_kbps):
        # 8-bit 4:2:0 is the format that every player can decode
        return ["-c:v", self.encoder, "-b:v", f"{bitrate_kbps}k",
                "-pix_fmt", "yuv420p", *self.speed, *self.options]

    def audio_args(self):
        # Stereo: libopus rejects some surround layouts
        return ["-c:a", self.audio_encoder, "-b:a", f"{AUDIO_KBPS}k", "-ac", "2"]


class WebMEncoder(VideoEncoder):
    """Google's codecs: WebM container with Opus audio."""

    container = "webm"
    audio_encoder = "libopus"
    # In one pass libvpx-vp9 ignored the bitrate we asked for (1650 kb/s instead
    # of 1000 with Big Buck Bunny). The first pass studies the video.
    passes = 2


# About -cpu-used and -preset: a higher number is faster but compresses worse.
# The default of libvpx (1) is far too slow for a web service.

class VP8(WebMEncoder):
    codec = "vp8"
    encoder = "libvpx"
    speed = ["-deadline", "good", "-cpu-used", "4"]


class VP9(WebMEncoder):
    codec = "vp9"
    encoder = "libvpx-vp9"
    speed = ["-deadline", "good", "-cpu-used", "4"]
    # Let VP9 use several CPU cores
    options = ["-row-mt", "1", "-tile-columns", "2"]


class H265(VideoEncoder):
    codec = "h265"
    encoder = "libx265"
    speed = ["-preset", "medium"]
    # Apple players only accept H.265 in MP4 with the hvc1 tag
    options = ["-tag:v", "hvc1", "-movflags", "+faststart"]


class AV1(VideoEncoder):
    codec = "av1"
    encoder = "libsvtav1"  # much faster than the reference encoder, libaom
    speed = ["-preset", "8"]
    options = ["-movflags", "+faststart"]


class H264(VideoEncoder):
    codec = "h264"
    encoder = "libx264"
    speed = ["-preset", "medium"]
    options = ["-movflags", "+faststart"]
    fixed_gop = ["-sc_threshold", "0"]


# The codecs of the converter. H.264 is only for the ladder (see ladder.py).
ENCODERS = {encoder.codec: encoder for encoder in (VP8(), VP9(), H265(), AV1())}


def shared_path(job_id, name):
    """Path of a transcode file as seen from the folder where FFmpeg runs."""
    return f"../../transcodes/{job_id}/{name}"


def encoded_seconds(progress_file):
    """Seconds of video already encoded, read from FFmpeg's -progress file."""
    try:
        with open(progress_file, "rb") as f:
            # FFmpeg keeps appending reports: only the end matters
            f.seek(max(0, os.path.getsize(progress_file) - 2000))
            lines = f.read().decode().splitlines()
    except OSError:  # not created yet
        return 0.0
    times = [line.partition("=")[2] for line in lines if line.startswith("out_time_us=")]
    # "N/A" until the first frame comes out of the encoder
    return int(times[-1]) / 1e6 if times and times[-1].isdigit() else 0.0


def run_with_progress(job, args, duration):
    """Run FFmpeg on the files of `job`, updating job.progress (0-100).

    Returns the seconds it took."""
    progress_file = os.path.join(job.folder, "progress.txt")

    def update():
        if duration:
            job.progress = min(99.0, round(100 * encoded_seconds(progress_file) / duration, 1))

    return ffmpeg.run_job({}, ["-progress", shared_path(job.id, "progress.txt"), *args],
                          None, TIMEOUT, on_poll=update)


def encode(job, encoder, bitrate_kbps, duration, *, limit=None, audio=True, label="",
           size_filter=EVEN_SIZE, extra=(), output=None):
    """Encode the input of `job`. Returns the seconds it took.

    limit: encode only the first seconds of the video
    label: text to show before the step, when the job is made of several encodes
    size_filter, extra: change the size, and add options for the video
    output: name of the new file, encoder.output_name by default
    """
    video = [
        *(["-t", str(limit)] if limit else []),
        "-protocol_whitelist", "file", "-i", shared_path(job.id, "input"),
        "-map", "0:V:0", "-vf", size_filter,
        # Some FFmpeg versions repeat frames to fill gaps in the input
        "-fps_mode", "vfr",
        *encoder.video_args(bitrate_kbps), *extra,
    ]
    sound = ["-map", "0:a:0?", *encoder.audio_args()] if audio else []
    seconds = 0
    if encoder.passes == 2:
        log = ["-passlogfile", shared_path(job.id, "passlog")]
        # FFmpeg reports no progress in the first pass, so only the step is shown
        job.step, job.progress = f"{label}analysing", 0.0
        seconds += ffmpeg.run_job({}, [*video, "-pass", "1", *log, "-f", "null", "-"],
                                  None, TIMEOUT)
        video += ["-pass", "2", *log]
    job.step, job.progress = f"{label}encoding", 0.0
    seconds += run_with_progress(
        job, [*video, *sound, shared_path(job.id, output or encoder.output_name)],
        limit or duration)
    return round(seconds, 3)


def convert(job, codec, bitrate_kbps, info):
    """Convert the input of `job` and return the name of the new file."""
    encoder = ENCODERS[codec]
    encode(job, encoder, bitrate_kbps, float(info["duration"] or 0))
    return encoder.output_name
