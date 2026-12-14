"""Countermeasure simulation UI (docs/planner_buyer_usability/SCOPE.md WP-2, decisions D1-D6).

One active countermeasure set per session (D5). Running it republishes the active plan with a
fifth scenario "<Base> + countermeasures" built by the engine (src/countermeasures.py), so the
validators, evidence and every page read the same published run (D4, D6). This module only
collects levers, pre-checks the approved limits for a clear message, and compares results;
the engine applies and re-checks every lever.
"""
from __future__ import annotations

import copy
from pathlib import Path

import pandas as pd
import streamlit as st

from dashboard import action_views
from dashboard.i18n import current_locale, t

SUFFIX = "_Countermeasures"
STATE = "_cm_set"
KINDS = ("Extra_Line_Hours", "Extra_Plant_Capacity", "PO_Arrival_Changes", "Priority_Changes")
MAX_WEEK_HOURS = 168.0


# ---------------------------------------------------------------- names and set

def name_for(base: str) -> str:
    return f"{base}{SUFFIX}"


def base_of(scenario: object) -> str | None:
    text = str(scenario)
    return text[: -len(SUFFIX)] if text.endswith(SUFFIX) and len(text) > len(SUFFIX) else None


def current_set(state) -> dict | None:
    value = state.get(STATE)
    return value if isinstance(value, dict) and value.get("base") else None


def ensure_set(state, base: str) -> dict:
    cm = current_set(state)
    if cm is None:
        cm = {"base": base, "levers": {kind: [] for kind in KINDS}}
        state[STATE] = cm
    return cm


def reset(state) -> None:
    state.pop(STATE, None)


_IDENTITY = {"Extra_Line_Hours": ("Line_ID", "Week"), "Extra_Plant_Capacity": ("Plant_ID", "Week"),
             "PO_Arrival_Changes": ("PO_ID",), "Priority_Changes": ("Product_ID",)}


def _identity(kind: str, record: dict) -> tuple:
    return tuple(record[field] for field in _IDENTITY[kind])


def add_lever(state, base: str, kind: str, record: dict) -> None:
    """Add or replace one lever; a later entry for the same line-week, plant-week, PO or product wins."""
    cm = ensure_set(state, base)
    levers = cm["levers"].setdefault(kind, [])
    levers[:] = [row for row in levers if _identity(kind, row) != _identity(kind, record)] + [dict(record)]


def remove_lever(state, kind: str, index: int) -> None:
    cm = current_set(state)
    if cm is not None and 0 <= index < len(cm["levers"].get(kind, [])):
        cm["levers"][kind].pop(index)


def lever_count(cm: dict | None) -> int:
    return 0 if cm is None else sum(len(rows) for rows in cm["levers"].values())


# ---------------------------------------------------------------- configuration

def attach(config: dict, cm: dict | None) -> dict:
    """The configuration with any old countermeasure scenario replaced by the current set."""
    result = copy.deepcopy(config)
    result["scenarios"] = [d for d in result["scenarios"] if "Countermeasures" not in d]
    if cm is None or lever_count(cm) == 0:
        return result
    base = next((d for d in result["scenarios"] if d["Scenario"] == cm["base"]), None)
    if base is None:
        raise ValueError(t("cm.err.base_missing", base=cm["base"]))
    extra = copy.deepcopy(base)
    extra["Scenario"] = name_for(cm["base"])
    extra["Countermeasures"] = {"Base_Scenario": cm["base"],
                                **{kind: copy.deepcopy(rows) for kind, rows in cm["levers"].items() if rows}}
    result["scenarios"].append(extra)
    return result


def adjusted_open_pos(pos: pd.DataFrame, config: dict | None, scenario: str) -> pd.DataFrame:
    """Open POs as the given scenario sees them (pulled-in arrival weeks for a countermeasure scenario)."""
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


# ---------------------------------------------------------------- limit pre-checks (engine re-checks)

def line_hours_limit(line_results: pd.DataFrame, base: str, line: str, week: pd.Timestamp) -> float:
    """D2: the most extra hours the line can get that week (168 h minus the base scenario's hours)."""
    rows = line_results[line_results.Scenario.eq(base) & line_results.Line_ID.astype(str).eq(line)
                        & pd.to_datetime(line_results.Order_Date).eq(week)]
    available = float(rows.Available_Hours.iloc[0]) if not rows.empty else 0.0
    return max(MAX_WEEK_HOURS - available, 0.0)


