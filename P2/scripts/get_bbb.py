"""Prepare the Big Buck Bunny clips of P2.

media/bbb.mp4      the first 30 s of the film (Codec Wars uses the first 20)
media/bbb_20s.mp4  20 s from 1:00, with more movement (used to try the converter)

The official 1080p30 Big Buck Bunny is a 275 MB zip. Its MP4 index is at the
start of the file, so we only download and inflate the first 48 MB and copy
the clips out of it without re-encoding.

Big Buck Bunny (c) Blender Foundation, CC-BY 3.0, https://peach.blender.org
"""
import struct
import subprocess
import tempfile
import urllib.request
import zlib
from pathlib import Path

URL = ("https://download.blender.org/demo/movies/BBB/"
       "bbb_sunflower_1080p_30fps_normal.mp4.zip")
DOWNLOAD_BYTES = 48 * 2**20
MEDIA = Path(__file__).resolve().parent.parent / "media"
# name: (start, duration). Without re-encoding a clip must start at a keyframe,
# and a few frames can be missing at its end: that is why bbb.mp4 has 10 s extra.
CLIPS = {"bbb.mp4": ("0", "30"), "bbb_20s.mp4": ("60.466667", "20")}


def download_start(target):
    """Write the beginning of the zipped MP4 to the open file `target`."""
    request = urllib.request.Request(URL, headers={"Range": f"bytes=0-{DOWNLOAD_BYTES}"})
    with urllib.request.urlopen(request, timeout=60) as response:
        # Skip the zip local header (30 bytes + name + extra field)
        header = response.read(30)
        response.read(sum(struct.unpack("<HH", header[26:30])))
        inflate = zlib.decompressobj(-zlib.MAX_WBITS)
        while chunk := response.read(2**20):
            target.write(inflate.decompress(chunk))


def main():
    MEDIA.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        partial = Path(folder) / "partial.mp4"
        with partial.open("wb") as target:
            download_start(target)
        for name, (start, duration) in CLIPS.items():
            clip = MEDIA / name
            subprocess.run([
                "ffmpeg", "-v", "error", "-y", "-ss", start, "-i", str(partial), "-t", duration,
                "-map", "0:v:0", "-map", "0:a:0", "-c", "copy", "-movflags", "+faststart",
                str(clip),
            ], check=True)
            print(f"{clip} ({clip.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
