"""Bounded, in-memory synthetic what-if using the approved sequential Planning Engine."""
from __future__ import annotations

from io import BytesIO
import hashlib
import json
import math

import pandas as pd

from src.ai_brief.contract import canonical_bytes
from src.ai_copilot.local_tool_contracts import LocalToolRejected
from src.kpi_engine import calculate_sequential_kpis
from src.scenario_generator import generate_sequential_scenarios
from src.sequential_planner import simulate_sequential
from src.sequential_validator import validate_sequential_results
from src.synthetic_context import SyntheticContext, SyntheticHarness


def simulate_local_whatif(harness: SyntheticHarness, context: SyntheticContext,
                          arguments: dict, *, context_id: str, planning_run_id: str) -> dict:
    """Return verified scenario KPIs without modifying a published Run or its inputs."""
    if (type(harness) is not SyntheticHarness or type(context) is not SyntheticContext
            or type(arguments) is not dict or set(arguments) != {
                "plant_id", "demand_multiplier", "capacity_multiplier"}
            or arguments["plant_id"] != "P1"
            or any(type(arguments[key]) not in (int, float) or not math.isfinite(arguments[key])
                   for key in ("demand_multiplier", "capacity_multiplier"))
            or not 1 <= arguments["demand_multiplier"] <= 1.2
            or not 0.8 <= arguments["capacity_multiplier"] <= 1):
        raise LocalToolRejected("SCENARIO_ARGUMENTS_INVALID")
    try:
        snapshot = dict(harness.snapshot(context))
        manifest = json.loads(snapshot["run_manifest"])
        config = manifest["Configuration"]
        if (manifest["Run_ID"] != context.run_id or context.scenario != "Baseline"
                or config["data_mode"] != "SYNTHETIC_DEMO"):
            raise LocalToolRejected("SCENARIO_SOURCE_INVALID")
        def table(name: str) -> pd.DataFrame:
            return pd.read_csv(BytesIO(snapshot[name]), parse_dates=["Order_Date"] if name in {
                "demand_coverage", "scenario_snapshot", "capacity_pools", "external_receipts"} else None)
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
        definition = {"Scenario": "Stage6_WhatIf",
                      "Demand_Multiplier": float(arguments["demand_multiplier"]),
                      "Capacity_Multiplier": float(arguments["capacity_multiplier"]),
                      "Disruption_Plants": [arguments["plant_id"]],
                      "Disruption_Weeks": None, "Backlog_Policy": "CARRY_FORWARD"}
        baseline = next(d for d in config["scenarios"] if d["Scenario"] == "Baseline")
        scenario_demand, scenario_pools = generate_sequential_scenarios(
            demand, baseline_pools, [baseline, definition])
        initial, receipts, factors = (table(name) for name in (
            "initial_state", "external_receipts", "workload_factors"))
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
        records += _decision_records(row, base_row, fields, states, pool_results,
                                     table("initial_state"))
        if not all(math.isfinite(value) for record in records
                   for value in record["values"].values() if type(value) is float):
            raise LocalToolRejected("SCENARIO_RESULT_INVALID")
        source = {name: hashlib.sha256(snapshot[name]).hexdigest() for name in (
            "run_manifest", "demand_coverage", "scenario_snapshot", "capacity_pools", "initial_state",
            "external_receipts", "workload_factors")}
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


def _aliases(initial_state: pd.DataFrame) -> dict[str, str]:
    """Same private identifier aliases as the Planning Brief builder (P-1, P-2, ...)."""
    values = sorted({str(v) for v in initial_state["Plant_ID"]}
                    | {str(v) for v in initial_state["Product Card Id"]})
    return {value: f"P-{index}" for index, value in enumerate(values, 1)}


def _decision_records(row, base_row, fields, states: pd.DataFrame, pools: pd.DataFrame,
                      initial_state: pd.DataFrame) -> list[dict]:
    """Baseline KPIs, engine deltas, the binding plant-week and the most affected product."""
    alias = _aliases(initial_state)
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
        "Bottleneck_Plant_Weeks": int(row["Bottleneck_Plant_Weeks"]),
    }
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
