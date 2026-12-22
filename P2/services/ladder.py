# ladder.py - encoding ladder: the same video in several resolutions and bitrates,
# so that a player can switch between them (P2 exercise 5).
#
# Why composition and not inheritance: a ladder is not a kind of encoder, it is a
# list of sizes that USES one. So Ladder receives a VideoEncoder and calls
# transcode.encode(), the same function as the converter. If it inherited from H264,
# every codec would need its own ladder class. For another codec, this one only needs
# its encoder (with its fixed_gop). There is no FFmpeg command here, only what it adds:
# the size, the bitrate limits and the keyframes.

import json
import os
from dataclasses import dataclass

from services import ffmpeg, transcode

RESULT_NAME = "ladder.json"
GOP_SECONDS = 2


@dataclass(frozen=True)
class Rung:
    """One step of the ladder. The numbers are for a 16:9 video."""
    long_side: int
    short_side: int
    kbps: int


# Each step needs about half the bitrate of the one above, so there is always a
# clearly lighter option when the network gets worse.
RUNGS = (
    Rung(1920, 1080, 5000),
    Rung(1280, 720, 2800),
    Rung(854, 480, 1400),
    Rung(640, 360, 800),
)


def limited_by_long_side(width, height):
    """True for videos wider than 16:9, like cinema: 1920x800 is "1080p" too."""
    return max(width, height) / min(width, height) > 16 / 9


def choose_rungs(rungs, width, height):
    """The rungs that do not need to enlarge a video of this size."""
    # Long and short side, and not width and height, so vertical videos also work
    if limited_by_long_side(width, height):
        return [rung for rung in rungs if rung.long_side <= max(width, height)]
    return [rung for rung in rungs if rung.short_side <= min(width, height)]


def scale_filter(rung, width, height):
    """Filter that fits the video in the rung and keeps its aspect ratio."""
    # -2: the size that keeps the aspect ratio, rounded to an even number
    if limited_by_long_side(width, height):
        long_side, short_side = rung.long_side, -2
    else:
        long_side, short_side = -2, rung.short_side
    # FFmpeg decides if it is horizontal: a phone video can be stored horizontal
    # with a note that says "rotate me", and FFmpeg rotates it before this filter
    return (f"scale='if(gte(iw,ih),{long_side},{short_side})'"
            f":'if(gte(iw,ih),{short_side},{long_side})':flags=bicubic")


class Ladder:
    def __init__(self, encoder, rungs):
        self.encoder = encoder
        self.rungs = rungs

    def stream_args(self, kbps, fps):
        """Options that make the renditions interchangeable while streaming."""
        # Every rendition has the same frames, so the same fixed GOP in frames puts
        # their keyframes at the same moments
        gop = max(1, round(GOP_SECONDS * fps))
        return [
            "-g", str(gop), "-keyint_min", str(gop), *self.encoder.fixed_gop,
            # Without a limit, a difficult scene could need much more than the
            # bitrate the player counts on
            "-maxrate", f"{kbps * 3 // 2}k", "-bufsize", f"{kbps * 2}k",
        ]

    def generate(self, job, info):
        """Encode every rendition of the input of `job`. Returns the list of them."""
        if not info["fps"]:
            raise ffmpeg.InvalidVideo("Unknown frame rate")
        width, height = info["width"], info["height"]
        steps = [(f"{rung.short_side}p", scale_filter(rung, width, height), rung.kbps)
                 for rung in choose_rungs(self.rungs, width, height)]
        if not steps:
            # Smaller than the last rung: one rendition with the original size
            steps = [(f"{min(width, height)}p", transcode.EVEN_SIZE, self.rungs[-1].kbps)]

        renditions = []
        for number, (name, size_filter, kbps) in enumerate(steps, 1):
            output = f"{name}.{self.encoder.container}"
            transcode.encode(
                job, self.encoder, kbps, float(info["duration"] or 0),
                size_filter=size_filter, extra=self.stream_args(kbps, info["fps"]),
                output=output, label=f"{name} ({number}/{len(steps)}): ")
            result = ffmpeg.video_info(None, transcode.shared_path(job.id, output))
            renditions.append({
                "name": name,
                "width": result["width"],
                "height": result["height"],
                "target_kbps": kbps,
                # Unknown in WebM, which does not store the bitrate of each stream
                "real_kbps": round(int(result["bitrate"]) / 1000) if result["bitrate"] else None,
                "size_bytes": os.path.getsize(os.path.join(job.folder, output)),
                "file": output,
            })
        return renditions


# H.264 because every browser, phone and TV can play it
DEFAULT_LADDER = Ladder(transcode.H264(), RUNGS)


def ladder_report(job, info):
    """Encode the renditions and describe them."""
    renditions = DEFAULT_LADDER.generate(job, info)
    return {"codec": DEFAULT_LADDER.encoder.codec, "gop_seconds": GOP_SECONDS,
            "renditions": renditions}


def save_report(job, report):
    with open(os.path.join(job.folder, RESULT_NAME), "w") as f:
        json.dump(report, f, indent=2)
    return RESULT_NAME


def create_ladder(job, info):
    """Task for the job queue: writes the list of renditions to ladder.json."""
    return save_report(job, ladder_report(job, info))
