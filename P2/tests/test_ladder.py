"""Tests for the encoding ladder: /video/ladder."""
import subprocess

import pytest

from services import ffmpeg, ladder, transcode
from test_transcode import (  # noqa: F401
    client, count_frames, make_clip, needs_ffmpeg, new_queue, streams, wait)


def create_ladder(data):
    """Upload the video and return the id of the job and the finished report."""
    response = client.post("/video/ladder", files={"file": ("clip", data)})
    assert response.status_code == 202, response.text
    status = wait(response.json()["id"])
    assert status["status"] == "done", status["error"]
    return status["id"], client.get(status["result_url"]).json()


def download(job_id, rendition, folder):
    response = client.get(f"/jobs/{job_id}/files/{rendition['file']}")
    assert response.headers["content-type"] == "video/mp4"
    assert len(response.content) == rendition["size_bytes"]
    path = folder / rendition["file"]
    path.write_bytes(response.content)
    return path


def keyframes(path):
    """Positions of the keyframes, in frames."""
    flags = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "frame=key_frame",
        "-of", "csv=p=0", str(path)], text=True).split()
    return [i for i, flag in enumerate(flags) if flag.startswith("1")]


@pytest.mark.parametrize("width, height, expected", [
    (1920, 1080, [1080, 720, 480, 360]),
    (3840, 2160, [1080, 720, 480, 360]),
    (1280, 720, [720, 480, 360]),
    (1919, 1079, [720, 480, 360]),
    (854, 480, [480, 360]),
    (640, 360, [360]),
    (320, 240, []),
    (1440, 1080, [1080, 720, 480, 360]),  # 4:3
    (1920, 800, [1080, 720, 480, 360]),   # cinema: limited by its width
    (1080, 1920, [1080, 720, 480, 360]),  # vertical
    (720, 1280, [720, 480, 360]),
])
def test_never_chooses_a_bigger_size(width, height, expected):
    chosen = ladder.choose_rungs(ladder.RUNGS, width, height)
    assert [rung.short_side for rung in chosen] == expected


@needs_ffmpeg
def test_full_ladder(real_worker, tmp_path):
    # Two very different scenes: the cut at 2.5 s must not create a keyframe
    data = make_clip(
        tmp_path / "in.mp4", "-f", "lavfi", "-i", "mandelbrot=size=1920x1080:rate=24",
        "-f", "lavfi", "-i", "sine", "-filter_complex",
        "[0:v]trim=duration=2.5[a];[1:v]trim=duration=2.5,setpts=PTS-STARTPTS[b];"
        "[a][b]concat[v]", "-map", "[v]", "-map", "2:a", "-pix_fmt", "yuv420p",
        "-preset", "ultrafast", source="testsrc2", size="1920x1080", rate=24, seconds=5)
    job_id, report = create_ladder(data)
    renditions = report["renditions"]
    assert report["codec"] == "h264"
    assert [(r["name"], r["width"], r["height"], r["target_kbps"]) for r in renditions] == [
        ("1080p", 1920, 1080, 5000), ("720p", 1280, 720, 2800),
        ("480p", 854, 480, 1400), ("360p", 640, 360, 800)]
    sizes = [r["size_bytes"] for r in renditions]
    assert sizes == sorted(sizes, reverse=True)

    for rendition in renditions:
        path = download(job_id, rendition, tmp_path)
        video, audio = streams(path)["streams"]
        assert (video["codec_name"], audio["codec_name"]) == ("h264", "aac")
        assert (video["width"], video["height"]) == (rendition["width"], rendition["height"])
        assert rendition["real_kbps"] == round(int(video["bit_rate"]) / 1000)
        assert count_frames(path) == 120
        assert keyframes(path) == [0, 48, 96], rendition["name"]  # every 2 s, nothing else


@needs_ffmpeg
def test_720p_input_skips_1080p(real_worker, tmp_path):
    # 29.97 fps: the GOP is 60 frames, not 59.94
    data = make_clip(tmp_path / "in.mp4", "-pix_fmt", "yuv420p", size="1280x720",
                     rate="30000/1001", seconds=3)
    job_id, report = create_ladder(data)
    assert [r["name"] for r in report["renditions"]] == ["720p", "480p", "360p"]
    for rendition in report["renditions"]:
        assert keyframes(download(job_id, rendition, tmp_path)) == [0, 60]


@needs_ffmpeg
@pytest.mark.parametrize("size, expected", [
    ("1024x430", [(854, 358), (640, 268)]),  # cinema
    ("600x480", [(600, 480), (450, 360)]),   # 5:4
    ("321x241", [(322, 242)]),               # smaller than 360p: keeps its size
])
def test_other_shapes_keep_the_aspect_ratio(real_worker, tmp_path, size, expected):
    _, report = create_ladder(make_clip(tmp_path / "in.mkv", size=size))
    assert [(r["width"], r["height"]) for r in report["renditions"]] == expected


@needs_ffmpeg
def test_rotated_phone_video(real_worker, tmp_path):
    # Stored as 854x480 with a rotation note: it must come out vertical
    make_clip(tmp_path / "flat.mp4", "-pix_fmt", "yuv420p", size="854x480")
    subprocess.run(["ffmpeg", "-v", "error", "-display_rotation", "90", "-i",
                    str(tmp_path / "flat.mp4"), "-c", "copy", str(tmp_path / "in.mp4")],
                   check=True)
    _, report = create_ladder((tmp_path / "in.mp4").read_bytes())
    assert [(r["width"], r["height"]) for r in report["renditions"]] == [(480, 854), (360, 640)]


@needs_ffmpeg
def test_only_the_files_of_the_job_can_be_downloaded(real_worker, tmp_path):
    job_id, _ = create_ladder(make_clip(tmp_path / "in.mp4", size="64x64"))
    for name in ("input", "progress.txt", "nope.mp4", "..%2F..%2Fjobs", "..%5Cinput"):
        assert client.get(f"/jobs/{job_id}/files/{name}").status_code == 404, name
    assert client.get("/jobs/nope/files/64p.mp4").status_code == 404


def test_unknown_frame_rate():
    with pytest.raises(ffmpeg.InvalidVideo):
        ladder.DEFAULT_LADDER.generate(None, {"fps": None})


def test_another_codec_only_needs_another_encoder():
    args = ladder.Ladder(transcode.VP9(), ladder.RUNGS).stream_args(800, 25)
    assert args == ["-g", "50", "-keyint_min", "50", "-maxrate", "1200k", "-bufsize", "1600k"]


def test_bad_uploads(data_dir):
    assert client.post("/video/ladder").status_code == 422
    assert client.post("/video/ladder", files={"file": b""}).status_code == 400
