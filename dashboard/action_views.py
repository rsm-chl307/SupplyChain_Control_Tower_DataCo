"""Planner/buyer views (docs/planner_buyer_usability/SCOPE.md WP-3, WP-9).

WP-3 "This week": an action list for the planner and the buyer.
WP-9 "Main causes of shortage": where the production shortfall comes from.

Display only: every figure is a published engine value, or a sum / count of them.
Nothing here plans, and no business rule is added. The cause of a short product-week
is the engine's Binding_Constraint (line/material model). For single-pool runs it is the
investigation page's existing reading: the plant's workload pool was short that week
(plant capacity) or it was not (other).
"""
from __future__ import annotations

from io import StringIO

import altair as alt
import pandas as pd
import streamlit as st

from dashboard import enterprise_views, ui_shell
from dashboard.i18n import current_locale, t

TOLERANCE = 1e-6
WINDOW_CHOICES = (2, 4, 8)
DEFAULT_WINDOW = 4
LINE_CAUSES = ("MATERIAL", "LINE_CAPACITY", "CHANGEOVER", "DEMAND_EXCEEDS_AVAILABLE")
POOL_CAUSES = ("PLANT_CAPACITY", "OTHER")
GROUPS = ("release", "expedite", "short", "bottleneck")
DONE_KEY = "_action_done"          # session-only "done" marks: {(run, scenario, group, item id)}
EDITOR_VERSION_KEY = "_action_editor_version"


# ---------------------------------------------------------------- shared cause reading

def has_line_model(allocation: pd.DataFrame) -> bool:
    return "Binding_Constraint" in allocation.columns


def _short_rows(allocation: pd.DataFrame, pools: pd.DataFrame, scenario: str) -> pd.DataFrame:
    """Product-weeks of the scenario whose production fell short, with a Cause column."""
    rows = allocation[allocation.Scenario.eq(scenario)].copy()
    rows = rows[pd.to_numeric(rows.Unmet_Production_Qty, errors="coerce").fillna(0) > TOLERANCE].copy()
    if has_line_model(allocation):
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


def cause_text(cause: str, detail: str, extra: dict | None, locale: str | None = None) -> str:
    """One-line cause in the interface language, e.g. 'Material shortage: Waterproof membrane'."""
    if cause in LINE_CAUSES and cause != "DEMAND_EXCEEDS_AVAILABLE":
        return enterprise_views.reason_text(cause, detail, extra, locale=locale)
    return t(f"cause.{cause}", locale=locale)


# ---------------------------------------------------------------- WP-9 main causes

def cause_breakdown(allocation: pd.DataFrame, pools: pd.DataFrame, extra: dict | None, scenario: str) -> dict:
    """Production shortfall (units) by cause, the top materials and lines (or plants), and a conclusion."""
    rows = _short_rows(allocation, pools, scenario)
    line_model = has_line_model(allocation)
    causes = LINE_CAUSES if line_model else POOL_CAUSES
    totals = rows.groupby("Cause").Unmet_Production_Qty.sum() if not rows.empty else pd.Series(dtype=float)
    split = pd.DataFrame({"Cause": list(causes), "Unmet_Production_Qty": [float(totals.get(c, 0.0)) for c in causes]})
    total = float(split.Unmet_Production_Qty.sum())
    split["Share"] = split.Unmet_Production_Qty / total if total > 0 else 0.0
    names = enterprise_views._material_names(extra or {})
    line_names = {}
    if extra and extra.get("line_master") is not None:
        line_names = dict(zip(extra["line_master"].Line_ID.astype(str), extra["line_master"].Line_Name))

    def top(selected: pd.DataFrame, label) -> pd.DataFrame:
        if selected.empty:
            return pd.DataFrame(columns=["Plant_ID", "Item", "Name", "Unmet_Production_Qty"])
        grouped = (selected.groupby(["Plant_ID", "Cause_Detail"], as_index=False).Unmet_Production_Qty.sum()
                   .rename(columns={"Cause_Detail": "Item"}))
        grouped["Plant_ID"] = grouped.Plant_ID.astype(str)
        grouped["Name"] = grouped.Item.map(label)
        return grouped.sort_values(["Unmet_Production_Qty", "Item"], ascending=[False, True], kind="mergesort").head(3)

    if line_model:
        materials = top(rows[rows.Cause.eq("MATERIAL")], lambda item: names.get(item, item))
        lines = top(rows[rows.Cause.isin(["LINE_CAPACITY", "CHANGEOVER"])],
                    lambda item: f"{line_names[item]} ({item})" if item in line_names else item)
        plants = pd.DataFrame()
    else:
        materials = lines = pd.DataFrame()
        plants = top(rows[rows.Cause.eq("PLANT_CAPACITY")], lambda item: item)
    return {"line_model": line_model, "split": split, "total": total, "materials": materials,
            "lines": lines, "plants": plants}


