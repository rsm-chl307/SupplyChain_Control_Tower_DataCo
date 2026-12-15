"""Refusal feedback phase 1 (Owner decision 2026-12-15): options A (message by cause class), B (code-verified
plan numbers on refusal) and C (code-built follow-up questions). No AI call is made by any of these."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from src.ai_copilot.cloud_ai_service import CloudAIRejected
from src.ai_copilot.local_tool_orchestrator import MAX_REFUSAL_FACTS, verified_cited_facts
from tests import test_stage7_cloud_tool_service as stage7
from tests.test_stage7_cloud_tool_service import FakeTransport


def _execution(records, tool="read_planning_section", scenario="Baseline"):
    return SimpleNamespace(tool_name=tool, result={"scenario_id": scenario, "section": "inventory_analysis",
                                                   "records": records})


def _evaluation(facts):
    return SimpleNamespace(proposed={"facts": facts, "segments": []})


class VerifiedCitedFactsTests(unittest.TestCase):
    def setUp(self):
        self.execution = _execution([
            {"source_ref": "s1", "values": {"Product Card Id": "PRD-1", "Ending_Backlog": 42.5}},
            {"source_ref": "s2", "values": {"Product Card Id": "PRD-2", "Ending_Backlog": 7}}])

    def test_value_always_comes_from_the_tool_result(self):
        facts = verified_cited_facts((self.execution,), (_evaluation([
            {"id": 1, "source_ref": "s1", "field": "Ending_Backlog", "value": 999},  # Wrong value in the draft.
            {"id": 2, "source_ref": "nope", "field": "Ending_Backlog"},               # Unknown source: dropped.
            {"id": 3, "source_ref": "s2", "field": "Ending_Backlog"}]),))
        self.assertEqual([(f["source_ref"], f["value"]) for f in facts], [("s1", 42.5), ("s2", 7)])
        self.assertEqual([f["id"] for f in facts], [1, 2])

    def test_duplicates_across_attempts_and_bad_shapes_are_skipped(self):
        cited = [{"id": 1, "source_ref": "s1", "field": "Ending_Backlog"}, "junk", {"id": 2}]
        facts = verified_cited_facts((self.execution,), (_evaluation(cited), _evaluation(cited),
                                                         SimpleNamespace(proposed=None)))
        self.assertEqual(len(facts), 1)

    def test_scenario_of_the_citation_must_match(self):
        facts = verified_cited_facts((self.execution,), (_evaluation([
            {"id": 1, "source_ref": "s1", "field": "Ending_Backlog", "scenario_id": "Demand_Surge"}]),))
        self.assertEqual(facts, ())

    def test_capped(self):
        records = [{"source_ref": f"s{i}", "values": {"Ending_Backlog": i}} for i in range(30)]
        facts = verified_cited_facts((_execution(records),), (_evaluation(
            [{"id": i, "source_ref": f"s{i}", "field": "Ending_Backlog"} for i in range(30)]),))
        self.assertEqual(len(facts), MAX_REFUSAL_FACTS)


class RefusalServiceTests(unittest.TestCase):
    setUpClass = classmethod(stage7.CloudToolServiceTests.setUpClass.__func__)
    tearDownClass = classmethod(stage7.CloudToolServiceTests.tearDownClass.__func__)
    setUp = stage7.CloudToolServiceTests.setUp
    ask = stage7.CloudToolServiceTests.ask
    rejected = stage7.CloudToolServiceTests.rejected

    def test_number_refusal_carries_retry_and_verified_facts(self):
        def numbers_in_summary(proposed):
            proposed["summary"] = "Service fell to 12 percent."
        transport = FakeTransport(("read_planning_section", {"section": "service_analysis"}),
                                  explanation=numbers_in_summary)
        refused = self.rejected("ANSWER_REJECTED", transport, question="Explain service risk E.")
        self.assertTrue(refused.retried)
        self.assertTrue(refused.verified_facts)
        source = {(r["source_ref"], field): value for e in refused.executions for r in e.result["records"]
                  for field, value in r["values"].items()}
        for fact in refused.verified_facts:
            self.assertEqual(fact["value"], source[(fact["source_ref"], fact["field"])])
        from dashboard import copilot_view
        with patch.object(copilot_view, "current_locale", return_value="en"):
            message = copilot_view._ai_failure_message(refused)
            details = copilot_view.refusal_details(refused, review=self.review, role="PLANNER",
                                                   question="Explain service risk E.")
        self.assertIn("could not be checked", message)
        self.assertIn("One automatic retry was already made.", message)
        self.assertNotIn("12 percent", message + str(details))  # The refused prose is never shown.
        self.assertEqual(details["kind"], "ai_check")
        self.assertEqual(details["ref"], refused.ref)
        self.assertTrue(details["fact_groups"])
        lines = " ".join(line for _, group in details["fact_groups"] for line in group)
        self.assertNotRegex(lines, r"\b[A-Z][a-z]+_[A-Z][A-Za-z_]+:")  # Plain metric names, not raw fields.
        self.assertEqual(len(details["tips"]), 3)
        self.assertTrue(1 <= len(details["suggestions"]) <= 3)

    def test_safety_refusal_shows_no_numbers(self):
        def real_data(proposed):
            proposed["summary"] = "Based on real company data, backlog is high."
        transport = FakeTransport(("read_planning_section", {"section": "service_analysis"}),
                                  explanation=real_data)
        refused = self.rejected("ANSWER_REJECTED", transport, question="Explain service risk F.")
        self.assertEqual(refused.ref, "EX_REAL_DATA_CLAIM")
        self.assertEqual((refused.verified_facts, refused.executions), ((), ()))
        from dashboard import copilot_view
        details = copilot_view.refusal_details(refused, review=self.review)
        self.assertEqual((details["kind"], details["fact_groups"]), ("real_data", []))

    def test_selection_refusal_is_not_marked_retried(self):
        transport = FakeTransport(("read_planning_section", {"section": "no_such_section"}))
        refused = self.rejected("TOOL_SELECTION_REJECTED", transport, question="Explain service risk G.")
        self.assertFalse(refused.retried)
        from dashboard import copilot_view
        with patch.object(copilot_view, "current_locale", return_value="zh-TW"):
            self.assertNotIn("重試", copilot_view._ai_failure_message(refused))


class RefusalClassTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from dashboard import copilot_view
        cls.view = copilot_view

    def test_kinds(self):
        kind = self.view.refusal_kind
        self.assertEqual(kind("ANSWER_REJECTED", "EX_DERIVED_NUMBER_UNVERIFIED"), "ai_check")
        self.assertEqual(kind("ANSWER_REJECTED", "EX_NEGATION_CONTRADICTS_FACT"), "ai_check")
        self.assertEqual(kind("ANSWER_REJECTED", "EX_SHAPE_INVALID"), "ai_check")
        self.assertEqual(kind("ANSWER_REJECTED", "EX_PERIOD_MISMATCH"), "future")
        self.assertEqual(kind("ANSWER_REJECTED", "EX_QUANTITY_FOR_UNAVAILABLE_METRIC"), "unavailable")
        self.assertEqual(kind("TOOL_REJECTED", "TL_NO_MATCHING_RECORDS"), "no_records")
        self.assertEqual(kind("TOOL_SELECTION_REJECTED", "SEL_ARGUMENTS_INVALID"), "range")
        self.assertEqual(kind("TOOL_REJECTED", "TL_RESULT_INVALID"), "generic")
        self.assertIsNone(kind("USAGE_BUDGET_EXCEEDED", None))
        for key in self.view._REASON_GROUPS:
            self.assertIn(key if key not in ("number", "contradiction") else "ai_check", self.view._REFUSAL_TIPS)
            for locale in self.view._REFUSAL_TIPS.values():
                self.assertEqual(len(locale[0]), len(locale[1]))

    def test_unavailable_tips_name_lines_and_materials(self):
        tips = self.view._REFUSAL_TIPS["unavailable"]
        self.assertIn("物料", " ".join(tips[1]))
        self.assertIn("Materials", " ".join(tips[0]))

    def test_future_and_scenario_context(self):
        from src.ai_brief.workflow import prepare_brief
        from src.synthetic_context import SyntheticHarness
        harness = SyntheticHarness()
        self.addCleanup(harness.close)
        review = prepare_brief(harness, harness.issue("Baseline")).review
        with patch.object(self.view, "current_locale", return_value="zh-TW"):
            future = self.view.refusal_details(CloudAIRejected("ANSWER_REJECTED", "EX_PERIOD_MISMATCH"),
                                               review=review, role="BUYER")
            scenario = self.view.refusal_details(CloudAIRejected("ANSWER_REJECTED", "EX_SCENARIO_MISMATCH"),
                                                 scenario="Demand_Surge")
        self.assertEqual(future["context"], ["本計畫的規劃期間：2017-01-08～2017-01-22。"])
        self.assertEqual(future["suggestions"], list(self.view._SUGGESTIONS["BUYER"][1]))
        self.assertEqual(scenario["context"], ["目前使用中的情境：Demand_Surge。"])

    def test_suggestions_from_cited_facts(self):
        execution = _execution([{"source_ref": "s1", "values": {"Product Card Id": "PRD-1",
                                                                  "Order_Date": "2017-02-05",
                                                                  "Ending_Backlog": 4}}])
        facts = ({"id": 1, "tool_name": "read_planning_section", "source_ref": "s1", "field": "Ending_Backlog",
                  "value": 4},
                 {"id": 2, "tool_name": "read_planning_section", "source_ref": "s1", "field": "Order_Date",
                  "value": "2017-02-05"},  # Not a metric: no question.
                 {"id": 3, "tool_name": "read_planning_section", "source_ref": "s1",
                  "field": "Demand_Fulfillment_Denominator", "value": 9})  # Ratio part: no question.
        zh = self.view.refusal_suggestions((execution,), facts, {"PRD-1": "Trail Shoe"}, zh=True, role="PLANNER",
                                           question="x")
        self.assertEqual(zh[0], "Trail Shoe 2017-02-05 的期末積壓是多少？")
        self.assertEqual(len(zh), 3)
        self.assertFalse(any("分母" in text for text in zh))
        en = self.view.refusal_suggestions((execution,), facts, {}, zh=False, role="PLANNER",
                                           question="Which products are at risk in this scenario?")
        self.assertEqual(en[0], "What is the ending backlog for PRD-1 2017-02-05?")
        self.assertNotIn("Which products are at risk in this scenario?", en)


def _refusal_script():
    import streamlit as st
    from dashboard import copilot_view
    details = {"kind": "ai_check", "tips": ["Ask for one number at a time."], "context": [],
               "ref": "EX_DERIVED_NUMBER_UNVERIFIED",
               "fact_groups": [("inventory_analysis", ["[1] PRD-1 · Ending_Backlog: 4"])],
               "suggestions": ["What is the ending backlog for PRD-1?"]}
    copilot_view._render_refusal(details, key="t", latest=True)
    st.text_area("q", key="copilot_question")


class RefusalRenderTests(unittest.TestCase):
    def test_render_and_click_fills_the_question_box(self):
        app = AppTest.from_function(_refusal_script).run()
        self.assertFalse(app.exception)
        captions = " ".join(c.value for c in app.caption)
        self.assertIn("EX_DERIVED_NUMBER_UNVERIFIED", captions)
        self.assertIn("[1] PRD-1 · Ending_Backlog: 4", " ".join(t.value for t in app.text))
        app.button(key="t_suggest_0").click().run()
        self.assertEqual(app.text_area(key="copilot_question").value, "What is the ending backlog for PRD-1?")


if __name__ == "__main__":
    unittest.main()
