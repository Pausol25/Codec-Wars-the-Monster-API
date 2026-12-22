# ffmpeg.py - everything that runs FFmpeg. The API container has no FFmpeg:
# each run is sent as a job to the FFmpeg container through the shared /data
# volume, and this module waits for the result (see ffmpeg/watcher.py for
# the other side and the folder protocol).

from fractions import Fraction
import io
import json
import os
import shutil
import time
import uuid

import numpy as np
from PIL import Image, ImageDraw

from services import images
from services.metrics import psnr_value

POLL_SECONDS = 0.1


class FFmpegError(Exception):
    """FFmpeg (or the job) failed."""


class FFmpegTimeout(FFmpegError):
    """No result arrived in time (is the FFmpeg container running?)."""


def _data_dir():
    return os.environ.get("DATA_DIR", "/data")


def _default_timeout():
    return float(os.environ.get("FFMPEG_TIMEOUT", "30"))


def run_job(files, args, output, timeout=None, data_dir=None, *, probe=False,
            on_poll=None):
    """Send one ffmpeg run to the FFmpeg container and wait for it.

    files:  {file name: bytes} written next to the job (the inputs)
    args:   ffmpeg arguments, using those file names (without "ffmpeg")
    output: name of the file ffmpeg writes; its bytes are returned. None if the
            job writes somewhere else in the shared volume (see transcode.py),
            and then the seconds that ffmpeg was running are returned
    timeout: also sent to the worker, whose own limit is shorter by default
    on_poll: called while waiting, to report the progress of long jobs
    """
    data_dir = data_dir or _data_dir()
    job = {"args": args, "probe": probe}
    if timeout is None:
        timeout = _default_timeout()
    else:
        job["timeout"] = timeout
    job_id = uuid.uuid4().hex
    _publish(data_dir, job_id, files, job)
    done = _wait(data_dir, job_id, timeout, on_poll)
    try:
        return _read_result(done, output, probe)
    finally:
        shutil.rmtree(done, ignore_errors=True)


def _publish(data_dir, job_id, files, job):
    # Prepare the job in tmp/, where the watcher does not look, and publish it in one
    # atomic step, so it is never seen half-written
    tmp = os.path.join(data_dir, "tmp", job_id)
    ready = os.path.join(data_dir, "jobs", job_id)
    os.makedirs(tmp)
    for name, content in files.items():
        with open(os.path.join(tmp, name), "wb") as f:
            f.write(content)
    with open(os.path.join(tmp, "job.json"), "w") as f:
        json.dump(job, f)
    os.makedirs(os.path.dirname(ready), exist_ok=True)
    os.rename(tmp, ready)


def _wait(data_dir, job_id, timeout, on_poll):
    """Wait until the watcher moves the job to done/, and return that folder."""
    done = os.path.join(data_dir, "done", job_id)
    deadline = time.monotonic() + timeout
    while not os.path.isdir(done):
        if time.monotonic() > deadline:
            _cancel(data_dir, job_id)
            raise FFmpegTimeout(f"No answer from the FFmpeg container after {timeout:g} s")
        if on_poll:
            on_poll()
        time.sleep(POLL_SECONDS)
    return done


def _read_result(done, output, probe):
    try:
        with open(os.path.join(done, "result.json")) as f:
            result = json.load(f)
        _check(result, probe)
        if output is None:
            return result["seconds"]
        with open(os.path.join(done, output), "rb") as f:
            return f.read()
    except OSError as error:
        raise FFmpegError(f"ffmpeg produced no output: {error}") from error


def _check(result, probe):
    if result.get("error"):
        raise FFmpegError(result["error"])
    if result.get("returncode") != 0:
        if probe:
            raise InvalidVideo("Cannot read video file")
        last_line = (result.get("stderr") or "").strip().splitlines()[-1:] or ["unknown error"]
        raise FFmpegError(f"ffmpeg failed: {last_line[0]}")


def _cancel(data_dir, job_id):
    # If the watcher has not taken the job yet, take it back so it never runs.
    # If it is already running, the watcher's cleanup deletes the result later.
    cancelled = os.path.join(data_dir, "tmp", job_id + "-cancelled")
    try:
        os.rename(os.path.join(data_dir, "jobs", job_id), cancelled)
    except OSError:
        return
    shutil.rmtree(cancelled, ignore_errors=True)


