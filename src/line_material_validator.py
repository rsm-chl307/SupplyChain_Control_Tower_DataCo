"""Independent checks of line/changeover/material results; never imports the planner.

Recomputes balances from the source inputs and the published result columns
(SCOPE WP-C/WP-D). Failures raise with the check ID; a passed report is returned.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.countermeasures import MAX_WEEK_HOURS, apply_po_arrivals
from src.planning_inputs import ITEM_KEY, WEEK_KEY, weekly_dates

REASONS = {"MATERIAL", "CHANGEOVER", "LINE_CAPACITY", "DEMAND_EXCEEDS_AVAILABLE"}


def validate_line_material_results(
    result: dict[str, pd.DataFrame],
    expected_demand: pd.DataFrame,
    initial_state: pd.DataFrame,
    receipts: pd.DataFrame,
    data,
    countermeasures=None,
) -> pd.DataFrame:
    """Check identity, stock/obligation conservation, line hours, eligibility,
    material balances, purchase-order rules and shortage reasons."""
    report = []

    def check(check_id: str, condition: bool, message: str, rows: int) -> None:
        if not condition:
            raise ValueError(f"{check_id}: {message}")
        report.append({"Check_ID": check_id, "Passed": True, "Rows_Checked": rows, "Message": message})

    def close(a: float, b: float, tol: float = 1e-6) -> bool:
        return bool(np.isclose(float(a), float(b), rtol=1e-9, atol=tol))

    states = weekly_dates(result["states"])
    lines = weekly_dates(result["lines"])
    pools = weekly_dates(result["pools"])
    source = weekly_dates(expected_demand)
    arrivals = weekly_dates(receipts)
    key = ["Scenario"] + WEEK_KEY
    check("LM-IDENTITY", set(states[key].itertuples(index=False, name=None)) == set(source[key].itertuples(index=False, name=None))
          and not states.duplicated(key).any(), "exact scenario/product/week identity", len(states))

    rate = {(l, p): float(r) for l, p, r in zip(data.line_products.Line_ID, data.line_products["Product Card Id"], data.line_products.Run_Rate)}
    usage: dict[str, list[tuple[str, float]]] = {}
    if data.materials is not None:
        for p, m, q, s in zip(data.bom["Product Card Id"], data.bom.Material_ID, data.bom.Qty_Per_Unit, data.bom.Scrap_Pct):
            usage.setdefault(p, []).append((m, float(q) * (1 + float(s) / 100.0)))
    opening = {(p, q): (float(i), float(b), float(b)) for p, q, i, b in zip(
        initial_state.Plant_ID, initial_state["Product Card Id"], initial_state.Beginning_Inventory, initial_state.Beginning_Backlog)}
    line_production: dict[tuple, float] = {}
    material_use: dict[tuple, float] = {}
    for scenario, group in states.groupby("Scenario", sort=True):
        scenario_arrivals = arrivals if "Scenario" not in arrivals else arrivals[arrivals.Scenario.eq(scenario)]
        receipt = scenario_arrivals.groupby(WEEK_KEY).External_Receipts_Qty.sum().to_dict()
        share = float(group.Lost_Sales_Pct.iloc[0]) / 100.0 if "Lost_Sales_Pct" in group else (1.0 if group.Backlog_Policy.iloc[0] == "LOST_SALES" else 0.0)
        previous = dict(opening)
        for _, row in group.sort_values(["Order_Date", "Plant_ID", "Allocation_Order"]).iterrows():
            item = (row.Plant_ID, row["Product Card Id"])
            inventory, backlog, origin = previous[item]
            arrived = float(receipt.get((row.Plant_ID, row["Product Card Id"], row.Order_Date), 0.0))
            demand = float(row.Scenario_Qualified_Demand)
            required = max(backlog + demand - inventory - arrived, 0.0)
            produced = float(row.Internal_Production_Qty)
            check("LM-OPENING", close(row.Beginning_Inventory, inventory) and close(row.Beginning_Backlog, backlog), "opening state continuity", 1)
            check("LM-REQUIREMENT", close(row.Required_Production_Qty, required), "unchanged required-quantity definition", 1)
            check("LM-BOUND", -1e-9 <= produced <= required + 1e-6, "production within requirement", 1)
            supply = inventory + arrived + produced
            fback = min(backlog, supply)
            fopen = min(origin, fback)
            fcur = min(demand, supply - fback)
            outstanding = backlog - fback + demand - fcur
            lost = outstanding * share
            end_backlog = outstanding - lost
            end_origin = (origin - fopen) * (1 - share)
            end_stock = supply - fback - fcur
            check("LM-CONSERVATION", close(row.Ending_Inventory, end_stock) and close(row.Ending_Backlog, end_backlog)
                  and close(row.Lost_Sales_Qty, lost) and close(row.Ending_Opening_Backlog, end_origin), "stock, obligation and lost-sales balances", 1)
            previous[item] = (end_stock, end_backlog, end_origin)
            split_total = 0.0
            for part in filter(None, str(row.Production_By_Line if isinstance(row.Production_By_Line, str) else "").split(";")):
                line, quantity = part.split(":")
                check("LM-ELIGIBLE", (line, row["Product Card Id"]) in rate, "production only on eligible lines", 1)
                split_total += float(quantity)
                k = (scenario, line, row.Order_Date)
                line_production[k] = line_production.get(k, 0.0) + float(quantity) / rate[(line, row["Product Card Id"])]
            check("LM-SPLIT", close(split_total, produced, 1e-3), "line split adds up to production", 1)
            for material, per_unit in usage.get(row["Product Card Id"], []):
                k = (scenario, row.Plant_ID, material, row.Order_Date)
                material_use[k] = material_use.get(k, 0.0) + produced * per_unit
            unmet = float(row.Unmet_Production_Qty)
            check("LM-UNMET", close(unmet, required - produced), "unmet = required - produced", 1)
            reason = row.Binding_Constraint if isinstance(row.Binding_Constraint, str) else ""
            check("LM-REASON", (reason in REASONS) if unmet > 1e-6 else reason == "", "every shortfall has exactly one binding reason", 1)
    for row in lines.itertuples(index=False):
        used = row.Production_Hours + row.Changeover_Hours
        check("LM-WEEK-HOURS", row.Available_Hours <= MAX_WEEK_HOURS + 1e-6, "line hours within one week (168 h)", 1)
        check("LM-LINE-HOURS", used <= row.Available_Hours + 1e-6 and close(row.Idle_Hours, max(row.Available_Hours - used, 0.0)), "line hours within availability", 1)
        check("LM-LINE-PRODUCTION", close(row.Production_Hours, line_production.get((row.Scenario, row.Line_ID, row.Order_Date), 0.0), 1e-3),
              "line production hours match product splits", 1)
    line_sum = lines.groupby(["Scenario", "Plant_ID", "Order_Date"])[["Available_Hours", "Production_Hours", "Changeover_Hours"]].sum()
    for row in pools.itertuples(index=False):
        total = line_sum.loc[(row.Scenario, row.Plant_ID, row.Order_Date)]
        check("LM-POOL", close(row.Available_Workload_Capacity, total.Available_Hours) and close(row.Allocated_Workload, total.Production_Hours + total.Changeover_Hours),
              "plant pool equals the sum of its lines", 1)
    if data.materials is not None:
        materials = weekly_dates(result["materials"])
        planned = result["planned_pos"]
        master = data.materials.set_index("Material_ID")
        stock = {(p, m): float(o) for p, m, o in zip(data.material_stock.Plant_ID, data.material_stock.Material_ID, data.material_stock.On_Hand)}
        weeks = pd.DatetimeIndex(sorted(source.Order_Date.unique()))
        open_in: dict[tuple, float] = {}
        for scenario in sorted(source.Scenario.unique()):
            scenario_pos = apply_po_arrivals(data.open_pos, (countermeasures or {}).get(scenario), weeks)
            if scenario_pos is not None:
                for p, m, w, q in zip(scenario_pos.Plant_ID, scenario_pos.Material_ID, weekly_dates(scenario_pos).Order_Date, scenario_pos.PO_Qty):
                    open_in[(scenario, p, m, w)] = open_in.get((scenario, p, m, w), 0.0) + float(q)
        planned_in: dict[tuple, float] = {}
        for r in planned.itertuples(index=False):
            planned_in[(r.Scenario, r.Plant_ID, r.Material_ID, pd.Timestamp(r.Arrival_Week))] = planned_in.get((r.Scenario, r.Plant_ID, r.Material_ID, pd.Timestamp(r.Arrival_Week)), 0.0) + float(r.Planned_PO_Qty)
            lead = int(master.loc[r.Material_ID, "Lead_Time_Weeks"])
            check("LM-PO-RULES", r.Planned_PO_Qty >= float(master.loc[r.Material_ID, "MOQ"]) - 1e-9 and r.Planned_PO_Qty >= r.Net_Requirement_Qty - 1e-9
                  and pd.Timestamp(r.Arrival_Week) - pd.Timestamp(r.Release_Week) == pd.Timedelta(weeks=lead)
                  and pd.Timestamp(r.Release_Week) >= source.Order_Date.min(), "planned PO respects MOQ, need, lead time and horizon start", 1)
            lot = float(master.loc[r.Material_ID, "Lot_Size"])
            if lot > 0:
                check("LM-PO-RULES", close(r.Planned_PO_Qty / lot, round(r.Planned_PO_Qty / lot)), "planned PO is a whole number of lots", 1)
        for scenario, group in materials.groupby("Scenario", sort=True):
            balance = dict(stock)
            for row in group.sort_values("Order_Date").itertuples(index=False):
                k = (row.Plant_ID, row.Material_ID)
                expected_open = open_in.get((scenario, row.Plant_ID, row.Material_ID, row.Order_Date), 0.0)
                expected_planned = planned_in.get((scenario, row.Plant_ID, row.Material_ID, row.Order_Date), 0.0)
                consumed = material_use.get((scenario, row.Plant_ID, row.Material_ID, row.Order_Date), 0.0)
                check("LM-MATERIAL-BALANCE", close(row.Beginning_Stock, balance[k]) and close(row.Open_PO_Receipts, expected_open)
                      and close(row.Planned_PO_Receipts, expected_planned) and close(row.Consumed_Qty, consumed, 1e-3)
                      and consumed <= row.Available_Qty + 1e-6 and close(row.Ending_Stock, row.Available_Qty - consumed, 1e-3),
                      "material stock conservation and BOM consumption", 1)
                balance[k] = float(row.Ending_Stock)
    return pd.DataFrame(report).groupby(["Check_ID", "Message"], as_index=False, sort=True).agg(Passed=("Passed", "all"), Rows_Checked=("Rows_Checked", "sum"))
