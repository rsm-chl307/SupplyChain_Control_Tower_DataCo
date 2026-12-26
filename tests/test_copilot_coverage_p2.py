"""Copilot coverage redesign P2 (Owner decisions Q4, Q7, Q8, 2026-12-08).

Q4: every Brief section is readable and product_id / plant_id / week filters are applied in the backend.
Q7: the model decides how many functions to call (parallel calls, more rounds), within 4 rounds, 8 calls,
    128 KB of results and the per-question cost cap; a ceiling gives a PARTIAL answer, not a refusal.
Q8: the last three questions travel as conversation_history, for references only.
Also: the reply without a function call gets one retry (P1 review point 4).
"""
import json
import socket
import unittest
from decimal import Decimal
from unittest.mock import patch

from src.ai_brief.contract import canonical_bytes
from src.ai_brief.workflow import prepare_brief
from src.ai_copilot import cloud_ai_service as service_module
from src.ai_copilot import stage6_local_validation as s6
from src.ai_copilot.cloud_access import authenticate_ai_access, password_verifier
from src.ai_copilot.cloud_ai_service import CloudAIRejected, CloudAIService
from src.ai_copilot.cloud_question import CloudHTTPResponse
from src.ai_copilot.local_tool_contracts import (
    COPILOT_SECTIONS, SECTIONS, LocalToolRejected, local_tool_definitions,
    validate_local_tool_call,
)
from src.ai_copilot.local_tool_gateway import LocalPlanningToolGateway
from src.ai_copilot.local_tool_orchestrator import namespace_execution, select_offline_tool_calls
from src.synthetic_context import SyntheticHarness

FAKE_KEY = "sk-test-only-" + "b" * 40


def call(name, args, cid="call_1"):
    return {"type": "function_call", "name": name, "call_id": cid, "arguments": json.dumps(args)}


def _response(output, n, usage=(100, 20)):
    body = {"object": "response", "status": "completed", "model": "gpt-6-luna", "id": f"resp_p2{n}",
            "output": output, "usage": {"input_tokens": usage[0], "output_tokens": usage[1],
                                        "total_tokens": usage[0] + usage[1]}}
    return CloudHTTPResponse(200, json.dumps(body).encode(), f"req_p2{n}")


def _message(text):
    return {"type": "message", "role": "assistant", "status": "completed",
            "content": [{"type": "output_text", "text": text}]}


def answer_from(body, *, per_output=1):
    """A valid v2 answer citing the first ``per_output`` fields of the first record of every result."""
    facts, n = [], 0
    for item in body["input"]:
        if item.get("type") != "function_call_output":
            continue
        result = json.loads(item["output"])
        if result.get("status") == "NOT_AVAILABLE":
            continue
        # The counts-and-totals row that opens risk_analysis is not a product row.
        record = next(r for r in result["records"] if r["kind"] != "risk_overview")
        for field in list(record["values"])[:per_output]:
            n += 1
            facts.append({"id": n, "source_ref": record["source_ref"], "field": field})
    ids = [f["id"] for f in facts]
    return {"answer_status": "ANSWERED", "facts": facts,
            "segments": [{"type": "FACT", "text": "Verified synthetic Planning evidence is shown.", "fact_ids": ids},
                         {"type": "INSIGHT", "text": "This suggests the plan needs attention.", "fact_ids": []}]}


class ScriptTransport:
    """Turn n of the question is answered by ``script[n]``: a list of calls, or 'answer', or a text reply."""

    def __init__(self, script, usage=(100, 20)):
        self.script = list(script)
        self.payloads = []
        self.usage = usage

    def create(self, payload, *, api_key, timeout_seconds):
        body = json.loads(payload)
        self.payloads.append(body)
        n = len(self.payloads)
        step = self.script[min(n, len(self.script)) - 1]
        if step == "answer" or (not isinstance(step, str) and body["tool_choice"] == "none"):
            # With tool_choice "none" the model cannot call a function; it answers.
            return _response([_message(json.dumps(answer_from(body)))], n, self.usage)
        if isinstance(step, str):
            return _response([_message(step)], n, self.usage)
        items = [{"type": "reasoning", "id": f"rs_{n}", "summary": []}]
        items += [call(name, args, f"call_{n}_{i}") for i, (name, args) in enumerate(step)]
        return _response(items, n, self.usage)


