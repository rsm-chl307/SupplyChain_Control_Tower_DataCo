"""Enterprise realism views (SCOPE WP-B, WP-G): live adjustment panel, Materials page,
production-line view, new KPI tiles and shortage-reason text.

Display only: every number comes from published run artifacts; nothing here plans.
"""
from __future__ import annotations

import copy
from hashlib import sha256
import json
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from dashboard import ui_shell
from dashboard.i18n import current_locale, t

SOURCE_KEY = "ui_run_source"
ARTIFACTS = ("line_results", "material_results", "planned_purchase_orders", "past_due_releases",
             "line_material_kpis", "material_master", "line_master")
DEMAND_SCENARIOS = {"Demand_Surge", "Combined_Stress"}
CAPACITY_SCENARIOS = {"Capacity_Disruption", "Combined_Stress"}


# ---------------------------------------------------------------- live adjustment panel (WP-B)

def remember_run_source(state, config: dict, inputs_dir: Path) -> None:
    """Keep the configuration and input folder of the active CSV run for recalculation.

    The first configuration seen for an input folder is the base: each recalculation
    starts from it, so a scenario keeps its role even when a percentage is set to 0.
    """
    previous = state.get(SOURCE_KEY)
    base = previous["base_config"] if previous and previous.get("inputs_dir") == str(inputs_dir) else copy.deepcopy(config)
    state[SOURCE_KEY] = {"base_config": base, "config": copy.deepcopy(config), "inputs_dir": str(inputs_dir)}


def _roles(base: dict) -> dict[str, tuple[bool, bool]]:
    roles = {}
    for definition in base["scenarios"]:
        name = definition["Scenario"]
        demand = name in DEMAND_SCENARIOS or float(definition["Demand_Multiplier"]) != 1
        capacity = name in CAPACITY_SCENARIOS or float(definition["Capacity_Multiplier"]) != 1
        roles[name] = (demand and name != "Baseline", capacity and name != "Baseline")
    return roles


def current_settings(source: dict) -> dict[str, float]:
    """Demand %, capacity % and lost-sales % shown in the panel for the active run."""
    config, roles = source["config"], _roles(source["base_config"])
    standard = [d for d in config["scenarios"] if d["Scenario"] in roles]  # skip a WP-2 countermeasure scenario
    demand = next((d["Demand_Multiplier"] for d in standard if roles[d["Scenario"]][0]), 1.0)
    capacity = next((d["Capacity_Multiplier"] for d in standard if roles[d["Scenario"]][1]), 1.0)
    first = config["scenarios"][0]
    lost = first.get("Lost_Sales_Pct", 100.0 if first.get("Backlog_Policy") == "LOST_SALES" else 0.0)
    return {"demand_pct": round((float(demand) - 1) * 100, 1), "capacity_pct": round((float(capacity) - 1) * 100, 1),
            "lost_pct": float(lost)}


def build_live_config(source: dict, demand_pct: float, capacity_pct: float, lost_pct: float) -> dict:
    """The base configuration with new stress percentages and lost-sales % (Baseline stays 1/1)."""
    if not -50 <= demand_pct <= 100 or not -100 <= capacity_pct <= 0 or not 0 <= lost_pct <= 100:
        raise ValueError("demand -50..+100 %, capacity -100..0 %, lost sales 0..100 %")
    config = copy.deepcopy(source["base_config"])
    roles = _roles(source["base_config"])
    for definition in config["scenarios"]:
        demand_role, capacity_role = roles[definition["Scenario"]]
        if demand_role:
            definition["Demand_Multiplier"] = 1 + demand_pct / 100
        if capacity_role:
            definition["Capacity_Multiplier"] = 1 + capacity_pct / 100
            if not definition.get("Disruption_Plants") and capacity_pct != 0:
                raise ValueError("capacity change needs affected plants in the base configuration")
        definition.pop("Backlog_Policy", None)
        definition["Lost_Sales_Pct"] = float(lost_pct)
    # SCOPE WP-2 (D5): the active countermeasure scenario follows its base scenario's new settings.
    for previous in source["config"]["scenarios"]:
        levers = previous.get("Countermeasures")
        base = next((d for d in config["scenarios"] if levers and d["Scenario"] == levers.get("Base_Scenario")), None)
        if base is not None:
            config["scenarios"].append({**copy.deepcopy(base), "Scenario": previous["Scenario"],
                                        "Countermeasures": copy.deepcopy(levers)})
    return config


