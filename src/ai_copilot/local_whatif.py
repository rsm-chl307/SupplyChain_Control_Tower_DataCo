"""Bounded, in-memory synthetic what-if using the approved sequential Planning Engine.

A plan with production lines uses the line and material engine, like the published Run (Owner 2026-12-30). Until then
it used the single-pool engine, and the what-if contradicted the page."""
from __future__ import annotations

from io import BytesIO
import hashlib
import json
import math

import pandas as pd

from src.ai_brief.builder import identifier_aliases
from src.ai_brief.contract import canonical_bytes
from src.ai_copilot.local_tool_contracts import (
    LocalToolRejected, WHATIF_CAPACITY_BOUNDS, WHATIF_DEMAND_BOUNDS,
)
from src.kpi_engine import calculate_sequential_kpis
from src.line_material_planner import LineMaterialInputs, simulate_line_material
from src.line_material_validator import validate_line_material_results
from src.planning_risk import plant_bottleneck_summary, plant_week_extremes, product_stock_timeline
from src.scenario_generator import generate_sequential_scenarios
from src.sequential_planner import simulate_sequential
from src.sequential_validator import validate_sequential_results
from src.synthetic_context import LINE_INPUT_ARTIFACTS, SyntheticContext, SyntheticHarness


def simulate_local_whatif(harness: SyntheticHarness, context: SyntheticContext,
                          arguments: dict, *, context_id: str, planning_run_id: str,
                          profile: str = "compact") -> dict:
    """Return verified scenario KPIs without modifying a published Run or its inputs.

    Compact profile: Stage 6 bounds (plant P1, demand 1.0-1.2, capacity 0.8-1.0, synthetic data only).
    Copilot profile (Owner decision 2026-12-05): any plant of the plan as a PLT-n alias, demand 0.0-1.5,
    capacity 0.0-1.0, packaged demos and published user uploads.
    """
    copilot = profile == "copilot"
    demand_bounds, capacity_bounds = ((WHATIF_DEMAND_BOUNDS, WHATIF_CAPACITY_BOUNDS) if copilot
                                      else ((1.0, 1.2), (0.8, 1.0)))
    if (type(harness) is not SyntheticHarness or type(context) is not SyntheticContext
            or type(arguments) is not dict or set(arguments) != {
                "plant_id", "demand_multiplier", "capacity_multiplier"}
            or type(arguments["plant_id"]) is not str
            or (not copilot and arguments["plant_id"] != "P1")
            or any(type(arguments[key]) not in (int, float) or not math.isfinite(arguments[key])
                   for key in ("demand_multiplier", "capacity_multiplier"))
            or not demand_bounds[0] <= arguments["demand_multiplier"] <= demand_bounds[1]
            or not capacity_bounds[0] <= arguments["capacity_multiplier"] <= capacity_bounds[1]):
        raise LocalToolRejected("SCENARIO_ARGUMENTS_INVALID")
    try:
        snapshot = dict(harness.snapshot(context))
        manifest = json.loads(snapshot["run_manifest"])
        config = manifest["Configuration"]
        if (manifest["Run_ID"] != context.run_id or context.scenario != "Baseline"
                or config["data_mode"] not in (("SYNTHETIC_DEMO", "USER_DATA") if copilot else ("SYNTHETIC_DEMO",))):
            raise LocalToolRejected("SCENARIO_SOURCE_INVALID")
        line_plan = manifest.get("Planning_Model") in ("LINES", "LINES_AND_MATERIALS")
        if line_plan and "line_input_lines" not in snapshot:  # A Run from before 2026-12-30: no right answer exists.
            raise LocalToolRejected("SCENARIO_SOURCE_INVALID")
        # The line engine compares identifiers with the line inputs, which are text.
        text_ids = {name: str for name in ("Plant_ID", "Product Card Id", "Line_ID", "Material_ID", "PO_ID",
                                           "From_Product", "To_Product")} if line_plan else None
        def table(name: str) -> pd.DataFrame:
            frame = pd.read_csv(BytesIO(snapshot[name]), dtype=text_ids, float_precision="round_trip")
            if name in {"demand_coverage", "scenario_snapshot", "capacity_pools", "external_receipts",
                        "line_input_line_calendar", "line_input_open_pos"}:
                frame["Order_Date"] = pd.to_datetime(frame["Order_Date"])
            return frame
        if copilot:
            raw_plants = {alias: raw for raw, alias in _aliases(table("initial_state"), profile).items()
                          if alias.startswith("PLT-")}
            if arguments["plant_id"] not in raw_plants:
                raise LocalToolRejected("SCENARIO_ARGUMENTS_INVALID")
            plant = raw_plants[arguments["plant_id"]]
        else:
            plant = arguments["plant_id"]
        demand = table("demand_coverage")
        published = table("scenario_snapshot")
        baseline_priority = published[published.Scenario.eq("Baseline")][
            ["Plant_ID", "Product Card Id", "Order_Date", "Planning_Priority"]]
        demand = demand.merge(baseline_priority,
            on=["Plant_ID", "Product Card Id", "Order_Date"], validate="one_to_one")
        pools = table("capacity_pools")
        baseline_pools = pools[pools.Scenario.eq("Baseline")][
            ["Plant_ID", "Order_Date", "Baseline_Workload_Capacity",
             "Workload_Unit", "Factor_Version"]]
        baseline = next(d for d in config["scenarios"] if d["Scenario"] == "Baseline")
        # Only the asked inputs differ from Baseline; the lost-sales setting stays the plan's own.
        definition = {**baseline, "Scenario": "Stage6_WhatIf",
                      "Demand_Multiplier": float(arguments["demand_multiplier"]),
                      "Capacity_Multiplier": float(arguments["capacity_multiplier"]),
                      "Disruption_Plants": [plant], "Disruption_Weeks": None}
        scenario_demand, scenario_pools = generate_sequential_scenarios(
            demand, baseline_pools, [baseline, definition])
        initial, receipts, factors = (table(name) for name in (
            "initial_state", "external_receipts", "workload_factors"))
        if line_plan:
            line_material = LineMaterialInputs(**{
                name.removeprefix("line_input_"): table(name) for name in LINE_INPUT_ARTIFACTS if name in snapshot})
            result = simulate_line_material(
                scenario_demand, scenario_pools, initial, receipts, line_material,
                quantity_step=config["quantity_step"], allocation_policy=config["allocation_policy"])
            states, pool_results = result["states"], result["pools"]
            validation = validate_line_material_results(result, scenario_demand, initial, receipts, line_material)
        else:
            states, pool_results = simulate_sequential(
                scenario_demand, scenario_pools, initial, receipts, factors,
                quantity_step=config["quantity_step"], allocation_policy=config["allocation_policy"])
            validation = validate_sequential_results(
                states, pool_results, scenario_demand, scenario_pools, initial, receipts, factors,
                quantity_step=config["quantity_step"])
        if not validation.Passed.all():
            raise LocalToolRejected("SCENARIO_VALIDATION_FAILED")
        kpis = calculate_sequential_kpis(states, pool_results)
        row = kpis[(kpis.Scenario == "Stage6_WhatIf") &
                   (kpis.Aggregation_Level == "Scenario")].iloc[0]
        base_row = kpis[(kpis.Scenario == "Baseline") &
                        (kpis.Aggregation_Level == "Scenario")].iloc[0]
        fields = ("Scenario_Qualified_Demand", "Demand_Fulfillment_Rate",
                  "Capacity_Utilization", "Ending_Backlog")
        values = {field: float(row[field]) for field in fields}
        records = [{"kind": "SIMULATED_SCENARIO_KPI", "source_ref": "s1", "values": values}]
        if copilot:
            values["Bottleneck_Plant_Weeks"] = int(row["Bottleneck_Plant_Weeks"])
            values["Ending_Inventory"] = float(row["Ending_Inventory"])  # Copilot evaluation V2, C14.1.
        records += _decision_records(row, base_row, fields, states, pool_results,
                                     table("initial_state"), profile)
        if copilot:
            records += _plant_impact_records(pool_results, table("initial_state"), profile)
            # The output schema allows 64 records; the earliest shortfalls are kept when there are more products.
            records += _product_shortfall_records(states, published, table("initial_state"), profile,
                                                  first=len(records) + 1)[:max(0, 64 - len(records))]
        if not all(math.isfinite(value) for record in records
                   for value in record["values"].values() if type(value) is float):
            raise LocalToolRejected("SCENARIO_RESULT_INVALID")
        source = {name: hashlib.sha256(snapshot[name]).hexdigest() for name in (
            "run_manifest", "demand_coverage", "scenario_snapshot", "capacity_pools", "initial_state",
            "external_receipts", "workload_factors", *LINE_INPUT_ARTIFACTS) if name in snapshot}
        result = {"tool_name": "simulate_synthetic_what_if", "run_id": planning_run_id,
                  "scenario_id": "Stage6_WhatIf", "context_id": context_id,
                  "section": "simulated_scenario", "data_status": "SIMULATED_NOT_PUBLISHED",
                  "simulation_inputs": arguments, "source_sha256": hashlib.sha256(canonical_bytes(source)).hexdigest(),
                  "records": records}
        return json.loads(canonical_bytes(result))
    except LocalToolRejected:
        raise
    except Exception:
        raise LocalToolRejected("SCENARIO_EXECUTION_ERROR") from None


