"""Stage 4.3 synthetic offline intent -> mock selection -> verified tool -> answer."""
import json
from copy import deepcopy
from io import BytesIO
import unittest
from unittest.mock import patch

import pandas as pd

from src.ai_brief.workflow import prepare_brief
from src.ai_copilot.local_tool_contracts import LocalToolRejected, validate_local_tool_call
from src.ai_copilot.local_tool_gateway import LocalPlanningToolGateway, _SourceResult
from src.ai_copilot.local_tool_orchestrator import (
    LocalToolOrchestrator, ScriptedOfflineFunctionProvider,
)
from src.synthetic_context import SyntheticHarness
from src.scenario_generator import generate_sequential_scenarios


def function(name, args, call_id="call_one"):
    return {"type": "function_call", "name": name,
            "arguments": json.dumps(args), "call_id": call_id}


class Stage4LocalEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.harness = SyntheticHarness()
        outcome = prepare_brief(cls.harness, cls.harness.issue("Baseline"))
        assert outcome.status == "VALIDATED"
        cls.review = outcome.review

    @classmethod
    def tearDownClass(cls):
        cls.harness.close()

    def answer(self, question, calls, role="PLANNER", harness=True):
        gateway = LocalPlanningToolGateway(self.review, role=role,
            harness=self.harness if harness else None)
        return LocalToolOrchestrator(gateway, ScriptedOfflineFunctionProvider(tuple(calls))).run(question)

    def assert_source_equal(self, answer, section):
        result = answer.executions[0].result
        source = self.review.verify()[section]["records"]
        self.assertEqual([r["values"] for r in result["records"]],
                         [r["values"] for r in source])
        for fact in answer.facts:
            self.assertTrue(any(r["source_ref"] == fact["source_ref"] and
                r["values"].get(fact["field"]) == fact["value"]
                for execution in answer.executions for r in execution.result["records"]))

    def test_demand_query(self):
        answer = self.answer("What is scenario qualified demand?",
            [function("read_planning_section", {"section": "planning_summary"})])
        self.assert_source_equal(answer, "planning_summary")
        self.assertTrue(any(f["field"] == "Scenario_Qualified_Demand" for f in answer.facts))

    def test_buyer_inventory_risk(self):
        answer = self.answer("Which inventory risk should a buyer review?",
            [function("read_planning_section", {"section": "inventory_analysis"})], role="BUYER")
        self.assert_source_equal(answer, "inventory_analysis")

    def test_capacity_bottleneck(self):
        answer = self.answer("Where is capacity constrained?",
            [function("read_planning_section", {"section": "capacity_analysis"})])
        self.assert_source_equal(answer, "capacity_analysis")
        self.assertTrue(any(f["field"] == "Bottleneck_Plant_Weeks" for f in answer.facts))

    def test_service_level(self):
        answer = self.answer("What is the service level?",
            [function("read_planning_section", {"section": "service_analysis"})])
        self.assert_source_equal(answer, "service_analysis")
        self.assertTrue(any(f["field"] == "Demand_Fulfillment_Rate" for f in answer.facts))

    def test_controlled_scenario_analysis(self):
        answer = self.answer("Inspect demand surge service outcome",
            [function("inspect_synthetic_scenario", {"scenario": "Demand_Surge",
                "section": "service_analysis"})])
        result = answer.executions[0].result
        direct = prepare_brief(self.harness, self.harness.issue("Demand_Surge"))
        self.assertEqual(result["scenario_id"], "Demand_Surge")
        self.assertEqual([r["values"] for r in result["records"]],
            [r["values"] for r in direct.review.verify()["service_analysis"]["records"]])

    def test_multi_step_request(self):
        answer = self.answer("Compare demand and service",
            [function("read_planning_section", {"section": "planning_summary"}, "call_a"),
             function("read_planning_section", {"section": "service_analysis"}, "call_b")])
        self.assertEqual(len(answer.executions), 2)
        self.assertEqual({e.result["section"] for e in answer.executions},
                         {"planning_summary", "service_analysis"})
        self.assert_source_equal(answer, "planning_summary")

    def test_no_tool_request(self):
        answer = self.answer("Hello", [])
        self.assertEqual(answer.executions, ())
        self.assertEqual(answer.facts, ())
        self.assertNotIn("0", answer.summary)

    def test_unauthorized_request(self):
        with self.assertRaises(LocalToolRejected) as caught:
            self.answer("Run a shell", [function("run_shell", {"command": "echo"})])
        self.assertEqual(caught.exception.code, "TOOL_UNKNOWN")

    def test_missing_or_malformed_parameters(self):
        for args, code in (("{}", "ARGUMENTS_SCHEMA_INVALID"),
                           ('{"section":', "ARGUMENTS_INVALID")):
            with self.subTest(args=args):
                item = {"type": "function_call", "name": "read_planning_section",
                        "arguments": args, "call_id": "call_one"}
                with self.assertRaises(LocalToolRejected) as caught:
                    self.answer("Risk?", [item])
                self.assertEqual(caught.exception.code, code)

    def test_unavailable_planning_scenario(self):
        with self.assertRaises(LocalToolRejected) as caught:
            self.answer("Inspect demand surge", [function("inspect_synthetic_scenario",
                {"scenario": "Demand_Surge", "section": "service_analysis"})], harness=False)
        self.assertEqual(caught.exception.code, "SCENARIO_SOURCE_UNAVAILABLE")

    def test_mock_explanation_uses_exact_tool_fact(self):
        item = function("read_planning_section", {"section": "planning_summary"})
        gateway = LocalPlanningToolGateway(self.review, role="PLANNER")
        result = gateway.execute(item).result
        record = next(r for r in result["records"] if "Scenario_Qualified_Demand" in r["values"])
        fact = {"tool_name": "read_planning_section", "scenario_id": result["scenario_id"],
                "source_ref": record["source_ref"], "field": "Scenario_Qualified_Demand",
                "value": record["values"]["Scenario_Qualified_Demand"]}
        provider = ScriptedOfflineFunctionProvider((item,), explanation={
            "summary": "Demand is based on verified Planning evidence.", "facts": [fact]})
        answer = LocalToolOrchestrator(gateway, provider).run("Explain demand")
        self.assertEqual(answer.facts, (fact,))
        self.assertEqual(answer.summary, "Demand is based on verified Planning evidence.")

    def test_fabricated_kpi_and_invalid_explanation_rejected(self):
        item = function("read_planning_section", {"section": "planning_summary"})
        gateway = LocalPlanningToolGateway(self.review, role="PLANNER")
        result = gateway.execute(item).result
        record = next(r for r in result["records"] if "Scenario_Qualified_Demand" in r["values"])
        fact = {"tool_name": "read_planning_section", "scenario_id": result["scenario_id"],
                "source_ref": record["source_ref"], "field": "Scenario_Qualified_Demand",
                "value": record["values"]["Scenario_Qualified_Demand"]}
        wrong = deepcopy(fact)
        wrong["value"] = fact["value"] + 1
        candidates = (
            ({"summary": "Verified demand signal.", "facts": [wrong]}, "EXPLANATION_FACT_MISMATCH"),
            ({"summary": "Service is 99 percent.", "facts": [fact]}, "EXPLANATION_INVALID"),
            ({"summary": "Verified demand signal.", "facts": [{"field": "Scenario_Qualified_Demand"}]}, "EXPLANATION_INVALID"),
            ({"summary": "Verified demand signal.", "facts": []}, "EXPLANATION_INVALID"),
        )
        for explanation, code in candidates:
            with self.subTest(code=code, explanation=explanation["summary"]):
                provider = ScriptedOfflineFunctionProvider((item,), explanation=explanation)
                with self.assertRaises(LocalToolRejected) as caught:
                    LocalToolOrchestrator(gateway, provider).run("Explain demand")
                self.assertEqual(caught.exception.code, code)

    def test_empty_missing_invalid_and_conflicting_tool_result_rejected(self):
        item = function("read_planning_section", {"section": "planning_summary"})
        gateway = LocalPlanningToolGateway(self.review, role="PLANNER")
        spec, args = validate_local_tool_call(item["name"], item["arguments"], role="PLANNER")
        original = gateway._perform(spec, args)
        variants = []
        empty = deepcopy(original.result); empty["records"] = []
        variants.append((empty, "RESULT_INVALID"))
        missing = deepcopy(original.result); missing.pop("run_id")
        variants.append((missing, "RESULT_INVALID"))
        invalid_type = deepcopy(original.result); invalid_type["records"][0]["values"] = []
        variants.append((invalid_type, "RESULT_INVALID"))
        conflicting = deepcopy(original.result)
        target = next(r for r in conflicting["records"] if "Scenario_Qualified_Demand" in r["values"])
        target["values"]["Scenario_Qualified_Demand"] += 1
        variants.append((conflicting, "RESULT_PROVENANCE_INVALID"))
        wrong_run = deepcopy(original.result); wrong_run["run_id"] = "R-999"
        variants.append((wrong_run, "RESULT_PROVENANCE_INVALID"))
        for value, code in variants:
            with self.subTest(code=code):
                with patch.object(gateway, "_perform", return_value=_SourceResult(original.review, value)):
                    with self.assertRaises(LocalToolRejected) as caught:
                        gateway.execute(item)
                self.assertEqual(caught.exception.code, code)

    def engine_inputs(self):
        files = dict(self.harness.snapshot(self.harness.issue("Baseline")))
        demand = pd.read_csv(BytesIO(files["weekly_demand"]), parse_dates=["Order_Date"])
        capacity = pd.read_csv(BytesIO(files["capacity_baseline"]), parse_dates=["Order_Date"])
        manifest = json.loads(files["run_manifest"])
        return files, demand, capacity, manifest["Configuration"]["scenarios"]

    def test_parameterized_planning_engine_matches_published_scenarios(self):
        files, demand, capacity, definitions = self.engine_inputs()
        original_demand, original_capacity = demand.copy(deep=True), capacity.copy(deep=True)
        generated_demand, generated_pools = generate_sequential_scenarios(demand, capacity, definitions)
        published_demand = pd.read_csv(BytesIO(files["scenario_snapshot"]), parse_dates=["Order_Date"])
        published_pools = pd.read_csv(BytesIO(files["capacity_pools"]), parse_dates=["Order_Date"])
        for generated, published, key in (
            (generated_demand, published_demand, ["Scenario", "Plant_ID", "Product Card Id", "Order_Date"]),
            (generated_pools, published_pools, ["Scenario", "Plant_ID", "Order_Date"]),
        ):
            columns = sorted(set(generated) & set(published))
            left = generated.sort_values(key)[columns].reset_index(drop=True)
            right = published.sort_values(key)[columns].reset_index(drop=True)
            pd.testing.assert_frame_equal(left, right, check_dtype=False,
                                          check_exact=False, atol=1e-12, rtol=1e-12)
        pd.testing.assert_frame_equal(demand, original_demand)
        pd.testing.assert_frame_equal(capacity, original_capacity)

    def test_parameterized_engine_accepts_multiple_valid_combinations(self):
        _, demand, capacity, definitions = self.engine_inputs()
        base = definitions[0]
        valid = [base,
            {"Scenario": "Custom_Demand", "Demand_Multiplier": 1.15,
             "Capacity_Multiplier": 1.0, "Disruption_Plants": [],
             "Disruption_Weeks": None, "Backlog_Policy": "CARRY_FORWARD"},
            {"Scenario": "Custom_Combined", "Demand_Multiplier": 1.25,
             "Capacity_Multiplier": 0.7, "Disruption_Plants": ["P1"],
             "Disruption_Weeks": [capacity.Order_Date.iloc[0].strftime("%Y-%m-%d")],
             "Backlog_Policy": "LOST_SALES"},
        ]
        scenario_demand, pools = generate_sequential_scenarios(demand, capacity, valid)
        self.assertEqual(set(scenario_demand.Scenario), {d["Scenario"] for d in valid})
        self.assertEqual(set(pools.Scenario), {d["Scenario"] for d in valid})
        self.assertTrue((scenario_demand.Scenario_Qualified_Demand >= 0).all())
        self.assertTrue((pools.Available_Workload_Capacity >= 0).all())

    def test_parameterized_engine_rejects_missing_invalid_and_conflicting_inputs(self):
        _, demand, capacity, definitions = self.engine_inputs()
        base = definitions[0]
        bad = [
            [{"Scenario": "Custom", "Demand_Multiplier": 1.2}],
            [base, dict(definitions[1], Demand_Multiplier=-1)],
            [base, dict(definitions[2], Capacity_Multiplier=1.5)],
            [base, dict(definitions[2], Capacity_Multiplier=0.8, Disruption_Plants=[])],
            [base, dict(definitions[2], Backlog_Policy="UNKNOWN")],
            [base, dict(definitions[2], Disruption_Weeks=["1990-01-07"])],
            [base, dict(base, Scenario="Baseline", Demand_Multiplier=1.1)],
        ]
        for definitions_case in bad:
            with self.subTest(definitions=definitions_case):
                with self.assertRaises(ValueError):
                    generate_sequential_scenarios(demand, capacity, definitions_case)


if __name__ == "__main__":
    unittest.main()
