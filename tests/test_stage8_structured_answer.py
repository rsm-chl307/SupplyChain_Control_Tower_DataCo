"""Stage 8 answer quality P1-4/P1-5: structured v2 answers, tiers and verified computation."""
import json
import unittest

from src.ai_brief.workflow import prepare_brief
from src.ai_copilot import stage6_local_validation as s6
from src.ai_copilot.local_tool_contracts import LocalToolRejected
from src.ai_copilot.local_tool_gateway import LocalPlanningToolGateway
from src.ai_copilot.local_tool_orchestrator import (
    structured_answer_check, validate_structured_explanation,
)
from src.synthetic_context import SyntheticHarness


def call(name, args):
    return {"type": "function_call", "name": name, "call_id": "call_v2", "arguments": json.dumps(args)}


class StructuredBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.harness = SyntheticHarness()
        cls.review = prepare_brief(cls.harness, cls.harness.issue("Baseline")).review
        gateway = LocalPlanningToolGateway(cls.review, role="PLANNER", harness=cls.harness)
        cls.inv = gateway.execute(call("read_planning_section", {"section": "inventory_analysis"}))
        cls.svc = gateway.execute(call("read_planning_section", {"section": "service_analysis"}))
        cls.cap = gateway.execute(call("read_planning_section", {"section": "capacity_analysis"}))
        cls.wi = gateway.execute(call("simulate_synthetic_what_if", {
            "plant_id": "P1", "demand_multiplier": 1.1, "capacity_multiplier": 0.8}))

    @classmethod
    def tearDownClass(cls):
        cls.harness.close()

    @staticmethod
    def fact(execution, fid, ref, field):
        record = next(r for r in execution.result["records"] if r["source_ref"] == ref)
        return {"id": fid, "tool_name": execution.tool_name, "scenario_id": execution.result["scenario_id"],
                "source_ref": ref, "field": field, "value": record["values"][field]}

    def check(self, execution, segments, facts, *, question="What is the ending backlog?",
              depth="DIRECT", status="ANSWERED", language="en"):
        proposed = {"answer_status": status, "segments": segments, "facts": facts}
        return structured_answer_check((execution,), proposed, question=question, depth=depth,
                                       reply_language=language)

    def backlog_facts(self):
        return [self.fact(self.inv, 1, "s11", "Ending_Backlog"), self.fact(self.inv, 2, "s12", "Ending_Backlog")]


def seg(kind, text, ids=()):
    return {"type": kind, "text": text, "fact_ids": list(ids)}


