"""Exercise 1 evidence: does a long FFmpeg job block a short one?

Starts the S2 worker (../P1) and the P2 worker, each in its own process and data folder.
Each gets a job that lasts 10 seconds and, 1 second later, a tiny image resize. We time
the resize.
"""
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from PIL import Image

P2 = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(P2))
from services import ffmpeg  # noqa: E402

# "-re" reads the test pattern in real time, so this job always lasts 10 s
LONG_JOB = ["-re", "-f", "lavfi", "-i", "testsrc2=size=64x64:rate=10", "-t", "10",
            "-f", "null", "-"]


def start_worker(path, data_dir):
    """Run the main() of a watcher.py in a background thread."""
    spec = importlib.util.spec_from_file_location("watcher", path)
    watcher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(watcher)
    watcher.DATA_DIR = data_dir
    # main() uses these defaults, which were fixed when the module was loaded
    watcher.process_pending.__defaults__ = (data_dir,)
    watcher.cleanup_done.__defaults__ = (data_dir, watcher.KEEP_DONE_SECONDS)
    watcher.print = lambda *args, **kwargs: None  # hide the log of the worker
    watcher.HEARTBEAT_FILE = os.path.join(data_dir, "heartbeat")
    threading.Thread(target=watcher.main, daemon=True).start()


def time_short_job(path, data_dir):
    """Seconds that a short job waits while a long one is running."""
    os.environ["DATA_DIR"] = data_dir
    start_worker(path, data_dir)
    long_job = threading.Thread(target=ffmpeg.run_job, args=({}, LONG_JOB, None))
    long_job.start()
    time.sleep(1)  # the long job is running by now

    start = time.perf_counter()
    ffmpeg.resize(Image.new("RGB", (64, 64)), 32, 32)
    seconds = time.perf_counter() - start
    long_job.join()
    return seconds


def main():
    # One process per worker, so they cannot affect each other
    runs = []
    for name, folder in (("S2", P2.parent / "P1"), ("P2", P2)):
        data_dir = tempfile.mkdtemp()
        command = [sys.executable, __file__, str(folder / "ffmpeg" / "watcher.py"), data_dir]
        runs.append((name, data_dir, subprocess.Popen(command, stdout=subprocess.PIPE, text=True)))
    for name, data_dir, process in runs:
        seconds = process.communicate()[0].strip()
        print(f"{name} worker: short job answered in {seconds} s")
        shutil.rmtree(data_dir, ignore_errors=True)


if __name__ == "__main__":
    if len(sys.argv) == 3:
        print(f"{time_short_job(sys.argv[1], sys.argv[2]):.1f}")
    else:
        main()
