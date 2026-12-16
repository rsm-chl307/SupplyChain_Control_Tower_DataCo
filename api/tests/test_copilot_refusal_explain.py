"""Web Copilot refusal explanations (Owner decision 2026-12-16: O1, O2, O3, O6, O7)."""
from __future__ import annotations

import unittest
from types import SimpleNamespace

from api.copilot import refusal


def exc(facts=(), retried=False):
    return SimpleNamespace(verified_facts=tuple(facts), retried=retried)


def details(kind, suggestions=("Fallback question?",)):
    return {"kind": kind, "tips": [], "context": [], "ref": "EX_X", "fact_groups": [], "suggestions": list(suggestions)}


class ExplainTests(unittest.TestCase):
    def explain(self, kind, question, *, facts=(), locale="en", scenario="Baseline"):
        return refusal.explain(details(kind), exc(facts), question=question, locale=locale, scenario=scenario,
                               horizon=("2017-01-08", "2017-04-23"))

    def test_metric_substitution_names_both_metrics(self):
        out = self.explain("metric", "What is the service level by plant?",
                           facts=[{"field": "Allocated_Qty"}, {"field": "Ending_Backlog"}, {"field": "Ending_Backlog"}])
        self.assertEqual(out["cause"], "ai_error")
        self.assertEqual(out["specific"]["type"], "metric")
        self.assertEqual(out["specific"]["asked"], "SERVICE_LEVEL")
        self.assertIn("Ending_Backlog", out["specific"]["cited"])
        self.assertEqual(out["specific"]["cited"].count("Ending_Backlog"), 1)
        self.assertEqual(out["reading"]["mismatch"], "metric")
        self.assertEqual(out["reading"]["level"], "PLANT")
        self.assertEqual(out["highlight"], "service level")
        self.assertIn("What is the overall service level?", out["suggestions"])
        self.assertNotIn("What is the service level by plant?", out["suggestions"])  # never the same question

    def test_not_in_data_and_future(self):
        out = self.explain("unavailable", "產品 1001 的成本是多少？", locale="zh-TW")
        self.assertEqual(out["cause"], "not_in_data")
        self.assertEqual(out["specific"], {"type": "unavailable", "term": "成本"})
        self.assertEqual(out["highlight"], "成本")
        self.assertEqual(out["reading"]["metric"], "UNAVAILABLE")
        future = self.explain("future", "下個月的服務水準會是多少？", locale="zh-TW")
        self.assertEqual(future["cause"], "not_in_data")
        self.assertEqual(future["specific"], {"type": "future", "term": "下個月"})
        self.assertEqual(future["reading"]["period"], "FUTURE")
        self.assertEqual(future["reading"]["horizon"], ["2017-01-08", "2017-04-23"])
        self.assertEqual(future["reading"]["mismatch"], "period")
        self.assertEqual(future["suggestions"][0], "目前規劃期間的服務水準是多少？")

    def test_scenario_level_range_and_generic(self):
        scenario = self.explain("scenario", "What is the backlog in Demand_Surge?", scenario="Baseline")
        self.assertEqual(scenario["reading"]["scenario"], "Demand_Surge")
        self.assertTrue(scenario["reading"]["scenario_from_question"])
        self.assertEqual(scenario["highlight"], "Demand_Surge")
        self.assertEqual(scenario["specific"], {"type": "scenario", "asked": "Demand_Surge"})
        level = self.explain("level", "Show lost sales by product")
        self.assertEqual(level["specific"], {"type": "level", "asked": "PRODUCT"})
        self.assertEqual(level["highlight"], "by product")
        self.assertEqual(self.explain("range", "What if demand triples?")["cause"], "out_of_range")
        generic = self.explain("generic", "Tell me something")
        self.assertEqual((generic["cause"], generic["specific"], generic["highlight"]), ("ai_error", None, None))
        self.assertEqual(generic["reading"]["scenario"], "Baseline")
        self.assertFalse(generic["reading"]["scenario_from_question"])
        self.assertEqual(generic["suggestions"], ["Fallback question?"])
        self.assertIsNone(refusal.explain(None, exc(), question="q", locale="en", scenario="Baseline", horizon=None))

    def test_numbers_cite_checked_metrics_only(self):
        out = self.explain("ai_check", "Explain service risk.",
                           facts=[{"field": "Demand_Fulfillment_Rate"}, {"field": "Demand_Fulfillment_Rate_Numerator"}])
        self.assertEqual(out["specific"], {"type": "numbers", "cited": ["Demand_Fulfillment_Rate"]})


if __name__ == "__main__":
    unittest.main()
