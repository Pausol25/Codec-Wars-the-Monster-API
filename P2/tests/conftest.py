"""Shared test helpers for the FFmpeg job queue.

`worker` runs the real ffmpeg/watcher.py code in a background thread on a
temporary data folder, so the whole path API -> job folder -> watcher ->
result is tested without Docker. Its ffmpeg is faked with Pillow (the host
usually has no ffmpeg); tests marked `real_ffmpeg` use the real one if installed.
"""
import importlib.util
import os
import shutil
import threading
import types
from pathlib import Path

import pytest
from PIL import Image

WATCHER_PATH = Path(__file__).resolve().parent.parent / "ffmpeg" / "watcher.py"


def load_watcher():
    spec = importlib.util.spec_from_file_location("watcher", WATCHER_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fake_ffmpeg(args, cwd, timeout=None):
    """Does what our two ffmpeg commands do, with Pillow."""
    image = Image.open(os.path.join(cwd, args[args.index("-i") + 1]))
    if "-vf" in args:
        video_filter = args[args.index("-vf") + 1]
        if video_filter.startswith("scale="):
            width, height = video_filter[len("scale="):].split(":")
            image = image.resize((int(width), int(height)), Image.Resampling.BICUBIC)
        elif video_filter == "format=gray":
            image = image.convert("L")
    output = os.path.join(cwd, args[-1])
    if "-q:v" in args:
        q = int(args[args.index("-q:v") + 1])
        image.convert("L" if image.mode == "L" else "RGB").save(output, "JPEG", quality=100 - 3 * q)
    else:
        image.save(output)
    return types.SimpleNamespace(returncode=0, stderr="")


class Worker:
    def __init__(self, watcher, data_dir):
        self.watcher = watcher
        self.data_dir = str(data_dir)
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self._loop, daemon=True)

    def _loop(self):
        while not self.stop.is_set():
            self.watcher.process_pending(self.data_dir)
            self.stop.wait(0.02)


@pytest.fixture
def watcher():
    return load_watcher()


@pytest.fixture
def data_dir(tmp_path, monkeypatch, watcher):
    # Both sides use this folder instead of /data
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    for path in watcher.folders(str(tmp_path)).values():
        os.makedirs(path, exist_ok=True)
    return tmp_path


def _start(watcher, data_dir, run_ffmpeg, monkeypatch):
    monkeypatch.setattr(watcher, "run_ffmpeg", run_ffmpeg)
    worker = Worker(watcher, data_dir)
    worker.thread.start()
    return worker


@pytest.fixture
def worker(watcher, data_dir, monkeypatch):
    """A running watcher whose ffmpeg is faked with Pillow."""
    w = _start(watcher, data_dir, fake_ffmpeg, monkeypatch)
    yield w
    w.stop.set()
    w.thread.join()


@pytest.fixture
def failing_worker(watcher, data_dir, monkeypatch):
    """A running watcher whose ffmpeg always fails."""
    def broken(args, cwd, timeout=None):
        return types.SimpleNamespace(returncode=1, stderr="some log\ninput.png: Invalid data found")
    w = _start(watcher, data_dir, broken, monkeypatch)
    yield w
    w.stop.set()
    w.thread.join()


@pytest.fixture
def real_worker(watcher, data_dir):
    """A running watcher with the real ffmpeg (skipped if not installed)."""
    if shutil.which("ffmpeg") is None:
        pytest.skip("ffmpeg not installed")
    w = Worker(watcher, data_dir)
    w.thread.start()
    yield w
    w.stop.set()
    w.thread.join()
