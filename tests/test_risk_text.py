"""Display translation of engine risk explanations (Owner request, 2026-12-04)."""
import unittest

from dashboard import risk_text
from src.planning_risk import product_risk_ranking
from tests.test_planning_risk import allocation_fixture

REASON = ("224 units were not fulfilled in their demand week; 81 units of backlog remain at horizon end; "
          "horizon demand fulfillment is 93.5%; 149.5 EqWU of production requirement was unmet")
SIGNALS = ("Plant-week capacity pool had unmet workload; No inventory was available at the start of this week; "
           "Workload factor: 1.5 workload units per product unit; Priority: 2; allocation order: 3")


class RiskTextTests(unittest.TestCase):
    def test_chinese_display_translates_every_phrase(self):
        self.assertEqual(risk_text.translate(REASON, "zh-TW"),
                         "224 件需求未在當週滿足；規劃期末仍有 81 件欠單；整個規劃期間的需求滿足率為 93.5%；"
                         "有 149.5 產能單位的生產需求未能排入產能")
        self.assertEqual(risk_text.translate(SIGNALS, "zh-TW"),
                         "該工廠當週產能不足，有產能需求未能排入；本週開始時沒有可用庫存；"
                         "每件耗用產能：每件產品用掉 1.5 個產能單位；規劃優先順序：2；分配順序：3")

    def test_english_display_uses_plain_capacity_terms(self):
        # Planner/buyer SCOPE WP-10 (2026-12-14): the English display is rewritten too; engine values stay unchanged.
        self.assertEqual(risk_text.translate(REASON, "en"), REASON.replace("149.5 EqWU", "149.5 capacity units"))
        self.assertEqual(risk_text.translate(SIGNALS, "en"),
                         "Plant-week capacity pool had a capacity shortfall; No inventory was available at the start of "
                         "this week; Capacity used per unit: 1.5 capacity units per product unit; Priority: 2; "
                         "allocation order: 3")
        reasons = product_risk_ranking(allocation_fixture()).Risk_Reason
        for reason in reasons:
            self.assertNotRegex(risk_text.translate(reason, "en"), r"(?i)workload|EqWU")
            self.assertNotRegex(risk_text.translate(reason, "zh-TW"), r"[A-Za-z]{4,}")

    def test_unknown_text_and_non_text_pass_through(self):
        self.assertEqual(risk_text.translate("Something new", "zh-TW"), "Something new")
        self.assertIsNone(risk_text.translate(None, "zh-TW"))


if __name__ == "__main__":
    unittest.main()
