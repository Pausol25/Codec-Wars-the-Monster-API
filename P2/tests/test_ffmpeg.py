"""Tests for services/ffmpeg.py: the API side of the FFmpeg job queue.
`worker`, `failing_worker` and `real_worker` come from conftest.py."""
import io
import os

import pytest
from PIL import Image

from services import ffmpeg


def png(image):
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def leftovers(data_dir):
    # every job folder must be gone once run_job returns
    return {name: os.listdir(data_dir / name) for name in ("tmp", "jobs", "running", "done")
            if os.listdir(data_dir / name)}


class TestArgs:
    def test_resize(self):
        args = ffmpeg.resize_args("in.png", "out.png", 320, 240)
        assert args[:2] == ["-i", "in.png"]
        assert "scale=320:240" in args
        assert args[-1] == "out.png"

    def test_jpeg_color(self):
        args = ffmpeg.jpeg_args("in.png", "out.jpg", 10)
        assert args[args.index("-q:v") + 1] == "10"
        assert "format=gray" not in args and args[-1] == "out.jpg"

    def test_jpeg_gray(self):
        assert "format=gray" in ffmpeg.jpeg_args("in.png", "out.jpg", 10, gray=True)


class TestRunJob:
    def test_returns_the_output_and_cleans_up(self, worker, data_dir):
        data = png(Image.new("RGB", (40, 20), (1, 2, 3)))
        out = ffmpeg.run_job({"input.png": data}, ffmpeg.resize_args("input.png", "output.png", 10, 5),
                             "output.png", timeout=5)
        assert Image.open(io.BytesIO(out)).size == (10, 5)
        assert leftovers(data_dir) == {}

    def test_timeout_when_nobody_answers(self, data_dir):
        # no worker running: the job is never processed
        with pytest.raises(ffmpeg.FFmpegTimeout):
            ffmpeg.run_job({"input.png": b"x"}, ["-i", "input.png", "o.png"], "o.png", timeout=0.3)
        assert leftovers(data_dir) == {}  # the waiting job was taken back

    def test_ffmpeg_failure_raises_with_its_message(self, failing_worker, data_dir):
        with pytest.raises(ffmpeg.FFmpegError, match="Invalid data found"):
            ffmpeg.run_job({"input.png": b"x"}, ["-i", "input.png", "o.png"], "o.png", timeout=5)
        assert leftovers(data_dir) == {}

    def test_missing_output_raises(self, worker, data_dir):
        data = png(Image.new("RGB", (4, 4)))
        with pytest.raises(ffmpeg.FFmpegError, match="no output"):
            ffmpeg.run_job({"input.png": data}, ffmpeg.resize_args("input.png", "output.png", 2, 2),
                           "not-this-name.png", timeout=5)

    def test_timeout_comes_from_env(self, data_dir, monkeypatch):
        monkeypatch.setenv("FFMPEG_TIMEOUT", "0.2")
        with pytest.raises(ffmpeg.FFmpegTimeout, match="0.2 s"):
            ffmpeg.run_job({}, ["-version"], "o.png")

    def test_error_from_the_worker_raises(self, worker, data_dir):
        # the worker rejects arguments that are not strings, without running ffmpeg
        with pytest.raises(ffmpeg.FFmpegError, match="invalid job"):
            ffmpeg.run_job({}, [1], "o.png", timeout=5)
        assert leftovers(data_dir) == {}

    def test_cancel_a_job_the_worker_already_took(self, data_dir):
        # nothing to take back: the worker's cleanup deletes it later
        ffmpeg._cancel(str(data_dir), "taken")
        assert leftovers(data_dir) == {}


class TestResize:
    def test_size(self, worker):
        out = ffmpeg.resize(Image.new("RGBA", (64, 32)), 16, 8, timeout=5)
        assert Image.open(io.BytesIO(out)).size == (16, 8)


class TestJpegReport:
    def test_color(self, worker):
        image = Image.radial_gradient("L").convert("RGB").resize((64, 64))
        report = ffmpeg.jpeg_report(image, 10, timeout=5)
        assert report["width"] == 64 and report["height"] == 64
        assert report["gray"] is False
        assert report["file_size_bytes"] > 0
        assert report["psnr_db"] > 20

    def test_higher_q_is_smaller_and_worse(self, worker):
        image = Image.effect_noise((64, 64), 60).convert("RGB")
        best, worst = ffmpeg.jpeg_report(image, 2, timeout=5), ffmpeg.jpeg_report(image, 31, timeout=5)
        assert worst["file_size_bytes"] < best["file_size_bytes"]
        assert worst["psnr_db"] < best["psnr_db"]

    def test_gray(self, worker):
        image = Image.new("RGB", (16, 16), (200, 30, 30))
        assert ffmpeg.jpeg_report(image, 5, gray=True, timeout=5)["gray"] is True


class TestRealFFmpeg:
    # Run only where ffmpeg is installed (e.g. inside the FFmpeg container)
    def test_resize(self, real_worker):
        out = ffmpeg.resize(Image.new("RGB", (64, 32), (10, 20, 30)), 32, 16, timeout=30)
        assert Image.open(io.BytesIO(out)).size == (32, 16)

    def test_jpeg(self, real_worker):
        report = ffmpeg.jpeg_report(Image.new("RGB", (32, 32), (90, 120, 200)), 2, timeout=30)
        assert report["file_size_bytes"] > 0 and report["psnr_db"] > 30


class TestProbeReports:
    def test_has_audio_with_invalid_json(self, monkeypatch):
        monkeypatch.setattr(ffmpeg, "run_job", lambda *args, **kwargs: b"not json")
        with pytest.raises(ffmpeg.FFmpegError, match="Invalid ffprobe JSON"):
            ffmpeg.has_audio("input")

    @pytest.mark.parametrize("report", [
        b"not json", b'{"frames": []}', b'{"format": {"format_name": 1}, "frames": []}',
        b'{"format": {"format_name": "mp4"}, "frames": {}}',
    ])
    def test_gop_with_invalid_report(self, monkeypatch, report):
        monkeypatch.setattr(ffmpeg, "run_job", lambda *args, **kwargs: report)
        with pytest.raises(ffmpeg.FFmpegError, match="Invalid ffprobe frame report"):
            ffmpeg.video_gop(b"clip")

    def test_gop_with_invalid_frame_record(self, monkeypatch):
        report = b'{"format": {"format_name": "mp4"}, "frames": ["I"]}'
        monkeypatch.setattr(ffmpeg, "run_job", lambda *args, **kwargs: report)
        with pytest.raises(ffmpeg.FFmpegError, match="Invalid ffprobe frame record"):
            ffmpeg.video_gop(b"clip")
