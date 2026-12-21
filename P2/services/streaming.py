# streaming.py - HLS: cuts the renditions of the ladder into small segments, so that
# a player can change from one to another while it plays (P2 exercise 5).
#
# Nothing is encoded again: the ladder already made the renditions interchangeable
# (same keyframes every 2 s), so FFmpeg only copies them into segments (-c copy).
#
# HLS and not DASH: Safari on iPhone plays HLS by itself, and the other browsers
# play it with hls.js. DASH does not work on iPhone.

from services import ffmpeg, ladder, transcode

FOLDER = "hls"
MASTER = "master.m3u8"
# One GOP of the ladder per segment: every segment starts with a keyframe, so the
# player can change quality at any segment, and short ones let it react sooner
SEGMENT_SECONDS = ladder.GOP_SECONDS


def package_hls(job, renditions, duration):
    """Write hls/master.m3u8, and hls/<name>/index.m3u8 with its segments for each rendition."""
    # The renditions come from the same input: all have audio or none has
    audio = ffmpeg.has_audio(transcode.shared_path(job.id, renditions[0]["file"]))
    inputs, maps, variants = [], [], []
    for number, rendition in enumerate(renditions):
        inputs += ["-protocol_whitelist", "file",
                   "-i", transcode.shared_path(job.id, rendition["file"])]
        maps += ["-map", f"{number}:v:0", *(["-map", f"{number}:a:0"] if audio else [])]
        # Each variant has its own video and audio, so one segment is a complete piece
        sound = f"a:{number}," if audio else ""
        variants.append(f"v:{number},{sound}name:{rendition['name']}")

    folder = transcode.shared_path(job.id, FOLDER)
    job.step, job.progress = "packaging HLS", 0.0
    transcode.run_with_progress(job, [
        *inputs, *maps, "-c", "copy",
        "-f", "hls", "-hls_time", str(SEGMENT_SECONDS), "-hls_playlist_type", "vod",
        # Tells the player that every segment starts with a keyframe
        "-hls_flags", "independent_segments",
        "-hls_segment_filename", f"{folder}/%v/segment_%03d.ts",
        "-master_pl_name", MASTER, "-var_stream_map", " ".join(variants),
        f"{folder}/%v/index.m3u8",
    ], duration)


def create_hls_ladder(job, info):
    """Task for the job queue: the ladder of exercise 4, and then its HLS version."""
    report = ladder.ladder_report(job, info)
    package_hls(job, report["renditions"], float(info["duration"] or 0))
    report["hls"] = {"master": f"{FOLDER}/{MASTER}", "segment_seconds": SEGMENT_SECONDS}
    return ladder.save_report(job, report)