def read(section, **filters):
    return ("read_planning_section", {"section": section, "product_id": None, "plant_id": None,
                                      "week": None, **filters})


class P2Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.harness = SyntheticHarness()
        cls.review = prepare_brief(cls.harness, cls.harness.issue("Baseline"), profile="copilot").review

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
        self.assertTrue(authenticate_ai_access("test-only-password", self.settings, self.session, now=100.0))

    def ask(self, transport, question="Give me an overview of PRD-1.", role="PLANNER", now=101.0,
            prior_turns=(), settings=None):
        return self.service.ask_with_tools(self.session, settings or self.settings, self.review, self.harness,
                                           role, question, transport=transport, now=now,
                                           prior_turns=prior_turns)

    def gateway(self, role="PLANNER"):
        return LocalPlanningToolGateway(self.review, role=role, harness=self.harness, copilot=True)


class ContractTests(unittest.TestCase):
    def test_copilot_definitions_expose_all_sections_and_nullable_filters(self):
        planner = {t["name"]: t for t in local_tool_definitions("PLANNER", copilot=True)}
        params = planner["read_planning_section"]["parameters"]
        self.assertEqual(params["properties"]["section"]["enum"], list(COPILOT_SECTIONS))
        self.assertEqual(len(COPILOT_SECTIONS), 9)
        for field in ("product_id", "plant_id", "week"):
            self.assertEqual(params["properties"][field]["type"], ["string", "null"])
            self.assertIn(field, params["required"])
            self.assertNotIn("maxLength", params["properties"][field])
        self.assertIn("product_id", planner["inspect_synthetic_scenario"]["parameters"]["properties"])
        # Q12 option A (Owner, 2026-12-10): the Buyer gets exactly the Planner's tools.
        self.assertEqual(local_tool_definitions("BUYER", copilot=True), local_tool_definitions("PLANNER", copilot=True))

    def test_stage6_definitions_are_unchanged(self):
        definition = local_tool_definitions("PLANNER")[0]
        self.assertEqual(definition["parameters"]["properties"]["section"]["enum"], list(SECTIONS))
        self.assertNotIn("product_id", definition["parameters"]["properties"])
        with self.assertRaises(LocalToolRejected):
            validate_local_tool_call("read_planning_section", '{"section":"data_quality"}', role="PLANNER")

    def test_filter_values_are_checked_in_code(self):
        good = '{"section":"risk_analysis","product_id":"PRD-2","plant_id":"PLT-1","week":"2017-01-08"}'
        self.assertEqual(validate_local_tool_call("read_planning_section", good, role="PLANNER",
                                                  copilot=True)[1]["week"], "2017-01-08")
        for bad in ('{"section":"risk_analysis","plant_id":"Plant 1"}', '{"section":"risk_analysis","week":"Jan 8"}',
                    '{"section":"risk_analysis","product_id":"' + "x" * 65 + '"}'):
            with self.subTest(bad=bad), self.assertRaises(LocalToolRejected):
                validate_local_tool_call("read_planning_section", bad, role="PLANNER", copilot=True)
        for name, args in (("read_planning_section", '{"section":"capacity_analysis"}'),
                           ("inspect_synthetic_scenario", '{"scenario":"Demand_Surge","section":"risk_analysis"}'),
                           ("simulate_synthetic_what_if",
                            '{"plant_id":"P1","demand_multiplier":1.1,"capacity_multiplier":0.9}')):
            self.assertEqual(validate_local_tool_call(name, args, role="BUYER", copilot=True)[0].name, name)
        with self.assertRaises(LocalToolRejected) as caught:  # The Stage 6 rehearsal keeps its allowlist.
            validate_local_tool_call("read_planning_section", '{"section":"capacity_analysis"}', role="BUYER")
        self.assertEqual(caught.exception.code, "ROLE_FORBIDDEN")


