"""Tests for the codec converter: /video/convert and /jobs."""
import json
import os
import shutil
import subprocess
import threading
import time

import pytest
from fastapi.testclient import TestClient

from app import main
from services import ffmpeg, jobs, transcode

client = TestClient(main.app)
needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffprobe"), reason="ffprobe unavailable")


@pytest.fixture(autouse=True)
def new_queue(monkeypatch):
    queue = jobs.JobQueue()
    monkeypatch.setattr(main, "job_queue", queue)
    return queue


def make_clip(path, *extra, source="testsrc", size="161x97", rate=12, seconds=1):
    # testsrc2 is harder to compress, but it silently rounds odd sizes down
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                    f"{source}=size={size}:rate={rate}",
                    *extra, "-t", str(seconds), str(path)], check=True)
    return path.read_bytes()


def convert(data, **form):
    return client.post("/video/convert", files={"file": ("clip", data)},
                       data={"codec": "vp8", **form})


def wait(job_id):
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        report = client.get(f"/jobs/{job_id}").json()
        if report["status"] in ("done", "error"):
            return report
        time.sleep(0.05)
    raise AssertionError("the job did not finish")


def streams(path):
    return json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)]))


def count_frames(path):
    return int(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v", "-count_packets",
        "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", str(path)]).strip(b",\r\n"))


@needs_ffmpeg
@pytest.mark.parametrize("codec, name, container, audio", [
    ("vp8", "vp8", "webm", "opus"),
    ("vp9", "vp9", "webm", "opus"),
    ("h265", "hevc", "mp4", "aac"),
    ("av1", "av1", "mp4", "aac"),
])
def test_converts_to_each_codec(real_worker, tmp_path, codec, name, container, audio):
    # Odd dimensions, 4:4:4 colour and 5.1 audio: the encoders reject all three as they are
    data = make_clip(tmp_path / "in.mkv", "-f", "lavfi", "-i", "anullsrc=cl=5.1(side)",
                     "-c:v", "libx264", "-pix_fmt", "yuv444p", "-c:a", "ac3", seconds=2)
    response = convert(data, codec=codec, bitrate_kbps=300)
    assert response.status_code == 202, response.text
    report = wait(response.json()["id"])
    assert (report["status"], report["progress"], report["error"]) == ("done", 100, None)

    result = client.get(report["result_url"])
    assert result.headers["content-type"] == f"video/{container}"
    assert len(result.content) == report["size_bytes"]
    output = tmp_path / "out"
    output.write_bytes(result.content)
    probe = streams(output)
    video, sound = probe["streams"]
    assert (video["codec_name"], video["pix_fmt"]) == (name, "yuv420p")
    assert (video["width"], video["height"]) == (162, 98)
    assert (sound["codec_name"], sound["channels"]) == (audio, 2)
    assert float(probe["format"]["duration"]) == pytest.approx(2, abs=0.15)


@pytest.mark.parametrize("codec, video, audio, output", [
    ("vp8", ["-c:v", "libvpx", "-b:v", "800k", "-pix_fmt", "yuv420p",
             "-deadline", "good", "-cpu-used", "4"], "libopus", "vp8.webm"),
    ("vp9", ["-c:v", "libvpx-vp9", "-b:v", "800k", "-pix_fmt", "yuv420p",
             "-deadline", "good", "-cpu-used", "4", "-row-mt", "1", "-tile-columns", "2"],
     "libopus", "vp9.webm"),
    ("h265", ["-c:v", "libx265", "-b:v", "800k", "-pix_fmt", "yuv420p", "-preset", "medium",
              "-tag:v", "hvc1", "-movflags", "+faststart"], "aac", "h265.mp4"),
    ("av1", ["-c:v", "libsvtav1", "-b:v", "800k", "-pix_fmt", "yuv420p", "-preset", "8",
             "-movflags", "+faststart"], "aac", "av1.mp4"),
])
def test_ffmpeg_arguments_of_each_codec(monkeypatch, codec, video, audio, output):
    # Without FFmpeg: only the commands that convert() sends to the worker
    commands = []
    monkeypatch.setattr(ffmpeg, "run_job",
                        lambda files, args, *rest, **kw: commands.append(args) or 1)
    job = jobs.Job("abc", "/nowhere")
    assert transcode.convert(job, codec, 800, {"duration": "10"}) == output

    source = ["-protocol_whitelist", "file", "-i", "../../transcodes/abc/input",
              "-map", "0:V:0", "-vf", transcode.EVEN_SIZE, "-fps_mode", "vfr", *video]
    sound = ["-map", "0:a:0?", "-c:a", audio, "-b:a", "128k", "-ac", "2"]
    final = ["-progress", "../../transcodes/abc/progress.txt", *source]
    if codec in ("vp8", "vp9"):  # two passes: the first one only writes the log
        log = ["-passlogfile", "../../transcodes/abc/passlog"]
        assert commands[0] == [*source, "-pass", "1", *log, "-f", "null", "-"]
        final += ["-pass", "2", *log]
    assert commands[-1] == [*final, *sound, f"../../transcodes/abc/{output}"]
    assert len(commands) == transcode.ENCODERS[codec].passes


@needs_ffmpeg
def test_video_without_audio(real_worker, tmp_path):
    report = wait(convert(make_clip(tmp_path / "in.mp4")).json()["id"])
    assert report["status"] == "done"
    output = tmp_path / "out"
    output.write_bytes(client.get(report["result_url"]).content)
    assert [s["codec_type"] for s in streams(output)["streams"]] == ["video"]


@needs_ffmpeg
def test_bitrate_changes_the_size(real_worker, tmp_path):
    data = make_clip(tmp_path / "in.mp4", source="testsrc2", size="640x360")
    sizes = [wait(convert(data, codec="vp9", bitrate_kbps=kbps).json()["id"])["size_bytes"]
             for kbps in (150, 3000)]
    assert sizes[1] > 2 * sizes[0]


