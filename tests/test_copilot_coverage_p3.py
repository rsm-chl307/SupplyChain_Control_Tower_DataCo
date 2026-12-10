"""Coverage redesign P3: Q6 Sources panel (no inline markers) and the current what-if range message."""
import unittest
from types import SimpleNamespace

from dashboard import copilot_view as view
from src.ai_copilot.local_tool_contracts import WHATIF_CAPACITY_BOUNDS, WHATIF_DEMAND_BOUNDS


def _execution(tool, scenario, section, records, inputs=None):
    result = {"run_id": "R-1", "scenario_id": scenario, "context_id": "ctx", "section": section,
              "records": [{"source_ref": ref, "values": values} for ref, values in records]}
    if inputs is not None:
        result["simulation_inputs"] = inputs
    return SimpleNamespace(tool_name=tool, result=result)


class SourceGroupTests(unittest.TestCase):
    def answer(self, executions, facts):
        return SimpleNamespace(executions=tuple(executions), facts=tuple(facts), derivations=())

    def test_facts_are_grouped_by_section_with_readable_rows(self):
        answer = self.answer(
            [_execution("read_planning_section", "Baseline", "inventory_analysis",
                        [("inv-1", {"Product Card Id": "PRD-2", "Plant_ID": "PLT-1", "Order_Date": "2025-01-06",
                                    "Ending_Backlog": 12.345678})]),
             _execution("read_planning_section", "Baseline", "risk_analysis",
                        [("risk-1", {"Product Card Id": "PRD-2", "Product_Name": "Widget", "Lost_Sales_Qty": 3})])],
            [{"id": 1, "tool_name": "read_planning_section", "source_ref": "inv-1", "field": "Ending_Backlog",
              "value": 12.345678},
             {"id": 2, "tool_name": "read_planning_section", "source_ref": "risk-1", "field": "Lost_Sales_Qty",
              "value": 3}])
        groups = view.source_groups(answer, {"PRD-2": "Widget (PRD-2)"})
        self.assertEqual([section for section, _ in groups], ["inventory_analysis", "risk_analysis"])
        self.assertEqual(groups[0][1], ["[1] Widget (PRD-2) · PLT-1 · 2025-01-06 · Ending_Backlog: 12.35"])
        self.assertEqual(groups[1][1], ["[2] Widget (PRD-2) · Lost_Sales_Qty: 3"])  # Name not repeated.

    def test_scenario_is_named_when_the_answer_used_several(self):
        answer = self.answer(
            [_execution("read_planning_section", "Baseline", "service_analysis",
                        [("a", {"Demand_Fulfillment_Rate": 0.5})]),
             _execution("inspect_synthetic_scenario", "Demand_Surge", "service_analysis",
                        [("a-b", {"Demand_Fulfillment_Rate": 0.4})])],
            [{"id": 1, "tool_name": "read_planning_section", "source_ref": "a", "field": "Demand_Fulfillment_Rate",
              "value": 0.5},
             {"id": 2, "tool_name": "inspect_synthetic_scenario", "source_ref": "a-b",
              "field": "Demand_Fulfillment_Rate", "value": 0.4}])
        lines = view.source_groups(answer)[0][1]
        self.assertEqual(lines, ["[1] Baseline · Demand_Fulfillment_Rate: 0.5",
                                 "[2] Demand_Surge · Demand_Fulfillment_Rate: 0.4"])

    def test_what_if_results_form_their_own_group(self):
        answer = self.answer(
            [_execution("simulate_synthetic_what_if", "Baseline", "service_analysis",
                        [("w", {"Demand_Fulfillment_Rate": 0.7})], inputs={"plant_id": "PLT-1"})],
            [{"id": 1, "tool_name": "simulate_synthetic_what_if", "source_ref": "w",
              "field": "Demand_Fulfillment_Rate", "value": 0.7}])
        self.assertEqual(view.source_groups(answer)[0][0], "simulation")
        self.assertIn("sec_simulation", view.LABELS)


class AliasNextToChineseTests(unittest.TestCase):
    def test_aliases_resolve_next_to_cjk_text(self):
        labels = {"PLT-1": "P1", "PLT-12": "P12", "PRD-6": "Performance T-Shirt (1006)"}
        self.assertEqual(view._resolve_aliases("PLT-1有496.3", labels), "P1有496.3")
        self.assertEqual(view._resolve_aliases("PRD-6的庫存", labels), "Performance T-Shirt (1006)的庫存")
        self.assertEqual(view._resolve_aliases("PLT-12、PLT-1。", labels), "P12、P1。")
        for kept in ("XPLT-1", "PLT-1a"):
            self.assertEqual(view._resolve_aliases(kept, labels), kept)


class P3TextTests(unittest.TestCase):
    def test_answer_has_no_marker_legend_and_every_section_has_a_label(self):
        for text in view.LABELS["ai_legend"]:
            self.assertNotIn("[n]", text)
        from src.ai_copilot.local_tool_contracts import COPILOT_SECTIONS
        for section in COPILOT_SECTIONS:
            self.assertIn("sec_" + section, view.LABELS)

    def test_range_message_uses_the_contract_bounds(self):
        english, chinese = view._REASON_GROUPS["range"][1]
        for text in (english, chinese):
            self.assertNotIn("P1", text)
            self.assertIn(f"{WHATIF_DEMAND_BOUNDS[0]:.1f}–{WHATIF_DEMAND_BOUNDS[1]:.1f}", text)
            self.assertIn(f"{WHATIF_CAPACITY_BOUNDS[0]:.1f}–{WHATIF_CAPACITY_BOUNDS[1]:.1f}", text)
        self.assertIn("SCENARIO_ARGUMENTS_INVALID", view._REASON_GROUPS["range"][0])


if __name__ == "__main__":
    unittest.main()
