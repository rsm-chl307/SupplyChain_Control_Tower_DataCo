"""Option A parity: the Copilot texts and view logic copied into api/copilot match dashboard/copilot_view.py.

Runs only where Streamlit is installed (the Streamlit venv); the web API venv skips it. This test file is the
only place under api/ that imports the dashboard (see test_isolation.py).
"""
from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import patch

try:
    from dashboard import copilot_view
except ModuleNotFoundError:
    raise unittest.SkipTest("streamlit is not installed")

from api.copilot import texts, view
from api.copilot.service import MAX_CHAT_TURNS

REFS = [None, "EX_DERIVED_NUMBER_UNVERIFIED", "EX_NEGATION_CONTRADICTS_FACT", "EX_SHAPE_INVALID",
        "EX_PERIOD_MISMATCH", "EX_QUANTITY_FOR_UNAVAILABLE_METRIC", "TL_NO_MATCHING_RECORDS",
        "SEL_ARGUMENTS_INVALID", "TL_RESULT_INVALID", "EX_SCENARIO_MISMATCH", "EX_REAL_DATA_CLAIM",
        "EX_METRIC_SUBSTITUTION", "EX_AGGREGATION_UNDISCLOSED", "SEL_ROLE_FORBIDDEN", "NT_SHAPE"]
CODES = ["ANSWER_REJECTED", "TOOL_REJECTED", "TOOL_SELECTION_REJECTED", "USAGE_BUDGET_EXCEEDED",
         "RATE_LIMIT_EXCEEDED", "ACCESS_DENIED", "MONTHLY_BUDGET_REACHED", "INPUT_LIMIT_EXCEEDED",
         "OUTPUT_LIMIT_EXCEEDED", "MISSING_API_KEY", "CONTEXT_INVALID", "PROVIDER_ERROR"]


class CopilotParity(unittest.TestCase):
    def test_texts_are_identical(self):
        self.assertEqual(texts.LABELS, copilot_view.LABELS)
        self.assertEqual(texts._SUGGESTIONS, copilot_view._SUGGESTIONS)
        self.assertEqual(texts._REASON_GROUPS, copilot_view._REASON_GROUPS)
        self.assertEqual(texts._REFUSAL_TIPS, copilot_view._REFUSAL_TIPS)
        self.assertEqual(view.NOT_SENT_CODES, copilot_view._NOT_SENT_CODES)
        self.assertEqual(MAX_CHAT_TURNS, copilot_view.MAX_CHAT_TURNS)

    def test_refusal_classes_and_messages(self):
        for locale in ("en", "zh-TW"):
            with patch.object(copilot_view, "current_locale", return_value=locale):
                for code in CODES:
                    for ref in REFS:
                        for retried in (False, True):
                            exc = SimpleNamespace(code=code, ref=ref, retried=retried)
                            self.assertEqual(view.refusal_kind(code, ref), copilot_view.refusal_kind(code, ref))
                            self.assertEqual(view.failure_message(exc, locale),
                                             copilot_view._ai_failure_message(exc), (code, ref, locale))

    def test_display_helpers(self):
        for text in ("0.97720334 and 12.5 and 2017-01-08 and v1.2.3", "-3.14159", "PLT-1有 PRD-12"):
            self.assertEqual(view.two_decimals(text), copilot_view._two_decimals(text))
            labels = {"PLT-1": "P1", "PRD-12": "Shoe (12)"}
            self.assertEqual(view.resolve_aliases(text, labels), copilot_view._resolve_aliases(text, labels))
        for repairs in ({"SEGMENTS_DROPPED"}, {"INSIGHT_MISSING"}, {"RECOMMENDATION_MISSING"},
                        {"INSIGHT_MISSING", "RECOMMENDATION_MISSING", "TOOL_LIMIT_REACHED", "ANSWER_SHORTENED"}):
            self.assertEqual(view.repair_note_keys(repairs), copilot_view._repair_note_keys(repairs))

    def test_sources_suggestions_and_history(self):
        execution = SimpleNamespace(tool_name="read_planning_section", result={
            "section": "service_analysis", "scenario_id": "Baseline", "records": [
                {"source_ref": "S1", "values": {"Product Card Id": "PRD-1", "Product_Name": "Shoe",
                                                "Demand_Fulfillment_Rate": 0.912345}}]})
        facts = ({"id": 1, "tool_name": "read_planning_section", "source_ref": "S1",
                  "field": "Demand_Fulfillment_Rate", "value": 0.912345},)
        answer = SimpleNamespace(executions=(execution,), facts=facts, segments=[
            {"type": "FACT", "text": "Fulfillment is 0.912345.", "fact_ids": [1]},
            {"type": "INSIGHT", "text": "Watch PRD-1.", "fact_ids": []}], summary="")
        labels = {"PRD-1": "Shoe (1)"}
        self.assertEqual(view.source_groups(answer, labels), copilot_view.source_groups(answer, labels))
        self.assertEqual(view.history_summary(answer), copilot_view._history_summary(answer))
        for zh in (False, True):
            for role in ("PLANNER", "BUYER"):
                self.assertEqual(
                    view.refusal_suggestions((execution,), facts, labels, zh=zh, role=role, question="q"),
                    copilot_view.refusal_suggestions((execution,), facts, labels, zh=zh, role=role, question="q"))


if __name__ == "__main__":
    unittest.main()