def conclusion(breakdown: dict, extra: dict | None, locale: str | None = None) -> str:
    """'72% of the production shortfall comes from material shortage, mainly Waterproof membrane.'"""
    if breakdown["total"] <= TOLERANCE:
        return t("cause.conclusion.none", locale=locale)
    split = breakdown["split"].sort_values("Unmet_Production_Qty", ascending=False, kind="mergesort")
    lead = split.iloc[0]
    share = ui_shell.format_ratio(lead.Share)
    label = t(f"cause.{lead.Cause}", locale=locale)
    main = {"MATERIAL": breakdown["materials"], "LINE_CAPACITY": breakdown["lines"],
            "CHANGEOVER": breakdown["lines"], "PLANT_CAPACITY": breakdown["plants"]}.get(lead.Cause)
    if main is not None and not main.empty:
        return t("cause.conclusion.main", share=share, cause=label, item=main.iloc[0].Name, locale=locale)
    return t("cause.conclusion.plain", share=share, cause=label, locale=locale)


def _open_material(plant: str, material: str) -> None:
    st.session_state["risk_material_choice"] = (plant, material)
    ui_shell.set_page("materials")


def _open_line(scenario: str, plant: str, line: str) -> None:
    st.session_state["sequential_scenario"] = scenario
    st.session_state[f"risk_plant_{scenario}"] = plant
    st.session_state[f"risk_line_{plant}"] = line
    st.session_state["risk_tabs"] = t("nav.plant_bottlenecks")
    ui_shell.set_page("risks")


def render_main_causes(run: dict, scenario: str) -> None:
    """WP-9 card at the top of Overview."""
    outputs, extra = run["outputs"], run.get("extra")
    breakdown = cause_breakdown(outputs["allocation"], outputs["pools"], extra, scenario)
    with st.container(border=True):
        st.markdown(f"**{t('cause.title')}**")
        st.caption(t("cause.caption"))
        if breakdown["total"] <= TOLERANCE:
            st.success(t("cause.conclusion.none"), icon=":material/check_circle:")
            return
        st.markdown(f"##### {conclusion(breakdown, extra)}")
        chart_column, top_column = st.columns([3, 2], gap="medium")
        with chart_column:
            split = breakdown["split"].copy()
            split["Label"] = split.Cause.map(lambda cause: t(f"cause.{cause}"))
            split["Share_Text"] = split.Share.map(ui_shell.format_ratio)
            order = split.Label.tolist()
            chart = alt.Chart(split).mark_bar(color="#DC2626").encode(
                x=alt.X("Unmet_Production_Qty:Q", title=t("cause.axis")),
                y=alt.Y("Label:N", sort=order, title=None),
                tooltip=[alt.Tooltip("Label:N", title=t("cause.tooltip.cause")),
                         alt.Tooltip("Unmet_Production_Qty:Q", title=t("cause.axis"), format=",.0f"),
                         alt.Tooltip("Share_Text:N", title=t("cause.tooltip.share"))])
            text = chart.mark_text(align="left", dx=4, color="#374151").encode(text="Share_Text:N")
            st.altair_chart((chart + text).properties(height=40 * len(split) + 20), width="stretch")
        with top_column:
            if breakdown["line_model"]:
                _top_buttons(t("cause.top_materials"), breakdown["materials"],
                             lambda row: (_open_material, (row.Plant_ID, row.Item)), "cause_material")
                _top_buttons(t("cause.top_lines"), breakdown["lines"],
                             lambda row: (_open_line, (scenario, row.Plant_ID, row.Item)), "cause_line")
            else:
                _top_buttons(t("cause.top_plants"), breakdown["plants"], None, "cause_plant")
        if not breakdown["line_model"]:
            st.caption(t("cause.pool_note"))


def _top_buttons(title: str, frame: pd.DataFrame, action, key: str) -> None:
    st.markdown(f"**{title}**")
    if frame.empty:
        st.caption(t("cause.top_none"))
        return
    for index, row in enumerate(frame.itertuples(index=False)):
        label = f"{row.Name} · {row.Plant_ID} · {ui_shell.format_quantity(round(row.Unmet_Production_Qty))}"
        if action is None:
            st.markdown(f"- {label}")
            continue
        callback, args = action(row)
        st.button(label, key=f"{key}_{index}", on_click=callback, args=args, icon=":material/arrow_forward:",
                  type="tertiary")


# ---------------------------------------------------------------- WP-3 action list

def planning_weeks(allocation: pd.DataFrame, scenario: str) -> list[pd.Timestamp]:
    return sorted(pd.to_datetime(allocation[allocation.Scenario.eq(scenario)].Order_Date).unique())


