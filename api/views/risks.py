"""Risks page view models (copied reading of dashboard/scenario_planning_app._planning_risk_summary,
_product_dashboard, _plant_bottlenecks, _root_cause_investigation and enterprise_views.render_line_view).

Display only: every figure is an engine value from the published run, or a sum / count of them.
Engine explanation texts (Risk_Reason, Risk_Signals) are returned as stored; the web app words them.
"""
from __future__ import annotations

import re
from typing import Any

import pandas as pd

from api.plan import INVESTIGATION_EVIDENCE_COLUMNS, LoadedPlan
from api.views.common import records, scalar, stress_order
from api.views.thisweek import cause_of, line_names
from src.planning_risk import (
    RiskThresholds, filter_investigation_evidence, investigation_evidence_csv, investigation_views,
    plant_bottleneck_summary, product_risk_ranking, scenario_plant_deterioration, scenario_product_deterioration,
    scenario_risk_comparison,
)

EPS = 1e-9
PRODUCT_COLUMNS = ["Risk_Category", "Product_Name", "Product Card Id", "Planning_Priority", "Plants",
                   "Qualified_Demand", "Demand_Fulfillment_Rate", "Current_Demand_Unfulfilled_Qty",
                   "Production_Coverage_Rate", "Ending_Inventory", "Ending_Backlog", "Lost_Sales_Qty",
                   "Unmet_Workload", "Backlog_Policy", "Risk_Reason"]
PRODUCT_COMPACT = ["Risk_Category", "Product_Name", "Product Card Id", "Planning_Priority", "Plants",
                   "Demand_Fulfillment_Rate", "Current_Demand_Unfulfilled_Qty", "Ending_Backlog",
                   "Lost_Sales_Qty", "Risk_Reason"]
PRODUCT_CARDS = (("Demand_Fulfillment_Rate", "Demand_Fulfillment_Change", "higher"),
                 ("Production_Coverage_Rate", None, "higher"),
                 ("Ending_Inventory", None, "higher"),
                 ("Ending_Backlog", "Ending_Backlog_Change", "lower"),
                 ("Lost_Sales_Qty", "Lost_Sales_Change", "lower"))
PRODUCT_SERIES = ("Scenario_Qualified_Demand", "Internal_Production_Qty", "Ending_Inventory", "Ending_Backlog")
PRODUCT_CHANGE_COLUMNS = ["Product_Name", "Product Card Id", "Demand_Fulfillment_Change", "Ending_Backlog_Change",
                          "Lost_Sales_Change", "Baseline_Backlog_Policy", "Backlog_Policy", "Backlog_Policy_Changed",
                          "Risk_Category", "Risk_Reason"]
PLANT_CHANGE_COLUMNS = ["Plant_ID", "Demand_Fulfillment_Rate_Change", "Production_Coverage_Rate_Change",
                        "Ending_Backlog_Change", "Lost_Sales_Qty_Change", "Capacity_Utilization_Change",
                        "Bottleneck_Plant_Weeks_Change", "Baseline_Backlog_Policy", "Backlog_Policy",
                        "Backlog_Policy_Changed"]
ALLOCATION_DETAIL_COLUMNS = ["Order_Date", "Plant_ID", "Product Card Id", "Planning_Priority", "Allocation_Order",
                             "Scenario_Qualified_Demand", "Beginning_Inventory", "Beginning_Backlog",
                             "External_Receipts_Qty", "Required_Production_Qty", "Internal_Production_Qty",
                             "Workload_Factor", "Allocated_Workload", "Fulfilled_Backlog_Qty", "Fulfilled_Current_Qty",
                             "Ending_Inventory", "Ending_Backlog", "Lost_Sales_Qty"]
THRESHOLD_FIELDS = (("at_risk_fulfillment_below", "rate"), ("at_risk_unfulfilled_above", "qty"),
                    ("at_risk_ending_backlog_above", "qty"), ("at_risk_lost_sales_above", "qty"),
                    ("watch_coverage_below", "rate"), ("watch_ending_inventory_at_or_below", "qty"))