def render_live_panel(source: dict | None, recalculate) -> None:
    """Header panel: adjust demand / capacity / lost-sales % and recalculate the four scenarios."""
    if not source:
        return
    settings = current_settings(source)
    with st.container(border=True):
        title, demand, capacity, lost, action = st.columns([2.2, 1.4, 1.4, 1.4, 1.2], vertical_alignment="bottom")
        with title:
            st.markdown(f"**{t('live.title')}**", help=t("live.caption"))
        with demand:
            st.number_input(t("live.demand_pct"), min_value=-50.0, max_value=100.0, step=5.0,
                            value=settings["demand_pct"], key="live_demand_pct", help=t("live.demand_help"))
        with capacity:
            st.number_input(t("live.capacity_pct"), min_value=-100.0, max_value=0.0, step=5.0,
                            value=settings["capacity_pct"], key="live_capacity_pct", help=t("live.capacity_help"))
        with lost:
            st.number_input(t("live.lost_pct"), min_value=0.0, max_value=100.0, step=5.0,
                            value=settings["lost_pct"], key="live_lost_pct", help=t("planning.help.lost_sales_pct"))
        with action:
            clicked = st.button(t("live.recalculate"), type="primary", icon=":material/refresh:", key="live_recalculate",
                                width="stretch")
    if clicked:
        values = (st.session_state["live_demand_pct"], st.session_state["live_capacity_pct"], st.session_state["live_lost_pct"])
        try:
            config = build_live_config(source, *values)
        except ValueError as exc:
            st.error(str(exc))
            return
        with st.spinner(t("live.running")):
            if recalculate(config, Path(source["inputs_dir"])):
                st.toast(t("live.done"), icon=":material/check:")
                st.rerun()


# ---------------------------------------------------------------- artifacts

def load_enterprise_outputs(run_dir: Path, manifest: dict) -> dict[str, pd.DataFrame] | None:
    """Line/material artifacts of a published run, or None for a single-pool run."""
    artifacts = manifest.get("Artifacts", {})
    if "line_results" not in artifacts:
        return None
    outputs = {}
    for name in ARTIFACTS:
        if name not in artifacts:
            continue
        path = (run_dir / artifacts[name]["Path"]).resolve()
        if path.parent != run_dir.resolve() or sha256(path.read_bytes()).hexdigest() != artifacts[name]["SHA256"]:
            raise ValueError(f"artifact missing or hash mismatch: {name}")
        frame = pd.read_csv(path, dtype={"Plant_ID": str, "Material_ID": str, "Line_ID": str, "Scenario": str,
                                         "Run_ID": str, "Product Card Id": str})
        if not frame.empty and set(frame.Run_ID) != {manifest["Run_ID"]}:
            raise ValueError(f"mixed run identity: {name}")
        for column in ("Order_Date", "Release_Week", "Arrival_Week", "Need_Week", "Required_Release_Week"):
            if column in frame:
                frame[column] = pd.to_datetime(frame[column])
        outputs[name] = frame
    return outputs


def _material_names(extra: dict) -> dict[str, str]:
    master = extra.get("material_master")
    if master is None or master.empty:
        return {}
    return dict(zip(master.Material_ID, master.Material_Name))


def reason_text(reason: str, detail: str, extra: dict | None = None, locale: str | None = None) -> str:
    """Plain-language binding constraint, e.g. 'Material shortage: Waterproof breathable membrane'."""
    if not isinstance(reason, str) or not reason:
        return ""
    if reason == "MATERIAL":
        detail = _material_names(extra or {}).get(detail, detail)
    return t(f"reason.{reason}", detail=detail, locale=locale)


def unit_label(unit: str) -> str:
    """Readable capacity unit: line-model hours and EqWU (capacity units) in the interface language."""
    from dashboard.risk_text import unit_text
    return unit_text(unit)


# ---------------------------------------------------------------- KPI tiles (WP-G)

def material_affected_products(allocation: pd.DataFrame | None, scenario: str) -> int | None:
    """Distinct products with at least one week whose binding constraint is MATERIAL (W3-0 KPI)."""
    if allocation is None or "Binding_Constraint" not in allocation:
        return None
    rows = allocation[allocation.Scenario.eq(scenario) & allocation.Binding_Constraint.eq("MATERIAL")
                      & (pd.to_numeric(allocation.Unmet_Production_Qty, errors="coerce").fillna(0) > 1e-6)]
    return int(rows["Product Card Id"].astype(str).nunique())


