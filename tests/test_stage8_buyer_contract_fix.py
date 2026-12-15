"""Stage 8 batch 1: Buyer contract consistency (B13/B14) and safe fail-closed refs."""
import unittest

from src.ai_copilot.cloud_ai_service import CloudAIRejected
from src.ai_copilot.local_tool_contracts import (
    SECTIONS, LocalToolRejected, local_tool_definitions, validate_local_tool_call,
)
from src.ai_copilot.local_tool_orchestrator import no_tool_rejection_reasons
from tests.test_stage7_cloud_tool_service import CloudToolServiceTests, FakeTransport


def _section_enum(role):
    tool = next(t for t in local_tool_definitions(role) if t["name"] == "read_planning_section")
    return tool, tool["parameters"]["properties"]["section"]["enum"]


class BuyerContractTests(unittest.TestCase):
    def test_buyer_schema_no_longer_advertises_forbidden_capacity_section(self):
        tool, enum = _section_enum("BUYER")
        self.assertNotIn("capacity_analysis", enum)
        self.assertEqual(enum, [s for s in SECTIONS if s != "capacity_analysis"])
        self.assertIn("risk_analysis", tool["description"])
        self.assertIn("capacity_analysis is not available", tool["description"])

    def test_planner_schema_unchanged(self):
        tool, enum = _section_enum("PLANNER")
        self.assertEqual(enum, list(SECTIONS))
        self.assertNotIn("Buyer role", tool["description"])

    def test_business_rule_unchanged_buyer_still_forbidden(self):
        with self.assertRaises(LocalToolRejected) as caught:
            validate_local_tool_call("read_planning_section", '{"section":"capacity_analysis"}',
                                     role="BUYER")
        self.assertEqual(caught.exception.code, "ROLE_FORBIDDEN")
        _, parsed = validate_local_tool_call("read_planning_section",
                                             '{"section":"risk_analysis"}', role="BUYER")
        self.assertEqual(parsed["section"], "risk_analysis")

    def test_definitions_are_fresh_copies(self):
        _, enum = _section_enum("BUYER")
        enum.clear()
        self.assertTrue(_section_enum("BUYER")[1])


class SafeRefTests(unittest.TestCase):
    def test_ref_keeps_only_fixed_identifiers(self):
        self.assertEqual(CloudAIRejected("ANSWER_REJECTED", "SUMMARY_UNVERIFIED_NUMBER").ref,
                         "SUMMARY_UNVERIFIED_NUMBER")
        for bad in ("Service is 99 percent", "role_forbidden", "X", "A" * 60, 7, None):
            self.assertIsNone(CloudAIRejected("ANSWER_REJECTED", bad).ref)

    def test_no_tool_reasons(self):
        self.assertEqual(no_tool_rejection_reasons("Service is 99 percent.", "Is service ok?"),
                         ("SUMMARY_UNVERIFIED_NUMBER",))
        self.assertEqual(no_tool_rejection_reasons("I can only answer Planning questions."), ())

    def test_ui_message_appends_ref_only_for_rephrase_codes(self):
        # Refusal feedback phase 1 (2026-12-15): the rule code is a separate caption, only for refusals.
        from dashboard.copilot_view import _ai_failure_message, refusal_details
        self.assertNotIn("ref:", _ai_failure_message(CloudAIRejected("TOOL_SELECTION_REJECTED", "ROLE_FORBIDDEN")))
        self.assertEqual(refusal_details(CloudAIRejected("TOOL_SELECTION_REJECTED", "ROLE_FORBIDDEN"))["ref"],
                         "ROLE_FORBIDDEN")
        self.assertIsNone(refusal_details(CloudAIRejected("ANSWER_REJECTED"))["ref"])
        self.assertIsNone(refusal_details(CloudAIRejected("ACCESS_DENIED", "ROLE_FORBIDDEN")))


class CloudBuyerFixTests(CloudToolServiceTests):
    """Runs the Stage 7 harness plus Buyer/ref checks through ask_with_tools."""

    def test_buyer_payload_includes_capacity_section(self):
        # Q12 option A (Owner, 2026-12-10) supersedes the Stage 4 Buyer allowlist on the Copilot path.
        transport = FakeTransport(("read_planning_section", {"section": "risk_analysis"}))
        answer = self.ask(transport, role="BUYER", question="Is production capacity a constraint for supply?")
        self.assertEqual(answer.tool_name, "read_planning_section")
        enum = transport.payloads[0]["tools"][0]["parameters"]["properties"]["section"]["enum"]
        self.assertIn("capacity_analysis", enum)

    def test_buyer_capacity_call_is_answered(self):
        transport = FakeTransport(("read_planning_section", {"section": "capacity_analysis"}))
        answer = self.ask(transport, role="BUYER", question="Summarize the plant capacity situation.")
        self.assertEqual(answer.answer.executions[0].result["section"], "capacity_analysis")

    def test_explanation_rejection_carries_rule_ref(self):
        def converted(proposed):
            proposed["summary"] = "Fulfilment is about 49 percent."
        transport = FakeTransport(("read_planning_section", {"section": "service_analysis"}),
                                  explanation=converted)
        with self.assertRaises(CloudAIRejected) as caught:
            self.ask(transport, now=300.0, question="How is service?")
        # Stage 8: Cloud answers use the v2 structured validator; D1 adds the EX_ phase.
        self.assertEqual((caught.exception.code, caught.exception.ref),
                         ("ANSWER_REJECTED", "EX_DERIVED_NUMBER_UNVERIFIED"))

    def test_no_tool_rejection_carries_rule_ref(self):
        with self.assertRaises(CloudAIRejected) as caught:
            self.ask(FakeTransport(no_call_text="Service is 99 percent."), now=400.0,
                     question="Is service at risk?")
        self.assertEqual(caught.exception.ref, "NT_SUMMARY_UNVERIFIED_NUMBER")  # D1 phase prefix


if __name__ == "__main__":
    unittest.main()
