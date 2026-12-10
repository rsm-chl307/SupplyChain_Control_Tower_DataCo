"""Owner decisions 2026-12-10: truncation option B (problem rows first) and two-decimal numbers."""
import json
import unittest

from dashboard.copilot_view import _two_decimals
from src.ai_brief import builder
from src.ai_brief.workflow import prepare_brief
from src.ai_copilot.local_tool_orchestrator import _segment_number_reasons
from src.synthetic_context import SyntheticHarness


def _kept(brief: dict, section: str, kind: str) -> list[dict]:
    return [r["values"] for r in brief[section]["records"] if r["kind"] == kind]


class ProblemRowsFirstTests(unittest.TestCase):
    def test_ordering_is_stable_and_keeps_summary_rows_first(self):
        rows = [("terminal", {}, "a", "", 0, None, "", ()),
                ("product_week", {"Ending_Backlog": 0}, "a", "", 1, None, "", ()),
                ("product_week", {"Ending_Backlog": 5}, "a", "", 2, None, "", ()),
                ("product_week", {"Ending_Backlog": 0}, "a", "", 3, None, "", ()),
                ("product_week", {"Ending_Backlog": 9}, "a", "", 4, None, "", ())]
        self.assertEqual([c[4] for c in builder._problem_rows_first("inventory_analysis", rows)], [0, 4, 2, 1, 3])
        checks = [("quality", {}, "", "", 0, None, "", ()), ("check", {"Passed": True}, "", "", 1, None, "", ()),
                  ("check", {"Passed": False}, "", "", 2, None, "", ()), ("source", {}, "", "", 3, None, "", ())]
        self.assertEqual([c[4] for c in builder._problem_rows_first("data_quality", checks)], [0, 2, 1, 3])
        self.assertIs(builder._problem_rows_first("service_analysis", rows), rows)

    def test_extended_demo_keeps_backlog_rows(self):
        harness = SyntheticHarness(fixture_id="extended_v1")
        try:
            first = prepare_brief(harness, harness.issue("Baseline"), profile="copilot").review._draft.as_dict()
            again = prepare_brief(harness, harness.issue("Baseline"), profile="copilot").review._draft.as_dict()
        finally:
            harness.close()
        self.assertEqual(json.dumps(first, sort_keys=True), json.dumps(again, sort_keys=True))  # Deterministic.
        inventory = _kept(first, "inventory_analysis", "product_week")
        backlogs = [v["Ending_Backlog"] for v in inventory]
        self.assertEqual(backlogs, sorted(backlogs, reverse=True))
        self.assertGreater(sum(b > 0 for b in backlogs), 20)  # Was 0 of 23 before option B.
        self.assertEqual(first["inventory_analysis"]["records"][0]["kind"], "terminal")


class TwoDecimalTests(unittest.TestCase):
    def check(self, text: str, value: float) -> list[str]:
        return _segment_number_reasons(text, [("[1]", "Ending_Backlog", value)], [], [], set(), True)[0]

    def test_quantity_rounded_to_two_decimals_is_verified(self):
        self.assertEqual(self.check("Backlog is 1234.57 units.", 1234.5678), [])
        self.assertEqual(self.check("Backlog is 1234.5678 units.", 1234.5678), [])  # Exact copy still passes.
        self.assertEqual(self.check("Backlog is 12 units.", 12.0), [])

    def test_wrong_or_coarser_rounding_is_rejected(self):
        self.assertTrue(self.check("Backlog is 1234.58 units.", 1234.5678))
        self.assertTrue(self.check("Backlog is 1235 units.", 1234.5678))

    def test_display_rounds_only_bare_long_decimals(self):
        self.assertEqual(_two_decimals("Backlog 1234.5678 and rate 0.538461."), "Backlog 1234.57 and rate 0.54.")
        for kept in ("Week 2025-01-06", "PLT-1", "v1.2.3", "53.85%", "12.5 units", "version 0.1.0004"):
            self.assertEqual(_two_decimals(kept), kept)


if __name__ == "__main__":
    unittest.main()
