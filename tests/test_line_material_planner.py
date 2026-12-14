"""Hand-calculated checks for the line/changeover/material engine (SCOPE WP-C, WP-D, WP-E)."""

import unittest

import pandas as pd

from src.line_material_planner import (LineMaterialInputs, plan_material_requirements, plant_capacity_from_lines,
                                       simulate_line_material, validate_line_material_inputs)
from src.line_material_validator import validate_line_material_results
from src.planning_inputs import WORKLOAD_ALLOCATION_POLICY

WEEKS = pd.date_range("2017-01-08", periods=3, freq="W-SUN")


def demand_frame(rows, *, scenario="Baseline", lost_pct=0.0):
    """rows: {(product, week_index): qty}; products A,B,C at plant P1 with priorities 3,2,1."""
    priority = {"A": 3, "B": 2, "C": 1}
    records = []
    for product in priority:
        for n, week in enumerate(WEEKS):
            qty = float(rows.get((product, n), 0.0))
            records.append({"Scenario": scenario, "Plant_ID": "P1", "Product Card Id": product, "Order_Date": week,
                            "Scenario_Qualified_Demand": qty, "Coverage_Status": "OBSERVED_DEMAND" if qty else "OBSERVED_ZERO",
                            "Planning_Priority": priority[product], "Lost_Sales_Pct": lost_pct,
                            "Backlog_Policy": "CARRY_FORWARD" if lost_pct == 0 else "LOST_SALES" if lost_pct == 100 else "PARTIAL_LOST_SALES"})
    return pd.DataFrame(records)


def initial(inventory=None):
    inventory = inventory or {}
    return pd.DataFrame([{"Plant_ID": "P1", "Product Card Id": p, "Beginning_Inventory": float(inventory.get(p, 0.0)), "Beginning_Backlog": 0.0}
                         for p in "ABC"])


NO_RECEIPTS = pd.DataFrame(columns=["Receipt_ID", "Plant_ID", "Product Card Id", "Order_Date", "External_Receipts_Qty"])


def lines_data(hours=10.0, *, calendar=None, changeover=2.0, materials=False, stock=None, open_pos=None, lead=1, moq=0.0, lot=0.0, safety=0.0, scrap=0.0):
    """L1 runs A and B (rate 10/h, changeover `changeover` h); L2 runs C (5/h) and is B's alternate (5/h)."""
    data = LineMaterialInputs(
        lines=pd.DataFrame({"Plant_ID": ["P1", "P1"], "Line_ID": ["L1", "L2"], "Weekly_Hours": [hours, hours]}),
        line_calendar=calendar if calendar is not None else pd.DataFrame(columns=["Line_ID", "Order_Date", "Available_Hours"]).astype({"Available_Hours": float}),
        line_products=pd.DataFrame({"Line_ID": ["L1", "L1", "L2", "L2"], "Product Card Id": ["A", "B", "C", "B"],
                                    "Run_Rate": [10.0, 10.0, 5.0, 5.0], "Preference": [1.0, 1.0, 1.0, 2.0]}),
        changeovers=pd.DataFrame({"Line_ID": ["L1", "L1", "L2", "L2"], "From_Product": ["A", "B", "C", "B"], "To_Product": ["B", "A", "B", "C"],
                                  "Changeover_Hours": [changeover, changeover, 1.0, 1.0]}),
    )
    if materials:
        data.materials = pd.DataFrame({"Material_ID": ["M1"], "Supplier": ["Supplier A"], "Lead_Time_Weeks": [float(lead)], "MOQ": [moq], "Lot_Size": [lot]})
        data.bom = pd.DataFrame({"Product Card Id": ["A", "B"], "Material_ID": ["M1", "M1"], "Qty_Per_Unit": [1.0, 1.0], "Scrap_Pct": [scrap, scrap]})
        data.material_stock = pd.DataFrame({"Plant_ID": ["P1"], "Material_ID": ["M1"], "On_Hand": [float(stock or 0.0)], "Safety_Stock": [safety]})
        data.open_pos = open_pos
    return data


def run(demand_rows, data, *, inventory=None, multiplier=1.0, lost_pct=0.0):
    demand = demand_frame(demand_rows, lost_pct=lost_pct)
    pools = plant_capacity_from_lines(data, WEEKS, "test").assign(Scenario="Baseline")
    pools["Available_Workload_Capacity"] = pools.Baseline_Workload_Capacity * multiplier
    result = simulate_line_material(demand, pools, initial(inventory), NO_RECEIPTS, data, quantity_step=0, allocation_policy=WORKLOAD_ALLOCATION_POLICY)
    validate_line_material_results(result, demand, initial(inventory), NO_RECEIPTS, data)  # raises on any failed check
    return result


def cell(states, product, week=0, column="Internal_Production_Qty"):
    row = states[(states["Product Card Id"] == product) & (states.Order_Date == WEEKS[week])]
    return row.iloc[0][column]