# --- the ffmpeg commands --------------------------------------------------
# -frames:v 1 -update 1: write exactly one image to a normal file name
# (otherwise the image2 muxer expects a numbered pattern like out%03d.png).
SINGLE_IMAGE = ["-frames:v", "1", "-update", "1"]


def resize_args(input_name, output_name, width, height):
    # Same scale filter as S1 exercise 4 (bicubic by default), but to an exact size
    return ["-i", input_name, "-vf", f"scale={width}:{height}", *SINGLE_IMAGE, output_name]


def jpeg_args(input_name, output_name, quality, gray=False):
    # -q:v: JPEG quantizer scale, 2 = best quality ... 31 = smallest file (S1 exercise 8)
    gray_filter = ["-vf", "format=gray"] if gray else []
    return ["-i", input_name, *gray_filter, "-q:v", str(quality), *SINGLE_IMAGE, output_name]


# --- what the API calls -----------------------------------------------------
def resize(image, width, height, timeout=None):
    """Pillow image -> PNG bytes resized by FFmpeg."""
    files = {"input.png": images.to_png(image)}
    return run_job(files, resize_args("input.png", "output.png", width, height),
                   "output.png", timeout)


def jpeg_report(image, quality, gray=False, timeout=None):
    """Compress with FFmpeg's JPEG encoder and measure it, like S1 exercise 8:
    real file size in bytes and PSNR of the decoded JPEG vs the original."""
    rgb = images.to_rgb(image)  # transparent pixels -> white, same as the other endpoints
    data = run_job({"input.png": images.to_png(rgb)},
                   jpeg_args("input.png", "output.jpg", quality, gray), "output.jpg", timeout)

    mode = "L" if gray else "RGB"
    original = np.array(rgb.convert(mode))
    decoded = np.array(Image.open(io.BytesIO(data)).convert(mode))
    mse, psnr = psnr_value(original, decoded)

    width, height = rgb.size
    return {
        "width": width,
        "height": height,
        "quality": quality,
        "gray": gray,
        "file_size_bytes": len(data),
        "mse": float(mse),
        "psnr_db": float(psnr),
    }

def jpeg2000_args(input_name, output_name, quality):
    # JPEG2000 encoder, using the same quality parameter approach.
    return [
        "-i", input_name,
        "-c:v", "jpeg2000",
        "-q:v", str(quality),
        *SINGLE_IMAGE,
        output_name,
    ]

class InvalidVideo(ValueError):
    """The uploaded file cannot be read as video."""


def _is_still_image(format_name):
    # ffprobe opens a PNG or JPEG too: image2 is a picture file, *_pipe a picture read
    # as a stream. Neither is a video for the video endpoints.
    return format_name.startswith("image2") or format_name.endswith("_pipe")


def _probe(files, args, output, path="input"):
    """Run ffprobe on the uploaded `path` and return the file it writes."""
    return run_job(files, ["-v", "error", "-protocol_whitelist", "file", *args,
                           "-o", output, path], output, probe=True)


def _probe_json(files, args, error, path="input"):
    """ffprobe's JSON report as a dict; FFmpegError(error) if it is not JSON."""
    # Outside the try: the InvalidVideo of an unreadable file is a ValueError too
    raw = _probe(files, [*args, "-of", "json"], "probe.json", path)
    try:
        return json.loads(raw)
    except ValueError as exc:
        raise FFmpegError(error) from exc


def video_info(data, path="input"):
    """Describe a video: `data`, or a file that is already at `path` if data is None."""
    files = {} if data is None else {"input": data}
    report = _probe_json(files, [
        "-select_streams", "V:0",
        "-show_entries", "stream=codec_name,profile,width,height,pix_fmt,avg_frame_rate,"
        "bit_rate,duration:format=format_name,duration",
    ], "Invalid ffprobe JSON", path)

    container = report.get("format", {})
    name = container.get("format_name", "")
    if not report.get("streams") or _is_still_image(name):
        raise InvalidVideo("No video stream found")

    stream = report["streams"][0]
    try:
        fps = float(Fraction(stream.get("avg_frame_rate", "0/0")))
    except (ValueError, ZeroDivisionError):
        fps = None
    return {
        "codec": stream.get("codec_name"),
        "profile": stream.get("profile"),
        "width": stream.get("width"),
        "height": stream.get("height"),
        "pixel_format": stream.get("pix_fmt"),
        "bitrate": stream.get("bit_rate"),
        "duration": stream.get("duration", container.get("duration")),
        "fps": fps,
    }


