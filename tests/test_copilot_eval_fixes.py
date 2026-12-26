"""Fixes after the 2026-12-10 live evaluation (Owner decisions): C1 full Brief with code-side sort, plant-week
utilization, product-to-plant map, what-if plant impact and history, and number-entity binding."""
import json
import unittest
from types import SimpleNamespace

from src.ai_brief.workflow import prepare_brief
from src.ai_copilot.local_tool_contracts import TOOL_RESULT_MAX_BYTES, LocalToolRejected
from src.ai_copilot.local_tool_gateway import LocalPlanningToolGateway
from src.ai_copilot.local_tool_orchestrator import _record_entities, entity_binding_reasons
from src.ai_brief.contract import canonical_bytes
from src.synthetic_context import SyntheticHarness


def call(name, args, n=[0]):
    n[0] += 1
    return {"type": "function_call", "name": name, "call_id": f"call_{n[0]}", "arguments": json.dumps(args)}


class FullBriefTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.harness = SyntheticHarness(fixture_id="extended_v1")
        cls.review = prepare_brief(cls.harness, cls.harness.issue("Baseline"), profile="copilot").review
        cls.brief = cls.review.verify()
        cls.gateway = LocalPlanningToolGateway(cls.review, role="PLANNER", harness=cls.harness, copilot=True)

    @classmethod
    def tearDownClass(cls):
        cls.harness.close()

    def read(self, **args):
        return self.gateway.execute(call("read_planning_section", args)).result

    def test_in_week_fill_rate_matches_the_engine(self):
        """Option C (2026-12-11): In_Week_Fill_Rate = Fulfilled_Current_Qty / Scenario_Qualified_Demand on the
        scenario, weekly, product and product-week rows."""
        rows = [r for s in ("service_analysis", "risk_analysis", "inventory_analysis")
                for r in self.read(section=s, limit=64)["records"] if "In_Week_Fill_Rate" in r["values"]]
        self.assertEqual({r["kind"] for r in rows}, {"service_total", "service_plant", "service_week", "risk_detail",
                                                      "product_week"})
        for record in rows:
            v = record["values"]
            if v["Scenario_Qualified_Demand"]:
                self.assertAlmostEqual(v["In_Week_Fill_Rate"],
                                       v["Fulfilled_Current_Qty"] / v["Scenario_Qualified_Demand"], places=9)
            else:
                self.assertIsNone(v["In_Week_Fill_Rate"])

    def test_on_time_shortfall_and_opening_position(self):
        """Eval findings RP02.2 / RB03.2 (2026-12-11): the on-time shortfall is on the service rows and the opening
        inventory and backlog on each product's risk row."""
        service = self.read(section="service_analysis", limit=64)["records"]
        for record in service:
            v = record["values"]
            self.assertAlmostEqual(v["Current_Demand_Unfulfilled_Qty"],
                                   v["Scenario_Qualified_Demand"] - v["Fulfilled_Current_Qty"], places=9)
        weekly = sum(r["values"]["Current_Demand_Unfulfilled_Qty"] for r in service if r["kind"] == "service_week")
        total = next(r["values"]["Current_Demand_Unfulfilled_Qty"] for r in service if r["kind"] == "service_total")
        self.assertAlmostEqual(weekly, total, places=6)
        self.assertAlmostEqual(total, 989.645152, places=5)
        risk = [r["values"] for r in self.read(section="risk_analysis", limit=64)["records"] if r["kind"] == "risk_detail"]
        zero = sorted(v["Product_Name"] for v in risk if v["Opening_Inventory_Qty"] == 0)
        self.assertIn("Thermal Base Layer", zero)
        self.assertTrue(all("Opening_Backlog_Qty" in v for v in risk))

    def test_brief_keeps_every_row(self):
        for section in ("inventory_analysis", "risk_analysis", "capacity_analysis"):
            selection = self.brief[section]["selection"]
            self.assertEqual(selection["returned_rows"], selection["total_rows"], section)
            self.assertFalse(selection["truncated"])
        self.assertEqual(self.brief["inventory_analysis"]["selection"]["total_rows"], 385)

    def test_unfiltered_read_is_bounded_and_reports_it(self):
        result = self.read(section="inventory_analysis")
        self.assertEqual(result["selection"], {"matched_rows": 385, "returned_rows": 24,
                                               "sort_by": None, "sort_order": None})
        self.assertEqual(result["records"][0]["kind"], "terminal")

    def test_sort_returns_the_true_extremes(self):
        weeks = [r["values"] for r in self.brief["capacity_analysis"]["records"] if r["kind"] == "plant_week"]
        p3 = sorted(v["Plant_Week_Capacity_Utilization"] for v in weeks if v["Plant_ID"] == "PLT-3")
        low = self.read(section="capacity_analysis", plant_id="PLT-3", sort_by="Plant_Week_Capacity_Utilization",
                        sort_order="asc", limit=2)
        self.assertEqual([r["values"]["Plant_Week_Capacity_Utilization"] for r in low["records"]], p3[:2])
        self.assertEqual(low["records"][0]["values"]["Order_Date"], "2017-04-23")  # RP10.2: lowest P3 week
        high = self.read(section="inventory_analysis", sort_by="Ending_Backlog", limit=3)
        self.assertEqual({r["kind"] for r in high["records"]}, {"product_week"})  # Summary row left out.
        backlogs = [r["values"]["Ending_Backlog"] for r in high["records"]]
        everything = sorted((r["values"]["Ending_Backlog"] for r in self.brief["inventory_analysis"]["records"]
                             if r["kind"] == "product_week"), reverse=True)
        self.assertEqual(backlogs, everything[:3])

    def test_filters_reach_every_product_week(self):
        row = self.read(section="inventory_analysis", product_id="Hiking Boot", week="2017-02-12")["records"]
        self.assertEqual(len(row), 1)
        self.assertEqual(row[0]["values"]["Ending_Backlog"], 0.0)  # RB08.2 truth: fully delivered that week

    def test_results_fit_the_byte_cap_and_bad_sort_is_not_available(self):
        result = self.read(section="risk_analysis", limit=64)
        self.assertLessEqual(len(canonical_bytes(result)), TOOL_RESULT_MAX_BYTES)
        self.assertEqual(result["selection"]["returned_rows"], len(result["records"]))
        with self.assertRaises(LocalToolRejected) as caught:
            self.read(section="service_analysis", sort_by="Nope")
        self.assertEqual(caught.exception.code, "SORT_FIELD_UNAVAILABLE")

    def test_lenient_selection_arguments(self):
        # RB11.1: sort_order without sort_by, or an out-of-range limit, must not fail the question.
        result = self.read(section="inventory_analysis", sort_order="desc", limit=0)
        self.assertEqual(result["selection"]["returned_rows"], 24)
        self.assertIsNone(result["selection"]["sort_order"])
        self.assertEqual(self.read(section="risk_analysis", limit=500)["selection"]["returned_rows"] <= 64, True)
        with self.assertRaises(LocalToolRejected) as caught:
            self.read(section="risk_analysis", sort_by="Ending Backlog!")
        self.assertEqual(caught.exception.code, "SORT_FIELD_UNAVAILABLE")

    def test_other_scenario_brief_is_cached(self):
        import time
        args = {"scenario": "Capacity_Disruption", "section": "risk_analysis"}
        started = time.monotonic()
        first = self.gateway.execute(call("inspect_synthetic_scenario", args)).result
        cold = time.monotonic() - started
        started = time.monotonic()
        second = self.gateway.execute(call("inspect_synthetic_scenario", args)).result
        self.assertLess(time.monotonic() - started, cold / 2)  # relative: robust under parallel test load
        self.assertEqual(first["records"], second["records"])
        self.assertEqual(second["scenario_id"], "Capacity_Disruption")

    def test_product_week_weekly_trend_and_plant_week_products(self):
        # RB08.1, RB09.1 / RP11.1 and RP04.3 truths (re-run follow-up).
        week = self.read(section="inventory_analysis", product_id="Hiking Boot", week="2017-02-05")["records"][0]
        values = week["values"]
        self.assertEqual(week["kind"], "product_week")
        self.assertEqual((values["Scenario_Qualified_Demand"], values["Fulfilled_Current_Qty"]), (17.0, 13.28))
        self.assertAlmostEqual(values["Current_Unfulfilled_Qty"], 3.72)
        weekly = {r["values"]["Order_Date"]: r["values"] for r in self.read(section="service_analysis")["records"]
                  if r["kind"] == "service_week"}
        self.assertEqual(len(weekly), 16)
        self.assertAlmostEqual(weekly["2017-01-29"]["Ending_Backlog"], 44.36)
        self.assertEqual(weekly["2017-01-08"]["Ending_Inventory"], 155.0)
        users = self.read(section="risk_analysis", plant_id="PLT-1", week="2017-04-23",
                          sort_by="Product_Allocated_Workload", limit=4)["records"]
        self.assertEqual([r["values"]["Product_Allocated_Workload"] for r in users], [94.5, 85.5, 84.0, 30.0])

    def test_what_if_description_says_demand_applies_everywhere(self):
        from src.ai_copilot.local_tool_contracts import local_tool_definitions
        tools = local_tool_definitions("PLANNER", (("PLT-1", "P1"),), copilot=True)
        what_if = next(t for t in tools if t["name"] == "simulate_synthetic_what_if")
        self.assertIn("applies to every product at every plant", what_if["description"])
        self.assertIn("not a forecast", what_if["description"])

    def test_plant_week_utilization_and_product_plant_map(self):
        for record in self.brief["capacity_analysis"]["records"]:
            if record["kind"] == "plant_week":
                values = record["values"]
                self.assertAlmostEqual(values["Plant_Week_Capacity_Utilization"],
                                       values["Allocated_Workload"] / values["Available_Workload_Capacity"])
        mapping = [r["values"] for r in self.brief["planning_summary"]["records"] if r["kind"] == "product_plant"]
        self.assertEqual(len(mapping), 24)
        self.assertEqual(sum(v["Plant_ID"] == "PLT-3" for v in mapping), 6)  # RP10.3 truth

    def test_routing_context_sends_no_source_list(self):
        from src.ai_copilot import stage6_local_validation as s6
        wire = s6.prepare_selection_request(self.review, role="PLANNER", question="How is service?",
                                            answer_format="v2").wire
        context = json.loads(json.loads(wire)["input"][0]["content"])["planning_context"]
        self.assertEqual(context["source_refs"], [])
        self.assertLess(len(wire), 20_000)

    def test_what_if_lists_each_plant_against_baseline(self):
        result = self.gateway.execute(call("simulate_synthetic_what_if", {
            "plant_id": "PLT-3", "demand_multiplier": 1.0, "capacity_multiplier": 0.5})).result
        impact = {r["values"]["Plant_ID"]: r["values"] for r in result["records"] if r["kind"] == "PLANT_IMPACT"}
        self.assertEqual(sorted(impact), ["PLT-1", "PLT-2", "PLT-3"])
        self.assertEqual((impact["PLT-3"]["Baseline_Bottleneck_Weeks"], impact["PLT-3"]["Bottleneck_Weeks"]), (1, 14))
        self.assertAlmostEqual(impact["PLT-3"]["Unmet_Workload"], 1328.2)  # RP08.3 truth
        # RP09.3: the scenario-wide bottleneck count is a scenario KPI, never next to one plant's ID.
        by_kind = {r["kind"]: r["values"] for r in result["records"]}
        self.assertNotIn("Bottleneck_Plant_Weeks", by_kind["PLANT_WEEK_CONSTRAINT"])
        self.assertEqual(by_kind["SIMULATED_SCENARIO_KPI"]["Bottleneck_Plant_Weeks"],
                         sum(v["Bottleneck_Weeks"] for v in impact.values()))
        self.assertEqual(by_kind["BASELINE_KPI"]["Bottleneck_Plant_Weeks"],
                         sum(v["Baseline_Bottleneck_Weeks"] for v in impact.values()))


