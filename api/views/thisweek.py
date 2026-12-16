"""This week page view model (copied reading of dashboard/action_views.action_list, WP-3).

Display only: every figure is a published engine value, or a sum / count of them. Cause texts are
returned as codes plus a detail name; the web app words them with the Streamlit locale keys.
"""
from __future__ import annotations

from typing import Any

import pandas as pd

from api.plan import LoadedPlan
from api.views.common import scalar
from api.views.overview import TOLERANCE, _short_rows

WINDOW_CHOICES = (2, 4, 8)
DEFAULT_WINDOW = 4
GROUPS = ("release", "expedite", "short", "bottleneck")
LINE_CAUSES = ("MATERIAL", "LINE_CAPACITY", "CHANGEOVER")   # worded with reason.<cause> and a detail


def material_names(extra: dict | None) -> dict[str, str]:
    master = (extra or {}).get("material_master")
    if master is None or master.empty:
        return {}
    return dict(zip(master.Material_ID.astype(str), master.Material_Name))


def line_names(extra: dict | None) -> dict[str, str]:
    master = (extra or {}).get("line_master")
    if master is None or master.empty:
        return {}
    return dict(zip(master.Line_ID.astype(str), master.Line_Name))


def cause_of(cause: str, detail: str, extra: dict | None) -> dict[str, str]:
    """{cause, detail}: detail is the material name for MATERIAL, the line id for line causes, else ''."""
    if cause in LINE_CAUSES:
        return {"cause": cause, "detail": material_names(extra).get(detail, detail) if cause == "MATERIAL" else detail}
    return {"cause": cause, "detail": ""}


def planning_weeks(allocation: pd.DataFrame, scenario: str) -> list[pd.Timestamp]:
    return sorted(pd.to_datetime(allocation[allocation.Scenario.eq(scenario)].Order_Date).unique())


def _date(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series).dt.strftime("%Y-%m-%d")