def has_audio(path):
    """True if the file that is already at `path` has an audio stream."""
    report = _probe_json({}, ["-select_streams", "a:0", "-show_entries", "stream=index"],
                         "Invalid ffprobe JSON", path)
    return bool(report.get("streams"))


def resize_video(data, width, height):
    # Reject still images and audio-only uploads before encoding.
    video_info(data)
    # H.264 with 4:2:0 subsampling requires even dimensions.
    pixel_format = "yuv444p" if width % 2 or height % 2 else "yuv420p"
    args = [
        "-protocol_whitelist", "file", "-i", "input",
        "-map", "0:V:0", "-map", "0:a:0?",
        "-vf", f"scale={width}:{height},setsar=1",
        "-c:v", "libx264", "-pix_fmt", pixel_format, "-c:a", "aac",
        "resized.mp4",
    ]
    return run_job({"input": data}, args, "resized.mp4")


def convert_chroma(data, subsampling):
    pixel_format = {"4:4:4": "yuv444p", "4:2:2": "yuv422p", "4:2:0": "yuv420p"}[subsampling]
    video_info(data)
    # Use the same even frame size for every mode, including 4:2:0.
    args = [
        "-protocol_whitelist", "file", "-i", "input",
        "-map", "0:V:0", "-map", "0:a:0?",
        "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2:0:0",
        "-c:v", "libx264", "-preset", "medium", "-crf", "23",
        "-pix_fmt", pixel_format, "-c:a", "aac", "-b:a", "128k",
        "chroma.mp4",
    ]
    return run_job({"input": data}, args, "chroma.mp4")


def _probe_streams(data, entries):
    report = _probe_json({"input": data}, ["-show_entries", entries], "Invalid ffprobe report")
    try:
        streams = report["streams"]
        name = report.get("format", {}).get("format_name", "")
        if not isinstance(streams, list) or any(
            not isinstance(s, dict) or not isinstance(s.get("index"), int) for s in streams
        ):
            raise ValueError("Invalid stream list")
    except (ValueError, KeyError, TypeError) as error:
        raise FFmpegError("Invalid ffprobe report") from error

    return streams, name


def _first_video_stream(streams):
    return next((
        s for s in streams
        if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")
    ), None)


def video_tracks(data):
    streams, name = _probe_streams(
        data, "stream=index,codec_type,codec_name:stream_disposition=attached_pic:format=format_name"
    )
    if _is_still_image(name) or not _first_video_stream(streams):
        raise InvalidVideo("No video stream found")

    tracks = [
        {"index": s["index"], "type": s.get("codec_type", "unknown"), "codec": s.get("codec_name")}
        for s in streams
    ]
    types = [track["type"] for track in tracks]
    return {
        "total_tracks": len(tracks),
        "video_tracks": types.count("video"),
        "audio_tracks": types.count("audio"),
        "subtitle_tracks": types.count("subtitle"),
        "tracks": tracks,
    }


def multitrack_video(data):
    streams, _ = _probe_streams(
        data, "stream=index,codec_type,duration,bit_rate:stream_disposition=attached_pic"
    )
    video, audio, bitrate = _multitrack_sources(streams)
    rate = _mp3_rate(bitrate)

    audio_map = f"0:{audio['index']}"
    args = [
        "-protocol_whitelist", "file", "-i", "input",
        "-map", f"0:{video['index']}", "-map", audio_map, "-map", audio_map, "-map", audio_map,
        "-map_chapters", "-1", "-t", "20",
        "-vf", "fps=24,pad=ceil(iw/2)*2:ceil(ih/2)*2:0:0",
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-c:a:0", "aac", "-ac:a:0", "1", "-b:a:0", "64k",
        "-c:a:1", "libmp3lame", "-ac:a:1", "2", "-b:a:1", f"{rate}k",
        "-c:a:2", "ac3", "-ac:a:2", "2", "-b:a:2", "192k",
        "-ar:a", "48000", "multitrack.mp4",
    ]
    return run_job({"input": data}, args, "multitrack.mp4")


