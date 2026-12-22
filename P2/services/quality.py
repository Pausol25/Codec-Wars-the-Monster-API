# quality.py - how similar two videos are: VMAF, PSNR and SSIM in one FFmpeg run.
#
# Codec Wars (codec_wars.py) and POST /video/vmaf both measure with compare(), so the
# libvmaf command is written only once.

import json
import os

from services import ffmpeg, transcode

VMAF_MODEL = "vmaf_v0.6.1"  # trained for 1080p on a TV; built into libvmaf
LOG_NAME = "vmaf.json"      # the libvmaf report, frame by frame
RESULT_NAME = "quality.json"


def compare(job, distorted, reference, size, fps, seconds, label=""):
    """Compare two files of `job` (paths as FFmpeg sees them, see transcode.shared_path).

    Both are brought to `size` (width, height) and `fps`, and only the first `seconds`
    are measured. Returns {"vmaf", "vmaf_min", "psnr", "ssim", "frames"}.
    """
    width, height = size
    # Both videos go through the same filters, so size, frame rate, pixel format and
    # start time match. The frame rate is essential: WebM rounds times to milliseconds
    # and without fps= libvmaf pairs the wrong frames (we saw 60 instead of 99).
    # trim after fps: when frames are missing near the end, fps= fills the gap up to the
    # last timestamp it has seen, after -t (Big Buck Bunny gave 604 frames instead of 602)
    same = (f"scale={width}:{height}:flags=bicubic,{transcode.EVEN_SIZE},"
            f"fps={fps},format=yuv420p,setpts=PTS-STARTPTS,trim=duration={seconds}")
    log = transcode.shared_path(job.id, LOG_NAME)
    # psnr and float_ssim are libvmaf features: one decode gives the three metrics
    graph = (f"[0:V:0]{same}[distorted];[1:V:0]{same}[reference];[distorted][reference]"
             f"libvmaf=model=version={VMAF_MODEL}:feature=name=psnr|name=float_ssim"
             f":log_fmt=json:log_path={log}:n_threads={os.cpu_count()}")
    job.step, job.progress = f"{label}measuring quality", 0.0
    transcode.run_with_progress(job, [
        "-t", str(seconds), "-protocol_whitelist", "file", "-i", distorted,
        "-t", str(seconds), "-protocol_whitelist", "file", "-i", reference,
        "-lavfi", graph, "-f", "null", "-",
    ], seconds)
    with open(os.path.join(job.folder, LOG_NAME)) as f:
        report = json.load(f)

    frames, expected = len(report["frames"]), round(seconds * fps)
    if abs(frames - expected) > 1:
        raise ffmpeg.FFmpegError(f"VMAF compared {frames} frames instead of {expected}")
    pooled = report["pooled_metrics"]
    return {
        "vmaf": round(pooled["vmaf"]["mean"], 2),
        "vmaf_min": round(pooled["vmaf"]["min"], 2),
        # Luma only, like SSIM: the eye sees detail in brightness, not in colour
        "psnr": round(pooled["psnr_y"]["mean"], 2),
        "ssim": round(pooled["float_ssim"]["mean"], 4),
        "frames": frames,
    }


def describe(info):
    return {"width": info["width"], "height": info["height"], "fps": round(info["fps"], 3)}


def measure(job, seconds, reference, distorted):
    """Job of POST /video/vmaf: compare the uploads "distorted" and "reference".

    reference, distorted: video_info() of each upload.
    """
    for name, info in (("reference", reference), ("distorted", distorted)):
        if not info["fps"]:
            raise ffmpeg.InvalidVideo(f"{name}: unknown frame rate")
    # Up to the end of the shorter video. An unknown duration does not limit it.
    lengths = [float(info["duration"]) for info in (reference, distorted) if info["duration"]]
    if seconds:
        lengths.append(seconds)
    if not lengths:
        raise ffmpeg.InvalidVideo("Unknown duration: send `seconds`")
    size = (reference["width"], reference["height"])
    scores = compare(job, transcode.shared_path(job.id, "distorted"),
                     transcode.shared_path(job.id, "reference"),
                     size, reference["fps"], min(lengths))
    result = {
        **scores,
        "reference": describe(reference),
        "distorted": describe(distorted),
        "scaled": (distorted["width"], distorted["height"]) != size,
        "model": VMAF_MODEL,
    }
    with open(os.path.join(job.folder, RESULT_NAME), "w") as f:
        json.dump(result, f, indent=2)
    return RESULT_NAME
