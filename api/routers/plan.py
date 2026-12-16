"""Plan endpoints: load the demo, recalculate, and the Overview / Scenarios view models."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from api.deps import get_session, require_csrf
from api.plan import LoadedPlan, PlanError, build_live_config, current_settings, new_runtime_root, run_config, run_demo
from api.sessions import Session
from api.views.common import scenario_kpis, stress_order
from api.views.overview import overview
from api.views.scenarios import scenarios, tradeoff, tradeoff_csv

router = APIRouter(prefix="/api/plan", tags=["plan"])


def _runtime_root(session: Session) -> Path:
    if "runtime" not in session.data:
        session.data["runtime"] = new_runtime_root()
    return Path(session.data["runtime"].name)


def _plan(session: Session) -> LoadedPlan:
    plan = session.data.get("plan")
    if plan is None:
        raise HTTPException(status_code=409, detail="NO_PLAN")
    return plan


def _start(request: Request, session: Session, kind: str, fn) -> dict[str, Any]:
    """One plan job per session at a time; a second request returns the running job."""
    jobs = request.app.state.jobs
    running = jobs.get(session.data.get("plan_job", ""), session.id)
    if running is not None and running.status in ("queued", "running"):
        return running.public()

    def work():
        plan = fn()
        session.data["plan"] = plan
        return {"run_id": plan.run_id}

    job = jobs.submit(session.id, kind, work)
    session.data["plan_job"] = job.id
    return job.public()


@router.get("")
def plan_summary(session: Session = Depends(get_session)) -> dict[str, Any]:
    """The loaded plan: run id, scenarios, horizon and live-adjustment settings."""
    plan = session.data.get("plan")
    if plan is None:
        return {"loaded": False}
    manifest = plan.manifest
    summary = scenario_kpis(plan.outputs["performance"])
    return {
        "loaded": True,
        "run_id": plan.run_id,
        "data_mode": manifest.get("Data_Mode"),
        "planning_model": manifest.get("Planning_Model"),
        "horizon": manifest.get("Scope", {}).get("Planning_Horizon"),
        "scenarios": stress_order(summary.Scenario),
        "live": current_settings(plan.source) if plan.source else None,
        "has_materials": bool(plan.extra and "material_results" in plan.extra),
    }


@router.post("/demo")
def load_demo(request: Request, which: str = Query(default="extended", pattern="^(extended|small)$"),
              session: Session = Depends(require_csrf)) -> dict[str, Any]:
    root = _runtime_root(session)
    session.data.pop("cm_set", None)  # levers name lines, POs and products of the previous data
    return _start(request, session, "plan", lambda: run_demo(root, which))


class LiveSettings(BaseModel):
    demand_pct: float = Field(ge=-50, le=100)
    capacity_pct: float = Field(ge=-100, le=0)
    lost_pct: float = Field(ge=0, le=100)


@router.post("/recalculate")
def recalculate(body: LiveSettings, request: Request, session: Session = Depends(require_csrf)) -> dict[str, Any]:
    plan = _plan(session)
    if not plan.source:
        raise HTTPException(status_code=409, detail="NOT_RECALCULABLE")
    try:
        config = build_live_config(plan.source, body.demand_pct, body.capacity_pct, body.lost_pct)
    except PlanError as exc:
        raise HTTPException(status_code=422, detail=exc.code) from None
    root, source = _runtime_root(session), plan.source
    return _start(request, session, "recalculate",
                  lambda: run_config(config, Path(source["inputs_dir"]), root, source))


@router.get("/overview")
def overview_view(scenario: str = Query(max_length=80), session: Session = Depends(get_session)) -> dict[str, Any]:
    plan = _plan(session)
    try:
        return overview(plan, scenario, session.data.get("risk_thresholds"))
    except KeyError:
        raise HTTPException(status_code=404, detail="SCENARIO_UNKNOWN") from None


@router.get("/scenarios")
def scenarios_view(session: Session = Depends(get_session)) -> dict[str, Any]:
    return scenarios(_plan(session))


class TradeoffRequest(BaseModel):
    reference: str = Field(max_length=80)
    candidate: str = Field(max_length=80)
    priorities: list[int] = Field(default_factory=list, max_length=3)


@router.post("/tradeoff")
def tradeoff_view(body: TradeoffRequest, session: Session = Depends(require_csrf)) -> dict[str, Any]:
    try:
        return tradeoff(_plan(session), body.reference, body.candidate, body.priorities)
    except PlanError as exc:
        raise HTTPException(status_code=422, detail=exc.code) from None


@router.get("/tradeoff/{name}.csv")
def tradeoff_download(name: str, reference: str = Query(max_length=80), candidate: str = Query(max_length=80),
                      priorities: list[int] = Query(default_factory=list),
                      session: Session = Depends(get_session)) -> Response:
    try:
        filename, data = tradeoff_csv(_plan(session), reference, candidate, priorities, name)
    except PlanError as exc:
        raise HTTPException(status_code=422, detail=exc.code) from None
    return Response(data, media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})
