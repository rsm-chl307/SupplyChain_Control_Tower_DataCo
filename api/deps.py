"""Request dependencies: the browser session and CSRF protection."""
from __future__ import annotations

import hmac

from fastapi import Depends, HTTPException, Request, Response

from api.sessions import COOKIE_NAME, Session, sign, unsign

CSRF_HEADER = "X-CSRF-Token"


def get_session(request: Request, response: Response) -> Session:
    """Return the caller's session, creating one (and its cookie) when needed."""
    state = request.app.state
    session = state.sessions.get(unsign(request.cookies.get(COOKIE_NAME), state.settings.session_secret))
    if session is None:
        session = state.sessions.create()
        response.set_cookie(
            COOKIE_NAME, sign(session.id, state.settings.session_secret),
            max_age=state.settings.session_ttl_seconds, httponly=True,
            secure=state.settings.cookie_secure, samesite=state.settings.cookie_samesite, path="/",
        )
    return session


def require_session(request: Request) -> Session:
    """Return an existing session; state-changing calls never create one."""
    state = request.app.state
    session = state.sessions.get(unsign(request.cookies.get(COOKIE_NAME), state.settings.session_secret))
    if session is None:
        raise HTTPException(status_code=401, detail="SESSION_REQUIRED")
    return session


def require_csrf(request: Request, session: Session = Depends(require_session)) -> Session:
    """Check the allowed Origin and the per-session CSRF token header."""
    origin = request.headers.get("origin")
    if origin and origin.rstrip("/") not in request.app.state.settings.web_origins:
        raise HTTPException(status_code=403, detail="ORIGIN_NOT_ALLOWED")
    token = request.headers.get(CSRF_HEADER, "")
    if not token or not hmac.compare_digest(token, session.csrf_token):
        raise HTTPException(status_code=403, detail="CSRF_FAILED")
    return session
