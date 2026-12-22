"""Tests for POST /video/vmaf and services/quality.py (issue #5)."""
import json
import os
import subprocess

import pytest

from app import main
from services import codec_wars, ffmpeg, jobs, quality, transcode
from test_codec_wars import vmaf_worker  # noqa: F401
from test_transcode import client, convert, make_clip, needs_ffmpeg, new_queue, wait  # noqa: F401


def post(reference, distorted, **form):
    files = {}
    if reference is not None:
        files["reference"] = ("reference", reference)
    if distorted is not None:
        files["distorted"] = ("distorted", distorted)
    return client.post("/video/vmaf", files=files, data=form)


def compare(reference, distorted, **form):
    response = post(reference, distorted, **form)
    assert response.status_code == 202, response.text
    status = wait(response.json()["id"])
    assert status["status"] == "done", status["error"]
    result = client.get(status["result_url"])
    assert result.headers["content-type"] == "application/json"
    return result.json()


def encode(path, source, *args):
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(source), *args, str(path)], check=True)
    return path.read_bytes()


# --- With the real FFmpeg and libvmaf ------------------------------------------

def test_a_video_compared_with_itself(vmaf_worker, tmp_path):
    data = make_clip(tmp_path / "clip.mp4", source="testsrc2", size="640x360", rate=24)
    result = compare(data, data)
    assert result["vmaf"] >= 99
    # Not 99: libvmaf gives the first frame no motion score, so even a copy loses points
    assert result["vmaf_min"] > 95
    assert result["ssim"] >= 0.99
    assert result["psnr"] == 60  # libvmaf's ceiling for identical 8-bit frames
    assert result["frames"] == 24
    assert result["scaled"] is False
    assert result["model"] == "vmaf_v0.6.1"
    assert result["reference"] == result["distorted"] == {"width": 640, "height": 360,
                                                          "fps": 24.0}


def test_a_low_bitrate_scores_clearly_lower(vmaf_worker, tmp_path):
    reference = tmp_path / "reference.mp4"
    data = make_clip(reference, "-crf", "10", source="testsrc2", size="640x360", rate=24)
    low, high = (compare(data, encode(tmp_path / f"{kbps}.mp4", reference, "-c:v", "libx264",
                                      "-b:v", f"{kbps}k"))
                 for kbps in (100, 3000))
    assert high["vmaf"] > 90
    assert low["vmaf"] < high["vmaf"] - 20, (low, high)
    assert low["vmaf_min"] < high["vmaf_min"]
    assert low["psnr"] < high["psnr"] and low["ssim"] < high["ssim"]


def test_a_smaller_and_shorter_rendition_is_scaled(vmaf_worker, tmp_path):
    reference = tmp_path / "reference.mp4"
    data = make_clip(reference, size="1280x720", rate=24, seconds=2)
    small = encode(tmp_path / "small.mp4", reference, "-vf", "scale=640:360", "-t", "1",
                   "-crf", "18")
    result = compare(data, small)
    assert result["scaled"] is True
    assert result["frames"] == 24  # the frames of the shorter video, the distorted one
    assert result["distorted"] == {"width": 640, "height": 360, "fps": 24.0}
    assert result["reference"]["width"] == 1280
    assert result["vmaf"] > 80  # scaled back to 720p it still looks like the original


def test_both_videos_are_compared_at_the_frame_rate_of_the_reference(vmaf_worker, tmp_path):
    reference = make_clip(tmp_path / "24.mp4", source="testsrc2", size="320x180", rate=24)
    faster = make_clip(tmp_path / "30.mp4", source="testsrc2", size="320x180", rate=30)
    result = compare(reference, faster)
    assert result["frames"] == 24
    assert (result["reference"]["fps"], result["distorted"]["fps"]) == (24.0, 30.0)
    # Not 99: each 24 fps frame gets the nearest 30 fps one, up to 1/60 s away. Paired one to
    # one, without fps=, the score was 73.83 (and 30 frames)
    assert result["vmaf"] > 80


def test_seconds_compares_only_the_start(vmaf_worker, tmp_path):
    data = make_clip(tmp_path / "clip.mp4", rate=24, seconds=2)
    assert compare(data, data, seconds=1)["frames"] == 24


def test_missing_frames_do_not_add_frames(vmaf_worker, tmp_path):
    # Frames 20-40 are missing, like at the end of our Big Buck Bunny clip. Cut at 1 s,
    # fps= alone filled the gap up to 1.7 s, more frames than expected, and the job failed.
    data = make_clip(tmp_path / "gap.mp4", "-vf", "select='not(between(n,20,40))'",
                     "-fps_mode", "passthrough", rate=24, seconds=3)
    result = compare(data, data, seconds=1)
    assert result["reference"]["fps"] == 17.0  # the average: 51 frames in 3 s
    assert result["frames"] == 17


# --- Errors ------------------------------------------------------------------------

@needs_ffmpeg
def test_a_file_that_is_not_a_video_says_which_field(real_worker, data_dir, tmp_path):
    video = make_clip(tmp_path / "clip.mp4")
    audio = tmp_path / "audio.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=d=1", str(audio)],
                   check=True)
    for bad in (b"not a video", b"", audio.read_bytes()):
        for field, form in (("reference", (bad, video)), ("distorted", (video, bad))):
            response = post(*form)
            assert response.status_code == 400, response.text
            assert response.json()["detail"].startswith(f"{field}: ")
    assert os.listdir(data_dir / "transcodes") == []  # rejected uploads are deleted


def test_a_missing_field_or_bad_seconds_is_422(data_dir):
    assert post(None, b"x").status_code == 422
    assert post(b"x", None).status_code == 422
    for seconds in (0, 61, "abc"):
        assert post(b"x", b"x", seconds=seconds).status_code == 422
    assert not (data_dir / "transcodes").exists()  # rejected before any job is made