class HistoryTests(unittest.TestCase):
    def test_what_if_parameters_lead_the_history_summary(self):
        from dashboard.copilot_view import _history_summary
        execution = SimpleNamespace(result={"simulation_inputs": {"plant_id": "PLT-1", "demand_multiplier": 1.2,
                                                                  "capacity_multiplier": 1.0}})
        answer = SimpleNamespace(segments=({"type": "FACT", "text": "Fulfillment falls.", "fact_ids": [1]},),
                                 summary="", executions=(execution,))
        self.assertTrue(_history_summary(answer).startswith(
            "[What-if run: plant_id PLT-1, demand_multiplier 1.2, capacity_multiplier 1.0]"))


def _diagnostics_script():
    from dashboard import copilot_view
    from src.ai_copilot.cloud_ai_service import CloudAIRejected
    refused = CloudAIRejected("ANSWER_REJECTED", "EX_DERIVED_NUMBER_UNVERIFIED")
    refused.diagnostics = ({"reasons": ["DERIVED_NUMBER_UNVERIFIED"], "claimed_status": "ANSWERED", "segments": [
        {"type": "FACT", "text": "Backlog is 989.65.", "cited": [], "unknown_fact_ids": [],
         "reasons": ["DERIVED_NUMBER_UNVERIFIED"], "offending": ["989.65"]}]},)
    copilot_view._render_rejection_diagnostics(refused)


