"""Line-, changeover- and material-constrained sequential planning (no file I/O).

Enterprise realism phase, docs/enterprise_realism/SCOPE.md (WP-C, WP-D, WP-E).
Used only when the input carries production-line data; without it the
legacy single-pool engine (src/sequential_planner.py) runs unchanged.

Business rules (Owner decisions 2026-12-14):
* Products are planned per Scenario x Plant x Week in the unchanged priority
  order: Planning_Priority ASC (1 is the highest), required quantity DESC, product id ASC.
* Required quantity is unchanged: max(backlog + demand - inventory - receipts, 0).
* Capacity is hours per line. A product tries its eligible lines in
  preference order (1 = primary). Before producing on a line it pays the
  changeover from the product last run on that line (carried across weeks;
  the first product of the horizon needs none). If the remaining hours do not
  exceed the changeover, the product is not placed on that line this week.
* Allocated = min(required, line hours after changeover x run rate,
  material-feasible quantity). Materials are consumed per plant in the same
  priority order; usage per unit = Qty_Per_Unit x (1 + Scrap_Pct/100).
* Planned purchase orders come from an unconstrained MRP: they keep projected
  material stock at or above safety stock for weeks reachable within the
  supplier lead time, rounded up to MOQ and lot size, and are assumed to
  arrive on time. Needs inside the lead time are reported as past-due
  releases and are not created. Safety stock is a replenishment target, not a
  reservation: production may consume it.
* Every product-week whose production falls short of its requirement gets a
  Binding_Constraint: MATERIAL, CHANGEOVER, LINE_CAPACITY or
  DEMAND_EXCEEDS_AVAILABLE (residual).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import math

import pandas as pd

from src.countermeasures import Countermeasures, CountermeasureError, apply_po_arrivals, line_hours_with_extra
from src.inventory_engine import transition_inventory
from src.planning_inputs import ITEM_KEY, SHORTAGE_POLICIES, WEEK_KEY, WORKLOAD_ALLOCATION_POLICY, horizon, numeric, require_frame, weekly_dates

TOLERANCE = 1e-9
LINE_WORKLOAD_UNIT = "HOURS"
LINE_FACTOR_VERSION = "line-run-rate"


@dataclass
class LineMaterialInputs:
    """Validated line and material master data in engine identifiers.

    lines:            Plant_ID, Line_ID, Weekly_Hours (+ optional descriptive columns)
    line_calendar:    Line_ID, Order_Date, Available_Hours (optional overrides, e.g. maintenance)
    line_products:    Line_ID, Product Card Id, Run_Rate (units/hour), Preference (1 = primary)
    changeovers:      Line_ID, From_Product, To_Product, Changeover_Hours
    materials:        Material_ID, Supplier, Lead_Time_Weeks, MOQ, Lot_Size (+ optional Unit/Name)
    bom:              Product Card Id, Material_ID, Qty_Per_Unit, Scrap_Pct (percent)
    material_stock:   Plant_ID, Material_ID, On_Hand, Safety_Stock
    open_pos:         PO_ID, Plant_ID, Material_ID, Order_Date (arrival week), PO_Qty
    """

    lines: pd.DataFrame
    line_calendar: pd.DataFrame
    line_products: pd.DataFrame
    changeovers: pd.DataFrame
    materials: pd.DataFrame | None = None
    bom: pd.DataFrame | None = None
    material_stock: pd.DataFrame | None = None
    open_pos: pd.DataFrame | None = None

    @property
    def has_materials(self) -> bool:
        return self.materials is not None


def validate_line_material_inputs(data: LineMaterialInputs, items: set[tuple[str, str]], weeks: pd.DatetimeIndex) -> None:
    """Reject incomplete or contradictory line/material masters; never infer."""
    plants = {plant for plant, _ in items}
    plant_of = {product: plant for plant, product in items}
    require_frame(data.lines, ["Plant_ID", "Line_ID", "Weekly_Hours"], ["Line_ID"], "lines")
    numeric(data.lines, ["Weekly_Hours"])
    if set(data.lines.Plant_ID) - plants:
        raise ValueError("lines: line belongs to a plant outside the planning items")
    line_plant = dict(zip(data.lines.Line_ID, data.lines.Plant_ID))
    calendar = data.line_calendar
    require_frame(calendar, ["Line_ID", "Order_Date", "Available_Hours"], ["Line_ID", "Order_Date"], "line calendar")
    numeric(calendar, ["Available_Hours"])
    if set(calendar.Line_ID) - set(line_plant) or not set(calendar.Order_Date).issubset(set(weeks)):
        raise ValueError("line calendar references an unknown line or a week outside the horizon")
    eligibility = data.line_products
    require_frame(eligibility, ["Line_ID", "Product Card Id", "Run_Rate", "Preference"], ["Line_ID", "Product Card Id"], "line products")
    numeric(eligibility, ["Run_Rate"], positive=True)
    numeric(eligibility, ["Preference"], positive=True)
    if set(eligibility.Line_ID) - set(line_plant):
        raise ValueError("line products: unknown line")
    for line, product in zip(eligibility.Line_ID, eligibility["Product Card Id"]):
        if product not in plant_of:
            raise ValueError(f"line products: product {product} is not a planning item")
        if line_plant[line] != plant_of[product]:
            raise ValueError(f"line products: product {product} assigned to line {line} in another plant")
    if eligibility.duplicated(["Product Card Id", "Preference"]).any():
        raise ValueError("line products: each product needs distinct line preferences")
    missing = set(plant_of) - set(eligibility["Product Card Id"])
    if missing:
        raise ValueError(f"line products: products without any eligible line {sorted(missing)}")
    changeovers = data.changeovers
    require_frame(changeovers, ["Line_ID", "From_Product", "To_Product", "Changeover_Hours"], ["Line_ID", "From_Product", "To_Product"], "changeovers")
    numeric(changeovers, ["Changeover_Hours"])
    defined = set(changeovers[["Line_ID", "From_Product", "To_Product"]].itertuples(index=False, name=None))
    for line, group in eligibility.groupby("Line_ID"):
        products = sorted(group["Product Card Id"])
        for a in products:
            for b in products:
                if a != b and (line, a, b) not in defined:
                    raise ValueError(f"changeovers: line {line} needs explicit hours from {a} to {b}")
    eligible_pairs = set(eligibility[["Line_ID", "Product Card Id"]].itertuples(index=False, name=None))
    for line, a, b in defined:
        if (line, a) not in eligible_pairs or (line, b) not in eligible_pairs:
            raise ValueError(f"changeovers: line {line} lists a product that is not eligible on it")
    if not data.has_materials:
        if data.bom is not None or data.material_stock is not None or data.open_pos is not None:
            raise ValueError("material data needs the materials master")
        return
    if data.bom is None or data.material_stock is None:
        raise ValueError("materials need a BOM and plant material stock")
    require_frame(data.materials, ["Material_ID", "Supplier", "Lead_Time_Weeks", "MOQ", "Lot_Size"], ["Material_ID"], "materials")
    numeric(data.materials, ["Lead_Time_Weeks", "MOQ", "Lot_Size"])
    if (data.materials.Lead_Time_Weeks % 1).ne(0).any():
        raise ValueError("materials: Lead_Time_Weeks must be whole weeks")
    require_frame(data.bom, ["Product Card Id", "Material_ID", "Qty_Per_Unit", "Scrap_Pct"], ["Product Card Id", "Material_ID"], "bom")
    numeric(data.bom, ["Qty_Per_Unit"], positive=True)
    numeric(data.bom, ["Scrap_Pct"])
    if data.bom.Scrap_Pct.ge(100).any():
        raise ValueError("bom: Scrap_Pct must be below 100")
    if set(data.bom.Material_ID) - set(data.materials.Material_ID):
        raise ValueError("bom: unknown material")
    if set(data.bom["Product Card Id"]) - set(plant_of):
        raise ValueError("bom: product is not a planning item")
    stock = data.material_stock
    require_frame(stock, ["Plant_ID", "Material_ID", "On_Hand", "Safety_Stock"], ["Plant_ID", "Material_ID"], "material stock")
    numeric(stock, ["On_Hand", "Safety_Stock"])
    needed = {(plant_of[p], m) for p, m in data.bom[["Product Card Id", "Material_ID"]].itertuples(index=False, name=None)}
    supplied = set(stock[["Plant_ID", "Material_ID"]].itertuples(index=False, name=None))
    if needed - supplied:
        raise ValueError(f"material stock: missing plant/material rows {sorted(needed - supplied)[:5]}")
    if supplied - needed:
        raise ValueError("material stock: plant/material rows not used by any BOM in that plant")
    if data.open_pos is not None:
        require_frame(data.open_pos, ["PO_ID", "Plant_ID", "Material_ID", "Order_Date", "PO_Qty"], ["PO_ID"], "open purchase orders")
        numeric(data.open_pos, ["PO_Qty"])
        keys = set(data.open_pos[["Plant_ID", "Material_ID"]].itertuples(index=False, name=None))
        if keys - supplied:
            raise ValueError("open purchase orders: plant/material without a stock record")
        if not set(data.open_pos.Order_Date).issubset(set(weeks)):
            raise ValueError("open purchase orders: arrival week outside the horizon")


def derived_workload_factors(data: LineMaterialInputs) -> pd.DataFrame:
    """Hours per unit on each product's primary line, for downstream KPI views."""
    primary = data.line_products.sort_values(["Product Card Id", "Preference"]).drop_duplicates("Product Card Id")
    return pd.DataFrame({
        "Product Card Id": primary["Product Card Id"].to_numpy(),
        "Workload_Factor": (1.0 / primary.Run_Rate.astype(float)).to_numpy(),
        "Workload_Unit": LINE_WORKLOAD_UNIT,
        "Factor_Version": LINE_FACTOR_VERSION,
        "Provenance_Type": "DERIVED_FROM_LINE_RUN_RATE",
    })


