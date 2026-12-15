"""Health, version and session endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from api.deps import get_session
from api.sessions import Session
from api.settings import API_VERSION, ENGINE_SCHEMA

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
def health() -> dict[str, str]:
    """Liveness check for the host."""
    return {"status": "ok"}


@router.get("/version")
def version(request: Request) -> dict[str, str]:
    """Build information shown in the app footer."""
    return {"api": API_VERSION, "commit": request.app.state.settings.git_commit, "engine_schema": ENGINE_SCHEMA}


@router.get("/session")
def session_info(session: Session = Depends(get_session)) -> dict[str, object]:
    """Start or resume the browser session and hand out its CSRF token."""
    return {"csrf_token": session.csrf_token, "plan_loaded": "plan" in session.data}