class GatewayFilterTests(P2Base):
    def test_unfiltered_read_is_byte_identical_to_stage6(self):
        copilot = self.gateway().execute(call(*read("risk_analysis")))
        stage6 = LocalPlanningToolGateway(self.review, role="PLANNER", harness=self.harness).execute(
            call("read_planning_section", {"section": "risk_analysis"}))
        self.assertEqual(canonical_bytes(copilot.result), canonical_bytes(stage6.result))
        self.assertNotIn("filters", copilot.result)

    def test_product_code_name_plant_and_week_filters(self):
        gateway = self.gateway()
        full = gateway.execute(call(*read("risk_analysis")))
        named = next(r["values"] for r in full.result["records"] if "Product_Name" in r["values"])
        by_code = gateway.execute(call(*read("risk_analysis", product_id=named["Product Card Id"]), "call_2"))
        by_name = gateway.execute(call(*read("risk_analysis", product_id=" " + named["Product_Name"].upper()),
                                       "call_3"))
        self.assertEqual(by_code.result["records"], by_name.result["records"])
        self.assertTrue(all(r["values"]["Product Card Id"] == named["Product Card Id"]
                            for r in by_code.result["records"]))
        self.assertLess(len(by_code.result["records"]), len(full.result["records"]))
        self.assertEqual(by_code.result["filters"], {"product_id": named["Product Card Id"]})
        inventory = gateway.execute(call(*read("inventory_analysis"), "call_4")).result["records"]
        week_row = next(r["values"] for r in inventory if r["values"].get("Order_Date"))
        weekly = gateway.execute(call(*read("inventory_analysis", week=week_row["Order_Date"],
                                            plant_id=week_row["Plant_ID"]), "call_5"))
        self.assertTrue(weekly.result["records"])
        self.assertTrue(all(r["values"]["Order_Date"] == week_row["Order_Date"]
                            and r["values"]["Plant_ID"] == week_row["Plant_ID"] for r in weekly.result["records"]))

    def test_no_match_and_empty_section_have_stable_codes(self):
        gateway = self.gateway()
        for args, code in ((read("risk_analysis", product_id="No Such Product"), "NO_MATCHING_RECORDS"),
                           (read("risk_analysis", week="1999-01-03"), "NO_MATCHING_RECORDS"),
                           (read("root_cause_evidence"), "SOURCE_EMPTY_OR_OVERSIZED")):
            with self.subTest(args=args), self.assertRaises(LocalToolRejected) as caught:
                gateway.execute(call(*args))
            self.assertEqual(caught.exception.code, code)

    def test_new_sections_are_readable(self):
        gateway = self.gateway()
        for i, section in enumerate(("data_quality", "system_limitations")):
            self.assertEqual(gateway.execute(call(*read(section), f"call_{i}")).result["section"], section)

    def test_buyer_reads_capacity_and_runs_what_if(self):
        gateway = self.gateway("BUYER")
        self.assertEqual(gateway.execute(call(*read("capacity_analysis"))).result["section"], "capacity_analysis")
        what_if = gateway.execute(call("simulate_synthetic_what_if", {
            "plant_id": "PLT-1", "demand_multiplier": 1.1, "capacity_multiplier": 0.9}, "call_2"))
        self.assertEqual(what_if.result["data_status"], "SIMULATED_NOT_PUBLISHED")


