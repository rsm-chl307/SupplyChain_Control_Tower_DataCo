"""Page endpoints: This week, Risks, Materials (view models of the loaded plan) and the countermeasure
simulation (W3), which republishes the plan through the engine like the live adjustment."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from api.deps import get_session, require_csrf
from api.plan import LoadedPlan, run_config
from api.routers.plan import _plan, _runtime_root, _start
from api.sessions import Session
from api.views import countermeasures as cm_view
from api.views import materials as materials_view
from api.views import risks as risks_view
from api.views import thisweek as thisweek_view
from src.planning_risk import RiskThresholds

router = APIRouter(prefix="/api/plan", tags=["pages"])


def _id():
    return Query(default=None, max_length=80)


def _week():
    return Query(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")


def _scenario_guard(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except KeyError:
        raise HTTPException(status_code=404, detail="SCENARIO_UNKNOWN") from None
    except (risks_view.ViewError, materials_view.MaterialsError) as exc:
        raise HTTPException(status_code=404, detail=exc.code) from None


def _thresholds(session: Session) -> RiskThresholds | None:
    return session.data.get("risk_thresholds")


# ---------------------------------------------------------------- This week

@router.get("/thisweek")
def this_week(scenario: str = Query(max_length=120), window: int = Query(default=thisweek_view.DEFAULT_WINDOW),
              session: Session = Depends(get_session)) -> dict[str, Any]:
    plan = _plan(session)
    if window not in thisweek_view.WINDOW_CHOICES:
        raise HTTPException(status_code=422, detail="WINDOW_INVALID")
    return _scenario_guard(thisweek_view.this_week, plan, scenario, window, thisweek_view.done_marks(session.data))


class DoneMark(BaseModel):
    scenario: str = Field(max_length=120)
    group: Literal["release", "expedite", "short", "bottleneck"]
    item: str = Field(max_length=200)
    done: bool


@router.post("/thisweek/done")
def mark_done(body: DoneMark, session: Session = Depends(require_csrf)) -> dict[str, Any]:
    """Session-only done mark (Streamlit keeps it in st.session_state; nothing is saved)."""
    plan: LoadedPlan = _plan(session)
    marks = thisweek_view.done_marks(session.data)
    key = (plan.run_id, body.scenario, body.group, body.item)
    if body.done:
        if len(marks) >= 5000:
            raise HTTPException(status_code=409, detail="TOO_MANY_MARKS")
        marks.add(key)
    else:
        marks.discard(key)
    return {"done": body.done}


# ---------------------------------------------------------------- Risks

@router.get("/risks")
def risks(scenario: str = Query(max_length=120), session: Session = Depends(get_session)) -> dict[str, Any]:
    return _scenario_guard(risks_view.risks, _plan(session), scenario, _thresholds(session))


class ThresholdForm(BaseModel):
    reset: bool = False
    values: dict[str, float] = Field(default_factory=dict)


@router.post("/risk-thresholds")
def set_thresholds(body: ThresholdForm, session: Session = Depends(require_csrf)) -> dict[str, Any]:
    """Custom At Risk / Watch criteria for this session (display analysis only; no re-planning)."""
    if body.reset:
        session.data.pop("risk_thresholds", None)
        return risks_view.thresholds_payload(RiskThresholds())
    try:
        limits = risks_view.thresholds_from_form(body.values)
    except (KeyError, ValueError, TypeError):
        raise HTTPException(status_code=422, detail="THRESHOLDS_INVALID") from None
    session.data["risk_thresholds"] = limits
    return risks_view.thresholds_payload(limits)


@router.get("/risks/allocation")
def allocation_detail(scenario: str = Query(max_length=120), session: Session = Depends(get_session)) -> list[dict[str, Any]]:
    return _scenario_guard(risks_view.allocation_detail, _plan(session), scenario)


@router.get("/risks/product")
def product(scenario: str = Query(max_length=120), product: str = Query(max_length=80),
            session: Session = Depends(get_session)) -> dict[str, Any]:
    return _scenario_guard(risks_view.product, _plan(session), scenario, product, _thresholds(session))


@router.get("/risks/plant")
def plant(scenario: str = Query(max_length=120), plant: str = Query(max_length=80),
          session: Session = Depends(get_session)) -> dict[str, Any]:
    return _scenario_guard(risks_view.plant, _plan(session), scenario, plant)


@router.get("/investigation")
def investigation(scenario: str = Query(max_length=120), plant: str | None = _id(), product: str | None = _id(), week: str | None = _week(),
                  evidence: bool = False, session: Session = Depends(get_session)) -> dict[str, Any]:
    entry = {"plant": plant, "product": product, "week": week}
    return _scenario_guard(risks_view.investigation, _plan(session), scenario, entry, evidence=evidence)


@router.get("/investigation/{name}.csv")
def investigation_csv(name: str, scenario: str = Query(max_length=120), plant: str | None = _id(), product: str | None = _id(),
                      week: str | None = _week(), session: Session = Depends(get_session)) -> Response:
    if not re.fullmatch(r"[a-z_]{1,40}", name):
        raise HTTPException(status_code=404, detail="EVIDENCE_UNKNOWN")
    entry = {"plant": plant, "product": product, "week": week}
    data = _scenario_guard(risks_view.evidence_csv, _plan(session), scenario, entry, name)
    return Response(data, media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="investigation_{name}.csv"'})


# ---------------------------------------------------------------- Materials

@router.get("/materials")
def materials(scenario: str = Query(max_length=120), supplier: str | None = Query(default=None, max_length=120),
              plant: str | None = _id(), material: str | None = _id(),
              span: int = Query(default=materials_view.DEFAULT_RANGE),
              session: Session = Depends(get_session)) -> dict[str, Any]:
    if span not in materials_view.RANGE_CHOICES:
        raise HTTPException(status_code=422, detail="RANGE_INVALID")
    return _scenario_guard(materials_view.materials, _plan(session), scenario, supplier, plant, material, span)


class PullIn(BaseModel):
    scenario: str = Field(max_length=120)
    po_id: str = Field(max_length=80)
    week: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")


@router.post("/countermeasures/pull-in")
def add_pull_in(body: PullIn, session: Session = Depends(require_csrf)) -> dict[str, Any]:
    """'Add to countermeasures' (buyer D7): records the lever; the simulation runs from the Scenarios page."""
    return _scenario_guard(materials_view.add_pull_in, _plan(session), session.data, body.scenario, body.po_id, body.week)


# ---------------------------------------------------------------- Countermeasure simulation (W3, WP-2)

def _cm_error(exc: cm_view.CountermeasureError) -> HTTPException:
    return HTTPException(status_code=422, detail={"code": f"CM_{exc.code.upper()}", "params": exc.params})


@router.get("/countermeasures")
def countermeasures(base: str | None = Query(default=None, max_length=120),
                    session: Session = Depends(get_session)) -> dict[str, Any]:
    """The Scenarios page panel: base choices, lever options, the active set and the comparison."""
    return cm_view.panel(_plan(session), session.data, base)


class Lever(BaseModel):
    base: str = Field(max_length=120)
    kind: Literal["Extra_Line_Hours", "Extra_Plant_Capacity", "PO_Arrival_Changes", "Priority_Changes"]
    line: str | None = Field(default=None, max_length=80)
    plant: str | None = Field(default=None, max_length=80)
    weeks: list[str] = Field(default_factory=list, max_length=60)
    hours: float | None = None
    capacity: float | None = None
    po: str | None = Field(default=None, max_length=80)
    week: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    product: str | None = Field(default=None, max_length=80)
    priority: int | None = None


@router.post("/countermeasures/levers")
def add_lever(body: Lever, session: Session = Depends(require_csrf)) -> dict[str, Any]:
    try:
        return _scenario_guard(cm_view.add, _plan(session), session.data, body.base, body.kind, body.model_dump())
    except cm_view.CountermeasureError as exc:
        raise _cm_error(exc) from None


class LeverRef(BaseModel):
    kind: Literal["Extra_Line_Hours", "Extra_Plant_Capacity", "PO_Arrival_Changes", "Priority_Changes"]
    index: int = Field(ge=0, le=10_000)


@router.post("/countermeasures/remove")
def remove_lever(body: LeverRef, session: Session = Depends(require_csrf)) -> dict[str, Any]:
    cm_view.remove_lever(session.data, body.kind, body.index)
    return cm_view.public_set(cm_view.current_set(session.data))


@router.post("/countermeasures/run")
def run_countermeasures(request: Request, session: Session = Depends(require_csrf)) -> dict[str, Any]:
    """Republish the plan with the fifth scenario '<Base>_Countermeasures' (a plan job)."""
    plan = _plan(session)
    if not plan.source:
        raise HTTPException(status_code=409, detail="NOT_RECALCULABLE")
    cm = cm_view.current_set(session.data)
    if cm_view.lever_count(cm) == 0:
        raise HTTPException(status_code=422, detail="CM_EMPTY")
    try:
        config = cm_view.attach(plan.source["config"], cm)
    except cm_view.CountermeasureError as exc:
        raise _cm_error(exc) from None
    root, source = _runtime_root(session), plan.source
    return _start(request, session, "countermeasures", lambda: run_config(config, Path(source["inputs_dir"]), root, source))


@router.post("/countermeasures/reset")
def reset_countermeasures(request: Request, session: Session = Depends(require_csrf)) -> dict[str, Any]:
    """Clear the set; a published countermeasure scenario is removed by re-running without it (a job)."""
    cm_view.reset(session.data)
    plan = _plan(session)
    if plan.source and any("Countermeasures" in d for d in plan.source["config"]["scenarios"]):
        root, source = _runtime_root(session), plan.source
        config = cm_view.attach(source["config"], None)
        return {"job": _start(request, session, "countermeasures",
                              lambda: run_config(config, Path(source["inputs_dir"]), root, source))}
    return {"job": None}