EVIDENCE_ARTIFACTS = {"selected_week": "allocation_result.csv", "adjacent_weeks": "allocation_result.csv",
                      "allocation_peers": "allocation_result.csv", "shared_capacity": "capacity_pools.csv",
                      "observed_signals": "derived from allocation_result.csv + capacity_pools.csv",
                      "scenario": "scenario_snapshot.csv", "performance": "performance_result.csv"}


class ViewError(ValueError):
    """A selection the published run cannot answer; ``code`` is safe to show."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


# ---------------------------------------------------------------- shared helpers

def _same(values: pd.Series, value: object) -> pd.Series:
    return values.astype(str).eq(str(value))


def sorted_ids(values) -> list:
    values = list(values)
    try:
        return sorted(values, key=lambda value: (float(value), str(value)))
    except (TypeError, ValueError):
        return sorted(values, key=str)


def _match_value(values, wanted: object, *, date: bool = False):
    for value in values:
        if date and pd.Timestamp(value).strftime("%Y-%m-%d") == pd.Timestamp(wanted).strftime("%Y-%m-%d"):
            return value
        if not date and str(value) == str(wanted):
            return value
    return None


def _problem_rows(rows: pd.DataFrame) -> pd.DataFrame:
    return rows[pd.to_numeric(rows.Current_Unfulfilled_Qty, errors="coerce").gt(EPS)]


def _day(value) -> str:
    return pd.Timestamp(value).strftime("%Y-%m-%d")


def _check_scenario(plan: LoadedPlan, scenario: str) -> None:
    if scenario not in set(plan.outputs["allocation"].Scenario):
        raise KeyError(scenario)


def thresholds_payload(thresholds: RiskThresholds) -> dict[str, Any]:
    """Thresholds as the form shows them: rates in %, quantities in units."""
    values = {name: round(getattr(thresholds, name) * 100, 4) if kind == "rate" else float(getattr(thresholds, name))
              for name, kind in THRESHOLD_FIELDS}
    return {"values": values, "kinds": dict(THRESHOLD_FIELDS), "is_default": thresholds.is_default}


def thresholds_from_form(values: dict[str, float]) -> RiskThresholds:
    """Form values (rates in %) → RiskThresholds; ValueError when out of range."""
    converted = {}
    for name, kind in THRESHOLD_FIELDS:
        value = float(values[name])
        converted[name] = value / 100 if kind == "rate" else value
    return RiskThresholds(**converted)


def first_problem_week(allocation: pd.DataFrame, scenario: str, product: object, plant: object = None) -> str | None:
    rows = allocation[allocation.Scenario.eq(scenario) & _same(allocation["Product Card Id"], product)]
    if plant is not None:
        rows = rows[_same(rows.Plant_ID, plant)]
    rows = _problem_rows(rows)
    return None if rows.empty else pd.to_datetime(rows.Order_Date).min().strftime("%Y-%m-%d")


# ---------------------------------------------------------------- page summary

def risks(plan: LoadedPlan, scenario: str, thresholds: RiskThresholds | None) -> dict[str, Any]:
    """Product risk list, plant cards and scenario risk for one scenario."""
    _check_scenario(plan, scenario)
    limits = thresholds or RiskThresholds()
    outputs = plan.outputs
    try:
        ranking = product_risk_ranking(outputs["allocation"], limits)
        plants = plant_bottleneck_summary(outputs["pools"])
        comparison = scenario_risk_comparison(outputs["performance"])
    except (KeyError, ValueError):
        return {"scenario": scenario, "available": False, "thresholds": thresholds_payload(limits)}
    current = ranking[ranking.Scenario.eq(scenario)]
    current_plants = plants[plants.Scenario.eq(scenario)]
    pools = outputs["pools"][outputs["pools"].Scenario.eq(scenario)]
    units = pools.groupby(pools.Plant_ID.astype(str)).Workload_Unit.first() if "Workload_Unit" in pools else pd.Series(dtype=str)
    plant_cards = [{"plant": str(row.Plant_ID), "utilization": scalar(row.Capacity_Utilization),
                    "short": int(row.Bottleneck_Weeks), "weeks": int(row.Plant_Weeks),
                    "unmet": scalar(row.Unmet_Workload), "unit": str(units.get(str(row.Plant_ID), ""))}
                   for row in current_plants.itertuples(index=False)]
    scenario_risk: dict[str, Any] = {"comparison": records(comparison.assign(
        _o=comparison.Scenario.map({s: i for i, s in enumerate(stress_order(comparison.Scenario))})).sort_values("_o").drop(columns="_o"))}
    if scenario != "Baseline":
        product_changes = scenario_product_deterioration(ranking, scenario)
        plant_changes = scenario_plant_deterioration(outputs["performance"], scenario)
        scenario_risk["product_changes"] = records(product_changes.head(10), PRODUCT_CHANGE_COLUMNS)
        scenario_risk["plant_changes"] = records(plant_changes.head(10), PLANT_CHANGE_COLUMNS)
    return {"scenario": scenario, "available": not (ranking.empty or plants.empty),
            "thresholds": thresholds_payload(limits),
            "products": records(current, PRODUCT_COLUMNS), "product_compact": PRODUCT_COMPACT,
            "plants": plant_cards, "plant_table": records(current_plants), "scenario_risk": scenario_risk,
            "allocation_columns": ALLOCATION_DETAIL_COLUMNS}


def allocation_detail(plan: LoadedPlan, scenario: str) -> list[dict[str, Any]]:
    _check_scenario(plan, scenario)
    frame = plan.outputs["allocation"]
    frame = frame[frame.Scenario.eq(scenario)]
    return records(frame[ALLOCATION_DETAIL_COLUMNS].sort_values(["Order_Date", "Plant_ID", "Allocation_Order"]))


# ---------------------------------------------------------------- product dashboard

def _product_weekly(outputs: dict, scenario: str, product: str) -> pd.DataFrame:
    allocation = outputs["allocation"]
    rows = allocation[allocation.Scenario.eq(scenario) & _same(allocation["Product Card Id"], product)].copy()
    if rows.empty:
        return pd.DataFrame()
    quantities = ["Scenario_Qualified_Demand", "Internal_Production_Qty", "External_Receipts_Qty",
                  "Fulfilled_Current_Qty", "Current_Unfulfilled_Qty", "Ending_Inventory", "Ending_Backlog",
                  "Lost_Sales_Qty"]
    rows["Order_Date"] = pd.to_datetime(rows.Order_Date, errors="coerce")
    weekly = rows.groupby(["Order_Date", "Plant_ID"], as_index=False, sort=True)[quantities].sum()
    performance = outputs["performance"]
    plant_weeks = performance[performance.Aggregation_Level.eq("Scenario × Plant × Week")
                              & performance.Scenario.eq(scenario)][
        ["Plant_ID", "Order_Date", "Capacity_Utilization", "Bottleneck_Plant_Weeks"]].copy()
    plant_weeks["Order_Date"] = pd.to_datetime(plant_weeks.Order_Date, errors="coerce")
    plant_weeks["Plant_ID"] = plant_weeks.Plant_ID.astype(str)
    weekly["Plant_ID"] = weekly.Plant_ID.astype(str)
    return weekly.merge(plant_weeks, on=["Plant_ID", "Order_Date"], how="left", validate="many_to_one")


def product(plan: LoadedPlan, scenario: str, product_id: str, thresholds: RiskThresholds | None) -> dict[str, Any]:
    _check_scenario(plan, scenario)
    outputs = plan.outputs
    ranking = product_risk_ranking(outputs["allocation"], thresholds or RiskThresholds())
    mine = ranking[_same(ranking["Product Card Id"], product_id)]
    current = mine[mine.Scenario.eq(scenario)]
    if current.empty:
        raise ViewError("PRODUCT_UNKNOWN")
    detail = current.iloc[0]
    changes = scenario_product_deterioration(ranking, scenario)
    own = changes[_same(changes["Product Card Id"], product_id)] if not changes.empty else changes
    change = own.iloc[0] if not own.empty else None
    cards = [{"metric": column, "better": better, "value": scalar(detail[column]),
              "change": scalar(change[change_column]) if change is not None and change_column else None}
             for column, change_column, better in PRODUCT_CARDS]
    weekly = _product_weekly(outputs, scenario, product_id)
    payload: dict[str, Any] = {"product_id": str(product_id), "name": str(detail.Product_Name),
                               "category": str(detail.Risk_Category), "cards": cards,
                               "reason": str(detail.Risk_Reason), "series": [], "weekly_table": [], "problem": None}
    if not weekly.empty:
        by_week = weekly.groupby("Order_Date", as_index=False)[list(PRODUCT_SERIES)].sum()
        payload["series"] = records(by_week)
        problem = weekly[pd.to_numeric(weekly.Current_Unfulfilled_Qty, errors="coerce").gt(EPS)]
        short = problem[pd.to_numeric(problem.Bottleneck_Plant_Weeks, errors="coerce").fillna(0).gt(0)]
        if not problem.empty:
            payload["problem"] = {"n": int(problem.Order_Date.nunique()), "total": int(weekly.Order_Date.nunique()),
                                  "first": _day(problem.Order_Date.min()), "short": int(short.Order_Date.nunique())}
        table = weekly.copy()
        table["Plant_Short"] = pd.to_numeric(table.Bottleneck_Plant_Weeks, errors="coerce").fillna(0).gt(0)
        payload["weekly_table"] = records(table.drop(columns=["Bottleneck_Plant_Weeks"]))
    if mine.Scenario.nunique() > 1:
        order = {name: index for index, name in enumerate(stress_order(mine.Scenario))}
        compare = mine.assign(_order=mine.Scenario.map(order)).sort_values(["_order", "Scenario"], kind="mergesort")
        payload["scenarios"] = records(compare, ["Scenario", "Risk_Category", "Demand_Fulfillment_Rate",
                                                 "Current_Demand_Unfulfilled_Qty", "Ending_Inventory", "Ending_Backlog",
                                                 "Lost_Sales_Qty", "Risk_Reason"])
    payload["first_problem_week"] = first_problem_week(outputs["allocation"], scenario, product_id)
    return payload


# ---------------------------------------------------------------- plant bottlenecks

def _plant_products(allocation: pd.DataFrame, scenario: str, plant: str) -> pd.DataFrame:
    rows = allocation[allocation.Scenario.eq(scenario) & _same(allocation.Plant_ID, plant)].copy()
    if rows.empty:
        return pd.DataFrame()
    rows["Order_Date"] = pd.to_datetime(rows.Order_Date, errors="coerce")
    rows["_problem"] = pd.to_numeric(rows.Current_Unfulfilled_Qty, errors="coerce").gt(EPS)
    ending = rows.sort_values("Order_Date", kind="mergesort").groupby("Product Card Id").Ending_Backlog.last()
    first = rows[rows._problem].groupby("Product Card Id").Order_Date.min()
    summary = rows.groupby(["Product Card Id", "Product Name", "Planning_Priority"], as_index=False).agg(
        Unmet_Workload=("Unmet_Workload", "sum"), Problem_Weeks=("_problem", "sum"),
        Current_Unfulfilled_Qty=("Current_Unfulfilled_Qty", "sum"))
    summary["Problem_Weeks"] = summary.Problem_Weeks.astype(int)
    summary["First_Problem_Week"] = summary["Product Card Id"].map(first).dt.strftime("%Y-%m-%d").fillna("—")
    summary["Ending_Backlog"] = summary["Product Card Id"].map(ending)
    summary["_id"] = summary["Product Card Id"].astype(str)
    summary = summary.sort_values(["Unmet_Workload", "Problem_Weeks", "Current_Unfulfilled_Qty", "Planning_Priority", "_id"],
                                  ascending=[False, False, False, False, True], kind="mergesort")
    return summary.drop(columns="_id").reset_index(drop=True)


def _line_view(extra: dict, scenario: str, plant: str) -> dict[str, Any] | None:
    lines = extra["line_results"]
    rows = lines[(lines.Scenario == scenario) & (lines.Plant_ID.astype(str) == str(plant))].copy()
    if rows.empty:
        return None
    names = line_names(extra)
    summary = rows.groupby("Line_ID", as_index=False).agg(
        Available_Hours=("Available_Hours", "sum"), Production_Hours=("Production_Hours", "sum"),
        Changeover_Hours=("Changeover_Hours", "sum"), Changeovers=("Changeovers", "sum"),
        Constrained_Weeks=("Line_Constrained", "sum"))
    summary.insert(1, "Line_Name", summary.Line_ID.astype(str).map(names))
    summary["Line_Utilization"] = (summary.Production_Hours + summary.Changeover_Hours) / \
        summary.Available_Hours.where(summary.Available_Hours > 0)
    weekly = rows.sort_values(["Line_ID", "Order_Date"], kind="mergesort")
    return {"summary": records(summary),
            "weekly": records(weekly, ["Line_ID", "Order_Date", "Production_Hours", "Changeover_Hours", "Idle_Hours",
                                       "Available_Hours", "Line_Constrained"])}


def plant(plan: LoadedPlan, scenario: str, plant_id: str) -> dict[str, Any]:
    _check_scenario(plan, scenario)
    outputs = plan.outputs
    pools = outputs["pools"][outputs["pools"].Scenario.eq(scenario) & _same(outputs["pools"].Plant_ID, plant_id)]
    if pools.empty:
        raise ViewError("PLANT_UNKNOWN")
    weekly = pools.sort_values("Order_Date", kind="mergesort").copy()
    weekly["Capacity_Utilization"] = weekly.Allocated_Workload.div(
        weekly.Available_Workload_Capacity.where(weekly.Available_Workload_Capacity.ne(0)))
    weekly["Short"] = pd.to_numeric(weekly.Unmet_Workload, errors="coerce").gt(EPS)
    short = weekly[weekly.Short]
    products = _plant_products(outputs["allocation"], scenario, plant_id)
    first_weeks = {str(p): first_problem_week(outputs["allocation"], scenario, p, plant_id)
                   for p in products["Product Card Id"]} if not products.empty else {}
    contributors = outputs["allocation"].loc[
        outputs["allocation"].Scenario.eq(scenario) & _same(outputs["allocation"].Plant_ID, plant_id)
    ].groupby(["Product Card Id", "Product Name", "Planning_Priority"], as_index=False).agg(
        Allocated_Workload=("Allocated_Workload", "sum"), Unmet_Workload=("Unmet_Workload", "sum"),
        Required_Production_Qty=("Required_Production_Qty", "sum"),
        Internal_Production_Qty=("Internal_Production_Qty", "sum"),
    ).sort_values(["Unmet_Workload", "Allocated_Workload", "Planning_Priority"], ascending=[False, False, False],
                  kind="mergesort")
    return {
        "plant": str(plant_id),
        "weekly": records(weekly, ["Order_Date", "Available_Workload_Capacity", "Allocated_Workload",
                                   "Remaining_Workload_Capacity", "Capacity_Utilization", "Unmet_Workload",
                                   "Workload_Shortage", "Short"]),
        "short": {"n": int(len(short)), "weeks": int(len(weekly)),
                  "first": _day(short.Order_Date.iloc[0]) if not short.empty else None},
        "lines": _line_view(plan.extra, scenario, plant_id) if plan.extra and "line_results" in plan.extra else None,
        "products": records(products, ["Product Name", "Product Card Id", "Planning_Priority", "Unmet_Workload",
                                       "Problem_Weeks", "First_Problem_Week", "Ending_Backlog"]),
        "first_problem_weeks": first_weeks,
        "contributors": records(contributors),
    }


# ---------------------------------------------------------------- root cause investigation

def _focus_product(source: pd.DataFrame, plant_id: object, week: object | None) -> object | None:
    rows = source[_same(source.Plant_ID, plant_id)]
    if week is not None:
        dated = rows[pd.to_datetime(rows.Order_Date).dt.strftime("%Y-%m-%d").eq(_day(week))]
        rows = dated if not dated.empty else rows
    if rows.empty:
        return None
    ranked = rows.groupby("Product Card Id", as_index=False, sort=False).agg(
        unmet=("Unmet_Workload", "sum"), short=("Current_Unfulfilled_Qty", "sum"), order=("Allocation_Order", "min"))
    ranked["_id"] = ranked["Product Card Id"].astype(str)
    ranked = ranked.sort_values(["unmet", "short", "order", "_id"], ascending=[False, False, True, True], kind="mergesort")
    return ranked["Product Card Id"].iloc[0]


def resolve_entry(source: pd.DataFrame, entry: dict) -> dict:
    """A hand-off (plant and/or product and/or week) → concrete stored values (copied resolver)."""
    chosen: dict = {}
    plant_id, product_id, week = entry.get("plant"), entry.get("product"), entry.get("week")
    if product_id is not None and plant_id is None:
        rows = source[_same(source["Product Card Id"], product_id)]
        if not rows.empty:
            problem = _problem_rows(rows)
            if week is not None and not problem.empty:
                dated = problem[pd.to_datetime(problem.Order_Date).dt.strftime("%Y-%m-%d").eq(_day(week))]
                problem = dated if not dated.empty else problem
            if not problem.empty:
                earliest = problem.assign(_date=pd.to_datetime(problem.Order_Date), _plant=problem.Plant_ID.astype(str))
                plant_id = earliest.sort_values(["_date", "_plant"], kind="mergesort").Plant_ID.iloc[0]
            else:
                plant_id = sorted_ids(rows.Plant_ID.unique())[0]
    if plant_id is not None and product_id is None:
        product_id = _focus_product(source, plant_id, week)
    plant_value = _match_value(source.Plant_ID.unique(), plant_id) if plant_id is not None else None
    if plant_value is None:
        return chosen
    chosen["plant"] = plant_value
    plant_rows = source[source.Plant_ID.eq(plant_value)]
    product_value = _match_value(plant_rows["Product Card Id"].unique(), product_id) if product_id is not None else None
    if product_value is None:
        return chosen
    chosen["product"] = product_value
    rows = plant_rows[plant_rows["Product Card Id"].eq(product_value)]
    if week is None:
        problem = _problem_rows(rows)
        week = pd.to_datetime(problem.Order_Date).min() if not problem.empty else None
    week_value = _match_value(rows.Order_Date.unique(), week, date=True) if week is not None else None
    if week_value is not None:
        chosen["week"] = week_value
    return chosen


def _verdict(views: dict[str, pd.DataFrame], plant_id: object, extra: dict | None) -> dict[str, Any]:
    """The answer-first conclusion (copied _investigation_conclusion): message keys and values only."""
    row = views["selected_week"].iloc[0]
    pool = views["shared_capacity"].iloc[0]
    peers = views["allocation_peers"].sort_values("Allocation_Order", kind="mergesort").reset_index(drop=True)
    unit = str(pool.get("Workload_Unit", row.get("Workload_Unit", "")) or "")
    available = float(pool.Available_Workload_Capacity)
    utilization = float(pool.Allocated_Workload) / available if available else None
    position = int(peers.index[_same(peers["Product Card Id"], row["Product Card Id"])][0]) + 1
    unmet_qty = float(row.Current_Unfulfilled_Qty)
    short = float(pool.Unmet_Workload) > EPS
    product_short = float(row.Unmet_Workload) > EPS
    values = {"qty": unmet_qty, "plant": str(plant_id), "util": utilization, "k": position, "n": len(peers),
              "unit": unit}
    constraint = row.get("Binding_Constraint", "")
    unmet_production = float(row.get("Unmet_Production_Qty", 0) or 0)
    reason = cause_of(str(constraint), str(row.get("Binding_Detail", "")), extra) \
        if isinstance(constraint, str) and constraint else None
    messages: list[dict[str, Any]] = []
    if reason and unmet_production > EPS and unmet_qty > EPS:
        messages.append({"key": "rca.verdict.binding", "severity": "error", "reason": reason})
    else:
        if reason and unmet_production > EPS:
            messages.append({"key": "rca.binding", "severity": "info", "reason": reason})
            reason = None
        if reason and unmet_qty > EPS:
            pass   # as in Streamlit: a named constraint without unmet production gets no capacity verdict
        elif unmet_qty > EPS and short and product_short:
            if position == 1:
                messages.append({"key": "rca.verdict.capacity_first", "severity": "error"})
            else:
                before = peers.iloc[:position - 1]
                messages.append({"key": "rca.verdict.capacity", "severity": "error", "before": position - 1,
                                 "workload": float(before.Allocated_Workload.sum())})
        elif unmet_qty > EPS and short:
            messages.append({"key": "rca.verdict.allocated", "severity": "warning"})
        elif unmet_qty > EPS:
            messages.append({"key": "rca.verdict.not_capacity", "severity": "warning",
                             "remaining": scalar(pool.Remaining_Workload_Capacity)})
        else:
            messages.append({"key": "rca.verdict.met", "severity": "success",
                             "backlog": float(row.Ending_Backlog) if float(row.Ending_Backlog) > EPS else None})
    return {"values": values, "messages": messages, "priority": scalar(row.Planning_Priority)}


def investigation(plan: LoadedPlan, scenario: str, entry: dict, *, evidence: bool = False) -> dict[str, Any]:
    """Plant → product → week investigation of one published run (no planning)."""
    _check_scenario(plan, scenario)
    outputs, run_id = plan.outputs, plan.run_id
    source = outputs["allocation"]
    source = source.loc[source.Run_ID.eq(run_id) & source.Scenario.eq(scenario)]
    if source.empty:
        raise ViewError("NO_RECORDS")
    if not any(entry.get(k) for k in ("plant", "product", "week")):
        plants = plant_bottleneck_summary(outputs["pools"].loc[outputs["pools"].Run_ID.eq(run_id)
                                                               & outputs["pools"].Scenario.eq(scenario)])
        entry = {"plant": plants.Plant_ID.iloc[0]} if not plants.empty else {}
    chosen = resolve_entry(source, {k: v for k, v in entry.items() if v not in (None, "")})
    plant_ids = sorted_ids(source.Plant_ID.unique())
    plant_value = chosen.get("plant", plant_ids[0])
    plant_rows = source.loc[source.Plant_ID.eq(plant_value)]
    product_ids = sorted_ids(plant_rows["Product Card Id"].unique())
    product_value = chosen.get("product", product_ids[0])
    candidates = plant_rows.loc[plant_rows["Product Card Id"].eq(product_value)]
    weeks = sorted(candidates.Order_Date.unique())
    week_value = chosen.get("week", weeks[0])
    problem_dates = set(pd.to_datetime(_problem_rows(candidates).Order_Date).dt.strftime("%Y-%m-%d"))
    names = source.drop_duplicates("Product Card Id").set_index("Product Card Id")["Product Name"]
    try:
        views = investigation_views(outputs["allocation"], outputs["pools"], run_id=run_id, scenario=scenario,
                                    plant_id=plant_value, product_id=product_value, week=week_value)
    except (KeyError, ValueError):
        raise ViewError("INVESTIGATION_UNAVAILABLE") from None
    signals = re.split(r"; (?!allocation order:)", str(views["observed_signals"].iloc[0].Risk_Signals))
    peers = views["allocation_peers"]
    compact = peers[["Allocation_Order", "Product Name", "Planning_Priority", "Required_Production_Qty",
                     "Internal_Production_Qty", "Allocated_Workload", "Unmet_Workload", "Current_Unfulfilled_Qty"]].copy()
    compact.insert(0, "Selected", _same(peers["Product Card Id"], product_value).to_numpy())
    adjacent = views["adjacent_weeks"][["Order_Date", "Scenario_Qualified_Demand", "Beginning_Backlog",
                                        "Internal_Production_Qty", "Current_Unfulfilled_Qty", "Ending_Backlog"]]
    payload = {
        "scenario": scenario,
        "options": {"plants": [str(p) for p in plant_ids],
                    "products": [{"id": str(p), "name": str(names.get(p, p))} for p in product_ids],
                    "weeks": [{"week": _day(w), "problem": _day(w) in problem_dates} for w in weeks]},
        "selection": {"plant": str(plant_value), "product": str(product_value), "week": _day(week_value),
                      "product_name": str(names.get(product_value, product_value))},
        "verdict": _verdict(views, plant_value, plan.extra),
        "signals": signals,
        "peers": records(compact),
        "adjacent": records(adjacent),
    }
    if evidence:
        payload["evidence"] = [{"name": name, "artifact": EVIDENCE_ARTIFACTS.get(name, f"{name}.csv"),
                                "rows": records(frame)} for name, frame in _evidence(plan, scenario, views,
                                                                                  plant_value, product_value,
                                                                                  week_value).items()]
    return payload


def _evidence(plan: LoadedPlan, scenario: str, views: dict, plant_value, product_value, week_value) -> dict[str, pd.DataFrame]:
    evidence = dict(views)
    for name in ["scenario", "performance", *INVESTIGATION_EVIDENCE_COLUMNS]:
        if name in plan.outputs:
            evidence[name] = filter_investigation_evidence(plan.outputs[name], run_id=plan.run_id, scenario=scenario,
                                                           plant_id=plant_value, product_id=product_value,
                                                           week=week_value)
    return evidence


def evidence_csv(plan: LoadedPlan, scenario: str, entry: dict, name: str) -> bytes:
    """One evidence table with the investigation context columns (src investigation_evidence_csv)."""
    view = investigation(plan, scenario, entry)
    source = plan.outputs["allocation"]
    source = source.loc[source.Run_ID.eq(plan.run_id) & source.Scenario.eq(scenario)]
    sel = view["selection"]
    plant_value = _match_value(source.Plant_ID.unique(), sel["plant"])
    product_value = _match_value(source["Product Card Id"].unique(), sel["product"])
    views = investigation_views(plan.outputs["allocation"], plan.outputs["pools"], run_id=plan.run_id,
                                scenario=scenario, plant_id=plant_value, product_id=product_value, week=sel["week"])
    tables = _evidence(plan, scenario, views, plant_value, product_value, sel["week"])
    if name not in tables:
        raise ViewError("EVIDENCE_UNKNOWN")
    selection = {"Run_ID": plan.run_id, "Scenario": scenario, "Plant_ID": plant_value,
                 "Product Card Id": product_value, "Order_Date": pd.Timestamp(sel["week"])}
    return investigation_evidence_csv(tables[name], selection, EVIDENCE_ARTIFACTS.get(name, f"{name}.csv")).encode("utf-8")
