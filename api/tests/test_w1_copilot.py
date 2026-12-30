"""W1 Copilot API (docs/web_app/SCOPE.md §5 W1, done criterion 3 "Copilot parity").

Offline: a scripted model transport answers, the network is blocked, and the settings are test-only values.
The checks themselves are the unchanged src.ai_copilot modules; these tests cover the web plumbing around
them (unlock and lockout, clarification, verified answers, refusal feedback, not-sent errors, chat limits).
"""
from __future__ import annotations

import json
import socket
import time
import unittest
from unittest.mock import patch

try:
    from fastapi.testclient import TestClient
except ModuleNotFoundError:  # The Streamlit venv has no FastAPI; the web API venv runs these tests.
    raise unittest.SkipTest("fastapi is not installed")

from api.copilot import service as copilot_service, view
from api.main import create_app
from api.sessions import COOKIE_NAME, unsign
from api.settings import Settings
from src.ai_copilot.cloud_access import password_verifier
from src.ai_copilot.cloud_ai_service import CloudAIService
from src.ai_copilot.cloud_question import CloudHTTPResponse

PASSWORD = "test-only-password"
FAKE_KEY = "sk-test-only-" + "c" * 40
ORIGIN = "http://localhost:5173"


def _settings() -> dict:
    salt = bytes(range(32))
    return {
        "AI_ACCESS_SALT_HEX": salt.hex(),
        "AI_ACCESS_SCRYPT_HEX": password_verifier(PASSWORD, salt).hex(),
        "AI_REAL_PROVIDER_ENABLED": True, "AI_MODEL_ID": "gpt-6-luna",
        "AI_PRICE_MODEL_ID": "gpt-6-luna", "AI_PRICE_INPUT_USD_PER_MILLION": "0.10",
        "AI_PRICE_OUTPUT_USD_PER_MILLION": "0.50", "AI_SESSION_ESTIMATED_USD_LIMIT": "0.35",
        "OPENAI_API_KEY": FAKE_KEY,
    }


def _response(output, n):
    body = {"object": "response", "status": "completed", "model": "gpt-6-luna", "id": f"resp_web{n}",
            "output": output, "usage": {"input_tokens": 100, "output_tokens": 20, "total_tokens": 120}}
    return CloudHTTPResponse(200, json.dumps(body).encode(), f"req_web{n}")


def _message(text):
    return {"type": "message", "role": "assistant", "status": "completed",
            "content": [{"type": "output_text", "text": text}]}


def _answer(body, insight="This suggests the plan needs attention.",
            fact="Verified synthetic Planning evidence is shown."):
    """A valid v2 answer citing the first field of the first record of every tool result."""
    facts = []
    for item in body["input"]:
        if item.get("type") != "function_call_output":
            continue
        result = json.loads(item["output"])
        if result.get("status") == "NOT_AVAILABLE":
            continue
        record = result["records"][0]
        field = next(iter(record["values"]))
        facts.append({"id": len(facts) + 1, "source_ref": record["source_ref"], "field": field})
    return {"answer_status": "ANSWERED", "facts": facts,
            "segments": [{"type": "FACT", "text": fact,
                          "fact_ids": [f["id"] for f in facts]},
                         {"type": "INSIGHT", "text": insight, "fact_ids": []}]}


class Transport:
    """First turn reads the service section; the next turn answers (``insight`` may break the checks)."""

    def __init__(self, insight="This suggests the plan needs attention.",
                 fact="Verified synthetic Planning evidence is shown."):
        self.payloads: list[dict] = []
        self.insight, self.fact = insight, fact

    def create(self, payload, *, api_key, timeout_seconds):
        assert api_key == FAKE_KEY
        body = json.loads(payload)
        self.payloads.append(body)
        n = len(self.payloads)
        if any(item.get("type") == "function_call_output" for item in body["input"]):
            return _response([_message(json.dumps(_answer(body, self.insight, self.fact)))], n)
        call = {"type": "function_call", "name": "read_planning_section", "call_id": f"call_{n}",
                "arguments": json.dumps({"section": "service_analysis", "product_id": None, "plant_id": None,
                                         "week": None})}
        return _response([{"type": "reasoning", "id": f"rs_{n}", "summary": []}, call], n)


class CopilotApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app(Settings(git_commit="test"))
        cls.app.state.copilot_settings = _settings
        cls.client = TestClient(cls.app, headers={"Origin": ORIGIN})
        cls.client.__enter__()
        cls.csrf = cls.client.get("/api/session").json()["csrf_token"]
        job = cls.client.post("/api/plan/demo", headers={"X-CSRF-Token": cls.csrf}).json()
        cls.wait(cls.client, job)

    @classmethod
    def tearDownClass(cls):
        copilot_service.close_context(cls.session(cls.client).data.get("copilot", {}))
        cls.client.__exit__(None, None, None)

    @classmethod
    def session(cls, client):
        return cls.app.state.sessions.get(unsign(client.cookies.get(COOKIE_NAME),
                                                 cls.app.state.settings.session_secret))

    @staticmethod
    def wait(client, job, timeout=180):
        deadline = time.time() + timeout
        while job["status"] in ("queued", "running"):
            if time.time() > deadline:
                raise AssertionError("job timed out")
            time.sleep(0.2)
            job = client.get(f"/api/jobs/{job['id']}").json()
        return job

    def setUp(self):
        network = patch.object(socket.socket, "connect", side_effect=AssertionError("No network"))
        network.start()
        self.addCleanup(network.stop)
        self.app.state.copilot_service = CloudAIService()  # Fresh process limits for each test.
        self.app.state.copilot_transport = Transport()
        self.app.state.copilot_settings = _settings
        self.post("/api/copilot/lock")

    def post(self, path, body=None, client=None, csrf=None):
        client = client or self.client
        return client.post(path, json=body or {}, headers={"X-CSRF-Token": csrf or self.csrf})

    def unlock(self):
        self.assertEqual(self.post("/api/copilot/unlock", {"password": PASSWORD}).status_code, 200)

    def ask(self, question="How is service in this plan?", **extra):
        body = {"role": "PLANNER", "scenario": "Baseline", "question": question, "locale": "en", **extra}
        response = self.post("/api/copilot/ask", body)
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()
        if data["status"] == "job":
            data["job"] = self.wait(self.client, data["job"])
        return data

    def status(self, **params):
        return self.client.get("/api/copilot", params={"locale": "en", **params}).json()

    # -- unlock gate ----------------------------------------------------------------------------

    def test_locked_by_default_and_no_question_without_unlock(self):
        status = self.status()
        self.assertEqual((status["configured"], status["unlocked"], status["chat"]), (True, False, []))
        self.assertEqual(len(status["suggestions"]), 4)
        response = self.post("/api/copilot/ask", {"role": "PLANNER", "scenario": "Baseline", "question": "Hi"})
        self.assertEqual((response.status_code, response.json()["detail"]), (403, "ai_denied"))

    def test_unconfigured_password_is_reported(self):
        self.app.state.copilot_settings = lambda: {}
        self.assertFalse(self.status()["configured"])
        response = self.post("/api/copilot/unlock", {"password": PASSWORD})
        self.assertEqual((response.status_code, response.json()["detail"]), (503, "ai_unconfigured"))

    def test_five_wrong_passwords_lock_the_session(self):
        client = TestClient(self.app, headers={"Origin": ORIGIN})
        csrf = client.get("/api/session").json()["csrf_token"]
        codes = [self.post("/api/copilot/unlock", {"password": "wrong"}, client, csrf).json()["detail"]
                 for _ in range(5)]
        self.assertEqual(codes, ["ai_denied"] * 4 + ["ai_locked"])
        response = self.post("/api/copilot/unlock", {"password": PASSWORD}, client, csrf)
        self.assertEqual((response.status_code, response.json()["detail"]), (423, "ai_locked"))
        self.assertTrue(client.get("/api/copilot").json()["locked"])
        self.assertNotIn(PASSWORD, json.dumps(self.session(client).data["copilot"], default=str))

    def test_unlock_requires_csrf(self):
        response = self.client.post("/api/copilot/unlock", json={"password": PASSWORD})
        self.assertEqual(response.status_code, 403)

    # -- answers ----------------------------------------------------------------------------------

    def test_verified_answer_with_sources_from_the_plan(self):
        self.unlock()
        data = self.ask()
        self.assertEqual(data["job"]["status"], "done", data)
        entry = data["job"]["result"]["entry"]
        answer = entry["answer"]
        self.assertEqual(answer["status"], "ANSWERED")
        self.assertEqual([p["type"] for p in answer["parts"]], ["FACT", "INSIGHT"])
        self.assertTrue(answer["has_data"])
        self.assertEqual(answer["fact_count"], 1)
        self.assertEqual(answer["sources"][0]["section"], "service_analysis")
        # The cited value equals the tool result the model read.
        result = json.loads(next(item["output"] for item in self.app.state.copilot_transport.payloads[-1]["input"]
                                 if item.get("type") == "function_call_output"))
        record = result["records"][0]
        field, value = next(iter(record["values"].items()))
        self.assertIn(f"{field}: ", answer["sources"][0]["lines"][0])
        self.assertIn("Context ", answer["technical"][0])
        self.assertEqual(entry["scenario"], "Baseline")
        self.assertEqual((entry["view_target"]["open"], entry["view_target"]["params"]["scenario"]), (True, "Baseline"))
        status = self.status()
        self.assertEqual(len(status["chat"]), 1)
        self.assertEqual(status["history_count"], 1)

    def test_follow_up_sends_the_short_history(self):
        self.unlock()
        self.ask()
        time.sleep(1.1)  # The pacing guard rejects questions less than a second apart.
        self.ask("And what about backlog?")
        first = self.app.state.copilot_transport.payloads[2]
        self.assertIn("conversation_history", json.dumps(first))
        self.assertEqual(len(self.status()["chat"]), 2)

    def test_data_is_prepared_before_the_question_without_calling_the_ai(self):
        body = {"role": "PLANNER", "scenario": "Baseline"}
        self.assertEqual(self.post("/api/copilot/prepare", body).status_code, 403)
        self.unlock()
        copilot = self.session(self.client).data["copilot"]
        self.assertEqual(self.post("/api/copilot/prepare", body).status_code, 200)
        deadline = time.time() + 60
        while not copilot.get("ctx") and time.time() < deadline:
            time.sleep(0.2)
        prepared = copilot["ctx"]
        self.assertEqual(self.app.state.copilot_transport.payloads, [])
        self.ask()
        self.assertIs(copilot["ctx"], prepared)

    def test_conversation_goes_on_in_another_scenario(self):
        self.unlock()
        self.ask()
        time.sleep(1.1)
        entry = self.ask("How is service here?", scenario="Demand_Surge")["job"]["result"]["entry"]
        self.assertEqual((entry["scenario"], entry["view_target"]["params"]["scenario"]), ("Demand_Surge",) * 2)
        self.assertEqual([turn["scenario"] for turn in self.status()["chat"]], ["Baseline", "Demand_Surge"])
        self.assertIn("conversation_history", json.dumps(self.app.state.copilot_transport.payloads[2]))

    def test_ambiguous_term_is_clarified_before_the_ai_is_called(self):
        self.unlock()
        data = self.ask("Which products are out of stock?")
        self.assertEqual(data["status"], "clarify")
        self.assertEqual(data["clarify"]["term_id"], "STOCKOUT")
        self.assertEqual(data["clarify"]["default"], "BOTH")
        self.assertEqual(self.app.state.copilot_transport.payloads, [])  # No AI call to ask.
        data = self.ask("Which products are out of stock?", clarify={"term_id": "STOCKOUT", "option_id": "ENDING"})
        self.assertEqual(data["status"], "job")
        sent = json.dumps(self.app.state.copilot_transport.payloads[0], ensure_ascii=False)
        self.assertIn("Meaning chosen by the user", sent)
        self.assertEqual(self.status()["chat"][0]["question"], "Which products are out of stock?")
        time.sleep(1.1)
        again = self.ask("Any other stock-outs?")  # Answered once: not asked again in this conversation.
        self.assertEqual(again["status"], "job")
        bad = self.post("/api/copilot/ask", {"role": "PLANNER", "scenario": "Baseline", "question": "x",
                                             "clarify": {"term_id": "STOCKOUT", "option_id": "NOPE"}})
        self.assertEqual(bad.status_code, 422)

    def test_unverifiable_interpretation_is_dropped_with_a_note(self):
        self.unlock()
        self.app.state.copilot_transport = Transport(insight="Service fell to 12.5 percent last year.")
        answer = self.ask("Explain service risk.")["job"]["result"]["entry"]["answer"]
        self.assertEqual((answer["status"], answer["notes"]), ("PARTIAL", ["ai_repair_dropped"]))
        self.assertNotIn("12.5", json.dumps(answer))

    def test_refused_answer_shows_feedback_without_the_ai_text(self):
        self.unlock()
        self.app.state.copilot_transport = Transport(fact="Service fell to 12.5 percent last year.",
                                                     insight="Service fell to 12.5 percent last year.")
        data = self.ask("Explain service risk.")
        entry = data["job"]["result"]["entry"]
        self.assertNotIn("answer", entry)
        self.assertIn("could not be checked", entry["error"])
        refusal = entry["refusal"]
        self.assertEqual(refusal["kind"], "ai_check")
        self.assertTrue(refusal["ref"])
        self.assertEqual(len(refusal["tips"]), 3)
        self.assertTrue(1 <= len(refusal["suggestions"]) <= 3)
        self.assertNotIn("12.5", json.dumps(entry))
        self.assertEqual(len(self.status()["chat"]), 1)  # A refusal is a chat turn.
        # Owner decision 2026-12-16 (O1-O3, O6, O7): the cause type and the system's reading of the question.
        self.assertEqual(refusal["cause"], "ai_error")
        self.assertEqual(refusal["reading"]["metric"], "UNSPECIFIED")  # "service risk" names no catalog metric
        self.assertEqual(refusal["reading"]["period"], "HORIZON")
        self.assertIsNone(refusal["reading"]["mismatch"])
        self.assertTrue(refusal["retried"])

    def test_refused_question_stays_in_the_history_without_the_ai_text(self):
        self.unlock()
        good = self.app.state.copilot_transport
        self.app.state.copilot_transport = Transport(fact="Service fell to 12.5 percent last year.",
                                                     insight="Service fell to 12.5 percent last year.")
        self.assertIn("error", self.ask("Explain service risk under demand surge.")["job"]["result"]["entry"])
        self.assertEqual(self.status()["history_count"], 1)
        self.app.state.copilot_transport = good
        time.sleep(1.1)
        self.ask("And which week is the worst?")
        sent = json.loads(next(item["content"] for item in good.payloads[0]["input"] if item.get("role") == "user"))
        self.assertEqual(sent["conversation_history"], [
            {"question": "Explain service risk under demand surge.", "answer": view.NO_ANSWER_SUMMARY}])

    def test_history_holds_the_last_three_questions(self):
        history = []
        for number in range(5):
            history = view.remember(history, f"q{number}")
        self.assertEqual([item["question"] for item in history], ["q2", "q3", "q4"])
        self.assertEqual({item["summary"] for item in history}, {view.NO_ANSWER_SUMMARY})

    def test_not_sent_errors_are_not_chat_turns(self):
        self.unlock()
        settings = _settings()
        settings["AI_REAL_PROVIDER_ENABLED"] = False
        self.app.state.copilot_settings = lambda: settings
        result = self.ask()["job"]["result"]
        self.assertEqual((result["kind"], result["code"]), ("not_sent", "CONFIGURATION_UNAVAILABLE"))
        self.assertEqual(result["message"], "AI is not set up; planning is still available.")
        self.assertEqual(self.status()["chat"], [])
        self.assertEqual(self.status()["history_count"], 0)

    def test_chat_limit_and_new_conversation(self):
        self.unlock()
        copilot = self.session(self.client).data["copilot"]
        plan = self.session(self.client).data["plan"]
        key = copilot_service.chat_key(plan, "PLANNER")
        copilot["chat"][key] = [{"question": f"q{i}", "error": "x", "refusal": None} for i in range(10)]
        response = self.post("/api/copilot/ask", {"role": "PLANNER", "scenario": "Baseline", "question": "q"})
        self.assertEqual((response.status_code, response.json()["detail"]), (409, "CHAT_FULL"))
        self.assertEqual(self.status(role="BUYER")["chat"], [])  # Conversations are per role.
        self.post("/api/copilot/new", {"role": "PLANNER", "scenario": "Baseline"})
        self.assertEqual(self.status()["chat"], [])

    def test_lock_clears_the_conversation(self):
        self.unlock()
        self.ask()
        self.assertEqual(len(self.status()["chat"]), 1)
        self.post("/api/copilot/lock")
        self.unlock()
        self.assertEqual(self.status()["chat"], [])

    def test_unknown_scenario_and_role(self):
        self.unlock()
        response = self.post("/api/copilot/ask", {"role": "PLANNER", "scenario": "Nope", "question": "q"})
        self.assertEqual(response.status_code, 404)
        response = self.post("/api/copilot/ask", {"role": "ADMIN", "scenario": "Baseline", "question": "q"})
        self.assertEqual(response.status_code, 422)

    def test_env_settings_types(self):
        env = {"AI_REAL_PROVIDER_ENABLED": "true", "AI_PROCESS_DAILY_QUESTION_LIMIT": "40",
               "AI_MODEL_ID": "gpt-6-luna"}
        with patch.dict("os.environ", env, clear=True):
            settings = copilot_service.env_settings()
        self.assertIs(settings["AI_REAL_PROVIDER_ENABLED"], True)
        self.assertEqual(settings["AI_PROCESS_DAILY_QUESTION_LIMIT"], 40)
        with patch.dict("os.environ", {}, clear=True):
            self.assertEqual(copilot_service.env_settings(), {"AI_REAL_PROVIDER_ENABLED": False})


if __name__ == "__main__":
    unittest.main()
