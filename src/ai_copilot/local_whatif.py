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
        fields = ("Scenario_Qualified_Demand", "Demand_Fulfillment_Rate",
                  "Capacity_Utilization", "Ending_Backlog")
        values = {field: float(row[field]) for field in fields}
        if not all(math.isfinite(value) for value in values.values()):
            raise LocalToolRejected("SCENARIO_RESULT_INVALID")
        source = {name: hashlib.sha256(snapshot[name]).hexdigest() for name in (
            "run_manifest", "demand_coverage", "scenario_snapshot", "capacity_pools", "initial_state",
            "external_receipts", "workload_factors")}
        result = {"tool_name": "simulate_synthetic_what_if", "run_id": planning_run_id,
                  "scenario_id": "Stage6_WhatIf", "context_id": context_id,
                  "section": "simulated_scenario", "data_status": "SIMULATED_NOT_PUBLISHED",
                  "simulation_inputs": arguments, "source_sha256": hashlib.sha256(canonical_bytes(source)).hexdigest(),
                  "records": [{"kind": "SIMULATED_SCENARIO_KPI", "source_ref": "s1", "values": values}]}
        return json.loads(canonical_bytes(result))
    except LocalToolRejected:
        raise
    except Exception:
        raise LocalToolRejected("SCENARIO_EXECUTION_ERROR") from None
