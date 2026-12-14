"""Planner/buyer SCOPE WP-10: plain capacity terms in the interface (display names only).

CSV and engine column names (Workload_Factor, Workload_Unit, ...) are unchanged; only the
visible text changes. This scans both locale files for the old terms.
"""
import json
import re
import unittest
from pathlib import Path

from dashboard import risk_text
from dashboard.display_metadata import help_text, label

LOCALES = Path(__file__).resolve().parents[1] / "dashboard" / "locales"
OLD_ZH = re.compile("工作負荷|工作量|約當")
OLD_EN = re.compile(r"(?i)workload")
# The capacity-unit input's default value is literally "EqWU"; its help names it once.
EQWU_ALLOWED = {"planning.help.workload_unit"}


class CapacityTermTests(unittest.TestCase):
    def setUp(self):
        self.en = json.loads((LOCALES / "en.json").read_text())
        self.zh = json.loads((LOCALES / "zh-TW.json").read_text())

    def test_no_old_terms_in_visible_text(self):
        self.assertEqual([key for key, value in self.zh.items() if OLD_ZH.search(value)], [])
        # Placeholders such as {workload} are parameter names, not visible text.
        visible = {key: re.sub(r"\{[^}]*\}", "", value) for key, value in self.en.items()}
        self.assertEqual([key for key, value in visible.items() if OLD_EN.search(value)], [])
        for catalog in (self.en, self.zh):
            self.assertEqual([key for key, value in catalog.items() if "EqWU" in value and key not in EQWU_ALLOWED], [])

    def test_new_names(self):
        self.assertEqual(label("Workload_Factor", "zh-TW"), "每件耗用產能")
        self.assertEqual(label("Allocated_Workload", "zh-TW"), "已使用產能")
        self.assertEqual(label("Unmet_Workload", "zh-TW"), "產能缺口")
        self.assertEqual(label("Unmet_Workload", "en"), "Capacity Shortfall")
        self.assertEqual(self.zh["dataset.workload_factors"], "每件耗用產能")

    def test_factor_tooltip_has_a_worked_example(self):
        for locale in ("en", "zh-TW"):
            self.assertIn("1.5", help_text("Workload_Factor", locale))
            self.assertIn("667", help_text("Workload_Factor", locale))
        self.assertIn("667", self.zh["planning.help.factor"])

    def test_units_in_plain_words(self):
        self.assertEqual(risk_text.unit_text("EqWU", "zh-TW"), "產能單位")
        self.assertEqual(risk_text.unit_text("EqWU", "en"), "capacity units")
        self.assertEqual(risk_text.unit_text("HOURS", "zh-TW"), self.zh["ent.unit.hours"])


class CopilotUnitWordTests(unittest.TestCase):
    """The Copilot's unit check also recognizes the new unit word (wording sync, Q19)."""

    def test_quantity_written_as_capacity_units_is_flagged(self):
        from src.ai_copilot.local_tool_orchestrator import unit_mismatch_reasons
        facts = [{"field": "Ending_Backlog", "value": 966.22}]
        self.assertEqual(unit_mismatch_reasons("期末欠單 966.22 產能單位。", facts, {}), ["NUMBER_UNIT_MISMATCH"])
        self.assertEqual(unit_mismatch_reasons("Backlog is 966.22 capacity units.", facts, {}), ["NUMBER_UNIT_MISMATCH"])
        workload = [{"field": "Unmet_Workload", "value": 1180.92}]
        self.assertEqual(unit_mismatch_reasons("P1 有 1180.92 產能單位的產能缺口。", workload, {}), [])
        self.assertEqual(unit_mismatch_reasons("P1 有 1180.92 件產能缺口。", workload, {}), ["NUMBER_UNIT_MISMATCH"])


if __name__ == "__main__":
    unittest.main()
