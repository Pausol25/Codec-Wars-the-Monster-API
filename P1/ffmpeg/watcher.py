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
# job.json: {"args": ["-i", "input.png", ..., "output.png"]}
# result.json: {"returncode": 0, "stderr": "...", "error": null}

import json
import os
import shutil
import subprocess
import time

DATA_DIR = os.environ.get("DATA_DIR", "/data")
POLL_SECONDS = 0.2        # how often the jobs folder is checked
JOB_TIMEOUT = 60          # an ffmpeg run longer than this is stopped
KEEP_DONE_SECONDS = 600   # finished jobs nobody collected are deleted after this
HEARTBEAT_FILE = "/tmp/watcher-heartbeat"


def folders(data_dir):
    return {name: os.path.join(data_dir, name) for name in ("tmp", "jobs", "running", "done")}


def run_ffmpeg(args, cwd):
    # The arguments are passed as a list, never through a shell, so nothing in
    # them can be run as an extra command. -y: overwrite, -nostdin: never wait
    # for keyboard input, -hide_banner: shorter logs.
    command = ["ffmpeg", "-hide_banner", "-nostdin", "-y", *args]
    return subprocess.run(command, cwd=cwd, capture_output=True, text=True, timeout=JOB_TIMEOUT)


def process_job(job_id, data_dir=DATA_DIR):
    dirs = folders(data_dir)
    work = os.path.join(dirs["running"], job_id)
    try:
        # Claim the job. If two watchers ran, only one rename would succeed.
        os.rename(os.path.join(dirs["jobs"], job_id), work)
    except OSError:
        return False

    result = {"returncode": None, "stderr": "", "error": None}
    try:
        with open(os.path.join(work, "job.json")) as f:
            job = json.load(f)
            args = job["args"]
        if not isinstance(args, list) or not all(isinstance(a, str) for a in args):
            raise ValueError("job.json 'args' must be a list of strings")
        if job.get("probe"):
            process = subprocess.run(
                ["ffprobe", *args], cwd=work, capture_output=True,
                text=True, timeout=JOB_TIMEOUT,
            )
        else:
            process = run_ffmpeg(args, cwd=work)
        result["returncode"] = process.returncode
        result["stderr"] = process.stderr[-2000:]  # the end is where ffmpeg explains errors
    except subprocess.TimeoutExpired:
        result["error"] = f"ffmpeg took longer than {JOB_TIMEOUT} s"
    except (OSError, ValueError, KeyError, TypeError) as error:
        result["error"] = f"invalid job: {error}"

    # Write result.json completely before the job becomes visible in done/
    with open(os.path.join(work, "result.json"), "w") as f:
        json.dump(result, f)
    os.rename(work, os.path.join(dirs["done"], job_id))
    print(f"job {job_id}: returncode={result['returncode']} error={result['error']}", flush=True)
    return True


def process_pending(data_dir=DATA_DIR):
    # Oldest first, by the time the job folder appeared in jobs/
    jobs_dir = folders(data_dir)["jobs"]
    names = sorted(os.listdir(jobs_dir), key=lambda n: os.path.getmtime(os.path.join(jobs_dir, n)))
    return sum(process_job(name, data_dir) for name in names)


def cleanup_done(data_dir=DATA_DIR, max_age=KEEP_DONE_SECONDS):
    # Results the API never collected (e.g. it gave up after its timeout)
    done_dir = folders(data_dir)["done"]
    for name in os.listdir(done_dir):
        path = os.path.join(done_dir, name)
        if time.time() - os.path.getmtime(path) > max_age:
            shutil.rmtree(path, ignore_errors=True)



def main():
    for path in folders(DATA_DIR).values():
        os.makedirs(path, exist_ok=True)

    print(f"watching {folders(DATA_DIR)['jobs']}", flush=True)

    # Create the heartbeat file when the watcher starts.
    with open(HEARTBEAT_FILE, "w"):
        pass

    while True:
        process_pending()
        cleanup_done()
        os.utime(HEARTBEAT_FILE, None)
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()