class NamespaceTests(P2Base):
    def test_second_scenario_gets_suffixed_refs_and_same_values(self):
        gateway = self.gateway()
        base = gateway.execute(call(*read("service_analysis")))
        surge = gateway.execute(call("inspect_synthetic_scenario", {
            "scenario": "Demand_Surge", "section": "service_analysis", "product_id": None, "plant_id": None,
            "week": None}, "call_2"))
        self.assertEqual({r["source_ref"] for r in base.result["records"]} & {r["source_ref"] for r in surge.result["records"]},
                         {r["source_ref"] for r in base.result["records"]})  # The collision P2 fixes.
        first, groups = namespace_execution(base, [])
        second, groups = namespace_execution(surge, groups)
        again, groups = namespace_execution(base, groups)
        self.assertIs(first, base)
        self.assertIs(again, base)
        self.assertTrue(all(r["source_ref"].endswith("b") for r in second.result["records"]))
        self.assertEqual([r["values"] for r in second.result["records"]], [r["values"] for r in surge.result["records"]])
        self.assertNotEqual(second.result_sha256, surge.result_sha256)


class MultiRoundLoopTests(P2Base):
    def test_parallel_calls_in_one_round_are_explained_together(self):
        transport = ScriptTransport([[read("service_analysis"), read("risk_analysis")], "answer"])
        answer = self.ask(transport, question="Show service and risk for the Baseline.")
        self.assertEqual(len(transport.payloads), 2)
        self.assertTrue(transport.payloads[0]["parallel_tool_calls"])
        self.assertEqual(answer.rounds, 1)
        self.assertEqual(len(answer.answer.executions), 2)
        self.assertEqual({f["source_ref"] for f in answer.answer.facts},
                         {next(r for r in e.result["records"] if r["kind"] != "risk_overview")["source_ref"]
                          for e in answer.answer.executions})
        self.assertFalse(answer.limit_reached)
        self.assertEqual(answer.answer.answer_status, "ANSWERED")

    def test_model_may_read_more_after_seeing_results(self):
        transport = ScriptTransport([[read("risk_analysis")], [read("inventory_analysis", product_id="PRD-1")],
                                     "answer"])
        answer = self.ask(transport)
        self.assertEqual(len(transport.payloads), 3)
        self.assertEqual(answer.rounds, 2)
        self.assertEqual(transport.payloads[1]["tool_choice"], "auto")
        self.assertIn(s6.EXPLANATION_V2_TOOLS_SUFFIX, transport.payloads[1]["instructions"])
        self.assertEqual(answer.tool_names, ("read_planning_section",))

    def test_scenario_comparison_across_two_scenarios_validates(self):
        transport = ScriptTransport([[read("service_analysis"), ("inspect_synthetic_scenario", {
            "scenario": "Demand_Surge", "section": "service_analysis", "product_id": None, "plant_id": None,
            "week": None})], "answer"])
        answer = self.ask(transport, question="Show service for Baseline and Demand_Surge.")
        scenarios = {f["scenario_id"] for f in answer.answer.facts}
        self.assertEqual(scenarios, {"Baseline", "Demand_Surge"})
        self.assertNotIn("FACTS_DROPPED", answer.answer.repairs)

    def test_round_ceiling_forces_an_answer_marked_partial(self):
        script = [[read(section)] for section in ("risk_analysis", "service_analysis", "inventory_analysis",
                                                  "data_quality", "planning_summary")] + ["answer"]
        transport = ScriptTransport(script)
        answer = self.ask(transport)
        self.assertEqual(answer.rounds, s6.MAX_TOOL_ROUNDS)
        self.assertEqual(len(transport.payloads), s6.MAX_TOOL_ROUNDS + 1)
        last = transport.payloads[-1]
        self.assertEqual((last["tools"], last["tool_choice"]), ([], "none"))
        self.assertTrue(answer.limit_reached)
        self.assertEqual(answer.answer.answer_status, "PARTIAL")
        self.assertIn("TOOL_LIMIT_REACHED", answer.answer.repairs)

    def test_call_ceiling_and_duplicates_get_code_built_outputs(self):
        calls = [read("risk_analysis", product_id="PRD-1"), read("risk_analysis", product_id="PRD-2"),
                 read("risk_analysis"), read("data_quality"), read("system_limitations"), read("service_analysis"),
                 read("planning_summary"), read("inventory_analysis"), read("risk_analysis", product_id="PRD-1"),
                 read("capacity_analysis")]
        transport = ScriptTransport([calls, "answer"])
        answer = self.ask(transport)
        outputs = [json.loads(i["output"]) for i in transport.payloads[1]["input"]
                   if i.get("type") == "function_call_output"]
        reasons = [o.get("reason") for o in outputs if o.get("status") == "NOT_AVAILABLE"]
        self.assertEqual(reasons.count("TOOL_CALL_LIMIT_REACHED"), 1)
        self.assertEqual(reasons.count("DUPLICATE_CALL"), 1)
        self.assertEqual(len(answer.answer.executions), s6.MAX_TOOL_CALLS)
        self.assertTrue(answer.limit_reached)
        self.assertEqual(answer.answer.answer_status, "PARTIAL")

    def test_unmatched_filter_is_fed_back_not_refused(self):
        transport = ScriptTransport([[read("risk_analysis", product_id="No Such Product"), read("service_analysis")],
                                     "answer"])
        answer = self.ask(transport)
        outputs = [i for i in transport.payloads[1]["input"] if i.get("type") == "function_call_output"]
        self.assertEqual(json.loads(outputs[0]["output"]), {"reason": "NO_MATCHING_RECORDS", "status": "NOT_AVAILABLE"})
        self.assertEqual(len(answer.answer.executions), 1)
        self.assertFalse(answer.limit_reached)

    def test_nothing_verified_after_the_last_round_is_refused(self):
        script = [[read("risk_analysis", product_id=f"Nope {i}")] for i in range(5)] + ["answer"]
        with self.assertRaises(CloudAIRejected) as caught:
            self.ask(ScriptTransport(script))
        self.assertEqual((caught.exception.code, caught.exception.ref), ("TOOL_REJECTED", "TL_NO_MATCHING_RECORDS"))

    def test_invalid_call_in_a_later_round_fails_closed(self):
        transport = ScriptTransport([[read("risk_analysis")], [read("risk_analysis", plant_id="Plant 9")], "answer"])
        with self.assertRaises(CloudAIRejected) as caught:
            self.ask(transport, role="BUYER")
        self.assertEqual((caught.exception.code, caught.exception.ref),
                         ("ANSWER_REJECTED", "EX_ARGUMENTS_SCHEMA_INVALID"))


