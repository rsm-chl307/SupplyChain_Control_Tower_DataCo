"""Copilot record profile (Owner decisions 2026-12-05, Copilot items B, 9a, 9c, 10).

The extended demo brief carries every product's risk row with name and reason, products and plants
use separate aliases, both roles route from identity only, and one tool call returns a full section.
The compact profile (offline stages) is unchanged. No network; no provider call.
"""
import json
import socket
import unittest
from unittest.mock import patch

from src.ai_brief.workflow import prepare_brief
from src.ai_copilot.cloud_ai_service import TOOL_MAX_INPUT_BYTES
from src.ai_copilot.local_tool_contracts import TOOL_RESULT_MAX_BYTES
from src.ai_copilot.local_tool_gateway import LocalPlanningToolGateway
from src.ai_copilot.local_tool_orchestrator import structured_answer_check
from src.ai_copilot.stage6_local_validation import (
    copilot_selection_instructions,
    PLANNER_ROUTING_INSTRUCTIONS, prepare_selection_request, verify_tool_request,
)
from src.synthetic_context import SyntheticHarness


class CopilotRecordProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._deny = patch.object(socket.socket, "connect", side_effect=AssertionError("No network"))
        cls._deny.start()
        cls.harness = SyntheticHarness(fixture_id="extended_v1")
        cls.outcome = prepare_brief(cls.harness, cls.harness.issue("Baseline"), profile="copilot")

    @classmethod
    def tearDownClass(cls):
        cls.harness.close()
        cls._deny.stop()

    def test_brief_lists_every_product_with_name_reason_and_separate_aliases(self):
        self.assertEqual(self.outcome.status, "VALIDATED")
        brief = self.outcome.review.verify()
        risk = [r for r in brief["risk_analysis"]["records"] if r["kind"] == "risk_detail"]
        self.assertEqual(len(risk), 24)  # all products of the extended demo
        records = brief["risk_analysis"]["records"]
        self.assertEqual(records[0]["kind"], "risk_overview")  # counts and totals by code, then the product rows
        self.assertEqual(records[1:25], risk)
        for record in risk:
            values = record["values"]
            self.assertRegex(values["Product Card Id"], r"^PRD-\d+$")
            self.assertTrue(values["Product_Name"])
            self.assertTrue(values["Risk_Reason"])
        plants = {r["values"]["Plant_ID"] for r in brief["capacity_analysis"]["records"] if "Plant_ID" in r["values"]}
        self.assertEqual(plants, {"PLT-1", "PLT-2", "PLT-3"})
        at_risk = sum(r["values"]["Risk_Category"] == "At Risk" for r in risk)
        self.assertEqual(at_risk, 14)  # same count as the Risks page (engine product_risk_ranking)

    def test_aliases_are_shown_as_product_names_and_plant_ids(self):
        from dashboard.copilot_view import _alias_labels, _resolve_aliases
        labels = _alias_labels(self.outcome.review)
        self.assertEqual(labels["PLT-1"], "P1")
        self.assertEqual(labels["PRD-6"], "Performance T-Shirt (1006)")
        self.assertEqual(_resolve_aliases("PRD-6 at PLT-1; PRD-60 unknown", labels),
                         "Performance T-Shirt (1006) at P1; PRD-60 unknown")
        compact = prepare_brief(self.harness, self.harness.issue("Baseline"))
        self.assertEqual(_alias_labels(compact.review), {})

    def test_compact_profile_is_unchanged(self):
        compact = prepare_brief(self.harness, self.harness.issue("Baseline"))
        brief = compact.review.verify()
        self.assertTrue(all(len(brief[s]["records"]) <= 2 for s in ("risk_analysis", "capacity_analysis")))
        self.assertEqual({r["kind"] for r in brief["risk_analysis"]["records"]}, {"risk", "driver"})
        self.assertRegex(brief["risk_analysis"]["records"][0]["values"]["Product Card Id"], r"^P-\d+$")

    def test_both_roles_route_from_identity_only(self):
        for role in ("PLANNER", "BUYER"):
            with self.subTest(role=role):
                request = prepare_selection_request(self.outcome.review, role=role, selection_mode="auto",
                                                    question="Which products are at risk?", answer_format="v2")
                verify_tool_request(request)
                body = json.loads(request.wire)
                # Coverage redesign P2 (Q7/Q8): the v2 routing instructions allow several calls.
                self.assertEqual(body["instructions"], copilot_selection_instructions(PLANNER_ROUTING_INSTRUCTIONS))
                context = json.loads(body["input"][0]["content"])["planning_context"]
                self.assertNotIn("sections", context)
                self.assertLess(len(request.wire), TOOL_MAX_INPUT_BYTES)

    def test_one_tool_call_returns_the_full_risk_section_and_named_answer_validates(self):
        for role in ("PLANNER", "BUYER"):
            with self.subTest(role=role):
                gateway = LocalPlanningToolGateway(self.outcome.review, role=role, harness=self.harness)
                execution = gateway.execute({"type": "function_call", "call_id": "call_1",
                                             "name": "read_planning_section",
                                             "arguments": json.dumps({"section": "risk_analysis"})})
                records = execution.result["records"]
                self.assertEqual(sum(r["kind"] == "risk_detail" for r in records), 24)
                self.assertLess(len(execution.as_response_item()["output"]), TOOL_RESULT_MAX_BYTES)
        first = next(r for r in records if r["kind"] == "risk_detail")
        values, ref, scenario = first["values"], first["source_ref"], execution.result["scenario_id"]
        facts = [{"id": n, "tool_name": "read_planning_section", "scenario_id": scenario, "source_ref": ref,
                  "field": field, "value": values[field]}
                 for n, field in enumerate(("Product_Name", "Risk_Category", "Ending_Backlog"), 1)]
        segments = [{"type": "FACT", "fact_ids": [1, 2, 3],
                     "text": f"{values['Product_Name']} is {values['Risk_Category']} with ending backlog "
                             f"{values['Ending_Backlog']:.1f}."},
                    {"type": "INSIGHT", "fact_ids": [], "text": "This suggests its plant's capacity is binding."}]
        reasons, answer = structured_answer_check((execution,), {"answer_status": "ANSWERED", "segments": segments,
                                                                 "facts": facts},
                                                  question="Which products are at risk?", depth="ANALYTICAL")
        self.assertEqual(reasons, ())
        self.assertIsNotNone(answer)
        # A product name that is not in the tool result is rejected.
        facts[0] = dict(facts[0], value="Imaginary Product")
        reasons, _ = structured_answer_check((execution,), {"answer_status": "ANSWERED", "segments": segments,
                                                            "facts": facts},
                                             question="Which products are at risk?", depth="ANALYTICAL")
        self.assertTrue(reasons)