class ShapeAndTierTests(StructuredBase):
    def test_direct_answer_accepted(self):
        reasons, answer = self.check(self.inv, [seg("FACT", "Ending backlog is 6 units at the horizon end.", [1])],
                                     self.backlog_facts()[:1])
        self.assertEqual(reasons, ())
        self.assertEqual(answer.summary, "Ending backlog is 6 units at the horizon end.")
        self.assertEqual((answer.answer_status, answer.answer_depth), ("ANSWERED", "DIRECT"))
        self.assertEqual(answer.facts[0]["id"], 1)

    def test_shape_errors(self):
        good = [seg("FACT", "Ending backlog is 6.", [1])]
        facts = self.backlog_facts()[:1]
        cases = [
            ({"answer_status": "ANSWERED", "segments": good, "facts": facts, "extra": 1}, "SHAPE_INVALID"),
            ({"answer_status": "MAYBE", "segments": good, "facts": facts}, "SHAPE_INVALID"),
            ({"answer_status": "ANSWERED", "segments": [], "facts": facts}, "SEGMENT_SHAPE_INVALID"),
            ({"answer_status": "ANSWERED", "segments": [seg("OPINION", "x", [1])], "facts": facts},
             "SEGMENT_SHAPE_INVALID"),
            ({"answer_status": "ANSWERED", "segments": [seg("FACT", "Backlog is 6.", [9])], "facts": facts},
             "FACT_ID_UNKNOWN"),
            ({"answer_status": "ANSWERED", "segments": [seg("FACT", "Backlog is high.")], "facts": facts},
             "FACT_SEGMENT_UNCITED"),
            ({"answer_status": "ANSWERED", "segments": good, "facts": [dict(facts[0], value=7.0)]},
             "FACT_VALUE_MISMATCH"),
            ({"answer_status": "ANSWERED", "segments": good, "facts": [dict(facts[0], field="Ending_Cost")]},
             "FACT_SOURCE_NOT_FOUND"),
            ({"answer_status": "ANSWERED", "segments": good, "facts": []}, "FACT_COUNT_INVALID"),
        ]
        for proposed, reason in cases:
            with self.subTest(reason=reason):
                reasons, answer = structured_answer_check((self.inv,), proposed, question="Backlog?",
                                                          depth="DIRECT")
                self.assertIn(reason, reasons)
                self.assertIsNone(answer)

    def test_budgets_per_tier(self):
        facts = self.backlog_facts()[:1]
        # Owner decision 2026-12-05: DIRECT 1,400 / ANALYTICAL 3,600 / DECISION 6,000 characters.
        long_text = "Ending backlog is 6 units. " + "The plan stays under pressure. " * 130
        insight = seg("INSIGHT", long_text[27:577])  # 550 characters (segment cap is 1,200 since 2026-12-06)
        fact = seg("FACT", "Ending backlog is 6 units.", [1])
        long_fact = seg("FACT", long_text[:550], [1])
        reasons, _ = self.check(self.inv, [long_fact] * 2, facts)  # 1,100: within DIRECT
        self.assertNotIn("BUDGET_EXCEEDED", reasons)
        reasons, _ = self.check(self.inv, [long_fact] * 3, facts)  # 1,650: over DIRECT
        self.assertIn("BUDGET_EXCEEDED", reasons)
        reasons, _ = self.check(self.inv, [fact] + [insight] * 6, facts, depth="ANALYTICAL")  # about 3,330
        self.assertEqual(reasons, ())
        reasons, _ = self.check(self.inv, [fact] + [insight] * 7, facts, depth="ANALYTICAL")  # about 3,880
        self.assertIn("BUDGET_EXCEEDED", reasons)

    def test_list_segment_up_to_1200_characters(self):
        # Owner decision 2026-12-06 (item I): one list segment may hold 1,200 characters (was 600).
        facts = self.backlog_facts()[:1]
        text = "Ending backlog is 6 units. " + "Listed item with its reason. " * 40
        ok = seg("FACT", text[:1150], [1])
        self.assertNotIn("SEGMENT_SHAPE_INVALID", self.check(self.inv, [ok], facts, depth="ANALYTICAL")[0])
        too_long = seg("FACT", (text * 2)[:1250], [1])
        self.assertIn("SEGMENT_SHAPE_INVALID", self.check(self.inv, [too_long], facts, depth="ANALYTICAL")[0])

    def test_tier_content_requirements(self):
        facts = self.backlog_facts()[:1]
        fact_only = [seg("FACT", "Ending backlog is 6 units.", [1])]
        self.assertIn("DEPTH_CONTENT_MISSING", self.check(self.inv, fact_only, facts, depth="ANALYTICAL")[0])
        # Owner decision 2026-12-06 (item H): a plain value question read from a risk/capacity section keeps the
        # ANALYTICAL length allowance but needs no INSIGHT; an analytical question still does.
        proposed = {"answer_status": "ANSWERED", "segments": fact_only, "facts": facts}
        self.assertEqual(structured_answer_check((self.inv,), proposed, question="Backlog?", depth="ANALYTICAL",
                                                 content_depth="DIRECT", reply_language="en")[0], ())
        self.assertIn("DEPTH_CONTENT_MISSING", structured_answer_check(
            (self.inv,), proposed, question="Why?", depth="ANALYTICAL", content_depth="ANALYTICAL",
            reply_language="en")[0])
        analytical = fact_only + [seg("INSIGHT", "This suggests capacity is binding.")]
        self.assertEqual(self.check(self.inv, analytical, facts, depth="ANALYTICAL")[0], ())
        self.assertIn("DEPTH_CONTENT_MISSING", self.check(self.inv, analytical, facts, depth="DECISION")[0])
        decision = analytical + [seg("RECOMMENDATION", "Consider expediting the at-risk product.")]
        self.assertEqual(self.check(self.inv, decision, facts, depth="DECISION")[0], ())
        self.assertIn("RECOMMENDATION_OUT_OF_TIER", self.check(self.inv, decision, facts, depth="DIRECT")[0])
        four = analytical + [seg("RECOMMENDATION", "Option.")] * 4
        self.assertIn("SEGMENT_SHAPE_INVALID", self.check(self.inv, four, facts, depth="DECISION")[0])

    def test_unavailable_status_waives_depth_content(self):
        reasons, answer = self.check(self.inv, [seg("INSIGHT", "This plan has no cost data.")],
                                     self.backlog_facts()[:1], question="What is the unit cost?",
                                     depth="ANALYTICAL", status="UNAVAILABLE")
        self.assertEqual(reasons, ())
        self.assertEqual(answer.answer_status, "UNAVAILABLE")

    def test_validate_raises_and_is_deterministic(self):
        with self.assertRaises(LocalToolRejected):
            validate_structured_explanation((self.inv,), {"answer_status": "ANSWERED", "segments": [],
                                                          "facts": []}, question="x", depth="DIRECT")
        segments = [seg("FACT", "P-1 at P-3 holds 3 of 6 units, or 50% of the backlog.", [1, 2]),
                    seg("INSIGHT", "Backlog is concentrated on one product.")]
        first = self.check(self.inv, segments, self.backlog_facts(), depth="ANALYTICAL")
        second = self.check(self.inv, segments, self.backlog_facts(), depth="ANALYTICAL")
        self.assertEqual(first, second)


