"""Stage 6 live runner rehearsal with fake transports and a fake key only."""
from decimal import Decimal
import json
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch

from src.ai_copilot.real_basic_generation import GenerationHTTPResponse
from src.ai_copilot.real_token_count import CountHTTPResponse
from scripts import run_stage6_live_validation as live


class FakeCredential:
    def get_api_key(self):
        return "sk-fake-testing-only"


class FakeCount:
    calls = 0

    def count(self, payload, *, api_key, timeout_seconds):
        assert api_key == "sk-fake-testing-only"
        assert json.loads(payload)["model"] == "gpt-6-luna"
        type(self).calls += 1
        return CountHTTPResponse(200, b'{"object":"response.input_tokens","input_tokens":100}',
                                 f"req_mockcount{self.calls}")


class FakeGeneration:
    calls = 0

    def generate(self, payload, *, api_key, timeout_seconds):
        assert api_key == "sk-fake-testing-only"
        body = json.loads(payload)
        assert body["service_tier"] == "default"
        type(self).calls += 1
        if body["tool_choice"] == "auto" or isinstance(body["tool_choice"], dict):
            question = json.loads(body["input"][0]["content"])["question"]
            if "simulate" in question:
                name = "simulate_synthetic_what_if"
                args = {"plant_id": "P1", "demand_multiplier": 1.1,
                        "capacity_multiplier": 0.8}
            elif "inventory" in question:
                name, args = "read_planning_section", {"section": "inventory_analysis"}
            else:
                name, args = "read_planning_section", {"section": "service_analysis"}
            output = [{"type": "function_call", "name": name, "call_id": "call_test",
                       "arguments": json.dumps(args), "status": "completed"}]
        else:
            result = json.loads(body["input"][-1]["output"])
            record = result["records"][0]
            field, value = next(iter(record["values"].items()))
            fact = {"tool_name": result["tool_name"], "scenario_id": result["scenario_id"],
                    "source_ref": record["source_ref"], "field": field, "value": value}
            output = [{"type": "message", "role": "assistant", "status": "completed",
                       "content": [{"type": "output_text", "text": json.dumps({
                           "summary": "Verified synthetic Planning evidence is shown.",
                           "facts": [fact]})}]}]
        response = {"object": "response", "status": "completed", "model": "gpt-6-luna",
                    "service_tier": "default", "id": f"resp_mock{self.calls}",
                    "output": output, "usage": {"input_tokens": 100, "output_tokens": 50,
                    "total_tokens": 150, "input_tokens_details": {"cached_tokens": 0}}}
        return GenerationHTTPResponse(200, json.dumps(response).encode(),
                                      f"req_mockgen{self.calls}")


class NoCredential:
    def get_api_key(self):
        raise AssertionError("credential must not be loaded")


def _patched_output(generation_cls, mutate):
    class Patched(generation_cls):
        def generate(self, payload, *, api_key, timeout_seconds):
            item = super().generate(payload, api_key=api_key, timeout_seconds=timeout_seconds)
            data = json.loads(item.body)
            mutate(json.loads(payload), data)
            return GenerationHTTPResponse(200, json.dumps(data).encode(), item.request_id)
    return Patched


def _no_call(body, data):
    if body["tool_choice"] != "none":
        data["output"] = [{"type": "message", "role": "assistant", "status": "completed",
                           "content": [{"type": "output_text", "text": "No lookup needed."}]}]


def _no_call_when_auto(body, data):
    if body["tool_choice"] == "auto":
        _no_call(body, data)


def _wrong_tool(body, data):
    if body["tool_choice"] != "none":
        data["output"][0]["name"] = "inspect_synthetic_scenario"
        data["output"][0]["arguments"] = json.dumps({
            "scenario": "Baseline", "section": "service_analysis"})


def _two_calls(body, data):
    if body["tool_choice"] != "none":
        data["output"] = data["output"] + [dict(data["output"][0], call_id="call_second")]


