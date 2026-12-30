"""Fixes for the failures of the overall evaluation V2 (2026-12-26). No AI call and no network."""
from __future__ import annotations

import hashlib
import json
import time
import unittest
from unittest.mock import patch

import pandas as pd

from src.ai_brief.contract import canonical_bytes
from src.ai_brief.workflow import prepare_brief
from src.ai_copilot import stage6_local_validation as s6
from src.ai_copilot.local_tool_gateway import LocalPlanningToolGateway, LocalToolExecution
from src.ai_copilot.local_tool_orchestrator import (
    _number_tokens, asked_plant, driver_question, evaluate_structured_answer, measure_agreement_reasons,
    no_tool_rejection_reasons,
    priority_direction_reasons, salvage_structured_answer, structured_answer_check, summary_numbers_verifiable,
    validate_tool_explanation,
)
from src.ai_copilot.metric_catalog import METRICS, definition_question, glossary, plan_rules, static_number_text
from src.planning_risk import backlog_peak
from src.synthetic_context import SyntheticHarness

FILTERS = dict(product_id=None, plant_id=None, week=None, sort_by=None, sort_order=None, limit=None)


class PlanDataTests(unittest.TestCase):
    """The tools now return what the V2 questions needed (expected values from the V2 answer key)."""

    @classmethod
    def setUpClass(cls):
        cls.harness = SyntheticHarness(fixture_id="extended_v1")
        review = prepare_brief(cls.harness, cls.harness.issue("Baseline"), profile="copilot").review
        cls.gateway = LocalPlanningToolGateway(review, role="PLANNER", harness=cls.harness, copilot=True)
        cls.cache = {}

    @classmethod
    def tearDownClass(cls):
        cls.harness.close()

    def run_tool(self, name, **args):
        key = (name, json.dumps(args, sort_keys=True))
        if key not in self.cache:
            self.cache[key] = self.gateway.execute({"type": "function_call", "name": name, "arguments": json.dumps(args),
                                                    "call_id": f"call_{len(self.cache)}"})
        return self.cache[key]

    def read(self, scenario, section, **filters):
        args = {"section": section, **FILTERS, **filters}
        return (self.run_tool("read_planning_section", **args) if scenario == "Baseline" else
                self.run_tool("inspect_synthetic_scenario", scenario=scenario, **args))

    def what_if(self, plant, demand, capacity):
        return self.run_tool("simulate_synthetic_what_if", plant_id=plant, demand_multiplier=demand,
                             capacity_multiplier=capacity)

    @staticmethod
    def rows(execution, kind):
        return [r["values"] for r in execution.result["records"] if r["kind"] == kind]

    def test_two_measures_that_disagree_are_not_called_support(self):  # Run 2, S27.1, critical
        results = (self.read("Baseline", "capacity_analysis", limit=64),)
        wrong = ("PLT-3 is less loaded; the remaining capacity figures support the same conclusion: 621.0 versus 712.9 for PLT-2.",
                 "PLT-3 的利用率較低，剩餘產能也支持 PLT-3 優於 PLT-2。")
        for text in wrong:
            self.assertEqual(measure_agreement_reasons(text, results), ["MEASURES_DISAGREE"], text)
        for text in ("PLT-3 is less loaded, but PLT-2 has more remaining capacity; the two measures also differ.",
                     "PLT-3 has 621.0 remaining and PLT-2 712.9.",  # No claim that one measure supports the other.
                     "PLT-1 is fuller than PLT-3 and also has less remaining capacity."):  # These two agree.
            self.assertEqual(measure_agreement_reasons(text, results), [], text)
        self.assertIn("MEASURES_DISAGREE", s6.RETRY_HINTS)

    def test_fulfillment_rate_per_plant(self):  # S12.1, C05.1, C05.2, C09.2
        surge = {v["Plant_ID"]: v for v in self.rows(self.read("Demand_Surge", "service_analysis"), "service_plant")}
        self.assertEqual([round(surge[f"PLT-{n}"]["Demand_Fulfillment_Rate"], 4) for n in (1, 2, 3)], [.8557, .9984, 1.0])
        only = self.read("Demand_Surge", "service_analysis", plant_id="PLT-3").result["records"]
        self.assertEqual([r["kind"] for r in only], ["service_plant"])
        total = self.rows(self.read("Demand_Surge", "service_analysis"), "service_total")[0]
        for field in ("Scenario_Qualified_Demand", "Fulfilled_Current_Qty", "Ending_Backlog", "Ending_Inventory"):
            self.assertAlmostEqual(sum(v[field] for v in surge.values()), total[field], places=6)

    def test_sorting_keeps_the_rows_per_plant(self):  # S12.1, targeted check 2026-12-26
        ranked = self.read("Demand_Surge", "service_analysis", sort_by="In_Week_Fill_Rate", sort_order="asc", limit=64)
        kinds = [r["kind"] for r in ranked.result["records"]]
        self.assertEqual(kinds, ["service_week"] * 16 + ["service_plant"] * 3)
        self.assertEqual([v["Plant_ID"] for v in self.rows(ranked, "service_plant")], ["PLT-1", "PLT-2", "PLT-3"])
        worst = self.read("Demand_Surge", "service_analysis", sort_by="In_Week_Fill_Rate", sort_order="asc", limit=1)
        self.assertEqual([r["kind"] for r in worst.result["records"]], ["service_week"])

    def test_peak_backlog_week(self):  # C08.2
        total = self.rows(self.read("Demand_Surge", "service_analysis"), "service_total")[0]
        self.assertEqual(total["Peak_Backlog_Week_Dates"], "2017-04-23")
        self.assertAlmostEqual(total["Peak_Weekly_Backlog"], 708.729, places=3)
        for scenario in ("Baseline", "Demand_Surge", "Capacity_Disruption", "Combined_Stress"):
            read = self.read(scenario, "service_analysis")
            total, weeks = self.rows(read, "service_total")[0], self.rows(read, "service_week")
            high = max(w["Ending_Backlog"] for w in weeks)
            self.assertAlmostEqual(total["Peak_Weekly_Backlog"], high)
            self.assertEqual(total["Peak_Backlog_Week_Dates"],
                             ", ".join(sorted(w["Order_Date"] for w in weeks if abs(w["Ending_Backlog"] - high) < 1e-9)))

    def test_no_backlog_has_no_peak_week(self):
        none = backlog_peak(pd.DataFrame({"Order_Date": ["2017-01-08"], "Ending_Backlog": [0.0]}))
        self.assertEqual(none, {"Peak_Weekly_Backlog": 0.0, "Peak_Backlog_Week_Dates": "none"})

    def test_the_plant_whose_capacity_is_cut_is_named(self):  # S38.1
        expected = {"Baseline": 0.0, "Demand_Surge": 0.0, "Capacity_Disruption": -.2, "Combined_Stress": -.2}
        for scenario, cut in expected.items():
            plants = {v["Plant_ID"]: v["Plant_Capacity_Change_Rate"] for v in
                      self.rows(self.read(scenario, "capacity_analysis"), "plant_summary")}
            self.assertEqual(plants, {"PLT-1": cut, "PLT-2": 0.0, "PLT-3": 0.0})
            risk = self.read(scenario, "risk_analysis")
            self.assertEqual(len(self.rows(risk, "risk_detail")), 24)  # Every product still fits in one result.
            for v in self.rows(risk, "risk_detail"):
                self.assertEqual(v["Plant_Capacity_Change_Rate"], plants[v["Plant_ID"]])
        record = ("plant_summary", "s1", {"Plant_ID": "PLT-1", "Plant_Capacity_Change_Rate": -.2})
        for text, passes in (("P1 loses 20% of its capacity.", True), ("P1 loses 30% of its capacity.", False)):
            self.assertEqual(check("why?", text, [record], [("s1", "Plant_Capacity_Change_Rate")]) == (), passes, text)

    def test_counts_and_totals_over_all_products(self):  # S04.1, S06.1, C04.1, S32.1
        execution = self.read("Baseline", "risk_analysis")
        overview, products = self.rows(execution, "risk_overview")[0], self.rows(execution, "risk_detail")
        self.assertEqual(overview["Total_Ending_Inventory"], 119.0)
        self.assertEqual(overview["Products_With_Zero_Ending_Inventory"], 18)
        self.assertEqual(overview["Products_Total"], len(products))
        self.assertEqual(overview["Products_At_Risk"], sum(v["Risk_Category"] == "At Risk" for v in products))
        self.assertAlmostEqual(overview["Total_Ending_Backlog"], sum(v["Ending_Backlog"] for v in products), places=6)
        surge = self.rows(self.read("Demand_Surge", "risk_analysis"), "risk_overview")[0]
        self.assertAlmostEqual(surge["Total_Ending_Inventory"], 107.8, places=6)

    def test_products_that_cause_a_scenarios_drop(self):  # S38.1, S49.1
        worst = self.read("Capacity_Disruption", "risk_analysis", sort_by="Unfulfilled_Change_From_Baseline",
                          sort_order="desc", limit=3).result["records"]
        self.assertEqual([r["values"]["Product_Name"] for r in worst],
                         ["Performance T-Shirt", "Running Shorts", "Hiking Boot"])
        self.assertAlmostEqual(worst[2]["values"]["Unfulfilled_Change_From_Baseline"], 88.12, places=2)
        self.assertEqual({r["values"]["Plant_ID"] for r in worst}, {"PLT-1"})
        newly = {v["Product_Name"] for v in self.rows(self.read("Demand_Surge", "risk_analysis"), "risk_detail")
                 if v["Risk_Category"] == "At Risk" and v["Baseline_Risk_Category"] != "At Risk"}
        self.assertEqual(newly, {"Sports Cap", "Trekking Poles"})

    def test_every_peak_and_bottleneck_week_is_listed(self):  # S21.1, C13.2
        plants = {v["Plant_ID"]: v for v in self.rows(self.read("Baseline", "capacity_analysis"), "plant_summary")}
        self.assertEqual(plants["PLT-2"]["Peak_Utilization_Week_Dates"], "2017-03-12, 2017-03-19, 2017-03-26")
        self.assertEqual(plants["PLT-2"]["Lowest_Utilization_Week_Dates"], "2017-01-08")
        for v in plants.values():
            self.assertEqual(len(v["Bottleneck_Week_Dates"].split(", ")), v["Bottleneck_Weeks"])
        p3 = next(v for v in self.rows(self.what_if("PLT-3", 1.0, .6), "PLANT_IMPACT") if v["Plant_ID"] == "PLT-3")
        weeks = p3["Bottleneck_Week_Dates"].split(", ")
        self.assertEqual((len(weeks), weeks[0], weeks[-1]), (12, "2017-01-22", "2017-04-23"))

    def test_what_if_covers_inventory_and_every_product(self):  # C14.1, C06.3, S44.1
        more = self.what_if("PLT-1", 1.3, 1.0)
        self.assertAlmostEqual(self.rows(more, "SIMULATED_SCENARIO_KPI")[0]["Ending_Inventory"], 70.1, places=6)
        self.assertEqual(self.rows(more, "BASELINE_KPI")[0]["Ending_Inventory"], 119.0)
        cut = self.what_if("PLT-1", 1.0, .6)
        fine, short = self.rows(cut, "PRODUCT_NO_SHORTFALL"), self.rows(cut, "PRODUCT_SHORTFALL")
        self.assertIn("Camping Tent", {v["Product_Name"] for v in fine})
        self.assertEqual(len(fine) + len(short), 24)
        self.assertAlmostEqual(sum(v["Ending_Inventory"] for v in fine + short),
                               self.rows(cut, "SIMULATED_SCENARIO_KPI")[0]["Ending_Inventory"], places=6)
        for v in short:
            self.assertEqual(v["Newly_Short"], v["Baseline_Current_Demand_Unfulfilled_Qty"] == 0
                             and v["Current_Demand_Unfulfilled_Qty"] > 0)

    def test_answers_about_a_stopped_plant_pass_the_number_check(self):  # S41.1
        done = self.what_if("PLT-3", 1.0, 0.0)
        records = {r["kind"]: r for r in reversed(done.result["records"])}
        what_if, base = records["SIMULATED_SCENARIO_KPI"], records["BASELINE_KPI"]
        cited = [(what_if, "Demand_Fulfillment_Rate"), (what_if, "Ending_Backlog"), (base, "Demand_Fulfillment_Rate"),
                 (base, "Ending_Backlog")]
        facts = [{"id": n, "tool_name": done.tool_name, "scenario_id": done.result["scenario_id"],
                  "source_ref": r["source_ref"], "field": f, "value": r["values"][f]} for n, (r, f) in enumerate(cited, 1)]
        self.assertAlmostEqual(facts[0]["value"], .8063, places=4)
        self.assertAlmostEqual(facts[1]["value"], 1486.48, places=2)
        rate = f"{facts[2]['value'] * 100:.1f}%"
        for question, text in (
                ("如果 P3 整個停工（產能0），會怎樣？",
                 f"P3 產能降為 0 時，整體需求滿足率由 {rate} 降至 80.6%，期末積壓由 449.48 件增加到 1,486.48 件，增加 1,037 件。"),
                ("what if P3 stops completely, capacity 0?",
                 f"With P3 at zero capacity, the fulfillment rate falls from {rate} to 80.6% and ending backlog rises "
                 "from 449.48 to 1,486.48 units, 1,037 more.")):
            segments = [{"type": "FACT", "text": text, "fact_ids": [1, 2, 3, 4]}]
            for draft, passes in ((text, True), (text.replace("1,037", "1,137"), False)):
                segments[0]["text"] = draft
                reasons, _ = structured_answer_check((done,), {"answer_status": "ANSWERED", "segments": segments,
                                                               "facts": facts}, question=question, depth="DIRECT")
                self.assertEqual(reasons == (), passes, (draft, reasons))

    def test_plan_statements_are_not_hidden_by_a_plant_filter(self):  # S55.1
        plain = self.read("Baseline", "system_limitations").result
        read = self.read("Baseline", "system_limitations", plant_id="PLT-2", week="2017-01-08").result
        self.assertEqual(read["records"], plain["records"])
        self.assertNotIn("filters", read)
        self.assertNotIn("changeover", json.dumps(read["records"]).lower())  # C19.1: this plan has no line data.
        with self.assertRaisesRegex(Exception, "NO_MATCHING_RECORDS"):
            self.read("Baseline", "risk_analysis", plant_id="PLT-9")

    def test_workload_is_pieces_times_a_factor_per_product(self):  # S51.1: the stated rule holds in the plan.
        for product, factor in (("PRD-1", 1.5), ("PRD-6", .6)):
            rows = self.rows(self.read("Baseline", "inventory_analysis", product_id=product), "product_week")
            made = [r for r in rows if r["Internal_Production_Qty"]]
            self.assertTrue(made)
            for row in made:
                self.assertAlmostEqual(row["Allocated_Workload"], factor * row["Internal_Production_Qty"], places=6)

    def test_production_quantity_of_a_product_week(self):  # S20.1
        row = self.read("Baseline", "inventory_analysis", product_id="Insulated Bottle",
                        week="2017-03-12").result["records"][0]["values"]
        self.assertEqual((row["Scenario_Qualified_Demand"], row["Internal_Production_Qty"]), (33.0, 33.0))

    def test_new_fields_have_a_definition(self):
        for execution in (self.read("Baseline", "risk_analysis"), self.read("Baseline", "service_analysis"),
                          self.read("Baseline", "capacity_analysis"), self.what_if("PLT-1", 1.3, 1.0)):
            for record in execution.result["records"]:
                for field, value in record["values"].items():
                    if type(value) in (int, float) and field != "Risk_Rank":
                        self.assertIn(field, METRICS)

    def test_a_first_read_slower_than_one_timeout_still_answers(self):  # S02.1
        # The real result is computed first, so the test depends only on the added delay, not on machine speed.
        args = {"scenario": "Demand_Surge", "section": "service_analysis"}
        slow = LocalPlanningToolGateway(self.gateway._review, role="PLANNER", harness=self.harness, copilot=True)
        original, ready, calls = slow._perform, {}, []

        def keep(spec, arguments):
            ready[spec.name] = original(spec, arguments)
            return ready[spec.name]

        def delayed(spec, arguments):
            calls.append(spec.name)
            time.sleep(1.5)
            return ready[spec.name]
        slow._timeout = 120.0
        with patch.object(slow, "_perform", keep):
            slow.execute({"type": "function_call", "call_id": "call_w", "name": "inspect_synthetic_scenario",
                          "arguments": json.dumps(args)})
        slow._timeout = 1.0
        with patch.object(slow, "_perform", delayed):
            result = slow.execute({"type": "function_call", "call_id": "call_x", "name": "inspect_synthetic_scenario",
                                   "arguments": json.dumps(args)})
        self.assertEqual((len(calls), result.result["scenario_id"]), (1, "Demand_Surge"))


