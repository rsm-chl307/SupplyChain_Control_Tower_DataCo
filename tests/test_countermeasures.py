"""Planner/Buyer SCOPE WP-2: countermeasure levers as a fifth scenario (engine change approved 2026-12-14).

Each lever: normal case, limit refused, and the single-pool variant. The four standard scenarios
must be unchanged, the fifth result must pass the validators, and the output must be deterministic.
"""
from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from src.countermeasures import CountermeasureError, countermeasures_by_scenario, parse_countermeasures
from src.run_planning import run_csv_planning

ROOT = Path(__file__).resolve().parents[1]
ENTERPRISE = ROOT / "examples/planning/synthetic_enterprise"
REALISTIC = ROOT / "examples/planning/synthetic_realistic"
CM = "Combined_Stress_Countermeasures"


def config_with(inputs: Path, levers: dict | None) -> dict:
    config = json.loads((inputs / "config.json").read_text(encoding="utf-8"))
    if levers is not None:
        base = next(d for d in config["scenarios"] if d["Scenario"] == "Combined_Stress")
        extra = copy.deepcopy(base)
        extra["Scenario"] = CM
        extra["Countermeasures"] = {"Base_Scenario": "Combined_Stress", **levers}
        config["scenarios"].append(extra)
    return config


def run(inputs: Path, levers: dict | None) -> dict[str, pd.DataFrame]:
    paths = run_csv_planning(config_with(inputs, levers), inputs_dir=inputs, output_root=tempfile.mkdtemp())
    return {name: pd.read_csv(path) for name, path in paths.items() if name != "run_manifest"}


LINE_LEVERS = {
    "Extra_Line_Hours": [{"Line_ID": "P1-FW1", "Week": "2017-01-29", "Hours": 40}],
    "PO_Arrival_Changes": [{"PO_ID": "PO-0002", "New_Week": "2017-01-29"}],
    "Priority_Changes": [{"Product_ID": "1003", "Planning_Priority": 1}],
}


class LineModelCountermeasureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plain = run(ENTERPRISE, None)
        cls.with_cm = run(ENTERPRISE, LINE_LEVERS)

    def standard(self, frame: pd.DataFrame) -> pd.DataFrame:
        frame = frame[frame.Scenario.ne(CM)].drop(columns=["Run_ID"])
        return frame.reset_index(drop=True)

    def test_four_standard_scenarios_unchanged(self):
        for name in ("allocation_result", "capacity_pools", "line_results", "material_results", "planned_purchase_orders"):
            pd.testing.assert_frame_equal(self.standard(self.plain[name]), self.standard(self.with_cm[name]), obj=name)

    def test_fifth_result_published_and_validated(self):
        self.assertIn(CM, set(self.with_cm["allocation_result"].Scenario))
        self.assertIn(CM, set(self.with_cm["performance_result"].Scenario))
        self.assertTrue(self.with_cm["validation_result"].Passed.all())

    def test_extra_line_hours(self):
        lines = self.with_cm["line_results"]
        row = lambda s: lines[(lines.Scenario == s) & (lines.Line_ID == "P1-FW1") & (lines.Order_Date == "2017-01-29")].iloc[0]
        self.assertAlmostEqual(row(CM).Available_Hours, row("Combined_Stress").Available_Hours + 40)
        other = lines[(lines.Line_ID == "P1-FW1") & (lines.Order_Date == "2017-02-05") & lines.Scenario.isin([CM, "Combined_Stress"])]
        self.assertEqual(other.Available_Hours.nunique(), 1)  # only the chosen week changes

    def test_po_pull_in_moves_arrival_not_quantity(self):
        materials = self.with_cm["material_results"]
        key = (materials.Plant_ID == "P1") & (materials.Material_ID == "MEMBRANE")
        moved = materials[key & (materials.Scenario == CM)].set_index("Order_Date").Open_PO_Receipts
        base = materials[key & (materials.Scenario == "Combined_Stress")].set_index("Order_Date").Open_PO_Receipts
        self.assertAlmostEqual(moved.sum(), base.sum())
        self.assertGreater(moved["2017-01-29"], base["2017-01-29"])
        self.assertLess(moved["2017-02-05"], base["2017-02-05"])

    def test_priority_change_only_in_countermeasure_scenario(self):
        states = self.with_cm["allocation_result"]
        product = states["Product Card Id"].astype(str).eq("1003")
        self.assertEqual(set(states[product & states.Scenario.eq(CM)].Planning_Priority), {1})
        self.assertNotIn(1, set(states[product & states.Scenario.eq("Combined_Stress")].Planning_Priority))

    def test_deterministic(self):
        again = run(ENTERPRISE, LINE_LEVERS)
        for name in ("allocation_result", "line_results", "material_results"):
            pd.testing.assert_frame_equal(self.with_cm[name].drop(columns=["Run_ID"]), again[name].drop(columns=["Run_ID"]), obj=name)


