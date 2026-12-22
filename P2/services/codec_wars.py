# codec_wars.py - compares the codecs of transcode.py at the same bitrate:
# encoding time, file size and quality (VMAF).

import json
import os
import platform
from statistics import mean, stdev

from services import ffmpeg, transcode

RESULT_NAME = "codec_wars.json"
VMAF_MODEL = "vmaf_v0.6.1"  # trained for 1080p on a TV; built into libvmaf


def cpu_name():
    try:
        with open("/proc/cpuinfo") as f:
            return next(line.split(":", 1)[1].strip() for line in f if "model name" in line)
    except (OSError, StopIteration):  # not Linux, or an ARM processor
        return platform.processor() or platform.machine()


def ffmpeg_version():
    raw = ffmpeg.run_job({}, ["-v", "error", "-show_program_version", "-of", "json",
                              "-o", "version.json"], "version.json", probe=True)
    return json.loads(raw)["program_version"]["version"]


def vmaf(job, encoder, info, seconds, label=""):
    """VMAF of an encoded file against the original: {"mean", "min", "frames"}."""
    # Both videos go through the same filters, so size, frame rate, pixel format and
    # start time match. The frame rate is essential: WebM rounds times to milliseconds
    # and without fps= libvmaf pairs the wrong frames (we saw 60 instead of 99).
    same = (f"scale={info['width']}:{info['height']}:flags=bicubic,{transcode.EVEN_SIZE},"
            f"fps={info['fps']},format=yuv420p,setpts=PTS-STARTPTS")
    log = transcode.shared_path(job.id, "vmaf.json")
    graph = (f"[0:V:0]{same}[encoded];[1:V:0]{same}[original];[encoded][original]"
             f"libvmaf=model=version={VMAF_MODEL}:log_fmt=json:log_path={log}"
             f":n_threads={os.cpu_count()}")
    job.step, job.progress = f"{label}measuring quality", 0.0
    transcode.run_with_progress(job, [
        "-protocol_whitelist", "file", "-i", transcode.shared_path(job.id, encoder.output_name),
        "-t", str(seconds),
        "-protocol_whitelist", "file", "-i", transcode.shared_path(job.id, "input"),
        "-lavfi", graph, "-f", "null", "-",
    ], seconds)
    with open(os.path.join(job.folder, "vmaf.json")) as f:
        report = json.load(f)

    frames, expected = len(report["frames"]), round(seconds * info["fps"])
    if abs(frames - expected) > 1:
        raise ffmpeg.FFmpegError(f"VMAF compared {frames} frames instead of {expected}")
    score = report["pooled_metrics"]["vmaf"]
    return {"mean": round(score["mean"], 2), "min": round(score["min"], 2), "frames": frames}


def benchmark(job, bitrate_kbps, seconds, runs, info):
    """Encode the first `seconds` with every codec, `runs` times, and measure it."""
    if not info["fps"]:
        raise ffmpeg.InvalidVideo("Unknown frame rate")
    if info["duration"]:
        seconds = min(seconds, float(info["duration"]))
    encoders = transcode.ENCODERS.values()
    times = encode_rounds(job, encoders, bitrate_kbps, seconds, runs)
    results = [codec_result(job, encoder, times[encoder.codec], info, seconds)
               for encoder in encoders]

    report = {
        "settings": {
            "target_kbps": bitrate_kbps, "seconds": seconds, "runs": runs,
            "width": info["width"], "height": info["height"], "fps": info["fps"],
            "pixel_format": "yuv420p", "audio": False, "vmaf_model": VMAF_MODEL,
        },
        "original": {key: info[key] for key in ("codec", "bitrate", "pixel_format")},
        "environment": {"cpu": cpu_name(), "threads": os.cpu_count(),
                        "ffmpeg": ffmpeg_version()},
        "results": results,
    }
    with open(os.path.join(job.folder, RESULT_NAME), "w") as f:
        json.dump(report, f, indent=2)
    return RESULT_NAME


def encode_rounds(job, encoders, bitrate_kbps, seconds, runs):
    """Encode `runs` times with every encoder: {codec: [seconds of each run]}."""
    times = {encoder.codec: [] for encoder in encoders}
    # Whole rounds, and not one codec after the other: if the computer slows down
    # for a while, it affects all of them. No audio, so the size is only video.
    for run in range(1, runs + 1):
        for encoder in encoders:
            times[encoder.codec].append(transcode.encode(
                job, encoder, bitrate_kbps, seconds, limit=seconds, audio=False,
                label=f"run {run}/{runs}, {encoder.codec}: "))
    return times


def codec_result(job, encoder, codec_times, info, seconds):
    """Time, size and VMAF of the last file that `encoder` wrote."""
    size = os.path.getsize(os.path.join(job.folder, encoder.output_name))
    quality = vmaf(job, encoder, info, seconds, f"{encoder.codec}: ")
    return {
        "codec": encoder.codec,
        "encoder": encoder.encoder,
        "preset": " ".join(encoder.speed),
        "passes": encoder.passes,
        "mean_seconds": round(mean(codec_times), 2),
        "stdev_seconds": round(stdev(codec_times), 2) if len(codec_times) > 1 else None,
        "size_bytes": size,
        "real_kbps": round(size * 8 / seconds / 1000),
        "vmaf_mean": quality["mean"],
        "vmaf_min": quality["min"],
        "frames": quality["frames"],
        "all_seconds": codec_times,
    }
