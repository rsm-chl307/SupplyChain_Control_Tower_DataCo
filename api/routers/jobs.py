"""Polling endpoint for background jobs."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request

from api.deps import require_session
from api.sessions import Session

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


@router.get("/{job_id}")
def job_status(job_id: str, request: Request, session: Session = Depends(require_session)) -> dict:
    """Return the status (and result when done) of the caller's own job."""
    job = request.app.state.jobs.get(job_id, session.id)
    if job is None:
        raise HTTPException(status_code=404, detail="JOB_NOT_FOUND")
    return job.public()
