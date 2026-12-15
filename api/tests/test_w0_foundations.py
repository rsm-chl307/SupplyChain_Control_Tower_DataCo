"""W0 tests for the web API: health, version, sessions, CSRF, jobs and headers."""
from __future__ import annotations

import time
import unittest

try:
    from fastapi import Depends
    from fastapi.testclient import TestClient
except ImportError:  # the Streamlit venv does not install the web API packages
    raise unittest.SkipTest("fastapi is not installed; use .venv-api") from None

from api.deps import CSRF_HEADER, require_csrf
from api.jobs import JobRunner
from api.main import create_app
from api.sessions import COOKIE_NAME, SessionStore, sign, unsign
from api.settings import Settings

ORIGIN = "http://localhost:5173"


def _app():
    app = create_app(Settings(session_secret=b"x" * 32, git_commit="abc1234"))

    @app.post("/api/_test/echo")
    def echo(session=Depends(require_csrf)):
        return {"ok": True}

    return app


def _wait(client, job_id, timeout=5.0):
    end = time.time() + timeout
    while time.time() < end:
        body = client.get(f"/api/jobs/{job_id}").json()
        if body["status"] in ("done", "failed"):
            return body
        time.sleep(0.02)
    raise AssertionError("job did not finish")


class SystemEndpoints(unittest.TestCase):
    def test_health_and_version(self):
        with TestClient(_app()) as client:
            self.assertEqual(client.get("/api/health").json(), {"status": "ok"})
            body = client.get("/api/version").json()
            self.assertEqual(body["commit"], "abc1234")
            self.assertEqual(body["engine_schema"], "sequential_v1")

    def test_engine_schema_matches_run_planning(self):
        from api.settings import REPO_ROOT
        source = (REPO_ROOT / "src" / "run_planning.py").read_text(encoding="utf-8")
        self.assertIn('"Schema_Version": "sequential_v1"', source)

    def test_security_headers(self):
        with TestClient(_app()) as client:
            headers = client.get("/api/health").headers
            self.assertEqual(headers["x-content-type-options"], "nosniff")
            self.assertEqual(headers["cache-control"], "no-store")


class Sessions(unittest.TestCase):
    def test_session_cookie_is_signed_and_reused(self):
        with TestClient(_app()) as client:
            first = client.get("/api/session")
            cookie = first.cookies.get(COOKIE_NAME)
            self.assertIsNotNone(cookie)
            self.assertIn("httponly", first.headers["set-cookie"].lower())
            second = client.get("/api/session")
            self.assertEqual(first.json()["csrf_token"], second.json()["csrf_token"])
            self.assertNotIn("set-cookie", second.headers)

    def test_tampered_cookie_starts_new_session(self):
        with TestClient(_app()) as client:
            token = client.get("/api/session").json()["csrf_token"]
            client.cookies.set(COOKIE_NAME, "forged.0000")
            self.assertNotEqual(client.get("/api/session").json()["csrf_token"], token)

    def test_sign_roundtrip(self):
        self.assertEqual(unsign(sign("abc", b"k"), b"k"), "abc")
        self.assertIsNone(unsign(sign("abc", b"k"), b"other"))
        self.assertIsNone(unsign("no-dot", b"k"))
        self.assertIsNone(unsign(None, b"k"))

    def test_store_expiry_and_cap(self):
        now = [0.0]
        store = SessionStore(ttl_seconds=10, max_sessions=2, clock=lambda: now[0])
        a = store.create()
        now[0] = 1
        b = store.create()
        now[0] = 2
        store.create()
        self.assertIsNone(store.get(a.id))  # least recently used dropped at the cap
        now[0] = 20
        self.assertIsNone(store.get(b.id))  # idle expiry
        self.assertEqual(len(store), 0)

    def test_deployed_settings_require_secret(self):
        import os
        from unittest import mock
        with mock.patch.dict(os.environ, {"WEB_COOKIE_SECURE": "1", "WEB_SESSION_SECRET": "short"}):
            with self.assertRaises(RuntimeError):
                Settings.from_env()
        with mock.patch.dict(os.environ, {"WEB_COOKIE_SECURE": "1", "WEB_SESSION_SECRET": "s" * 40,
                                          "WEB_ORIGINS": "https://a.example/, https://b.example"}):
            settings = Settings.from_env()
            self.assertEqual(settings.cookie_samesite, "none")
            self.assertEqual(settings.web_origins, ("https://a.example", "https://b.example"))


class Csrf(unittest.TestCase):
    def test_post_needs_session_and_token(self):
        with TestClient(_app()) as client:
            self.assertEqual(client.post("/api/_test/echo").status_code, 401)
            token = client.get("/api/session").json()["csrf_token"]
            self.assertEqual(client.post("/api/_test/echo").status_code, 403)
            self.assertEqual(client.post("/api/_test/echo", headers={CSRF_HEADER: "wrong"}).status_code, 403)
            ok = client.post("/api/_test/echo", headers={CSRF_HEADER: token, "Origin": ORIGIN})
            self.assertEqual(ok.status_code, 200)

    def test_foreign_origin_rejected(self):
        with TestClient(_app()) as client:
            token = client.get("/api/session").json()["csrf_token"]
            bad = client.post("/api/_test/echo", headers={CSRF_HEADER: token, "Origin": "https://evil.example"})
            self.assertEqual(bad.status_code, 403)

    def test_cors_allows_only_web_origin(self):
        with TestClient(_app()) as client:
            ok = client.options("/api/session", headers={"Origin": ORIGIN, "Access-Control-Request-Method": "GET"})
            self.assertEqual(ok.headers.get("access-control-allow-origin"), ORIGIN)
            bad = client.options("/api/session", headers={"Origin": "https://evil.example",
                                                          "Access-Control-Request-Method": "GET"})
            self.assertNotIn("access-control-allow-origin", bad.headers)


class Jobs(unittest.TestCase):
    def test_job_runs_and_is_private(self):
        app = _app()
        with TestClient(app) as client, TestClient(app) as other:
            client.get("/api/session")
            owner = unsign(client.cookies.get(COOKIE_NAME), b"x" * 32)
            job = app.state.jobs.submit(owner, "demo", lambda: {"value": 42})
            self.assertEqual(_wait(client, job.id)["result"], {"value": 42})
            other.get("/api/session")
            self.assertEqual(other.get(f"/api/jobs/{job.id}").status_code, 404)

    def test_failed_job_hides_details(self):
        app = _app()
        with TestClient(app) as client:
            client.get("/api/session")
            owner = unsign(client.cookies.get(COOKIE_NAME), b"x" * 32)

            def boom():
                raise ValueError("secret path /etc/x")

            with self.assertLogs("api.jobs", level="ERROR"):
                job = app.state.jobs.submit(owner, "demo", boom)
                body = _wait(client, job.id)
            self.assertEqual(body["status"], "failed")
            self.assertEqual(body["error"], "JOB_FAILED")
            self.assertNotIn("secret", str(body))

    def test_runner_standalone(self):
        runner = JobRunner(1)
        job = runner.submit("s", "k", lambda: 1)
        for _ in range(250):
            if job.status == "done":
                break
            time.sleep(0.02)
        self.assertEqual(job.result, 1)
        self.assertIsNone(runner.get(job.id, "other"))
        runner.shutdown()


if __name__ == "__main__":
    unittest.main()
