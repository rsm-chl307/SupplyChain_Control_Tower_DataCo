"""Answer key for the Copilot overall evaluation (bank V2), computed from Planning Engine outputs; no AI involved.

Reads the extended demo plan through the same pinned harness the app uses, computes every turn's expected answer
with the functions in GOLD, and writes COPILOT_OVERALL_GOLD_V2_1.json. What-if keys come from the app's own
deterministic simulator (the local tool gateway) with the inputs the question states. Deterministic: two runs
give identical bytes.

    .venv312/bin/python3 scripts/build_copilot_overall_gold.py            # write the key
    .venv312/bin/python3 scripts/build_copilot_overall_gold.py --facts    # print the fact sheet (for review)
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.ai_brief.workflow import prepare_brief  # noqa: E402
from src.ai_copilot.local_tool_gateway import LocalPlanningToolGateway  # noqa: E402
from src.planning_risk import (in_week_fill_rate, plant_bottleneck_summary, plant_week_utilization,  # noqa: E402
                               product_risk_ranking, product_stock_timeline)
from src.kpi_engine import calculate_sequential_kpis  # noqa: E402
from src.scenario_generator import generate_sequential_scenarios  # noqa: E402
from src.sequential_planner import simulate_sequential  # noqa: E402
from src.synthetic_context import SyntheticHarness  # noqa: E402

EVAL = ROOT / "docs/ai_copilot/real_ai_roadmap/stage_8/evaluation"
BANK = EVAL / "COPILOT_OVERALL_BANK_V2.json"
OUT = EVAL / "COPILOT_OVERALL_GOLD_V2_1.json"  # V2.1: 1 is the highest priority (2026-12-28); V2 is kept as evidence.
SCENARIOS = ("Baseline", "Demand_Surge", "Capacity_Disruption", "Combined_Stress")


class Plan:
    """Engine outputs of the extended demo, read once; every key value is computed from these frames."""

    def __init__(self) -> None:
        self.harness = SyntheticHarness(fixture_id="extended_v1")
        frames = {}
        for name, data in self.harness.snapshot(self.harness.issue("Baseline")):
            try:
                frames[name] = pd.read_csv(io.BytesIO(data))
            except Exception:  # run_manifest is JSON, not a table.
                continue
        self.alloc = frames["allocation_result"]
        self.perf = frames["performance_result"]
        self.pools = frames["capacity_pools"]
        parts = []
        for scenario in SCENARIOS:  # Ranked per scenario, as the Brief does (Risk_Rank = engine risk order).
            selected = self.alloc[self.alloc.Scenario.eq(scenario)]
            ranked = product_risk_ranking(selected).reset_index(drop=True)
            ranked["Risk_Rank"] = ranked.index + 1
            ranked["In_Week_Fill_Rate"] = in_week_fill_rate(ranked["Fulfilled_Current_Qty"], ranked["Qualified_Demand"])
            parts.append(ranked.merge(product_stock_timeline(selected), on=["Scenario", "Product Card Id"],
                                      how="left", validate="one_to_one"))
        self.risk = pd.concat(parts, ignore_index=True)
        self.plants = plant_bottleneck_summary(self.pools)
        self.plant_weeks = plant_week_utilization(self.pools)
        self.names = dict(zip(self.alloc["Product Card Id"], self.alloc["Product Name"]))
        self.alloc["Product_Name"] = self.alloc["Product Card Id"].map(self.names)
        self._gateway: dict[str, LocalPlanningToolGateway] = {}
        self._calls = 0
        self._sims: dict[tuple, dict] = {}

    # ----- plan lookups -----
    def kpi(self, scenario: str, level: str = "Scenario", plant: str | None = None,
            week: str | None = None) -> pd.Series:
        rows = self.perf[self.perf.Scenario.eq(scenario) & self.perf.Aggregation_Level.eq(level)]
        if plant is not None:
            rows = rows[rows.Plant_ID.eq(plant)]
        if week is not None:
            rows = rows[rows.Order_Date.eq(week)]
        if len(rows) != 1:
            raise KeyError((scenario, level, plant, week, len(rows)))
        return rows.iloc[0]

    def product(self, scenario: str, name: str) -> pd.Series:
        rows = self.risk[self.risk.Scenario.eq(scenario) & self.risk["Product Card Id"].map(self.names).eq(name)]
        if len(rows) != 1:
            raise KeyError((scenario, name))
        return rows.iloc[0]

    def products(self, scenario: str) -> pd.DataFrame:
        frame = self.risk[self.risk.Scenario.eq(scenario)].copy()
        frame["Product_Name"] = frame["Product Card Id"].map(self.names)
        return frame.sort_values("Risk_Rank")

    def product_weeks(self, scenario: str, name: str) -> pd.DataFrame:
        rows = self.alloc[self.alloc.Scenario.eq(scenario) & self.alloc.Product_Name.eq(name)]
        return rows.groupby("Order_Date", as_index=False)[
            ["Scenario_Qualified_Demand", "Fulfilled_Current_Qty", "Current_Unfulfilled_Qty", "Ending_Inventory",
             "Ending_Backlog", "Unmet_Workload"]].sum().sort_values("Order_Date")

    def plant(self, scenario: str, plant: str) -> pd.Series:
        rows = self.plants[self.plants.Scenario.eq(scenario) & self.plants.Plant_ID.eq(plant)]
        return rows.iloc[0]

    def plant_week_rows(self, scenario: str, plant: str | None = None) -> pd.DataFrame:
        rows = self.plant_weeks[self.plant_weeks.Scenario.eq(scenario)]
        return rows if plant is None else rows[rows.Plant_ID.eq(plant)]

    # ----- what-if through the app's own simulator -----
    def what_if(self, plant_id: str, demand: float, capacity: float, role: str = "PLANNER") -> dict:
        if role not in self._gateway:
            review = prepare_brief(self.harness, self.harness.issue("Baseline"), profile="copilot").review
            self._gateway[role] = LocalPlanningToolGateway(review, role=role, harness=self.harness, copilot=True)
        self._calls += 1
        call = {"type": "function_call", "name": "simulate_synthetic_what_if", "call_id": f"call_{self._calls}",
                "arguments": json.dumps({"plant_id": plant_id, "demand_multiplier": demand,
                                         "capacity_multiplier": capacity})}
        execution = self._gateway[role].execute(call)
        if execution.result is None or "records" not in execution.result:
            raise RuntimeError(f"what-if failed: {plant_id} {demand} {capacity}: {execution}")
        return execution.result

    def sim(self, plant: str, demand: float, capacity: float) -> dict:
        """Full what-if on the engine (same steps as src/ai_copilot/local_whatif.py), cross-checked against the
        app's own simulator: states, plant-week pools and KPIs of the simulated scenario."""
        cache_key = (plant, demand, capacity)
        if cache_key in self._sims:
            return self._sims[cache_key]
        snapshot = dict(self.harness.snapshot(self.harness.issue("Baseline")))
        config = json.loads(snapshot["run_manifest"])["Configuration"]

        def table(name: str) -> pd.DataFrame:
            return pd.read_csv(io.BytesIO(snapshot[name]), parse_dates=["Order_Date"] if name in {
                "demand_coverage", "scenario_snapshot", "capacity_pools", "external_receipts"} else None)
        published = table("scenario_snapshot")
        demand_rows = table("demand_coverage").merge(
            published[published.Scenario.eq("Baseline")][["Plant_ID", "Product Card Id", "Order_Date",
                                                           "Planning_Priority"]],
            on=["Plant_ID", "Product Card Id", "Order_Date"], validate="one_to_one")
        pools = table("capacity_pools")
        base_pools = pools[pools.Scenario.eq("Baseline")][["Plant_ID", "Order_Date", "Baseline_Workload_Capacity",
                                                           "Workload_Unit", "Factor_Version"]]
        definition = {"Scenario": "Stage6_WhatIf", "Demand_Multiplier": float(demand),
                      "Capacity_Multiplier": float(capacity), "Disruption_Plants": [plant],
                      "Disruption_Weeks": None, "Backlog_Policy": "CARRY_FORWARD"}
        baseline = next(d for d in config["scenarios"] if d["Scenario"] == "Baseline")
        scenario_demand, scenario_pools = generate_sequential_scenarios(demand_rows, base_pools,
                                                                        [baseline, definition])
        states, pool_results = simulate_sequential(
            scenario_demand, scenario_pools, *(table(n) for n in ("initial_state", "external_receipts",
                                                                   "workload_factors")),
            quantity_step=config["quantity_step"], allocation_policy=config["allocation_policy"])
        kpis = calculate_sequential_kpis(states, pool_results)
        states = states[states.Scenario.eq("Stage6_WhatIf")].copy()
        states["Product_Name"] = states["Product Card Id"].map(self.names)
        if "Product Name" not in states:
            states["Product Name"] = states["Product_Name"]
        states["Order_Date"] = pd.to_datetime(states["Order_Date"]).dt.strftime("%Y-%m-%d")
        pool_results = pool_results[pool_results.Scenario.eq("Stage6_WhatIf")].copy()
        pool_results["Order_Date"] = pd.to_datetime(pool_results["Order_Date"]).dt.strftime("%Y-%m-%d")
        scenario = kpis[kpis.Scenario.eq("Stage6_WhatIf") & kpis.Aggregation_Level.eq("Scenario")].iloc[0]
        ranked = product_risk_ranking(states).reset_index(drop=True)
        ranked["Product_Name"] = ranked["Product Card Id"].map(self.names)
        result = {"states": states, "pools": pool_results, "kpi": scenario, "kpis": kpis, "risk": ranked}
        # Cross-check against the app's simulator (same inputs, same KPIs).
        alias = {"P1": "PLT-1", "P2": "PLT-2", "P3": "PLT-3"}[plant]
        app = next(r["values"] for r in self.what_if(alias, demand, capacity)["records"]
                   if r["kind"] == "SIMULATED_SCENARIO_KPI")
        for field in ("Demand_Fulfillment_Rate", "Ending_Backlog", "Capacity_Utilization"):
            if abs(app[field] - float(scenario[field])) > 1e-9:
                raise RuntimeError(f"what-if mismatch {field}: app {app[field]} vs key {scenario[field]}")
        self._sims[cache_key] = result
        return result

    def close(self) -> None:
        self.harness.close()