class LeverLimitTests(unittest.TestCase):
    def refused(self, inputs: Path, levers: dict, text: str) -> None:
        with self.assertRaises(CountermeasureError) as raised:
            run(inputs, levers)
        self.assertIn(text, str(raised.exception))

    def test_line_hours_above_168_refused(self):
        self.refused(ENTERPRISE, {"Extra_Line_Hours": [{"Line_ID": "P1-FW1", "Week": "2017-01-29", "Hours": 200}]}, "at most 168")

    def test_po_cannot_move_later_or_be_unknown(self):
        self.refused(ENTERPRISE, {"PO_Arrival_Changes": [{"PO_ID": "PO-0002", "New_Week": "2017-04-23"}]}, "only arrive earlier")
        self.refused(ENTERPRISE, {"PO_Arrival_Changes": [{"PO_ID": "PO-9999", "New_Week": "2017-01-08"}]}, "not an open purchase order")

    def test_plant_capacity_lever_refused_with_lines(self):
        self.refused(ENTERPRISE, {"Extra_Plant_Capacity": [{"Plant_ID": "P1", "Week": "2017-01-08", "Capacity": 10}]}, "single-pool")

    def test_line_levers_refused_in_single_pool(self):
        self.refused(REALISTIC, {"Extra_Line_Hours": [{"Line_ID": "L1", "Week": "2017-01-08", "Hours": 5}]}, "production line")

    def test_plant_capacity_above_100_percent_refused(self):
        self.refused(REALISTIC, {"Extra_Plant_Capacity": [{"Plant_ID": "P1", "Week": "2017-01-08", "Capacity": 1000}]}, "100%")

    def test_parse_rules(self):
        with self.assertRaises(CountermeasureError):
            parse_countermeasures({"Countermeasures": {"Base_Scenario": "Baseline"}})  # no lever
        with self.assertRaises(CountermeasureError):
            parse_countermeasures({"Countermeasures": {"Base_Scenario": "Baseline",
                                                       "Priority_Changes": [{"Product_ID": "1", "Planning_Priority": 4}]}})
        lever = {"Base_Scenario": "Nope", "Priority_Changes": [{"Product_ID": "1", "Planning_Priority": 2}]}
        with self.assertRaises(CountermeasureError):
            countermeasures_by_scenario([{"Scenario": "Baseline"}, {"Scenario": "X", "Countermeasures": lever}])
        with self.assertRaises(CountermeasureError):
            countermeasures_by_scenario([{"Scenario": "Baseline", "Countermeasures": {**lever, "Base_Scenario": "X"}},
                                         {"Scenario": "X"}])


class SinglePoolCountermeasureTests(unittest.TestCase):
    def test_extra_plant_capacity(self):
        plain = run(REALISTIC, None)
        result = run(REALISTIC, {"Extra_Plant_Capacity": [{"Plant_ID": "P1", "Week": "2017-01-08", "Capacity": 50}]})
        pools = result["capacity_pools"]
        row = lambda s: pools[(pools.Scenario == s) & (pools.Plant_ID == "P1") & (pools.Order_Date == "2017-01-08")].iloc[0]
        self.assertAlmostEqual(row(CM).Available_Workload_Capacity, row("Combined_Stress").Available_Workload_Capacity + 50)
        self.assertTrue(result["validation_result"].Passed.all())
        standard = lambda frame: frame[frame.Scenario.ne(CM)].drop(columns=["Run_ID"]).reset_index(drop=True)
        pd.testing.assert_frame_equal(standard(plain["allocation_result"]), standard(result["allocation_result"]))


if __name__ == "__main__":
    unittest.main()


class CopilotCompatibilityTests(unittest.TestCase):
    """The Copilot still reads the standard scenarios of a run that has a countermeasure scenario (no new Copilot logic)."""

    def test_brief_and_tool_on_single_pool_countermeasure_run(self):
        from src.ai_brief.workflow import prepare_brief
        from src.ai_copilot.local_tool_gateway import LocalPlanningToolGateway
        from src.synthetic_context import SyntheticHarness
        config = config_with(REALISTIC, {"Extra_Plant_Capacity": [{"Plant_ID": "P1", "Week": "2017-01-08", "Capacity": 50}]})
        config.update(data_mode="USER_DATA", assumption_version="streamlit-user-upload-v1")
        paths = run_csv_planning(config, inputs_dir=REALISTIC, output_root=tempfile.mkdtemp())
        with SyntheticHarness(fixture_id="published_run", run_dir=paths["run_manifest"].parent) as harness:
            self.assertIn(CM, harness._scenarios)
            outcome = prepare_brief(harness, harness.issue("Combined_Stress"), profile="copilot")
            self.assertEqual(outcome.status, "VALIDATED")
            gateway = LocalPlanningToolGateway(outcome.review, role="BUYER", harness=harness)
            execution = gateway.execute({"type": "function_call", "call_id": "call_1", "name": "read_planning_section",
                                         "arguments": json.dumps({"section": "risk_analysis"})})
            self.assertTrue(execution.result["records"])