def render_kpi_tiles(extra: dict, scenario: str, allocation: pd.DataFrame | None = None) -> None:
    kpis = extra["line_material_kpis"]
    row = kpis[(kpis.Aggregation_Level == "Scenario") & (kpis.Scenario == scenario)]
    if row.empty:
        return
    row = row.iloc[0]
    with st.container(border=True):
        st.markdown(f"**{t('ent.kpi.title')}**")
        cols = st.columns(5)
        cols[0].metric(t("ent.kpi.material_availability"), f"{row.Material_Availability_Rate:.1%}", help=t("ent.kpi.material_availability_help"))
        cols[1].metric(t("ent.kpi.line_utilization"), f"{row.Line_Production_Utilization:.1%}",
                       help=t("ent.kpi.line_utilization_help"))
        cols[2].metric(t("ent.kpi.changeover_loss"), f"{row.Changeover_Loss_Pct:.1%}", help=t("ent.kpi.changeover_loss_help"))
        products = material_affected_products(allocation, scenario)
        cols[3].metric(t("ent.kpi.material_products"), "—" if products is None else f"{products}",
                       help=t("ent.kpi.material_products_help", material=f"{row.Unmet_Material_Qty:,.0f}",
                              line=f"{row.Unmet_Line_Capacity_Qty:,.0f}", changeover=f"{row.Unmet_Changeover_Qty:,.0f}"))
        cols[4].metric(t("ent.kpi.planned_pos"), f"{int(row.Planned_PO_Count)}",
                       delta=t("ent.kpi.past_due", n=int(row.Past_Due_Release_Count)) if row.Past_Due_Release_Count else None,
                       delta_color="inverse", help=t("ent.kpi.planned_pos_help"))


# ---------------------------------------------------------------- production lines (WP-G)

def render_line_view(extra: dict, scenario: str, plant: str, display_dataframe) -> None:
    """Hours per line per week split into production / changeover / idle, bottlenecks marked."""
    lines = extra["line_results"]
    rows = lines[(lines.Scenario == scenario) & (lines.Plant_ID.astype(str) == str(plant))].copy()
    if rows.empty:
        return
    master = extra.get("line_master")
    names = dict(zip(master.Line_ID, master.Line_Name)) if master is not None else {}
    st.markdown(f"**{t('ent.lines.title', plant=plant)}**")
    st.caption(t("ent.lines.caption"))
    summary = rows.groupby("Line_ID", as_index=False).agg(
        Available_Hours=("Available_Hours", "sum"), Production_Hours=("Production_Hours", "sum"),
        Changeover_Hours=("Changeover_Hours", "sum"), Changeovers=("Changeovers", "sum"),
        Constrained_Weeks=("Line_Constrained", "sum"))
    summary.insert(1, "Line_Name", summary.Line_ID.map(names))
    summary["Line_Utilization"] = (summary.Production_Hours + summary.Changeover_Hours) / summary.Available_Hours.where(summary.Available_Hours > 0)
    display_dataframe(summary, hide_index=True, width="stretch")
    choices = list(summary.Line_ID)
    line = st.selectbox(t("ent.lines.select"), choices, key=f"risk_line_{plant}",
                        format_func=lambda value: f"{value} · {names.get(value, '')}")
    one = rows[rows.Line_ID == line].copy()
    one["Week"] = one.Order_Date.dt.strftime("%Y-%m-%d")
    long = one.melt(id_vars=["Week", "Line_Constrained"], value_vars=["Production_Hours", "Changeover_Hours", "Idle_Hours"],
                    var_name="Type", value_name="Hours")
    labels = {"Production_Hours": t("ent.lines.production"), "Changeover_Hours": t("ent.lines.changeover"),
              "Idle_Hours": t("ent.lines.idle")}
    long["Type"] = long.Type.map(labels)
    chart = alt.Chart(long).mark_bar().encode(
        x=alt.X("Week:N", title=t("shell.unit.week")),
        y=alt.Y("Hours:Q", title=t("ent.lines.hours")),
        color=alt.Color("Type:N", sort=list(labels.values()), title=None,
                        scale=alt.Scale(domain=list(labels.values()), range=["#2F6BFF", "#F59E0B", "#D1D5DB"])),
        order=alt.Order("Type:N"),
        tooltip=["Week", "Type", alt.Tooltip("Hours:Q", format=",.1f")],
    )
    flagged = one[one.Line_Constrained]
    marks = alt.Chart(flagged.assign(Week=flagged.Order_Date.dt.strftime("%Y-%m-%d"))).mark_text(text="▲", color="#DC2626", dy=-8).encode(
        x="Week:N", y=alt.Y("Available_Hours:Q"))
    st.altair_chart(chart + marks, width="stretch")
    st.caption(t("ent.lines.marker"))