class CopilotRoundOneFixTests(unittest.TestCase):
    """Owner decisions 2026-12-06 after evaluation Round 1: items D (64 facts), E (1 == 1.0),
    F (per-plant summary) and G (engine risk rank)."""

    @classmethod
    def setUpClass(cls):
        cls._deny = patch.object(socket.socket, "connect", side_effect=AssertionError("No network"))
        cls._deny.start()
        cls.harness = SyntheticHarness(fixture_id="extended_v1")
        cls.review = prepare_brief(cls.harness, cls.harness.issue("Baseline"), profile="copilot").review
        cls.brief = cls.review.verify()

    @classmethod
    def tearDownClass(cls):
        cls.harness.close()
        cls._deny.stop()

    def execute(self, section, role="PLANNER"):
        gateway = LocalPlanningToolGateway(self.review, role=role, harness=self.harness)
        return gateway.execute({"type": "function_call", "call_id": "call_1", "name": "read_planning_section",
                                "arguments": json.dumps({"section": section})})

    def test_plant_summary_matches_the_overview_values(self):
        plants = {r["values"]["Plant_ID"]: r["values"] for r in self.brief["capacity_analysis"]["records"]
                  if r["kind"] == "plant_summary"}
        self.assertEqual(set(plants), {"PLT-1", "PLT-2", "PLT-3"})
        self.assertEqual(plants["PLT-1"]["Bottleneck_Weeks"], 13)  # Overview: P1 13/16 weeks short
        self.assertEqual(plants["PLT-1"]["Plant_Weeks"], 16)
        self.assertAlmostEqual(plants["PLT-3"]["Capacity_Utilization"], 0.58266, places=4)  # Overview: P3 58.3%
        self.assertFalse(self.brief["capacity_analysis"]["selection"]["truncated"])  # every pool still included
        compact = prepare_brief(self.harness, self.harness.issue("Baseline")).review.verify()
        self.assertFalse(any(r["kind"] == "plant_summary" for r in compact["capacity_analysis"]["records"]))

    def test_risk_rank_follows_the_engine_order(self):
        risk = [r["values"] for r in self.brief["risk_analysis"]["records"] if r["kind"] == "risk_detail"]
        self.assertEqual([v["Risk_Rank"] for v in risk], list(range(1, 25)))
        self.assertEqual(risk[0]["Product_Name"], "Performance T-Shirt")  # first of the Overview Top risks

    def test_complete_list_with_more_than_20_facts_is_accepted(self):
        execution = self.execute("risk_analysis")
        scenario = execution.result["scenario_id"]
        rows = [r for r in execution.result["records"] if r["kind"] == "risk_detail"
                and r["values"]["Risk_Category"] == "At Risk"]
        facts, text = [], []
        for record in rows:
            for field in ("Product_Name", "Risk_Category"):
                facts.append({"id": len(facts) + 1, "tool_name": "read_planning_section", "scenario_id": scenario,
                              "source_ref": record["source_ref"], "field": field, "value": record["values"][field]})
            text.append(record["values"]["Product_Name"])
        self.assertEqual(len(facts), 28)  # 14 products x 2 facts, above the old cap of 20
        segments = [{"type": "FACT", "fact_ids": list(range(1, len(facts) + 1)),
                     "text": "At Risk: " + ", ".join(text) + "."},
                    {"type": "INSIGHT", "fact_ids": [], "text": "This suggests several plants are constrained."}]
        reasons, answer = structured_answer_check((execution,), {"answer_status": "ANSWERED", "segments": segments,
                                                                 "facts": facts},
                                                  question="Which products are at risk?", depth="ANALYTICAL")
        self.assertEqual(reasons, ())
        too_many = facts + [dict(facts[0], id=100 + n) for n in range(37)]
        reasons, _ = structured_answer_check((execution,), {"answer_status": "ANSWERED", "segments": segments,
                                                            "facts": too_many},
                                             question="Which products are at risk?", depth="ANALYTICAL")
        self.assertIn("FACT_COUNT_INVALID", reasons)

    def test_group_count_share_and_sum_are_recomputed(self):
        # Owner decision 2026-12-06: counts, sums and shares over groups of cited records.
        execution = self.execute("risk_analysis")
        scenario = execution.result["scenario_id"]
        rows = [r for r in execution.result["records"] if r["kind"] == "risk_detail"]
        facts = []
        for record in rows:
            for field in ("Risk_Category", "Ending_Backlog"):  # 48 facts (cap 64)
                facts.append({"id": len(facts) + 1, "tool_name": "read_planning_section", "scenario_id": scenario,
                              "source_ref": record["source_ref"], "field": field, "value": record["values"][field]})
        at_risk = [r for r in rows if r["values"]["Risk_Category"] == "At Risk"]
        backlog = sum(r["values"]["Ending_Backlog"] for r in at_risk)
        total = sum(r["values"]["Ending_Backlog"] for r in rows)
        ids = list(range(1, len(facts) + 1))

        def check(text):
            segments = [{"type": "FACT", "fact_ids": ids, "text": text},
                        {"type": "INSIGHT", "fact_ids": [], "text": "This suggests capacity is binding."}]
            return structured_answer_check((execution,), {"answer_status": "ANSWERED", "segments": segments,
                                                          "facts": facts},
                                           question="Which products are at risk?", depth="ANALYTICAL")

        share = 100 * len(at_risk) / len(rows)
        reasons, answer = check(f"{len(at_risk)} of {len(rows)} products are At Risk ({share:.1f}%), with a "
                                f"combined ending backlog of {backlog:.1f}, or {100 * backlog / total:.1f}% of the total.")
        self.assertEqual(reasons, ())
        self.assertTrue(any(note.startswith("count of records with Risk_Category = At Risk") for note in answer.derivations))
        reasons, _ = check("997 products are At Risk.")  # no count, sum or pair of cited values gives 997
        self.assertIn("DERIVED_NUMBER_UNVERIFIED", reasons)
        reasons, _ = check(f"Their combined ending backlog is {backlog + 1234.5:.1f}.")
        self.assertIn("DERIVED_NUMBER_UNVERIFIED", reasons)

    def test_equal_number_with_other_json_type_is_accepted_but_other_values_are_not(self):
        execution = self.execute("capacity_analysis")
        record = next(r for r in execution.result["records"] if r["kind"] == "plant_summary"
                      and r["values"]["Plant_ID"] == "PLT-1")
        base = {"id": 1, "tool_name": "read_planning_section", "scenario_id": execution.result["scenario_id"],
                "source_ref": record["source_ref"], "field": "Bottleneck_Weeks"}
        source = record["values"]["Bottleneck_Weeks"]
        other_type = float(source) if type(source) is int else int(source)
        segments = [{"type": "FACT", "fact_ids": [1], "text": "Plant PLT-1 is short of capacity in 13 weeks."},
                    {"type": "INSIGHT", "fact_ids": [], "text": "This suggests PLT-1 is the bottleneck."}]
        reasons, answer = structured_answer_check(
            (execution,), {"answer_status": "ANSWERED", "segments": segments, "facts": [dict(base, value=other_type)]},
            question="How many weeks is plant P1 short?", depth="ANALYTICAL")
        self.assertEqual(reasons, ())
        self.assertEqual(type(answer.facts[0]["value"]), type(source))  # the source value is kept
        reasons, _ = structured_answer_check(
            (execution,), {"answer_status": "ANSWERED", "segments": segments, "facts": [dict(base, value=12)]},
            question="How many weeks is plant P1 short?", depth="ANALYTICAL")
        self.assertIn("FACT_VALUE_MISMATCH", reasons)


