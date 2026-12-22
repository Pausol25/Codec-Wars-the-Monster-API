"""Tests for the codec comparison: /video/codec-wars."""
import io
import json
import os
import subprocess

import pytest

from services import codec_wars, ffmpeg
from test_transcode import client, make_clip, new_queue, wait  # noqa: F401

CODECS = ["vp8", "vp9", "h265", "av1"]


@pytest.fixture
def vmaf_worker(request):
    """The FFmpeg container if there is one, or the FFmpeg of this computer."""
    if os.environ.get("RUN_FFMPEG_INTEGRATION"):
        return
    request.getfixturevalue("real_worker")
    if b"libvmaf" not in subprocess.check_output(["ffmpeg", "-v", "error", "-filters"]):
        pytest.skip("this ffmpeg has no libvmaf")


def codec_wars_report(data, **form):
    response = client.post("/video/codec-wars", files={"file": ("clip", data)}, data=form)
    assert response.status_code == 202, response.text
    status = wait(response.json()["id"])
    assert status["status"] == "done", status["error"]
    result = client.get(status["result_url"])
    assert result.headers["content-type"] == "application/json"
    return result.json()


def test_compares_the_four_codecs(vmaf_worker, tmp_path):
    # Longer than what we ask for, 4:4:4 and with an odd size
    data = make_clip(tmp_path / "in.mkv", "-pix_fmt", "yuv444p", size="321x181", rate=25,
                     seconds=2)
    report = codec_wars_report(data, bitrate_kbps=3000, seconds=1, runs=2)
    assert [r["codec"] for r in report["results"]] == CODECS
    assert report["settings"]["runs"] == 2
    assert report["environment"]["cpu"] and report["environment"]["ffmpeg"]
    for result in report["results"]:
        assert result["frames"] == 25
        assert len(result["all_seconds"]) == 2
        assert result["mean_seconds"] == pytest.approx(sum(result["all_seconds"]) / 2, abs=0.01)
        assert result["real_kbps"] == round(result["size_bytes"] * 8 / 1000)


def test_vmaf_compares_the_right_frames(vmaf_worker, tmp_path):
    # With bits to spare every codec must be almost perfect. One frame of offset
    # between the two videos would ruin the score of this fast movement.
    data = make_clip(tmp_path / "in.mp4", "-vf", "scroll=h=0.05,noise=alls=12:allf=t", "-crf", "12",
                     source="testsrc2", size="640x360", rate=30)
    good = codec_wars_report(data, bitrate_kbps=20000, seconds=1)
    bad = codec_wars_report(data, bitrate_kbps=100, seconds=1)
    for high, low in zip(good["results"], bad["results"]):
        assert high["vmaf_mean"] > 93, high
        assert low["vmaf_mean"] < high["vmaf_mean"], low


def test_input_validation(data_dir):
    for form in ({"runs": 0}, {"runs": 6}, {"seconds": 0}, {"seconds": 61}, {"bitrate_kbps": 1}):
        response = client.post("/video/codec-wars", files={"file": b"x"}, data=form)
        assert response.status_code == 422


def test_vmaf_with_missing_frames_is_an_error(tmp_path, monkeypatch):
    job = type("Job", (), {"id": "x", "folder": str(tmp_path)})()
    (tmp_path / "vmaf.json").write_text(json.dumps({"frames": [{}] * 20}))
    monkeypatch.setattr(ffmpeg, "run_job", lambda *args, **kwargs: 0)
    encoder = codec_wars.transcode.ENCODERS["av1"]
    with pytest.raises(ffmpeg.FFmpegError, match="20 frames instead of 30"):
        codec_wars.vmaf(job, encoder, {"width": 64, "height": 64, "fps": 30.0}, 1)


def test_unknown_frame_rate():
    with pytest.raises(ffmpeg.InvalidVideo):
        codec_wars.benchmark(None, 1000, 1, 1, {"fps": None})


def test_cpu_name_without_proc_cpuinfo(monkeypatch):
    def missing(*args, **kwargs):
        raise OSError("no /proc here")
    monkeypatch.setattr(codec_wars, "open", missing, raising=False)
    monkeypatch.setattr(codec_wars.platform, "processor", lambda: "")
    monkeypatch.setattr(codec_wars.platform, "machine", lambda: "test-machine")
    assert codec_wars.cpu_name() == "test-machine"


def test_cpu_name_without_model_name(monkeypatch):
    # ARM processors have no "model name" line in /proc/cpuinfo
    monkeypatch.setattr(codec_wars, "open", lambda *a, **kw: io.StringIO("processor\t: 0\n"),
                        raising=False)
    monkeypatch.setattr(codec_wars.platform, "processor", lambda: "test-cpu")
    assert codec_wars.cpu_name() == "test-cpu"
