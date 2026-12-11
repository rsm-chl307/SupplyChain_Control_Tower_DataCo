"""Stage 7 WP7.2: Cloud tool-calling Copilot path with fake HTTPS transports only."""
import json
import socket
import unittest
from unittest.mock import patch

from src.ai_brief.workflow import prepare_brief
from src.ai_copilot import cloud_ai_service as service_module
from src.ai_copilot.cloud_access import authenticate_ai_access, password_verifier
from src.ai_copilot.cloud_ai_service import CloudAIRejected, CloudAIService
from src.ai_copilot.cloud_question import CloudHTTPResponse
from src.ai_copilot.metric_catalog import effective_depth
from src.synthetic_context import SyntheticHarness

FAKE_KEY = "sk-test-only-" + "a" * 40
QUESTIONS = {
    "PLANNER": "What is the verified service-level risk for the active Baseline?",
    "BUYER": "What inventory shortage needs Buyer attention?",
}


def _response(output, n, usage=(100, 20)):
    body = {"object": "response", "status": "completed", "model": "gpt-6-luna",
            "id": f"resp_fake{n}", "output": output,
            "usage": {"input_tokens": usage[0], "output_tokens": usage[1],
                      "total_tokens": usage[0] + usage[1]}}
    return CloudHTTPResponse(200, json.dumps(body).encode(), f"req_fake{n}")


class FakeTransport:
    """Scripted Responses API: selection returns a call, explanation copies facts."""

    def __init__(self, call=None, *, explanation=None, status=None, error_code=None,
                 raises=None, no_call_text=None, status_v2="ANSWERED"):
        self.call = call
        self.status_v2 = status_v2
        self.explanation = explanation
        self.status = status
        self.error_code = error_code
        self.raises = raises
        self.no_call_text = no_call_text
        self.payloads = []
        self.keys = []

    def create(self, payload, *, api_key, timeout_seconds):
        self.payloads.append(json.loads(payload))
        self.keys.append(api_key)
        n = len(self.payloads)
        if self.raises is not None:
            raise self.raises
        if self.status is not None:
            body = json.dumps({"error": {"type": "x", "code": self.error_code, "param": None}})
            return CloudHTTPResponse(self.status, body.encode(), f"req_fake{n}")
        body = self.payloads[-1]
        # Coverage redesign Q7: answer turns may also offer tools; the fake calls a tool only on the first turn.
        if not any(item.get("type") == "function_call_output" for item in body["input"]):
            if self.no_call_text is not None:
                return _response([{"type": "message", "role": "assistant", "status": "completed",
                                   "content": [{"type": "output_text", "text": self.no_call_text}]}], n)
            name, args = self.call
            return _response([{"type": "reasoning", "id": "rs_fake", "summary": []},
                              {"type": "function_call", "name": name, "call_id": "call_fake",
                               "arguments": json.dumps(args), "status": "completed"}], n)
        result = json.loads(body["input"][-1]["output"])
        record = result["records"][0]
        v2 = body["text"]["format"]["name"] == "local_tool_explanation_v2"
        items = list(record["values"].items()) if v2 else [next(iter(record["values"].items()))]
        facts = [{"tool_name": result["tool_name"], "scenario_id": result["scenario_id"],
                  "source_ref": record["source_ref"], "field": field, "value": value}
                 for field, value in items]
        proposed = {"summary": "Verified synthetic Planning evidence is shown.", "facts": facts}
        if self.explanation is not None:
            self.explanation(proposed)
        if v2:
            # Stage 8 structured answer: the same content as FACT/INSIGHT(/RECOMMENDATION)
            # segments, sized to the depth tier the request carries.
            payload = json.loads(body["input"][0]["content"])
            depth = effective_depth(payload["answer_depth"], result["tool_name"],
                                    result.get("section"))
            ids = list(range(1, len(proposed["facts"]) + 1))
            segments = [{"type": "FACT", "text": proposed["summary"], "fact_ids": ids},
                        {"type": "INSIGHT", "text": "This suggests the plan needs attention.",
                         "fact_ids": []}]
            if depth == "DECISION":
                segments.append({"type": "RECOMMENDATION",
                                 "text": "Consider reviewing capacity with the planning team.",
                                 "fact_ids": []})
            # Coverage redesign Q5 (2026-12-08): the model cites only source_ref and field.
            proposed = {"answer_status": self.status_v2, "segments": segments,
                        "facts": [{"id": i, "source_ref": fact["source_ref"], "field": fact["field"]}
                                  for i, fact in zip(ids, proposed["facts"])]}
        return _response([{"type": "reasoning", "id": "rs_fake2", "summary": []},
                          {"type": "message", "role": "assistant", "status": "completed",
                           "content": [{"type": "output_text", "text": json.dumps(proposed)}]}], n,
                         usage=(150, 60))


class CloudToolServiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.harness = SyntheticHarness()
        cls.review = prepare_brief(cls.harness, cls.harness.issue("Baseline")).review

    @classmethod
    def tearDownClass(cls):
        cls.harness.close()

    def setUp(self):
        network = patch.object(socket.socket, "connect", side_effect=AssertionError("No network"))
        network.start()
        self.addCleanup(network.stop)
        salt = bytes(range(32))
        self.settings = {
            "AI_ACCESS_SALT_HEX": salt.hex(),
            "AI_ACCESS_SCRYPT_HEX": password_verifier("test-only-password", salt).hex(),
            "AI_REAL_PROVIDER_ENABLED": True, "AI_MODEL_ID": "gpt-6-luna",
            "AI_PRICE_MODEL_ID": "gpt-6-luna", "AI_PRICE_INPUT_USD_PER_MILLION": "0.10",
            "AI_PRICE_OUTPUT_USD_PER_MILLION": "0.50", "AI_SESSION_ESTIMATED_USD_LIMIT": "0.35",
            "OPENAI_API_KEY": FAKE_KEY,
        }
        self.session = {}
        self.service = CloudAIService()
        self.assertTrue(authenticate_ai_access("test-only-password", self.settings,
                                               self.session, now=100.0))

    def ask(self, transport, role="PLANNER", now=101.0, settings=None, session=None, question=None):
        return self.service.ask_with_tools(
            self.session if session is None else session,
            self.settings if settings is None else settings, self.review, self.harness, role,
            QUESTIONS[role] if question is None else question, transport=transport, now=now)

    def rejected(self, code, transport, **kwargs):
        with self.assertRaises(CloudAIRejected) as caught:
            self.ask(transport, **kwargs)
        self.assertEqual(caught.exception.code, code)
        return caught.exception

    # -- successful loops -------------------------------------------------------------

    def test_planner_read_loop_returns_source_verified_answer(self):
        transport = FakeTransport(("read_planning_section", {"section": "service_analysis"}))
        with self.assertLogs(service_module._LOG, level="INFO") as logs:
            answer = self.ask(transport)
        self.assertEqual(answer.tool_name, "read_planning_section")
        self.assertEqual(answer.role, "PLANNER")
        self.assertEqual(len(answer.answer.executions), 1)
        # Stage 8 v2: the fake answer cites every field of the first record.
        record = answer.answer.executions[0].result["records"][0]
        self.assertEqual(len(answer.answer.facts), len(record["values"]))
        self.assertEqual(answer.answer.answer_status, "ANSWERED")
        self.assertEqual([s["type"] for s in answer.answer.segments], ["FACT", "INSIGHT"])
        self.assertEqual(answer.provider_usage, {"input_tokens": 250, "output_tokens": 80})
        self.assertEqual(answer.provider_request_ids, ("req_fake1", "req_fake2"))
        self.assertEqual(answer.model_id, "gpt-6-luna")
        first, second = transport.payloads
        self.assertEqual(first["tool_choice"], "auto")
        self.assertEqual({t["name"] for t in first["tools"]},
                         {"read_planning_section", "inspect_synthetic_scenario",
                          "simulate_synthetic_what_if"})
        # Q7: the answer turn may call more functions (rounds left), and the model answered instead.
        self.assertEqual(second["tool_choice"], "auto")
        self.assertEqual(second["tools"], first["tools"])
        self.assertTrue(first["parallel_tool_calls"])
        self.assertEqual(second["input"][-1]["type"], "function_call_output")
        self.assertEqual(transport.keys, [FAKE_KEY, FAKE_KEY])
        joined = "\n".join(logs.output)
        for secret in (FAKE_KEY, QUESTIONS["PLANNER"], "test-only-password"):
            self.assertNotIn(secret, joined)

    def test_buyer_read_loop_has_the_planner_tools(self):
        # Q12 option A (Owner, 2026-12-10): same tools for both roles on the Copilot path.
        transport = FakeTransport(("read_planning_section", {"section": "inventory_analysis"}))
        answer = self.ask(transport, role="BUYER")
        self.assertEqual(answer.tool_name, "read_planning_section")
        planner = FakeTransport(("read_planning_section", {"section": "inventory_analysis"}))
        self.ask(planner, now=200.0)
        self.assertEqual(transport.payloads[0]["tools"], planner.payloads[0]["tools"])

    def test_planner_what_if_runs_in_memory(self):
        transport = FakeTransport(("simulate_synthetic_what_if", {
            "plant_id": "P1", "demand_multiplier": 1.1, "capacity_multiplier": 0.8}))
        answer = self.ask(transport, question="Simulate P1 with demand 1.1 and capacity 0.8.")
        self.assertEqual(answer.tool_name, "simulate_synthetic_what_if")
        self.assertEqual(answer.answer.executions[0].result["data_status"],
                         "SIMULATED_NOT_PUBLISHED")

    def test_no_tool_answer_without_numbers_is_allowed_and_with_numbers_rejected(self):
        answer = self.ask(FakeTransport(no_call_text="I can only answer Planning questions."))
        self.assertIsNone(answer.tool_name)
        self.assertEqual((answer.answer.executions, answer.answer.facts), ((), ()))
        transport = FakeTransport(no_call_text="Service is 99 percent.")
        self.rejected("ANSWER_REJECTED", transport, now=200.0, question="Is service at risk?")
        # Coverage redesign P2 (P1 point 4): one retry with code-built feedback, then refusal.
        self.assertEqual(len(transport.payloads), 2)
        self.assertIn("SUMMARY_UNVERIFIED_NUMBER", transport.payloads[1]["instructions"])
        self.assertEqual(transport.payloads[1]["tools"], transport.payloads[0]["tools"])

    # -- gates and configuration ------------------------------------------------------

    def test_backend_requires_password_grant(self):
        transport = FakeTransport(("read_planning_section", {"section": "service_analysis"}))
        self.rejected("ACCESS_DENIED", transport, session={})
        self.rejected("ACCESS_DENIED", transport, now=100.0 + 1801)
        self.assertEqual(transport.payloads, [])

    def test_configuration_must_enable_fixed_model_and_price_policy(self):
        transport = FakeTransport(("read_planning_section", {"section": "service_analysis"}))
        for change in ({"AI_REAL_PROVIDER_ENABLED": False}, {"AI_REAL_PROVIDER_ENABLED": "true"},
                       {"AI_MODEL_ID": "gpt-other"}, {"AI_PRICE_MODEL_ID": "gpt-other"},
                       {"AI_PRICE_INPUT_USD_PER_MILLION": None, "AI_PRICE_OUTPUT_USD_PER_MILLION": None,
                        "AI_PRICE_MODEL_ID": None, "AI_SESSION_ESTIMATED_USD_LIMIT": None}):
            with self.subTest(change=change):
                settings = {k: v for k, v in {**self.settings, **change}.items() if v is not None}
                self.rejected("CONFIGURATION_UNAVAILABLE", transport, settings=settings)
        self.assertEqual(transport.payloads, [])

    def test_missing_api_key_fails_before_dispatch(self):
        transport = FakeTransport(("read_planning_section", {"section": "service_analysis"}))
        settings = {k: v for k, v in self.settings.items() if k != "OPENAI_API_KEY"}
        self.rejected("MISSING_API_KEY", transport, settings=settings)
        self.assertEqual(transport.payloads, [])

    def test_invalid_role_is_rejected(self):
        transport = FakeTransport(("read_planning_section", {"section": "service_analysis"}))
        with self.assertRaises(CloudAIRejected) as caught:
            self.service.ask_with_tools(self.session, self.settings, self.review, self.harness,
                                        "ADMIN", "x", transport=transport, now=101.0)
        self.assertEqual(caught.exception.code, "CONTEXT_INVALID")
        self.assertEqual(transport.payloads, [])

    # -- provider failures: single attempt, no retry -----------------------------------

    def test_provider_failures_are_not_retried(self):
        cases = ((dict(status=401), "AUTHENTICATION_FAILURE"),
                 (dict(status=429, error_code="rate_limit_exceeded"), "PROVIDER_RATE_LIMIT"),
                 (dict(status=500), "PROVIDER_ERROR"),
                 (dict(raises=TimeoutError()), "PROVIDER_OUTCOME_UNKNOWN"))
        for index, (kwargs, code) in enumerate(cases):
            with self.subTest(code=code):
                transport = FakeTransport(**kwargs)
                self.rejected(code, transport, now=200.0 + 100 * index,
                              question=f"Service risk question {chr(65 + index)}?")
                self.assertEqual(len(transport.payloads), 1)

    def test_provider_spend_limit_disables_ai_until_next_month(self):
        transport = FakeTransport(status=429, error_code="project_spend_limit_exceeded")
        self.rejected("MONTHLY_BUDGET_REACHED", transport)
        later = FakeTransport(("read_planning_section", {"section": "service_analysis"}))
        self.rejected("MONTHLY_BUDGET_REACHED", later, now=200.0)
        self.assertEqual(later.payloads, [])
        next_month = 40 * 86_400.0
        session = {}
        self.assertTrue(authenticate_ai_access("test-only-password", self.settings, session,
                                               now=next_month))
        answer = self.ask(later, session=session, now=next_month + 1)
        self.assertEqual(answer.tool_name, "read_planning_section")

    # -- model deviations fail closed ---------------------------------------------------

    def test_unknown_tool_is_rejected_before_execution(self):
        transport = FakeTransport(("run_shell", {"section": "inventory_analysis"}))
        self.rejected("TOOL_SELECTION_REJECTED", transport, role="BUYER")
        self.assertEqual(len(transport.payloads), 1)

    def test_buyer_may_inspect_another_scenario(self):
        transport = FakeTransport(("inspect_synthetic_scenario",
                                   {"scenario": "Demand_Surge", "section": "inventory_analysis"}))
        answer = self.ask(transport, role="BUYER", question="Show inventory in the Demand_Surge scenario.")
        self.assertEqual(answer.tool_name, "inspect_synthetic_scenario")

    def test_fabricated_or_numeric_explanations_are_rejected(self):
        """Coverage redesign Q2c/Q9 (2026-12-08): one automatic retry, then refusal when nothing
        verifiable is left. The retry is a third request."""
        def fabricate(proposed):
            for fact in proposed["facts"]:
                fact["source_ref"] = "fabricated"

        def numbers_in_summary(proposed):
            proposed["summary"] = "Service fell to 12 percent."
        for index, change in enumerate((fabricate, numbers_in_summary)):
            with self.subTest(change=change.__name__):
                transport = FakeTransport(("read_planning_section", {"section": "service_analysis"}),
                                          explanation=change)
                with self.assertLogs(service_module._LOG, level="WARNING") as logs:
                    self.rejected("ANSWER_REJECTED", transport, now=200.0 + 100 * index,
                                  question=f"Explain service risk {chr(65 + index)}.")
                self.assertEqual(len(transport.payloads), 3)
                self.assertIn("Your previous answer to this request was rejected",
                              transport.payloads[2]["instructions"])
                self.assertNotIn("fabricated", "\n".join(logs.output))

    def test_refusal_carries_rejected_draft_diagnostics_but_logs_do_not(self):
        """Owner request 2026-12-11: the refusal keeps per-attempt diagnostics in memory for the debug view
        (failing tokens and segment text); the logs keep only reason codes."""
        def numbers_in_summary(proposed):
            proposed["summary"] = "Service fell to 12 percent."
        transport = FakeTransport(("read_planning_section", {"section": "service_analysis"}),
                                  explanation=numbers_in_summary)
        with self.assertLogs(service_module._LOG, level="WARNING") as logs:
            refused = self.rejected("ANSWER_REJECTED", transport, question="Explain service risk D.")
        self.assertEqual(len(refused.diagnostics), 2)  # First attempt and the retry.
        first = refused.diagnostics[0]
        self.assertIn("DERIVED_NUMBER_UNVERIFIED", first["reasons"])
        failing = [seg for seg in first["segments"] if seg["offending"]]
        self.assertEqual(failing[0]["offending"], ["12"])
        self.assertEqual(failing[0]["text"], "Service fell to 12 percent.")
        self.assertNotIn("Service fell to 12 percent", "\n".join(logs.output))
        self.assertNotIn("Service fell", str(refused))
        from dashboard.copilot_view import rejection_diagnostic_lines
        lines = rejection_diagnostic_lines(refused.diagnostics)
        self.assertTrue(lines[0].startswith("Attempt 1: reasons "))
        self.assertTrue(any("failing: 12" in line for line in lines))

    def test_one_fabricated_fact_is_dropped_not_shown(self):
        """Q5: a slim fact that is not in the tool result is dropped; no value is ever taken from the model."""
        def fabricate_one(proposed):
            proposed["facts"][0]["source_ref"] = "fabricated"
        transport = FakeTransport(("read_planning_section", {"section": "service_analysis"}),
                                  explanation=fabricate_one)
        answer = self.ask(transport, question="Explain service risk now.")
        self.assertEqual(len(transport.payloads), 2)
        self.assertIn("FACTS_DROPPED", answer.answer.repairs)
        self.assertFalse(any(fact["source_ref"] == "fabricated" for fact in answer.answer.facts))
        self.assertFalse(answer.retried)

    # -- pacing and limits --------------------------------------------------------------

    def test_shared_daily_cap_and_request_spacing(self):
        transport = FakeTransport(("read_planning_section", {"section": "service_analysis"}))
        self.ask(transport)
        self.rejected("DUPLICATE_OR_TOO_FAST", transport, now=101.5)
        with patch.object(service_module, "PROCESS_DAILY_REQUEST_LIMIT", 1):
            self.rejected("RATE_LIMIT_EXCEEDED", transport, now=300.0)
        self.assertEqual(len(transport.payloads), 2)

    def test_same_question_in_session_is_never_resent(self):
        # A reserved question is consumed even if it failed; the user must rephrase.
        failing = FakeTransport(status=500)
        self.rejected("PROVIDER_ERROR", failing)
        again = FakeTransport(("read_planning_section", {"section": "service_analysis"}))
        self.rejected("DUPLICATE_OR_TOO_FAST", again, now=300.0)
        self.assertEqual(again.payloads, [])
        self.assertEqual(self.ask(again, now=400.0, question="Is Baseline service at risk?").tool_name,
                         "read_planning_section")

    def test_session_usd_limit_blocks_before_dispatch(self):
        transport = FakeTransport(("read_planning_section", {"section": "service_analysis"}))
        settings = {**self.settings, "AI_SESSION_ESTIMATED_USD_LIMIT": "0.001"}
        self.rejected("USAGE_BUDGET_EXCEEDED", transport, settings=settings)
        self.assertEqual(transport.payloads, [])

    def test_oversized_request_is_rejected_before_dispatch(self):
        transport = FakeTransport(("read_planning_section", {"section": "inventory_analysis"}))
        with patch.object(service_module, "TOOL_MAX_INPUT_BYTES", 1_000):
            self.rejected("INPUT_LIMIT_EXCEEDED", transport, role="BUYER")
        self.assertEqual(transport.payloads, [])

    def test_buyer_explanation_fits_with_full_selection_output(self):
        """Owner decision 2026-12-03 (INPUT_LIMIT option a): every Buyer section's explanation
        request leaves room for the largest carried-over selection output (2,500 tokens)."""
        from src.ai_copilot.local_tool_contracts import BUYER_SECTIONS
        from src.ai_copilot.stage6_local_validation import MAX_OUTPUT_TOKENS
        allowance = 4 * MAX_OUTPUT_TOKENS  # About 4 UTF-8 bytes per output token.
        for n, section in enumerate(BUYER_SECTIONS):
            with self.subTest(section=section):
                transport = FakeTransport(("read_planning_section", {"section": section}))
                # Raise the limit only enough to measure; a huge value would exceed the session USD cap.
                with patch.object(service_module, "TOOL_MAX_INPUT_BYTES", 64_000):
                    try:
                        self.ask(transport, role="BUYER", now=101.0 + 61 * n)
                    except CloudAIRejected:
                        pass  # Only the request sizes matter here.
                # Two turns, plus the one automatic retry when the fake answer fails validation (Q2c).
                self.assertIn(len(transport.payloads), (2, 3))
                sizes = [len(json.dumps(p, ensure_ascii=False, separators=(",", ":")).encode())
                         for p in transport.payloads]
                for size in sizes[1:]:
                    self.assertLess(size + allowance, service_module.TOOL_MAX_INPUT_BYTES, sizes)


if __name__ == "__main__":
    unittest.main()
