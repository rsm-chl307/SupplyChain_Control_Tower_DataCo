"""Stage 6 local request/response tests; fixtures never invoke network."""
from dataclasses import replace
from io import BytesIO
import json
import socket
import unittest
from unittest.mock import patch
import pandas as pd

from src.ai_brief.workflow import prepare_brief
from src.ai_copilot.real_basic_generation import GenerationHTTPResponse
from src.ai_copilot.stage6_local_validation import (
    OfflineCountEvidence, Stage6Rejected, parse_selection,
    prepare_selection_request, verify_offline_count, verify_tool_request,
    prepare_explanation_request, parse_explanation, run_offline_tool_loop,
)
from src.ai_copilot.local_tool_gateway import LocalPlanningToolGateway
from src.synthetic_context import SyntheticHarness


def response(output, *, role_model="gpt-6-luna", status="completed", usage=None,
             http_status=200, request_id="req_mockone"):
    body = {"object": "response", "status": status, "model": role_model,
            "id": "resp_mockone", "output": output,
            "usage": usage or {"input_tokens": 100, "output_tokens": 30,
                               "total_tokens": 130}}
    return GenerationHTTPResponse(http_status, json.dumps(body).encode(), request_id)


def function(name="read_planning_section", args=None):
    return {"type": "function_call", "name": name, "call_id": "call_1",
            "arguments": json.dumps(args or {"section": "service_analysis"}),
            "status": "completed"}