# Stage 8 Phase 2 (P2-1, 2026-12-02): decision-support records. Every value is read
# from the same Planning Engine run as the simulated KPIs; the AI computes nothing.
DELTA_FIELDS = ("Demand_Fulfillment_Rate_Change", "Capacity_Utilization_Change",
                "Ending_Backlog_Change", "Lost_Sales_Qty_Change")


def _aliases(initial_state: pd.DataFrame, profile: str = "compact") -> dict[str, str]:
    """Same private identifier aliases as the Planning Brief builder for the Brief's record profile."""
    return identifier_aliases(initial_state, profile)


def _ratio(value) -> float | None:
    number = float(value)
    return number if math.isfinite(number) else None


def _plant_impact_records(pools: pd.DataFrame, initial_state: pd.DataFrame, profile: str) -> list[dict]:
    """Copilot (Owner decision 2026-12-10): one PLANT_IMPACT record per plant, what-if against Baseline.

    Values come from the engine's plant summary (planning_risk.plant_bottleneck_summary) of the same run, so a
    plant that becomes a new bottleneck in the what-if is visible. Plants are in plant-code order; s6, s7, ...
    """
    alias = _aliases(initial_state, profile)
    summary = plant_bottleneck_summary(pools).set_index(["Scenario", "Plant_ID"])
    plants = sorted({plant for _, plant in summary.index}, key=lambda raw: alias[str(raw)])
    dates = plant_week_extremes(pools).set_index(["Scenario", "Plant_ID"]).Bottleneck_Week_Dates
    records = []
    for number, plant in enumerate(plants, 6):
        what_if, base = summary.loc[("Stage6_WhatIf", plant)], summary.loc[("Baseline", plant)]
        values = {"Plant_ID": alias[str(plant)],
                  "Bottleneck_Weeks": int(what_if["Bottleneck_Weeks"]),
                  "Baseline_Bottleneck_Weeks": int(base["Bottleneck_Weeks"]),
                  "Bottleneck_Week_Dates": dates.loc[("Stage6_WhatIf", plant)],
                  "Unmet_Workload": float(what_if["Unmet_Workload"]),
                  "Baseline_Unmet_Workload": float(base["Unmet_Workload"]),
                  # Undefined (null) when the plant has no available capacity, e.g. capacity ×0.
                  "Capacity_Utilization": _ratio(what_if["Capacity_Utilization"]),
                  "Baseline_Capacity_Utilization": _ratio(base["Capacity_Utilization"])}
        records.append({"kind": "PLANT_IMPACT", "source_ref": f"s{number}", "values": values})
    return records


