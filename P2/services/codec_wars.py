# codec_wars.py - compares the codecs of transcode.py at the same bitrate:
# encoding time, file size and quality (VMAF).

import json
import os
import platform
from statistics import mean, stdev

from services import ffmpeg, quality, transcode

RESULT_NAME = "codec_wars.json"
VMAF_MODEL = quality.VMAF_MODEL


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
    scores = quality.compare(job, transcode.shared_path(job.id, encoder.output_name),
                             transcode.shared_path(job.id, "input"),
                             (info["width"], info["height"]), info["fps"], seconds, label)
    return {"mean": scores["vmaf"], "min": scores["vmaf_min"], "frames": scores["frames"]}


def benchmark(job, bitrate_kbps, seconds, runs, info):
    """Encode the first `seconds` with every codec, `runs` times, and measure it."""
    if not info["fps"]:
        raise ffmpeg.InvalidVideo("Unknown frame rate")
    if info["duration"]:
        seconds = min(seconds, float(info["duration"]))
    encoders = transcode.ENCODERS.values()
    times = {encoder.codec: [] for encoder in encoders}

    # Whole rounds, and not one codec after the other: if the computer slows down
    # for a while, it affects all of them. No audio, so the size is only video.
    for run in range(1, runs + 1):
        for encoder in encoders:
            times[encoder.codec].append(transcode.encode(
                job, encoder, bitrate_kbps, seconds, limit=seconds, audio=False,
                label=f"run {run}/{runs}, {encoder.codec}: "))

    results = []
    for encoder in encoders:
        codec_times = times[encoder.codec]
        size = os.path.getsize(os.path.join(job.folder, encoder.output_name))
        quality = vmaf(job, encoder, info, seconds, f"{encoder.codec}: ")
        results.append({
            "codec": encoder.codec,
            "encoder": encoder.encoder,
            "preset": " ".join(encoder.speed),
            "passes": encoder.passes,
            "mean_seconds": round(mean(codec_times), 2),
            "stdev_seconds": round(stdev(codec_times), 2) if runs > 1 else None,
            "size_bytes": size,
            "real_kbps": round(size * 8 / seconds / 1000),
            "vmaf_mean": quality["mean"],
            "vmaf_min": quality["min"],
            "frames": quality["frames"],
            "all_seconds": codec_times,
        })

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