@pytest.mark.parametrize("big", ["reference", "distorted"])
def test_a_file_over_the_limit_gives_the_same_error_as_convert(data_dir, monkeypatch, big):
    monkeypatch.setattr(main, "MAX_TRANSCODE_BYTES", 4)
    # The small file passes the probe without a worker, so only the big one can fail
    monkeypatch.setattr(ffmpeg, "video_info", lambda *args: info())
    files = {"reference": b"1234", "distorted": b"1234", big: b"12345"}
    response = post(files["reference"], files["distorted"])
    expected = convert(b"12345")
    assert expected.status_code == 413
    assert (response.status_code, response.json()) == (413, expected.json())
    assert os.listdir(data_dir / "transcodes") == []


def test_an_unexpected_error_also_deletes_the_uploads(data_dir, monkeypatch):
    def broken(*args):
        raise OSError("disk full")

    monkeypatch.setattr(ffmpeg, "video_info", broken)
    with pytest.raises(OSError):
        post(b"1234", b"1234")
    assert os.listdir(data_dir / "transcodes") == []


# --- Without FFmpeg: the command and the reuse -------------------------------------

def run_compare_without_ffmpeg(monkeypatch, tmp_path, frames=30):
    """Run quality.compare() with a fake worker. Returns the FFmpeg arguments it sent."""
    commands = []

    def fake_run_job(files, args, *rest, **kwargs):
        commands.append(args)
        (tmp_path / quality.LOG_NAME).write_text(json.dumps({
            "frames": [{}] * frames,
            "pooled_metrics": {"vmaf": {"mean": 90.123, "min": 70.456},
                               "psnr_y": {"mean": 40.111}, "float_ssim": {"mean": 0.98765}},
        }))
        return 1.0

    monkeypatch.setattr(ffmpeg, "run_job", fake_run_job)
    return commands


def test_compare_scales_both_videos_to_the_reference(monkeypatch, tmp_path):
    commands = run_compare_without_ffmpeg(monkeypatch, tmp_path)
    job = jobs.Job("abc", str(tmp_path))
    scores = quality.compare(job, "d.mp4", "r.mp4", (1280, 720), 30.0, 1)
    assert scores == {"vmaf": 90.12, "vmaf_min": 70.46, "psnr": 40.11, "ssim": 0.9877,
                      "frames": 30}
    args = commands[0]
    # Both inputs cut at the same length, the distorted one first as libvmaf expects
    assert args[2:12] == ["-t", "1", "-protocol_whitelist", "file", "-i", "d.mp4",
                          "-t", "1", "-protocol_whitelist", "file"]
    assert args[12:14] == ["-i", "r.mp4"]
    graph = args[args.index("-lavfi") + 1]
    same = "scale=1280:720:flags=bicubic,"
    assert graph.count(same) == 2 and graph.count("fps=30.0,") == 2
    assert graph.count("setpts=PTS-STARTPTS,trim=duration=1[") == 2
    assert "model=version=vmaf_v0.6.1:feature=name=psnr|name=float_ssim" in graph


def test_compare_with_missing_frames_is_an_error(monkeypatch, tmp_path):
    run_compare_without_ffmpeg(monkeypatch, tmp_path, frames=20)
    job = jobs.Job("abc", str(tmp_path))
    with pytest.raises(ffmpeg.FFmpegError, match="20 frames instead of 30"):
        quality.compare(job, "d", "r", (64, 64), 30.0, 1)


def test_codec_wars_measures_with_the_same_function(monkeypatch):
    calls = []

    def fake_compare(*args):
        calls.append(args)
        return {"vmaf": 95.0, "vmaf_min": 80.0, "psnr": 40.0, "ssim": 0.9, "frames": 25}

    monkeypatch.setattr(quality, "compare", fake_compare)
    job = jobs.Job("abc", "/nowhere")
    info = {"width": 320, "height": 180, "fps": 25.0}
    result = codec_wars.vmaf(job, transcode.ENCODERS["av1"], info, 1, "av1: ")
    assert result == {"mean": 95.0, "min": 80.0, "frames": 25}
    assert calls == [(job, "../../transcodes/abc/av1.mp4", "../../transcodes/abc/input",
                      (320, 180), 25.0, 1, "av1: ")]
    assert codec_wars.VMAF_MODEL == quality.VMAF_MODEL


def info(width=640, height=360, fps=24.0, duration="2.0"):
    return {"width": width, "height": height, "fps": fps, "duration": duration}


@pytest.mark.parametrize("seconds, reference, distorted, length", [
    (None, info(duration="2.0"), info(duration="1.5"), 1.5),   # the shorter video
    (1, info(duration="2.0"), info(duration="1.5"), 1),        # seconds is shorter
    (None, info(duration=None), info(duration="1.5"), 1.5),    # one duration unknown
])
def test_measure_compares_up_to_the_shorter(monkeypatch, tmp_path, seconds, reference,
                                            distorted, length):
    calls = []
    monkeypatch.setattr(quality, "compare", lambda *args: calls.append(args) or {"vmaf": 1})
    job = jobs.Job("abc", str(tmp_path))
    assert quality.measure(job, seconds, reference, distorted) == quality.RESULT_NAME
    assert calls[0][3:] == ((640, 360), 24.0, length)


def test_measure_rejects_unknown_frame_rate_or_duration(tmp_path):
    job = jobs.Job("abc", str(tmp_path))
    with pytest.raises(ffmpeg.InvalidVideo, match="distorted: unknown frame rate"):
        quality.measure(job, None, info(), info(fps=None))
    with pytest.raises(ffmpeg.InvalidVideo, match="Unknown duration"):
        quality.measure(job, None, info(duration=None), info(duration=None))
