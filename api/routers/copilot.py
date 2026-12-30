"""Copilot endpoints: unlock, conversation, clarification and questions (run as jobs)."""
from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from api.copilot import service as copilot_service
from api.copilot.view import suggestions
from api.deps import get_session, require_csrf
from api.sessions import Session

router = APIRouter(prefix="/api/copilot", tags=["copilot"])
Locale = Literal["en", "zh-TW"]
Role = Literal["PLANNER", "BUYER"]


def _settings(request: Request):
    return request.app.state.copilot_settings()


def _plan_and_scenario(session: Session, scenario: str):
    plan = session.data.get("plan")
    if plan is None:
        raise HTTPException(status_code=409, detail="NO_PLAN")
    if scenario not in set(plan.outputs["performance"]["Scenario"].astype(str)):
        raise HTTPException(status_code=404, detail="SCENARIO_UNKNOWN")
    return plan


def _raise(exc: copilot_service.CopilotError):
    raise HTTPException(status_code=exc.status, detail=exc.code) from None


@router.get("")
def status(request: Request, role: Role = "PLANNER", locale: Locale = "zh-TW",
           session: Session = Depends(get_session)) -> dict[str, Any]:
    """Unlock state, the conversation for this plan and role, and the suggested questions."""
    settings = _settings(request)
    copilot = copilot_service.state(session.data)
    body: dict[str, Any] = {
        "configured": copilot_service.configured(settings),
        "real_enabled": settings.get("AI_REAL_PROVIDER_ENABLED") is True,
        "max_turns": copilot_service.MAX_CHAT_TURNS,
        "suggestions": suggestions(role, locale),
        **copilot_service.access(copilot, settings),
    }
    plan = session.data.get("plan")
    key = copilot_service.chat_key(plan, role) if plan is not None else None
    body["chat"] = copilot_service.chat(copilot, key) if body["unlocked"] and key else []
    body["history_count"] = len(copilot["history"].get(key, [])[-3:]) if body["unlocked"] and key else 0
    job = request.app.state.jobs.get(copilot.get("job", ""), session.id)
    body["job"] = job.public() if job is not None and job.status in ("queued", "running") else None
    return body


class UnlockRequest(BaseModel):
    password: str = Field(min_length=1, max_length=1024)


@router.post("/unlock")
def unlock(body: UnlockRequest, request: Request, session: Session = Depends(require_csrf)) -> dict[str, Any]:
    copilot = copilot_service.state(session.data)
    try:
        copilot_service.unlock(copilot, _settings(request), body.password)
    except copilot_service.CopilotError as exc:
        _raise(exc)
    return {"unlocked": True, "until": copilot["_ai_access_until"]}


@router.post("/lock")
def lock(session: Session = Depends(require_csrf)) -> dict[str, Any]:
    copilot_service.lock(copilot_service.state(session.data))
    return {"unlocked": False}


class ConversationRequest(BaseModel):
    role: Role
    scenario: str = Field(max_length=80)


@router.post("/new")
def new_conversation(body: ConversationRequest, session: Session = Depends(require_csrf)) -> dict[str, Any]:
    plan = _plan_and_scenario(session, body.scenario)
    copilot = copilot_service.state(session.data)
    copilot_service.new_conversation(copilot, copilot_service.chat_key(plan, body.role))
    return {"chat": []}


@router.post("/prepare")
def prepare(body: ConversationRequest, request: Request, session: Session = Depends(require_csrf)) -> dict[str, Any]:
    """Prepare the data for the next question while the user is still typing. Costs nothing and calls no AI."""
    plan = _plan_and_scenario(session, body.scenario)
    copilot = copilot_service.state(session.data)
    if not copilot_service.access(copilot, _settings(request))["unlocked"]:
        raise HTTPException(status_code=403, detail="ai_denied")
    if not copilot["lock"].locked():  # Otherwise a question or an earlier preparation is already building it.
        request.app.state.jobs.submit(session.id, "copilot_prepare",
                                      lambda: copilot_service.prepare(copilot, plan, body.scenario))
    return {"status": "started"}


class Choice(BaseModel):
    term_id: str = Field(max_length=40)
    option_id: str = Field(max_length=40)


class AskRequest(ConversationRequest):
    question: str = Field(min_length=1, max_length=500)
    locale: Locale = "zh-TW"
    clarify: Choice | None = None


@router.post("/ask")
def ask(body: AskRequest, request: Request, session: Session = Depends(require_csrf)) -> dict[str, Any]:
    """Clarify an ambiguous term first (no AI call); otherwise start the question as a job."""
    plan = _plan_and_scenario(session, body.scenario)
    settings = _settings(request)
    copilot = copilot_service.state(session.data)
    if not copilot_service.access(copilot, settings)["unlocked"]:
        raise HTTPException(status_code=403, detail="ai_denied")
    jobs = request.app.state.jobs
    running = jobs.get(copilot.get("job", ""), session.id)
    if running is not None and running.status in ("queued", "running"):
        raise HTTPException(status_code=409, detail="BUSY")
    key = copilot_service.chat_key(plan, body.role)
    if len(copilot_service.chat(copilot, key)) >= copilot_service.MAX_CHAT_TURNS:
        raise HTTPException(status_code=409, detail="CHAT_FULL")
    try:
        sent, prompt = copilot_service.clarification(
            copilot, key, body.question, body.clarify.model_dump() if body.clarify else None, body.locale)
    except copilot_service.CopilotError as exc:
        _raise(exc)
    if prompt is not None:
        return {"status": "clarify", "clarify": prompt}
    service, transport = request.app.state.copilot_service, request.app.state.copilot_transport
    job = jobs.submit(session.id, "copilot", lambda: copilot_service.ask(
        copilot, service, settings, plan, scenario=body.scenario, role=body.role, question=body.question,
        sent=sent, locale=body.locale, transport=transport))
    copilot["job"] = job.id
    return {"status": "job", "job": job.public()}