class VerifiedComputationTests(StructuredBase):
    def analytical(self, fact_text, ids=(1, 2), insight="This suggests backlog is concentrated."):
        return self.check(self.inv, [seg("FACT", fact_text, ids), seg("INSIGHT", insight)],
                          self.backlog_facts(), depth="ANALYTICAL")

    def test_quotes_and_ratio_forms(self):
        facts = [self.fact(self.svc, 1, "s9", "Demand_Fulfillment_Rate")]
        for text in ("Fulfillment is 53.8%.", "Fulfillment is 54%.", "Fulfillment is 53.85%.",
                     "Fulfillment is 0.54.", "Fulfillment is 0.5384615384615384."):
            with self.subTest(text=text):
                self.assertEqual(self.check(self.svc, [seg("FACT", text, [1])], facts,
                                            question="How is fulfillment?")[0], ())
        for text in ("Fulfillment is 53.9%.", "Fulfillment is 0.5.", "Fulfillment is 53.851%."):
            with self.subTest(text=text):
                self.assertIn("DERIVED_NUMBER_UNVERIFIED",
                              self.check(self.svc, [seg("FACT", text, [1])], facts,
                                         question="How is fulfillment?")[0])

    def test_quantity_quote_cannot_be_rounded_or_shown_as_percent(self):
        facts = [self.fact(self.inv, 1, "s11", "Ending_Backlog")]
        self.assertIn("DERIVED_NUMBER_UNVERIFIED", self.check(self.inv, [seg("FACT", "Backlog is 600%.", [1])], facts)[0])
        self.assertIn("DERIVED_NUMBER_UNVERIFIED", self.check(self.inv, [seg("FACT", "Backlog is 6.4.", [1])], facts)[0])

    def test_one_operation_is_verified_and_recorded(self):
        reasons, answer = self.analytical("Ending backlog is 6, and P-1 at P-3 adds 3, leaving 3 elsewhere.")
        self.assertEqual(reasons, ())
        reasons, answer = self.analytical("P-1 at P-3 holds 3 of 6 units, or 50% of the backlog.")
        self.assertEqual(reasons, ())
        self.assertEqual(answer.derivations, ("Ending_Backlog 3 ÷ Ending_Backlog 6 = 50% [2][1]",))

    def test_wrong_or_uncited_calculation_is_rejected(self):
        self.assertIn("DERIVED_NUMBER_UNVERIFIED",
                      self.analytical("P-1 holds 3 of 6 units, or 55% of the backlog.")[0])
        self.assertIn("DERIVED_NUMBER_UNVERIFIED",
                      self.analytical("P-1 holds 3 of 6 units, or 50% of the backlog.", ids=(1,))[0])
        self.assertIn("DERIVED_NUMBER_UNVERIFIED",
                      self.analytical("Backlog is 6.", ids=(1,), insight="6 units is a lot.")[0])

    def test_interpretation_may_quote_cited_numbers(self):
        facts = [self.fact(self.cap, 1, "s7", "Capacity_Utilization"), self.fact(self.cap, 2, "s7", "Bottleneck_Plant_Weeks")]
        segments = [seg("FACT", "There are 3 bottleneck plant-weeks.", [2]),
                    seg("INSIGHT", "Utilization is at 100%, so this suggests no spare capacity.", [1])]
        self.assertEqual(self.check(self.cap, segments, facts, question="Is capacity a constraint?",
                                    depth="ANALYTICAL")[0], ())
        segments[1]["fact_ids"] = []
        self.assertIn("DERIVED_NUMBER_UNVERIFIED",
                      self.check(self.cap, segments, facts, question="Is capacity a constraint?",
                                 depth="ANALYTICAL")[0])

    def test_unit_mismatch_and_chained_arithmetic_are_rejected(self):
        facts = [self.fact(self.cap, 1, "s7", "Allocated_Workload"), self.fact(self.cap, 2, "s7", "Bottleneck_Plant_Weeks"),
                 self.fact(self.cap, 3, "s7", "Available_Workload_Capacity")]
        insight = [seg("INSIGHT", "Capacity is fully used.")]
        mixed = [seg("FACT", "Workload plus weeks gives 15.", [1, 2])] + insight
        self.assertIn("DERIVED_NUMBER_UNVERIFIED", self.check(self.cap, mixed, facts, depth="ANALYTICAL")[0])
        chained = [seg("FACT", "(12 + 12) ÷ 3 gives 8.", [1, 2, 3])] + insight
        self.assertIn("DERIVED_NUMBER_UNVERIFIED", self.check(self.cap, chained, facts, depth="ANALYTICAL")[0])

    def test_percentage_points_between_rates(self):
        facts = [self.fact(self.wi, 1, "s1", "Demand_Fulfillment_Rate"), self.fact(self.wi, 2, "s2", "Demand_Fulfillment_Rate")]
        segments = [seg("FACT", "Fulfillment falls from 53.8% to 40.6%, a drop of 13.3 percentage points.", [1, 2]),
                    seg("INSIGHT", "This suggests the plant cannot absorb the extra demand."),
                    seg("RECOMMENDATION", "Consider adding capacity at P-3.")]
        reasons, answer = self.check(self.wi, segments, facts, question="What if demand rises?",
                                     depth="DECISION")
        self.assertEqual(reasons, ())
        self.assertTrue(any("percentage points" in note for note in answer.derivations))

    def test_recommendation_may_only_quote(self):
        facts = [self.fact(self.wi, 1, "s1", "Ending_Backlog"), self.fact(self.wi, 2, "s2", "Ending_Backlog")]
        base = [seg("FACT", "Ending backlog rises from 6 to 8.5.", [1, 2]), seg("INSIGHT", "Capacity binds.")]
        effect = base + [seg("RECOMMENDATION", "Adding a shift would cut backlog by 2.5.", [1, 2])]
        self.assertIn("DERIVED_NUMBER_IN_RECOMMENDATION",
                      self.check(self.wi, effect, facts, question="What if?", depth="DECISION")[0])
        invented = base + [seg("RECOMMENDATION", "Adding a shift would cut backlog by 4.")]
        self.assertIn("DERIVED_NUMBER_UNVERIFIED",
                      self.check(self.wi, invented, facts, question="What if?", depth="DECISION")[0])
        quoted = base + [seg("RECOMMENDATION", "Consider expediting to bring the 8.5 backlog down.", [1])]
        self.assertEqual(self.check(self.wi, quoted, facts, question="What if?", depth="DECISION")[0], ())

    def test_what_if_inputs_and_question_numbers_are_allowed(self):
        facts = [self.fact(self.wi, 1, "s3", "Ending_Backlog_Change")]
        segments = [seg("FACT", "With demand ×1.1 (+10%) and capacity ×0.8, ending backlog rises by 2.5.", [1]),
                    seg("INSIGHT", "This suggests the plant is capacity bound."),
                    seg("RECOMMENDATION", "Consider re-prioritizing products.")]
        self.assertEqual(self.check(self.wi, segments, facts, question="What if demand rises 10%?",
                                    depth="DECISION")[0], ())

    def test_identifiers_and_dates_must_come_from_the_result(self):
        facts = self.backlog_facts()[:1]
        self.assertEqual(self.check(self.inv, [seg("FACT", "Backlog is 6 on 2017-01-08 at P-3.", [1])], facts)[0], ())
        self.assertIn("UNVERIFIED_IDENTIFIER",
                      self.check(self.inv, [seg("FACT", "Backlog is 6 at P-9.", [1])], facts)[0])

    def test_spelled_and_full_width_numbers(self):
        facts = self.backlog_facts()[:1]
        self.assertEqual(self.check(self.inv, [seg("FACT", "Ending backlog is six units.", [1])], facts)[0], ())
        self.assertIn("DERIVED_NUMBER_UNVERIFIED",
                      self.check(self.inv, [seg("FACT", "Ending backlog is about seven units.", [1])], facts)[0])
        self.assertIn("DERIVED_NUMBER_UNVERIFIED",
                      self.check(self.inv, [seg("FACT", "Ending backlog is ６.", [1])], facts)[0])

    def test_simplified_chinese_is_recorded_not_blocked(self):
        facts = self.backlog_facts()[:1]
        reasons, answer = self.check(self.inv, [seg("FACT", "这个计划的期末積壓為 6。", [1])], facts,
                                     question="期末積壓是多少？", language="zh-TW")
        self.assertEqual(reasons, ())
        self.assertEqual(answer.warnings, ("SIMPLIFIED_CHINESE",))
        _, clean = self.check(self.inv, [seg("FACT", "期末積壓為 6。", [1])], facts,
                              question="期末積壓是多少？", language="zh-TW")
        self.assertEqual(clean.warnings, ())


class V2InstructionTests(unittest.TestCase):
    def test_v2_keeps_safety_and_language_requirements(self):
        text = s6.EXPLANATION_V2_INSTRUCTIONS
        for phrase in ("Never invent a KPI", "never write values into facts", "Never present another value as an estimate",
                       "Traditional Chinese (zh-TW)", "never in Simplified Chinese", "changed assumptions",
                       "compare with Baseline only when", "never invent values", "Never chain calculations",
                       "never forecast or estimate", "RECOMMENDATION segments may only copy numbers",
                       "Do not add headings"):
            self.assertIn(phrase, text)

    def test_v2_schema_is_strict(self):
        schema = s6.EXPLANATION_V2_SCHEMA
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(sorted(schema["required"]), ["answer_status", "facts", "segments"])
        segment = schema["properties"]["segments"]["items"]
        fact = schema["properties"]["facts"]["items"]
        for obj in (segment, fact):
            self.assertFalse(obj["additionalProperties"])
            self.assertEqual(sorted(obj["required"]), sorted(obj["properties"]))


if __name__ == "__main__":
    unittest.main()