class RejectedDraftViewTests(unittest.TestCase):
    def test_shown_only_with_the_debug_parameter(self):
        from streamlit.testing.v1 import AppTest
        plain = AppTest.from_function(_diagnostics_script).run()
        self.assertFalse(plain.exception)
        self.assertEqual(len(plain.expander), 0)
        debug = AppTest.from_function(_diagnostics_script)
        debug.query_params["copilot_debug"] = "1"
        debug.run()
        self.assertFalse(debug.exception)
        self.assertEqual(len(debug.expander), 1)
        self.assertIn("failing: 989.65", debug.code[0].value)


class CatalogCoverageTests(unittest.TestCase):
    def test_product_unfulfilled_total_can_be_summed(self):
        """Debug-view finding RB05.2 (2026-12-11): 20.9 + 9.6 = 30.5 over two cited products was refused because
        Current_Demand_Unfulfilled_Qty was not in the catalog."""
        from src.ai_copilot.local_tool_orchestrator import _derived_candidates
        cited = [("[1]", "Current_Demand_Unfulfilled_Qty", 20.900000000000002),
                 ("[2]", "Current_Demand_Unfulfilled_Qty", 9.600000000000016)]
        self.assertTrue(any(abs(c.value - 30.5) < 1e-6 for c in _derived_candidates(cited)))


