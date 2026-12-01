"""Stage 4.1 closed registry and role policy, without executing tools."""
import json
import unittest

from src.ai_copilot.local_tool_contracts import (
    LocalToolRejected, local_tool_definitions, validate_local_tool_call,
    validate_local_tool_result,
)


class LocalToolContractTests(unittest.TestCase):
    def test_planner_and_buyer_definitions_are_isolated_copies(self):
        planner = local_tool_definitions("PLANNER")
        buyer = local_tool_definitions("BUYER")
        self.assertEqual([x["name"] for x in planner],
                         ["read_planning_section", "inspect_synthetic_scenario",
                          "simulate_synthetic_what_if"])
        self.assertEqual([x["name"] for x in buyer], ["read_planning_section"])
        planner[0]["parameters"]["properties"]["section"]["enum"].clear()
        self.assertTrue(local_tool_definitions("PLANNER")[0]["parameters"]["properties"]["section"]["enum"])

    def test_closed_arguments_and_roles(self):
        spec, parsed = validate_local_tool_call("read_planning_section",
            '{"section":"planning_summary"}', role="PLANNER")
        self.assertEqual(parsed["section"], "planning_summary")
        for name, args, role, code in (
            ("unknown", "{}", "PLANNER", "TOOL_UNKNOWN"),
            ("inspect_synthetic_scenario", '{"scenario":"Baseline","section":"planning_summary"}', "BUYER", "ROLE_FORBIDDEN"),
            ("read_planning_section", '{"section":"capacity_analysis"}', "BUYER", "ROLE_FORBIDDEN"),
            ("read_planning_section", '{"section":"planning_summary","extra":1}', "PLANNER", "ARGUMENTS_SCHEMA_INVALID"),
            ("read_planning_section", '{"section":"planning_summary","section":"risk_analysis"}', "PLANNER", "ARGUMENTS_INVALID"),
            ("read_planning_section", '{"section":"missing"}', "PLANNER", "ARGUMENTS_SCHEMA_INVALID"),
        ):
            with self.subTest(name=name, args=args, role=role):
                with self.assertRaises(LocalToolRejected) as caught:
                    validate_local_tool_call(name, args, role=role)
                self.assertEqual(caught.exception.code, code)
                self.assertNotIn(args, str(caught.exception))

    def test_result_contract_rejects_empty_or_extra(self):
        spec, _ = validate_local_tool_call("read_planning_section",
            '{"section":"planning_summary"}', role="PLANNER")
        good = {"tool_name": spec.name, "run_id": "R-1", "scenario_id": "Baseline",
                "context_id": "ctx-test", "section": "planning_summary",
                "records": [{"kind": "summary", "source_ref": "s1", "values": {"Scenario_Qualified_Demand": 4}}]}
        self.assertEqual(validate_local_tool_result(spec, good), good)
        for bad in (dict(good, records=[]), dict(good, extra=True)):
            with self.assertRaises(LocalToolRejected):
                validate_local_tool_result(spec, bad)


    def test_planner_tool_descriptions_separate_active_scenario_reads(self):
        # Live 2026-12-01: an autonomous Planner selected a non-expected registered
        # tool for an active-Baseline question; descriptions must not overlap.
        tools = {x["name"]: x["description"] for x in local_tool_definitions("PLANNER")}
        self.assertIn("active scenario", tools["read_planning_section"])
        self.assertIn("different", tools["inspect_synthetic_scenario"])
        self.assertIn("read_planning_section", tools["inspect_synthetic_scenario"])
        self.assertIn("what-if", tools["simulate_synthetic_what_if"])

if __name__ == "__main__":
    unittest.main()