class CopilotWhatIfBoundsTests(unittest.TestCase):
    """Owner decision 2026-12-05: any plant of the plan, demand 0.0-1.5, capacity 0.0-1.0 (Copilot profile)."""

    @classmethod
    def setUpClass(cls):
        cls._deny = patch.object(socket.socket, "connect", side_effect=AssertionError("No network"))
        cls._deny.start()
        cls.harness = SyntheticHarness(fixture_id="extended_v1")
        cls.review = prepare_brief(cls.harness, cls.harness.issue("Baseline"), profile="copilot").review
        cls.compact = prepare_brief(cls.harness, cls.harness.issue("Baseline")).review

    @classmethod
    def tearDownClass(cls):
        cls.harness.close()
        cls._deny.stop()

    def call(self, review, plant, demand, capacity):
        gateway = LocalPlanningToolGateway(review, role="PLANNER", harness=self.harness)
        return gateway.execute({"type": "function_call", "call_id": "call_1", "name": "simulate_synthetic_what_if",
                                "arguments": json.dumps({"plant_id": plant, "demand_multiplier": demand,
                                                         "capacity_multiplier": capacity})})

    def test_tool_definition_lists_the_plan_plants(self):
        request = prepare_selection_request(self.review, role="PLANNER", selection_mode="auto",
                                            question="What if P2 loses 30% capacity?", answer_format="v2")
        verify_tool_request(request)
        tool = next(t for t in json.loads(request.wire)["tools"] if t["name"] == "simulate_synthetic_what_if")
        self.assertEqual(tool["parameters"]["properties"]["plant_id"]["enum"], ["PLT-1", "PLT-2", "PLT-3"])
        self.assertIn("PLT-2 is plant P2", tool["description"])
        # A tampered plant list no longer matches the regenerated definition.
        body = json.loads(request.wire)
        tool = next(t for t in body["tools"] if t["name"] == "simulate_synthetic_what_if")
        tool["parameters"]["properties"]["plant_id"]["enum"].append("PLT-4")
        from src.ai_brief.contract import canonical_bytes
        from src.ai_copilot.stage6_local_validation import Stage6Rejected, _request
        with self.assertRaises(Stage6Rejected):
            _request(body, context_id=request.context_id, role="PLANNER", phase="SELECTION")
        del canonical_bytes

    def test_any_plant_and_demand_decrease_within_bounds(self):
        result = self.call(self.review, "PLT-2", 0.8, 0.7).result
        self.assertEqual(result["simulation_inputs"]["plant_id"], "PLT-2")
        self.assertEqual(result["records"][3]["values"]["Plant_ID"], "PLT-2")
        self.call(self.review, "PLT-3", 0.1, 0.0)  # capacity lower bound, demand down 90 %
        # Demand 0.0 is inside the bounds, but every rate becomes 0/0, so the result fails closed.
        from src.ai_copilot.local_tool_contracts import LocalToolRejected
        with self.assertRaises(LocalToolRejected):
            self.call(self.review, "PLT-3", 0.0, 1.0)
        self.call(self.review, "PLT-1", 1.5, 1.0)  # both upper bounds

    def test_out_of_bounds_unknown_plant_and_compact_rules(self):
        from src.ai_copilot.local_tool_contracts import LocalToolRejected
        for plant, demand, capacity in (("PLT-9", 1.0, 1.0), ("PLT-1", 1.6, 1.0), ("PLT-1", 1.0, 1.1),
                                        ("PLT-1", -0.1, 1.0), ("P1", 1.1, 0.8)):
            with self.subTest(plant=plant, demand=demand, capacity=capacity):
                with self.assertRaises(LocalToolRejected):
                    self.call(self.review, plant, demand, capacity)
        self.call(self.compact, "P1", 1.1, 0.8)  # Stage 6 definition unchanged
        for plant, demand, capacity in (("PLT-2", 1.0, 0.9), ("P1", 0.9, 1.0)):
            with self.assertRaises(LocalToolRejected):
                self.call(self.compact, plant, demand, capacity)