class LineAllocationTests(unittest.TestCase):
    def test_normal_case_with_one_changeover(self):
        # L1: A 50 units = 5 h, changeover 2 h, B 20 units = 2 h -> 9 of 10 h.
        out = run({("A", 0): 50, ("B", 0): 20}, lines_data())
        self.assertEqual(cell(out["states"], "A"), 50)
        self.assertEqual(cell(out["states"], "B"), 20)
        line = out["lines"].set_index(["Line_ID", "Order_Date"]).loc[("L1", WEEKS[0])]
        self.assertAlmostEqual(line.Production_Hours, 7)
        self.assertAlmostEqual(line.Changeover_Hours, 2)
        self.assertEqual(line.Changeovers, 1)
        self.assertEqual(cell(out["states"], "B", column="Binding_Constraint"), "")

    def test_constrained_line_spills_to_alternate(self):
        # A takes 8 h of L1; B pays 2 h changeover, gets 0 there -> goes to L2 at 5/h after C (priority 1 is later).
        out = run({("A", 0): 80, ("B", 0): 30}, lines_data())
        states = out["states"]
        self.assertEqual(cell(states, "A"), 80)
        self.assertEqual(cell(states, "B"), 30)  # 30 units = 6 h on L2
        self.assertIn("L2:30", cell(states, "B", column="Production_By_Line"))

    def test_changeover_larger_than_remaining_hours_is_reported(self):
        # A uses 9 h on L1; 1 h left <= 2 h changeover; L2 full by nothing? B goes to L2 (alternate) unless L2 also short.
        data = lines_data(hours=10.0)
        out = run({("A", 0): 90, ("B", 0): 100, ("C", 0): 0}, data)
        states = out["states"]
        self.assertEqual(cell(states, "B"), 50)  # all 10 h of L2 at 5/h; first product on L2 needs no setup
        self.assertEqual(cell(states, "B", column="Binding_Constraint"), "CHANGEOVER")
        self.assertTrue(out["lines"].set_index(["Line_ID", "Order_Date"]).loc[("L1", WEEKS[0])].Line_Constrained)

    def test_line_capacity_shortage_and_priority(self):
        # Priority 3 A first: 120 units need 12 h > 10 h -> A gets 100; B blocked on L1, takes all L2 (10 h = 50).
        out = run({("A", 0): 120, ("B", 0): 60, ("C", 0): 10}, lines_data())
        states = out["states"]
        self.assertEqual(cell(states, "A"), 100)
        self.assertEqual(cell(states, "A", column="Binding_Constraint"), "LINE_CAPACITY")
        self.assertEqual(cell(states, "B"), 50)
        self.assertEqual(cell(states, "C"), 0)  # priority 1 loses L2 to B
        self.assertEqual(cell(states, "C", column="Binding_Constraint"), "LINE_CAPACITY")  # L2 has no hours left

    def test_zero_hours_zero_demand_and_inventory_cover(self):
        out = run({("A", 0): 10, ("B", 0): 5}, lines_data(), multiplier=0.0)
        self.assertEqual(out["states"].Internal_Production_Qty.sum(), 0)
        self.assertTrue(out["pools"].Workload_Shortage.iloc[0])
        out = run({}, lines_data())
        self.assertEqual(out["states"].Internal_Production_Qty.sum(), 0)
        self.assertEqual(out["lines"].Production_Hours.sum(), 0)
        out = run({("A", 0): 10}, lines_data(), inventory={"A": 15})
        self.assertEqual(cell(out["states"], "A"), 0)
        self.assertEqual(cell(out["states"], "A", column="Ending_Inventory"), 5)

    def test_calendar_override_and_scenario_multiplier(self):
        calendar = pd.DataFrame({"Line_ID": ["L1"], "Order_Date": [WEEKS[1]], "Available_Hours": [4.0]})
        out = run({("A", 1): 100}, lines_data(calendar=calendar), multiplier=0.5)
        self.assertEqual(cell(out["states"], "A", week=1), 20)  # 4 h x 0.5 x 10/h

    def test_last_product_carries_into_next_week(self):
        # Week 0 ends on B (L1); week 1 starts with A -> changeover 2 h charged in week 1.
        out = run({("A", 0): 10, ("B", 0): 10, ("A", 1): 10}, lines_data())
        line = out["lines"].set_index(["Line_ID", "Order_Date"]).loc[("L1", WEEKS[1])]
        self.assertAlmostEqual(line.Changeover_Hours, 2)

    def test_lost_sales_pct_applies_in_line_mode(self):
        out = run({("A", 0): 120}, lines_data(), lost_pct=50)
        self.assertAlmostEqual(cell(out["states"], "A", column="Lost_Sales_Qty"), 10)
        self.assertAlmostEqual(cell(out["states"], "A", column="Ending_Backlog"), 10)

    def test_deterministic(self):
        first = run({("A", 0): 120, ("B", 0): 60, ("C", 1): 30}, lines_data())
        second = run({("A", 0): 120, ("B", 0): 60, ("C", 1): 30}, lines_data())
        for name in ["states", "pools", "lines"]:
            pd.testing.assert_frame_equal(first[name], second[name])