def _multitrack_sources(streams):
    """The video and audio streams to use, and the audio bitrate in b/s."""
    video = _first_video_stream(streams)
    audio = next((s for s in streams if s["codec_type"] == "audio"), None)
    if not video or not audio:
        raise InvalidVideo("Both video and audio are required")
    try:
        duration = Fraction(video["duration"])
        bitrate = int(audio["bit_rate"])
    except (KeyError, ValueError, TypeError, ZeroDivisionError) as error:
        raise InvalidVideo("Video duration and audio bitrate must be known") from error
    if duration < 20:
        raise InvalidVideo("Video must be at least 20 seconds long")
    return video, audio, bitrate


def _mp3_rate(bitrate):
    """The highest MP3 rate below the original audio bitrate, in kb/s."""
    # MPEG-1 Layer III rates at 48 kHz. Leave room for MP3 frame padding.
    rate = next((k for k in (96, 80, 64, 56, 48, 40, 32) if k * 1010 < bitrate), None)
    if rate is None:
        raise InvalidVideo("Audio bitrate too low for a lower-rate stereo MP3")
    return rate


def motion_vectors(data):
    # codecview silently passes frames through if the decoder exports no vectors.
    frames = _probe({"input": data}, [
        "-flags2", "+export_mvs", "-select_streams", "V:0",
        "-show_entries", "frame_side_data=side_data_type", "-of", "csv=p=0",
    ], "frames.csv")
    if b"Motion vectors" not in frames:
        raise InvalidVideo("No motion vectors available from the video decoder")

    # Draw on the decoded frames before padding or other filters can drop side data.
    args = [
        "-protocol_whitelist", "file", "-flags2", "+export_mvs", "-i", "input",
        "-map", "0:V:0", "-map", "0:a:0?",
        "-vf", "codecview=mv=pf+bf+bb,pad=ceil(iw/2)*2:ceil(ih/2)*2:0:0",
        "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac",
        "motion-vectors.mp4",
    ]
    return run_job({"input": data}, args, "motion-vectors.mp4")


def yuv_histogram(data):
    video_info(data)
    # Keep labels outside the bins, even on workers without drawtext or fonts.
    strip = Image.new("RGB", (64, 720), "#172334")
    draw = ImageDraw.Draw(strip)
    for row, (label, color) in enumerate(zip("YUV", ("white", "#70ceff", "#ff8787"))):
        draw.text((32, row * 240 + 120), label, fill=color, font_size=36, anchor="mm")
    labels = io.BytesIO()
    strip.save(labels, format="PNG")

    graph = (
        "[0:V:0]format=yuv444p,histogram=display_mode=stack:components=7:"
        "levels_mode=logarithmic:level_height=108:scale_height=12,"
        "scale=768:720:flags=neighbor,setsar=1,format=yuv420p,pad=832:720:64:0[plots];"
        "[1:v]format=yuv420p[key];[plots][key]overlay[out]"
    )
    args = [
        "-protocol_whitelist", "file", "-i", "input", "-i", "labels.png",
        "-filter_complex", graph, "-map", "[out]", "-map", "0:a:0?",
        "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac",
        "yuv-histogram.mp4",
    ]
    return run_job({"input": data, "labels.png": labels.getvalue()}, args, "yuv-histogram.mp4")


def video_gop(data):
    frames = [_gop_frame(index, record) for index, record in enumerate(_gop_records(data))]
    counts = {"I": 0, "P": 0, "B": 0}
    for frame in frames:
        counts[frame["type"]] = counts.get(frame["type"], 0) + 1
    return {"total_frames": len(frames), "counts": counts, "frames": frames}


def _gop_records(data):
    """The frame records of ffprobe, after checking the shape of the report."""
    report = _probe_json({"input": data}, [
        "-select_streams", "V:0", "-show_entries", "frame=pict_type,pkt_size:format=format_name",
    ], "Invalid ffprobe frame report")
    try:
        name = report["format"]["format_name"]
        records = report["frames"]
        if not isinstance(name, str) or not isinstance(records, list):
            raise ValueError
    except (ValueError, KeyError, TypeError) as error:
        raise FFmpegError("Invalid ffprobe frame report") from error

    if not records or _is_still_image(name):
        raise InvalidVideo("No decodable video frames found")
    return records


def _gop_frame(index, record):
    if not isinstance(record, dict):
        raise FFmpegError("Invalid ffprobe frame record")
    kind = record.get("pict_type")
    size = record.get("pkt_size")
    if not isinstance(kind, str) or not kind or not str(size).isdecimal() or int(size) < 1:
        raise InvalidVideo("Frame type or encoded packet size unavailable")
    return {"index": index, "type": kind, "size_bytes": int(size)}