def plant_capacity_limit(pools: pd.DataFrame, base: str, plant: str, week: pd.Timestamp) -> float:
    """D2b: at most 100% of that plant-week's capacity in the base scenario."""
    rows = pools[pools.Scenario.eq(base) & pools.Plant_ID.astype(str).eq(plant) & pd.to_datetime(pools.Order_Date).eq(week)]
    return float(rows.Available_Workload_Capacity.iloc[0]) if not rows.empty else 0.0


# ---------------------------------------------------------------- comparison (D4)

def comparison(run: dict, base: str) -> pd.DataFrame | None:
    """Without vs with countermeasures: DFR, units not produced, ending backlog, lost sales, material availability."""
    target = name_for(base)
    performance = run["outputs"]["performance"]
    summary = performance[performance.Aggregation_Level.eq("Scenario")].set_index("Scenario")
    if target not in summary.index or base not in summary.index:
        return None
    extra = run.get("extra") or {}
    allocation, pools = run["outputs"]["allocation"], run["outputs"]["pools"]
    split = {name: action_views.cause_breakdown(allocation, pools, extra, name) for name in (base, target)}
    rows = [("Demand_Fulfillment_Rate", float(summary.at[base, "Demand_Fulfillment_Rate"]),
             float(summary.at[target, "Demand_Fulfillment_Rate"]), "rate"),
            ("Units_Not_Produced", split[base]["total"], split[target]["total"], "qty"),
            ("Ending_Backlog", float(summary.at[base, "Ending_Backlog"]), float(summary.at[target, "Ending_Backlog"]), "qty"),
            ("Lost_Sales_Qty", float(summary.at[base, "Lost_Sales_Qty"]), float(summary.at[target, "Lost_Sales_Qty"]), "qty")]
    kpis = extra.get("line_material_kpis")
    if kpis is not None and not kpis.empty:
        scenario_rows = kpis[kpis.Aggregation_Level.eq("Scenario")].set_index("Scenario")
        if {base, target} <= set(scenario_rows.index) and scenario_rows.Material_Availability_Rate.notna().any():
            rows.append(("Material_Availability_Rate", float(scenario_rows.at[base, "Material_Availability_Rate"]),
                         float(scenario_rows.at[target, "Material_Availability_Rate"]), "rate"))
    after = dict(zip(split[target]["split"].Cause, split[target]["split"].Unmet_Production_Qty))
    for cause, value in zip(split[base]["split"].Cause, split[base]["split"].Unmet_Production_Qty):
        rows.append((f"cause:{cause}", float(value), float(after.get(cause, 0.0)), "qty"))
    return pd.DataFrame([{"Metric": metric, "Without": without, "With": with_, "Change": with_ - without, "Kind": kind}
                         for metric, without, with_, kind in rows])


def _format(value: float, kind: str, change: bool = False) -> str:
    if kind == "rate":
        return f"{value * 100:+.1f} pp" if change else f"{value * 100:.1f}%"
    return f"{value:+,.1f}" if change else f"{value:,.1f}"


def comparison_table(frame: pd.DataFrame) -> pd.DataFrame:
    def label(metric: str) -> str:
        if metric.startswith("cause:"):
            return t("cm.metric.cause", cause=t(f"cause.{metric.split(':', 1)[1]}"))
        return t(f"cm.metric.{metric}")
    return pd.DataFrame({
        t("cm.col.metric"): [label(m) for m in frame.Metric],
        t("cm.col.without"): [_format(v, k) for v, k in zip(frame.Without, frame.Kind)],
        t("cm.col.with"): [_format(v, k) for v, k in zip(frame.With, frame.Kind)],
        t("cm.col.change"): [_format(v, k, change=True) for v, k in zip(frame.Change, frame.Kind)],
    })


# ---------------------------------------------------------------- rendering

def _weeks(run: dict, base: str) -> list[pd.Timestamp]:
    allocation = run["outputs"]["allocation"]
    return sorted(pd.to_datetime(allocation[allocation.Scenario.eq(base)].Order_Date).unique())


def _fmt_week(value) -> str:
    return pd.Timestamp(value).strftime("%Y-%m-%d")


def _lever_text(kind: str, row: dict, names: dict) -> str:
    if kind == "Extra_Line_Hours":
        return t("cm.lever.line", line=names.get(row["Line_ID"], row["Line_ID"]), week=row["Week"], hours=f"{row['Hours']:g}")
    if kind == "Extra_Plant_Capacity":
        return t("cm.lever.plant", plant=row["Plant_ID"], week=row["Week"], capacity=f"{row['Capacity']:g}")
    if kind == "PO_Arrival_Changes":
        return t("cm.lever.po", po=row["PO_ID"], week=row["New_Week"])
    return t("cm.lever.priority", product=names.get(row["Product_ID"], row["Product_ID"]), priority=row["Planning_Priority"])