_REASONING = {"type": "reasoning", "id": "rs_mock", "summary": []}


def _reasoning_first(body, data):
    # Live 2026-12-01: gpt-6-luna returned [reasoning, message] on the explanation turn.
    data["output"] = [dict(_REASONING)] + data["output"]


def _explanation_extra_call(body, data):
    if body["tool_choice"] == "none":
        data["output"] = data["output"] + [{"type": "function_call", "name": "read_planning_section",
            "call_id": "call_extra", "arguments": "{}", "status": "completed"}]


def _explanation_two_messages(body, data):
    if body["tool_choice"] == "none":
        data["output"] = [dict(_REASONING)] + data["output"] + data["output"]


def _explanation_rewrite(change):
    def mutate(body, data):
        if body["tool_choice"] != "none":
            return
        result = json.loads(body["input"][-1]["output"])
        message = data["output"][-1]["content"][0]
        proposed = json.loads(message["text"])
        change(proposed, result)
        message["text"] = json.dumps(proposed)
    return mutate


def _summary_with_identifier(proposed, result):
    proposed["summary"] = "Product P-1 at plant P-3 needs attention."


def _float_written_as_int(proposed, result):
    record = result["records"][0]
    field, value = next((k, v) for k, v in record["values"].items()
                        if type(v) is float and v.is_integer())
    proposed["facts"] = [{"tool_name": result["tool_name"], "scenario_id": result["scenario_id"],
                          "source_ref": record["source_ref"], "field": field, "value": int(value)}]


def _wrong_value(proposed, result):
    proposed["facts"][0]["value"] = "fabricated-value-marker"


