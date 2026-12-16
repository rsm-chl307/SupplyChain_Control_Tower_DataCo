"""User guide endpoint (read-only; no session data)."""
from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query

from api.views import guide as guide_view

router = APIRouter(prefix="/api", tags=["guide"])


@router.get("/guide")
def guide(locale: Literal["zh-TW", "en"] = Query(default="zh-TW")) -> dict[str, Any]:
    try:
        return {"locale": locale, "sections": list(guide_view.load_sections(locale))}
    except guide_view.GuideError:
        raise HTTPException(status_code=500, detail="GUIDE_CONTENT_ERROR") from None
