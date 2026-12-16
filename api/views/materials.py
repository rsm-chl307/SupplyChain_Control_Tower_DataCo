"""Materials page view model (copied reading of dashboard/enterprise_views.render_materials_page and
dashboard/buyer_views: expedite suggestions D7, coverage weeks D8, supplier summary D9).

Display only: nothing here plans or changes a published result. "Add to countermeasures" only
records a lever in the session's countermeasure set (the simulation itself arrives in W3).
"""
from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import pandas as pd

from api.plan import LoadedPlan
from api.views.common import records, scalar
from api.views.thisweek import material_names

TOLERANCE = 1e-6
SUFFIX = "_Countermeasures"
CM_KINDS = ("Extra_Line_Hours", "Extra_Plant_Capacity", "PO_Arrival_Changes", "Priority_Changes")
_IDENTITY = {"Extra_Line_Hours": ("Line_ID", "Week"), "Extra_Plant_Capacity": ("Plant_ID", "Week"),
             "PO_Arrival_Changes": ("PO_ID",), "Priority_Changes": ("Product_ID",)}
PLANNED_COLUMNS = ["Plant_ID", "Material_ID", "Material_Name", "Supplier", "Release_Week", "Arrival_Week",
                   "Net_Requirement_Qty", "Planned_PO_Qty", "Lead_Time_Weeks", "MOQ", "Lot_Size"]


