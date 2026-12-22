# watcher.py - runs inside the FFmpeg container and executes the jobs the API
# leaves in the shared volume.
#
# A job is a folder that moves through these steps (each move is an atomic
# os.rename, so neither side ever sees a half-written job):
#
#   API      /data/tmp/<id>/      writes the input file(s) + job.json
#   API      -> /data/jobs/<id>/  ready: the watcher can take it
#   watcher  -> /data/running/<id>/  claimed, ffmpeg runs inside this folder
#   watcher  -> /data/done/<id>/  finished, with result.json (+ the output file)
#   API      reads the result and deletes the folder
#
# job.json: {"args": ["-i", "input.png", ..., "output.png"], "timeout": 60}
# "timeout" (seconds) is optional; long transcodes ask for more than JOB_TIMEOUT.
# result.json: {"returncode": 0, "stderr": "...", "error": null}

import json
import os
import shutil
import subprocess
import tempfile
import threading
import time

DATA_DIR = os.environ.get("DATA_DIR", "/data")
POLL_SECONDS = 0.2        # how often the jobs folder is checked
JOB_TIMEOUT = 60          # an ffmpeg run longer than this is stopped...
MAX_JOB_TIMEOUT = 3600    # ...unless the job asks for more, up to this limit
CLAIM_LOCK = threading.Lock()
WORKERS = 2               # jobs run at once: a transcode cannot block short jobs
KEEP_DONE_SECONDS = 600   # finished jobs nobody collected are deleted after this
HEARTBEAT_FILE = os.path.join(tempfile.gettempdir(), "watcher-heartbeat")


def folders(data_dir):
    return {name: os.path.join(data_dir, name) for name in ("tmp", "jobs", "running", "done")}


def run_ffmpeg(args, cwd, timeout=JOB_TIMEOUT):
    # The arguments are passed as a list, never through a shell, so nothing in
    # them can be run as an extra command. -y: overwrite, -nostdin: never wait
    # for keyboard input, -hide_banner: shorter logs.
    command = ["ffmpeg", "-hide_banner", "-nostdin", "-y", *args]
    return subprocess.run(command, cwd=cwd, capture_output=True, text=True, timeout=timeout)


def process_job(job_id, data_dir=DATA_DIR):
    dirs = folders(data_dir)
    work = os.path.join(dirs["running"], job_id)
    try:
        # Claim the job. On Linux only one of two simultaneous renames succeeds,
        # but on Windows both can, so the threads also take turns with a lock.
        with CLAIM_LOCK:
            os.rename(os.path.join(dirs["jobs"], job_id), work)
    except OSError:
        return False

    result = {"returncode": None, "stderr": "", "error": None}
    start = time.perf_counter()
    timeout = JOB_TIMEOUT
    try:
        with open(os.path.join(work, "job.json")) as f:
            job = json.load(f)
            args = job["args"]
        if not isinstance(args, list) or not all(isinstance(a, str) for a in args):
            raise ValueError("job.json 'args' must be a list of strings")
        timeout = min(float(job.get("timeout") or JOB_TIMEOUT), MAX_JOB_TIMEOUT)
        if job.get("probe"):
            process = subprocess.run(
                ["ffprobe", *args], cwd=work, capture_output=True,
                text=True, timeout=timeout,
            )
        else:
            process = run_ffmpeg(args, cwd=work, timeout=timeout)
        result["returncode"] = process.returncode
        result["stderr"] = process.stderr[-2000:]  # the end is where ffmpeg explains errors
    except subprocess.TimeoutExpired:
        result["error"] = f"ffmpeg took longer than {timeout:g} s"
    except (OSError, ValueError, KeyError, TypeError) as error:
        result["error"] = f"invalid job: {error}"

    # Measured here and not in the API, which only polls from time to time
    result["seconds"] = round(time.perf_counter() - start, 3)

    # Write result.json completely before the job becomes visible in done/
    with open(os.path.join(work, "result.json"), "w") as f:
        json.dump(result, f)
    os.rename(work, os.path.join(dirs["done"], job_id))
    print(f"job {job_id}: returncode={result['returncode']} error={result['error']}", flush=True)
    return True


def process_pending(data_dir=DATA_DIR):
    # Oldest first, by the time the job folder appeared in jobs/
    jobs_dir = folders(data_dir)["jobs"]

    def age(name):
        try:
            return os.path.getmtime(os.path.join(jobs_dir, name))
        except OSError:  # another worker thread has just claimed it
            return float("inf")

    names = sorted(os.listdir(jobs_dir), key=age)
    return sum(process_job(name, data_dir) for name in names)


def cleanup_done(data_dir=DATA_DIR, max_age=KEEP_DONE_SECONDS):
    # Results the API never collected (e.g. it gave up after its timeout)
    done_dir = folders(data_dir)["done"]
    for name in os.listdir(done_dir):
        path = os.path.join(done_dir, name)
        if time.time() - os.path.getmtime(path) > max_age:
            shutil.rmtree(path, ignore_errors=True)


def work_loop():
    # process_job() lets only one thread claim each job, so the loops can share the folder.
    while True:
        process_pending()
        time.sleep(POLL_SECONDS)


def main():
    for path in folders(DATA_DIR).values():
        os.makedirs(path, exist_ok=True)

    print(f"watching {folders(DATA_DIR)['jobs']}", flush=True)
    workers = [threading.Thread(target=work_loop, daemon=True) for _ in range(WORKERS)]
    for worker in workers:
        worker.start()

    # The heartbeat has its own loop: a long encode must not look like a dead
    # container. If a worker thread dies we exit, so the failure is visible.
    while all(worker.is_alive() for worker in workers):
        with open(HEARTBEAT_FILE, "w"):
            pass
        cleanup_done()
        time.sleep(POLL_SECONDS)
    raise SystemExit("a worker thread stopped")


if __name__ == "__main__":
    main()