def _product_shortfall_records(states: pd.DataFrame, published: pd.DataFrame, initial_state: pd.DataFrame,
                               profile: str, *, first: int) -> list[dict]:
    """Copilot (Owner decision 2026-12-12, item B): one PRODUCT_SHORTFALL record per product that has demand not
    delivered in its week, in the what-if or in Baseline, read from the same engine run. One short
    PRODUCT_NO_SHORTFALL record per remaining product follows, so that "is product X affected" has an answer
    (Copilot evaluation V2, C06.3).

    Answers "which products run short first, and by how much": the what-if and Baseline totals, the first week
    with a shortfall and that week's amount, the number of weeks short, and the product's ending backlog.
    Records are in first-shortfall order (earliest first; products short only in Baseline last), then the
    larger what-if shortfall first, then product code. A week-by-week list is not included: it would exceed the
    tool result size cap. source_refs continue after the plant records.
    """
    alias = _aliases(initial_state, profile)
    names = (published.drop_duplicates("Product Card Id").set_index("Product Card Id")["Product Name"]
             .astype(str).to_dict())
    timeline = product_stock_timeline(states).set_index(["Scenario", "Product Card Id"])
    dated = states.assign(_date=pd.to_datetime(states["Order_Date"]))
    totals = dated.groupby(["Scenario", "Product Card Id"])["Current_Unfulfilled_Qty"].sum()
    last = dated[dated["_date"].eq(dated["_date"].max())]
    ending = last.groupby(["Scenario", "Product Card Id"])["Ending_Backlog"].sum()
    stock = last.groupby(["Scenario", "Product Card Id"])["Ending_Inventory"].sum()
    rows, fine = [], []
    for product in sorted({p for _, p in timeline.index}, key=lambda raw: alias[str(raw)]):
        what_if, base = timeline.loc[("Stage6_WhatIf", product)], timeline.loc[("Baseline", product)]
        short, base_short = (float(totals.get((scenario, product), 0.0)) for scenario in ("Stage6_WhatIf", "Baseline"))
        left = float(stock.get(("Stage6_WhatIf", product), 0.0))
        if short <= 1e-9 and base_short <= 1e-9:
            fine.append({"Product Card Id": alias[str(product)], "Product_Name": names.get(product, alias[str(product)]),
                         "Current_Demand_Unfulfilled_Qty": 0.0,
                         "Ending_Backlog": float(ending.get(("Stage6_WhatIf", product), 0.0)),
                         "Ending_Inventory": left})
            continue
        rows.append({"Product Card Id": alias[str(product)],
                     "Product_Name": names.get(product, alias[str(product)]),
                     "Current_Demand_Unfulfilled_Qty": short,
                     "Baseline_Current_Demand_Unfulfilled_Qty": base_short,
                     "First_Shortfall_Week": what_if["First_Shortfall_Week"],
                     "First_Shortfall_Qty": float(what_if["First_Shortfall_Qty"]),
                     "Baseline_First_Shortfall_Week": base["First_Shortfall_Week"],
                     "Shortfall_Weeks": int(what_if["Shortfall_Weeks"]),
                     "Baseline_Shortfall_Weeks": int(base["Shortfall_Weeks"]),
                     "Newly_Short": base_short <= 1e-9 < short,
                     "Ending_Inventory": left,
                     "Ending_Backlog": float(ending.get(("Stage6_WhatIf", product), 0.0)),
                     "Baseline_Ending_Backlog": float(ending.get(("Baseline", product), 0.0))})
    for values in rows + fine:  # Float noise such as 8.9e-16 left by the engine's subtraction is shown as 0.
        values.update({k: 0.0 for k, v in values.items() if type(v) is float and abs(v) < 1e-9})
    rows.sort(key=lambda v: (v["First_Shortfall_Week"] is None, v["First_Shortfall_Week"] or "",
                             -v["Current_Demand_Unfulfilled_Qty"], int(v["Product Card Id"][4:])))
    kinds = [("PRODUCT_SHORTFALL", v) for v in rows] + [("PRODUCT_NO_SHORTFALL", v) for v in fine]
    return [{"kind": kind, "source_ref": f"s{number}", "values": values}
            for number, (kind, values) in enumerate(kinds, first)]