class MaterialTests(unittest.TestCase):
    def test_material_binds_in_priority_order(self):
        # 30 units of M1 for A (40) and B (20): A gets 30, B gets nothing.
        out = run({("A", 0): 40, ("B", 0): 20}, lines_data(materials=True, stock=30))
        states = out["states"]
        self.assertEqual(cell(states, "A"), 30)
        self.assertEqual(cell(states, "A", column="Binding_Constraint"), "MATERIAL")
        self.assertEqual(cell(states, "A", column="Binding_Detail"), "M1")
        self.assertEqual(cell(states, "B"), 0)
        material = out["materials"].iloc[0]
        self.assertEqual(material.Consumed_Qty, 30)
        self.assertEqual(material.Ending_Stock, 0)
        self.assertEqual(material.Shortage_Qty, 30)

    def test_scrap_increases_usage(self):
        out = run({("A", 0): 50}, lines_data(materials=True, stock=50, scrap=25))
        self.assertAlmostEqual(cell(out["states"], "A"), 40)  # 50 / 1.25

    def test_open_po_arrival_and_lead_time_window(self):
        # Lead time 2: week 0-1 needs cannot be ordered (past due), week 2 can; open PO of 10 lands in week 1.
        open_pos = pd.DataFrame({"PO_ID": ["PO1"], "Plant_ID": ["P1"], "Material_ID": ["M1"], "Order_Date": [WEEKS[1]], "PO_Qty": [10.0]})
        out = run({("A", 0): 10, ("A", 1): 10, ("A", 2): 10}, lines_data(materials=True, stock=0, open_pos=open_pos, lead=2))
        states = out["states"]
        self.assertEqual(cell(states, "A", 0), 0)
        self.assertEqual(cell(states, "A", 1), 10)  # open PO: backlog 10 + demand 10 = 20 needed, 10 available
        self.assertEqual(cell(states, "A", 2), 20)  # the first orderable planned PO catches up the past-due gap
        self.assertEqual(len(out["past_due_releases"]), 1)  # week-0 gap; week 1 adds none (open PO covers its demand)
        self.assertEqual(out["past_due_releases"].iloc[0].Shortfall_Qty, 10)
        planned = out["planned_pos"]
        self.assertEqual(len(planned), 1)
        self.assertEqual(planned.iloc[0].Release_Week, WEEKS[0])
        self.assertEqual(planned.iloc[0].Arrival_Week, WEEKS[2])
        self.assertEqual(planned.iloc[0].Planned_PO_Qty, 20)

    def test_moq_and_lot_rounding_and_safety_stock(self):
        data = lines_data(materials=True, stock=0, lead=0, moq=25, lot=10, safety=5)
        demand = demand_frame({("A", 0): 12})
        planned, past = plan_material_requirements(demand, initial(), NO_RECEIPTS, data, WEEKS)
        self.assertEqual(planned.iloc[0].Net_Requirement_Qty, 17)  # 12 need + 5 safety
        self.assertEqual(planned.iloc[0].Planned_PO_Qty, 30)  # max(17, MOQ 25) rounded up to lot 10
        self.assertTrue(past.empty)

    def test_zero_stock_blocks_production_without_orders(self):
        out = run({("A", 0): 10}, lines_data(materials=True, stock=0, lead=5))
        self.assertEqual(cell(out["states"], "A"), 0)
        self.assertEqual(cell(out["states"], "A", column="Binding_Constraint"), "MATERIAL")
        self.assertTrue(out["planned_pos"].empty)

    def test_invalid_masters_rejected(self):
        items = {("P1", p) for p in "ABC"}
        data = lines_data()
        data.changeovers = data.changeovers.iloc[1:]
        with self.assertRaisesRegex(ValueError, "explicit hours"):
            validate_line_material_inputs(data, items, WEEKS)
        data = lines_data()
        data.line_products = data.line_products[data.line_products["Product Card Id"] != "C"]
        data.changeovers = data.changeovers[data.changeovers.Line_ID == "L1"]
        with self.assertRaisesRegex(ValueError, "without any eligible line"):
            validate_line_material_inputs(data, items, WEEKS)
        data = lines_data(materials=True, stock=1)
        data.bom = data.bom.assign(Scrap_Pct=100.0)
        with self.assertRaisesRegex(ValueError, "Scrap_Pct"):
            validate_line_material_inputs(data, items, WEEKS)


if __name__ == "__main__":
    unittest.main()