class DistinctCountTests(unittest.TestCase):
    def test_count_of_distinct_products_over_more_records(self):
        """Eval finding RB03.3 (2026-12-11): 4 products cited through 8 records; "four products" is a count."""
        from src.ai_copilot.local_tool_orchestrator import _group_candidates
        cited = []
        for n, name in enumerate(("Thermal Base Layer", "Compression Socks", "Folding Chair", "Water Filter")):
            cited.append((f"[{2 * n + 1}]", {"source_ref": f"r{n}", "field": "Opening_Inventory_Qty", "value": 0.0}))
            cited.append((f"[{2 * n + 2}]", {"source_ref": f"p{n}", "field": "Product_Name", "value": name}))
            cited.append((f"[{2 * n + 2}]", {"source_ref": f"p{n}", "field": "Plant_ID",
                                             "value": "PLT-1" if n < 2 else "PLT-2"}))
        values = {c.value for c in _group_candidates(cited)}
        self.assertIn(4.0, values)   # four products
        self.assertIn(2.0, values)   # two plants
        self.assertNotIn(3.0, values)


class UnitBindingTests(unittest.TestCase):
    """Eval finding RB06.1 (2026-12-11): an EqWU workload must not be written as pieces or units."""
    workload = [{"field": "Plant_Week_Unmet_Workload", "value": 1180.92}]
    quantity = [{"field": "Ending_Backlog", "value": 966.22}]

    def check(self, text, facts):
        from src.ai_copilot.local_tool_orchestrator import unit_mismatch_reasons
        return unit_mismatch_reasons(text, facts, {})

    def test_workload_written_as_pieces_is_rejected(self):
        self.assertEqual(self.check("P1 在 2017-04-23 有 1180.92 件未滿足工作量。", self.workload),
                         ["NUMBER_UNIT_MISMATCH"])
        self.assertEqual(self.check("P1 has 1,180.92 units of unmet workload.", self.workload),
                         ["NUMBER_UNIT_MISMATCH"])

    def test_correct_units_pass(self):
        self.assertEqual(self.check("P1 有 1180.92 EqWU 未滿足工作量。", self.workload), [])
        self.assertEqual(self.check("期末積壓為 966.22 件。", self.quantity), [])
        self.assertEqual(self.check("Backlog is 966.22 EqWU.", self.quantity), ["NUMBER_UNIT_MISMATCH"])

    def test_numbers_of_both_units_are_not_judged(self):
        both = [{"field": "Plant_Week_Unmet_Workload", "value": 10.0}, {"field": "Ending_Backlog", "value": 10.0}]
        self.assertEqual(self.check("There are 10 units.", both), [])


