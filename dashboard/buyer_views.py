"""Buyer views (docs/planner_buyer_usability/SCOPE.md WP-4, decisions D7–D9).

* D7 Expedite suggestions — advisory only. For each material shortage week (material_results
  Shortage_Qty > 0) take the earliest open purchase order of the same plant and material that
  arrives after that week and suggest pulling in min(PO quantity, shortfall) to the shortage
  week. With no such PO, suggest an emergency order of the shortfall, marked "inside lead time".
* D8 Coverage weeks — on-hand stock plus open POs (no planned POs) against the weekly material
  requirement, counted until the projection first falls below zero; per plant and material.
* D9 Supplier grouping — a supplier filter and a per-supplier summary.

Display only: nothing here plans or changes a published result.
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from dashboard import enterprise_views
from dashboard.i18n import t

TOLERANCE = 1e-6


# ---------------------------------------------------------------- open purchase orders

def open_purchase_orders(material_results: pd.DataFrame, source: dict | None) -> pd.DataFrame:
    """Open POs (PO_ID, Plant_ID, Material_ID, Arrival_Week, PO_Qty).

    Read through the canonical loader from the run's inputs when they are known; otherwise the
    published Open_PO_Receipts are used, one row per plant, material and week, without a PO number.
    """
    columns = ["PO_ID", "Plant_ID", "Material_ID", "Arrival_Week", "PO_Qty"]
    if source and source.get("config", {}).get("files", {}).get("open_purchase_orders"):
        try:
            from src.csv_planning_inputs import load_csv_planning_inputs
            from pathlib import Path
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


# ---------------------------------------------------------------- D7 expedite suggestions

def expedite_suggestions(material_results: pd.DataFrame, open_pos: pd.DataFrame, scenario: str) -> pd.DataFrame:
    """One row per plant, material and shortage week (rule D7).

    Owner decision 2026-12-14: each open PO is suggested at most once. Shortage weeks are taken
    in date order; each takes the earliest later-arriving PO not yet suggested, else EMERGENCY.
    """
    rows = material_results[material_results.Scenario.eq(scenario) & (material_results.Shortage_Qty > TOLERANCE)]
    rows = rows.sort_values(["Plant_ID", "Material_ID", "Order_Date"], kind="mergesort")
    pos = open_pos.sort_values(["Arrival_Week", "PO_ID"], kind="mergesort")
    records = []
    used: set[tuple[str, str, str]] = set()
    for row in rows.itertuples(index=False):
        week = pd.Timestamp(row.Order_Date)
        later = pos[pos.Plant_ID.eq(str(row.Plant_ID)) & pos.Material_ID.eq(str(row.Material_ID)) & (pos.Arrival_Week > week)]
        later = later[[(str(row.Plant_ID), str(row.Material_ID), str(po_id)) not in used for po_id in later.PO_ID]]
        base = {"Plant_ID": str(row.Plant_ID), "Material_ID": str(row.Material_ID), "Shortage_Week": week,
                "Shortfall_Qty": float(row.Shortage_Qty)}
        if later.empty:
            records.append({**base, "Action": "EMERGENCY", "PO_ID": "", "PO_Qty": None, "PO_Arrival_Week": pd.NaT,
                            "Suggested_Qty": float(row.Shortage_Qty), "Weeks_Earlier": None})
        else:
            po = later.iloc[0]
            used.add((str(row.Plant_ID), str(row.Material_ID), str(po.PO_ID)))
            records.append({**base, "Action": "PULL_IN", "PO_ID": str(po.PO_ID), "PO_Qty": float(po.PO_Qty),
                            "PO_Arrival_Week": pd.Timestamp(po.Arrival_Week),
                            "Suggested_Qty": min(float(po.PO_Qty), float(row.Shortage_Qty)),
                            "Weeks_Earlier": int((pd.Timestamp(po.Arrival_Week) - week).days // 7)})
    return pd.DataFrame(records, columns=["Plant_ID", "Material_ID", "Shortage_Week", "Shortfall_Qty", "Action", "PO_ID",
                                          "PO_Qty", "PO_Arrival_Week", "Suggested_Qty", "Weeks_Earlier"])


# ---------------------------------------------------------------- D8 coverage weeks

def coverage_weeks(material_results: pd.DataFrame, scenario: str) -> pd.DataFrame:
    """Weeks covered by on-hand stock plus open POs against the weekly requirement (rule D8)."""
    rows = material_results[material_results.Scenario.eq(scenario)].sort_values(
        ["Plant_ID", "Material_ID", "Order_Date"], kind="mergesort")
    records = []
    for (plant, material), group in rows.groupby(["Plant_ID", "Material_ID"], sort=True):
        on_hand = float(group.Beginning_Stock.iloc[0])
        projection = on_hand + group.Open_PO_Receipts.cumsum() - group.Requirement_Qty.cumsum()
        below = projection < -TOLERANCE
        horizon = len(group)
        covered = int(below.values.argmax()) if below.any() else horizon
        records.append({"Plant_ID": str(plant), "Material_ID": str(material), "On_Hand": on_hand,
                        "Open_PO_Qty": float(group.Open_PO_Receipts.sum()), "Coverage_Weeks": covered,
                        "Horizon_Weeks": horizon,
                        "First_Uncovered_Week": pd.Timestamp(group.Order_Date.iloc[covered]) if covered < horizon else pd.NaT})
    return pd.DataFrame(records, columns=["Plant_ID", "Material_ID", "On_Hand", "Open_PO_Qty", "Coverage_Weeks",
                                          "Horizon_Weeks", "First_Uncovered_Week"])


# ---------------------------------------------------------------- D9 suppliers

def supplier_of(master: pd.DataFrame | None) -> dict[str, str]:
    if master is None or master.empty:
        return {}
    return dict(zip(master.Material_ID.astype(str), master.Supplier.astype(str)))


def supplier_summary(extra: dict, suggestions: pd.DataFrame, scenario: str, first_week: pd.Timestamp) -> pd.DataFrame:
    """Per supplier: shortage weeks, purchase orders to release this week, expedite suggestions."""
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


# ---------------------------------------------------------------- rendering

def _date(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series).dt.strftime("%Y-%m-%d").fillna("—")


def supplier_filter(extra: dict) -> str | None:
    """Supplier filter at the top of the Materials page; None = all suppliers."""
    names = sorted(set(supplier_of(extra.get("material_master")).values()))
    if not names:
        return None
    choice = st.selectbox(t("buy.supplier_filter"), [None, *names], key="risk_supplier_filter",
                          format_func=lambda value: t("buy.all_suppliers") if value is None else value)
    return choice


def render_buyer_sections(run: dict, extra: dict, scenario: str, supplier: str | None, display_dataframe) -> None:
    """Supplier summary, expedite suggestions and coverage weeks (Materials page)."""
    materials = extra["material_results"]
    names = enterprise_views._material_names(extra)
    suppliers = supplier_of(extra.get("material_master"))
    allocation = run["outputs"]["allocation"]
    first_week = pd.to_datetime(allocation[allocation.Scenario.eq(scenario)].Order_Date).min()
    source = st.session_state.get(enterprise_views.SOURCE_KEY)
    pos = open_purchase_orders(materials, source)
    from dashboard import countermeasure_views
    pos = countermeasure_views.adjusted_open_pos(pos, (source or {}).get("config"), scenario)
    suggestions = expedite_suggestions(materials, pos, scenario)

    def keep(frame: pd.DataFrame) -> pd.DataFrame:
        if supplier is None or frame.empty:
            return frame
        return frame[frame.Material_ID.astype(str).map(suppliers).eq(supplier)]

    st.markdown(f"#### {t('buy.summary_title')}")
    st.caption(t("buy.summary_caption"))
    summary = supplier_summary(extra, suggestions, scenario, first_week)
    if supplier is not None:
        summary = summary[summary.Supplier.eq(supplier)]
    display_dataframe(summary.rename(columns={c: t(f"buy.col.{c}") for c in summary.columns}), hide_index=True,
                      width="stretch")

    st.markdown(f"#### {t('buy.expedite_title')}")
    st.caption(t("buy.expedite_caption"))
    view = keep(suggestions)
    if view.empty:
        st.success(t("buy.expedite_none"))
    else:
        table = pd.DataFrame({
            t("buy.col.Plant_ID"): view.Plant_ID,
            t("buy.col.Material"): view.Material_ID.map(lambda m: names.get(m, m)),
            t("buy.col.Supplier"): view.Material_ID.map(lambda m: suppliers.get(m, "")),
            t("buy.col.Shortage_Week"): _date(view.Shortage_Week),
            t("buy.col.Shortfall_Qty"): view.Shortfall_Qty.round(0),
            t("buy.col.Suggestion"): [t(f"buy.action.{row.Action}", po=row.PO_ID or "—",
                                        weeks=row.Weeks_Earlier if row.Weeks_Earlier is not None else "",
                                        arrival=pd.Timestamp(row.PO_Arrival_Week).strftime("%Y-%m-%d")
                                        if pd.notna(row.PO_Arrival_Week) else "")
                                      for row in view.itertuples(index=False)],
            t("buy.col.Suggested_Qty"): view.Suggested_Qty.round(0),
        })
        display_dataframe(table, hide_index=True, width="stretch")
        st.caption(t("buy.expedite_note"))
        _add_to_countermeasures(view, names, scenario)

    st.markdown(f"#### {t('buy.coverage_title')}")
    st.caption(t("buy.coverage_caption"))
    coverage = keep(coverage_weeks(materials, scenario))
    if not coverage.empty:
        coverage = coverage.sort_values(["Coverage_Weeks", "Plant_ID", "Material_ID"], kind="mergesort")
        table = pd.DataFrame({
            t("buy.col.Plant_ID"): coverage.Plant_ID,
            t("buy.col.Material"): coverage.Material_ID.map(lambda m: names.get(m, m)),
            t("buy.col.Supplier"): coverage.Material_ID.map(lambda m: suppliers.get(m, "")),
            t("buy.col.On_Hand"): coverage.On_Hand.round(0),
            t("buy.col.Open_PO_Qty"): coverage.Open_PO_Qty.round(0),
            t("buy.col.Coverage_Weeks"): [t("buy.coverage_all", n=row.Horizon_Weeks) if row.Coverage_Weeks >= row.Horizon_Weeks
                                          else str(row.Coverage_Weeks) for row in coverage.itertuples(index=False)],
            t("buy.col.First_Uncovered_Week"): _date(coverage.First_Uncovered_Week),
        })
        display_dataframe(table, hide_index=True, width="stretch")


def _add_to_countermeasures(view: pd.DataFrame, names: dict, scenario: str) -> None:
    """D7: a pull-in suggestion can be added to the WP-2 countermeasure set (lever b); emergency orders cannot."""
    from dashboard import countermeasure_views
    pull_ins = view[view.Action.eq("PULL_IN") & view.PO_ID.ne("—") & view.PO_ID.ne("")]
    if pull_ins.empty:
        return
    options = {f"{row.PO_ID}|{pd.Timestamp(row.Shortage_Week).strftime('%Y-%m-%d')}": row for row in pull_ins.itertuples(index=False)}
    pick, action = st.columns([3, 1], vertical_alignment="bottom")
    choice = pick.selectbox(t("buy.add_cm_pick"), list(options), key="buy_cm_choice",
                            format_func=lambda key: t("buy.add_cm_option", po=options[key].PO_ID, week=key.split("|")[1],
                                                      material=names.get(options[key].Material_ID, options[key].Material_ID),
                                                      plant=options[key].Plant_ID))
    if action.button(t("buy.add_cm"), key="buy_cm_add", icon=":material/add_task:", width="stretch"):
        row = options[choice]
        base = countermeasure_views.base_of(scenario) or scenario
        countermeasure_views.add_lever(st.session_state, base, "PO_Arrival_Changes",
                                       {"PO_ID": str(row.PO_ID), "New_Week": choice.split("|")[1]})
        st.toast(t("buy.add_cm_done"), icon=":material/check:")