class Stage6LiveRunnerOfflineTests(unittest.TestCase):
    def _trial(self, tranche="planner_tool_calling", generation=FakeGeneration,
               count=4, generation_limit=4, usd="0.10", credential=FakeCredential):
        FakeCount.calls = FakeGeneration.calls = 0
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "result.json"
            authorization = live.LiveAuthorization(tranche, count, generation_limit,
                                                   Decimal(usd), target)
            with (patch.object(live, "LocalValidationFileCredential", credential),
                  patch.object(live, "HTTPSCountTransport", FakeCount),
                  patch.object(live, "HTTPSGenerationTransport", generation),
                  patch.object(socket.socket, "connect", side_effect=AssertionError("network"))):
                result = live.run(authorization)
            text = target.read_text()
            self.assertNotIn("sk-fake-testing-only", text)
            self.assertEqual(json.loads(text), result)
            return result

    def test_planner_tranche_runs_forced_then_auto_complete_loops(self):
        result = self._trial()
        self.assertEqual(result["status"], "PASS", result.get("stop_code"))
        self.assertEqual(result["planned_cases"], ["planner_read_forced", "planner_read_auto"])
        self.assertEqual(result["completed_cases"], result["planned_cases"])
        self.assertEqual((result["real_count_requests"], result["real_generation_requests"]), (4, 4))
        self.assertEqual((result["authorized_max_count_requests"],
                          result["authorized_max_generation_requests"],
                          result["authorized_budget_usd"]), (4, 4, "0.10"))
        self.assertEqual(result["reserved_total_usd"], "0.04")
        self.assertEqual(result["remaining_reserved_budget_usd"], "0.06")
        turns = result["turns"]
        self.assertEqual([(t["case"], t["selection_mode"], t["phase"]) for t in turns], [
            ("planner_read_forced", "forced_read", "SELECTION"),
            ("planner_read_forced", "forced_read", "EXPLANATION"),
            ("planner_read_auto", "auto", "SELECTION"),
            ("planner_read_auto", "auto", "EXPLANATION")])
        self.assertEqual([t["output_item_types"] for t in turns],
                         [["function_call"], ["message"], ["function_call"], ["message"]])
        self.assertEqual({turns[0]["tool_name"], turns[2]["tool_name"]}, {"read_planning_section"})
        self.assertEqual(len({t["count_projection_sha256"] for t in turns}), 4)
        self.assertEqual([t["generation_status"] for t in (turns[1], turns[3])],
                         ["VALIDATED", "VALIDATED"])

    def test_reasoning_items_are_accepted_on_both_turns(self):
        result = self._trial(generation=_patched_output(FakeGeneration, _reasoning_first))
        self.assertEqual(result["status"], "PASS", result.get("stop_code"))
        self.assertEqual(result["completed_cases"], ["planner_read_forced", "planner_read_auto"])
        self.assertEqual([t["output_item_types"] for t in result["turns"]],
                         [["reasoning", "function_call"], ["reasoning", "message"]] * 2)

    def test_explanation_turn_still_requires_exactly_one_message(self):
        for mutate in (_explanation_extra_call, _explanation_two_messages):
            with self.subTest(mutate=mutate.__name__):
                result = self._trial(generation=_patched_output(FakeGeneration, mutate))
                self.assertEqual(result["status"], "BLOCKED")
                self.assertEqual(result["stop_code"], "EXPLANATION_OUTPUT_INVALID")
                self.assertEqual(result["completed_cases"], [])
                self.assertEqual((result["real_count_requests"],
                                  result["real_generation_requests"]), (2, 2))

    def test_explanation_rejection_records_only_rule_identifiers(self):
        for change, reasons in ((_summary_with_identifier, ["SUMMARY_UNVERIFIED_NUMBER"]),
                                (_float_written_as_int, ["FACT_NUMERIC_TYPE_MISMATCH"]),
                                (_wrong_value, ["FACT_VALUE_MISMATCH"])):
            with self.subTest(change=change.__name__):
                result = self._trial(generation=_patched_output(
                    FakeGeneration, _explanation_rewrite(change)))
                self.assertEqual(result["status"], "BLOCKED")
                self.assertEqual(result["stop_code"], "EXPLANATION_VALIDATION_FAILED")
                self.assertEqual(result["safe_error_metadata"], {"rejection_reasons": reasons})
                text = json.dumps(result)
                for leaked in ("P-1", "P-3", "fabricated-value-marker", "needs attention"):
                    self.assertNotIn(leaked, text)

    def test_forced_failure_stops_before_gateway_second_turn_and_auto_case(self):
        for mutate, code in ((_no_call, "MISSING_TOOL_CALL"),
                             (_wrong_tool, "UNEXPECTED_TOOL_NAME")):
            with self.subTest(code=code):
                result = self._trial(generation=_patched_output(FakeGeneration, mutate))
                self.assertEqual(result["status"], "BLOCKED")
                self.assertEqual(result["stop_code"], code)
                self.assertEqual((result["real_count_requests"],
                                  result["real_generation_requests"]), (1, 1))
                self.assertEqual(result["completed_cases"], [])
                self.assertEqual(len(result["turns"]), 1)
                self.assertNotIn("tool_result_sha256", result["turns"][0])
                self.assertEqual(result["turns"][0].get("selected_tool_name"),
                                 "inspect_synthetic_scenario" if code == "UNEXPECTED_TOOL_NAME" else None)

    def test_auto_failure_is_reported_separately_from_forced_pass(self):
        result = self._trial(generation=_patched_output(FakeGeneration, _no_call_when_auto))
        self.assertEqual(result["status"], "BLOCKED")
        self.assertEqual(result["stop_code"], "MISSING_TOOL_CALL")
        self.assertEqual(result["completed_cases"], ["planner_read_forced"])
        self.assertEqual((result["real_count_requests"], result["real_generation_requests"]), (3, 3))
        self.assertEqual(result["turns"][-1]["case"], "planner_read_auto")
        self.assertEqual(result["turns"][-1]["output_item_types"], ["message"])
        self.assertNotIn("tool_result_sha256", result["turns"][-1])

    def test_rejected_response_still_records_safe_item_types(self):
        result = self._trial(generation=_patched_output(FakeGeneration, _two_calls))
        self.assertEqual(result["status"], "BLOCKED")
        self.assertEqual(result["turns"][0]["output_item_types"],
                         ["function_call", "function_call"])
        self.assertNotIn("tool_result_sha256", result["turns"][0])
        self.assertNotIn("call_second", json.dumps(result))

    def test_authorization_failures_stop_before_credential_or_output(self):
        cases = (("unknown", 4, 4, "0.10", "AUTHORIZATION_TRANCHE_UNKNOWN"),
                 ("planner_tool_calling", 3, 4, "0.10", "AUTHORIZATION_INSUFFICIENT_FOR_TRANCHE"),
                 ("planner_tool_calling", 4, 3, "0.10", "AUTHORIZATION_INSUFFICIENT_FOR_TRANCHE"),
                 ("planner_tool_calling", 4, 4, "0.03", "AUTHORIZATION_INSUFFICIENT_FOR_TRANCHE"))
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "result.json"
            with patch.object(live, "LocalValidationFileCredential", NoCredential):
                for tranche, count, generation, usd, code in cases:
                    with self.subTest(code=code, count=count, generation=generation, usd=usd):
                        with self.assertRaisesRegex(live.LiveStop, code):
                            live.run(live.LiveAuthorization(tranche, count, generation,
                                                            Decimal(usd), target))
                        self.assertFalse(target.exists())
                with self.assertRaises(live.Stage6BudgetRejected):
                    live.run(live.LiveAuthorization("planner_tool_calling", 7, 4,
                                                    Decimal("0.10"), target))
                self.assertFalse(target.exists())
                target.write_text("{}")
                with self.assertRaisesRegex(live.LiveStop, "PRIOR_TRIAL_METADATA_EXISTS"):
                    live.run(live.LiveAuthorization("planner_tool_calling", 4, 4,
                                                    Decimal("0.10"), target))
                self.assertEqual(target.read_text(), "{}")

    def test_autonomous_only_tranche_needs_two_requests_each(self):
        result = self._trial(tranche="planner_autonomous", count=2, generation_limit=2, usd="0.05")
        self.assertEqual(result["status"], "PASS", result.get("stop_code"))
        self.assertEqual(result["completed_cases"], ["planner_read_auto"])
        self.assertEqual(result["turns"][0]["selection_mode"], "auto")
        self.assertEqual(result["turns"][0]["selected_tool_name"], "read_planning_section")
        self.assertEqual((result["real_count_requests"], result["real_generation_requests"]), (2, 2))

    def test_buyer_and_whatif_tranche_finishes_under_its_own_authorization(self):
        result = self._trial(tranche="buyer_and_whatif")
        self.assertEqual(result["status"], "PASS", result.get("stop_code"))
        self.assertEqual(result["completed_cases"], ["buyer_inventory", "planner_whatif"])
        self.assertEqual((result["real_count_requests"], result["real_generation_requests"]), (4, 4))

    def test_cli_requires_every_authorization_limit(self):
        with patch("sys.stderr"):
            with self.assertRaises(SystemExit):
                live._parse_args(["--tranche", "planner_tool_calling", "--max-count", "4"])
            with self.assertRaises(SystemExit):
                live._parse_args(["--tranche", "planner_tool_calling", "--max-count", "4",
                                  "--max-generation", "4", "--usd-limit", "abc",
                                  "--out", "x.json"])
        parsed = live._parse_args(["--tranche", "planner_tool_calling", "--max-count", "4",
                                   "--max-generation", "4", "--usd-limit", "0.10",
                                   "--out", "x.json"])
        self.assertEqual(parsed, live.LiveAuthorization("planner_tool_calling", 4, 4,
                                                        Decimal("0.10"), Path("x.json")))


if __name__ == "__main__":
    unittest.main()