def fact(desc: str, value, tol: float | None = None, unit: str | None = None) -> dict:
    """One required fact. Numbers are rounded to 4 decimals; tol defaults to the rounding rule in the method."""
    if isinstance(value, float):
        value = round(value, 4)
    item = {"fact": desc, "value": value}
    if tol is not None:
        item["tolerance"] = tol
    if unit:
        item["unit"] = unit
    return item


def fact_sheet(plan: Plan) -> None:
    """Human-readable dump of the main engine tables, for writing and reviewing keys."""
    pd.set_option("display.width", 250, "display.max_columns", 40, "display.max_rows", 400)
    cols = ["Scenario", "Aggregation_Level", "Plant_ID", "Demand_Fulfillment_Rate", "Capacity_Utilization",
            "Ending_Backlog", "Ending_Inventory", "Bottleneck_Plant_Weeks", "Scenario_Qualified_Demand",
            "Fulfilled_Current_Qty", "Lost_Sales_Qty", "Remaining_Workload_Capacity"]
    perf = plan.perf[plan.perf.Aggregation_Level.isin(["Scenario", "Scenario_Plant"])]
    print(perf[[c for c in cols if c in perf.columns]].to_string())
    print(plan.plants.to_string())
    for scenario in SCENARIOS:
        print("== risk", scenario)
        keep = ["Risk_Rank", "Product_Name", "Plant_ID", "Risk_Category", "Planning_Priority", "Qualified_Demand",
                "Current_Demand_Unfulfilled_Qty", "In_Week_Fill_Rate", "Demand_Fulfillment_Rate", "Ending_Backlog",
                "Ending_Inventory", "First_Shortfall_Week", "First_Shortfall_Qty", "Shortfall_Weeks",
                "First_Zero_Inventory_Week", "Inventory_Recovery_Week", "Risk_Reason"]
        frame = plan.products(scenario)
        print(frame[[c for c in keep if c in frame.columns]].to_string())
    print(plan.plant_weeks.to_string())


