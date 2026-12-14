"""Upload folder housekeeping (planner/buyer SCOPE WP-8).

Each browser session keeps its files in a session folder ``supply_chain_copilot_*`` under the
system temp directory; every validated upload is written to ``control_tower_upload_*`` inside it.

* A new upload replaces the session's previous upload folder.
* At app start, upload folders older than 24 hours are removed.

Only folders with these two prefixes, directly inside the app's temp root, are ever removed;
links are never followed.
"""
from __future__ import annotations

from pathlib import Path
import shutil
import tempfile
import time

SESSION_PREFIX = "supply_chain_copilot_"
UPLOAD_PREFIX = "control_tower_upload_"
MAX_AGE_HOURS = 24.0


def app_temp_root() -> Path:
    return Path(tempfile.gettempdir())


def _is_plain_dir(path: Path) -> bool:
    return path.is_dir() and not path.is_symlink()


def remove_previous_upload(previous: str | Path | None, session_root: Path, keep: Path) -> bool:
    """Delete the session's previous upload folder once a new one exists; True when removed."""
    if not previous:
        return False
    previous = Path(previous)
    if (previous == keep or previous.parent != session_root or not previous.name.startswith(UPLOAD_PREFIX)
            or not _is_plain_dir(previous)):
        return False
    shutil.rmtree(previous, ignore_errors=True)
    return not previous.exists()


_startup_cleanup_done = False


def cleanup_once_per_process() -> None:
    """Run the 24-hour cleanup once when the app process starts (not on every rerun)."""
    global _startup_cleanup_done
    if not _startup_cleanup_done:
        _startup_cleanup_done = True
        remove_stale_uploads()


def remove_stale_uploads(temp_root: Path | None = None, *, max_age_hours: float = MAX_AGE_HOURS,
                         now: float | None = None) -> list[Path]:
    """Remove upload folders older than ``max_age_hours`` inside the app's session folders."""
    root = temp_root or app_temp_root()
    limit = (now if now is not None else time.time()) - max_age_hours * 3600
    removed: list[Path] = []
    for session in sorted(root.glob(SESSION_PREFIX + "*")):
        if not _is_plain_dir(session):
            continue
        for upload in sorted(session.glob(UPLOAD_PREFIX + "*")):
            if _is_plain_dir(upload) and upload.parent == session and upload.stat().st_mtime < limit:
                shutil.rmtree(upload, ignore_errors=True)
                if not upload.exists():
                    removed.append(upload)
    return removed