# ---------------------------------------------------------------- Materials page (WP-G)

def render_materials_page(run: dict, extra: dict | None, scenario: str, display_dataframe,
                          supplier: str | None = None, after_shortages=None) -> None:
    """Materials page. ``supplier`` filters every table to one supplier (planner/buyer SCOPE D9);
    ``after_shortages`` draws the buyer sections (expedite, coverage) below the shortage table."""
    if extra is None or "material_results" not in extra or extra["material_results"].empty:
        st.info(t("ent.materials.none"))
        return
    names = _material_names(extra)
    master = extra["material_master"].set_index("Material_ID") if "material_master" in extra else None
    materials = extra["material_results"][extra["material_results"].Scenario == scenario].copy()
    states = run["outputs"]["allocation"]
    states = states[states.Scenario.eq(scenario)]
    render_kpi_tiles(extra, scenario, run["outputs"]["allocation"])
    # W3-0: what the three buyer tables are for (planned PO, expedite, past due).
    st.info("\n".join(f"- {t(key)}" for key in ("ent.materials.guide_planned", "ent.materials.guide_expedite",
                                                  "ent.materials.guide_past_due")), icon=":material/info:")
    if supplier is not None and master is not None:
        chosen = set(master.index[master.Supplier.astype(str) == supplier].astype(str))
        materials = materials[materials.Material_ID.astype(str).isin(chosen)]
        states = states[~(states.get("Binding_Constraint", pd.Series(dtype=str)) == "MATERIAL")
                        | states.Binding_Detail.astype(str).isin(chosen)]
        extra = {**extra}
        for name in ("planned_purchase_orders", "past_due_releases"):
            if name in extra:
                extra[name] = extra[name][extra[name].Material_ID.astype(str).isin(chosen)]

    st.markdown(f"#### {t('ent.materials.shortages')}")
    st.caption(t("ent.materials.shortages_caption"))
    short = states[(states.get("Binding_Constraint", pd.Series(dtype=str)) == "MATERIAL") & (states.Unmet_Production_Qty > 1e-6)]
    if short.empty:
        st.success(t("ent.materials.no_shortage"))
    else:
        rows = []
        for (plant, material), group in short.groupby(["Plant_ID", "Binding_Detail"]):
            weeks = sorted(group.Order_Date.dt.strftime("%Y-%m-%d").unique())
            rows.append({"Plant_ID": plant, "Material_ID": material, "Material_Name": names.get(material, material),
                         "Supplier": master.loc[material, "Supplier"] if master is not None and material in master.index else "",
                         "Lead_Time_Weeks": int(master.loc[material, "Lead_Time_Weeks"]) if master is not None and material in master.index else None,
                         "Shortage_Weeks": f"{weeks[0]} – {weeks[-1]} ({len(weeks)})",
                         "Unmet_Production_Qty": float(group.Unmet_Production_Qty.sum()),
                         "Affected_Products": ", ".join(sorted(group["Product Name"].unique()))})
        display_dataframe(pd.DataFrame(rows).sort_values("Unmet_Production_Qty", ascending=False), hide_index=True, width="stretch")
    if after_shortages is not None:
        after_shortages()

    st.markdown(f"#### {t('ent.materials.timeline')}")
    if materials.empty:
        return
    keys = sorted(materials[["Plant_ID", "Material_ID"]].drop_duplicates().itertuples(index=False, name=None))
    flagged = set(short[["Plant_ID", "Binding_Detail"]].itertuples(index=False, name=None)) if not short.empty else set()
    default = next((i for i, key in enumerate(keys) if key in flagged), 0)
    # A hand-off (Overview "Main causes", SCOPE WP-9) may preset the choice; otherwise start at the first shortage.
    preset = st.session_state.get("risk_material_choice")
    if preset is not None and tuple(preset) not in keys:
        st.session_state.pop("risk_material_choice")
    elif preset is not None:
        st.session_state["risk_material_choice"] = tuple(preset)
    position = {} if "risk_material_choice" in st.session_state else {"index": default}
    choice = st.selectbox(t("ent.materials.select"), keys, key="risk_material_choice", **position,
                          format_func=lambda key: f"{key[0]} · {names.get(key[1], key[1])}" + ("  ⚠" if key in flagged else ""))
    one = materials[(materials.Plant_ID == choice[0]) & (materials.Material_ID == choice[1])].copy()
    one["Week"] = one.Order_Date.dt.strftime("%Y-%m-%d")
    unit = master.loc[choice[1], "Unit"] if master is not None and choice[1] in master.index else ""
    series = {"Requirement_Qty": t("ent.materials.requirement"), "Available_Qty": t("ent.materials.available"),
              "Ending_Stock": t("ent.materials.ending"), "Safety_Stock": t("ent.materials.safety")}
    long = one.melt(id_vars=["Week"], value_vars=list(series), var_name="Series", value_name="Qty")
    long["Series"] = long.Series.map(series)
    lines = alt.Chart(long).mark_line(point=True).encode(
        x=alt.X("Week:N", title=t("shell.unit.week")), y=alt.Y("Qty:Q", title=unit or None),
        color=alt.Color("Series:N", sort=list(series.values()), title=None),
        strokeDash=alt.condition(alt.datum.Series == series["Safety_Stock"], alt.value([4, 4]), alt.value([1, 0])),
        tooltip=["Week", "Series", alt.Tooltip("Qty:Q", format=",.0f")])
    receipts = one.melt(id_vars=["Week"], value_vars=["Open_PO_Receipts", "Planned_PO_Receipts"], var_name="Receipt", value_name="Qty")
    receipts = receipts[receipts.Qty > 0]
    receipts["Receipt"] = receipts.Receipt.map({"Open_PO_Receipts": t("ent.materials.open_po"), "Planned_PO_Receipts": t("ent.materials.planned_po")})
    bars = alt.Chart(receipts).mark_bar(opacity=0.35).encode(
        x="Week:N", y="Qty:Q", color=alt.Color("Receipt:N", title=None,
                                                scale=alt.Scale(domain=[t("ent.materials.open_po"), t("ent.materials.planned_po")], range=["#94A3B8", "#22C55E"])),
        tooltip=["Week", "Receipt", alt.Tooltip("Qty:Q", format=",.0f")])
    st.altair_chart(alt.layer(bars, lines).resolve_scale(color="independent"), width="stretch")
    st.caption(t("ent.materials.timeline_caption"))

    st.markdown(f"#### {t('ent.materials.planned_title')}")
    st.caption(t("ent.materials.planned_caption"))
    planned = extra["planned_purchase_orders"]
    planned = planned[planned.Scenario == scenario].copy()
    if not planned.empty:
        planned.insert(3, "Material_Name", planned.Material_ID.map(names))
        planned["Extra_Order_Qty"] = planned.Planned_PO_Qty - planned.Net_Requirement_Qty
        for column in ("Release_Week", "Arrival_Week"):
            planned[column] = planned[column].dt.strftime("%Y-%m-%d")
        display_dataframe(planned[["Plant_ID", "Material_ID", "Material_Name", "Supplier", "Release_Week", "Arrival_Week",
                                   "Net_Requirement_Qty", "MOQ", "Lot_Size", "Planned_PO_Qty", "Extra_Order_Qty",
                                   "Lead_Time_Weeks"]],
                          hide_index=True, width="stretch")
    past = extra.get("past_due_releases")
    past = past[past.Scenario == scenario] if past is not None else pd.DataFrame()
    if not past.empty:
        st.markdown(f"**{t('ent.materials.past_due_title', n=len(past))}**")
        st.caption(t("ent.materials.past_due_caption"))
        view = past.copy()
        view.insert(3, "Material_Name", view.Material_ID.map(names))
        for column in ("Need_Week", "Required_Release_Week"):
            view[column] = view[column].dt.strftime("%Y-%m-%d")
        display_dataframe(view.drop(columns=[c for c in ("Run_ID", "Schema_Version", "Scenario") if c in view]),
                          hide_index=True, width="stretch")
