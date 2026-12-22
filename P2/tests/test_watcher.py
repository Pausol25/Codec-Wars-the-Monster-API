"""Tests for ffmpeg/watcher.py, the job runner inside the FFmpeg container."""
import json
import os
import subprocess
import threading
import time
import types


def make_job(data_dir, job_id, args):
    job = data_dir / "jobs" / job_id
    job.mkdir()
    (job / "job.json").write_text(json.dumps({"args": args}))
    return job


def read_result(data_dir, job_id):
    return json.loads((data_dir / "done" / job_id / "result.json").read_text())


class TestProcessJob:
    def test_runs_ffmpeg_in_the_job_folder_and_moves_it_to_done(self, watcher, data_dir, monkeypatch):
        calls = []

        def fake(args, cwd, timeout):
            calls.append((args, cwd))
            return types.SimpleNamespace(returncode=0, stderr="ok")
        monkeypatch.setattr(watcher, "run_ffmpeg", fake)
        make_job(data_dir, "a1", ["-i", "input.png", "output.png"])

        assert watcher.process_job("a1", str(data_dir)) is True
        assert calls == [(["-i", "input.png", "output.png"], str(data_dir / "running" / "a1"))]
        assert not (data_dir / "jobs" / "a1").exists()
        result = read_result(data_dir, "a1")
        assert result.pop("seconds") >= 0
        assert result == {"returncode": 0, "stderr": "ok", "error": None}

    def test_ffmpeg_failure_is_reported(self, watcher, data_dir, monkeypatch):
        monkeypatch.setattr(watcher, "run_ffmpeg",
                            lambda args, cwd, timeout: types.SimpleNamespace(returncode=1, stderr="bad input"))
        make_job(data_dir, "b2", ["-i", "x"])
        watcher.process_job("b2", str(data_dir))
        assert read_result(data_dir, "b2")["returncode"] == 1

    def test_invalid_args_are_not_run(self, watcher, data_dir, monkeypatch):
        monkeypatch.setattr(watcher, "run_ffmpeg", lambda *a: (_ for _ in ()).throw(AssertionError("ran")))
        make_job(data_dir, "c3", "-i input.png; rm -rf /")  # a string, not a list
        watcher.process_job("c3", str(data_dir))
        assert "invalid job" in read_result(data_dir, "c3")["error"]

    def test_missing_job_json_is_an_error(self, watcher, data_dir):
        (data_dir / "jobs" / "d4").mkdir()
        watcher.process_job("d4", str(data_dir))
        assert "invalid job" in read_result(data_dir, "d4")["error"]

    def test_timeout_is_reported(self, watcher, data_dir, monkeypatch):
        def slow(args, cwd, timeout):
            raise subprocess.TimeoutExpired("ffmpeg", 60)
        monkeypatch.setattr(watcher, "run_ffmpeg", slow)
        make_job(data_dir, "e5", ["-i", "x"])
        watcher.process_job("e5", str(data_dir))
        assert "longer than" in read_result(data_dir, "e5")["error"]

    def test_job_already_taken_is_skipped(self, watcher, data_dir):
        # e.g. another watcher claimed it first: the rename fails, nothing happens
        assert watcher.process_job("nope", str(data_dir)) is False


class TestProcessPending:
    def test_runs_every_job_oldest_first(self, watcher, data_dir, monkeypatch):
        order = []
        monkeypatch.setattr(watcher, "run_ffmpeg",
                            lambda args, cwd, timeout: order.append(args[0]) or types.SimpleNamespace(returncode=0, stderr=""))
        for name, age in (("new", 0), ("old", 100)):
            job = make_job(data_dir, name, [name])
            os.utime(job, (time.time() - age, time.time() - age))
        assert watcher.process_pending(str(data_dir)) == 2
        assert order == ["old", "new"]


class TestCleanupDone:
    def test_removes_only_old_results(self, watcher, data_dir):
        old, new = data_dir / "done" / "old", data_dir / "done" / "new"
        old.mkdir()
        new.mkdir()
        os.utime(old, (time.time() - 3600, time.time() - 3600))
        watcher.cleanup_done(str(data_dir), max_age=600)
        assert not old.exists() and new.exists()


class TestLongJobs:
    def test_job_can_ask_for_a_longer_timeout_up_to_the_limit(self, watcher, data_dir, monkeypatch):
        seen = []
        monkeypatch.setattr(watcher, "run_ffmpeg", lambda args, cwd, timeout: (
            seen.append(timeout) or types.SimpleNamespace(returncode=0, stderr="")))
        for name, wanted in (("a", None), ("b", 600), ("c", 10**9)):
            job = make_job(data_dir, name, ["-i", "x"])
            (job / "job.json").write_text(json.dumps({"args": ["-i", "x"], "timeout": wanted}))
            watcher.process_job(name, str(data_dir))
        assert seen == [watcher.JOB_TIMEOUT, 600, watcher.MAX_JOB_TIMEOUT]

    def test_job_claimed_by_another_thread_while_sorting(self, watcher, data_dir, monkeypatch):
        # listdir still shows the job, but its folder has already moved
        monkeypatch.setattr(watcher.os, "listdir", lambda path: ["gone"])
        assert watcher.process_pending(str(data_dir)) == 0

    def test_long_job_does_not_block_a_short_one(self, watcher, data_dir, monkeypatch):
        release = threading.Event()

        def run(args, cwd, timeout):
            if args == ["long"]:
                release.wait(10)
            return types.SimpleNamespace(returncode=0, stderr="")
        monkeypatch.setattr(watcher, "run_ffmpeg", run)
        threads = []
        for name in ("long", "short"):
            make_job(data_dir, name, [name])
            threads.append(threading.Thread(target=watcher.process_pending, args=(str(data_dir),)))
            threads[-1].start()
            while (data_dir / "jobs" / name).exists():
                time.sleep(0.01)
        threads[1].join(5)
        assert (data_dir / "done" / "short").exists()
        assert not (data_dir / "done" / "long").exists()
        release.set()
        threads[0].join(5)
        assert (data_dir / "done" / "long").exists()

    def test_two_threads_never_run_the_same_job(self, watcher, data_dir, monkeypatch):
        runs = []
        monkeypatch.setattr(watcher, "run_ffmpeg", lambda args, cwd, timeout: (
            runs.append(args[0]) or types.SimpleNamespace(returncode=0, stderr="")))
        names = [f"job{i}" for i in range(60)]
        for name in names:
            make_job(data_dir, name, [name])
        start = threading.Barrier(2)

        def claim_all():
            for name in names:
                start.wait(10)  # both threads try to claim each job at the same moment
                watcher.process_job(name, str(data_dir))
        threads = [threading.Thread(target=claim_all) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(20)
        assert sorted(runs) == sorted(names)