class MaterialsError(ValueError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


# ---------------------------------------------------------------- countermeasure set (copied helpers)

def base_of(scenario: object) -> str | None:
    text = str(scenario)
    return text[: -len(SUFFIX)] if text.endswith(SUFFIX) and len(text) > len(SUFFIX) else None


def add_lever(state: dict, base: str, kind: str, record: dict) -> dict:
    """Add or replace one lever in the session's set (countermeasure_views.add_lever)."""
    cm = state.get("cm_set")
    if not isinstance(cm, dict) or not cm.get("base"):
        cm = {"base": base, "levers": {k: [] for k in CM_KINDS}}
        state["cm_set"] = cm
    levers = cm["levers"].setdefault(kind, [])
    identity = tuple(record[f] for f in _IDENTITY[kind])
    levers[:] = [row for row in levers if tuple(row[f] for f in _IDENTITY[kind]) != identity] + [dict(record)]
    return cm


def lever_count(cm: dict | None) -> int:
    return 0 if not cm else sum(len(rows) for rows in cm["levers"].values())


def adjusted_open_pos(pos: pd.DataFrame, config: dict | None, scenario: str) -> pd.DataFrame:
    if config is None or base_of(scenario) is None:
        return pos
    definition = next((d for d in config.get("scenarios", []) if d.get("Scenario") == scenario), None)
    changes = (definition or {}).get("Countermeasures", {}).get("PO_Arrival_Changes", [])
    if not changes or pos.empty:
        return pos
    result = pos.copy()
    for change in changes:
        result.loc[result.PO_ID.astype(str).eq(str(change["PO_ID"])), "Arrival_Week"] = pd.Timestamp(change["New_Week"])
    return result


# ---------------------------------------------------------------- buyer rules (copied D7–D9)

def open_purchase_orders(material_results: pd.DataFrame, source: dict | None) -> pd.DataFrame:
    columns = ["PO_ID", "Plant_ID", "Material_ID", "Arrival_Week", "PO_Qty"]
    if source and source.get("config", {}).get("files", {}).get("open_purchase_orders"):
        try:
            from src.csv_planning_inputs import load_csv_planning_inputs
            bundle = load_csv_planning_inputs(source["config"], Path(source["inputs_dir"]))
            pos = bundle.line_material.open_pos if bundle.line_material is not None else None
            if pos is not None:
                frame = pos.rename(columns={"Order_Date": "Arrival_Week"})[columns].copy()
                frame["Plant_ID"] = frame.Plant_ID.astype(str)
                frame["Material_ID"] = frame.Material_ID.astype(str)
                frame["Arrival_Week"] = pd.to_datetime(frame.Arrival_Week)
                return frame.reset_index(drop=True)
        except Exception:  # noqa: BLE001 - fall back to the published receipts below
            pass
    receipts = material_results[material_results.Open_PO_Receipts > TOLERANCE]
    receipts = receipts.groupby(["Plant_ID", "Material_ID", "Order_Date"], as_index=False).Open_PO_Receipts.first()
    return pd.DataFrame({"PO_ID": "—", "Plant_ID": receipts.Plant_ID.astype(str),
                         "Material_ID": receipts.Material_ID.astype(str),
                         "Arrival_Week": pd.to_datetime(receipts.Order_Date), "PO_Qty": receipts.Open_PO_Receipts},
                        columns=columns)


def expedite_suggestions(material_results: pd.DataFrame, open_pos: pd.DataFrame, scenario: str) -> pd.DataFrame:
    rows = material_results[material_results.Scenario.eq(scenario) & (material_results.Shortage_Qty > TOLERANCE)]
    rows = rows.sort_values(["Plant_ID", "Material_ID", "Order_Date"], kind="mergesort")
    pos = open_pos.sort_values(["Arrival_Week", "PO_ID"], kind="mergesort")
    out = []
    used: set[tuple[str, str, str]] = set()
    for row in rows.itertuples(index=False):
        week = pd.Timestamp(row.Order_Date)
        later = pos[pos.Plant_ID.eq(str(row.Plant_ID)) & pos.Material_ID.eq(str(row.Material_ID)) & (pos.Arrival_Week > week)]
        later = later[[(str(row.Plant_ID), str(row.Material_ID), str(po_id)) not in used for po_id in later.PO_ID]]
        base = {"Plant_ID": str(row.Plant_ID), "Material_ID": str(row.Material_ID), "Shortage_Week": week,
                "Shortfall_Qty": float(row.Shortage_Qty)}
        if later.empty:
            out.append({**base, "Action": "EMERGENCY", "PO_ID": "", "PO_Qty": None, "PO_Arrival_Week": pd.NaT,
                        "Suggested_Qty": float(row.Shortage_Qty), "Weeks_Earlier": None})
        else:
            po = later.iloc[0]
            used.add((str(row.Plant_ID), str(row.Material_ID), str(po.PO_ID)))
            out.append({**base, "Action": "PULL_IN", "PO_ID": str(po.PO_ID), "PO_Qty": float(po.PO_Qty),
                        "PO_Arrival_Week": pd.Timestamp(po.Arrival_Week),
                        "Suggested_Qty": min(float(po.PO_Qty), float(row.Shortage_Qty)),
                        "Weeks_Earlier": int((pd.Timestamp(po.Arrival_Week) - week).days // 7)})
    return pd.DataFrame(out, columns=["Plant_ID", "Material_ID", "Shortage_Week", "Shortfall_Qty", "Action", "PO_ID",
                                      "PO_Qty", "PO_Arrival_Week", "Suggested_Qty", "Weeks_Earlier"])


def coverage_weeks(material_results: pd.DataFrame, scenario: str) -> pd.DataFrame:
    rows = material_results[material_results.Scenario.eq(scenario)].sort_values(
        ["Plant_ID", "Material_ID", "Order_Date"], kind="mergesort")
    out = []
    for (plant, material), group in rows.groupby(["Plant_ID", "Material_ID"], sort=True):
        on_hand = float(group.Beginning_Stock.iloc[0])
        projection = on_hand + group.Open_PO_Receipts.cumsum() - group.Requirement_Qty.cumsum()
        below = projection < -TOLERANCE
        horizon = len(group)
        covered = int(below.values.argmax()) if below.any() else horizon
        out.append({"Plant_ID": str(plant), "Material_ID": str(material), "On_Hand": on_hand,
                    "Open_PO_Qty": float(group.Open_PO_Receipts.sum()), "Coverage_Weeks": covered,
                    "Horizon_Weeks": horizon,
                    "First_Uncovered_Week": pd.Timestamp(group.Order_Date.iloc[covered]) if covered < horizon else pd.NaT})
    return pd.DataFrame(out, columns=["Plant_ID", "Material_ID", "On_Hand", "Open_PO_Qty", "Coverage_Weeks",
                                      "Horizon_Weeks", "First_Uncovered_Week"])


def supplier_of(master: pd.DataFrame | None) -> dict[str, str]:
    if master is None or master.empty:
        return {}
    return dict(zip(master.Material_ID.astype(str), master.Supplier.astype(str)))


def supplier_summary(extra: dict, suggestions: pd.DataFrame, scenario: str, first_week: pd.Timestamp) -> pd.DataFrame:
    suppliers = supplier_of(extra.get("material_master"))
    materials = extra["material_results"]
    shortages = materials[materials.Scenario.eq(scenario) & (materials.Shortage_Qty > TOLERANCE)]
    planned = extra.get("planned_purchase_orders", pd.DataFrame(columns=["Scenario", "Release_Week", "Supplier"]))
    release = planned[planned.Scenario.eq(scenario) & (pd.to_datetime(planned.Release_Week) <= first_week)]
    names = sorted(set(suppliers.values()))
    summary = pd.DataFrame({
        "Supplier": names,
        "Materials": [sum(1 for s in suppliers.values() if s == name) for name in names],
        "Shortage_Weeks": [int(shortages.Material_ID.astype(str).map(suppliers).eq(name).sum()) for name in names],
        "POs_To_Release": [int(release.Supplier.astype(str).eq(name).sum()) for name in names],
        "Expedite_Suggestions": [int(suggestions.Material_ID.map(suppliers).eq(name).sum()) for name in names],
    })
    return summary.sort_values(["Shortage_Weeks", "Expedite_Suggestions", "POs_To_Release", "Supplier"],
                               ascending=[False, False, False, True], kind="mergesort").reset_index(drop=True)


# ---------------------------------------------------------------- page

def _day(value) -> str | None:
    return None if pd.isna(value) else pd.Timestamp(value).strftime("%Y-%m-%d")


def _kpis(extra: dict, scenario: str) -> dict[str, Any] | None:
    kpis = extra.get("line_material_kpis")
    if kpis is None:
        return None
    row = kpis[(kpis.Aggregation_Level == "Scenario") & (kpis.Scenario == scenario)]
    return None if row.empty else {k: scalar(v) for k, v in row.iloc[0].items()
                                   if k in ("Material_Availability_Rate", "Line_Production_Utilization",
                                            "Changeover_Loss_Pct", "Unmet_Material_Qty", "Unmet_Line_Capacity_Qty",
                                            "Unmet_Changeover_Qty", "Planned_PO_Count", "Past_Due_Release_Count")}


def materials(plan: LoadedPlan, scenario: str, supplier: str | None = None,
              plant: str | None = None, material: str | None = None) -> dict[str, Any]:
    if scenario not in set(plan.outputs["allocation"].Scenario):
        raise KeyError(scenario)
    extra = plan.extra
    if extra is None or "material_results" not in extra or extra["material_results"].empty:
        return {"scenario": scenario, "available": False}
    names = material_names(extra)
    suppliers = supplier_of(extra.get("material_master"))
    supplier_names = sorted(set(suppliers.values()))
    if supplier is not None and supplier not in supplier_names:
        raise MaterialsError("SUPPLIER_UNKNOWN")
    master = extra["material_master"].set_index(extra["material_master"].Material_ID.astype(str)) \
        if "material_master" in extra else None
    all_materials = extra["material_results"]
    scoped = all_materials[all_materials.Scenario == scenario]
    states = plan.outputs["allocation"]
    states = states[states.Scenario.eq(scenario)]
    planned = extra.get("planned_purchase_orders")
    past = extra.get("past_due_releases")
    chosen = None
    if supplier is not None:
        chosen = {m for m, s in suppliers.items() if s == supplier}
        scoped = scoped[scoped.Material_ID.astype(str).isin(chosen)]
        constraint = states.get("Binding_Constraint", pd.Series(index=states.index, dtype=str))
        states = states[~(constraint == "MATERIAL") | states.Binding_Detail.astype(str).isin(chosen)]
        planned = planned[planned.Material_ID.astype(str).isin(chosen)] if planned is not None else None
        past = past[past.Material_ID.astype(str).isin(chosen)] if past is not None else None

    constraint = states.get("Binding_Constraint", pd.Series(index=states.index, dtype=str))
    short = states[(constraint == "MATERIAL") & (states.Unmet_Production_Qty > TOLERANCE)]
    shortages = []
    for (plant_id, material_id), group in short.groupby(["Plant_ID", "Binding_Detail"]):
        weeks = sorted(pd.to_datetime(group.Order_Date).dt.strftime("%Y-%m-%d").unique())
        known = master is not None and str(material_id) in master.index
        shortages.append({"Plant_ID": str(plant_id), "Material_ID": str(material_id),
                          "Material_Name": names.get(str(material_id), str(material_id)),
                          "Supplier": str(master.loc[str(material_id), "Supplier"]) if known else "",
                          "Lead_Time_Weeks": int(master.loc[str(material_id), "Lead_Time_Weeks"]) if known else None,
                          "Shortage_Weeks": f"{weeks[0]} – {weeks[-1]} ({len(weeks)})",
                          "Unmet_Production_Qty": float(group.Unmet_Production_Qty.sum()),
                          "Affected_Products": ", ".join(sorted(group["Product Name"].unique()))})
    shortages.sort(key=lambda r: -r["Unmet_Production_Qty"])

    # Buyer sections (expedite and coverage use all material results, filtered by supplier for display).
    allocation = plan.outputs["allocation"]
    first_week = pd.to_datetime(allocation[allocation.Scenario.eq(scenario)].Order_Date).min()
    source = plan.source
    pos = adjusted_open_pos(open_purchase_orders(all_materials, source), (source or {}).get("config"), scenario)
    suggestions = expedite_suggestions(all_materials, pos, scenario)
    summary = supplier_summary(extra, suggestions, scenario, first_week)
    coverage = coverage_weeks(all_materials, scenario)
    if chosen is not None:
        summary = summary[summary.Supplier.eq(supplier)]
        suggestions = suggestions[suggestions.Material_ID.astype(str).isin(chosen)]
        coverage = coverage[coverage.Material_ID.astype(str).isin(chosen)]
    coverage = coverage.sort_values(["Coverage_Weeks", "Plant_ID", "Material_ID"], kind="mergesort")
    expedite = [{"Plant_ID": r.Plant_ID, "Material_ID": r.Material_ID, "Material": names.get(r.Material_ID, r.Material_ID),
                 "Supplier": suppliers.get(r.Material_ID, ""), "Shortage_Week": _day(r.Shortage_Week),
                 "Shortfall_Qty": round(r.Shortfall_Qty), "Action": r.Action, "PO_ID": r.PO_ID,
                 "PO_Arrival_Week": _day(r.PO_Arrival_Week), "Weeks_Earlier": None if pd.isna(r.Weeks_Earlier) else int(r.Weeks_Earlier),
                 "Suggested_Qty": round(r.Suggested_Qty)} for r in suggestions.itertuples(index=False)]
    cover = [{"Plant_ID": r.Plant_ID, "Material_ID": r.Material_ID, "Material": names.get(r.Material_ID, r.Material_ID),
              "Supplier": suppliers.get(r.Material_ID, ""), "On_Hand": round(r.On_Hand), "Open_PO_Qty": round(r.Open_PO_Qty),
              "Coverage_Weeks": int(r.Coverage_Weeks), "Horizon_Weeks": int(r.Horizon_Weeks),
              "First_Uncovered_Week": _day(r.First_Uncovered_Week)} for r in coverage.itertuples(index=False)]

    # Timeline for one plant · material (default: the first shortage key, as in Streamlit).
    keys = sorted({(str(p), str(m)) for p, m in scoped[["Plant_ID", "Material_ID"]].drop_duplicates().itertuples(index=False, name=None)})
    flagged = {(s["Plant_ID"], s["Material_ID"]) for s in shortages}
    key = (str(plant), str(material)) if plant is not None and material is not None else None
    if key not in keys:
        key = next((k for k in keys if k in flagged), keys[0] if keys else None)
    timeline = None
    if key is not None:
        one = scoped[(scoped.Plant_ID.astype(str) == key[0]) & (scoped.Material_ID.astype(str) == key[1])]
        timeline = {"plant": key[0], "material": key[1], "name": names.get(key[1], key[1]),
                    "unit": str(master.loc[key[1], "Unit"]) if master is not None and key[1] in master.index else "",
                    "rows": records(one.sort_values("Order_Date"), ["Order_Date", "Requirement_Qty", "Available_Qty",
                                                                    "Ending_Stock", "Safety_Stock", "Open_PO_Receipts",
                                                                    "Planned_PO_Receipts"])}

    planned_rows: list[dict[str, Any]] = []
    if planned is not None:
        view = planned[planned.Scenario == scenario].copy()
        view["Material_Name"] = view.Material_ID.astype(str).map(lambda m: names.get(m, m))
        planned_rows = records(view, PLANNED_COLUMNS)
    past_rows: list[dict[str, Any]] = []
    if past is not None:
        view = past[past.Scenario == scenario].copy()
        view.insert(3, "Material_Name", view.Material_ID.astype(str).map(lambda m: names.get(m, m)))
        past_rows = records(view.drop(columns=[c for c in ("Run_ID", "Schema_Version", "Scenario") if c in view]))
    return {
        "scenario": scenario, "available": True, "supplier": supplier, "suppliers": supplier_names,
        "kpis": _kpis(extra, scenario), "shortages": shortages,
        "supplier_summary": records(summary), "expedite": expedite, "coverage": cover,
        "keys": [{"plant": p, "material": m, "name": names.get(m, m), "short": (p, m) in flagged} for p, m in keys],
        "timeline": timeline, "planned": planned_rows, "past_due": past_rows,
    }


def add_pull_in(plan: LoadedPlan, state: dict, scenario: str, po_id: str, week: str) -> dict[str, Any]:
    """Record one pull-in suggestion as a countermeasure lever (PO_Arrival_Changes); emergency orders cannot."""
    view = materials(plan, scenario)
    if not view.get("available"):
        raise MaterialsError("NO_MATERIALS")
    match = next((r for r in view["expedite"] if r["Action"] == "PULL_IN" and r["PO_ID"] == po_id
                  and r["PO_ID"] not in ("", "—") and r["Shortage_Week"] == week), None)
    if match is None:
        raise MaterialsError("SUGGESTION_UNKNOWN")
    cm = add_lever(state, base_of(scenario) or scenario, "PO_Arrival_Changes", {"PO_ID": po_id, "New_Week": week})
    return {"base": cm["base"], "count": lever_count(cm), "levers": copy.deepcopy(cm["levers"])}
