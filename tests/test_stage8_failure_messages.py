"""Stage 8 answer quality: D1 phase refs, C5 user messages and v2 request integrity."""
import json
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from src.ai_brief.contract import canonical_bytes
from src.ai_brief.workflow import prepare_brief
from src.ai_copilot import stage6_local_validation as s6
from src.ai_copilot.cloud_ai_service import CloudAIRejected, phase_ref
from src.ai_copilot.metric_catalog import answer_depth, glossary, parse_requested_frame
from src.synthetic_context import SyntheticHarness
from tests import test_stage7_cloud_tool_service as stage7_service
from tests.test_stage7_cloud_tool_service import FakeTransport


class PhaseRefTests(unittest.TestCase):
    def test_prefixes(self):
        self.assertEqual(phase_ref("SEL_", "ROLE_FORBIDDEN"), "SEL_ROLE_FORBIDDEN")
        self.assertEqual(phase_ref("EX_", "DERIVED_NUMBER_IN_RECOMMENDATION"),
                         "EX_DERIVED_NUMBER_IN_RECOMMENDATION")
        self.assertIsNone(phase_ref("XX_", "ROLE_FORBIDDEN"))
        self.assertIsNone(phase_ref("EX_", "free text 9"))
        self.assertIsNone(phase_ref("EX_", None))
        self.assertLessEqual(len(phase_ref("TL_", "A" * 80)), 48)
        self.assertEqual(CloudAIRejected("ANSWER_REJECTED", phase_ref("NT_", "X1Y")).ref, "NT_X1Y")


class FriendlyMessageTests(unittest.TestCase):
    def message(self, code, ref, locale="en"):
        from dashboard import copilot_view
        with patch.object(copilot_view, "current_locale", return_value=locale):
            return copilot_view._ai_failure_message(CloudAIRejected(code, ref))

    def test_rule_specific_explanations_in_both_languages(self):
        cases = {
            "EX_PERIOD_MISMATCH": ("no forecast for future periods", "沒有未來期間的預測"),
            "EX_QUANTITY_FOR_UNSUPPORTED_PERIOD": ("no forecast for future periods", "沒有未來期間的預測"),
            "EX_STATUS_INCONSISTENT": ("does not contain that information", "不含該資訊"),
            "EX_SCENARIO_MISMATCH": ("scenario you asked about", "您詢問的情境"),
            "EX_METRIC_SUBSTITUTION": ("metric you asked for", "您詢問的指標"),
            "EX_AGGREGATION_UNDISCLOSED": ("level you asked for", "層級"),
            "EX_DERIVED_NUMBER_UNVERIFIED": ("could not be verified", "無法與規劃結果核對"),
            "NT_SUMMARY_UNVERIFIED_NUMBER": ("could not be verified", "無法與規劃結果核對"),
            "SEL_ROLE_FORBIDDEN": ("not available for this question", "無法使用該資料或工具"),
            "SEL_ARGUMENTS_SCHEMA_INVALID": ("outside the approved range", "超出核准範圍"),
        }
        for ref, (english, chinese) in cases.items():
            with self.subTest(ref=ref):
                code = "TOOL_SELECTION_REJECTED" if ref.startswith("SEL_") else "ANSWER_REJECTED"
                en = self.message(code, ref)
                # Refusal feedback phase 1 (2026-12-15): the number group gets the "AI check" sentence; the rule
                # code moved to a caption and the false "nothing was retried" is gone.
                self.assertIn("could not be checked" if "NUMBER" in ref else english, en)
                self.assertNotIn("ref:", en)
                self.assertNotIn("nothing was retried", en)
                zh = self.message(code, ref, "zh-TW")
                self.assertIn("無法與計畫結果核對" if "NUMBER" in ref else chinese, zh)
                self.assertNotIn("系統未自動重試", zh)

    def test_unknown_rule_is_the_ai_check(self):
        message = self.message("ANSWER_REJECTED", "EX_FACT_VALUE_MISMATCH")
        self.assertTrue(message.startswith("The AI's explanation contained a number or calculation"))
        generic = self.message("TOOL_REJECTED", "TL_RESULT_INVALID")
        self.assertTrue(generic.startswith("Could not give an answer with checked sources"))
        self.assertNotIn("ref:", self.message("ACCESS_DENIED", "EX_PERIOD_MISMATCH"))