class Stage6LocalRequestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.harness = SyntheticHarness()
        cls.context = cls.harness.issue("Baseline")
        outcome = prepare_brief(cls.harness, cls.context)
        assert outcome.status == "VALIDATED"
        cls.review = outcome.review

    @classmethod
    def tearDownClass(cls):
        cls.harness.close()

    def setUp(self):
        deny = patch.object(socket.socket, "connect", side_effect=AssertionError("No network"))
        deny.start()
        self.addCleanup(deny.stop)

    def request(self, role="PLANNER"):
        return prepare_selection_request(self.review, role=role,
                                         question="What is service risk?")

    def test_exact_request_and_role_scoped_tool_definitions(self):
        planner, buyer = self.request(), self.request("BUYER")
        for item in (planner, buyer):
            verify_tool_request(item)
            body = json.loads(item.wire)
            self.assertEqual(body["model"], "gpt-6-luna")
            self.assertEqual(body["max_output_tokens"], 8000)  # Owner decision 2026-12-05
            self.assertFalse(body["parallel_tool_calls"])
            self.assertFalse(body["store"])
            self.assertEqual(body["tool_choice"], "auto")
        self.assertEqual({tool["name"] for tool in json.loads(buyer.wire)["tools"]},
                         {"read_planning_section"})

    def test_planner_forced_and_auto_requests_have_distinct_exact_counts(self):
        auto = self.request()
        forced = prepare_selection_request(self.review, role="PLANNER",
            question="What is service risk?", selection_mode="forced_read")
        auto_body, forced_body = json.loads(auto.wire), json.loads(forced.wire)
        self.assertEqual(auto_body["tool_choice"], "auto")
        self.assertEqual(forced_body["tool_choice"],
                         {"type": "function", "name": "read_planning_section"})
        routing = json.loads(auto_body["input"][0]["content"])["planning_context"]
        self.assertEqual(routing["role"], "PLANNER")
        self.assertEqual(routing["context_id"], auto.context_id)
        self.assertIn("source_refs", routing)
        self.assertNotIn("sections", routing)
        self.assertIn("sections", json.loads(forced_body["input"][0]["content"])["planning_context"])
        for request in (auto, forced):
            verify_tool_request(request)
            self.assertEqual(verify_offline_count(request, OfflineCountEvidence(
                "OFFLINE_MOCK", request.wire_sha256, request.count_sha256, 100,
                "mock-exact")), 100)
        self.assertNotEqual(auto.wire_sha256, forced.wire_sha256)
        self.assertNotEqual(auto.count_sha256, forced.count_sha256)
        with self.assertRaisesRegex(Stage6Rejected, "COUNT_EVIDENCE_INVALID"):
            verify_offline_count(forced, OfflineCountEvidence("OFFLINE_MOCK",
                auto.wire_sha256, auto.count_sha256, 100, "mock-stale"))
        with self.assertRaisesRegex(Stage6Rejected, "REQUEST_INVALID"):
            prepare_selection_request(self.review, role="BUYER",
                question="Inventory risk?", selection_mode="forced_read")

    def test_planner_forced_and_auto_complete_source_grounded_mock_loop(self):
        gateway = LocalPlanningToolGateway(self.review, role="PLANNER", harness=self.harness)
        call = function(args={"section": "service_analysis"})
        execution = gateway.execute(call)
        record = execution.result["records"][0]
        field, value = next(iter(record["values"].items()))
        fact = {"tool_name": execution.tool_name, "scenario_id": execution.result["scenario_id"],
                "source_ref": record["source_ref"], "field": field, "value": value}
        message = {"type": "message", "role": "assistant", "status": "completed",
                   "content": [{"type": "output_text", "text": json.dumps({
                       "summary": "Verified Planning evidence.", "facts": [fact]})}]}
        for mode in ("forced_read", "auto"):
            with self.subTest(mode=mode):
                request = prepare_selection_request(self.review, role="PLANNER",
                    question="What is service risk?", selection_mode=mode)
                count = OfflineCountEvidence("OFFLINE_MOCK", request.wire_sha256,
                                             request.count_sha256, 100, "mock-first")
                with patch.object(gateway, "execute", wraps=gateway.execute) as execute:
                    result = run_offline_tool_loop(request, count, response([call]), gateway,
                        lambda r: OfflineCountEvidence("OFFLINE_MOCK", r.wire_sha256,
                            r.count_sha256, 100, "mock-second"), response([message]),
                        expected_tool="read_planning_section", expected_section="service_analysis")
                execute.assert_called_once()
                self.assertEqual(result.answer.facts, (fact,))
                self.assertEqual(result.tool_result_sha256, execution.result_sha256)
                self.assertEqual(len(result.turn_evidence), 2)
                self.assertNotEqual(result.turn_evidence[0].count_projection_sha256,
                                    result.turn_evidence[1].count_projection_sha256)
                self.assertEqual(result.turn_evidence[1].count_request_id, "mock-second")

    def test_planner_first_turn_failures_never_execute_gateway_or_second_count(self):
        request = self.request()
        count = OfflineCountEvidence("OFFLINE_MOCK", request.wire_sha256,
                                     request.count_sha256, 100, "mock-first")
        gateway = LocalPlanningToolGateway(self.review, role="PLANNER", harness=self.harness)
        message = {"type": "message", "role": "assistant", "status": "completed",
                   "content": [{"type": "output_text", "text": "No lookup needed."}]}
        cases = ((response([message]), "MISSING_TOOL_CALL"),
                 (response([function("inspect_synthetic_scenario", {
                     "scenario": "Baseline", "section": "service_analysis"})]), "UNEXPECTED_TOOL_NAME"),
                 (response([function(args={"section": "not_a_section"})]), "INVALID_TOOL_ARGUMENTS"),
                 (response([function("simulate_synthetic_what_if", {
                     "plant_id": "P1", "demand_multiplier": 1.1,
                     "capacity_multiplier": 0.9})]), "UNEXPECTED_TOOL_NAME"))
        for item, code in cases:
            with self.subTest(code=code), patch.object(gateway, "execute",
                    side_effect=AssertionError("gateway executed")):
                with self.assertRaisesRegex(Stage6Rejected, code):
                    run_offline_tool_loop(request, count, item, gateway,
                        lambda r: (_ for _ in ()).throw(AssertionError("second Count called")),
                        response([message]), expected_tool="read_planning_section",
                        expected_section="service_analysis")

    def test_planner_invalid_gateway_result_is_classified(self):
        request = self.request()
        count = OfflineCountEvidence("OFFLINE_MOCK", request.wire_sha256,
                                     request.count_sha256, 100, "mock-first")
        gateway = LocalPlanningToolGateway(self.review, role="PLANNER", harness=self.harness)
        from src.ai_copilot.local_tool_contracts import LocalToolRejected
        with patch.object(gateway, "execute", side_effect=LocalToolRejected("RESULT_INVALID")):
            with self.assertRaisesRegex(Stage6Rejected, "TOOL_RESULT_INVALID"):
                run_offline_tool_loop(request, count, response([function()]), gateway,
                    expected_tool="read_planning_section", expected_section="service_analysis")

    def test_count_evidence_is_mock_only_and_fingerprint_bound(self):
        req = self.request()
        good = OfflineCountEvidence("OFFLINE_MOCK", req.wire_sha256,
                                    req.count_sha256, 100, "mock-count1")
        self.assertEqual(verify_offline_count(req, good), 100)
        for bad in (replace(good, source="REAL_API"),
                    replace(good, request_sha256="0" * 64),
                    replace(good, input_tokens=64001)):
            with self.subTest(bad=bad.source):
                with self.assertRaisesRegex(Stage6Rejected, "COUNT_EVIDENCE_INVALID"):
                    verify_offline_count(req, bad)
        with self.assertRaisesRegex(Stage6Rejected, "REQUEST_INVALID"):
            verify_tool_request(replace(req, wire_sha256="0" * 64))

    def test_selection_parse_tool_and_no_tool(self):
        req = self.request()
        parsed = parse_selection(response([{"type": "reasoning", "id": "rs_1"},
                                           function()]), req)
        self.assertEqual(parsed.function_call["name"], "read_planning_section")
        self.assertEqual(len(parsed.output_items), 2)
        message = {"type": "message", "role": "assistant", "status": "completed",
                   "content": [{"type": "output_text", "text": "No lookup needed."}]}
        self.assertEqual(parse_selection(response([message]), req).text, "No lookup needed.")
        # Owner decision 2026-12-05: a richer Copilot brief reports more than 8,000 input tokens; up to 64,000 is valid.
        large = response([function()], usage={"input_tokens": 20000, "output_tokens": 30, "total_tokens": 20030})
        self.assertEqual(parse_selection(large, req).function_call["name"], "read_planning_section")

    def test_invalid_or_unauthorized_output_fails_closed(self):
        planner = self.request()
        buyer = self.request("BUYER")
        bad = [
            (response([function("run_shell")]), planner, "TOOL_UNKNOWN"),
            (response([function(args={"section": "capacity_analysis"})]), buyer, "ROLE_FORBIDDEN"),
            (response([function(args={"wrong": "service_analysis"})]), planner, "ARGUMENTS_SCHEMA_INVALID"),
            (response([function(), function()]), planner, "OUTPUT_AMBIGUOUS"),
            (response([function()], role_model="wrong-model"), planner, "RESPONSE_INVALID"),
            (response([function()], status="incomplete"), planner, "RESPONSE_INVALID"),
            (response([function()], usage={"input_tokens": 100, "output_tokens": 8001,
                                          "total_tokens": 8101}), planner, "USAGE_INVALID"),
            (response([function()], usage={"input_tokens": 64001, "output_tokens": 10,
                                          "total_tokens": 64011}), planner, "USAGE_INVALID"),
        ]
        for item, req, code in bad:
            with self.subTest(code=code):
                with self.assertRaisesRegex(Stage6Rejected, code):
                    parse_selection(item, req)

    def test_http_error_is_sanitized(self):
        item = GenerationHTTPResponse(400,
            json.dumps({"error": {"type": "invalid_request_error", "code": "bad_tool",
                                  "param": "tools[0]", "message": "sensitive prose"}}).encode(),
            "req_fail")
        with self.assertRaisesRegex(Stage6Rejected, "HTTP_ERROR") as caught:
            parse_selection(item, self.request())
        self.assertEqual(caught.exception.error_param, "tools[0]")
        self.assertNotIn("sensitive prose", str(caught.exception))

    def test_two_turn_loop_preserves_model_items_and_source_facts(self):
        req = self.request()
        count = OfflineCountEvidence("OFFLINE_MOCK", req.wire_sha256, req.count_sha256,
                                     100, "mock-first")
        selection = response([{"type": "reasoning", "id": "rs_1"}, function()])
        gateway = LocalPlanningToolGateway(self.review, role="PLANNER", harness=self.harness)
        parsed = parse_selection(selection, req)
        execution = gateway.execute(parsed.function_call)
        explanation_req = prepare_explanation_request(req, parsed, execution)
        body = json.loads(explanation_req.wire)
        self.assertEqual(body["input"][1], {"type": "reasoning", "id": "rs_1"})
        self.assertEqual(body["input"][-1], execution.as_response_item())
        record = execution.result["records"][0]
        field, value = next(iter(record["values"].items()))
        fact = {"tool_name": execution.tool_name, "scenario_id": execution.result["scenario_id"],
                "source_ref": record["source_ref"], "field": field, "value": value}
        proposed = {"summary": "Verified Planning result.", "facts": [fact]}
        message = {"type": "message", "role": "assistant", "status": "completed",
                   "content": [{"type": "output_text", "text": json.dumps(proposed)}]}
        second = response([message])
        result = run_offline_tool_loop(req, count, selection, gateway,
            lambda r: OfflineCountEvidence("OFFLINE_MOCK", r.wire_sha256, r.count_sha256,
                                           100, "mock-second"), second)
        self.assertEqual(result.source, "OFFLINE_MOCK")
        self.assertEqual(result.answer.facts, (fact,))
        self.assertEqual(result.tool_result_sha256, execution.result_sha256)
        with self.assertRaisesRegex(Stage6Rejected, "EXPLANATION_VALIDATION_FAILED"):
            invalid = dict(proposed, facts=[dict(fact, value="fabricated")])
            parse_explanation(response([{**message, "content": [{"type": "output_text",
                "text": json.dumps(invalid)}]}]), explanation_req, execution)

    def test_loop_rejects_stale_context_and_missing_second_count(self):
        req = self.request()
        count = OfflineCountEvidence("OFFLINE_MOCK", req.wire_sha256, req.count_sha256,
                                     100, "mock-first")
        gateway = LocalPlanningToolGateway(self.review, role="PLANNER", harness=self.harness)
        with self.assertRaisesRegex(Stage6Rejected, "EXPLANATION_EVIDENCE_MISSING"):
            run_offline_tool_loop(req, count, response([function()]), gateway)
        with self.assertRaisesRegex(Stage6Rejected, "COUNT_EVIDENCE_INVALID"):
            run_offline_tool_loop(req, OfflineCountEvidence("REAL_API", req.wire_sha256,
                req.count_sha256, 100, "mock-first"), response([function()]), gateway)
        with self.assertRaisesRegex(Stage6Rejected, "USAGE_COUNT_MISMATCH"):
            run_offline_tool_loop(req, OfflineCountEvidence("OFFLINE_MOCK", req.wire_sha256,
                req.count_sha256, 101, "mock-first"), response([function()]), gateway)

    def test_no_tool_path_never_executes_gateway(self):
        req = self.request("BUYER")
        count = OfflineCountEvidence("OFFLINE_MOCK", req.wire_sha256, req.count_sha256,
                                     100, "mock-first")
        gateway = LocalPlanningToolGateway(self.review, role="BUYER", harness=self.harness)
        message = {"type": "message", "role": "assistant", "status": "completed",
                   "content": [{"type": "output_text", "text": "No lookup needed."}]}
        with patch.object(gateway, "execute", side_effect=AssertionError("executed")):
            result = run_offline_tool_loop(req, count, response([message]), gateway)
        self.assertEqual(result.answer.executions, ())

    def test_bounded_whatif_uses_engine_and_is_planner_only(self):
        from src.ai_copilot.local_tool_contracts import LocalToolRejected, validate_local_tool_call
        gateway = LocalPlanningToolGateway(self.review, role="PLANNER", harness=self.harness)
        before = dict(self.harness.snapshot(self.context))
        for dm, cm in ((1.0, 1.0), (1.1, 0.8), (1.2, 0.8)):
            call = {"type": "function_call", "name": "simulate_synthetic_what_if",
                    "call_id": "call_sim", "arguments": json.dumps({"plant_id": "P1",
                    "demand_multiplier": dm, "capacity_multiplier": cm})}
            result = gateway.execute(call).result
            self.assertEqual(result["data_status"], "SIMULATED_NOT_PUBLISHED")
            self.assertEqual(result["scenario_id"], "Stage6_WhatIf")
            self.assertGreaterEqual(result["records"][0]["values"]["Scenario_Qualified_Demand"], 0)
            if (dm, cm) == (1.1, 0.8):
                source = dict(self.harness.snapshot(self.context))
                published = pd.read_csv(BytesIO(source["performance_result"]))
                row = published[(published.Scenario == "Combined_Stress") &
                                (published.Aggregation_Level == "Scenario")].iloc[0]
                for field, value in result["records"][0]["values"].items():
                    self.assertAlmostEqual(value, float(row[field]), places=8)
            with self.assertRaisesRegex(LocalToolRejected, "ROLE_FORBIDDEN"):
                validate_local_tool_call(call["name"], call["arguments"], role="BUYER")
        self.assertEqual(before, dict(self.harness.snapshot(self.context)))

    def test_whatif_invalid_parameters_rejected(self):
        from src.ai_copilot.local_tool_contracts import LocalToolRejected, validate_local_tool_call
        for args in ({"plant_id": "P1", "demand_multiplier": 1.3, "capacity_multiplier": 0.9},
                     {"plant_id": "P1", "demand_multiplier": 1.1},
                     {"plant_id": "P2", "demand_multiplier": 1.1, "capacity_multiplier": 0.9},
                     {"plant_id": "P1", "demand_multiplier": 1.1, "capacity_multiplier": 0.7}):
            with self.subTest(args=args), self.assertRaises(LocalToolRejected):
                validate_local_tool_call("simulate_synthetic_what_if", json.dumps(args), role="PLANNER")

    def test_dynamic_whatif_two_turn_offline_loop(self):
        req = self.request()
        count = OfflineCountEvidence("OFFLINE_MOCK", req.wire_sha256, req.count_sha256,
                                     100, "mock-first")
        call = function("simulate_synthetic_what_if", {"plant_id": "P1",
            "demand_multiplier": 1.1, "capacity_multiplier": 0.9})
        gateway = LocalPlanningToolGateway(self.review, role="PLANNER", harness=self.harness)
        expected = gateway.execute(call)
        record = expected.result["records"][0]
        fact = {"tool_name": expected.tool_name,
                "scenario_id": expected.result["scenario_id"],
                "source_ref": record["source_ref"], "field": "Ending_Backlog",
                "value": record["values"]["Ending_Backlog"]}
        message = {"type": "message", "role": "assistant", "status": "completed",
                   "content": [{"type": "output_text", "text": json.dumps({
                       "summary": "This is a simulated Planning result.", "facts": [fact]})}]}
        result = run_offline_tool_loop(req, count, response([call]), gateway,
            lambda r: OfflineCountEvidence("OFFLINE_MOCK", r.wire_sha256, r.count_sha256,
                                           100, "mock-second"), response([message]))
        self.assertEqual(result.answer.facts, (fact,))
        self.assertEqual(len(result.turn_evidence), 2)
        self.assertTrue(all(item.source == "OFFLINE_MOCK" for item in result.turn_evidence))


if __name__ == "__main__":
    unittest.main()
