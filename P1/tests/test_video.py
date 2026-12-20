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