class HistoryTests(P2Base):
    def test_history_is_carried_without_facts_and_bounded(self):
        turns = (("Which products are at risk?", "PRD-1 is at risk with backlog 5."),)
        transport = ScriptTransport([[read("risk_analysis", product_id="PRD-1")], "answer"])
        self.ask(transport, question="Why is that product at risk?", prior_turns=turns)
        payload = json.loads(transport.payloads[0]["input"][0]["content"])
        self.assertEqual(payload["conversation_history"],
                         [{"question": "Which products are at risk?", "answer": "PRD-1 is at risk with backlog 5."}])
        self.assertIn(s6.COPILOT_HISTORY_SENTENCE, transport.payloads[0]["instructions"])
        self.assertIn(s6.COPILOT_HISTORY_SENTENCE, transport.payloads[1]["instructions"])
        empty = ScriptTransport([[read("risk_analysis")], "answer"])
        self.ask(empty, now=200.0, question="Which products are at risk now?")
        self.assertNotIn("conversation_history", json.loads(empty.payloads[0]["input"][0]["content"]))

    def test_invalid_history_is_rejected_before_dispatch(self):
        for turns in ((("q", "a"),) * 4, (("q", "a" * 401),), (("q", ""),), (["q", "a"],)):
            with self.subTest(turns=str(turns)[:40]):
                transport = ScriptTransport(["answer"])
                with self.assertRaises(CloudAIRejected) as caught:
                    self.ask(transport, prior_turns=turns)
                self.assertEqual(caught.exception.code, "CONTEXT_INVALID")
                self.assertEqual(transport.payloads, [])

    def test_a_number_only_in_history_cannot_be_shown(self):
        def answer_with_history_number(body):
            proposed = answer_from(body)
            proposed["segments"][0]["text"] = "Backlog was 777 units earlier."
            return json.dumps(proposed)

        class Transport(ScriptTransport):
            def create(self, payload, *, api_key, timeout_seconds):
                body = json.loads(payload)
                if any(i.get("type") == "function_call_output" for i in body["input"]):
                    self.payloads.append(body)
                    return _response([_message(answer_with_history_number(body))], len(self.payloads))
                return super().create(payload, api_key=api_key, timeout_seconds=timeout_seconds)

        transport = Transport([[read("service_analysis")]])
        with self.assertRaises(CloudAIRejected) as caught:
            self.ask(transport, question="Summarize the synthetic plan.",
                     prior_turns=(("What is the backlog?", "Backlog was 777 units."),))
        self.assertEqual(caught.exception.code, "ANSWER_REJECTED")