def render_panel(run: dict, scenarios: list[str], recalculate, source: dict | None, display_dataframe, scenario_label) -> None:
    """Scenarios page section: choose a base scenario, add levers, run, compare."""
    st.markdown(f"#### {t('cm.title')}")
    st.caption(t("cm.caption"))
    if not source:
        st.info(t("cm.no_source"))
        return
    state = st.session_state
    standard = [s for s in scenarios if base_of(s) is None]
    cm = current_set(state)
    if cm is not None and cm["base"] in scenarios:
        state["cm_base"] = cm["base"]  # the active set fixes its base (levers may come from the Materials page)
    default = cm["base"] if cm and cm["base"] in standard else ("Combined_Stress" if "Combined_Stress" in standard else standard[0])
    if state.get("cm_base") not in standard:
        state["cm_base"] = default
    base = st.selectbox(t("cm.base"), standard, key="cm_base",
                        format_func=lambda v: scenario_label(v), disabled=lever_count(cm) > 0,
                        help=t("cm.base_help"))
    extra = run.get("extra") or {}
    line_model = extra.get("line_results") is not None and not extra["line_results"].empty
    weeks = _weeks(run, base)
    names: dict[str, str] = {}
    if line_model and extra.get("line_master") is not None:
        master = extra["line_master"]
        names.update({str(r.Line_ID): f"{r.Line_Name} ({r.Line_ID})" if "Line_Name" in master and pd.notna(r.Line_Name) else str(r.Line_ID)
                      for r in master.itertuples(index=False)})
    allocation = run["outputs"]["allocation"]
    if "Product Name" in allocation:
        names.update({str(p): f"{n} ({p})" for p, n in zip(allocation["Product Card Id"], allocation["Product Name"])})

    tabs = st.tabs([t("cm.tab.capacity"), t("cm.tab.po"), t("cm.tab.priority")])
    with tabs[0]:
        if line_model:
            lines = sorted(extra["line_results"].Line_ID.astype(str).unique())
            a, b, c = st.columns([2, 2, 1])
            line = a.selectbox(t("cm.line"), lines, key="cm_line", format_func=lambda v: names.get(v, v))
            chosen = b.multiselect(t("cm.weeks"), weeks, key="cm_line_weeks", format_func=_fmt_week)
            hours = c.number_input(t("cm.hours"), min_value=1.0, max_value=MAX_WEEK_HOURS, value=8.0, step=1.0, key="cm_hours",
                                   help=t("cm.hours_help"))
            if st.button(t("cm.add"), key="cm_add_line", icon=":material/add:", disabled=not chosen):
                refused = [w for w in chosen if hours > line_hours_limit(extra["line_results"], base, line, w) + 1e-9]
                if refused:
                    week = refused[0]
                    st.error(t("cm.err.hours", line=names.get(line, line), week=_fmt_week(week),
                               max=f"{line_hours_limit(extra['line_results'], base, line, week):g}"))
                else:
                    for week in chosen:
                        add_lever(state, base, "Extra_Line_Hours", {"Line_ID": line, "Week": _fmt_week(week), "Hours": float(hours)})
                    st.rerun()
        else:
            pools = run["outputs"]["pools"]
            plants = sorted(pools.Plant_ID.astype(str).unique())
            a, b, c = st.columns([2, 2, 1])
            plant = a.selectbox(t("cm.plant"), plants, key="cm_plant")
            chosen = b.multiselect(t("cm.weeks"), weeks, key="cm_plant_weeks", format_func=_fmt_week)
            capacity = c.number_input(t("cm.capacity"), min_value=0.1, value=10.0, step=10.0, key="cm_capacity",
                                      help=t("cm.capacity_help"))
            st.caption(t("cm.assumed_obtainable"))
            if st.button(t("cm.add"), key="cm_add_plant", icon=":material/add:", disabled=not chosen):
                refused = [w for w in chosen if capacity > plant_capacity_limit(pools, base, plant, w) + 1e-9]
                if refused:
                    week = refused[0]
                    st.error(t("cm.err.capacity", plant=plant, week=_fmt_week(week),
                               max=f"{plant_capacity_limit(pools, base, plant, week):,.1f}"))
                else:
                    for week in chosen:
                        add_lever(state, base, "Extra_Plant_Capacity", {"Plant_ID": plant, "Week": _fmt_week(week), "Capacity": float(capacity)})
                    st.rerun()
    with tabs[1]:
        materials = extra.get("material_results")
        if materials is None or materials.empty:
            st.info(t("cm.po_unavailable"))
        else:
            from dashboard import buyer_views
            pos = buyer_views.open_purchase_orders(materials, source)
            pos = pos[pos.PO_ID.ne("—")]
            if pos.empty:
                st.info(t("cm.po_unavailable"))
            else:
                material_names = {str(k): v for k, v in _material_names(extra).items()}
                labels = {r.PO_ID: t("cm.po_option", po=r.PO_ID, material=material_names.get(str(r.Material_ID), r.Material_ID),
                                     plant=r.Plant_ID, week=_fmt_week(r.Arrival_Week), qty=f"{r.PO_Qty:,.0f}")
                          for r in pos.itertuples(index=False)}
                a, b = st.columns([3, 2])
                po = a.selectbox(t("cm.po"), list(labels), key="cm_po", format_func=lambda v: labels[v])
                arrival = pd.Timestamp(pos.set_index("PO_ID").at[po, "Arrival_Week"])
                earlier = [w for w in weeks if w < arrival]
                new_week = b.selectbox(t("cm.new_week"), earlier, key="cm_po_week", format_func=_fmt_week) if earlier else None
                st.caption(t("cm.assumed_supplier"))
                if not earlier:
                    st.info(t("cm.po_first_week"))
                if st.button(t("cm.add"), key="cm_add_po", icon=":material/add:", disabled=new_week is None):
                    add_lever(state, base, "PO_Arrival_Changes", {"PO_ID": po, "New_Week": _fmt_week(new_week)})
                    st.rerun()
    with tabs[2]:
        products = allocation[allocation.Scenario.eq(base)][["Product Card Id", "Planning_Priority"]].drop_duplicates("Product Card Id")
        current = {str(p): int(v) for p, v in zip(products["Product Card Id"], products.Planning_Priority)}
        a, b = st.columns([3, 2])
        product = a.selectbox(t("cm.product"), sorted(current), key="cm_product",
                              format_func=lambda v: f"{names.get(v, v)} · {t('cm.priority_now', p=current[v])}")
        priority = b.segmented_control(t("cm.priority"), [1, 2, 3], default=3, key="cm_priority", help=t("cm.priority_help"))
        if st.button(t("cm.add"), key="cm_add_priority", icon=":material/add:", disabled=priority is None):
            add_lever(state, base, "Priority_Changes", {"Product_ID": product, "Planning_Priority": int(priority)})
            st.rerun()

    cm = current_set(state)
    count = lever_count(cm)
    st.markdown(f"**{t('cm.set_title', n=count)}**")
    if count == 0:
        st.caption(t("cm.set_empty"))
    else:
        for kind in KINDS:
            for index, row in enumerate(cm["levers"].get(kind, [])):
                text_col, button_col = st.columns([6, 1], vertical_alignment="center")
                text_col.markdown("- " + _lever_text(kind, row, names))
                button_col.button(t("cm.remove"), key=f"cm_remove_{kind}_{index}", on_click=remove_lever,
                                  args=(state, kind, index))
    run_col, reset_col = st.columns([2, 1])
    clicked = run_col.button(t("cm.run", scenario=scenario_label(base)), type="primary", key="cm_run",
                             icon=":material/play_arrow:", disabled=count == 0, width="stretch")
    reset_col.button(t("cm.reset"), key="cm_reset", on_click=_reset_and_drop, args=(source, recalculate),
                     icon=":material/restart_alt:", width="stretch", disabled=cm is None)
    if clicked:
        try:
            config = attach(source["config"], cm)
        except ValueError as exc:
            st.error(str(exc))
            return
        with st.spinner(t("cm.running")):
            if recalculate(config, Path(source["inputs_dir"])):
                st.session_state["sequential_scenario"] = name_for(base)
                st.toast(t("cm.done"), icon=":material/check:")
                st.rerun()

    result = comparison(run, cm["base"] if cm else base)
    if result is not None:
        target = name_for(cm["base"] if cm else base)
        st.markdown(f"**{t('cm.result_title', base=scenario_label(base_of(target)), target=scenario_label(target))}**")
        display_dataframe(comparison_table(result), hide_index=True, width="stretch")
        st.caption(t("cm.result_note"))


def _material_names(extra: dict) -> dict:
    from dashboard import enterprise_views
    return enterprise_views._material_names(extra)


def _reset_and_drop(source: dict, recalculate) -> None:
    """Reset the set; a published countermeasure scenario is removed by re-running without it."""
    reset(st.session_state)
    if source and any("Countermeasures" in d for d in source["config"]["scenarios"]):
        if recalculate(attach(source["config"], None), Path(source["inputs_dir"])):
            if base_of(st.session_state.get("sequential_scenario")) is not None:
                st.session_state["sequential_scenario"] = "Baseline"