def action_list(outputs: dict, extra: dict | None, scenario: str, window: int) -> dict[str, pd.DataFrame]:
    """The four groups of the action list; each frame has an Item_ID used for the done marks."""
    allocation = outputs["allocation"]
    weeks = planning_weeks(allocation, scenario)
    first = weeks[0]
    horizon = set(weeks[:window])
    groups: dict[str, pd.DataFrame] = {}
    names = enterprise_views._material_names(extra or {})

    if extra and "planned_purchase_orders" in extra:
        planned = extra["planned_purchase_orders"]
        planned = planned[planned.Scenario.eq(scenario) & (pd.to_datetime(planned.Release_Week) <= first)].copy()
        planned = planned.sort_values(["Release_Week", "Plant_ID", "Material_ID"], kind="mergesort")
        groups["release"] = pd.DataFrame({
            "Item_ID": planned.Planned_PO_ID.astype(str), "Plant": planned.Plant_ID.astype(str),
            "Material": planned.Material_ID.map(lambda m: names.get(m, m)), "Supplier": planned.Supplier,
            "Quantity": planned.Planned_PO_Qty.round(0), "Arrival_Week": _date(planned.Arrival_Week)})
    if extra and "past_due_releases" in extra:
        past = extra["past_due_releases"]
        past = past[past.Scenario.eq(scenario)].sort_values(["Need_Week", "Plant_ID", "Material_ID"], kind="mergesort")
        groups["expedite"] = pd.DataFrame({
            "Item_ID": past.Plant_ID.astype(str) + "|" + past.Material_ID.astype(str) + "|" + _date(past.Need_Week),
            "Plant": past.Plant_ID.astype(str), "Material": past.Material_ID.map(lambda m: names.get(m, m)),
            "Supplier": past.Supplier, "Need_Week": _date(past.Need_Week), "Quantity": past.Shortfall_Qty.round(0),
            "Lead_Time": past.Lead_Time_Weeks.astype(int)})

    rows = allocation[allocation.Scenario.eq(scenario)].copy()
    rows["Order_Date"] = pd.to_datetime(rows.Order_Date)
    rows = rows[rows.Order_Date.isin(horizon)
                & (pd.to_numeric(rows.Current_Unfulfilled_Qty, errors="coerce").fillna(0) > TOLERANCE)]
    causes = _short_rows(allocation, outputs["pools"], scenario)
    causes["Order_Date"] = pd.to_datetime(causes.Order_Date)
    records = []
    for (plant, product), group in rows.groupby([rows.Plant_ID.astype(str), rows["Product Card Id"].astype(str)], sort=False):
        own = causes[causes.Plant_ID.astype(str).eq(plant) & causes["Product Card Id"].astype(str).eq(product)
                     & causes.Order_Date.isin(horizon)]
        if own.empty:
            cause = t("cause.none_in_window")
        else:
            main = own.sort_values(["Unmet_Production_Qty", "Order_Date"], ascending=[False, True], kind="mergesort").iloc[0]
            cause = cause_text(main.Cause, main.Cause_Detail, extra)
        records.append({"Item_ID": f"{plant}|{product}", "Product": f"{group['Product Name'].iloc[0]} ({product})",
                        "Plant": plant, "First_Short_Week": group.Order_Date.min().strftime("%Y-%m-%d"),
                        "Quantity": round(float(group.Current_Unfulfilled_Qty.sum())), "Cause": cause})
    short = pd.DataFrame(records, columns=["Item_ID", "Product", "Plant", "First_Short_Week", "Quantity", "Cause"])
    groups["short"] = short.sort_values(["First_Short_Week", "Quantity"], ascending=[True, False], kind="mergesort").reset_index(drop=True)

    if extra and "line_results" in extra:
        lines = extra["line_results"]
        lines = lines[lines.Scenario.eq(scenario) & lines.Line_Constrained.astype(bool)
                      & pd.to_datetime(lines.Order_Date).isin(horizon)].copy()
        line_names = {}
        if extra.get("line_master") is not None:
            line_names = dict(zip(extra["line_master"].Line_ID.astype(str), extra["line_master"].Line_Name))
        lines = lines.sort_values(["Order_Date", "Plant_ID", "Line_ID"], kind="mergesort")
        groups["bottleneck"] = pd.DataFrame({
            "Item_ID": lines.Line_ID.astype(str) + "|" + _date(lines.Order_Date),
            "Line": lines.Line_ID.astype(str).map(lambda line: f"{line_names.get(line, line)} ({line})"),
            "Plant": lines.Plant_ID.astype(str), "Week": _date(lines.Order_Date),
            "Hours_Used": (lines.Production_Hours + lines.Changeover_Hours).round(1),
            "Available_Hours": lines.Available_Hours.round(1)})
    return {group: groups[group].reset_index(drop=True) for group in GROUPS if group in groups}


def _date(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series).dt.strftime("%Y-%m-%d")