@needs_ffmpeg
def test_not_a_video(real_worker, data_dir, tmp_path):
    audio = tmp_path / "audio.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=d=1", str(audio)],
                   check=True)
    for data in (b"invalid", b"", audio.read_bytes()):
        assert convert(data).status_code == 400
    assert os.listdir(data_dir / "transcodes") == []  # rejected uploads are deleted


def test_input_validation(data_dir, monkeypatch):
    assert convert(b"x", codec="mpeg2").status_code == 422
    assert convert(b"x", bitrate_kbps=99).status_code == 422
    assert convert(b"x", bitrate_kbps=20001).status_code == 422
    monkeypatch.setattr(main, "MAX_TRANSCODE_BYTES", 4)
    assert convert(b"12345").status_code == 413
    assert os.listdir(data_dir / "transcodes") == []


def test_worker_not_running(data_dir, monkeypatch):
    monkeypatch.setenv("FFMPEG_TIMEOUT", "0.1")
    assert convert(b"x").status_code == 504


def test_unknown_and_unfinished_jobs(data_dir, new_queue):
    assert client.get("/jobs/nope").status_code == 404
    assert client.get("/jobs/nope/result").status_code == 404
    release = threading.Event()
    job = new_queue.create()
    new_queue.start(job, lambda job: release.wait(10) and "x")
    assert client.get(f"/jobs/{job.id}").json()["result_url"] is None
    assert client.get(f"/jobs/{job.id}/result").status_code == 409
    release.set()


def test_a_failed_job_reports_why_and_the_queue_goes_on(data_dir, new_queue):
    def broken(job):
        raise ffmpeg.FFmpegError("encoder exploded")

    def fine(job):
        with open(os.path.join(job.folder, "out.mp4"), "wb") as f:
            f.write(b"video")
        return "out.mp4"

    first, second = new_queue.create(), new_queue.create()
    new_queue.start(first, broken)
    new_queue.start(second, fine)
    assert wait(second.id)["size_bytes"] == 5
    report = client.get(f"/jobs/{first.id}").json()
    assert (report["status"], report["error"]) == ("error", "encoder exploded")


def test_old_results_are_deleted(data_dir, new_queue, monkeypatch):
    monkeypatch.setattr(jobs, "KEEP_FINISHED", 1)
    created = [new_queue.create() for _ in range(3)]
    for job in created:
        new_queue.start(job, lambda job: ".")
    deadline = time.monotonic() + 5
    while len(os.listdir(jobs.base_folder())) > 1 and time.monotonic() < deadline:
        time.sleep(0.02)
    assert [new_queue.get(job.id) for job in created] == [None, None, created[2]]


def test_startup_deletes_files_of_the_previous_run(data_dir, new_queue):
    job = new_queue.create()
    with TestClient(main.app):
        assert not os.path.exists(job.folder)


def test_progress_file(tmp_path, monkeypatch):
    path = tmp_path / "progress.txt"
    assert transcode.encoded_seconds(path) == 0  # FFmpeg has not started
    path.write_text("out_time_us=N/A\n")
    assert transcode.encoded_seconds(path) == 0
    path.write_text("out_time_us=1000000\nspeed=1x\n" * 200 + "out_time_us=5000000\n")
    assert transcode.encoded_seconds(path) == 5


def test_progress_is_updated_while_encoding(data_dir, new_queue, monkeypatch):
    job = new_queue.create()

    def fake_run(files, args, output, timeout, on_poll):
        (data_dir / "transcodes" / job.id / "progress.txt").write_text("out_time_us=5000000\n")
        on_poll()
    monkeypatch.setattr(ffmpeg, "run_job", fake_run)
    transcode.run_with_progress(job, [], 20)
    assert job.progress == 25
    transcode.run_with_progress(job, [], 4)  # never 100 before it really finishes
    assert job.progress == 99
    job.progress = 0
    transcode.run_with_progress(job, [], 0)  # unknown duration
    assert job.progress == 0


@pytest.mark.skipif(not os.environ.get("RUN_FFMPEG_INTEGRATION"),
                    reason="Requires the real FFmpeg container")
@pytest.mark.parametrize("codec, name", [
    ("vp8", "vp8"), ("vp9", "vp9"), ("h265", "hevc"), ("av1", "av1")])
def test_real_container_does_not_repeat_frames(tmp_path, codec, name):
    # Three frames are missing near the end, like in our Big Buck Bunny clip.
    # Only the FFmpeg version of the container fills that gap by default.
    data = make_clip(tmp_path / "in.mp4", "-vf", "select='not(between(n,56,58))'",
                     "-fps_mode", "vfr", "-pix_fmt", "yuv420p", size="162x98", rate=30, seconds=2)
    assert count_frames(tmp_path / "in.mp4") == 57
    report = wait(convert(data, codec=codec).json()["id"])
    assert report["status"] == "done", report["error"]
    output = tmp_path / "out"
    output.write_bytes(client.get(report["result_url"]).content)
    assert streams(output)["streams"][0]["codec_name"] == name
    assert count_frames(output) == 57


@needs_ffmpeg
def test_vp9_respects_the_bitrate(real_worker, tmp_path):
    # With moving noise, one pass gives about 460 kb/s instead of 300
    data = make_clip(tmp_path / "in.mp4", "-vf", "noise=alls=12:allf=t", "-crf", "12",
                     source="testsrc2", size="640x360", rate=24, seconds=6)
    report = wait(convert(data, codec="vp9", bitrate_kbps=300).json()["id"])
    assert report["size_bytes"] * 8 / 6 / 1000 < 300 * 1.25
