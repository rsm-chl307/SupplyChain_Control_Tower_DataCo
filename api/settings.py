"""Runtime settings for the web API, read from environment variables."""
from __future__ import annotations

import os
import secrets
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
API_VERSION = "0.1.0"
# Output schema of the sequential planning run (src/run_planning.py, "Schema_Version").
ENGINE_SCHEMA = "sequential_v1"


def _git_commit() -> str:
    """Commit id from APP_GIT_COMMIT (set at build time) or the local checkout."""
    value = os.environ.get("APP_GIT_COMMIT", "").strip()
    if value:
        return value[:12]
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO_ROOT,
                             capture_output=True, text=True, timeout=5, check=False)
        return out.stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def _origins(raw: str) -> tuple[str, ...]:
    return tuple(o.strip().rstrip("/") for o in raw.split(",") if o.strip())


@dataclass(frozen=True)
class Settings:
    """API configuration. Defaults suit local development behind the Vite proxy."""

    session_secret: bytes = field(default_factory=lambda: secrets.token_bytes(32))
    web_origins: tuple[str, ...] = ("http://localhost:5173", "http://127.0.0.1:5173")
    cookie_secure: bool = False
    cookie_samesite: str = "lax"
    session_ttl_seconds: int = 4 * 3600
    max_sessions: int = 200
    job_workers: int = 2
    git_commit: str = "unknown"

    @classmethod
    def from_env(cls) -> "Settings":
        """Build settings from WEB_* environment variables.

        WEB_SESSION_SECRET is required when WEB_COOKIE_SECURE=1 (deployed); a random
        per-process secret is used locally, so sessions end when the server restarts.
        """
        secure = os.environ.get("WEB_COOKIE_SECURE", "0") == "1"
        secret = os.environ.get("WEB_SESSION_SECRET", "")
        if secure and len(secret) < 32:
            raise RuntimeError("WEB_SESSION_SECRET (32+ characters) is required when WEB_COOKIE_SECURE=1")
        kwargs: dict = {
            "cookie_secure": secure,
            # Cross-site front end (static host) + API (Cloud Run) needs SameSite=None; Secure.
            "cookie_samesite": "none" if secure else "lax",
            "git_commit": _git_commit(),
        }
        if secret:
            kwargs["session_secret"] = secret.encode()
        origins = _origins(os.environ.get("WEB_ORIGINS", ""))
        if origins:
            kwargs["web_origins"] = origins
        return cls(**kwargs)
