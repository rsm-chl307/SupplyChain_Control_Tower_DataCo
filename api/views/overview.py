"""Overview page view model (copied reading of dashboard/scenario_planning_app._overview_page and
dashboard/action_views.cause_breakdown). Every number is an engine value or a sum/count of them."""
from __future__ import annotations

from typing import Any

import pandas as pd

from api.plan import LoadedPlan
from api.views.common import records, scalar, scenario_kpis, stress_order
from src.planning_risk import RiskThresholds, plant_bottleneck_summary, product_risk_ranking

TOLERANCE = 1e-6
KPI_TILES = (("Demand_Fulfillment_Rate", "higher"), ("Production_Coverage_Rate", "higher"),
             ("Capacity_Utilization", "neutral"), ("Ending_Backlog", "lower"), ("Lost_Sales_Qty", "lower"))
LINE_CAUSES = ("MATERIAL", "LINE_CAPACITY", "CHANGEOVER", "DEMAND_EXCEEDS_AVAILABLE")
POOL_CAUSES = ("PLANT_CAPACITY", "OTHER")
RISK_CATEGORIES = ("At Risk", "Watch")
POOL_COLUMNS = ("Plant_ID", "Order_Date", "Baseline_Workload_Capacity", "Available_Workload_Capacity",
                "Allocated_Workload", "Remaining_Workload_Capacity", "Unmet_Workload", "Workload_Unit")


def risk_ranking(plan: LoadedPlan, thresholds: RiskThresholds | None) -> pd.DataFrame | None:
    try:
        return product_risk_ranking(plan.outputs["allocation"], thresholds)
    except (KeyError, ValueError):
        return None


def _plants(plan: LoadedPlan, scenario: str) -> pd.DataFrame:
    try:
        plants = plant_bottleneck_summary(plan.outputs["pools"])
    except (KeyError, ValueError):
        return pd.DataFrame()
    return plants[plants.Scenario.eq(scenario)] if not plants.empty else plants


def _alert(ranking: pd.DataFrame | None, plants: pd.DataFrame, scenario: str) -> dict[str, Any] | None:
    if ranking is None:
        return None
    current = ranking[ranking.Scenario.eq(scenario)]
    at_risk = current[current.Risk_Category.eq("At Risk")]
    watch = int(current.Risk_Category.eq("Watch").sum())
    plant = None
    if not plants.empty and plants.iloc[0].Bottleneck_Weeks > 0:
        top = plants.iloc[0]
        plant = {"plant": str(top.Plant_ID), "weeks": int(top.Bottleneck_Weeks), "total": int(top.Plant_Weeks)}
    if not at_risk.empty:
        return {"level": "at_risk", "n": int(len(at_risk)),
                "units": scalar(at_risk.Current_Demand_Unfulfilled_Qty.sum()), "watch": watch, "plant": plant}
    return {"level": "watch" if watch else "healthy", "n": watch, "units": None, "watch": watch, "plant": plant}


def _short_rows(allocation: pd.DataFrame, pools: pd.DataFrame, scenario: str) -> pd.DataFrame:
    rows = allocation[allocation.Scenario.eq(scenario)].copy()
    rows = rows[pd.to_numeric(rows.Unmet_Production_Qty, errors="coerce").fillna(0) > TOLERANCE].copy()
    if "Binding_Constraint" in allocation.columns:
        rows["Cause"] = rows.Binding_Constraint.fillna("DEMAND_EXCEEDS_AVAILABLE")
        rows["Cause_Detail"] = rows.Binding_Detail.fillna("").astype(str)
        return rows
    pool = pools[pools.Scenario.eq(scenario)][["Plant_ID", "Order_Date", "Unmet_Workload"]].copy()
    pool["Plant_ID"] = pool.Plant_ID.astype(str)
    pool["Order_Date"] = pd.to_datetime(pool.Order_Date)
    pool = pool.rename(columns={"Unmet_Workload": "_Pool_Unmet"})
    rows["Plant_ID"] = rows.Plant_ID.astype(str)
    rows["Order_Date"] = pd.to_datetime(rows.Order_Date)
    rows = rows.merge(pool, on=["Plant_ID", "Order_Date"], how="left", validate="many_to_one")
    rows["Cause"] = rows._Pool_Unmet.fillna(0).gt(1e-9).map({True: "PLANT_CAPACITY", False: "OTHER"})
    rows["Cause_Detail"] = rows.Plant_ID
    return rows.drop(columns="_Pool_Unmet")