def line_hours_calendar(data: LineMaterialInputs, weeks: pd.DatetimeIndex) -> pd.DataFrame:
    """Baseline available hours per line-week (calendar overrides win)."""
    rows = data.lines[["Plant_ID", "Line_ID", "Weekly_Hours"]].merge(pd.DataFrame({"Order_Date": weeks}), how="cross")
    rows = rows.merge(data.line_calendar[["Line_ID", "Order_Date", "Available_Hours"]], on=["Line_ID", "Order_Date"], how="left")
    rows["Baseline_Hours"] = rows.Available_Hours.fillna(rows.Weekly_Hours).astype(float)
    return rows[["Plant_ID", "Line_ID", "Order_Date", "Baseline_Hours"]]


def plant_capacity_from_lines(data: LineMaterialInputs, weeks: pd.DatetimeIndex, version: str) -> pd.DataFrame:
    """Plant-week hour pools (sum of lines) in the legacy capacity-calendar shape."""
    hours = line_hours_calendar(data, weeks).groupby(["Plant_ID", "Order_Date"], as_index=False).Baseline_Hours.sum()
    return hours.rename(columns={"Baseline_Hours": "Baseline_Workload_Capacity"}).assign(
        Workload_Unit=LINE_WORKLOAD_UNIT, Factor_Version=LINE_FACTOR_VERSION, Capacity_Version=version,
        Provenance_Type="DERIVED_FROM_LINES",
    )


