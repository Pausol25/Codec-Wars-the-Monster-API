# jobs.py - long tasks that run in the background while the client polls.
#
# The list of jobs lives in memory: if the API restarts it is lost, and
# clean() deletes the files that were left behind.

import os
import queue
import shutil
import threading
import time
import uuid
from dataclasses import dataclass

from services import ffmpeg

KEEP_FINISHED = 10  # older results are deleted so the disk does not fill up


@dataclass
class Job:
    id: str
    folder: str
    status: str = "queued"          # queued -> running -> done | error
    step: str = ""                  # what it is doing now
    progress: float = 0.0           # 0-100
    file: str | None = None         # name of the result inside `folder`
    seconds: float | None = None    # time it took to run
    error: str | None = None


def base_folder():
    return os.path.join(ffmpeg._data_dir(), "transcodes")


def clean():
    shutil.rmtree(base_folder(), ignore_errors=True)


class JobQueue:
    """Runs jobs one by one, in order.

    One at a time on purpose: an encoder already uses every CPU core, and the
    worker keeps its second slot free for the short endpoints.
    """

    def __init__(self):
        self._jobs = {}
        self._pending = queue.Queue()
        self._lock = threading.Lock()
        self._thread = None

    def create(self):
        """Make a job with an empty folder. It does not run until start()."""
        job_id = uuid.uuid4().hex
        job = Job(job_id, os.path.join(base_folder(), job_id))
        os.makedirs(job.folder)
        return job

    def discard(self, job):
        shutil.rmtree(job.folder, ignore_errors=True)

    def start(self, job, task, *args):
        """Queue task(job, *args), which must return the name of the result file."""
        with self._lock:
            self._jobs[job.id] = job
            if self._thread is None:
                # daemon: a long encode must not stop the API from closing
                self._thread = threading.Thread(target=self._loop, daemon=True)
                self._thread.start()
        self._pending.put((job, task, args))

    def get(self, job_id):
        return self._jobs.get(job_id)

    def _loop(self):
        while True:
            self._run(*self._pending.get())
            self._forget_old()

    def _run(self, job, task, args):
        job.status = "running"
        start = time.perf_counter()
        try:
            job.file = task(job, *args)
            job.seconds = round(time.perf_counter() - start, 2)
            job.progress = 100.0
            job.status = "done"  # last, so a "done" job is always complete
        except Exception as error:  # the queue must survive any broken job
            job.error = str(error)
            job.status = "error"

    def _forget_old(self):
        with self._lock:
            finished = [job for job in self._jobs.values() if job.status in ("done", "error")]
            for job in finished[:-KEEP_FINISHED]:
                del self._jobs[job.id]
                self.discard(job)
