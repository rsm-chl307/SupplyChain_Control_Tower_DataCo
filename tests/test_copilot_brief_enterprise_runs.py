"""Copilot brief for line/material runs, Lost_Sales_Pct runs and runs with a countermeasure scenario.

Owner decision 2026-12-14: the brief contract accepts the enterprise source datasets, the two reviewed
limitations a line/material run publishes, and scenarios that set Lost_Sales_Pct instead of Backlog_Policy.
Before this, prepare_brief returned BLOCKED for these runs (since the enterprise-realism release).
"""
from __future__ import annotations

import copy
import json
import tempfile
import unittest
from unittest import mock
from pathlib import Path

from src.ai_brief.adapter import load_context
from src.ai_brief.builder import LIMITATIONS, build_draft
from src.ai_brief.contract import BriefRejected
from src.ai_brief.workflow import prepare_brief
from src.ai_copilot.local_tool_gateway import LocalPlanningToolGateway
from src.run_planning import run_csv_planning
from src.synthetic_context import SyntheticHarness

ROOT = Path(__file__).resolve().parents[1]
ENTERPRISE = ROOT / "examples/planning/synthetic_enterprise"
REALISTIC = ROOT / "examples/planning/synthetic_realistic"
NO_FILTER = {"product_id": None, "plant_id": None, "week": None, "sort_by": None, "sort_order": None, "limit": None}


def config(inputs: Path, *, lost_pcts: list[float] | None = None, levers: dict | None = None) -> dict:
    data = json.loads((inputs / "config.json").read_text(encoding="utf-8"))
    if lost_pcts is not None:
        for definition, pct in zip(data["scenarios"], lost_pcts):
            definition.pop("Backlog_Policy", None)
            definition["Lost_Sales_Pct"] = pct
    if levers is not None:
        extra = copy.deepcopy(next(d for d in data["scenarios"] if d["Scenario"] == "Combined_Stress"))
        extra["Scenario"] = "Combined_Stress_Countermeasures"
        extra["Countermeasures"] = {"Base_Scenario": "Combined_Stress", **levers}
        data["scenarios"].append(extra)
    data.update(data_mode="USER_DATA", assumption_version="streamlit-user-upload-v1")
    return data


def publish(inputs: Path, **kwargs) -> Path:
    paths = run_csv_planning(config(inputs, **kwargs), inputs_dir=inputs, output_root=tempfile.mkdtemp())
    return paths["run_manifest"].parent


class EnterpriseRunBriefTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.line_run = publish(ENTERPRISE)
        cls.pct_run = publish(REALISTIC, lost_pcts=[0, 30, 100, 50])
        cls.cm_run = publish(ENTERPRISE, levers={"Extra_Line_Hours": [{"Line_ID": "P1-FW1", "Week": "2017-01-29", "Hours": 40}]})

    def brief(self, run_dir: Path, scenario: str):
        harness = SyntheticHarness(fixture_id="published_run", run_dir=run_dir)
        self.addCleanup(harness.close)
        outcome = prepare_brief(harness, harness.issue(scenario), profile="copilot")
        self.assertEqual(outcome.status, "VALIDATED")
        return harness, outcome

    def records(self, outcome, section: str, kind: str) -> list[dict]:
        return [r["values"] for r in json.loads(outcome.review.canonical_json)[section]["records"] if r["kind"] == kind]

    def test_line_material_run_brief_and_tools(self):
        harness, outcome = self.brief(self.line_run, "Combined_Stress")
        limits = [v["Limitations"] for v in self.records(outcome, "system_limitations", "limitation")]
        self.assertIn(LIMITATIONS[-1], limits)
        datasets = {v["Dataset"] for v in self.records(outcome, "data_quality", "source")}
        self.assertTrue({"lines", "materials", "bom", "open_purchase_orders"} <= datasets)
        gateway = LocalPlanningToolGateway(outcome.review, role="PLANNER", harness=harness, copilot=True)
        call = {"type": "function_call", "call_id": "call_1", "name": "read_planning_section",
                "arguments": json.dumps({"section": "risk_analysis", **NO_FILTER})}
        self.assertTrue(gateway.execute(call).result["records"])

    def test_lost_sales_pct_scenario_carries_policy_and_share(self):
        for scenario, policy, pct in (("Baseline", "CARRY_FORWARD", 0.0), ("Demand_Surge", "PARTIAL_LOST_SALES", 30.0),
                                      ("Capacity_Disruption", "LOST_SALES", 100.0)):
            with self.subTest(scenario=scenario):
                _, outcome = self.brief(self.pct_run, scenario)
                (row,) = self.records(outcome, "planning_summary", "scenario_config")
                self.assertEqual((row["Backlog_Policy"], row["Lost_Sales_Pct"]), (policy, pct))

    def test_backlog_policy_only_scenario_gets_derived_share(self):
        _, outcome = self.brief(publish(REALISTIC), "Combined_Stress")
        (row,) = self.records(outcome, "planning_summary", "scenario_config")
        self.assertEqual((row["Backlog_Policy"], row["Lost_Sales_Pct"]), ("CARRY_FORWARD", 0.0))

    def test_run_with_countermeasure_scenario_keeps_standard_briefs(self):
        harness, outcome = self.brief(self.cm_run, "Combined_Stress")
        gateway = LocalPlanningToolGateway(outcome.review, role="PLANNER", harness=harness, copilot=True)
        call = {"type": "function_call", "call_id": "call_1", "name": "inspect_synthetic_scenario",
                "arguments": json.dumps({"scenario": "Baseline", "section": "service_analysis", **NO_FILTER})}
        self.assertTrue(gateway.execute(call).result["records"])

    def test_unreviewed_limitation_is_still_rejected(self):
        harness = SyntheticHarness(fixture_id="published_run", run_dir=self.line_run)
        self.addCleanup(harness.close)
        source = load_context(harness, harness.issue("Baseline"))
        with mock.patch("src.ai_brief.builder.LIMITATIONS", LIMITATIONS[:5]), self.assertRaises(BriefRejected):
            build_draft(source, profile="copilot")

if __name__ == "__main__":
    unittest.main()