def apply_done_edits(done: set, base: pd.DataFrame, edited_rows: dict, scope: tuple) -> set:
    """Update the session's done marks from a data editor's edited rows ({row: {"Done": bool}})."""
    updated = set(done)
    for position, change in edited_rows.items():
        if "Done" not in change:
            continue
        item = (*scope, str(base.Item_ID.iloc[int(position)]))
        if change["Done"]:
            updated.add(item)
        else:
            updated.discard(item)
    return updated


def export_csv(groups: dict[str, pd.DataFrame], done: set, scope: tuple, locale: str | None = None) -> bytes:
    """One CSV for all groups, UTF-8 with BOM so that Excel opens Chinese text correctly."""
    frames = []
    for group, frame in groups.items():
        view = frame.copy()
        view.insert(0, "Group", t(f"act.group.{group}", locale=locale))
        view["Done"] = view.Item_ID.map(lambda item: (*scope, str(item)) in done)
        frames.append(view.drop(columns="Item_ID"))
    if not frames:
        return "﻿".encode("utf-8")
    table = pd.concat(frames, ignore_index=True)
    table = table[[c for c in table.columns if c != "Done"] + ["Done"]]
    table = table.rename(columns={column: t(f"act.col.{column}", locale=locale) for column in table.columns})
    buffer = StringIO()
    table.to_csv(buffer, index=False)
    return buffer.getvalue().encode("utf-8-sig")


def _on_edit(key: str, base: pd.DataFrame, scope: tuple) -> None:
    edits = st.session_state.get(key, {}).get("edited_rows", {})
    st.session_state[DONE_KEY] = apply_done_edits(st.session_state.get(DONE_KEY, set()), base, edits, scope)
    st.session_state[EDITOR_VERSION_KEY] = st.session_state.get(EDITOR_VERSION_KEY, 0) + 1


def _editor(group: str, frame: pd.DataFrame, scope: tuple) -> None:
    done = st.session_state.get(DONE_KEY, set())
    view = frame.copy()
    view.insert(0, "Done", view.Item_ID.map(lambda item: (*scope, str(item)) in done))
    key = f"act_editor_{group}_{st.session_state.get(EDITOR_VERSION_KEY, 0)}"
    config = {"Done": st.column_config.CheckboxColumn(t("act.col.Done"), width="small")}
    for column in view.columns:
        if column in ("Done", "Item_ID"):
            continue
        if column in ("Quantity", "Hours_Used", "Available_Hours", "Lead_Time"):
            config[column] = st.column_config.NumberColumn(t(f"act.col.{column}"), format="localized")
        else:
            config[column] = st.column_config.TextColumn(t(f"act.col.{column}"))
    st.data_editor(view, key=key, hide_index=True, width="stretch", column_config=config,
                   column_order=[c for c in view.columns if c != "Item_ID"],
                   disabled=[c for c in view.columns if c != "Done"],
                   on_change=_on_edit, args=(key, frame, scope))


def render_this_week(run: dict, scenario: str) -> None:
    """WP-3 page body (the page header and scenario selector are drawn by the app)."""
    outputs, extra, manifest = run["outputs"], run.get("extra"), run["manifest"]
    weeks = planning_weeks(outputs["allocation"], scenario)
    if not weeks:
        st.info(t("act.no_weeks"))
        return
    top = st.columns([3, 2], vertical_alignment="bottom")
    top[0].info(t("act.this_week", week=weeks[0].strftime("%Y-%m-%d")), icon=":material/event:")
    window = top[1].segmented_control(t("act.window"), WINDOW_CHOICES, default=DEFAULT_WINDOW, key="act_window",
                                      format_func=lambda n: t("act.window_option", n=n)) or DEFAULT_WINDOW
    groups = action_list(outputs, extra, scenario, int(window))
    scope = (manifest["Run_ID"], scenario)
    done = st.session_state.get(DONE_KEY, set())
    counts = {group: len(frame) for group, frame in groups.items()}
    st.caption(t("act.done_note"))
    if extra is None or "planned_purchase_orders" not in extra:
        st.info(t("act.single_pool_note"), icon=":material/info:")
    for group in GROUPS:
        if group not in groups:
            continue
        frame = groups[group]
        remaining = sum(1 for item in frame.Item_ID if (*scope, str(item)) not in done)
        with st.container(border=True):
            st.markdown(f"**{t(f'act.group.{group}')}** · {t('act.count', n=counts[group], open=remaining)}")
            st.caption(t(f"act.group.{group}.caption", n=int(window)))
            if frame.empty:
                st.caption(t("act.empty"))
            else:
                _editor(group, frame, scope)
    st.download_button(t("act.export"), export_csv(groups, done, scope), file_name=f"this_week_{scenario}.csv",
                       mime="text/csv", key="act_export_download", icon=":material/download:")