class EvidenceCheckTests(unittest.TestCase):
    """The files are read and hashed on every check, but identical content is parsed and validated only once."""

    def test_unchanged_files_are_validated_once_and_a_change_is_still_rejected(self):
        from src import synthetic_context as module
        with patch.object(module, "validate_comparison_input", wraps=module.validate_comparison_input) as checked:
            with SyntheticHarness(fixture_id="extended_v1") as harness:
                first = checked.call_count
                context = harness.issue("Baseline")
                harness.verify(context)
                harness.snapshot(context)
                self.assertGreater(first, 0)
                self.assertEqual(checked.call_count, first)
                path = harness._run_path / "allocation_result.csv"
                original = path.read_bytes()
                path.write_bytes(original.replace(b"Demand_Surge", b"Demand_Xurge", 1))
                with self.assertRaises(module.ContextRejected):
                    harness.verify(context)
                path.write_bytes(original)
                harness.verify(context)


def execution(records):
    result = {"tool_name": "read_planning_section", "run_id": "R-1", "scenario_id": "Baseline", "context_id": "c",
              "section": "risk_analysis",
              "records": [{"kind": k, "source_ref": ref, "values": v} for k, ref, v in records]}
    digest = hashlib.sha256(canonical_bytes(result)).hexdigest()
    return LocalToolExecution("call_1", "read_planning_section", digest, digest, result)


