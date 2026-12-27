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
    _number_tokens, asked_plant, driver_question, evaluate_structured_answer, salvage_structured_answer, structured_answer_check,
    summary_numbers_verifiable,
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


HEADLAMP = ("product_plant", "s1", {"Product_Name": "Headlamp", "Planning_Priority": 3, "Product Card Id": "PRD-1"})


class RuleTests(unittest.TestCase):
    QUESTIONS = {  # V2 definition failures -> words the rule must contain
        "diff between Watch and At Risk?": ("backlog remains", "no inventory remains", "100%"),
        "淨需求是怎麼算的？有扣掉在途的貨嗎": ("外部到貨", "扣除"),
        "優先級是怎麼定的？數字大的比較重要嗎": ("產品主檔", "3 最高", "淨需求"),
        "how does its priority compare to the other stuff made at that plant?": ("3 is the highest", "product ID"),
        "為什麼優先級低的就會被排到後面？規則是什麼": ("產品編號",),
        "Watch 是什麼意思？跟 Healthy 差在哪": ("生產覆蓋率低於 100%", "期末沒有庫存"),
        "what does backlog actually count here, just late orders or cancelled ones too?": ("no cancelled orders",),
        "P1 is overloaded in combined stress - which products should i push out first?": ("postpone first",),
        "P3 的機台稼動率跟良率大概多少": ("沒有機台層級資料",),
        # Regression run 2026-12-27.
        "產能中斷情境下，P1 有哪些產品可以先往後延？": ("Planning_Priority 最低",),  # C15.1
        "工作負荷單位是什麼？為什麼不是用件數算": ("件數 × 係數",),  # S51.1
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
        for text in ("Priority runs from 1 to 3 and 3 is the highest; Headlamp has priority 3.",
                     "優先級從 1 到 3，3 最高；Headlamp 的優先級是 3。"):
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
        for text in ("Headlamp has priority 3. The two measures differ.", "Headlamp 的優先級是 3，無法提供這兩項數值。",
                     "Headlamp has priority 3; those two products come later."):
            self.assertEqual(check("what priority is Headlamp", text, [HEADLAMP], cited), (), text)
        for text in ("Headlamp has priority 3 and two products are short.", "Headlamp 的優先級是 3，有兩項產品缺貨。"):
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

    def test_instructions_ask_for_complete_answers(self):
        self.assertIn(s6.COPILOT_COMPLETENESS_SENTENCE, s6.explanation_v2_instructions(tools_offered=True))


if __name__ == "__main__":
    unittest.main()