def main_causes(plan: LoadedPlan, scenario: str) -> dict[str, Any]:
    """Production shortfall by cause with the top materials and lines (or plants)."""
    allocation, extra = plan.outputs["allocation"], plan.extra or {}
    rows = _short_rows(allocation, plan.outputs["pools"], scenario)
    line_model = "Binding_Constraint" in allocation.columns
    causes = LINE_CAUSES if line_model else POOL_CAUSES
    totals = rows.groupby("Cause").Unmet_Production_Qty.sum() if not rows.empty else pd.Series(dtype=float)
    split = [{"cause": c, "qty": float(totals.get(c, 0.0))} for c in causes]
    total = sum(item["qty"] for item in split)
    for item in split:
        item["share"] = item["qty"] / total if total > 0 else 0.0
    master = extra.get("material_master")
    material_names = dict(zip(master.Material_ID, master.Material_Name)) if master is not None and not master.empty else {}
    line_master = extra.get("line_master")
    line_names = dict(zip(line_master.Line_ID.astype(str), line_master.Line_Name)) if line_master is not None else {}

    def top(selected: pd.DataFrame, kind: str) -> list[dict[str, Any]]:
        if selected.empty:
            return []
        grouped = (selected.groupby(["Plant_ID", "Cause_Detail"], as_index=False).Unmet_Production_Qty.sum()
                   .rename(columns={"Cause_Detail": "Item"}))
        grouped = grouped.sort_values(["Unmet_Production_Qty", "Item"], ascending=[False, True], kind="mergesort").head(3)
        result = []
        for row in grouped.itertuples(index=False):
            item = str(row.Item)
            name = {"material": material_names.get(item, item),
                    "line": f"{line_names[item]} ({item})" if item in line_names else item}.get(kind, item)
            result.append({"plant": str(row.Plant_ID), "item": item, "name": name, "qty": float(row.Unmet_Production_Qty)})
        return result

    body: dict[str, Any] = {"line_model": line_model, "total": total, "split": split,
                            "materials": [], "lines": [], "plants": [], "lead": None}
    if line_model:
        body["materials"] = top(rows[rows.Cause.eq("MATERIAL")], "material")
        body["lines"] = top(rows[rows.Cause.isin(["LINE_CAPACITY", "CHANGEOVER"])], "line")
    else:
        body["plants"] = top(rows[rows.Cause.eq("PLANT_CAPACITY")], "plant")
    if total > TOLERANCE:
        lead = sorted(split, key=lambda s: -s["qty"])[0]   # stable, like the mergesort in action_views
        main = {"MATERIAL": body["materials"], "LINE_CAPACITY": body["lines"], "CHANGEOVER": body["lines"],
                "PLANT_CAPACITY": body["plants"]}.get(lead["cause"]) or []
        body["lead"] = {"cause": lead["cause"], "share": lead["share"], "item": main[0]["name"] if main else None}
    return body


# Copy of dashboard/enterprise_views.material_affected_products (web SCOPE W3-0; parity-tested).
def material_affected_products(allocation: pd.DataFrame | None, scenario: str) -> int | None:
    """Distinct products with at least one week whose binding constraint is MATERIAL (W3-0 KPI)."""
    if allocation is None or "Binding_Constraint" not in allocation:
        return None
    rows = allocation[allocation.Scenario.eq(scenario) & allocation.Binding_Constraint.eq("MATERIAL")
                      & (pd.to_numeric(allocation.Unmet_Production_Qty, errors="coerce").fillna(0) > 1e-6)]
    return int(rows["Product Card Id"].astype(str).nunique())


def _enterprise_kpis(plan: LoadedPlan, scenario: str) -> dict[str, Any] | None:
    kpis = (plan.extra or {}).get("line_material_kpis")
    if kpis is None:
        return None
    row = kpis[(kpis.Aggregation_Level == "Scenario") & (kpis.Scenario == scenario)]
    if row.empty:
        return None
    fields = ("Material_Availability_Rate", "Line_Production_Utilization", "Changeover_Loss_Pct", "Unmet_Material_Qty",
              "Unmet_Line_Capacity_Qty", "Unmet_Changeover_Qty", "Planned_PO_Count", "Past_Due_Release_Count")
    return {f: scalar(row.iloc[0][f]) for f in fields} | {
        "Material_Affected_Products": material_affected_products(plan.outputs["allocation"], scenario)}