class ListMarkerTests(unittest.TestCase):
    def test_list_markers_are_not_values(self):
        from src.ai_copilot.local_tool_orchestrator import strip_list_markers
        self.assertEqual(strip_list_markers("1. Kids Sandal 16.2%\n2. Thermal 17.9%"),
                         "  Kids Sandal 16.2%\n  Thermal 17.9%")
        self.assertEqual(strip_list_markers("Top: 1) A 12.3%; 10) B 1.5"), "Top:   A 12.3%;   B 1.5")
        for text in ("12 units at P1", "1.5 units", "Total 12.", "496.3 EqWU"):
            self.assertEqual(strip_list_markers(text), text)


class EntityBindingTests(unittest.TestCase):
    def setUp(self):
        execution = SimpleNamespace(tool_name="read_planning_section", result={"records": [
            {"source_ref": "s1", "values": {"Product Card Id": "PRD-3", "Product_Name": "Hiking Boot",
                                            "Demand_Fulfillment_Rate": 0.2863}},
            {"source_ref": "s2", "values": {"Product Card Id": "PRD-7", "Product_Name": "Running Shorts",
                                            "Demand_Fulfillment_Rate": 0.3435}},
            {"source_ref": "s3", "values": {"Plant_ID": "PLT-1", "Order_Date": "2017-04-23", "Unmet_Workload": 496.3}},
            {"source_ref": "s4", "values": {"Aggregation_Level": "Scenario", "Demand_Fulfillment_Rate": 0.9414}}]})
        self.entities, self.names = _record_entities((execution,))
        self.facts = [{"tool_name": "read_planning_section", "source_ref": ref, "field": field, "value": value}
                      for ref, field, value in (("s1", "Demand_Fulfillment_Rate", 0.2863),
                                                ("s2", "Demand_Fulfillment_Rate", 0.3435),
                                                ("s3", "Unmet_Workload", 496.3),
                                                ("s4", "Demand_Fulfillment_Rate", 0.9414))]

    def check(self, text):
        return entity_binding_reasons(text, self.facts, self.entities, self.names)

    def test_number_of_another_product_is_rejected(self):
        self.assertEqual(self.check("Running Shorts 為 34.35%；Hiking Boot 為 34.35%。"), ["NUMBER_ENTITY_MISMATCH"])
        self.assertEqual(self.check("PLT-1 in 2017-04-16 had 496.3 EqWU unmet."), ["NUMBER_ENTITY_MISMATCH"])

    def test_respectively_order_is_checked(self):
        # RB05.1: the values of two products swapped in a "respectively" list.
        self.assertEqual(self.check("Hiking Boot and Running Shorts are 34.35% and 28.63% respectively."),
                         ["NUMBER_ENTITY_MISMATCH"])

    def test_respectively_list_in_an_earlier_sentence(self):
        recs = [("Headlamp", 34.8), ("Daypack 20L", 27), ("Insulated Bottle", 17.4), ("Trekking Poles", 9.9)]
        execution = SimpleNamespace(tool_name="t", result={"records": [
            {"source_ref": f"s{i}", "values": {"Product Card Id": f"PRD-{i}", "Product_Name": name,
                                                "Ending_Inventory": value}} for i, (name, value) in enumerate(recs, 1)]})
        entities, names = _record_entities((execution,))
        facts = [{"tool_name": "t", "source_ref": f"s{i}", "field": "Ending_Inventory", "value": value}
                 for i, (_, value) in enumerate(recs, 1)]
        lead = "Healthy products: Headlamp, Daypack 20L, {} and {}. Their ending inventory is respectively 34.8, 27, 17.4 and 9.9 units."
        self.assertEqual(entity_binding_reasons(lead.format("Trekking Poles", "Insulated Bottle"), facts, entities,
                                                names), ["NUMBER_ENTITY_MISMATCH"])  # RB05.1 as answered
        self.assertEqual(entity_binding_reasons(lead.format("Insulated Bottle", "Trekking Poles"), facts, entities,
                                                names), [])

    def test_correct_and_respectively_forms_pass(self):
        for text in ("Hiking Boot 為 28.63%。", "Hiking Boot 和 Running Shorts 分別為 28.63% 與 34.35%。",
                     "PLT-1有496.3 EqWU未滿足（2017-04-23）。", "Overall fulfillment is 94.14%.",
                     "Hiking Boot is at risk. Overall fulfillment is 94.14%."):
            self.assertEqual(self.check(text), [], text)


if __name__ == "__main__":
    unittest.main()
