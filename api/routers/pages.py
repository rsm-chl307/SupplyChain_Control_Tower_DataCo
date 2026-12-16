"""W2 page endpoints: This week, Risks and Materials (view models of the loaded plan; no planning)."""
from __future__ import annotations

import re
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

from api.deps import get_session, require_csrf
from api.plan import LoadedPlan
from api.routers.plan import _plan
from api.sessions import Session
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
              session: Session = Depends(get_session)) -> dict[str, Any]:
    return _scenario_guard(materials_view.materials, _plan(session), scenario, supplier, plant, material)


class PullIn(BaseModel):
    scenario: str = Field(max_length=120)
    po_id: str = Field(max_length=80)
    week: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")


@router.post("/countermeasures/pull-in")
def add_pull_in(body: PullIn, session: Session = Depends(require_csrf)) -> dict[str, Any]:
    """'Add to countermeasures' (buyer D7): records the lever only; the simulation runs in W3."""
    return _scenario_guard(materials_view.add_pull_in, _plan(session), session.data, body.scenario, body.po_id, body.week)


@router.get("/countermeasures")
def countermeasures(session: Session = Depends(get_session)) -> dict[str, Any]:
    cm = session.data.get("cm_set")
    return {"base": cm["base"], "count": materials_view.lever_count(cm), "levers": cm["levers"]} if cm else \
        {"base": None, "count": 0, "levers": {}}
