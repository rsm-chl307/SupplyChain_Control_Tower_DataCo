"""Background jobs for long calls (plan runs, Copilot questions), read by polling.

A job belongs to one session; another session cannot read it. Error details stay
in the server log; the client gets only a short error code.
"""
from __future__ import annotations

import logging
import secrets
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any, Callable

LOG = logging.getLogger(__name__)
MAX_JOBS = 500


@dataclass
class Job:
    """State of one background job."""

    id: str
    owner: str
    kind: str
    status: str = "queued"  # queued | running | done | failed
    result: Any = None
    error: str | None = None
    created: float = 0.0
    finished: float | None = None

    def public(self) -> dict[str, Any]:
        """Client view of the job."""
        body: dict[str, Any] = {"id": self.id, "kind": self.kind, "status": self.status}
        if self.status == "done":
            body["result"] = self.result
        if self.status == "failed":
            body["error"] = self.error
        return body


class JobRunner:
    """Runs callables on a small thread pool and keeps their results in memory."""

    def __init__(self, workers: int = 2):
        self._pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="web-job")
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()

    def submit(self, owner: str, kind: str, fn: Callable[[], Any]) -> Job:
        """Queue ``fn`` for the session ``owner`` and return the job."""
        job = Job(id=secrets.token_urlsafe(12), owner=owner, kind=kind, created=time.time())
        with self._lock:
            if len(self._jobs) >= MAX_JOBS:
                done = sorted((j for j in self._jobs.values() if j.finished), key=lambda j: j.finished)
                for old in done[: len(self._jobs) - MAX_JOBS + 1]:
                    del self._jobs[old.id]
            self._jobs[job.id] = job
        self._pool.submit(self._run, job, fn)
        return job

    def _run(self, job: Job, fn: Callable[[], Any]) -> None:
        job.status = "running"
        try:
            job.result = fn()
            job.status = "done"
        except Exception as exc:  # noqa: BLE001 - every failure must end the job
            LOG.exception("job %s (%s) failed", job.id, job.kind)
            job.error = getattr(exc, "code", None) or "JOB_FAILED"
            job.status = "failed"
        finally:
            job.finished = time.time()

    def get(self, job_id: str, owner: str) -> Job | None:
        """Return the job only to the session that created it."""
        with self._lock:
            job = self._jobs.get(job_id)
        return job if job is not None and job.owner == owner else None

    def shutdown(self) -> None:
        self._pool.shutdown(wait=False, cancel_futures=True)
