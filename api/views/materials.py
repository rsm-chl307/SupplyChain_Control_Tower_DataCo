"""Materials page view model (copied reading of dashboard/enterprise_views.render_materials_page and
dashboard/buyer_views: expedite suggestions D7, coverage weeks D8, supplier summary D9).

Display only: nothing here plans or changes a published result. "Add to countermeasures" only
records a lever in the session's countermeasure set; the simulation runs from the Scenarios page.
"""
from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import pandas as pd

from api.plan import LoadedPlan
from api.views.common import records, scalar
from api.views.countermeasures import add_lever, adjusted_open_pos, base_of, lever_count
from api.views.overview import material_affected_products
from api.views.thisweek import material_names

TOLERANCE = 1e-6
PLANNED_COLUMNS = ["Plant_ID", "Material_ID", "Material_Name", "Supplier", "Release_Week", "Arrival_Week",
                   "Net_Requirement_Qty", "MOQ", "Lot_Size", "Planned_PO_Qty", "Extra_Order_Qty", "Lead_Time_Weeks"]


class MaterialsError(ValueError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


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


RANGE_CHOICES = (1, 4, 8, 0)      # planning weeks from week 1; 0 = whole horizon
DEFAULT_RANGE = 1  # Owner 2026-12-16: one week by default; the user picks a longer range
STATUS_ORDER = ("URGENT", "EXPEDITE", "ORDER", "NONE")


def range_end(weeks, span: int) -> pd.Timestamp:
    """Last week of the range made of the first ``span`` planning weeks (0 or more than the horizon = all)."""
    ordered = sorted(pd.to_datetime(pd.Series(list(weeks))).unique())
    return pd.Timestamp(ordered[-1] if span <= 0 or span >= len(ordered) else ordered[span - 1])


def _master_maps(master: pd.DataFrame | None) -> tuple[dict, dict, dict, dict]:
    if master is None or master.empty:
        return {}, {}, {}, {}
    ids = master.Material_ID.astype(str)
    names = master.Material_Name if "Material_Name" in master else master.Material_ID
    units = master.Unit if "Unit" in master else pd.Series("", index=master.index)
    lead = master.Lead_Time_Weeks if "Lead_Time_Weeks" in master else pd.Series(pd.NA, index=master.index)
    return (dict(zip(ids, master.Supplier.astype(str))), dict(zip(ids, names.astype(str))),
            dict(zip(ids, units.fillna("").astype(str))), dict(zip(ids, lead)))


def _by_unit(quantities, materials, units: dict) -> dict[str, float]:
    """Quantities summed per material unit (a supplier may ship materials in different units)."""
    totals: dict[str, float] = {}
    for quantity, material in zip(quantities, materials):
        unit = units.get(str(material), "")
        totals[unit] = totals.get(unit, 0.0) + float(quantity)
    return {unit: round(value) for unit, value in sorted(totals.items())}


def supplier_overview(extra: dict, suggestions: pd.DataFrame, scenario: str, end: pd.Timestamp) -> pd.DataFrame:
    """Per supplier, for planning weeks up to ``end``: what to discuss with them and how urgent it is.

    Shortage weeks are distinct material-shortage weeks (material_results Shortage_Qty > 0) per plant;
    POs are planned purchase orders released in the range; expedite counts are the D7 suggestions whose
    shortage week is in the range; past due are past-due releases whose need week is in the range.
    Status: URGENT (past due or emergency order), EXPEDITE (pull-ins), ORDER (POs to release), NONE.
    """
    suppliers, names, units, lead = _master_maps(extra.get("material_master"))
    end = pd.Timestamp(end)
    materials = extra["material_results"]
    short = materials[materials.Scenario.eq(scenario) & (materials.Shortage_Qty > TOLERANCE)
                      & (pd.to_datetime(materials.Order_Date) <= end)].copy()
    short["Supplier"] = short.Material_ID.astype(str).map(suppliers)
    planned = extra.get("planned_purchase_orders")
    if planned is None:
        planned = pd.DataFrame(columns=["Scenario", "Material_ID", "Release_Week", "Planned_PO_Qty"])
    planned = planned[planned.Scenario.eq(scenario) & (pd.to_datetime(planned.Release_Week) <= end)].copy()
    planned["Supplier"] = planned.Material_ID.astype(str).map(suppliers)
    past = extra.get("past_due_releases")
    if past is None:
        past = pd.DataFrame(columns=["Scenario", "Material_ID", "Need_Week"])
    past = past[past.Scenario.eq(scenario) & (pd.to_datetime(past.Need_Week) <= end)].copy()
    past["Supplier"] = past.Material_ID.astype(str).map(suppliers)
    advice = suggestions[pd.to_datetime(suggestions.Shortage_Week) <= end].copy()
    advice["Supplier"] = advice.Material_ID.astype(str).map(suppliers)

    rows = []
    for name in sorted(set(suppliers.values())):
        own = sorted(m for m, s in suppliers.items() if s == name)
        leads = sorted({int(lead[m]) for m in own if pd.notna(lead.get(m))})
        mine = short[short.Supplier.eq(name)]
        weeks_by_plant = {str(plant): int(group.Order_Date.nunique())
                          for plant, group in mine.groupby(mine.Plant_ID.astype(str), sort=True)}
        pos = planned[planned.Supplier.eq(name)]
        pull = advice[advice.Supplier.eq(name) & advice.Action.eq("PULL_IN")]
        emergency = advice[advice.Supplier.eq(name) & advice.Action.eq("EMERGENCY")]
        expedite = advice[advice.Supplier.eq(name)]
        past_count = int(past.Supplier.eq(name).sum())
        status = ("URGENT" if past_count or len(emergency) else "EXPEDITE" if len(pull)
                  else "ORDER" if len(pos) else "NONE")
        rows.append({
            "Supplier": name,
            "Materials": [names.get(m, m) for m in own],
            "Lead_Time_Weeks": (f"{leads[0]}" if len(leads) == 1 else f"{leads[0]}–{leads[-1]}") if leads else "",
            "Shortage_By_Plant": weeks_by_plant,
            "First_Shortage_Week": pd.to_datetime(mine.Order_Date).min() if not mine.empty else pd.NaT,
            "PO_Count": int(len(pos)),
            "PO_Qty": _by_unit(pos.Planned_PO_Qty, pos.Material_ID, units),
            "Next_Release_Week": pd.to_datetime(pos.Release_Week).min() if not pos.empty else pd.NaT,
            "Pull_In_Count": int(len(pull)),
            "Emergency_Count": int(len(emergency)),
            "Expedite_Qty": _by_unit(expedite.Suggested_Qty, expedite.Material_ID, units),
            "Past_Due_Count": past_count,
            "Status": status,
        })
    columns = ["Supplier", "Materials", "Lead_Time_Weeks", "Shortage_By_Plant", "First_Shortage_Week", "PO_Count", "PO_Qty",
               "Next_Release_Week", "Pull_In_Count", "Emergency_Count", "Expedite_Qty", "Past_Due_Count", "Status"]
    frame = pd.DataFrame(rows, columns=columns)
    if frame.empty:
        return frame
    frame["_rank"] = frame.Status.map(STATUS_ORDER.index)
    frame["_first"] = frame.First_Shortage_Week.fillna(pd.Timestamp.max)
    return (frame.sort_values(["_rank", "_first", "Supplier"], kind="mergesort")
            .drop(columns=["_rank", "_first"]).reset_index(drop=True))


def order_schedule(extra: dict, scenario: str, end: pd.Timestamp) -> pd.DataFrame:
    """Planned purchase orders released up to ``end``, per supplier, material and release week."""
    suppliers, names, units, _ = _master_maps(extra.get("material_master"))
    columns = ["Supplier", "Material_ID", "Material_Name", "Unit", "Release_Week", "PO_Count", "Qty"]
    planned = extra.get("planned_purchase_orders")
    if planned is None or planned.empty:
        return pd.DataFrame(columns=columns)
    planned = planned[planned.Scenario.eq(scenario) & (pd.to_datetime(planned.Release_Week) <= pd.Timestamp(end))].copy()
    if planned.empty:
        return pd.DataFrame(columns=columns)
    planned["Material_ID"] = planned.Material_ID.astype(str)
    planned["Release_Week"] = pd.to_datetime(planned.Release_Week)
    grouped = (planned.groupby(["Material_ID", "Release_Week"], sort=True)
               .agg(PO_Count=("Planned_PO_Qty", "size"), Qty=("Planned_PO_Qty", "sum")).reset_index())
    grouped["Supplier"] = grouped.Material_ID.map(lambda m: suppliers.get(m, ""))
    grouped["Material_Name"] = grouped.Material_ID.map(lambda m: names.get(m, m))
    grouped["Unit"] = grouped.Material_ID.map(lambda m: units.get(m, ""))
    grouped["PO_Count"] = grouped.PO_Count.astype(int)
    grouped["Qty"] = grouped.Qty.astype(float)
    return grouped.sort_values(["Supplier", "Material_ID", "Release_Week"], kind="mergesort")[columns].reset_index(drop=True)


# ---------------------------------------------------------------- page

def _day(value) -> str | None:
    return None if pd.isna(value) else pd.Timestamp(value).strftime("%Y-%m-%d")


def _kpis(extra: dict, scenario: str, allocation: pd.DataFrame | None = None) -> dict[str, Any] | None:
    kpis = extra.get("line_material_kpis")
    if kpis is None:
        return None
    row = kpis[(kpis.Aggregation_Level == "Scenario") & (kpis.Scenario == scenario)]
    return None if row.empty else {k: scalar(v) for k, v in row.iloc[0].items()
                                   if k in ("Material_Availability_Rate", "Line_Production_Utilization",
                                            "Changeover_Loss_Pct", "Unmet_Material_Qty", "Unmet_Line_Capacity_Qty",
                                            "Unmet_Changeover_Qty", "Planned_PO_Count", "Past_Due_Release_Count")} \
        | {"Material_Affected_Products": material_affected_products(allocation, scenario)}


def materials(plan: LoadedPlan, scenario: str, supplier: str | None = None,
              plant: str | None = None, material: str | None = None, span: int = DEFAULT_RANGE) -> dict[str, Any]:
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
    weeks = sorted(pd.to_datetime(allocation[allocation.Scenario.eq(scenario)].Order_Date).unique())
    end = range_end(weeks, span)
    source = plan.source
    pos = adjusted_open_pos(open_purchase_orders(all_materials, source), (source or {}).get("config"), scenario)
    suggestions = expedite_suggestions(all_materials, pos, scenario)
    overview = supplier_overview(extra, suggestions, scenario, end)
    schedule = order_schedule(extra, scenario, end)
    coverage = coverage_weeks(all_materials, scenario)
    if chosen is not None:
        overview = overview[overview.Supplier.eq(supplier)]
        schedule = schedule[schedule.Supplier.eq(supplier)]
        suggestions = suggestions[suggestions.Material_ID.astype(str).isin(chosen)]
        coverage = coverage[coverage.Material_ID.astype(str).isin(chosen)]
    coverage = coverage.sort_values(["Coverage_Weeks", "Plant_ID", "Material_ID"], kind="mergesort")
    expedite = [{"Plant_ID": r.Plant_ID, "Material_ID": r.Material_ID, "Material": names.get(r.Material_ID, r.Material_ID),
                 "Supplier": suppliers.get(r.Material_ID, ""), "Shortage_Week": _day(r.Shortage_Week),
                 "Shortfall_Qty": round(r.Shortfall_Qty), "Action": r.Action, "PO_ID": r.PO_ID,
                 "PO_Qty": None if pd.isna(r.PO_Qty) else round(r.PO_Qty),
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
        view["Extra_Order_Qty"] = view.Planned_PO_Qty - view.Net_Requirement_Qty
        planned_rows = records(view, PLANNED_COLUMNS)
    past_rows: list[dict[str, Any]] = []
    if past is not None:
        view = past[past.Scenario == scenario].copy()
        view.insert(3, "Material_Name", view.Material_ID.astype(str).map(lambda m: names.get(m, m)))
        past_rows = records(view.drop(columns=[c for c in ("Run_ID", "Schema_Version", "Scenario") if c in view]))
    return {
        "scenario": scenario, "available": True, "supplier": supplier, "suppliers": supplier_names,
        "kpis": _kpis(extra, scenario, plan.outputs["allocation"]), "shortages": shortages,
        "range": {"span": span, "spans": list(RANGE_CHOICES), "start": _day(weeks[0]), "end": _day(end),
                  "weeks": [_day(w) for w in weeks if w <= end]},
        "supplier_overview": [{**r, "First_Shortage_Week": _day(r["First_Shortage_Week"]),
                               "Next_Release_Week": _day(r["Next_Release_Week"])} for r in overview.to_dict("records")],
        "order_schedule": [{**r, "Release_Week": _day(r["Release_Week"])} for r in schedule.to_dict("records")],
        "expedite": expedite, "coverage": cover,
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
