"""The Copilot what-if on a plan with lines and materials equals the published scenarios (Owner 2026-12-30)."""
import json
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path

import pandas as pd

from src.ai_brief.workflow import prepare_brief
from src.ai_copilot.local_tool_contracts import LocalToolRejected
from src.ai_copilot.local_tool_gateway import LocalPlanningToolGateway
from src.ai_copilot.local_whatif import simulate_local_whatif
from src.run_planning import run_csv_planning
from src.synthetic_context import LINE_INPUT_ARTIFACTS, ContextRejected, SyntheticHarness

DEMO = Path(__file__).resolve().parents[1] / "examples/planning/synthetic_enterprise"


class LineWhatIfTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        config = json.loads((DEMO / "config.json").read_text())
        for definition in config["scenarios"]:  # A partial loss must be the same in the what-if.
            definition["Lost_Sales_Pct"] = 25
        cls.run_dir = run_csv_planning(config, inputs_dir=DEMO, output_root=cls.folder.name)["run_manifest"].parent
        kpis = pd.read_csv(cls.run_dir / "performance_result.csv")
        cls.published = kpis[kpis.Aggregation_Level.eq("Scenario")].set_index("Scenario")

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_what_if_equals_the_published_scenarios(self):
        with SyntheticHarness(fixture_id="published_run", run_dir=self.run_dir) as harness:
            review = prepare_brief(harness, harness.issue("Baseline"), profile="copilot").review
            gateway = LocalPlanningToolGateway(review, role="PLANNER", harness=harness, copilot=True)
            for n, (scenario, demand, capacity) in enumerate((("Capacity_Disruption", 1.0, 0.8),
                                                              ("Combined_Stress", 1.1, 0.8))):
                result = gateway.execute({
                    "type": "function_call", "name": "simulate_synthetic_what_if", "call_id": f"call_{n}",
                    "arguments": json.dumps({"plant_id": "PLT-1", "demand_multiplier": demand,
                                             "capacity_multiplier": capacity})}).result
                records = {r["kind"]: r["values"] for r in result["records"][:3]}
                for kind, name in (("SIMULATED_SCENARIO_KPI", scenario), ("BASELINE_KPI", "Baseline")):
                    for field, value in records[kind].items():
                        self.assertAlmostEqual(value, float(self.published.loc[name, field]), places=6,
                                               msg=f"{scenario} {kind} {field}")

    def test_changed_line_input_is_rejected(self):
        with SyntheticHarness(fixture_id="published_run", run_dir=self.run_dir) as harness:
            context = harness.issue("Baseline")
            path = harness._run_path / "line_input_lines.csv"
            path.write_bytes(path.read_bytes() + b"\n")
            with self.assertRaises(ContextRejected):
                harness.snapshot(context)

    def test_older_line_run_without_inputs_is_refused(self):
        with tempfile.TemporaryDirectory() as root:
            old = Path(root) / self.run_dir.name
            old.mkdir()
            manifest = json.loads((self.run_dir / "run_manifest.json").read_text())
            for name in LINE_INPUT_ARTIFACTS:
                manifest["Artifacts"].pop(name)
            for entry in manifest["Artifacts"].values():
                payload = (self.run_dir / entry["Path"]).read_bytes()
                self.assertEqual(sha256(payload).hexdigest(), entry["SHA256"])
                (old / entry["Path"]).write_bytes(payload)
            (old / "run_manifest.json").write_text(json.dumps(manifest))
            with SyntheticHarness(fixture_id="published_run", run_dir=old) as harness:
                with self.assertRaises(LocalToolRejected):
                    simulate_local_whatif(harness, harness.issue("Baseline"),
                                          {"plant_id": "PLT-1", "demand_multiplier": 1.0, "capacity_multiplier": 0.8},
                                          context_id="c", planning_run_id="R-1", profile="copilot")


if __name__ == "__main__":
    unittest.main()