def _decision_records(row, base_row, fields, states: pd.DataFrame, pools: pd.DataFrame,
                      initial_state: pd.DataFrame, profile: str = "compact") -> list[dict]:
    """Baseline KPIs, engine deltas, the binding plant-week and the most affected product."""
    alias = _aliases(initial_state, profile)
    # The record kind (BASELINE_KPI) identifies these as Baseline values. No "Scenario"
    # value is included: Run 3 showed the model then cited it as the fact's scenario_id
    # (Owner-approved fix, 2026-12-02).
    baseline = {field: float(base_row[field]) for field in fields}
    # *_Change columns are calculated by the KPI engine against Baseline.
    deltas = {field: float(row[field]) for field in DELTA_FIELDS}
    what_if = pools[pools.Scenario.eq("Stage6_WhatIf")].copy()
    what_if["_date"] = pd.to_datetime(what_if["Order_Date"])
    binding = what_if.sort_values(["Unmet_Workload", "_date", "Plant_ID"],
                                  ascending=[False, True, True], kind="mergesort").iloc[0]
    constraint = {
        "Plant_ID": alias[str(binding["Plant_ID"])],
        "Order_Date": binding["_date"].date().isoformat(),
        "Baseline_Workload_Capacity": float(binding["Baseline_Workload_Capacity"]),
        "Available_Workload_Capacity": float(binding["Available_Workload_Capacity"]),
        "Allocated_Workload": float(binding["Allocated_Workload"]),
        "Unmet_Workload": float(binding["Unmet_Workload"]),
        "Workload_Shortage": bool(binding["Workload_Shortage"]),
    }
    if profile == "copilot":
        # RP09.3 (2026-12-10): the scenario-wide count next to this record's Plant_ID was read as that plant's
        # count. In the Copilot profile it belongs to the scenario KPI records (s1 what-if, s2 Baseline); each
        # plant's own count is in its PLANT_IMPACT record.
        baseline["Bottleneck_Plant_Weeks"] = int(base_row["Bottleneck_Plant_Weeks"])
        baseline["Ending_Inventory"] = float(base_row["Ending_Inventory"])
    else:
        constraint["Bottleneck_Plant_Weeks"] = int(row["Bottleneck_Plant_Weeks"])
    dated = states.assign(_date=pd.to_datetime(states["Order_Date"]))
    last = dated[dated["_date"].eq(dated["_date"].max())]
    ending = (last.groupby(["Scenario", "Product Card Id"])["Ending_Backlog"].sum()
              .unstack("Scenario").fillna(0.0))
    impact = ending.assign(_change=ending["Stage6_WhatIf"] - ending["Baseline"],
                           _alias=[alias[str(p)] for p in ending.index])
    top = impact.sort_values(["_change", "_alias"], ascending=[False, True],
                             kind="mergesort").iloc[0]
    product = {
        "Product Card Id": top["_alias"],
        "Order_Date": dated["_date"].max().date().isoformat(),
        "Baseline_Ending_Backlog": float(top["Baseline"]),
        "WhatIf_Ending_Backlog": float(top["Stage6_WhatIf"]),
        "Ending_Backlog_Change": float(top["_change"]),
    }
    return [{"kind": "BASELINE_KPI", "source_ref": "s2", "values": baseline},
            {"kind": "KPI_DELTA", "source_ref": "s3", "values": deltas},
            {"kind": "PLANT_WEEK_CONSTRAINT", "source_ref": "s4", "values": constraint},
            {"kind": "PRODUCT_IMPACT", "source_ref": "s5", "values": product}]