sys.path.insert(0, str(Path(__file__).resolve().parent))
from copilot_overall_gold_keys import GOLD  # noqa: E402  (turn id -> function(plan) -> key dict)


def build(plan: Plan) -> dict:
    bank = json.loads(BANK.read_text(encoding="utf-8"))
    keys = {}
    for conversation in bank["conversations"]:
        for n, turn in enumerate(conversation["turns"], 1):
            turn_id = f"{conversation['id']}.{n}"
            if turn_id not in GOLD:
                raise SystemExit(f"no key for {turn_id}")
            key = GOLD[turn_id](plan)
            key.update(id=turn_id, question=turn["text"], category=turn["category"])
            keys[turn_id] = key
    return {"version": "overall-gold-v2.1", "bank": bank["version"],
            "bank_sha256": hashlib.sha256(BANK.read_bytes()).hexdigest(),
            "source": "Planning Engine outputs of the extended demo (examples/planning/synthetic_realistic) and the "
                      "app's deterministic what-if simulator; no AI involved",
            "keys": keys}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--facts", action="store_true", help="Print the fact sheet instead of writing the key.")
    args = parser.parse_args()
    plan = Plan()
    try:
        if args.facts:
            fact_sheet(plan)
            return 0
        key = build(plan)
    finally:
        plan.close()
    OUT.write_text(json.dumps(key, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf-8")
    print(f"{len(key['keys'])} keys -> {OUT.relative_to(ROOT)} sha256 {hashlib.sha256(OUT.read_bytes()).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