def action_groups(plan: LoadedPlan, scenario: str, window: int) -> dict[str, list[dict[str, Any]]]:
    """The four groups; each row has an Item_ID used for the done marks."""
    outputs, extra = plan.outputs, plan.extra
    allocation = outputs["allocation"]
    weeks = planning_weeks(allocation, scenario)
    first, horizon = weeks[0], set(weeks[:window])
    names = material_names(extra)
    groups: dict[str, list[dict[str, Any]]] = {}

    if extra and "planned_purchase_orders" in extra:
        planned = extra["planned_purchase_orders"]
        planned = planned[planned.Scenario.eq(scenario) & (pd.to_datetime(planned.Release_Week) <= first)]
        planned = planned.sort_values(["Release_Week", "Plant_ID", "Material_ID"], kind="mergesort")
        groups["release"] = [
            {"Item_ID": str(row.Planned_PO_ID), "Plant": str(row.Plant_ID),
             "Material": names.get(str(row.Material_ID), str(row.Material_ID)), "Supplier": str(row.Supplier),
             "Quantity": scalar(round(float(row.Planned_PO_Qty))),
             "Arrival_Week": pd.Timestamp(row.Arrival_Week).strftime("%Y-%m-%d")}
            for row in planned.itertuples(index=False)]
    if extra and "past_due_releases" in extra:
        past = extra["past_due_releases"]
        past = past[past.Scenario.eq(scenario)].sort_values(["Need_Week", "Plant_ID", "Material_ID"], kind="mergesort")
        groups["expedite"] = [
            {"Item_ID": f"{row.Plant_ID}|{row.Material_ID}|{pd.Timestamp(row.Need_Week):%Y-%m-%d}",
             "Plant": str(row.Plant_ID), "Material": names.get(str(row.Material_ID), str(row.Material_ID)),
             "Supplier": str(row.Supplier), "Need_Week": pd.Timestamp(row.Need_Week).strftime("%Y-%m-%d"),
             "Quantity": scalar(round(float(row.Shortfall_Qty))), "Lead_Time": int(row.Lead_Time_Weeks)}
            for row in past.itertuples(index=False)]

    rows = allocation[allocation.Scenario.eq(scenario)].copy()
    rows["Order_Date"] = pd.to_datetime(rows.Order_Date)
    rows = rows[rows.Order_Date.isin(horizon)
                & (pd.to_numeric(rows.Current_Unfulfilled_Qty, errors="coerce").fillna(0) > TOLERANCE)]
    causes = _short_rows(allocation, outputs["pools"], scenario)
    causes["Order_Date"] = pd.to_datetime(causes.Order_Date)
    short = []
    for (plant, product), group in rows.groupby([rows.Plant_ID.astype(str), rows["Product Card Id"].astype(str)], sort=False):
        own = causes[causes.Plant_ID.astype(str).eq(plant) & causes["Product Card Id"].astype(str).eq(product)
                     & causes.Order_Date.isin(horizon)]
        if own.empty:
            cause = {"cause": "none_in_window", "detail": ""}
        else:
            main = own.sort_values(["Unmet_Production_Qty", "Order_Date"], ascending=[False, True], kind="mergesort").iloc[0]
            cause = cause_of(str(main.Cause), str(main.Cause_Detail), extra)
        short.append({"Item_ID": f"{plant}|{product}", "Product": f"{group['Product Name'].iloc[0]} ({product})",
                      "Plant": plant, "First_Short_Week": group.Order_Date.min().strftime("%Y-%m-%d"),
                      "Quantity": round(float(group.Current_Unfulfilled_Qty.sum())), "Cause": cause})
    groups["short"] = sorted(short, key=lambda r: (r["First_Short_Week"], -r["Quantity"]))

    if extra and "line_results" in extra:
        lines = extra["line_results"]
        lines = lines[lines.Scenario.eq(scenario) & lines.Line_Constrained.astype(bool)
                      & pd.to_datetime(lines.Order_Date).isin(horizon)]
        lines = lines.sort_values(["Order_Date", "Plant_ID", "Line_ID"], kind="mergesort")
        labels = line_names(extra)
        groups["bottleneck"] = [
            {"Item_ID": f"{row.Line_ID}|{pd.Timestamp(row.Order_Date):%Y-%m-%d}",
             "Line": f"{labels.get(str(row.Line_ID), str(row.Line_ID))} ({row.Line_ID})", "Plant": str(row.Plant_ID),
             "Week": pd.Timestamp(row.Order_Date).strftime("%Y-%m-%d"),
             "Hours_Used": round(float(row.Production_Hours + row.Changeover_Hours), 1),
             "Available_Hours": round(float(row.Available_Hours), 1)}
            for row in lines.itertuples(index=False)]
    return {group: groups[group] for group in GROUPS if group in groups}


def done_marks(session_data: dict) -> set[tuple[str, str, str, str]]:
    return session_data.setdefault("action_done", set())


def this_week(plan: LoadedPlan, scenario: str, window: int, done: set) -> dict[str, Any]:
    if scenario not in set(plan.outputs["allocation"].Scenario):
        raise KeyError(scenario)
    if window not in WINDOW_CHOICES:
        raise ValueError("window")
    weeks = planning_weeks(plan.outputs["allocation"], scenario)
    groups = action_groups(plan, scenario, window)
    scope = (plan.run_id, scenario)
    out = []
    for group, rows in groups.items():
        for row in rows:
            row["Done"] = (*scope, group, row["Item_ID"]) in done
        out.append({"group": group, "rows": rows, "count": len(rows), "open": sum(not r["Done"] for r in rows)})
    return {"scenario": scenario, "first_week": weeks[0].strftime("%Y-%m-%d"), "window": window,
            "windows": list(WINDOW_CHOICES), "line_model": bool(plan.extra and "planned_purchase_orders" in plan.extra),
            "groups": out}
