"""Data page endpoints (web SCOPE W3): templates, CSV uploads, readiness check, run, downloads.

Uploads are raw CSV request bodies (``PUT /api/data/uploads/{dataset}?name=...``): no multipart parser and
no new dependency. The bytes stay in the browser session; a run writes them into the session's temporary
folder, which goes with the session.
"""
from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from api.deps import get_session, require_csrf
from api.plan import run_config
from api.routers.plan import _runtime_root, _start
from api.sessions import Session
from api.views import data as data_view

router = APIRouter(prefix="/api/data", tags=["data"])
DOWNLOADS = {"performance_result.csv": "text/csv", "allocation_result.csv": "text/csv",
             "run_manifest.json": "application/json"}


def _state(session: Session) -> dict:
    return session.data.setdefault("data", {})


def _refused(exc: data_view.DataError, status: int = 422) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": f"DATA_{exc.code}", "params": exc.params})


class Form(BaseModel):
    """The Data page form; values are checked again by the copied config builder and the engine's loader."""

    demand_format: Literal["WEEKLY", "ORDER_LINES"] = "WEEKLY"
    mappings: dict[str, dict[str, str]] = Field(default_factory=dict)
    provenance: dict[str, str] = Field(default_factory=dict)
    status_eligibility: dict[str, bool] = Field(default_factory=dict)
    already_qualified: bool = False
    source_is_complete: bool = False
    start_week: str = ""
    end_week: str = ""
    interpretation: Literal["USER_PROVIDED_PLAN", "RETROSPECTIVE"] = "USER_PROVIDED_PLAN"
    assumption_version: str = Field(default="web-user-upload-v1", max_length=120)
    quantity_step: float = Field(default=0.0, ge=0)
    surge_pct: float = Field(default=10.0, ge=-100, le=1000)
    disruption_pct: float = Field(default=20.0, ge=0, le=100)
    disrupted_plants: list[str] = Field(default_factory=list, max_length=500)
    lost_sales_pct: float = Field(default=0.0, ge=0, le=100)
    assumptions: dict[str, Any] = Field(default_factory=dict)


@router.get("/schema")
def schema(demand_format: Literal["WEEKLY", "ORDER_LINES"] = Query(default="WEEKLY"),
           session: Session = Depends(get_session)) -> dict[str, Any]:
    """Datasets with their columns, the uploads kept in this session and the size limits."""
    return {"datasets": data_view.schema(demand_format), "uploads": data_view.uploads_view(_state(session)),
            "max_file_mb": data_view.MAX_FILE_BYTES // (1024 * 1024),
            "max_session_mb": data_view.MAX_SESSION_BYTES // (1024 * 1024)}


@router.get("/templates/{dataset}")
def template(dataset: str) -> Response:
    if dataset not in data_view.TEMPLATE_NAMES:
        raise HTTPException(status_code=404, detail="TEMPLATE_UNKNOWN")
    path = data_view.TEMPLATES / f"{dataset}.csv"
    return Response(path.read_bytes(), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{dataset}.csv"'})


@router.put("/uploads/{dataset}")
async def upload(dataset: str, request: Request, name: str = Query(default="upload.csv", max_length=200),
                 session: Session = Depends(require_csrf)) -> dict[str, Any]:
    """Store one CSV (the raw request body) for this session after it reads cleanly."""
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > data_view.MAX_FILE_BYTES:
        raise _refused(data_view.DataError("FILE_TOO_LARGE", max_mb=data_view.MAX_FILE_BYTES // (1024 * 1024)), 413)
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > data_view.MAX_FILE_BYTES:
            raise _refused(data_view.DataError("FILE_TOO_LARGE", max_mb=data_view.MAX_FILE_BYTES // (1024 * 1024)), 413)
    try:
        return data_view.store_upload(_state(session), dataset, name, bytes(body))
    except data_view.DataError as exc:
        raise _refused(exc, 413 if exc.code.endswith("TOO_LARGE") else 422) from None


@router.delete("/uploads/{dataset}")
def remove_upload(dataset: str, session: Session = Depends(require_csrf)) -> dict[str, Any]:
    (_state(session).get("uploads") or {}).pop(dataset, None)
    return {"uploads": data_view.uploads_view(_state(session))}


class InspectRequest(BaseModel):
    demand_format: Literal["WEEKLY", "ORDER_LINES"] = "WEEKLY"
    mappings: dict[str, dict[str, str]] = Field(default_factory=dict)


@router.post("/inspect")
def inspect(body: InspectRequest, session: Session = Depends(require_csrf)) -> dict[str, Any]:
    """Order-status values to classify, plants and the suggested horizon for the current mapping."""
    return data_view.inspect(_state(session), body.demand_format, body.mappings)


@router.post("/check")
def check(form: Form, session: Session = Depends(require_csrf)) -> dict[str, Any]:
    """Readiness check (READY / BLOCKED with reasons); nothing is written and nothing runs."""
    _, report = data_view.check(_state(session), form.model_dump())
    return {"report": data_view.json_safe(report)}


@router.post("/run")
def run(request: Request, form: Form, session: Session = Depends(require_csrf)) -> dict[str, Any]:
    """Check again and, when READY, run the plan as a job; the new plan replaces the session's plan."""
    state = _state(session)
    config, report = data_view.check(state, form.model_dump())
    if report.get("Status") != "READY":
        raise HTTPException(status_code=422, detail={"code": "DATA_BLOCKED", "params": {},
                                                     "report": data_view.json_safe(report)})
    root = _runtime_root(session)
    upload_dir = data_view.write_inputs(state, root, config)
    session.data.pop("cm_set", None)
    return {"job": _start(request, session, "plan", lambda: run_config(config, upload_dir, root, None)),
            "report": data_view.json_safe(report)}


@router.get("/run")
def published(session: Session = Depends(get_session)) -> dict[str, Any]:
    """The active run's identity and assumptions for the Data page (``_published_outputs``)."""
    plan = session.data.get("plan")
    if plan is None:
        return {"loaded": False}
    manifest = plan.manifest
    configuration = manifest.get("Configuration", {})
    return {"loaded": True, "run_id": plan.run_id, "data_mode": manifest.get("Data_Mode"),
            "assumption_version": configuration.get("assumption_version"),
            "interpretation": configuration.get("planning_interpretation"),
            "downloads": [name for name in DOWNLOADS if (plan.run_dir / name).is_file()],
            "details": data_view.json_safe({"Configuration": configuration, "Scope": manifest.get("Scope", {}),
                                            "Input_Validation": manifest.get("Input_Validation", {}),
                                            "Limitations": manifest.get("Limitations", [])})}


@router.get("/outputs/{filename}")
def download(filename: str, session: Session = Depends(get_session)) -> Response:
    """KPI results, allocation detail and the run record of the session's active run."""
    plan = session.data.get("plan")
    if plan is None:
        raise HTTPException(status_code=409, detail="NO_PLAN")
    if filename not in DOWNLOADS or not (plan.run_dir / filename).is_file():
        raise HTTPException(status_code=404, detail="OUTPUT_UNKNOWN")
    return Response((plan.run_dir / filename).read_bytes(), media_type=DOWNLOADS[filename],
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})
