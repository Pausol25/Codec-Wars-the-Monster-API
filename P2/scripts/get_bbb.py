"""Prepare media/bbb_20s.mp4, the clip used in every P2 experiment.

The official 1080p30 Big Buck Bunny is a 275 MB zip. Its MP4 index is at the
start of the file, so we only download and inflate the first 48 MB and copy
20 seconds out of it without re-encoding.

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
# A keyframe, so stream copy starts exactly here. This part has flat sky,
# detailed grass, close-ups and camera cuts; the first 20 s are mostly a title.
START, DURATION = "60.466667", "20"
CLIP = Path(__file__).resolve().parent.parent / "media" / "bbb_20s.mp4"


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
    CLIP.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        partial = Path(folder) / "partial.mp4"
        with partial.open("wb") as target:
            download_start(target)
        subprocess.run([
            "ffmpeg", "-v", "error", "-y", "-ss", START, "-i", str(partial), "-t", DURATION,
            "-map", "0:v:0", "-map", "0:a:0", "-c", "copy", "-movflags", "+faststart", str(CLIP),
        ], check=True)
    print(f"{CLIP} ({CLIP.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