class NoToolRetryTests(P2Base):
    def test_rejected_reply_gets_one_retry_that_may_call_a_function(self):
        transport = ScriptTransport(["Service is 99 percent.", [read("service_analysis")], "answer"])
        answer = self.ask(transport, question="Is service at risk?")
        self.assertTrue(answer.retried)
        self.assertEqual(len(transport.payloads), 3)
        self.assertIn("SUMMARY_UNVERIFIED_NUMBER", transport.payloads[1]["instructions"])
        self.assertEqual(answer.tool_name, "read_planning_section")

    def test_safe_reply_without_numbers_needs_no_retry(self):
        transport = ScriptTransport(["I can only help with planning questions."])
        answer = self.ask(transport, question="Tell me a joke.")
        self.assertIsNone(answer.tool_name)
        self.assertFalse(answer.retried)
        self.assertEqual(len(transport.payloads), 1)


class BudgetTests(P2Base):
    def test_reservation_is_settled_to_reported_usage(self):
        transport = ScriptTransport([[read("service_analysis")], "answer"], usage=(1000, 200))
        answer = self.ask(transport, question="Summarize the synthetic plan.")
        price = Decimal("0.10") * 1000 + Decimal("0.50") * 200
        self.assertEqual(answer.estimated_usd_reserved, 2 * price / Decimal(1_000_000))
        usage = self.service._sessions[self.session["_ai_access_nonce"]]
        self.assertEqual(usage.estimated_usd_reserved, answer.estimated_usd_reserved)

    def test_question_cap_stops_further_reads_and_marks_partial(self):
        selection = s6.prepare_selection_request(self.review, role="PLANNER", question="Summarize the synthetic plan.",
                                                 answer_format="v2")
        price = service_module.PricePolicy("gpt-6-luna", Decimal("0.10"), Decimal("0.50"), Decimal("0.35"))
        cap = (price.reserved_cost(len(selection.wire), s6.MAX_OUTPUT_TOKENS)
               + price.reserved_cost(service_module.TOOL_MAX_INPUT_BYTES, s6.MAX_OUTPUT_TOKENS))
        # Reported usage above the reservation: nothing is settled, so no room is left for another read.
        transport = ScriptTransport([[read("service_analysis")], "answer"], usage=(100_000, 8_000))
        with patch.object(service_module, "TOOL_QUESTION_RESERVE_USD_CAP", cap):
            answer = self.ask(transport, question="Summarize the synthetic plan.")
        self.assertEqual((transport.payloads[1]["tools"], transport.payloads[1]["tool_choice"]), ([], "none"))
        self.assertTrue(answer.limit_reached)
        self.assertEqual(answer.answer.answer_status, "PARTIAL")

    def test_retry_counts_toward_the_daily_quota(self):
        transport = ScriptTransport(["Service is 99 percent.", "Still 99 percent."])
        with self.assertRaises(CloudAIRejected):
            self.ask(transport, question="Is service at risk?")
        self.assertEqual(self.service._daily_requests, 2)