class V2RequestIntegrityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.harness = SyntheticHarness()
        cls.review = prepare_brief(cls.harness, cls.harness.issue("Baseline")).review

    @classmethod
    def tearDownClass(cls):
        cls.harness.close()

    def prepare(self, answer_format="v2", role="PLANNER", question="Why is backlog high next month?"):
        return s6.prepare_selection_request(self.review, role=role, question=question,
                                            now=datetime.now(timezone.utc), answer_format=answer_format)

    @staticmethod
    def payload(request):
        return json.loads(json.loads(request.wire)["input"][0]["content"])

    def test_v2_payload_carries_code_derived_fields(self):
        question = "Why is backlog high next month?"
        for role in ("PLANNER", "BUYER"):
            payload = self.payload(self.prepare(role=role, question=question))
            self.assertEqual(payload["answer_depth"], answer_depth(question))
            self.assertEqual(payload["requested_frame"], parse_requested_frame(question))
            self.assertEqual(payload["glossary"], glossary(question, "en"))
        self.assertEqual(payload["requested_frame"]["period"], "FUTURE")

    def test_v1_payload_is_unchanged(self):
        payload = self.payload(self.prepare(answer_format="v1"))
        self.assertEqual(set(payload), {"role", "question", "reply_language", "planning_context"})
        with self.assertRaises(s6.Stage6Rejected):
            self.prepare(answer_format="v3")

    def test_tampered_v2_fields_are_rejected(self):
        original = self.prepare()
        body = json.loads(original.wire)
        for key, value in (("answer_depth", "DIRECT"), ("requested_frame", {"metric": "UNSPECIFIED"}),
                           ("glossary", {"metrics": {}, "not_in_plan": []})):
            with self.subTest(key=key):
                payload = self.payload(original)
                payload[key] = value
                changed = dict(body, input=[dict(body["input"][0], content=canonical_bytes(payload).decode())])
                with self.assertRaises(s6.Stage6Rejected):
                    s6._request(changed, context_id=original.context_id, role=original.role, phase="SELECTION")
        payload = self.payload(original)
        payload.pop("glossary")
        partial = dict(body, input=[dict(body["input"][0], content=canonical_bytes(payload).decode())])
        with self.assertRaises(s6.Stage6Rejected):
            s6._request(partial, context_id=original.context_id, role=original.role, phase="SELECTION")

    def test_v2_payload_size_within_cloud_limit(self):
        from src.ai_copilot.cloud_ai_service import TOOL_MAX_INPUT_BYTES
        question = "比較期末積壓、服務水準與產能利用率，並說明下個月的缺貨風險？" * 3
        for role in ("PLANNER", "BUYER"):
            self.assertLess(len(self.prepare(role=role, question=question[:500]).wire), TOOL_MAX_INPUT_BYTES)