class PublishedUploadRunTests(unittest.TestCase):
    """A user upload (Data_Mode USER_DATA) is read from its published Run, only with the Copilot profile."""

    @classmethod
    def setUpClass(cls):
        import shutil
        import tempfile
        from pathlib import Path
        from src.run_planning import run_csv_planning
        cls._deny = patch.object(socket.socket, "connect", side_effect=AssertionError("No network"))
        cls._deny.start()
        cls._temp = tempfile.TemporaryDirectory()
        root = Path(cls._temp.name)
        source = Path("examples/planning/synthetic_realistic")
        config = json.loads((source / "config.json").read_text(encoding="utf-8"))
        config.update(data_mode="USER_DATA", assumption_version="streamlit-user-upload-v1")
        shutil.copytree(source, root / "inputs")
        cls.run_dir = run_csv_planning(config, inputs_dir=root / "inputs",
                                       output_root=root / "runs")["run_manifest"].parent
        shutil.rmtree(root / "inputs")  # like the app: the raw upload is gone after planning

    @classmethod
    def tearDownClass(cls):
        cls._temp.cleanup()
        cls._deny.stop()

    def test_copilot_profile_reads_the_upload_and_compact_refuses_it(self):
        with SyntheticHarness(fixture_id="published_run", run_dir=self.run_dir) as harness:
            outcome = prepare_brief(harness, harness.issue("Baseline"), profile="copilot")
            self.assertEqual(outcome.status, "VALIDATED")
            brief = outcome.review.verify()
            self.assertEqual(brief["data_scope"]["Data_Mode"], "USER_DATA")
            self.assertEqual(sum(r["kind"] == "risk_detail" for r in brief["risk_analysis"]["records"]), 24)
            gateway = LocalPlanningToolGateway(outcome.review, role="BUYER", harness=harness)
            execution = gateway.execute({"type": "function_call", "call_id": "call_1",
                                         "name": "read_planning_section",
                                         "arguments": json.dumps({"section": "risk_analysis"})})
            self.assertTrue(execution.result["records"])
            self.assertEqual(prepare_brief(harness, harness.issue("Baseline")).status, "BLOCKED")

    def test_tampered_artifact_or_missing_folder_is_rejected(self):
        import shutil
        import tempfile
        from pathlib import Path
        from src.synthetic_context import ContextRejected
        with self.assertRaises(ContextRejected):
            SyntheticHarness(fixture_id="published_run")
        with self.assertRaises(ContextRejected):
            SyntheticHarness(fixture_id="v1_1", run_dir=self.run_dir)
        with tempfile.TemporaryDirectory() as folder:
            copy = Path(folder) / self.run_dir.name
            shutil.copytree(self.run_dir, copy)
            path = copy / "allocation_result.csv"
            path.write_text(path.read_text(encoding="utf-8").replace("At Risk", "At Risk ", 1) + "\n",
                            encoding="utf-8")
            with self.assertRaises(ContextRejected):
                SyntheticHarness(fixture_id="published_run", run_dir=copy)


if __name__ == "__main__":
    unittest.main()
