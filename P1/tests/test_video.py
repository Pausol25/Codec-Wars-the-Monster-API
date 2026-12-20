import shutil
import subprocess

import pytest
from fastapi.testclient import TestClient

from app import main
from services import ffmpeg

client = TestClient(main.app)


def upload(data):
    return client.post("/video/info", files={"file": ("clip.mp4", data, "video/mp4")})


@pytest.mark.skipif(not shutil.which("ffprobe"), reason="ffprobe unavailable")
def test_video_info(real_worker, tmp_path):
    clip = tmp_path / "clip.mp4"
    subprocess.run([
        "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=size=64x48:rate=25",
        "-t", "1", "-c:v", "mpeg4", str(clip),
    ], check=True)
    response = upload(clip.read_bytes())
    assert response.status_code == 200, response.text
    info = response.json()
    assert info["codec"] == "mpeg4"
    assert info["profile"]
    assert (info["width"], info["height"]) == (64, 48)
    assert info["pixel_format"] == "yuv420p"
    assert info["fps"] == 25
    assert info["duration"] == pytest.approx(1)
    assert info["bitrate"] > 0
    assert upload(b"invalid video").status_code == 400


def test_upload_validation(monkeypatch):
    monkeypatch.setattr(main, "MAX_UPLOAD_BYTES", 4)
    assert client.post("/video/info").status_code == 422
    assert upload(b"").status_code == 400
    assert upload(b"12345").status_code == 413


@pytest.mark.parametrize("report, status", [
    (b'{"streams":[]}', 400),
    (b'{"streams":[{}],"format":{"format_name":"png_pipe"}}', 400),
    (b'invalid JSON', 502),
])
def test_probe_errors(monkeypatch, report, status):
    monkeypatch.setattr(ffmpeg, "run_job", lambda *args, **kwargs: report)
    assert upload(b"clip").status_code == status


def test_missing_metadata(monkeypatch):
    report = b'{"streams":[{"avg_frame_rate":"0/0"}],"format":{"duration":"2.5"}}'
    monkeypatch.setattr(ffmpeg, "run_job", lambda *args, **kwargs: report)
    info = upload(b"clip").json()
    assert info["duration"] == 2.5
    assert info["fps"] is None
    assert info["bitrate"] is None


def resize(data, **dimensions):
    return client.post("/video/resize", data=dimensions,
                       files={"file": ("clip.mp4", data, "video/mp4")})


@pytest.mark.parametrize("dimensions", [
    {"width": 32}, {"width": 0, "height": 24}, {"width": 32, "height": -1},
    {"width": main.MAX_SIDE + 1, "height": 24}, {"width": 32, "height": "abc"},
])
def test_resize_dimensions(dimensions):
    assert resize(b"clip", **dimensions).status_code == 422


def test_resize_upload_validation(monkeypatch):
    monkeypatch.setattr(main, "MAX_UPLOAD_BYTES", 4)
    assert resize(b"", width=32, height=24).status_code == 400
    assert resize(b"12345", width=32, height=24).status_code == 413


@pytest.mark.skipif(not shutil.which("ffprobe"), reason="ffprobe unavailable")
@pytest.mark.parametrize("width,height", [(32, 24), (45, 31)])
def test_resize_video(real_worker, tmp_path, width, height):
    clip = tmp_path / "source.mp4"
    subprocess.run([
        "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=size=64x48:rate=5",
        "-t", "1", "-c:v", "mpeg4", str(clip),
    ], check=True)
    response = resize(clip.read_bytes(), width=width, height=height)
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "video/mp4"
    assert response.content[4:8] == b"ftyp"
    info = upload(response.content).json()
    assert (info["width"], info["height"]) == (width, height)
    assert info["duration"] == pytest.approx(1)
    assert resize(b"invalid", width=width, height=height).status_code == 400


def chroma(data, **fields):
    return client.post("/video/chroma", data=fields,
                       files={"file": ("clip.mp4", data, "video/mp4")})


def test_chroma_validation(monkeypatch):
    monkeypatch.setattr(main, "MAX_UPLOAD_BYTES", 4)
    assert client.post("/video/chroma", data={"subsampling": "4:2:0"}).status_code == 422
    assert chroma(b"clip").status_code == 422
    assert chroma(b"clip", subsampling="4:1:1").status_code == 422
    assert chroma(b"", subsampling="4:2:0").status_code == 400
    assert chroma(b"12345", subsampling="4:2:0").status_code == 413


@pytest.mark.skipif(not shutil.which("ffprobe"), reason="ffprobe unavailable")
def test_chroma_conversion(real_worker, tmp_path):
    clip = tmp_path / "source.mp4"
    subprocess.run([
        "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=63x47:rate=5",
        "-t", "1", "-c:v", "libx264", "-pix_fmt", "yuv444p", str(clip),
    ], check=True)
    for mode, expected in [("4:4:4", "yuv444p"), ("4:2:2", "yuv422p"), ("4:2:0", "yuv420p")]:
        response = chroma(clip.read_bytes(), subsampling=mode)
        assert response.status_code == 200, response.text
        assert response.headers["content-type"] == "video/mp4"
        assert response.content[4:8] == b"ftyp"
        info = upload(response.content).json()
        assert info["codec"] == "h264"
        assert info["pixel_format"] == expected
        assert (info["width"], info["height"]) == (64, 48)
        assert info["duration"] == pytest.approx(1)
    assert chroma(b"invalid", subsampling="4:2:2").status_code == 400
