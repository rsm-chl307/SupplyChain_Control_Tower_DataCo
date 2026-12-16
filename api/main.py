"""FastAPI application factory for the web app (docs/web_app/SCOPE.md, W0).

Run locally:  .venv-api/bin/uvicorn api.main:app --reload --port 8000
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from api.deps import CSRF_HEADER
from api.jobs import JobRunner
from api.copilot.service import env_settings
from api.routers import copilot, data, guide, jobs, pages, plan, system
from src.ai_copilot.cloud_ai_service import CloudAIService
from api.sessions import SessionStore
from api.settings import API_VERSION, Settings

_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "Cache-Control": "no-store",
}


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the API with its own session store and job runner."""
    settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield
        app.state.jobs.shutdown()

    deployed = settings.cookie_secure
    app = FastAPI(title="Control Tower API", version=API_VERSION, lifespan=lifespan,
                  docs_url=None if deployed else "/api/docs", redoc_url=None,
                  openapi_url=None if deployed else "/api/openapi.json")
    app.state.settings = settings
    app.state.sessions = SessionStore(settings.session_ttl_seconds, settings.max_sessions)
    app.state.jobs = JobRunner(settings.job_workers)
    # Copilot: settings are read from the environment on each call; the service holds only process-local
    # limits (daily and monthly budget). Tests replace the settings and the model transport here.
    app.state.copilot_settings = env_settings
    app.state.copilot_service = CloudAIService()
    app.state.copilot_transport = None

    app.add_middleware(
        CORSMiddleware, allow_origins=list(settings.web_origins), allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE"], allow_headers=["Content-Type", CSRF_HEADER],
    )

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        for key, value in _SECURITY_HEADERS.items():
            response.headers.setdefault(key, value)
        return response

    app.include_router(system.router)
    app.include_router(jobs.router)
    app.include_router(plan.router)
    app.include_router(pages.router)
    app.include_router(guide.router)
    app.include_router(data.router)
    app.include_router(copilot.router)
    return app


app = create_app()