class CloudV2LoopTests(stage7_service.CloudToolServiceTests):
    """End-to-end v2 through ask_with_tools with the fake transport."""

    def test_explanation_turn_uses_v2_schema_and_instructions(self):
        transport = FakeTransport(("read_planning_section", {"section": "service_analysis"}))
        answer = self.ask(transport)
        second = transport.payloads[1]
        self.assertEqual(second["text"]["format"]["name"], "local_tool_explanation_v2")
        # Coverage redesign P2: v2 instructions plus history, multi-result and more-tools sentences.
        self.assertEqual(second["instructions"], s6.explanation_v2_instructions(tools_offered=True))
        self.assertTrue(second["instructions"].startswith(s6.EXPLANATION_V2_INSTRUCTIONS))
        self.assertEqual(answer.answer.answer_depth, "ANALYTICAL")  # "risk" in the question

    def test_what_if_is_a_decision_tier_answer(self):
        transport = FakeTransport(("simulate_synthetic_what_if", {
            "plant_id": "P1", "demand_multiplier": 1.1, "capacity_multiplier": 0.8}))
        answer = self.ask(transport, question="Simulate P1 with demand 1.1 and capacity 0.8.")
        self.assertEqual(answer.answer.answer_depth, "DECISION")
        self.assertEqual(answer.answer.segments[-1]["type"], "RECOMMENDATION")
        self.assertEqual(len(answer.answer.executions[0].result["records"]), 5)

    def test_answered_future_question_fails_closed_with_phase_ref(self):
        transport = FakeTransport(("read_planning_section", {"section": "inventory_analysis"}))
        with self.assertRaises(CloudAIRejected) as caught:
            self.ask(transport, question="How much backlog will we have next quarter?")
        self.assertEqual((caught.exception.code, caught.exception.ref), ("ANSWER_REJECTED", "EX_PERIOD_MISMATCH"))

    def test_unavailable_future_question_is_answered(self):
        transport = FakeTransport(("read_planning_section", {"section": "inventory_analysis"}),
                                  status_v2="UNAVAILABLE")
        answer = self.ask(transport, question="How much backlog will we have next quarter?")
        self.assertEqual(answer.answer.answer_status, "UNAVAILABLE")

    def test_tool_rejection_has_tl_prefix(self):
        transport = FakeTransport(("read_planning_section", {"section": "service_analysis"}))
        with patch("src.ai_copilot.local_tool_gateway.LocalPlanningToolGateway.execute",
                   side_effect=__import__("src.ai_copilot.local_tool_contracts",
                                          fromlist=["LocalToolRejected"]).LocalToolRejected("TOOL_TIMEOUT")):
            with self.assertRaises(CloudAIRejected) as caught:
                self.ask(transport, now=500.0, question="Service question?")
        self.assertEqual(caught.exception.ref, "TL_TOOL_TIMEOUT")

    # -- Concept questions (Owner decision 2026-12-02) ---------------------------------
    def test_concept_answer_may_state_formula_and_unit(self):
        question = "什麼是服務水準？"
        text = ("服務水準在本計畫中以需求滿足率表示：需求滿足率 = 已滿足需求 ÷ 滿足率分母。"
                "單位為比率，乘以 100 即為百分比。")
        answer = self.ask(FakeTransport(no_call_text=text), question=question)
        self.assertEqual(answer.answer.summary, text)
        self.assertIsNone(answer.tool_name)

    def test_concept_answer_with_a_live_value_is_rejected(self):
        for n, text in enumerate(("需求滿足率 = 已滿足需求 ÷ 滿足率分母；目前為 53.8%。",
                                  "需求滿足率 = 已滿足需求 ÷ 滿足率分母；目前為 100%。",
                                  "The demand fulfillment rate is 0.54.")):
            with self.subTest(text=text):
                with self.assertRaises(CloudAIRejected) as caught:
                    self.ask(FakeTransport(no_call_text=text), question=f"What is the service level ({n})?",
                             now=101.0 + 5 * n)
                self.assertEqual(caught.exception.ref, "NT_SUMMARY_UNVERIFIED_NUMBER")

    def test_static_constant_is_only_allowed_when_the_glossary_has_it(self):
        # Ending backlog is a quantity: its glossary has no "100", so none may appear.
        with self.assertRaises(CloudAIRejected) as caught:
            self.ask(FakeTransport(no_call_text="Ending backlog is counted in units; multiply by 100."),
                     question="What is the ending backlog?")
        self.assertEqual(caught.exception.ref, "NT_SUMMARY_UNVERIFIED_NUMBER")


class StaticNumberValidationTests(unittest.TestCase):
    def test_static_text_extends_only_the_no_tool_allowance(self):
        from src.ai_copilot.local_tool_orchestrator import (
            no_tool_rejection_reasons, summary_numbers_verifiable)
        static = "Unit: ratio; multiply by 100 to show it as a percentage."
        self.assertTrue(summary_numbers_verifiable("Ratio × 100 is the percentage.", (), "What?", static))
        self.assertFalse(summary_numbers_verifiable("Ratio × 100 is the percentage.", (), "What?"))
        self.assertFalse(summary_numbers_verifiable("It is 100%.", (), "What?", static))
        self.assertEqual(no_tool_rejection_reasons("Ratio × 100.", "What?", static), ())

    def test_percentage_unit_words_are_not_numbers(self):
        from src.ai_copilot.local_tool_orchestrator import _spelled_numbers
        self.assertEqual(_spelled_numbers("乘以 100 即為百分比；變化以百分點表示。"), [])
        self.assertEqual(_spelled_numbers("約百分之五十"), [50.0])  # Real quantities still count.
        self.assertEqual(_spelled_numbers("一百件"), [100.0])


if __name__ == "__main__":
    unittest.main()