def check(question, text, records, cited):
    done = execution(records)
    values = {(ref, f): v for _, ref, row in records for f, v in row.items()}
    facts = [{"id": n, "tool_name": done.tool_name, "scenario_id": "Baseline", "source_ref": ref, "field": f,
              "value": values[ref, f]} for n, (ref, f) in enumerate(cited, 1)]
    segments = [{"type": "FACT", "text": text, "fact_ids": [f["id"] for f in facts]}]
    return structured_answer_check((done,), {"answer_status": "ANSWERED", "segments": segments, "facts": facts},
                                   question=question, depth="DIRECT")[0]


HEADLAMP = ("product_plant", "s1", {"Product_Name": "Headlamp", "Planning_Priority": 1, "Product Card Id": "PRD-1"})


class RuleTests(unittest.TestCase):
    QUESTIONS = {  # V2 definition failures -> words the rule must contain
        "diff between Watch and At Risk?": ("backlog remains", "no inventory remains", "100%"),
        "淨需求是怎麼算的？有扣掉在途的貨嗎": ("外部到貨", "扣除"),
        "優先級是怎麼定的？數字大的比較重要嗎": ("產品主檔", "1 最高", "淨需求"),
        "how does its priority compare to the other stuff made at that plant?": ("1 is the highest", "product ID"),
        "為什麼優先級低的就會被排到後面？規則是什麼": ("產品編號",),
        "Watch 是什麼意思？跟 Healthy 差在哪": ("生產覆蓋率低於 100%", "期末沒有庫存"),
        "what does backlog actually count here, just late orders or cancelled ones too?": ("no cancelled orders",),
        "P1 is overloaded in combined stress - which products should i push out first?": ("postpone first",),
        "P3 的機台稼動率跟良率大概多少": ("沒有機台層級資料",),
        # Regression run 2026-12-27.
        "產能中斷情境下，P1 有哪些產品可以先往後延？": ("優先級最低",),  # C15.1
        "工作負荷單位是什麼？為什麼不是用件數算": ("件數 × 係數",),  # S51.1
        "so can it go over 100%?": ("cannot exceed 100%",),  # C17.2, run 2
        "what counts as a 'bottleneck' here, over 100% or just close to it?": ("is not a bottleneck",),  # S50.1, run 2
        "whats driving the risk on rain jacket in demand surge?": ("no inventory remains",),  # C12.1, run 2
        "P2 換線時間大概多久？排程有考慮嗎": ("沒有考慮換線", "system_limitations"),  # C19.1
    }

    def test_each_failed_definition_question_now_gets_its_rule(self):
        for question, words in self.QUESTIONS.items():
            language = s6.reply_language(question)
            text = " ".join(glossary(question, language)["rules"])
            for word in words:
                self.assertIn(word, text, question)
                self.assertIn(word, static_number_text(question, language))

    def test_other_questions_get_no_rule(self):
        for question in ("top 3 plant-weeks with the lowest utilization", "這週需求多少？", "camp stove peak week?"):
            self.assertEqual(plan_rules(question, "en"), [])

    def test_definition_answers_need_no_current_value(self):  # C08.3
        question = "what does backlog actually count here, just late orders or cancelled ones too?"
        text = "Backlog counts undelivered demand that is still owed; cancelled orders are not in it."
        self.assertTrue(definition_question(question))
        self.assertEqual(check(question, text, [HEADLAMP], [("s1", "Product_Name")]), ())
        self.assertFalse(definition_question("how much backlog is left?"))
        self.assertIn("METRIC_SUBSTITUTION",
                      check("how much backlog is left?", text, [HEADLAMP], [("s1", "Product_Name")]))

    def test_rule_numbers_are_allowed_but_product_values_are_still_checked(self):
        for text in ("Priority runs from 1 to 3 and 1 is the highest; Headlamp has priority 1.",
                     "優先級從 1 到 3，1 最高；Headlamp 的優先級是 1。"):
            self.assertEqual(check("what priority is Headlamp", text, [HEADLAMP], [("s1", "Planning_Priority")]), (), text)
        self.assertEqual(check("diff between Watch and At Risk?", "At Risk means a fulfillment rate below 100%.",
                               [HEADLAMP], [("s1", "Product_Name")]), ())
        for text in ("Headlamp has priority 2.", "Headlamp fulfillment is 100%.", "1 to 4 products are short."):
            self.assertTrue(check("what about Headlamp", text, [HEADLAMP], [("s1", "Planning_Priority")]), text)

    def test_scenario_totals_can_be_compared(self):  # S32.1
        rows = [("risk_overview", "s1", {"Total_Ending_Inventory": 119.0}),
                ("risk_overview", "s2", {"Total_Ending_Inventory": 107.8})]
        cited = [("s1", "Total_Ending_Inventory"), ("s2", "Total_Ending_Inventory")]
        text = "Total ending inventory is 119 units in Baseline and 107.8 units in the surge, 11.2 units lower."
        question = "total ending inventory baseline vs the surge, how much lower?"
        self.assertEqual(check(question, text, rows, cited), ())
        self.assertIn("DERIVED_NUMBER_UNVERIFIED", check(question, text.replace("11.2", "12.2"), rows, cited))

    def test_thousands_separators(self):  # S41.1
        for text, tokens in (("1,486.48 units", {"1486.48"}), ("12,345,678, then 7", {"12345678", "7"}),
                             ("weeks 3,4 and 1,23", {"3", "4", "1", "23"}), ("1,2345", {"1", "2345"}),
                             ("2017-03-12,119", {"2017-03-12", "119"})):
            self.assertEqual(_number_tokens(text), tokens)

    # The next four: right drafts that our own checks refused in the targeted check of 2026-12-26.
    def test_zero_floor_of_the_net_requirement(self):  # S53.1
        for text in ("淨需求＝積壓＋需求－庫存－到貨量，最低為 0。", "淨需求＝積壓＋需求－庫存，最低為零。",
                     "淨需求＝max（0，積壓＋需求－庫存）。", "Net requirement is never below 0."):
            self.assertTrue(summary_numbers_verifiable(text, ()), text)
        for text in ("期末庫存最低為 0。", "淨需求最低為 5。", "淨需求是 0。", "Net requirement is never below 0.5."):
            self.assertFalse(summary_numbers_verifiable(text, ()), text)

    def test_short_plant_names_are_read_as_the_plant(self):  # C05.2
        rows = [("service_plant", f"s{n}", {"Plant_ID": f"PLT-{n}", "In_Week_Fill_Rate": rate})
                for n, rate in ((1, .6067), (3, .9856))]
        question, cited = "and for the other plant?", [("s2", "In_Week_Fill_Rate")]
        rows = [(kind, f"s{i}", values) for i, (kind, _, values) in enumerate(rows, 1)]
        self.assertEqual(check(question, "For P3 the in-week fill rate is 98.56%.", rows, cited), ())
        self.assertIn("NUMBER_ENTITY_MISMATCH", check(question, "For P1 the in-week fill rate is 98.56%.", rows, cited))
        self.assertIn("UNVERIFIED_IDENTIFIER", check(question, "For P7 the in-week fill rate is 98.56%.", rows, cited))

    def test_pointing_back_is_not_a_quantity(self):  # C09.1, S57.1
        cited = [("s1", "Planning_Priority")]
        for text in ("Headlamp has priority 1. The two measures differ.", "Headlamp 的優先級是 1，無法提供這兩項數值。",
                     "Headlamp has priority 1; those two products come later."):
            self.assertEqual(check("what priority is Headlamp", text, [HEADLAMP], cited), (), text)
        for text in ("Headlamp has priority 1 and two products are short.", "Headlamp 的優先級是 1，有兩項產品缺貨。"):
            self.assertIn("DERIVED_NUMBER_UNVERIFIED",
                          check("what priority is Headlamp", text, [HEADLAMP], cited), text)

    def test_products_that_lower_a_rate_may_be_ranked_in_units(self):  # S38.1
        rows = [("risk_detail", "s1", {"Product_Name": "Headlamp", "Unfulfilled_Change_From_Baseline": 548.0})]
        cited, text = [("s1", "Unfulfilled_Change_From_Baseline")], "Headlamp 的未滿足量增加 548。"
        question = "產能中斷情境滿足率下降，主要是哪幾個產品拖累？為什麼是它們"
        self.assertTrue(driver_question(question))
        self.assertNotIn("METRIC_SUBSTITUTION", check(question, text, rows, cited))
        for other in ("這個情境的滿足率是多少？", "what is the fill rate?"):
            self.assertFalse(driver_question(other))
            self.assertIn("METRIC_SUBSTITUTION", check(other, text, rows, cited))

    PRODUCTS = [("risk_detail", "s1", {"Product Card Id": "PRD-9", "Product_Name": "Thermal Base Layer", "Plant_ID": "PLT-1",
                                       "Planning_Priority": 1, "Risk_Rank": 5, "Ending_Backlog": 84.48}),
                ("risk_detail", "s2", {"Product Card Id": "PRD-21", "Product_Name": "Sports Cap", "Plant_ID": "PLT-3",
                                       "Planning_Priority": 2, "Risk_Rank": 24, "Ending_Backlog": 0.0})]

    def test_products_of_another_plant_are_refused(self):  # C15.1
        cited = [("s1", "Product_Name"), ("s2", "Product_Name")]
        for question in ("產能中斷情境下，P1 有哪些產品可以先往後延？", "which products should P1 push out first?"):
            self.assertEqual(asked_plant(question), "PLT-1")
            self.assertNotIn("PRODUCT_SCOPE_MISMATCH", check(question, "Thermal Base Layer 可以先延。", self.PRODUCTS, cited))
            for text in ("Sports Cap 可以先延。", "Thermal Base Layer、Sports Cap 可以先延。", "先延 P3 的 Sports Cap。"):
                self.assertIn("PRODUCT_SCOPE_MISMATCH", check(question, text, self.PRODUCTS, cited), text)
        for question in ("哪些產品可以先延？", "P1 和 P3 有哪些產品缺貨？", "P1 的產品可以請其他廠支援嗎，哪些產品？",
                         "P1 的產能利用率是多少？", "Is Sports Cap made at P1?"):
            self.assertIsNone(asked_plant(question), question)
            self.assertNotIn("PRODUCT_SCOPE_MISMATCH", check(question, "Sports Cap 可以先延。", self.PRODUCTS, cited))

    def test_a_number_joined_to_a_word_is_checked_as_a_number(self):  # C16.2
        question, cited = "how bad is the backlog?", [("s1", "Risk_Rank"), ("s1", "Ending_Backlog")]
        good = "The #5-ranked product Thermal Base Layer has an 84.48-unit backlog."
        self.assertEqual(check(question, good, self.PRODUCTS, cited), ())
        for wrong in (good.replace("#5", "#4"), good.replace("84.48", "94.48")):
            self.assertIn("DERIVED_NUMBER_UNVERIFIED", check(question, wrong, self.PRODUCTS, cited), wrong)
        self.assertIn("UNVERIFIED_IDENTIFIER", check(question, good.replace("#5-ranked", "X5-ranked"), self.PRODUCTS, cited))

    def test_written_dates_are_bound_to_their_week(self):  # C08.1
        weeks = [("service_week", f"s{n}", {"Order_Date": f"2017-01-{day:02}", "Ending_Backlog": value})
                 for n, (day, value) in enumerate(((8, 0.0), (29, 60.56)), 1)]
        question, cited = "backlog week by week?", [("s1", "Ending_Backlog"), ("s2", "Ending_Backlog")]
        for text in ("Weekly backlog: Jan 8: 0; Jan 29: 60.56.", "Backlog is 60.56 on January 29th, 2017.",
                     "1月29日的積壓是 60.56。"):
            self.assertEqual(check(question, text, weeks, cited), (), text)
        self.assertIn("NUMBER_ENTITY_MISMATCH", check(question, "Backlog: Jan 8: 60.56.", weeks, cited))
        for text in ("Backlog is 60.56 on Jan 28.", "Backlog is 60.56 on Jan 29, 2018.", "1月28日的積壓是 60.56。"):
            self.assertIn("DERIVED_NUMBER_UNVERIFIED", check(question, text, weeks, cited), text)

    def test_missing_data_may_be_said_without_a_citation(self):  # S55.1
        question = "how many operators does P2 have on night shift"

        def salvaged(text, status="UNAVAILABLE", kind="FACT"):
            done = (execution([("limitation", "s1", {"Limitations": "No forecast."})]),)
            proposed = {"answer_status": status, "facts": [], "segments": [{"type": kind, "text": text, "fact_ids": []}]}
            evaluation = evaluate_structured_answer(done, proposed, question=question, depth="DIRECT")
            self.assertIsNone(evaluation.answer)  # The first attempt still gets a retry.
            return salvage_structured_answer(done, evaluation, question=question, depth="DIRECT")

        good = "The plan does not provide P2's operator count by shift."
        self.assertEqual(salvaged(good).answer_status, "UNAVAILABLE")
        self.assertIsNone(salvaged(good, status="ANSWERED"))
        self.assertIsNone(salvaged(good, kind="RECOMMENDATION"))
        for text in ("The plan does not provide it; P2 usually has 12 operators.", "P2 has twelve operators.",
                     "The count is missing, but there is no shortage at P2."):
            self.assertIsNone(salvaged(text), text)

    def linked(self, text, cited, second=None):
        """The evaluation of a one or two segment answer that cites ``cited`` in its first segment."""
        plant = ("whatif_plant", "s3", {"Plant_ID": "PLT-2", "Unmet_Workload": 3591.4, "Baseline_Unmet_Workload": 158.5})
        done = execution(self.PRODUCTS + [plant])
        facts = [{"id": i, "source_ref": ref, "field": field} for i, (ref, field) in enumerate(cited, 1)]
        segments = [{"type": "FACT", "text": text, "fact_ids": [f["id"] for f in facts]}]
        if second:
            segments.append({"type": "FACT", "text": second, "fact_ids": [1]})
        return evaluate_structured_answer((done,), {"answer_status": "ANSWERED", "segments": segments, "facts": facts},
                                          question="what if P2 runs at 70%?", depth="DIRECT")

    def test_a_right_number_without_its_citation_is_linked(self):  # S39.1
        text = "P2 lacks 3591.40 capacity units (EqWU), compared with 158.50 at baseline."
        done = self.linked(text, [("s3", "Unmet_Workload")])
        self.assertIsNotNone(done.answer, done.reasons)
        self.assertIn("FACTS_LINKED", done.repairs)
        self.assertIn(("Baseline_Unmet_Workload", 158.5), [(f["field"], f["value"]) for f in done.answer.facts])
        for wrong in (text.replace("158.50", "168.50"), text.replace(" at baseline", " last year")):
            self.assertIn("DERIVED_NUMBER_UNVERIFIED", self.linked(wrong, [("s3", "Unmet_Workload")]).reasons, wrong)
        reverse = self.linked(text, [("s3", "Baseline_Unmet_Workload")])  # C16.3: only the Baseline side was cited.
        self.assertIsNotNone(reverse.answer, reverse.reasons)
        cited, first = [("s3", "Unmet_Workload"), ("s1", "Ending_Backlog")], "P2 lacks 3591.40 capacity units (EqWU)."
        self.assertIsNotNone(self.linked(first, cited, "Thermal Base Layer ends with 84.48 units of backlog.").answer)
        self.assertIsNone(self.linked(first, cited, "Sports Cap ends with 84.48 units of backlog.").answer)

    # -- Regression run 2, 2026-12-27: right content removed by our own checks --------------------------------------

    def test_priority_levels_and_their_order_are_read_as_numbers(self):  # S45.1
        records = [("product_plant", "s1", {"Product_Name": "Kids Sandal", "Product Card Id": "PRD-1", "Planning_Priority": 3})]
        cited = [("s1", "Planning_Priority")]
        self.assertEqual(check("which first?", "Kids Sandal is a priority-3 product.", records, cited), ())
        self.assertIn("DERIVED_NUMBER_UNVERIFIED", check("which first?", "Kids Sandal is a priority-2 product.", records, cited))
        for text, ok in (("Kids Sandal waits behind the priority-1 products.", True), ("Kids Sandal goes to the priority-2 group before others.", True),
                         ("Kids Sandal and others are priority-2 products.", False), ("Priority-2 products: Kids Sandal.", False),
                         ("Kids Sandal comes first; these are the priority-1 group.", False)):
            self.assertEqual(check("which first?", text, records, cited) == (), ok, text)
        rule = "Priority 1 is served first, then priority 2, then priority 3. Kids Sandal has priority 3."
        self.assertEqual(check("which first?", rule, records, cited), ())

    def test_a_priority_change_in_the_wrong_direction_is_refused(self):  # C11.3, critical
        for text in ("把 Performance T-Shirt 的 Planning_Priority 從 2 調高至 3", "Raise its priority from 2 to 3.",
                     "Raise the priority of Rain Jacket to 3.", "Lower the priority from 3 to 1.", "優先級 3→1 可以降低它"):
            self.assertEqual(priority_direction_reasons(text), ["PRIORITY_DIRECTION"], text)
        for text in ("Raise its priority from 2 to 1.", "把優先級由 1 調降為 2", "Raise output from 2 to 3.",
                     "先調高 Performance T-Shirt 的 Planning_Priority：它的 Risk_Rank 為 3", "Raise its priority, as its rank moved to 3.",
                     "Raise its Planning_Priority: it is ranked 3.", "Priority 3 products wait; add capacity to P1.", "Raise the priority of A, lower that of B to 3."):
            self.assertEqual(priority_direction_reasons(text), [], text)
        records = [HEADLAMP]
        self.assertIn("PRIORITY_DIRECTION", check("what now?", "Raise the priority of Headlamp from 1 to 3.", records,
                                                  [("s1", "Planning_Priority")]))
        self.assertIn("PRIORITY_DIRECTION", s6.RETRY_HINTS)

    # -- Targeted check, 2026-12-30: wrong statements that passed as checked, and right ones that were refused ---------

    def test_one_priority_for_a_list_is_checked_for_every_product(self):  # S38.1, critical
        records = [("product_plant", f"s{n}", {"Product_Name": name, "Product Card Id": f"PRD-{n}", "Planning_Priority": level})
                   for n, (name, level) in enumerate((("Running Shorts", 2), ("Thermal Base Layer", 3), ("Hiking Boot", 2)), 1)]
        cited = [("s1", "Planning_Priority"), ("s2", "Planning_Priority"), ("s3", "Planning_Priority")]
        for text, ok in (("Running Shorts 與 Thermal Base Layer 的 Planning_Priority 為 3（最低），Hiking Boot 為 2。", False),
                         ("Thermal Base Layer 的 Planning_Priority 為 3（最低），Running Shorts 與 Hiking Boot 為 2。", True),
                         ("Running Shorts and Thermal Base Layer have priority 3.", False),
                         ("Running Shorts and Hiking Boot are both priority 2.", True),
                         ("Running Shorts 和 Hiking Boot 排在優先級 1 的產品之後。", True),
                         # Second check of the same day: the list is only referred to, or called the lowest level.
                         ("拖累的是 Running Shorts、Thermal Base Layer 及 Hiking Boot。這三項都在 PLT-1，Planning_Priority 都是 2。", False),
                         ("拖累的是 Thermal Base Layer、Running Shorts 及 Hiking Boot。這兩項的 Planning_Priority 都是 2。", True),
                         ("最低優先級產品是 Thermal Base Layer（Planning_Priority 3）和 Hiking Boot（Planning_Priority 2）。", False),
                         ("最低優先級產品是 Thermal Base Layer，其次是 Running Shorts 和 Hiking Boot。", True)):
            self.assertEqual("NUMBER_ENTITY_MISMATCH" not in check("why?", text, records, cited), ok, text)

    def test_what_if_values_and_newly_short_products_are_not_mixed_with_baseline(self):  # S44.1, critical
        records = [("PLANT_IMPACT", "s1", {"Plant_ID": "PLT-1", "Bottleneck_Weeks": 15, "Baseline_Bottleneck_Weeks": 13}),
                   ("PRODUCT_SHORTFALL", "s2", {"Product_Name": "Fitness Tracker Strap", "Product Card Id": "PRD-1", "Newly_Short": False}),
                   ("PRODUCT_SHORTFALL", "s3", {"Product_Name": "Headlamp", "Product Card Id": "PRD-2", "Newly_Short": True})]
        for text, ok in (("PLT-1 has 15 bottleneck weeks, the same as Baseline's 15.", False),
                         ("PLT-1 has 15 bottleneck weeks, against Baseline's 13.", True),
                         ("Newly short: Headlamp and Fitness Tracker Strap.", False), ("Newly short: Headlamp.", True),
                         ("Newly short: Headlamp. Fitness Tracker Strap was already short.", True)):
            cited = [("s1", "Bottleneck_Weeks"), ("s1", "Baseline_Bottleneck_Weeks"), ("s2", "Newly_Short"), ("s3", "Newly_Short")]
            self.assertEqual("NUMBER_ENTITY_MISMATCH" not in check("what if?", text, records, cited), ok, text)

    def test_the_allocation_rule_told_the_wrong_way_round_is_refused(self):  # C15.1, S45.1, critical
        for text in ("工廠產能不足時先排低優先級產品。", "When capacity is short, schedule the lowest-priority products first.",
                     "Among those three, defer the one with the larger net requirement first."):
            self.assertEqual(priority_direction_reasons(text), ["PRIORITY_DIRECTION"], text)
        for text in ("產能不足時先延後低優先級產品。", "先排除低優先級產品。", "Defer the lowest-priority products first.",
                     "The larger net requirement is served first, so defer the smaller one first."):
            self.assertEqual(priority_direction_reasons(text), [], text)

    def test_the_week_count_of_a_named_plant_is_linked(self):  # S34.1
        records = [("plant", "s1", {"Plant_ID": "PLT-1", "Bottleneck_Weeks": 13, "Capacity_Utilization": 0.9217}),
                   ("plant", "s2", {"Plant_ID": "PLT-2", "Bottleneck_Weeks": 3, "Capacity_Utilization": 0.8063})]
        def linked(text):
            facts = [{"id": n, "source_ref": f"s{n}", "field": "Capacity_Utilization"} for n in (1, 2)]
            return evaluate_structured_answer((execution(records),), {"answer_status": "ANSWERED", "facts": facts, "segments": [
                {"type": "FACT", "text": text, "fact_ids": [1, 2]}]}, question="why?", depth="DIRECT")
        right = "In Baseline PLT-1 was short in 13 weeks at 92.17% utilization, PLT-2 in 3 weeks at 80.63%."
        self.assertIsNotNone(linked(right).answer, linked(right).reasons)
        swapped = right.replace("13 weeks", "X").replace("3 weeks", "13 weeks").replace("X", "3 weeks")
        for wrong in (swapped, right.replace("In Baseline ", "Last year ")):
            self.assertIn("DERIVED_NUMBER_UNVERIFIED", linked(wrong).reasons, wrong)

    def test_a_priority_level_of_a_group_is_not_read_as_a_named_products_priority(self):  # S38.1, S45.1, second check
        records = [("product_plant", f"s{n}", {"Product_Name": name, "Product Card Id": f"PRD-{n}", "Planning_Priority": level})
                   for n, (name, level) in enumerate((("Running Shorts", 2), ("Thermal Base Layer", 3), ("Rain Jacket", 1)), 1)]
        cited = [("s1", "Planning_Priority"), ("s2", "Planning_Priority"), ("s3", "Planning_Priority")]
        for text, ok in (("受影響產品的 Planning_Priority 為 2 或 3，而 Rain Jacket 為優先級 1。", True),
                         ("Postpone those priority-3 products before the priority-2 products, such as Running Shorts.", True),
                         ("Running Shorts 的 Planning_Priority 為 2，Thermal Base Layer 為 3（1最高、3最低）。", True),
                         ("Rain Jacket 的 Planning_Priority 為 2。", False)):
            self.assertEqual("NUMBER_ENTITY_MISMATCH" not in check("why?", text, records, cited), ok, text)

    def test_source_marks_and_too_many_facts_do_not_void_a_right_answer(self):  # S34.1, S44.1, second check
        records = [("PRODUCT_SHORTFALL", f"s{n}", {"Product_Name": f"Item{chr(64 + n)}", "Product Card Id": f"PRD-{n}",
                                                   "Risk_Category": "At Risk", "Ending_Backlog": n + 0.5}) for n in range(1, 25)]
        facts = [{"id": 24 * k + n, "source_ref": f"s{n}", "field": field} for n in range(1, 25)
                 for k, field in enumerate(("Product_Name", "Risk_Category", "Ending_Backlog"))]
        def answer(text):
            return evaluate_structured_answer((execution(records),), {"answer_status": "ANSWERED", "facts": facts, "segments": [
                {"type": "FACT", "text": text, "fact_ids": [f["id"] for f in facts]}]}, question="which?", depth="DIRECT")
        done = answer("ItemA ends with 1.5 units of backlog [49], ItemX with 24.5 [50–72].")
        self.assertIsNotNone(done.answer, done.reasons)
        self.assertEqual((len(done.answer.facts), "[" in done.proposed["segments"][0]["text"]), (64, False))
        self.assertIn("DERIVED_NUMBER_UNVERIFIED", answer("ItemA ends with 1.7 units of backlog [49].").reasons)

    def test_a_field_name_written_into_source_ref_is_read(self):  # S49.1
        proposed = {"answer_status": "ANSWERED", "facts": [{"id": 1, "source_ref": "s1 Planning_Priority", "field": "Planning_Priority"}],
                    "segments": [{"type": "FACT", "text": "Headlamp has priority 1.", "fact_ids": [1]}]}
        done = evaluate_structured_answer((execution([HEADLAMP]),), proposed, question="what priority?", depth="DIRECT")
        self.assertIsNotNone(done.answer, done.reasons)

    def test_zero_inventory_as_a_term_needs_its_count(self):  # C10.1, C04.1
        records = [("product", "s1", {"Product_Name": "Trekking Poles", "Zero_Inventory_Weeks": 15, "Ending_Inventory": 11.0})]
        for text in ("Trekking Poles 的零庫存週數是 15 週。", "Trekking Poles has 15 weeks with zero inventory."):
            self.assertEqual(check("which is exposed?", text, records, [("s1", "Zero_Inventory_Weeks")]), (), text)
        self.assertIn("DERIVED_NUMBER_UNVERIFIED", check("which is exposed?", "Trekking Poles has zero inventory.", records,
                                                         [("s1", "Ending_Inventory")]))

    def test_a_complete_risk_rule_may_be_explained_without_data(self):  # S52.1
        question = "diff between Watch and At Risk?"
        static = static_number_text(question, "en")
        text = ("**At Risk**: demand fulfillment is below 100% or backlog remains. **Watch**: none of these, but production "
                "covered less than required or ending inventory is zero.")
        self.assertTrue(summary_numbers_verifiable(text, (), question, static))
        self.assertTrue(validate_tool_explanation((), {"summary": text + " x" * 200, "facts": []}, question=question,
                                                  static_text=static).summary)
        self.assertIn("SUMMARY_LENGTH_INVALID", no_tool_rejection_reasons("x " * 500, question, static))
        self.assertIn("SUMMARY_LENGTH_INVALID", no_tool_rejection_reasons("x " * 300, question))
        for wrong in ("Watch means zero backlog.", "Watch means below 90%.", "Trekking Poles has 12 units."):
            self.assertFalse(summary_numbers_verifiable(wrong, (), question, static), wrong)

    def test_values_in_brackets_belong_to_the_product_before_them(self):  # C04.3
        records = [("product", f"s{n}", {"Product_Name": name, "Product Card Id": f"PRD-{n}", "Risk_Rank": n, "Ending_Backlog": v})
                   for n, (name, v) in enumerate((("Performance T-Shirt", 81.0), ("Hiking Boot", 75.48)), 1)]
        cited = [(ref, field) for _, ref, _ in records for field in ("Risk_Rank", "Ending_Backlog")]
        text = "Performance T-Shirt first (rank 1; ending backlog {}), followed by Hiking Boot (rank 2; {})."
        self.assertEqual(check("order?", text.format("81", "75.48"), records, cited), ())
        self.assertIn("NUMBER_ENTITY_MISMATCH", check("order?", text.format("75.48", "81"), records, cited))

    def test_the_asked_metric_may_stand_in_the_interpretation(self):  # S38.1
        records = [("product", "s1", {"Product_Name": "Hiking Boot", "Risk_Category": "At Risk",
                                      "Unfulfilled_Change_From_Baseline": 88.12, "Ending_Inventory": 0.0})]
        done = (execution(records),)

        def reasons(field, value):
            facts = [{"id": 1, "source_ref": "s1", "field": "Risk_Category"}, {"id": 2, "source_ref": "s1", "field": field}]
            segments = [{"type": "FACT", "text": "Hiking Boot 是 At Risk。", "fact_ids": [1]},
                        {"type": "INSIGHT", "text": f"主要拖累是 Hiking Boot（{value}）。", "fact_ids": [2]}]
            return evaluate_structured_answer(done, {"answer_status": "ANSWERED", "facts": facts, "segments": segments},
                                              question="滿足率下降，主要是哪幾個產品拖累？", depth="ANALYTICAL").reasons
        self.assertEqual(reasons("Unfulfilled_Change_From_Baseline", "88.12"), ())
        self.assertIn("METRIC_SUBSTITUTION", reasons("Ending_Inventory", "0"))

    def test_the_only_answer_among_several_messages_is_read(self):  # S34.1
        answer = json.dumps({"answer_status": "ANSWERED", "segments": [], "facts": []})
        self.assertEqual(s6._single_answer(['{"tool_uses": []}', answer]), answer)
        self.assertIsNone(s6._single_answer([answer, answer]))
        self.assertIsNone(s6._single_answer(["text", '{"tool_uses": []}']))

    def test_a_reply_cut_off_at_the_output_limit_is_recognised(self):  # S49.1
        def reply(**changes):
            body = {"id": "resp_1", "object": "response", "status": "incomplete", "model": s6.FIXED_MODEL_ID, "output": [],
                    "incomplete_details": {"reason": "max_output_tokens"},
                    "usage": {"input_tokens": 10, "output_tokens": 8000, "total_tokens": 8010}, **changes}
            return s6.GenerationHTTPResponse(200, json.dumps(body).encode(), "req_1")
        self.assertTrue(s6.output_limit_reached(reply()))
        self.assertFalse(s6.output_limit_reached(reply(status="completed")))
        self.assertFalse(s6.output_limit_reached(reply(incomplete_details={"reason": "content_filter"})))
        with self.assertRaises(s6.Stage6Rejected):
            s6.output_limit_reached(reply(model="another-model"))
        self.assertIn("briefly", s6.retry_feedback(("OUTPUT_LIMIT",)))

    def test_instructions_ask_for_complete_answers(self):
        self.assertIn(s6.COPILOT_COMPLETENESS_SENTENCE, s6.explanation_v2_instructions(tools_offered=True))


if __name__ == "__main__":
    unittest.main()