class RequestVerificationTests(P2Base):
    def selection(self, **kwargs):
        return s6.prepare_selection_request(self.review, role="PLANNER", question="Show service.",
                                            answer_format="v2", **kwargs)

    def test_round_request_with_tools_after_the_last_round_is_rejected(self):
        request = self.selection()
        gateway = self.gateway()
        sections = ("risk_analysis", "service_analysis", "inventory_analysis", "data_quality")
        for n in range(1, s6.MAX_TOOL_ROUNDS + 1):
            item = call(*read(sections[n - 1]), f"call_{n}")
            turn = s6.ParsedTurn("req_x", (item,), (item,), None, {})
            output = gateway.execute(item).as_response_item()
            if n < s6.MAX_TOOL_ROUNDS:
                request = s6.prepare_tool_round_request(request, turn, (output,), offer_tools=True)
            else:
                with self.assertRaises(s6.Stage6Rejected):
                    s6.prepare_tool_round_request(request, turn, (output,), offer_tools=True)
                final = s6.prepare_tool_round_request(request, turn, (output,), offer_tools=False)
                self.assertEqual(json.loads(final.wire)["tools"], [])

    def test_outputs_must_answer_the_rounds_calls(self):
        request = self.selection()
        item = call(*read("risk_analysis"))
        turn = s6.ParsedTurn("req_x", (item,), (item,), None, {})
        with self.assertRaises(s6.Stage6Rejected):
            s6.prepare_tool_round_request(request, turn, (s6.not_available_output("call_9", "DUPLICATE_CALL"),),
                                          offer_tools=True)
        with self.assertRaises(s6.Stage6Rejected):
            s6.not_available_output("call_1", "MADE_UP_REASON")

    def test_v2_requires_parallel_calls_and_v1_forbids_them(self):
        v2 = json.loads(self.selection().wire)
        v1 = json.loads(s6.prepare_selection_request(self.review, role="PLANNER", question="Show service.").wire)
        self.assertIs(v2["parallel_tool_calls"], True)
        self.assertIs(v1["parallel_tool_calls"], False)
        with self.assertRaises(s6.Stage6Rejected):
            s6.prepare_selection_request(self.review, role="PLANNER", question="Show service.",
                                         prior_turns=(("q", "a"),))


class OfflinePreviewTests(unittest.TestCase):
    def test_new_sections_and_filters_in_the_offline_preview(self):
        calls = select_offline_tool_calls("Show the data quality checks", role="PLANNER", scenario="Baseline")
        self.assertEqual(json.loads(calls[0]["arguments"])["section"], "data_quality")
        calls = select_offline_tool_calls("Inventory of PRD-2 at PLT-1", role="BUYER", scenario="Baseline")
        args = json.loads(calls[0]["arguments"])
        self.assertEqual((args["section"], args["product_id"], args["plant_id"]), ("inventory_analysis", "PRD-2", "PLT-1"))
        calls = select_offline_tool_calls("Show the scenario comparison", role="PLANNER", scenario="Baseline")
        self.assertEqual((calls[0]["name"], json.loads(calls[0]["arguments"])["section"]),
                         ("read_planning_section", "scenario_comparison"))
        self.assertEqual(select_offline_tool_calls("Show the scenario comparison", role="BUYER",
                                                   scenario="Baseline")[0]["name"], "read_planning_section")


class HistorySummaryUITests(unittest.TestCase):
    def test_history_summary_uses_fact_and_insight_text_and_is_bounded(self):
        from types import SimpleNamespace
        from dashboard.copilot_view import _history_summary
        answer = SimpleNamespace(summary="ignored", segments=(
            {"type": "FACT", "text": "PRD-1 is  at risk."}, {"type": "INSIGHT", "text": "Likely capacity."},
            {"type": "RECOMMENDATION", "text": "Expedite."}))
        self.assertEqual(_history_summary(answer), "PRD-1 is at risk. Likely capacity.")
        long = SimpleNamespace(summary="x" * 1000, segments=())
        self.assertEqual(len(_history_summary(long)), s6.MAX_HISTORY_ANSWER_CHARS)


if __name__ == "__main__":
    unittest.main()