def _strip(plan: LoadedPlan, ranking: pd.DataFrame | None, summary: pd.DataFrame) -> list[dict[str, Any]]:
    counts = ranking[ranking.Risk_Category.eq("At Risk")].groupby("Scenario").size() if ranking is not None else {}
    items = []
    for name in stress_order(summary.Scenario):
        record = summary[summary.Scenario.eq(name)].iloc[0]
        items.append({"scenario": name, "at_risk": int(counts.get(name, 0)) if len(counts) else 0,
                      "rate": scalar(record.Demand_Fulfillment_Rate), "backlog": scalar(record.Ending_Backlog),
                      "bottleneck_weeks": int(record.Bottleneck_Plant_Weeks) if pd.notna(record.get("Bottleneck_Plant_Weeks")) else 0,
                      "rate_change": scalar(record.get("Demand_Fulfillment_Rate_Change")),
                      "backlog_change": scalar(record.get("Ending_Backlog_Change"))})
    return items


def overview(plan: LoadedPlan, scenario: str, thresholds: RiskThresholds | None = None) -> dict[str, Any]:
    """Everything the Overview page shows for one scenario."""
    performance = plan.outputs["performance"]
    summary = scenario_kpis(performance)
    if scenario not in set(summary.Scenario):
        raise KeyError(scenario)
    row = summary[summary.Scenario.eq(scenario)].iloc[0]
    weekly = performance[performance.Aggregation_Level.eq("Scenario × Week")
                         & performance.Scenario.eq(scenario)].sort_values("Order_Date")
    ranking = risk_ranking(plan, thresholds)
    plants = _plants(plan, scenario)
    current = ranking[ranking.Scenario.eq(scenario)] if ranking is not None else pd.DataFrame()

    tiles = []
    for column, better in KPI_TILES:
        change = row.get(column + "_Change") if scenario != "Baseline" else None
        trend = pd.to_numeric(weekly[column], errors="coerce").dropna().tolist() if column in weekly else []
        tiles.append({"metric": column, "better": better, "value": scalar(row[column]),
                      "change": scalar(change), "trend": [scalar(v) for v in trend]})

    heat = performance[performance.Aggregation_Level.eq("Scenario × Plant × Week") & performance.Scenario.eq(scenario)]
    top_risks = current[current.Risk_Category.isin(list(RISK_CATEGORIES))].head(5) if not current.empty else current
    return {
        "scenario": scenario,
        "alert": _alert(ranking, plants, scenario),
        "watch": int(current.Risk_Category.eq("Watch").sum()) if not current.empty else 0,
        "bottleneck_weeks": int(row.Bottleneck_Plant_Weeks) if pd.notna(row.get("Bottleneck_Plant_Weeks")) else 0,
        "custom_thresholds": thresholds is not None and not thresholds.is_default,
        "causes": main_causes(plan, scenario),
        "tiles": tiles,
        "enterprise_kpis": _enterprise_kpis(plan, scenario),
        "heatmap": records(heat.sort_values(["Plant_ID", "Order_Date"]),
                           ("Plant_ID", "Order_Date", "Capacity_Utilization", "Bottleneck_Plant_Weeks",
                            "Demand_Fulfillment_Rate", "Ending_Backlog")),
        "plants": [{"plant": str(r.Plant_ID), "utilization": scalar(r.Capacity_Utilization),
                    "weeks": int(r.Bottleneck_Weeks), "total": int(r.Plant_Weeks)}
                   for r in plants.sort_values("Plant_ID").itertuples(index=False)] if not plants.empty else [],
        "top_risks": [{"product_id": str(r["Product Card Id"]), "name": r["Product_Name"],
                       "category": r["Risk_Category"], "rate": scalar(r["Demand_Fulfillment_Rate"]),
                       "backlog": scalar(r["Ending_Backlog"])}
                      for _, r in top_risks.iterrows()],
        "strip": _strip(plan, ranking, summary),
        "weekly": records(weekly, ("Order_Date", "Ending_Inventory", "Ending_Backlog", "Lost_Sales_Qty")),
        "pools": records(plan.outputs["pools"][plan.outputs["pools"].Scenario.eq(scenario)], POOL_COLUMNS),
    }
