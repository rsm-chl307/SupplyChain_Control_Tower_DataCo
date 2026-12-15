"""Signed session cookie with a server-side in-memory store (single instance).

The cookie carries only a random session id and an HMAC signature. All state
(CSRF token, later the loaded plan and Copilot chat) stays on the server.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable

COOKIE_NAME = "ct_session"


def sign(session_id: str, secret: bytes) -> str:
    """Return ``<id>.<signature>`` for the cookie value."""
    mac = hmac.new(secret, session_id.encode(), hashlib.sha256).hexdigest()
    return f"{session_id}.{mac}"


def unsign(value: str | None, secret: bytes) -> str | None:
    """Return the session id when the signature is valid, otherwise None."""
    if not value or "." not in value:
        return None
    session_id, mac = value.rsplit(".", 1)
    expected = hmac.new(secret, session_id.encode(), hashlib.sha256).hexdigest()
    return session_id if hmac.compare_digest(mac, expected) else None


@dataclass
class Session:
    """Server-side state of one browser session."""

    id: str
    csrf_token: str
    created: float
    last_seen: float
    data: dict[str, Any] = field(default_factory=dict)


class SessionStore:
    """Thread-safe in-memory sessions with idle expiry and a size cap."""

    def __init__(self, ttl_seconds: int, max_sessions: int, clock: Callable[[], float] = time.time):
        self._ttl = ttl_seconds
        self._max = max_sessions
        self._clock = clock
        self._items: dict[str, Session] = {}
        self._lock = threading.Lock()

    def _expire(self, now: float) -> None:
        for key in [k for k, s in self._items.items() if now - s.last_seen > self._ttl]:
            del self._items[key]

    def get(self, session_id: str | None) -> Session | None:
        """Return a live session and refresh its idle timer."""
        if not session_id:
            return None
        with self._lock:
            now = self._clock()
            self._expire(now)
            session = self._items.get(session_id)
            if session is not None:
                session.last_seen = now
            return session

    def create(self) -> Session:
        """Create a session; the least recently used one is dropped at the cap."""
        with self._lock:
            now = self._clock()
            self._expire(now)
            if len(self._items) >= self._max:
                oldest = min(self._items.values(), key=lambda s: s.last_seen)
                del self._items[oldest.id]
            session = Session(secrets.token_urlsafe(24), secrets.token_urlsafe(24), now, now)
            self._items[session.id] = session
            return session

    def __len__(self) -> int:
        with self._lock:
            return len(self._items)