def _bom_usage(data: LineMaterialInputs) -> dict[str, list[tuple[str, float]]]:
    """Material usage per finished unit including scrap, by product."""
    usage: dict[str, list[tuple[str, float]]] = {}
    if data.has_materials:
        for product, material, quantity, scrap in zip(data.bom["Product Card Id"], data.bom.Material_ID, data.bom.Qty_Per_Unit, data.bom.Scrap_Pct):
            usage.setdefault(product, []).append((material, float(quantity) * (1 + float(scrap) / 100.0)))
        for product in usage:
            usage[product].sort()
    return usage


def _round_order(quantity: float, moq: float, lot: float) -> float:
    quantity = max(quantity, moq)
    if lot > 0:
        quantity = math.ceil(quantity / lot - 1e-12) * lot
    return float(quantity)


def plan_material_requirements(
    scenario_demand: pd.DataFrame,
    initial_state: pd.DataFrame,
    receipts: pd.DataFrame,
    data: LineMaterialInputs,
    weeks: pd.DatetimeIndex,
    countermeasures: Mapping[str, Countermeasures] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Unconstrained time-phased MRP per scenario: (planned POs, past-due releases).

    Finished-good net requirement per week = max(0, demand + opening backlog
    (first week) - projected finished-good stock); it is exploded through the
    BOM with scrap and netted against plant material stock, open POs and
    earlier planned orders, targeting the safety stock.
    """
    columns = ["Scenario", "Plant_ID", "Material_ID", "Supplier", "Planned_PO_ID", "Release_Week", "Arrival_Week",
               "Net_Requirement_Qty", "Planned_PO_Qty", "Lead_Time_Weeks", "MOQ", "Lot_Size"]
    past_columns = ["Scenario", "Plant_ID", "Material_ID", "Supplier", "Need_Week", "Required_Release_Week", "Shortfall_Qty", "Lead_Time_Weeks"]
    if not data.has_materials:
        return pd.DataFrame(columns=columns), pd.DataFrame(columns=past_columns)
    week_index = {week: n for n, week in enumerate(weeks)}
    usage = _bom_usage(data)
    master = data.materials.set_index("Material_ID")
    stock = {(r.Plant_ID, r.Material_ID): (float(r.On_Hand), float(r.Safety_Stock)) for r in data.material_stock.itertuples(index=False)}
    opening = {(plant, product): (float(inventory), float(backlog)) for plant, product, inventory, backlog in zip(
        initial_state.Plant_ID, initial_state["Product Card Id"], initial_state.Beginning_Inventory, initial_state.Beginning_Backlog)}
    planned, past_due = [], []
    for scenario, group in scenario_demand.groupby("Scenario", sort=True):
        open_arrivals: dict[tuple, float] = {}
        scenario_pos = apply_po_arrivals(data.open_pos, (countermeasures or {}).get(scenario), weeks)
        if scenario_pos is not None:
            for r in scenario_pos.itertuples(index=False):
                key = (r.Plant_ID, r.Material_ID, week_index[r.Order_Date])
                open_arrivals[key] = open_arrivals.get(key, 0.0) + float(r.PO_Qty)
        deliveries = receipts if "Scenario" not in receipts else receipts[receipts.Scenario.eq(scenario)]
        arrival = deliveries.groupby(WEEK_KEY).External_Receipts_Qty.sum().to_dict()
        demand = group.set_index(WEEK_KEY).Scenario_Qualified_Demand.to_dict()
        gross: dict[tuple, float] = {}
        for (plant, product), (inventory, backlog) in sorted(opening.items()):
            projected = inventory - backlog
            for n, week in enumerate(weeks):
                projected += float(arrival.get((plant, product, week), 0.0)) - float(demand.get((plant, product, week), 0.0))
                need = max(-projected, 0.0)
                projected = max(projected, 0.0)  # production covers the need in this week
                for material, per_unit in usage.get(product, []):
                    gross[(plant, material, n)] = gross.get((plant, material, n), 0.0) + need * per_unit
        sequence = 0
        for (plant, material), (on_hand, safety) in sorted(stock.items()):
            info = master.loc[material]
            lead = int(info.Lead_Time_Weeks)
            projected = on_hand
            reported = 0.0  # gap already reported as past due and not yet covered
            for n, week in enumerate(weeks):
                projected += open_arrivals.get((plant, material, n), 0.0) - gross.get((plant, material, n), 0.0)
                if projected >= safety - TOLERANCE:
                    reported = 0.0
                    continue
                shortfall = safety - projected
                if n < lead:
                    # Cannot arrive in time: report only the newly added gap; it stays
                    # in the projection so the first orderable week catches it up.
                    new_gap = shortfall - reported
                    if new_gap > TOLERANCE:
                        past_due.append({"Scenario": scenario, "Plant_ID": plant, "Material_ID": material, "Supplier": info.Supplier,
                                         "Need_Week": week, "Required_Release_Week": weeks[0] - pd.Timedelta(weeks=lead - n),
                                         "Shortfall_Qty": new_gap, "Lead_Time_Weeks": lead})
                        reported = shortfall
                    continue
                quantity = _round_order(shortfall, float(info.MOQ), float(info.Lot_Size))
                sequence += 1
                planned.append({"Scenario": scenario, "Plant_ID": plant, "Material_ID": material, "Supplier": info.Supplier,
                                "Planned_PO_ID": f"PPO-{scenario}-{sequence:04d}", "Release_Week": weeks[n - lead], "Arrival_Week": week,
                                "Net_Requirement_Qty": shortfall, "Planned_PO_Qty": quantity, "Lead_Time_Weeks": lead,
                                "MOQ": float(info.MOQ), "Lot_Size": float(info.Lot_Size)})
                projected += quantity
                reported = 0.0
    return pd.DataFrame(planned, columns=columns), pd.DataFrame(past_due, columns=past_columns)


def simulate_line_material(
    demand: pd.DataFrame,
    capacity_pools: pd.DataFrame,
    initial_state: pd.DataFrame,
    receipts: pd.DataFrame,
    data: LineMaterialInputs,
    *,
    quantity_step: float,
    allocation_policy: str,
    countermeasures: Mapping[str, Countermeasures] | None = None,
) -> dict[str, pd.DataFrame]:
    """Run every scenario chronologically under line, changeover and material limits.

    capacity_pools are the scenario plant-week pools built from the line hours;
    each line's hours are scaled by its plant pool's scenario/baseline ratio, so
    the scenario capacity multiplier applies to every line of an affected plant.
    Returns states, pools (legacy shapes) and lines, materials, planned_pos, past_due_releases.
    """
    if allocation_policy != WORKLOAD_ALLOCATION_POLICY:
        raise ValueError("unapproved/unsupported cross-product allocation policy")
    if isinstance(quantity_step, bool) or not math.isfinite(quantity_step) or quantity_step < 0:
        raise ValueError("quantity_step must explicitly be zero (continuous) or a positive pack size")
    source = weekly_dates(demand)
    pools = weekly_dates(capacity_pools)
    require_frame(source, ["Scenario", "Backlog_Policy", "Scenario_Qualified_Demand", "Coverage_Status", "Planning_Priority"] + WEEK_KEY, ["Scenario"] + WEEK_KEY, "line demand")
    require_frame(pools, ["Scenario", "Plant_ID", "Order_Date", "Available_Workload_Capacity", "Baseline_Workload_Capacity"], ["Scenario", "Plant_ID", "Order_Date"], "line pools")
    require_frame(initial_state, ITEM_KEY + ["Beginning_Inventory", "Beginning_Backlog"], ITEM_KEY, "initial state")
    numeric(source, ["Scenario_Qualified_Demand", "Planning_Priority"])
    if not source.Coverage_Status.isin(["OBSERVED_ZERO", "OBSERVED_DEMAND"]).all():
        raise ValueError("UNKNOWN or OUT_OF_SCOPE demand cannot be simulated")
    if not source.Planning_Priority.isin([1, 2, 3]).all():
        raise ValueError("priority must be 1, 2 or 3")
    weeks = horizon(source.Order_Date.min(), source.Order_Date.max())
    items = set(initial_state[ITEM_KEY].itertuples(index=False, name=None))
    validate_line_material_inputs(data, items, weeks)
    scenarios = sorted(source.Scenario.unique())
    for scenario, group in source.groupby("Scenario"):
        if group.Backlog_Policy.nunique() != 1 or group.Backlog_Policy.iloc[0] not in SHORTAGE_POLICIES:
            raise ValueError("one explicit backlog policy required per scenario")
        if set(group[WEEK_KEY].itertuples(index=False, name=None)) != {(p, q, w) for p, q in items for w in weeks}:
            raise ValueError(f"{scenario}: every initialized item needs explicit full-horizon coverage")
    deliveries = weekly_dates(receipts)
    countermeasures = dict(countermeasures or {})
    for name, lever in countermeasures.items():
        if lever.plant_capacity:
            raise CountermeasureError(f"{name}: Extra_Plant_Capacity applies to single-pool plans; use Extra_Line_Hours with lines")
        if lever.po_arrivals and not data.has_materials:
            raise CountermeasureError(f"{name}: PO_Arrival_Changes need material data")
        unknown = {(line, week) for line, week in lever.line_hours if line not in set(data.lines.Line_ID) or week not in weeks}
        if unknown:
            line, week = sorted(unknown)[0]
            raise CountermeasureError(f"Extra_Line_Hours: line-week {line} {week.date()} is not in the plan")
    planned_pos, past_due = plan_material_requirements(source, initial_state, deliveries, data, weeks, countermeasures)

    week_index = {week: n for n, week in enumerate(weeks)}
    rate = {(line, product): float(value) for line, product, value in zip(
        data.line_products.Line_ID, data.line_products["Product Card Id"], data.line_products.Run_Rate)}
    lines_for = {product: list(g.sort_values("Preference").Line_ID)
                 for product, g in data.line_products.groupby("Product Card Id")}
    primary_factor = {product: 1.0 / rate[(lines[0], product)] for product, lines in lines_for.items()}
    changeover = {(r.Line_ID, r.From_Product, r.To_Product): float(r.Changeover_Hours) for r in data.changeovers.itertuples(index=False)}
    line_rows = line_hours_calendar(data, weeks)
    base_hours = {(r.Line_ID, r.Order_Date): float(r.Baseline_Hours) for r in line_rows.itertuples(index=False)}
    plant_lines = {plant: sorted(g.Line_ID) for plant, g in data.lines.groupby("Plant_ID")}
    usage = _bom_usage(data)
    material_ids: set[tuple[str, str]] = set()
    if data.has_materials:
        material_ids = set(data.material_stock[["Plant_ID", "Material_ID"]].itertuples(index=False, name=None))

    state_rows, pool_rows, line_out, material_out = [], [], [], []
    for scenario in scenarios:
        scenario_source = source[source.Scenario.eq(scenario)]
        scenario_pools = pools[pools.Scenario.eq(scenario)].set_index(["Plant_ID", "Order_Date"])
        scenario_receipts = deliveries if "Scenario" not in deliveries else deliveries[deliveries.Scenario.eq(scenario)]
        arrival = scenario_receipts.groupby(WEEK_KEY).External_Receipts_Qty.sum().to_dict()
        state = {(plant, product): (float(inventory), float(backlog), float(backlog)) for plant, product, inventory, backlog in zip(
            initial_state.Plant_ID, initial_state["Product Card Id"], initial_state.Beginning_Inventory, initial_state.Beginning_Backlog)}
        last_product: dict[str, str | None] = {line: None for line in data.lines.Line_ID}
        material_stock = {}
        safety = {}
        open_in: dict[tuple, float] = {}
        planned_in: dict[tuple, float] = {}
        if data.has_materials:
            material_stock = {(r.Plant_ID, r.Material_ID): float(r.On_Hand) for r in data.material_stock.itertuples(index=False)}
            safety = {(r.Plant_ID, r.Material_ID): float(r.Safety_Stock) for r in data.material_stock.itertuples(index=False)}
            scenario_pos = apply_po_arrivals(data.open_pos, countermeasures.get(scenario), weeks)
            if scenario_pos is not None:
                for r in scenario_pos.itertuples(index=False):
                    key = (r.Plant_ID, r.Material_ID, r.Order_Date)
                    open_in[key] = open_in.get(key, 0.0) + float(r.PO_Qty)
            for r in planned_pos[planned_pos.Scenario.eq(scenario)].itertuples(index=False):
                key = (r.Plant_ID, r.Material_ID, r.Arrival_Week)
                planned_in[key] = planned_in.get(key, 0.0) + float(r.Planned_PO_Qty)
        for week in weeks:
            for plant in sorted(plant_lines):
                group = scenario_source[(scenario_source.Order_Date == week) & (scenario_source.Plant_ID == plant)].copy()
                if group.empty:
                    continue
                pool = scenario_pools.loc[(plant, week)]
                ratio = 0.0 if float(pool.Baseline_Workload_Capacity) <= 0 else float(pool.Available_Workload_Capacity) / float(pool.Baseline_Workload_Capacity)
                extra_hours = countermeasures[scenario].line_hours if scenario in countermeasures else {}
                available = {line: line_hours_with_extra(base_hours[(line, week)] * ratio, extra_hours.get((line, week), 0.0), line, week)
                             for line in plant_lines[plant]}
                remaining = dict(available)
                production_hours = {line: 0.0 for line in plant_lines[plant]}
                changeover_hours = {line: 0.0 for line in plant_lines[plant]}
                changeover_count = {line: 0 for line in plant_lines[plant]}
                constrained = {line: False for line in plant_lines[plant]}
                runs: dict[str, list[str]] = {line: [] for line in plant_lines[plant]}
                # Material available this week (per plant stock + arrivals).
                plant_materials = sorted(m for p, m in material_ids if p == plant)
                begin_material = {m: material_stock[(plant, m)] for m in plant_materials}
                open_receipt = {m: open_in.get((plant, m, week), 0.0) for m in plant_materials}
                planned_receipt = {m: planned_in.get((plant, m, week), 0.0) for m in plant_materials}
                material_available = {m: begin_material[m] + open_receipt[m] + planned_receipt[m] for m in plant_materials}
                material_requirement = {m: 0.0 for m in plant_materials}
                material_consumed = {m: 0.0 for m in plant_materials}
                openings = [state[(plant, product)] for product in group["Product Card Id"]]
                group["Beginning_Inventory"] = [s[0] for s in openings]
                group["Beginning_Backlog"] = [s[1] for s in openings]
                group["Beginning_Opening_Backlog"] = [s[2] for s in openings]
                group["External_Receipts_Qty"] = [float(arrival.get((plant, product, week), 0.0)) for product in group["Product Card Id"]]
                group["Required_Production_Qty"] = (group.Beginning_Backlog + group.Scenario_Qualified_Demand
                                                    - group.Beginning_Inventory - group.External_Receipts_Qty).clip(lower=0)
                group = group.sort_values(["Planning_Priority", "Required_Production_Qty", "Product Card Id"],
                                          ascending=[True, False, True], kind="mergesort").reset_index(drop=True)
                for order in range(1, len(group) + 1):
                    product = group.at[order - 1, "Product Card Id"]
                    required = float(group.at[order - 1, "Required_Production_Qty"])
                    for material, per_unit in usage.get(product, []):
                        material_requirement[material] += required * per_unit
                    material_limit = math.inf
                    limiting_material = ""
                    for material, per_unit in usage.get(product, []):
                        feasible = max(material_available[material] - material_consumed[material], 0.0) / per_unit
                        if feasible < material_limit - TOLERANCE:
                            material_limit, limiting_material = feasible, material
                    target = min(required, material_limit)
                    produced = 0.0
                    used_hours = 0.0
                    product_changeover = 0.0
                    split = []
                    blocked_by_changeover = False
                    capacity_limited = False
                    for line in lines_for[product]:
                        need = target - produced
                        if need <= TOLERANCE:
                            break
                        hours_left = remaining[line]
                        previous = last_product[line]
                        setup = 0.0 if previous is None or previous == product else changeover[(line, previous, product)]
                        if hours_left <= setup + TOLERANCE:
                            if hours_left > TOLERANCE:
                                blocked_by_changeover = True
                            constrained[line] = True
                            continue
                        quantity = min(need, (hours_left - setup) * rate[(line, product)])
                        if quantity_step:
                            quantity = math.floor(math.nextafter(quantity / quantity_step, math.inf)) * quantity_step
                        if quantity <= TOLERANCE:
                            constrained[line] = True
                            continue
                        if quantity < need - TOLERANCE:
                            constrained[line] = True
                            capacity_limited = True
                        hours = quantity / rate[(line, product)]
                        remaining[line] = max(hours_left - setup - hours, 0.0)
                        production_hours[line] += hours
                        changeover_hours[line] += setup
                        if setup > 0:
                            changeover_count[line] += 1
                        if previous != product:
                            runs[line].append(product)
                        last_product[line] = product
                        produced += quantity
                        used_hours += hours + setup
                        product_changeover += setup
                        split.append(f"{line}:{quantity:.4f}")
                    if produced < target - TOLERANCE and not capacity_limited and not blocked_by_changeover:
                        capacity_limited = True  # every eligible line was already full
                    for material, per_unit in usage.get(product, []):
                        material_consumed[material] += produced * per_unit
                    unmet = max(required - produced, 0.0)
                    unmet_material = max(required - min(required, material_limit), 0.0)
                    unmet_line = max(unmet - unmet_material, 0.0)
                    if unmet <= TOLERANCE:
                        reason, detail = "", ""
                    elif unmet_material > TOLERANCE and unmet_material >= unmet_line:
                        reason, detail = "MATERIAL", limiting_material
                    elif blocked_by_changeover:
                        reason, detail = "CHANGEOVER", lines_for[product][0]
                    elif capacity_limited:
                        reason, detail = "LINE_CAPACITY", lines_for[product][0]
                    else:
                        reason, detail = "DEMAND_EXCEEDS_AVAILABLE", ""
                    group.at[order - 1, "Internal_Production_Qty"] = produced
                    group.at[order - 1, "Allocated_Workload"] = used_hours
                    group.at[order - 1, "Changeover_Hours"] = product_changeover
                    group.at[order - 1, "Remaining_Workload_After_Row"] = sum(remaining.values())
                    group.at[order - 1, "Material_Feasible_Qty"] = material_limit if math.isfinite(material_limit) else required
                    group.at[order - 1, "Unmet_Production_Qty"] = unmet
                    group.at[order - 1, "Unmet_Material_Qty"] = unmet_material if unmet > TOLERANCE else 0.0
                    group.at[order - 1, "Unmet_Line_Qty"] = unmet_line if unmet > TOLERANCE else 0.0
                    group.at[order - 1, "Unmet_Workload"] = (unmet_line if unmet > TOLERANCE else 0.0) * primary_factor[product]
                    group.at[order - 1, "Binding_Constraint"] = reason
                    group.at[order - 1, "Binding_Detail"] = detail
                    group.at[order - 1, "Production_By_Line"] = ";".join(split)
                    group.at[order - 1, "Primary_Line"] = lines_for[product][0]
                    group.at[order - 1, "Allocation_Order"] = order
                for index in range(len(group)):
                    row = group.iloc[index]
                    values = transition_inventory(
                        beginning_inventory=float(row.Beginning_Inventory), beginning_backlog=float(row.Beginning_Backlog),
                        opening_origin_backlog=float(row.Beginning_Opening_Backlog), current_demand=float(row.Scenario_Qualified_Demand),
                        external_receipts=float(row.External_Receipts_Qty), internal_production=float(row.Internal_Production_Qty),
                        backlog_policy=row.Backlog_Policy,
                        lost_sales_pct=float(row.Lost_Sales_Pct) if "Lost_Sales_Pct" in row else None,
                    )
                    record = row.to_dict()
                    record.update(values)
                    record["Workload_Factor"] = primary_factor[row["Product Card Id"]]
                    record["Workload_Unit"] = LINE_WORKLOAD_UNIT
                    record["Factor_Version"] = LINE_FACTOR_VERSION
                    record["Allocation_Policy"] = allocation_policy
                    record["Quantity_Step"] = quantity_step
                    record["Allocation_Order"] = int(row.Allocation_Order)
                    state_rows.append(record)
                    state[(plant, row["Product Card Id"])] = (values["Ending_Inventory"], values["Ending_Backlog"], values["Ending_Opening_Backlog"])
                for material in plant_materials:
                    ending = material_available[material] - material_consumed[material]
                    if ending < -1e-7:
                        raise ValueError("material consumption exceeded availability")
                    ending = max(ending, 0.0)
                    material_stock[(plant, material)] = ending
                    material_out.append({
                        "Scenario": scenario, "Plant_ID": plant, "Material_ID": material, "Order_Date": week,
                        "Beginning_Stock": begin_material[material], "Open_PO_Receipts": open_receipt[material],
                        "Planned_PO_Receipts": planned_receipt[material], "Available_Qty": material_available[material],
                        "Requirement_Qty": material_requirement[material], "Consumed_Qty": material_consumed[material],
                        "Ending_Stock": ending, "Safety_Stock": safety[(plant, material)],
                        "Shortage_Qty": max(material_requirement[material] - material_available[material], 0.0),
                        "Below_Safety_Stock": ending < safety[(plant, material)] - TOLERANCE,
                    })
                capacity_unmet = float(group.Unmet_Workload.sum())
                for line in plant_lines[plant]:
                    line_out.append({
                        "Scenario": scenario, "Plant_ID": plant, "Line_ID": line, "Order_Date": week,
                        "Available_Hours": available[line], "Production_Hours": production_hours[line],
                        "Changeover_Hours": changeover_hours[line], "Changeovers": changeover_count[line],
                        "Idle_Hours": max(available[line] - production_hours[line] - changeover_hours[line], 0.0),
                        "Products_Run": ";".join(runs[line]), "Line_Constrained": constrained[line],
                    })
                record = pool.to_dict()
                record.update({"Scenario": scenario, "Plant_ID": plant, "Order_Date": week})
                total = sum(available.values())
                used = sum(production_hours.values()) + sum(changeover_hours.values())
                if used > total + 1e-7:
                    raise ValueError("line hours exceeded beyond numeric tolerance")
                record["Available_Workload_Capacity"] = total
                record["Allocated_Workload"] = used
                record["Remaining_Workload_Capacity"] = max(total - used, 0.0)
                record["Unmet_Workload"] = capacity_unmet
                record["Workload_Shortage"] = capacity_unmet > TOLERANCE
                record["Changeover_Hours"] = sum(changeover_hours.values())
                pool_rows.append(record)
    states = pd.DataFrame(state_rows).sort_values(["Scenario", "Order_Date", "Plant_ID", "Allocation_Order"]).reset_index(drop=True)
    states["Allocation_Order"] = states.Allocation_Order.astype(int)
    return {
        "states": states,
        "pools": pd.DataFrame(pool_rows).sort_values(["Scenario", "Order_Date", "Plant_ID"]).reset_index(drop=True),
        "lines": pd.DataFrame(line_out).sort_values(["Scenario", "Order_Date", "Plant_ID", "Line_ID"]).reset_index(drop=True),
        "materials": pd.DataFrame(material_out, columns=["Scenario", "Plant_ID", "Material_ID", "Order_Date", "Beginning_Stock", "Open_PO_Receipts",
                                                         "Planned_PO_Receipts", "Available_Qty", "Requirement_Qty", "Consumed_Qty", "Ending_Stock",
                                                         "Safety_Stock", "Shortage_Qty", "Below_Safety_Stock"]),
        "planned_pos": planned_pos,
        "past_due_releases": past_due,
    }
