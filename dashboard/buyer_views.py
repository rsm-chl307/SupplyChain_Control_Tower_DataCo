"""Buyer views (docs/planner_buyer_usability/SCOPE.md WP-4, decisions D7–D9).

* D7 Expedite suggestions — advisory only. For each material shortage week (material_results
  Shortage_Qty > 0) take the earliest open purchase order of the same plant and material that
  arrives after that week and suggest pulling in min(PO quantity, shortfall) to the shortage
  week. With no such PO, suggest an emergency order of the shortfall, marked "inside lead time".
* D8 Coverage weeks — on-hand stock plus open POs (no planned POs) against the weekly material
  requirement, counted until the projection first falls below zero; per plant and material.
* D9 Supplier grouping — a supplier filter and a per-supplier overview over a chosen time range
  (W3-0, Owner review 2026-12-16): materials supplied, lead time, shortage weeks per plant, first
  shortage week, planned POs to release (count, quantity, next release week), expedite pull-ins and
  emergency orders, past-due releases and a status; plus a supplier x release-week order schedule.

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


def _quantity_text(quantities: dict) -> str:
    return " · ".join(f"{value:,.0f} {unit}".strip() for unit, value in quantities.items()) or "—"


def _day(value) -> str:
    return "—" if pd.isna(value) else pd.Timestamp(value).strftime("%Y-%m-%d")


def overview_table(overview: pd.DataFrame) -> pd.DataFrame:
    """The supplier overview with localized headers and readable cells (Streamlit)."""
    return pd.DataFrame({
        t("buy.col.Status"): overview.Status.map(lambda s: t(f"buy.status.{s}")),
        t("buy.col.Supplier"): overview.Supplier,
        t("buy.col.Materials"): overview.Materials.map(", ".join),
        t("buy.col.Lead_Time_Weeks"): overview.Lead_Time_Weeks,
        t("buy.col.Shortage_By_Plant"): overview.Shortage_By_Plant.map(
            lambda plants: " · ".join(t("buy.plant_weeks", plant=p, n=n) for p, n in plants.items()) or "—"),
        t("buy.col.First_Shortage_Week"): overview.First_Shortage_Week.map(_day),
        t("buy.col.PO_Count"): overview.PO_Count,
        t("buy.col.PO_Qty"): overview.PO_Qty.map(_quantity_text),
        t("buy.col.Next_Release_Week"): overview.Next_Release_Week.map(_day),
        t("buy.col.Pull_In_Count"): overview.Pull_In_Count,
        t("buy.col.Emergency_Count"): overview.Emergency_Count,
        t("buy.col.Expedite_Qty"): overview.Expedite_Qty.map(_quantity_text),
        t("buy.col.Past_Due_Count"): overview.Past_Due_Count,
    })


def schedule_table(schedule: pd.DataFrame, weeks: list) -> pd.DataFrame:
    """Supplier · material rows by release-week columns; blank = nothing to release that week."""
    labels = [pd.Timestamp(w).strftime("%m-%d") for w in weeks]
    rows = []
    for (supplier, material), group in schedule.groupby(["Supplier", "Material_ID"], sort=True):
        first = group.iloc[0]
        unit = f" ({first.Unit})" if first.Unit else ""
        row = {t("buy.col.Supplier"): supplier, t("buy.col.Material"): f"{first.Material_Name}{unit}"}
        quantities = {pd.Timestamp(r.Release_Week).strftime("%m-%d"): r.Qty for r in group.itertuples(index=False)}
        row.update({label: f"{quantities[label]:,.0f}" if label in quantities else "" for label in labels})
        rows.append(row)
    return pd.DataFrame(rows)


def expedite_table(view: pd.DataFrame, names: dict, suppliers: dict) -> pd.DataFrame:
    """D7 suggestions split into columns; a partial pull-in notes the rest of the PO keeps its date."""
    def note(row) -> str:
        if row.Action == "EMERGENCY":
            return t("buy.emergency_note")
        rest = round(float(row.PO_Qty) - float(row.Suggested_Qty))
        return t("buy.remaining", n=f"{rest:,.0f}", week=_day(row.PO_Arrival_Week)) if rest > 0 else ""
    return pd.DataFrame({
        t("buy.col.Plant_ID"): view.Plant_ID,
        t("buy.col.Material"): view.Material_ID.map(lambda m: names.get(m, m)),
        t("buy.col.Supplier"): view.Material_ID.map(lambda m: suppliers.get(m, "")),
        t("buy.col.Shortage_Week"): _date(view.Shortage_Week),
        t("buy.col.Shortfall_Qty"): view.Shortfall_Qty.round(0),
        t("buy.col.Action"): view.Action.map(lambda a: t(f"buy.action_short.{a}")),
        t("buy.col.PO_ID"): view.PO_ID.replace("", "—"),
        t("buy.col.Open_PO_Size"): view.PO_Qty.round(0),
        t("buy.col.PO_Arrival_Week"): _date(view.PO_Arrival_Week),
        t("buy.col.New_Arrival_Week"): _date(view.Shortage_Week),
        t("buy.col.Weeks_Earlier"): view.Weeks_Earlier.map(lambda w: "—" if w is None or pd.isna(w) else str(int(w))),
        t("buy.col.Suggested_Qty"): view.Suggested_Qty.round(0),
        t("buy.col.Note"): [note(row) for row in view.itertuples(index=False)],
    })


def render_buyer_sections(run: dict, extra: dict, scenario: str, supplier: str | None, display_dataframe) -> None:
    """Supplier overview and order schedule, expedite suggestions and coverage weeks (Materials page)."""
    materials = extra["material_results"]
    names = enterprise_views._material_names(extra)
    suppliers = supplier_of(extra.get("material_master"))
    allocation = run["outputs"]["allocation"]
    weeks = sorted(pd.to_datetime(allocation[allocation.Scenario.eq(scenario)].Order_Date).unique())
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
    span = st.segmented_control(t("buy.range"), RANGE_CHOICES, default=DEFAULT_RANGE, key="buy_range",
                                format_func=lambda n: t(f"buy.range.{n}")) or DEFAULT_RANGE
    end = range_end(weeks, span)
    st.caption(t("buy.summary_caption_week", start=_day(weeks[0])) if end == weeks[0]
               else t("buy.summary_caption", start=_day(weeks[0]), end=_day(end)))
    overview = supplier_overview(extra, suggestions, scenario, end)
    if supplier is not None:
        overview = overview[overview.Supplier.eq(supplier)]
    display_dataframe(overview_table(overview), hide_index=True, width="stretch")
    st.caption(t("buy.status_help"))

    st.markdown(f"#### {t('buy.schedule_title')}")
    st.caption(t("buy.schedule_caption"))
    schedule = order_schedule(extra, scenario, end)
    if supplier is not None:
        schedule = schedule[schedule.Supplier.eq(supplier)]
    if schedule.empty:
        st.info(t("buy.schedule_none"))
    else:
        display_dataframe(schedule_table(schedule, [w for w in weeks if w <= end]), hide_index=True, width="stretch")

    st.markdown(f"#### {t('buy.expedite_title')}")
    st.caption(t("buy.expedite_caption"))
    view = keep(suggestions)
    if view.empty:
        st.success(t("buy.expedite_none"))
    else:
        display_dataframe(expedite_table(view, names, suppliers), hide_index=True, width="stretch")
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
