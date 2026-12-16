"""Streamlit decision-support view for the frozen Scenario Planning backend.

The app is intentionally a presentation/orchestration layer. Scenario,
allocation, and KPI calculations remain in ``src.run_planning`` and the
completed Stage 1–5 modules.
"""

from __future__ import annotations

from datetime import date, timedelta
from io import BytesIO
import math
import os
import json
import re
from pathlib import Path
import sys
import tempfile
import pandas as pd
try:
    import plotly.express as px
except ImportError:
    px = None  # Prepared tables and sequential views need no optional chart dependency.
import streamlit as st

# Streamlit executes a script with its containing directory first on
# sys.path. Add the repository root so the project-local ``src`` namespace
# is importable from the documented repository-root launch command.
REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from dashboard.i18n import t, localize, diagnostic, current_locale
from dashboard import risk_text
from dashboard.display_metadata import label as display_label, help_text, METRICS, STATUS, COHORTS
from dashboard.user_guide.guide_content import GuideContentError, load_sections
from dashboard.user_guide.guide_navigation import SECTION_IDS, navigation
from dashboard.cloud_paths import load_packaged_config, resolve_published_run
from dashboard.copilot_view import render as render_copilot
from dashboard import ui_shell
from dashboard import enterprise_views
from dashboard import action_views
from dashboard import buyer_views
from dashboard import upload_cleanup
from dashboard import countermeasure_views

from src.run_planning import PlanningRunError, run_csv_planning, run_planning, run_sequential_planning
from src.planning_risk import (
    DEFAULT_RISK_THRESHOLDS,
    RiskThresholds,
    filter_investigation_evidence,
    investigation_evidence_csv,
    investigation_views,
    plant_bottleneck_summary,
    product_risk_ranking,
    scenario_plant_deterioration,
    scenario_product_deterioration,
    scenario_risk_comparison,
)


DATA_ROOT = REPOSITORY_ROOT / "data"
PROCESSED_ROOT = DATA_ROOT / "processed"


def _session_runtime_root() -> Path:
    """Keep generated Cloud runs outside deployed source and apart by browser session."""
    directory = st.session_state.get("_planning_runtime_dir")
    if directory is None:
        directory = tempfile.TemporaryDirectory(prefix="supply_chain_copilot_")
        st.session_state["_planning_runtime_dir"] = directory
    return Path(directory.name)


PERFORMANCE_COLUMNS = {
    "Aggregation_Level",
    "Scenario",
    "Total_Scenario_Demand",
    "Total_Net_Demand",
    "Total_Allocated_Qty",
    "Total_Backlog",
    "Total_Scenario_Capacity",
    "Remaining_Capacity",
    "Capacity_Gap",
    "Service_Level",
    "Capacity_Utilization",
    "Allocation_Rate",
    "Performance_Status",
}
ALLOCATION_COLUMNS = {
    "Scenario",
    "Plant_ID",
    "Product Card Id",
    "Product Name",
    "Order_Date",
    "Planning_Priority",
    "Net_Demand",
    "Allocated_Qty",
    "Backlog",
    "Remaining_Capacity",
    "Allocation_Reason",
}

CSV_INPUT_SCHEMAS = {
    "products": ("Products", ["Product_ID", "Product_Name"], ["Quantity_Unit", "Planning_Priority"]),
    "plants": ("Plants", ["Plant_ID"], ["Plant_Name"]),
    "product_plant_mapping": ("Product to plant mapping", ["Product_ID", "Plant_ID"], []),
    "demand": ("Demand", [], ["Product_ID", "Plant_ID", "Week", "Demand_Qty", "Status", "Quantity_Unit",
                                  "Order_Line_ID", "Date", "Quantity", "Coverage_Status"]),
    "priorities": ("Optional planning priorities", ["Product_ID", "Planning_Priority"], []),
    "weekly_capacity": ("Weekly capacity", ["Plant_ID", "Week", "Capacity", "Workload_Unit"],
                        ["Capacity_Version", "Factor_Version"]),
    "workload_factors": ("Capacity used per unit", ["Product_ID", "Workload_Factor", "Workload_Unit"],
                         ["Factor_Version", "Quantity_Unit"]),
    "initial_inventory": ("Initial inventory", ["Plant_ID", "Product_ID", "Beginning_Inventory"],
                          ["Week", "Quantity_Unit", "Beginning_Backlog"]),
    "opening_backlog": ("Opening backlog", ["Plant_ID", "Product_ID", "Beginning_Backlog"], ["Quantity_Unit"]),
    "external_receipts": ("External receipts", ["Receipt_ID", "Plant_ID", "Product_ID", "Week", "External_Receipts_Qty"],
                          ["Scenario", "Quantity_Unit"]),
    # Production lines and materials (planner/buyer SCOPE WP-1); columns follow docs/planning_csv_inputs.md.
    "lines": ("Production lines", ["Plant_ID", "Line_ID"],
              ["Line_Name", "Weekly_Hours", "Shifts_Per_Day", "Hours_Per_Shift", "Days_Per_Week", "Process", "Workshop"]),
    "line_calendar": ("Line calendar", ["Line_ID", "Week", "Available_Hours"], ["Reason"]),
    "line_products": ("Line products and run rates", ["Line_ID", "Product_ID", "Run_Rate", "Preference"], []),
    "changeovers": ("Changeover times", ["Line_ID", "From_Product_ID", "To_Product_ID", "Changeover_Hours"], ["Reason"]),
    "materials": ("Materials master", ["Material_ID", "Supplier", "Lead_Time_Weeks", "MOQ", "Lot_Size"],
                  ["Material_Name", "Unit", "Material_Class"]),
    "bom": ("Bill of materials", ["Product_ID", "Material_ID", "Qty_Per_Unit", "Scrap_Pct"], []),
    "material_inventory": ("Material inventory", ["Plant_ID", "Material_ID", "On_Hand", "Safety_Stock"], []),
    "open_purchase_orders": ("Open purchase orders", ["PO_ID", "Plant_ID", "Material_ID", "Week", "PO_Qty"], ["Note"]),
}
# Optional line and material files, shown in their own expander (SCOPE WP-1).
LINE_DATASETS = ("lines", "line_calendar", "line_products", "changeovers")
MATERIAL_DATASETS = ("materials", "bom", "material_inventory", "open_purchase_orders")
ENTERPRISE_DATASETS = LINE_DATASETS + MATERIAL_DATASETS
# The loader rejects these together with lines (src/csv_planning_inputs.py): lines give hours per unit and line hours.
REPLACED_BY_LINES = ("weekly_capacity", "workload_factors")
CSV_FIELD_ALIASES = {
    "Product_ID": ["sku", "product_id", "Product Card Id", "Product ID"],
    "Product_Name": ["title", "product_name", "Product Name"],
    "Plant_ID": ["site", "plant_id", "Plant ID"],
    "Plant_Name": ["label", "plant_name", "Plant Name"],
    "Quantity_Unit": ["uom", "unit", "quantity_unit"],
    "Planning_Priority": ["rank", "priority", "planning_priority"],
    "Week": ["week_ending", "week_end", "usable_week", "week"],
    "Demand_Qty": ["units", "qty", "demand_qty"],
    "Status": ["state", "status", "Order Status"],
    "Order_Line_ID": ["order_line_id", "Order Item Id", "order_id"],
    "Date": ["order date (DateOrders)", "order_date", "date"],
    "Quantity": ["quantity", "Order Item Quantity", "units"],
    "Capacity": ["available_load", "capacity"],
    "Workload_Unit": ["load_unit", "workload_unit"],
    "Workload_Factor": ["load_per_unit", "workload_factor"],
    "Beginning_Inventory": ["stock", "beginning_inventory"],
    "Beginning_Backlog": ["open_qty", "beginning_backlog"],
    "Receipt_ID": ["event", "receipt", "receipt_id"],
    "External_Receipts_Qty": ["received_units", "qty", "external_receipts_qty"],
    "Line_ID": ["line", "line_id", "Line ID"],
    "Material_ID": ["material", "material_id", "Material ID", "component"],
    "Run_Rate": ["units_per_hour", "run_rate", "rate"],
    "PO_ID": ["po", "po_number", "po_id", "PO Number"],
    "PO_Qty": ["po_qty", "order_qty", "qty"],
    "Qty_Per_Unit": ["qty_per", "usage", "qty_per_unit"],
}

_USER_UPLOAD_DATA_KEY = "_user_csv_upload_data"
_USER_UPLOAD_WIDGET_STATE_KEY = "_user_csv_upload_widget_state"


class _StoredCSVUpload:
    """Keep an uploaded CSV usable after Streamlit removes its uploader widget."""

    def __init__(self, name: str, content: bytes):
        self.name = name
        self._content = content

    def getvalue(self) -> bytes:
        return self._content


def _capture_user_upload_state() -> None:
    """Copy upload bytes and form values before model switching cleans widgets."""
    widget_state = st.session_state.setdefault(_USER_UPLOAD_WIDGET_STATE_KEY, {})
    for key in list(st.session_state.keys()):
        if key.startswith(("map_", "provenance_", "eligibility_", "upload_")) and not key.startswith("upload_widget_"):
            widget_state[key] = st.session_state[key]

    uploads = st.session_state.setdefault(_USER_UPLOAD_DATA_KEY, {})
    for dataset in CSV_INPUT_SCHEMAS:
        uploaded = st.session_state.get(f"upload_widget_{dataset}")
        if uploaded is not None:
            uploads[dataset] = (uploaded.name, uploaded.getvalue())


def _restore_user_upload_state() -> None:
    """Restore saved upload form values before their widgets are rendered."""
    for key, value in st.session_state.get(_USER_UPLOAD_WIDGET_STATE_KEY, {}).items():
        st.session_state[key] = value


def load_dashboard_outputs(output_dir: str | Path) -> dict[str, pd.DataFrame]:
    """Load and minimally validate the three dashboard-facing outputs."""
    directory = Path(output_dir)
    paths = {
        "performance": directory / "performance_result.csv",
        "allocation": directory / "allocation_result.csv",
        "scenario": directory / "scenario_snapshot.csv",
    }
    missing = [str(path) for path in paths.values() if not path.exists()]
    if missing:
        raise FileNotFoundError("Missing dashboard output(s): " + ", ".join(missing))
    outputs = {
        name: pd.read_csv(path, parse_dates=["Order_Date"])
        for name, path in paths.items()
    }
    if not PERFORMANCE_COLUMNS.issubset(outputs["performance"].columns):
        raise ValueError("performance_result.csv does not match the Stage 5 contract")
    if not ALLOCATION_COLUMNS.issubset(outputs["allocation"].columns):
        raise ValueError("allocation_result.csv does not match the Stage 4 contract")
    return outputs


def scenario_kpis(performance: pd.DataFrame) -> pd.DataFrame:
    """Return only scenario-level KPI rows for comparison visuals."""
    return performance.loc[
        performance["Aggregation_Level"].eq("Scenario")
    ].sort_values("Scenario", kind="mergesort").reset_index(drop=True)


def scenario_comparison(performance: pd.DataFrame) -> pd.DataFrame:
    """Return the prepared Baseline comparison values from Stage 5."""
    columns = [
        "Scenario",
        "Service_Level",
        "Capacity_Utilization",
        "Allocation_Rate",
        "Total_Backlog",
        "Service_Level_Change",
        "Capacity_Utilization_Change",
        "Allocation_Rate_Change",
        "Backlog_Change",
        "Performance_Status",
    ]
    available = [column for column in columns if column in performance.columns]
    return scenario_kpis(performance)[available]


def format_percentage_points(value: object) -> str:
    """Format a ratio change as business-friendly percentage points."""
    if pd.isna(value):
        return "—"
    number = float(value)
    sign = "+" if number > 0 else ""
    return f"{sign}{number * 100:.2f} percentage points"


def comparison_display_table(performance: pd.DataFrame) -> pd.DataFrame:
    """Create a presentation-only comparison table; source values stay numeric."""
    table = scenario_comparison(performance).copy()
    for column in ("Service_Level_Change", "Capacity_Utilization_Change", "Allocation_Rate_Change"):
        table[column] = table[column].map(format_percentage_points)
    table["Backlog_Change"] = table["Backlog_Change"].map(
        lambda value: "—" if pd.isna(value) else f"{float(value):+,.0f}"
    )
    return table


def scenario_insights(performance: pd.DataFrame) -> list[str]:
    """Return deterministic decision-support observations from Stage 5 rows."""
    table = scenario_kpis(performance)
    alternatives = table[table["Scenario"].ne("Baseline")]
    if alternatives.empty:
        return ["No alternative scenario is available for comparison."]
    pressure = alternatives.sort_values(
        ["Capacity_Utilization_Change", "Scenario"], ascending=[False, True], kind="mergesort"
    ).iloc[0]
    insights = [
        f"Greatest capacity pressure: {pressure['Scenario']} ({format_percentage_points(pressure['Capacity_Utilization_Change'])} utilization versus Baseline)."
    ]
    backlog_rows = alternatives[alternatives["Total_Backlog"] > 0]
    if backlog_rows.empty:
        insights.append("No alternative scenario creates backlog in the selected horizon.")
    else:
        affected = ", ".join(backlog_rows["Scenario"].astype(str))
        insights.append(f"Backlog is created by: {affected}.")
    statuses = ", ".join(
        f"{row.Scenario}: {row.Performance_Status}" for row in alternatives.itertuples()
    )
    insights.append(f"Performance status: {statuses}.")
    return insights


def allocation_plant_summary(allocation: pd.DataFrame, performance: pd.DataFrame) -> pd.DataFrame:
    """Combine allocation totals with authoritative Stage 5 plant KPIs."""
    allocated = allocation.groupby(["Scenario", "Plant_ID"], as_index=False).agg(
        Allocated_Qty=("Allocated_Qty", "sum"), Backlog=("Backlog", "sum")
    )
    plant_kpis = performance.loc[
        performance["Aggregation_Level"].eq("Scenario × Plant"),
        ["Scenario", "Plant_ID", "Total_Scenario_Capacity", "Remaining_Capacity", "Performance_Status"],
    ]
    return allocated.merge(plant_kpis, on=["Scenario", "Plant_ID"], how="left").sort_values(
        ["Scenario", "Plant_ID"], kind="mergesort"
    ).reset_index(drop=True)


def _default_output_dir() -> Path:
    """Use the approved 2017 run when it is already available."""
    candidate = PROCESSED_ROOT / "scenario_runs" / "20170101_20171231"
    if (candidate / "performance_result.csv").exists():
        return candidate
    return PROCESSED_ROOT


def _render_kpi_cards(row: pd.Series) -> None:
    cards = st.columns(5)
    values = [
        ("Service Level", f"{row['Service_Level']:.1%}"),
        ("Capacity Utilization", f"{row['Capacity_Utilization']:.1%}"),
        ("Allocation Rate", f"{row['Allocation_Rate']:.1%}"),
        ("Backlog", f"{row['Total_Backlog']:,.0f}"),
        ("Status", str(row["Performance_Status"])),
    ]
    for card, (label, value) in zip(cards, values):
        card.metric(localize(label), value)


def _run_controls() -> None:
    st.sidebar.header(t('ui.run_controls.6d1271759214'))
    start = st.sidebar.date_input(t('ui.run_controls.41a591c1a92a'), value=pd.Timestamp("2017-01-01").date(), key='ui_run_controls_date_input_2')
    end = st.sidebar.date_input(t('ui.run_controls.f2f154d87898'), value=pd.Timestamp("2017-12-31").date(), key='ui_run_controls_date_input_3')
    demand_pct = st.sidebar.number_input(t('ui.run_controls.3f4ea5cf5e11'), min_value=0.0, value=10.0, step=1.0, key='ui_run_controls_number_input_4')
    capacity_pct = st.sidebar.number_input(
        t('ui.run_controls.135bc0b63887'), min_value=0.0, max_value=100.0, value=20.0, step=1.0
    , key='ui_run_controls_number_input_5')
    legacy_output_dir = PROCESSED_ROOT / "scenario_runs" / f"{start:%Y%m%d}_{end:%Y%m%d}"
    legacy_output_exists = legacy_output_dir.exists()
    if legacy_output_exists:
        st.sidebar.warning(t('ui.run_controls.output_exists', path=legacy_output_dir))
    if not (PROCESSED_ROOT / "planning_snapshot.csv").exists():
        st.sidebar.info(t('ui.run_controls.0b25b0d4b035'))
        return
    plants = pd.read_csv(PROCESSED_ROOT / "planning_snapshot.csv", usecols=["Plant_ID"])["Plant_ID"].dropna().unique().tolist()
    disruption_plant = st.sidebar.selectbox(t('ui.run_controls.39b3fb4803d5'), sorted(plants), index=0, key='ui_run_controls_selectbox_6')
    if st.sidebar.button(t('ui.run_controls.b18bba05ab1d'), type="primary", key='ui_run_controls_button_7',
                          disabled=legacy_output_exists):
        try:
            outputs = run_planning(
                DATA_ROOT,
                start,
                end,
                demand_surge_pct=demand_pct,
                capacity_disruption_pct=capacity_pct,
                disruption_plant=disruption_plant,
            )
            st.session_state["scenario_output_dir"] = str(outputs["performance_result"].parent)
            st.sidebar.success(t('ui.run_controls.add943564be9'))
        except (PlanningRunError, FileNotFoundError, ValueError) as exc:
            st.sidebar.error(diagnostic(str(exc)))


def _overview(performance: pd.DataFrame, scenario: pd.DataFrame) -> None:
    st.subheader(t('nav.scenario_overview'))
    selected = st.selectbox(t('ui.overview.2fcb5d374697'), scenario["Scenario"].tolist(), key='ui_overview_selectbox_2',
                            format_func=lambda v, locale=current_locale(): ui_shell.scenario_label(v, locale))
    row = scenario.loc[scenario["Scenario"].eq(selected)].iloc[0]
    _render_kpi_cards(row)
    st.caption(t('ui.overview.44e116cb23c9'))
    plant_rows = performance[
        (performance["Aggregation_Level"] == "Scenario × Plant")
        & (performance["Scenario"] == selected)
    ]
    if not plant_rows.empty and px is not None:
        fig = _plotly_bar(plant_rows, x="Plant_ID", y="Capacity_Utilization", color="Performance_Status", title=t("display.6cc1ad870b23"))
        fig.update_yaxes(tickformat=".0%")
        st.plotly_chart(fig, use_container_width=True)



def _display_scenario_insight(message: str, *, locale: str | None = None) -> str:
    """Translate owned legacy summary templates; keep dynamic IDs/statuses raw."""
    import re
    patterns = [
        (r'Greatest capacity pressure: (.*) \((.*) utilization versus Baseline\)\.',
         'insight.pressure', ('scenario', 'change')),
        (r'Backlog is created by: (.*)\.', 'insight.backlog', ('scenarios',)),
        (r'Performance status: (.*)\.', 'insight.status', ('statuses',)),
    ]
    for pattern, key, names in patterns:
        match = re.fullmatch(pattern, message)
        if match:
            params = dict(zip(names, match.groups()))
            if 'change' in params:
                params['change'] = params['change'].replace(
                    ' percentage points', ' ' + t('unit.percentage_points', locale=locale))
            return t(key, locale=locale, **params)
    return localize(message, locale=locale)


def _comparison(performance: pd.DataFrame) -> None:
    st.subheader(t('nav.scenario_comparison'))
    comparison = scenario_comparison(performance)
    st.caption(t('ui.comparison.b49820e435da'))
    display_table = comparison_display_table(performance)
    for column in ('Service_Level_Change', 'Capacity_Utilization_Change', 'Allocation_Rate_Change'):
        display_table[column] = display_table[column].str.replace(
            'percentage points', t('unit.percentage_points'), regex=False)
    _display_dataframe(display_table, use_container_width=True, hide_index=True)
    if px is None:
        st.caption(t('ui.comparison.72250b005b4e'))
        for insight in scenario_insights(performance):
            st.write(t('ui.render_readiness_report.9a4a817443e2' , p0=_display_scenario_insight(insight)))
        return
    chart = comparison.melt(
        id_vars="Scenario",
        value_vars=["Service_Level", "Capacity_Utilization", "Allocation_Rate"],
        var_name="KPI",
        value_name="Value",
    )
    fig = _plotly_bar(
        chart, x="Scenario", y="Value", color="Scenario", facet_col="KPI", facet_col_wrap=2,
        title=t("display.bdff9b71cf20"),
    )
    fig.update_yaxes(tickformat=".0%")
    st.plotly_chart(fig, use_container_width=True)
    changes = comparison.melt(
        id_vars="Scenario",
        value_vars=["Service_Level_Change", "Capacity_Utilization_Change", "Allocation_Rate_Change"],
        var_name="KPI",
        value_name="Change",
    )
    changes["KPI"] = changes["KPI"].str.replace("_Change", "", regex=False).str.replace("_", " ")
    changes = changes[changes["Scenario"].ne("Baseline")]
    change_fig = _plotly_bar(
        changes, x="KPI", y="Change", color="Scenario", barmode="group",
        title=t("display.2ace4a80635a"),
    )
    change_fig.update_yaxes(tickformat="+.2%")
    st.plotly_chart(change_fig, use_container_width=True)
    st.markdown(t('ui.comparison.d22f11ca25a3'))
    for insight in scenario_insights(performance):
        st.write(t('ui.render_readiness_report.9a4a817443e2' , p0=_display_scenario_insight(insight)))
    backlog_fig = _plotly_bar(
        comparison, x="Scenario", y="Total_Backlog", color="Scenario",
        title=t("display.1bb929c3d0bc"),
    )
    st.plotly_chart(backlog_fig, use_container_width=True)


def _allocation_detail(allocation: pd.DataFrame) -> None:
    st.subheader(t('nav.capacity_allocation_detail'))
    scenarios = sorted(allocation["Scenario"].unique())
    scenario = st.selectbox(t('ui.allocation_detail.96f7a6b3a027'), scenarios, key="detail_scenario",
                            format_func=lambda v, locale=current_locale(): ui_shell.scenario_label(v, locale))
    frame = allocation[allocation["Scenario"].eq(scenario)]
    plants = sorted(frame["Plant_ID"].unique())
    plant = st.selectbox(t('ui.allocation_detail.0bd287f6ce17'), plants, key="detail_plant")
    frame = frame[frame["Plant_ID"].eq(plant)]
    # Capacity is shared at Scenario × Plant × Week; use prepared Stage 5
    # plant KPIs rather than summing repeated row capacity.
    try:
        output_dir = Path(st.session_state.get("scenario_output_dir", _default_output_dir()))
        performance = load_dashboard_outputs(output_dir)["performance"]
        summary = allocation_plant_summary(allocation, performance)
        _display_dataframe(
            summary[(summary["Scenario"] == scenario) & (summary["Plant_ID"] == plant)],
            use_container_width=True, hide_index=True,
        )
    except (FileNotFoundError, ValueError):
        st.warning(t('ui.allocation_detail.40a0b2213a9f'))
    columns = [
        "Order_Date", "Product Card Id", "Product Name", "Planning_Priority",
        "Net_Demand", "Allocated_Qty", "Backlog", "Remaining_Capacity", "Allocation_Reason",
    ]
    _display_dataframe(frame[columns].sort_values(["Order_Date", "Planning_Priority", "Product Card Id"], ascending=[True, False, True]), use_container_width=True, hide_index=True)



def _csv_preview(uploaded_file) -> tuple[pd.DataFrame | None, str | None]:
    """Read an uploaded CSV for headers and status choices without saving it."""
    if uploaded_file is None:
        return None, None
    try:
        frame = pd.read_csv(BytesIO(uploaded_file.getvalue()), dtype=str, keep_default_na=False)
    except (ValueError, UnicodeError, pd.errors.ParserError) as exc:
        return None, f"{uploaded_file.name}: could not read CSV: {exc}"
    if frame.columns.duplicated().any():
        return None, f"{uploaded_file.name}: duplicate column names are not supported. Rename them before upload."
    if frame.empty:
        return None, f"{uploaded_file.name}: CSV has a header but no data rows."
    return frame, None


def _suggested_column(canonical: str, columns: list[str]) -> str:
    candidates = [canonical, *CSV_FIELD_ALIASES.get(canonical, [])]
    by_casefold = {column.casefold(): column for column in columns}
    for candidate in candidates:
        if candidate in columns:
            return candidate
        if candidate.casefold() in by_casefold:
            return by_casefold[candidate.casefold()]
    return ""


def _render_column_mapping(dataset: str, preview: pd.DataFrame | None, demand_format: str,
                           uploaded_file=None) -> dict[str, str]:
    """Render required/optional canonical field mappings for one uploaded file."""
    uploaded = uploaded_file or st.session_state.get(f"upload_widget_{dataset}")
    if preview is None or uploaded is None:
        return {}
    columns = [str(column) for column in preview.columns]
    if dataset == "demand":
        required = (["Product_ID", "Demand_Qty", "Week"] if demand_format == "WEEKLY"
                    else ["Product_ID", "Order_Line_ID", "Date", "Quantity", "Status"])
        optional = (["Plant_ID", "Status", "Quantity_Unit", "Coverage_Status"] if demand_format == "WEEKLY"
                    else ["Plant_ID", "Quantity_Unit"])
    else:
        _, required, optional = CSV_INPUT_SCHEMAS[dataset]
    mapping: dict[str, str] = {}
    with st.expander(t('ui.render_column_mapping.1aa8bdd83602' , p0=localize(CSV_INPUT_SCHEMAS[dataset][0]), p1=len(preview)), expanded=False):
        st.caption(t('ui.render_column_mapping.1f745027bf3c'))
        st.selectbox(t('ui.render_column_mapping.168dc92a7edb'), ["USER_PROVIDED", "SYNTHETIC", "SYNTHETIC_EXAMPLE", "DERIVED", "REFERENCE_INPUT"],
                     key=f"provenance_{dataset}", help=t('ui.render_column_mapping.3e1ff823b2c1'), format_func=lambda value, locale=current_locale(): localize(value, locale=locale))
        for canonical in [*required, *optional]:
            suggested = _suggested_column(canonical, columns)
            options = ["— not provided —", *columns]
            index = options.index(suggested) if suggested else 0
            selected = st.selectbox(
                t('ui.render_column_mapping.380e3dbd6730' , p0=canonical, p1=' *' if canonical in required else ''), options,
                index=index, key=f"map_{dataset}_{canonical}_{uploaded.name}",
                format_func=lambda value, locale=current_locale(): (
                    localize(value, locale=locale) if value == "— not provided —" else value),
            )
            if selected != "— not provided —":
                mapping[canonical] = selected
    return mapping


def _preview_identifiers(preview: pd.DataFrame | None, column: str | None) -> list[str]:
    if preview is None or not column:
        return []
    return sorted(preview[column].astype(str).unique().tolist())


def _suggested_horizon(preview: pd.DataFrame | None, mapping: dict[str, str], demand_format: str) -> tuple[date, date]:
    """Suggest a Sunday-ending horizon from the mapped demand dates."""
    today = date.today()
    fallback = today + timedelta(days=(6 - today.weekday()) % 7)
    column = mapping.get("Week" if demand_format == "WEEKLY" else "Date")
    if preview is None or not column:
        return fallback, fallback
    dates = pd.to_datetime(preview[column], errors="coerce").dropna()
    if dates.empty:
        return fallback, fallback
    weeks = dates + pd.to_timedelta(6 - dates.dt.weekday, unit="D")
    return weeks.min().date(), weeks.max().date()


def _render_readiness_report(report: dict) -> None:
    """Display validation findings, provenance, assumptions, and coverage."""
    if report.get("Status") == "READY":
        st.success(t('ui.render_readiness_report.83046a7eb880'))
    else:
        st.error(t('ui.render_readiness_report.58708ef07aaf'))
    for error in report.get("Errors", []):
        st.write(t('ui.render_readiness_report.9a4a817443e2' , p0=error))
    for warning in report.get("Warnings", []):
        st.caption(t('ui.render_readiness_report.4f8744d1dc3a' , p0=localize(warning)))
    capabilities = report.get("Capabilities", {})
    if capabilities:
        _display_dataframe(pd.DataFrame([{"Capability": key, "Status": value} for key, value in capabilities.items()]),
                     hide_index=True, use_container_width=True)
    sources = report.get("Sources", [])
    if sources:
        st.markdown(t('ui.render_readiness_report.2271a9da1e2f'))
        view = pd.DataFrame(sources)
        columns = [column for column in ["Dataset", "Rows", "Columns", "Classification", "Version"] if column in view]
        _display_dataframe(view[columns], hide_index=True, use_container_width=True)
    assumptions = report.get("Assumptions", [])
    if assumptions:
        st.markdown(t('ui.render_readiness_report.82be97b2a77c'))
        _display_dataframe(pd.DataFrame(assumptions), hide_index=True, use_container_width=True)
    derived = report.get("Derived_Values", [])
    if derived:
        with st.expander(t('ui.render_readiness_report.b5effd83e40f')):
            st.json(derived)
    configured = report.get("Explicit_Configuration")
    if configured:
        with st.expander(t('ui.render_readiness_report.05fa93f3271e')):
            st.json(configured)
    unavailable = report.get("Unavailable_Capabilities", [])
    if unavailable:
        st.caption(localize("Unavailable capabilities: ") + (", ".join(unavailable)))


def _build_upload_config(*, uploads: dict, mappings: dict, demand_format: str, status_eligibility: dict,
                         already_qualified: bool, source_is_complete: bool, quantity_step: float,
                         assumption_version: str, start_week: date, end_week: date, interpretation: str,
                         surge_pct: float, disruption_pct: float, disrupted_plants: list[str], lost_sales_pct: float,
                         assumptions: dict) -> tuple[dict, list[str]]:
    """Build the established JSON config shape from the upload form values."""
    errors: list[str] = []
    for dataset in ["products", "plants", "product_plant_mapping", "demand"]:
        if uploads.get(dataset) is None:
            errors.append(f"Upload the required {CSV_INPUT_SCHEMAS[dataset][0]} CSV.")
    if start_week > end_week:
        errors.append("Planning start week must be on or before end week.")
    if not math.isfinite(float(surge_pct)) or float(surge_pct) < -100:
        errors.append("Demand change must be -100% or higher.")
    if start_week.weekday() != 6 or end_week.weekday() != 6:
        errors.append("Planning horizon dates must be Sundays (week-ending dates).")
    files = {}
    for dataset, uploaded in uploads.items():
        if uploaded is None:
            continue
        mapping = mappings.get(dataset, {})
        required = CSV_INPUT_SCHEMAS[dataset][1]
        if dataset == "demand":
            required = (["Product_ID", "Demand_Qty", "Week"] if demand_format == "WEEKLY"
                        else ["Product_ID", "Order_Line_ID", "Date", "Quantity", "Status"])
        errors.extend(f"{CSV_INPUT_SCHEMAS[dataset][0]}: map required field {field}."
                      for field in required if field not in mapping)
        if len(set(mapping.values())) != len(mapping):
            errors.append(f"{CSV_INPUT_SCHEMAS[dataset][0]}: a source column is mapped more than once.")
        if mapping:
            files[dataset] = {
                "path": f"{dataset}.csv", "columns": mapping,
                "provenance": st.session_state.get(f"provenance_{dataset}", "USER_PROVIDED"),
            }

    assumptions_out: dict[str, object] = {}
    capacity_calibration: dict[str, object] | None = None
    if uploads.get("products") is not None:
        if "Quantity_Unit" not in mappings.get("products", {}) and assumptions["quantity_unit"].strip():
            assumptions_out["quantity_unit"] = assumptions["quantity_unit"].strip()
        priority_provided = "Planning_Priority" in mappings.get("products", {}) or uploads.get("priorities") is not None
        if not priority_provided and assumptions["use_priority"]:
            assumptions_out["planning_priority"] = int(assumptions["planning_priority"])
        elif not priority_provided:
            errors.append("Provide Planning_Priority in Products or upload Priorities, or explicitly enable the common priority assumption.")
    lines_mode = uploads.get("lines") is not None
    errors.extend(_line_material_upload_errors(uploads))
    if lines_mode:
        pass  # Lines give hours per unit and plant hour pools; factors and capacity must not be supplied.
    elif uploads.get("workload_factors") is None:
        if assumptions["use_factor"] and assumptions["workload_unit"].strip():
            assumptions_out["uniform_workload_factor"] = float(assumptions["uniform_factor"])
            assumptions_out["workload_unit"] = assumptions["workload_unit"].strip()
        else:
            errors.append("Upload capacity used per unit, or explicitly enable one assumed value for all products and its capacity unit.")
    if uploads.get("initial_inventory") is None:
        if assumptions["zero_inventory"]:
            assumptions_out["initial_inventory"] = "ZERO"
        else:
            errors.append("Upload Initial inventory or explicitly assume zero initial inventory.")
    backlog_embedded = uploads.get("initial_inventory") is not None and "Beginning_Backlog" in mappings.get("initial_inventory", {})
    if uploads.get("opening_backlog") is None and not backlog_embedded:
        if assumptions["zero_backlog"]:
            assumptions_out["opening_backlog"] = "ZERO"
        else:
            errors.append("Upload Opening backlog or explicitly assume zero opening backlog.")
    if uploads.get("external_receipts") is None:
        if assumptions["no_receipts"]:
            assumptions_out["external_receipts"] = "NONE"
        else:
            errors.append("Upload External receipts or explicitly declare that no external receipts are modeled.")
    if lines_mode:
        pass
    elif uploads.get("weekly_capacity") is None:
        if assumptions["capacity_calibration"]:
            capacity_calibration = {
                "start_week": start_week.isoformat(), "end_week": end_week.isoformat(),
                "target_utilization": float(assumptions["target_utilization"]),
                "capacity_version": "ui-synthetic-calibration-v1",
            }
        else:
            errors.append("Upload Weekly capacity or explicitly choose synthetic demand-calibrated capacity.")

    config = {
        "data_mode": "USER_DATA", "assumption_version": assumption_version.strip(),
        "planning_interpretation": interpretation,
        "planning_start_week": start_week.isoformat(), "planning_end_week": end_week.isoformat(),
        "quantity_step": float(quantity_step), "allocation_policy": "PRIORITY_NET_UNITS_BACKLOG_FIRST_WITHIN_PRODUCT",
        "demand_format": demand_format, "files": files, "assumptions": assumptions_out,
        "scenarios": [
            {"Scenario": "Baseline", "Demand_Multiplier": 1.0, "Capacity_Multiplier": 1.0,
             "Disruption_Plants": [], "Disruption_Weeks": None, "Lost_Sales_Pct": float(lost_sales_pct)},
            {"Scenario": "Demand_Surge", "Demand_Multiplier": 1 + surge_pct / 100, "Capacity_Multiplier": 1.0,
             "Disruption_Plants": [], "Disruption_Weeks": None, "Lost_Sales_Pct": float(lost_sales_pct)},
            {"Scenario": "Capacity_Disruption", "Demand_Multiplier": 1.0, "Capacity_Multiplier": 1 - disruption_pct / 100,
             "Disruption_Plants": disrupted_plants, "Disruption_Weeks": None, "Lost_Sales_Pct": float(lost_sales_pct)},
            {"Scenario": "Combined_Stress", "Demand_Multiplier": 1 + surge_pct / 100,
             "Capacity_Multiplier": 1 - disruption_pct / 100,
             "Disruption_Plants": disrupted_plants, "Disruption_Weeks": None, "Lost_Sales_Pct": float(lost_sales_pct)},
        ],
    }
    if capacity_calibration is not None:
        # The CSV adapter reads this established top-level configuration key.
        config["capacity_calibration"] = capacity_calibration
    if status_eligibility:
        config["status_eligibility"] = status_eligibility
        config["eligibility_version"] = "streamlit-status-map-v1"
    elif demand_format == "WEEKLY" and already_qualified:
        config["qualification_basis"] = "ALREADY_QUALIFIED_INPUT"
    elif demand_format == "ORDER_LINES":
        errors.append("Map and classify every source order status before validating order-line demand.")
    if demand_format == "ORDER_LINES":
        config["source_is_complete"] = source_is_complete
    if not assumption_version.strip():
        errors.append("Provide an assumption version to identify this input and scenario bundle.")
    return config, errors


def _line_material_upload_errors(uploads: dict) -> list[str]:
    """Which line and material files belong together (same rules as the loader, stated before validation)."""
    present = {dataset for dataset in ENTERPRISE_DATASETS if uploads.get(dataset) is not None}
    errors: list[str] = []
    if not present:
        return errors
    label = lambda dataset: CSV_INPUT_SCHEMAS[dataset][0]
    if present - {"lines"} and "lines" not in present:
        errors.append("Line and material files need the Production lines file: upload Production lines, "
                      "Line products and run rates, and Changeover times.")
    if "lines" in present:
        errors.extend(f"Production lines need the {label(dataset)} file." for dataset in ("line_products", "changeovers")
                      if dataset not in present)
    material_files = present & set(MATERIAL_DATASETS)
    if material_files:
        errors.extend(f"Material files need the {label(dataset)} file." for dataset in ("materials", "bom", "material_inventory")
                      if dataset not in present)
    return errors


def _blocked_upload_report(errors: list[str]) -> dict:
    return {"Status": "BLOCKED", "Data_Mode": "USER_DATA", "Sources": [], "Assumptions": [],
            "Derived_Values": [], "Unavailable_Capabilities": ["Demand_Qualification", "Workload_Planning",
            "Sequential_Inventory", "Backlog_Planning", "Scenario_Comparison"], "Errors": errors,
            "Warnings": [], "Capabilities": {}}


def _upload_configuration_summary(config: dict) -> dict:
    return {
        "Demand_Format": config.get("demand_format"),
        "Qualification_Basis": config.get("qualification_basis", "STATUS_MAPPING"),
        "Status_Eligibility": config.get("status_eligibility", {}),
        "Planning_Horizon": [config.get("planning_start_week"), config.get("planning_end_week")],
        "Planning_Interpretation": config.get("planning_interpretation"),
        "Quantity_Step": config.get("quantity_step"),
        "Assumption_Version": config.get("assumption_version"),
        "Scenarios": config.get("scenarios", []),
    }


def _validate_uploaded_config(config: dict, uploads: dict) -> dict:
    """Run the canonical intake validator directly against uploaded bytes."""
    from src.csv_planning_inputs import InputValidationError, load_csv_planning_inputs

    payloads = {f"{dataset}.csv": uploaded.getvalue() for dataset, uploaded in uploads.items() if uploaded is not None}

    def reader(path: Path, encoding: str) -> pd.DataFrame:
        try:
            return pd.read_csv(BytesIO(payloads[path.name]), dtype=str, keep_default_na=False, encoding=encoding)
        except KeyError as exc:
            raise OSError(f"{path.name}: uploaded file bytes are unavailable") from exc

    try:
        report = load_csv_planning_inputs(config, Path("."), reader=reader).report
    except InputValidationError as exc:
        report = exc.report
    report["Explicit_Configuration"] = _upload_configuration_summary(config)
    return report


def _write_upload_inputs(upload_dir: Path, config: dict, uploads: dict) -> None:
    """Materialize only for the runner's existing path-based CSV interface."""
    for dataset, uploaded in uploads.items():
        if uploaded is not None:
            (upload_dir / f"{dataset}.csv").write_bytes(uploaded.getvalue())
    (upload_dir / "config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")


def _upload_columns(dataset: str, demand_format: str) -> tuple[list[str], list[str]]:
    """Required and optional columns of one upload (demand depends on the chosen format)."""
    if dataset == "demand":
        if demand_format == "WEEKLY":
            return ["Product_ID", "Week", "Demand_Qty"], ["Plant_ID", "Status", "Quantity_Unit", "Coverage_Status"]
        return ["Order_Line_ID", "Product_ID", "Date", "Quantity", "Status"], ["Plant_ID", "Quantity_Unit"]
    _, required, optional = CSV_INPUT_SCHEMAS[dataset]
    return list(required), list(optional)


def _upload_format_help(dataset: str, demand_format: str) -> str:
    """Help text for an uploader: columns in the template order, required or optional, what to fill in."""
    required, optional = _upload_columns(dataset, demand_format)
    template = REPOSITORY_ROOT / "examples" / "planning" / "templates" / f"{dataset}.csv"
    header: list[str] = []
    if template.exists() and not (dataset == "demand" and demand_format != "WEEKLY"):
        header = template.read_text(encoding="utf-8").splitlines()[0].split(",")
    columns = [c for c in header if c in required + optional]
    columns += [c for c in required + optional if c not in columns]
    lines = [t("upload.format.intro" if header else "upload.format.intro_no_template"), ""]
    if dataset == "demand":
        lines[0:0] = [t("upload.format.demand_weekly" if demand_format == "WEEKLY" else "upload.format.demand_orders"), ""]
    for number, column in enumerate(columns, 1):
        tag = t("upload.required") if column in required else t("upload.optional")
        lines.append(t("upload.format.line", n=number, column=column, tag=tag, text=t("upload.col." + column)))
    lines += ["", t("upload.format.order_note")]
    return "\n".join(lines)


def _user_csv_upload_workflow() -> None:
    """Upload, map, validate, and execute user CSVs through the existing runner."""
    st.subheader(t('ui.user_csv_upload_workflow.9cc5634cda5d'))
    ui_shell.info_tip(t('ui.user_csv_upload_workflow.7f92cfa151a3'))
    ui_shell.step(1, t("shell.data.step_format"))
    demand_format = st.radio(t('ui.user_csv_upload_workflow.b95a1f51b901'), ["WEEKLY", "ORDER_LINES"], horizontal=True, label_visibility="collapsed", key="upload_demand_format", format_func=lambda value, locale=current_locale(): ui_shell.code_label(value, locale=locale))
    required_uploads = {"products", "plants", "product_plant_mapping", "demand"}
    ui_shell.step(2, t("shell.data.step_upload"))
    ui_shell.info_tip(t('ui.user_csv_upload_workflow.2098ebab834b'))
    # Owner-approved notice 2026-12-05 (Copilot item 9c): uploaded plans may be summarized for the AI service.
    st.info(t("shell.data.ai_notice"), icon=":material/info:")
    with st.expander(t('ui.user_csv_upload_workflow.02d310afbef5'), icon=":material/download:"):
        template_columns = st.columns(3)
        template_names = ["products", "plants", "product_plant_mapping", "demand", "weekly_capacity",
                          "initial_inventory", "workload_factors", "external_receipts", "opening_backlog",
                          *ENTERPRISE_DATASETS]
        for index, name in enumerate(template_names):
            path = REPOSITORY_ROOT / "examples" / "planning" / "templates" / f"{name}.csv"
            template_columns[index % 3].download_button(t('ui.user_csv_upload_workflow.6fa9e12bf7fc' , p0=localize(CSV_INPUT_SCHEMAS[name][0])),
                path.read_bytes(), file_name=f"{name}.csv", mime="text/csv", key=f"download_template_{name}")

    uploads: dict[str, object] = {}
    previews: dict[str, pd.DataFrame | None] = {}
    parse_errors: list[str] = []
    progress = st.empty()
    lines_mode = (st.session_state.get("upload_widget_lines") is not None
                  or st.session_state.get(_USER_UPLOAD_DATA_KEY, {}).get("lines") is not None)
    required_columns = st.columns(2)
    optional_count = sum(1 for dataset in CSV_INPUT_SCHEMAS
                         if dataset not in required_uploads and dataset not in ENTERPRISE_DATASETS)
    optional_columns = st.expander(t("shell.data.optional_files", n=optional_count),
                                   icon=":material/add_circle:").columns(2)
    enterprise_box = st.expander(t("shell.data.enterprise_files", n=len(ENTERPRISE_DATASETS)),
                                 icon=":material/factory:", expanded=lines_mode)
    enterprise_box.caption(t("upload.lines.intro"))
    enterprise_columns = enterprise_box.columns(2)
    positions = {"required": 0, "optional": 0, "enterprise": 0}
    for dataset, (label, _, _) in CSV_INPUT_SCHEMAS.items():
        group = ("required" if dataset in required_uploads else
                 "enterprise" if dataset in ENTERPRISE_DATASETS else "optional")
        columns = {"required": required_columns, "optional": optional_columns, "enterprise": enterprise_columns}[group]
        replaced = lines_mode and dataset in REPLACED_BY_LINES
        with columns[positions[group] % 2]:
            positions[group] += 1
            st.file_uploader(t('ui.user_csv_upload_workflow.8cbaa55a52ef' , p0=localize(label), p1=t('upload.required') if dataset in required_uploads else t('upload.optional')),
                             type=["csv"], accept_multiple_files=False, key=f"upload_widget_{dataset}",
                             help=_upload_format_help(dataset, demand_format), disabled=replaced)
            uploaded = st.session_state.get(f"upload_widget_{dataset}")
            if uploaded is not None:
                st.session_state.setdefault(_USER_UPLOAD_DATA_KEY, {})[dataset] = (uploaded.name, uploaded.getvalue())
            else:
                retained = st.session_state.get(_USER_UPLOAD_DATA_KEY, {}).get(dataset)
                if retained is not None:
                    uploaded = _StoredCSVUpload(*retained)
                    if not replaced:
                        st.caption(t('ui.user_csv_upload_workflow.3de7154cc847' , p0=uploaded.name))
            if replaced:
                # Kept in the session but not used while lines are uploaded (the loader rejects both together).
                st.caption(t("upload.lines.replaced"))
                uploaded = None
        uploads[dataset] = uploaded
        if uploaded is not None:
            previews[dataset], error = _csv_preview(uploaded)
            if error:
                parse_errors.append(error)
    done = sum(1 for dataset in required_uploads if uploads[dataset] is not None)
    progress.progress(done / len(required_uploads),
                      text=t("shell.data.required_progress", done=done, total=len(required_uploads)))

    status_rows = [
        {"Dataset": localize(label), "Requirement": localize("Required" if dataset in required_uploads else "Optional / assumption may replace"),
         "Status": localize("Uploaded" if uploads[dataset] is not None else "Missing"),
         t("upload.next.heading"): t("upload.next.present" if uploads[dataset] is not None else
                                    "upload.next.required" if dataset in required_uploads else "upload.next.optional")}
        for dataset, (label, _, _) in CSV_INPUT_SCHEMAS.items()
    ]
    with st.expander(t("shell.data.checklist"), icon=":material/checklist:"):
        _display_dataframe(pd.DataFrame(status_rows), hide_index=True, width="stretch")
    for error in parse_errors:
        st.error(diagnostic(error))

    already_qualified = False
    source_is_complete = False
    ui_shell.step(3, t("shell.data.step_settings"))
    with st.form("user_csv_planning_form"):
        st.markdown(t('ui.user_csv_upload_workflow.6ef555493380'))
        mappings = {
            dataset: _render_column_mapping(dataset, previews.get(dataset), demand_format, uploads[dataset])
            for dataset, uploaded in uploads.items() if uploaded is not None and previews.get(dataset) is not None
        }
        demand_preview = previews.get("demand")
        status_source = mappings.get("demand", {}).get("Status")
        status_values = sorted(demand_preview[status_source].astype(str).unique().tolist()) if demand_preview is not None and status_source else []
        status_eligibility: dict[str, bool] = {}
        if status_values:
            st.markdown(t('ui.user_csv_upload_workflow.b5718aaa4a47'))
            st.markdown(t('ui.user_csv_upload_workflow.74f27912d7a7'))
            for index, status in enumerate(status_values):
                choice = st.selectbox(t('ui.user_csv_upload_workflow.7f61c6cb867b' , p0=status), ["Choose…", "Qualified", "Excluded"],
                                      key=f"eligibility_{index}_{status}", format_func=lambda value, locale=current_locale(): localize(value, locale=locale))
                if choice != "Choose…":
                    status_eligibility[status] = choice == "Qualified"
        elif demand_format == "WEEKLY" and demand_preview is not None:
            already_qualified = st.checkbox(t('ui.user_csv_upload_workflow.49d6ae885be6'), value=False, key='upload_ui_user_csv_upload_workflow_checkbox_43')

        if demand_format == "ORDER_LINES" and demand_preview is not None:
            source_is_complete = st.checkbox(t('ui.user_csv_upload_workflow.2982f08bede9'), value=False,
                                               help=t('ui.user_csv_upload_workflow.12ba9cf2e711'), key='upload_ui_user_csv_upload_workflow_checkbox_45')

        st.markdown(t('ui.user_csv_upload_workflow.7cf9fcf017be'))
        start_default, end_default = _suggested_horizon(demand_preview, mappings.get("demand", {}), demand_format)
        horizon_widget_key = f"{demand_format}_{start_default.isoformat()}_{end_default.isoformat()}"
        date_cols = st.columns(2)
        with date_cols[0]:
            start_week = st.date_input(t('ui.user_csv_upload_workflow.3e0fd01065a6'), value=start_default,
                                       key=f"upload_start_week_{horizon_widget_key}", help=t('planning.help.date_start'))
        with date_cols[1]:
            end_week = st.date_input(t('ui.user_csv_upload_workflow.c2e1866609b6'), value=end_default,
                                     key=f"upload_end_week_{horizon_widget_key}", help=t('planning.help.date_end'))
        interpretation = st.selectbox(t('ui.user_csv_upload_workflow.f1b413244e48'), ["USER_PROVIDED_PLAN", "RETROSPECTIVE"], key="upload_interpretation", format_func=lambda value, locale=current_locale(): ui_shell.code_label(value, locale=locale), help=t('planning.help.demand_basis'))
        assumption_version = st.text_input(t('ui.user_csv_upload_workflow.838b1873c8ea'), value="streamlit-user-upload-v1", key="upload_assumption_version", help=t('planning.help.assumption_version'))
        quantity_step = st.number_input(t('ui.user_csv_upload_workflow.b0fa4241919e'), min_value=0.0, value=0.0, step=1.0, key="upload_quantity_step", help=t('planning.help.quantity_step'))
        # Owner request (2026-12-04): demand may also decrease, down to -100% (zero demand),
        # so lower-demand / excess-inventory cases can be explored. Default stays +10%.
        surge_pct = st.number_input(t('ui.user_csv_upload_workflow.363490b8991e'), min_value=-100.0, value=10.0, step=1.0, key="upload_surge_pct", help=t('planning.help.surge'))
        disruption_pct = st.number_input(t('ui.user_csv_upload_workflow.8571395c8005'), min_value=0.0, max_value=100.0, value=20.0, step=1.0, key="upload_disruption_pct", help=t('planning.help.disruption'))
        plants = _preview_identifiers(previews.get("plants"), mappings.get("plants", {}).get("Plant_ID"))
        plants_key = "_".join(plants) or "none"
        disrupted_plants = st.multiselect(t('ui.user_csv_upload_workflow.955fc3a56a5a'), plants, default=plants[:1], key=f"upload_disrupted_plants_{plants_key}", help=t('planning.help.plants'))
        # Owner decision 2026-12-14 (Q7): a lost-sales percentage replaces the two-way policy choice.
        lost_sales_pct = st.number_input(t('live.lost_pct'), min_value=0.0, max_value=100.0, value=0.0, step=5.0,
                                         key="upload_lost_sales_pct", help=t('planning.help.lost_sales_pct'))

        with st.expander(t('ui.user_csv_upload_workflow.53f5e4818535')):
            st.markdown(t('ui.user_csv_upload_workflow.984844251384'))
            quantity_unit = st.text_input(t('ui.user_csv_upload_workflow.52a08ee9a085'), value="", key="upload_quantity_unit", help=t('planning.help.quantity_unit'))
            use_priority = st.checkbox(t('ui.user_csv_upload_workflow.350885b217bf'), value=False, key="upload_use_priority")
            assumed_priority = st.selectbox(t('ui.user_csv_upload_workflow.c7bb626a504f'), [1, 2, 3], index=1, key="upload_assumed_priority", format_func=lambda value, locale=current_locale(): localize(value, locale=locale), help=t('planning.help.priority'))
            if lines_mode:
                st.caption(t("upload.lines.options_disabled"))
            use_factor = st.checkbox(t('ui.user_csv_upload_workflow.0d92b4c13ed0'), value=False, key="upload_use_factor",
                                     disabled=lines_mode)
            uniform_factor = st.number_input(t('ui.user_csv_upload_workflow.540c922746b5'), min_value=0.000001, value=1.0, step=0.25, key="upload_uniform_factor", help=t('planning.help.factor'))
            workload_unit = st.text_input(t('ui.user_csv_upload_workflow.2cfdc8a6fe8f'), value="EqWU", key="upload_workload_unit", help=t('planning.help.workload_unit'))
            zero_inventory = st.checkbox(t('ui.user_csv_upload_workflow.92ca2fc427c4'), value=False, key="upload_zero_inventory")
            zero_backlog = st.checkbox(t('ui.user_csv_upload_workflow.99caf326c4ba'), value=False, key="upload_zero_backlog")
            no_receipts = st.checkbox(t('ui.user_csv_upload_workflow.c67ea6e1d864'), value=False, key="upload_no_receipts")
            calibrate_capacity = st.checkbox(t('ui.user_csv_upload_workflow.e10917b8fa24'), value=False, key="upload_calibrate_capacity", help=t('planning.help.capacity_calibration'), disabled=lines_mode)
            target_utilization = st.number_input(t('ui.user_csv_upload_workflow.a73f263428d9'), min_value=0.01, max_value=1.0, value=0.75, step=0.05, key="upload_target_utilization", help=t('planning.help.capacity_target'))

        ui_shell.step(4, t("shell.data.step_run"))
        actions = st.container(horizontal=True, gap="small")
        with actions:
            run_clicked = st.form_submit_button(t('ui.user_csv_upload_workflow.6e3fe7846156'), type="primary",
                                                icon=":material/play_arrow:")
            validate_clicked = st.form_submit_button(t('ui.user_csv_upload_workflow.9e85075f0c01'),
                                                     icon=":material/rule:")

    if not (validate_clicked or run_clicked):
        return
    config, config_errors = _build_upload_config(
        uploads=uploads, mappings=mappings, demand_format=demand_format, status_eligibility=status_eligibility,
        already_qualified=already_qualified, source_is_complete=source_is_complete,
        quantity_step=quantity_step, assumption_version=assumption_version,
        start_week=start_week, end_week=end_week, interpretation=interpretation,
        surge_pct=surge_pct, disruption_pct=disruption_pct, disrupted_plants=disrupted_plants,
        lost_sales_pct=lost_sales_pct,
        assumptions={"quantity_unit": quantity_unit, "use_priority": use_priority, "planning_priority": assumed_priority,
                    "use_factor": use_factor, "uniform_factor": uniform_factor, "workload_unit": workload_unit,
                    "zero_inventory": zero_inventory, "zero_backlog": zero_backlog, "no_receipts": no_receipts,
                    "capacity_calibration": calibrate_capacity, "target_utilization": target_utilization},
    )
    config_errors.extend(parse_errors)
    if demand_format == "ORDER_LINES" and not status_eligibility:
        config_errors.append("Map and classify every source order status before validating order-line demand.")
    if config_errors:
        report = _blocked_upload_report(config_errors)
        report["Explicit_Configuration"] = _upload_configuration_summary(config)
    else:
        report = _validate_uploaded_config(config, uploads)
    _render_readiness_report(report)
    if run_clicked and report.get("Status") != "READY":
        st.warning(t('ui.user_csv_upload_workflow.9c7c07f5dd1a'))
    if run_clicked and report.get("Status") == "READY":
        input_root = _session_runtime_root()
        output_root = input_root / "planning_upgrade_runs"
        input_root.mkdir(parents=True, exist_ok=True)
        try:
            # Kept for the session (not a temporary directory) so the live adjustment panel can
            # recalculate from the same inputs without a re-upload (SCOPE WP-B).
            upload_dir = Path(tempfile.mkdtemp(prefix="control_tower_upload_", dir=input_root))
            _write_upload_inputs(upload_dir, config, uploads)
            paths = run_csv_planning(config, inputs_dir=upload_dir, output_root=output_root)
            st.session_state["sequential_run_dir"] = str(paths["run_manifest"].parent)
            enterprise_views.remember_run_source(st.session_state, config, upload_dir)
            # SCOPE WP-8: keep only the session's latest upload folder.
            upload_cleanup.remove_previous_upload(st.session_state.get("_latest_upload_dir"), input_root, upload_dir)
            st.session_state["_latest_upload_dir"] = str(upload_dir)
            # UI/UX U1: confirm on the next run, after the Data page shows the new active run.
            st.session_state["_upload_run_published"] = str(paths["run_manifest"])
        except (OSError, ValueError, KeyError, TypeError) as exc:
            st.error(t('ui.user_csv_upload_workflow.528c97a07ea8' , p0=exc))
            if hasattr(exc, "report"):
                _render_readiness_report(exc.report)
        else:
            st.rerun()


def _upload_run_confirmation() -> None:
    """One-time confirmation after an uploaded-data planning run was published."""
    manifest = st.session_state.pop("_upload_run_published", None)
    if not manifest or not Path(manifest).is_file():
        return
    st.success(t('ui.user_csv_upload_workflow.126182d571c2'))
    st.caption(t('ui.user_csv_upload_workflow.5bfc977fc3da', p0=Path(manifest).parent.name))
    st.download_button(t('ui.user_csv_upload_workflow.9632aff0f596'), Path(manifest).read_bytes(),
                       file_name="run_manifest.json", mime="application/json", key="upload_run_manifest_download")


# Evidence stays at its published grain; receipts may legitimately have no rows.
INVESTIGATION_EVIDENCE_COLUMNS = {
    "eligibility_ledger": ["Plant_ID", "Product Card Id", "Order_Date", "Gross_Demand",
                           "Qualified_Demand", "Excluded_Demand", "Is_Qualified", "Exclusion_Reason"],
    "weekly_demand": ["Plant_ID", "Product Card Id", "Order_Date", "Qualified_Demand", "Coverage_Status"],
    "demand_coverage": ["Plant_ID", "Product Card Id", "Order_Date", "Coverage_Status"],
    "initial_state": ["Plant_ID", "Product Card Id", "Beginning_Inventory", "Beginning_Backlog"],
    "external_receipts": ["Receipt_ID", "Plant_ID", "Product Card Id", "Order_Date", "External_Receipts_Qty"],
    "workload_factors": ["Product Card Id", "Workload_Factor", "Workload_Unit", "Factor_Version"],
    "capacity_baseline": ["Plant_ID", "Baseline_Workload_Capacity"],
    "validation_result": ["Check_ID", "Message", "Passed", "Rows_Checked"],
}


def investigation_source_status(manifest: dict) -> pd.DataFrame:
    """Report source availability/integrity without using source files as results."""
    from hashlib import sha256

    hashes = manifest.get("Source_Hashes", {})
    sources = manifest.get("Input_Validation", {}).get("Sources", [])
    if not sources:
        sources = [{"Dataset": "source", "Path": path} for path in hashes]
    rows = []
    for source in sources:
        row = dict(source)
        path = Path(source.get("Path", ""))
        expected = hashes.get(str(path))
        row["Source_SHA256"] = expected or "Unavailable"
        try:
            if not source.get("Path") or not path.is_file():
                status = "Unavailable: original source file is missing"
            elif not expected:
                status = "Unavailable: no recorded source hash"
            elif sha256(path.read_bytes()).hexdigest() != expected:
                status = "Invalid: original source hash mismatch"
            else:
                status = "Available: source hash matches"
        except OSError:
            status = "Unavailable: original source cannot be read"
        row["Source_Status"] = status
        # Mappings are descriptive JSON rather than an object-valued table cell.
        if "Column_Mapping" in row:
            row["Column_Mapping"] = json.dumps(row["Column_Mapping"], ensure_ascii=False)
        rows.append(row)
    return pd.DataFrame(rows)


def load_sequential_outputs(output_dir: str | Path, *, include_evidence: bool = False) -> dict[str, pd.DataFrame]:
    """Verify a complete published run and load a consistent new-schema bundle."""
    import json
    from hashlib import sha256

    directory = Path(output_dir).resolve()
    manifest = json.loads((directory / "run_manifest.json").read_text())
    if not isinstance(manifest, dict):
        raise ValueError("sequential manifest must be a JSON object")
    if not isinstance(manifest.get("Run_ID"), str) or not manifest["Run_ID"].strip():
        raise ValueError("manifest Run_ID must be a nonempty string")
    if (manifest.get("Schema_Version") != "sequential_v1"
            or manifest.get("Execution_Status") != "SUCCEEDED"
            or manifest.get("Validation_Status") != "PASSED"
            or manifest.get("Publication_Status") != "PUBLISHED"):
        raise ValueError("sequential run is incomplete, failed or unpublished")
    artifacts = manifest.get("Artifacts")
    if not isinstance(artifacts, dict):
        raise ValueError("manifest Artifacts must be an object")
    for name, artifact in artifacts.items():
        if (not isinstance(artifact, dict)
                or not isinstance(artifact.get("Path"), str)
                or not isinstance(artifact.get("SHA256"), str)):
            raise ValueError(f"manifest artifact {name}: object with Path and SHA256 strings required")
    configuration = manifest.get("Configuration")
    if not isinstance(configuration, dict):
        raise ValueError("manifest Configuration must be an object")
    scenarios = configuration.get("scenarios")
    if (not isinstance(scenarios, list) or not scenarios
            or any(not isinstance(item, dict) or not isinstance(item.get("Scenario"), str)
                   or not item["Scenario"].strip() for item in scenarios)):
        raise ValueError("manifest Configuration.scenarios must be a list of scenario objects")
    for field in ("assumption_version", "planning_interpretation"):
        if not isinstance(configuration.get(field), str):
            raise ValueError(f"manifest Configuration.{field} must be a string")
    scope = manifest.get("Scope")
    if not isinstance(scope, dict):
        raise ValueError("manifest Scope must be an object")
    bounds = scope.get("Planning_Horizon")
    if not isinstance(bounds, list) or len(bounds) != 2 or not all(isinstance(v, str) for v in bounds):
        raise ValueError("manifest Scope.Planning_Horizon must contain two date strings")
    products = scope.get("Product_IDs")
    if not isinstance(products, list) or not products:
        raise ValueError("manifest Scope.Product_IDs must be a nonempty list")
    required = {"eligibility_ledger", "weekly_demand", "demand_coverage", "initial_state",
                "external_receipts", "workload_factors", "capacity_baseline",
                "scenario_snapshot", "capacity_pools", "allocation_result",
                "performance_result", "validation_result"}
    if not required.issubset(manifest.get("Artifacts", {})):
        raise ValueError("manifest lacks required sequential artifacts")
    for name, artifact in manifest["Artifacts"].items():
        path = (directory / artifact["Path"]).resolve()
        if path.parent != directory or not path.is_file() or sha256(path.read_bytes()).hexdigest() != artifact["SHA256"]:
            raise ValueError(f"artifact missing or hash mismatch: {name}")
    names = {"performance": "performance_result", "allocation": "allocation_result",
             "pools": "capacity_pools", "scenario": "scenario_snapshot"}
    if include_evidence:
        names.update({name: name for name in sorted(required - set(names.values()))})
    outputs = {}
    for name, artifact_name in names.items():
        path = directory / manifest["Artifacts"][artifact_name]["Path"]
        header = pd.read_csv(path, nrows=0)
        identifiers = ["Product Card Id", "Plant_ID", "Scenario", "Run_ID", "Schema_Version",
                       "Product Name", "Factor_Version", "Workload_Unit", "Order Item Id",
                       "Source_Record_ID", "Receipt_ID", "Order Status", "Status", "Quantity_Unit"]
        identifiers.extend(column for column in header if column.endswith("_Version"))
        frame = pd.read_csv(path, parse_dates=["Order_Date"] if "Order_Date" in header else [],
                            converters={column: str for column in identifiers})
        if frame.empty and artifact_name != "external_receipts":
            raise ValueError(f"published sequential artifact is empty: {artifact_name}")
        if "Run_ID" not in frame or "Schema_Version" not in frame or (not frame.empty and (set(frame.Run_ID) != {manifest["Run_ID"]} or set(frame.Schema_Version) != {"sequential_v1"})):
            raise ValueError(f"mixed or invalid sequential run identity: {artifact_name}")
        if "Order_Date" in frame:
            frame["Order_Date"] = pd.to_datetime(frame.Order_Date, errors="raise")
            if artifact_name != "performance_result" and frame.Order_Date.isna().any():
                raise ValueError(f"invalid evidence week: {artifact_name}")
        if include_evidence and artifact_name in INVESTIGATION_EVIDENCE_COLUMNS:
            missing = set(INVESTIGATION_EVIDENCE_COLUMNS[artifact_name]) - set(frame.columns)
            if missing:
                raise ValueError(f"investigation evidence schema mismatch: {artifact_name}: {', '.join(sorted(missing))}")
            from src.planning_inputs import numeric

            quantities = [column for column in ["Gross_Demand", "Qualified_Demand", "Excluded_Demand",
                          "Beginning_Inventory", "Beginning_Backlog", "External_Receipts_Qty",
                          "Workload_Factor", "Baseline_Workload_Capacity"] if column in frame]
            if artifact_name != "demand_coverage":
                numeric(frame, quantities)
        outputs[name] = frame
    required_allocation = {
        "Scenario", "Plant_ID", "Product Card Id", "Product Name", "Order_Date", "Planning_Priority",
        "Allocation_Order", "Scenario_Qualified_Demand", "Incremental_Demand", "Beginning_Inventory",
        "Beginning_Backlog", "External_Receipts_Qty", "Required_Production_Qty", "Internal_Production_Qty",
        "Workload_Factor", "Workload_Unit", "Allocated_Workload", "Unmet_Workload", "Unmet_Production_Qty",
        "Fulfilled_Backlog_Qty", "Fulfilled_Current_Qty", "Fulfilled_Horizon_Backlog_Qty",
        "Current_Unfulfilled_Qty", "Ending_Inventory", "Ending_Backlog", "Lost_Sales_Qty", "Backlog_Policy",
    }
    missing_allocation = sorted(required_allocation - set(outputs["allocation"].columns))
    if missing_allocation:
        raise ValueError(f"sequential allocation schema mismatch; missing fields: {', '.join(missing_allocation)}")
    required_pools = {"Scenario", "Plant_ID", "Order_Date", "Baseline_Workload_Capacity",
                      "Available_Workload_Capacity", "Allocated_Workload", "Remaining_Workload_Capacity",
                      "Unmet_Workload"}
    missing_pools = sorted(required_pools - set(outputs["pools"].columns))
    if missing_pools:
        raise ValueError(f"sequential capacity pool schema mismatch; missing fields: {', '.join(missing_pools)}")
    required_metrics = {"Production_Coverage_Rate", "Demand_Fulfillment_Rate", "Ending_Inventory", "Ending_Backlog", "Lost_Sales_Qty"}
    if not required_metrics.issubset(outputs["performance"]):
        raise ValueError("sequential KPI schema mismatch")
    return outputs


def _investigation_select(label: str, values: list, key: str, format_func=str):
    """Reset stale dependent selections after changing run/scenario/parent."""
    if st.session_state.get(key) not in values:
        st.session_state[key] = values[0]
    return st.selectbox(localize(label), values, key=key, format_func=format_func)


def _same(values: pd.Series, value: object) -> pd.Series:
    """Identifier match that ignores int/str storage differences (IDs come from CSV and callbacks)."""
    return values.astype(str).eq(str(value))


def _sorted_ids(values) -> list:
    """IDs in numeric order when every ID is a number (1, 2, 10), otherwise in text order."""
    values = list(values)
    try:
        return sorted(values, key=lambda value: (float(value), str(value)))
    except (TypeError, ValueError):
        return sorted(values, key=str)


def _match_value(values, wanted: object, *, date: bool = False):
    """The stored option equal to ``wanted`` (by text, or by calendar date), or None."""
    for value in values:
        if date and pd.Timestamp(value).strftime("%Y-%m-%d") == pd.Timestamp(wanted).strftime("%Y-%m-%d"):
            return value
        if not date and str(value) == str(wanted):
            return value
    return None


def _problem_rows(rows: pd.DataFrame) -> pd.DataFrame:
    """Engine rows with demand not met in its own week (Current_Unfulfilled_Qty > 0)."""
    return rows[pd.to_numeric(rows.Current_Unfulfilled_Qty, errors="coerce").gt(1e-9)]


def _product_label(names: pd.Series, value: object) -> str:
    """"Name (ID)" for a product option; an already formatted label is returned unchanged."""
    return f"{names[value]} ({value})" if value in names.index else str(value)


def _week_label(value: object, problem_dates: set[str]) -> str:
    """Week-ending date, marked when the product had demand not met in that week.

    An already formatted label is returned unchanged (Streamlit may format a label again).
    """
    try:
        day = pd.Timestamp(value).strftime("%Y-%m-%d")
    except (TypeError, ValueError):
        return str(value)
    return f"{day}  {t('rca.problem_mark')}" if day in problem_dates else day


def _focus_product(source: pd.DataFrame, plant: object, week: object | None) -> object | None:
    """The most affected product at a plant (in one week when given): largest unmet workload, then
    largest quantity not met in its week, then the first in allocation order. Display choice only."""
    rows = source[_same(source.Plant_ID, plant)]
    if week is not None:
        dated = rows[pd.to_datetime(rows.Order_Date).dt.strftime("%Y-%m-%d").eq(pd.Timestamp(week).strftime("%Y-%m-%d"))]
        rows = dated if not dated.empty else rows
    if rows.empty:
        return None
    ranked = rows.groupby("Product Card Id", as_index=False, sort=False).agg(
        unmet=("Unmet_Workload", "sum"), short=("Current_Unfulfilled_Qty", "sum"), order=("Allocation_Order", "min"))
    ranked["_id"] = ranked["Product Card Id"].astype(str)
    ranked = ranked.sort_values(["unmet", "short", "order", "_id"], ascending=[False, False, True, True], kind="mergesort")
    return ranked["Product Card Id"].iloc[0]


def _resolve_investigation_entry(source: pd.DataFrame, entry: dict) -> dict:
    """Turn a hand-off (plant and/or product and/or week) into concrete selections.

    Returns the stored option values to select, keyed investigation_plant / _product / _week; a key is
    missing when it cannot be resolved (its select box then starts on the first option).
    """
    chosen: dict = {}
    plant, product, week = entry.get("plant"), entry.get("product"), entry.get("week")
    if product is not None and plant is None:
        rows = source[_same(source["Product Card Id"], product)]
        if not rows.empty:
            problem = _problem_rows(rows)
            if week is not None and not problem.empty:   # the plant where that first problem week occurred
                dated = problem[pd.to_datetime(problem.Order_Date).dt.strftime("%Y-%m-%d").eq(pd.Timestamp(week).strftime("%Y-%m-%d"))]
                problem = dated if not dated.empty else problem
            if not problem.empty:
                earliest = problem.assign(_date=pd.to_datetime(problem.Order_Date), _plant=problem.Plant_ID.astype(str))
                plant = earliest.sort_values(["_date", "_plant"], kind="mergesort").Plant_ID.iloc[0]
            else:
                plant = _sorted_ids(rows.Plant_ID.unique())[0]
    if plant is not None and product is None:
        product = _focus_product(source, plant, week)
    plant_value = _match_value(source.Plant_ID.unique(), plant) if plant is not None else None
    if plant_value is None:
        return chosen
    chosen["investigation_plant"] = plant_value
    plant_rows = source[source.Plant_ID.eq(plant_value)]
    product_value = _match_value(plant_rows["Product Card Id"].unique(), product) if product is not None else None
    if product_value is None:
        return chosen
    chosen["investigation_product"] = product_value
    rows = plant_rows[plant_rows["Product Card Id"].eq(product_value)]
    if week is None:
        problem = _problem_rows(rows)
        week = pd.to_datetime(problem.Order_Date).min() if not problem.empty else None
    week_value = _match_value(rows.Order_Date.unique(), week, date=True) if week is not None else None
    if week_value is not None:
        chosen["investigation_week"] = week_value
    return chosen


def _investigation_conclusion(views: dict[str, pd.DataFrame], plant: object) -> None:
    """Answer first: what happened to the product this week and where it stood in the plant's capacity."""
    row = views["selected_week"].iloc[0]
    pool = views["shared_capacity"].iloc[0]
    peers = views["allocation_peers"].sort_values("Allocation_Order", kind="mergesort").reset_index(drop=True)
    unit = str(pool.get("Workload_Unit", row.get("Workload_Unit", "")) or "")
    available = float(pool.Available_Workload_Capacity)
    utilization = float(pool.Allocated_Workload) / available if available else float("nan")
    position = int(peers.index[_same(peers["Product Card Id"], row["Product Card Id"])][0]) + 1
    count = len(peers)
    unmet_qty = float(row.Current_Unfulfilled_Qty)
    short = float(pool.Unmet_Workload) > 1e-9
    product_short = float(row.Unmet_Workload) > 1e-9   # this product's own requirement was not fully allocated
    values = dict(qty=ui_shell.format_quantity(unmet_qty), plant=plant, util=ui_shell.format_ratio(utilization),
                  k=position, n=count, unit=unit)
    values["unit"] = enterprise_views.unit_label(unit)
    reason = enterprise_views.reason_text(row.get("Binding_Constraint", ""), row.get("Binding_Detail", ""),
                                          st.session_state.get("_active_extra"))
    if reason and float(row.get("Unmet_Production_Qty", 0) or 0) > 1e-9 and unmet_qty > 1e-9:
        # Line/material model: the engine names the binding constraint, so the verdict uses it
        # instead of the plant-pool reading below (which cannot see materials or changeovers).
        st.error(t("rca.verdict.binding", qty=values["qty"], reason=reason), icon=":material/error:")
    elif reason and float(row.get("Unmet_Production_Qty", 0) or 0) > 1e-9:
        st.info(t("rca.binding", reason=reason), icon=":material/link:")
        reason = ""
    if reason and unmet_qty > 1e-9:
        pass  # verdict already shown from the engine's binding constraint
    elif unmet_qty > 1e-9 and short and product_short:
        before = peers.iloc[:position - 1]
        if position == 1:
            st.error(t("rca.verdict.capacity_first", **values), icon=":material/error:")
        else:
            st.error(t("rca.verdict.capacity", before=position - 1,
                       workload=ui_shell.format_quantity(before.Allocated_Workload.sum()), **values),
                     icon=":material/error:")
    elif unmet_qty > 1e-9 and short:
        st.warning(t("rca.verdict.allocated", **values), icon=":material/warning:")
    elif unmet_qty > 1e-9:
        st.warning(t("rca.verdict.not_capacity", remaining=ui_shell.format_quantity(pool.Remaining_Workload_Capacity),
                     **values), icon=":material/warning:")
    else:
        text = t("rca.verdict.met")
        if float(row.Ending_Backlog) > 1e-9:
            text += t("rca.verdict.backlog", n=ui_shell.format_quantity(row.Ending_Backlog))
        st.success(text, icon=":material/check_circle:")
    first, second, third = st.columns(3)
    first.metric(t("rca.metric.unmet"), ui_shell.format_quantity(unmet_qty), border=True)
    second.metric(t("rca.metric.utilization"), ui_shell.format_ratio(utilization), border=True)
    third.metric(t("rca.metric.order"), t("rca.metric.order_value", k=position, n=count), border=True,
                 help=t("rca.metric.order_help", priority=row.Planning_Priority))


def _root_cause_investigation(outputs: dict[str, pd.DataFrame], scenario: str,
                             manifest: dict | None) -> None:
    """Plant → Product → Week investigation: a conclusion first, full evidence on request.

    Explores published observations only; widget reruns never execute planning.
    """
    source = outputs["allocation"]
    run_id = manifest["Run_ID"] if manifest else str(source.Run_ID.iloc[0])
    source = source.loc[source.Run_ID.eq(run_id) & source.Scenario.eq(scenario)]
    if source.empty:
        st.info(t('ui.root_cause_investigation.f0fbb975f965'))
        return
    scope = (run_id, scenario)
    if st.session_state.get("investigation_scope") != scope:
        st.session_state["investigation_scope"] = scope
        st.session_state.pop("investigation_entry", None)
        for key in ["investigation_product", "investigation_plant", "investigation_week"]:
            st.session_state.pop(key, None)
    entry = st.session_state.pop("investigation_entry", None)
    if isinstance(entry, dict):
        st.session_state.update(_resolve_investigation_entry(source, entry))
    elif st.session_state.get("investigation_plant") not in set(source.Plant_ID.unique()):
        # First visit: open on the most constrained plant's most affected product.
        plants = plant_bottleneck_summary(outputs["pools"].loc[outputs["pools"].Run_ID.eq(run_id)
                                                               & outputs["pools"].Scenario.eq(scenario)])
        if not plants.empty:
            st.session_state.update(_resolve_investigation_entry(source, {"plant": plants.Plant_ID.iloc[0]}))

    names = source.drop_duplicates("Product Card Id").set_index("Product Card Id")["Product Name"]
    plant_column, product_column, week_column = st.columns(3)
    with plant_column:
        plant = _investigation_select("Investigation plant", _sorted_ids(source.Plant_ID.unique()), "investigation_plant")
    plant_rows = source.loc[source.Plant_ID.eq(plant)]
    with product_column:
        product = _investigation_select("Investigation product", _sorted_ids(plant_rows["Product Card Id"].unique()),
                                        "investigation_product", format_func=lambda value: _product_label(names, value))
    candidates = plant_rows.loc[plant_rows["Product Card Id"].eq(product)]
    problem_dates = set(pd.to_datetime(_problem_rows(candidates).Order_Date).dt.strftime("%Y-%m-%d"))
    with week_column:
        week = _investigation_select(
            "Investigation week (Sunday ending)", sorted(candidates.Order_Date.unique()), "investigation_week",
            format_func=lambda value: _week_label(value, problem_dates))
    selection = {"Run_ID": run_id, "Scenario": scenario, "Plant_ID": plant,
                 "Product Card Id": product, "Order_Date": pd.Timestamp(week)}
    try:
        views = investigation_views(outputs["allocation"], outputs["pools"], run_id=run_id,
                                    scenario=scenario, plant_id=plant, product_id=product, week=week)
    except (KeyError, ValueError) as exc:
        st.warning(t('ui.root_cause_investigation.b58419aedc5a' , p0=exc))
        return

    st.markdown(t("rca.header", product=names.get(product, product), plant=plant,
                  week=pd.Timestamp(week).strftime("%Y-%m-%d")))
    _investigation_conclusion(views, plant)
    # Engine signals are "; "-joined; the priority signal itself reads "Priority: X; allocation order: Y".
    signals = re.split(r"; (?!allocation order:)", str(views["observed_signals"].iloc[0].Risk_Signals))
    st.markdown(t("rca.signals") + "\n" + "\n".join(f"- {risk_text.translate(item)}" for item in signals))
    st.caption(t('ui.root_cause_investigation.c3a4a7323672'))

    peers = views["allocation_peers"]
    compact_peers = peers[["Allocation_Order", "Product Name", "Planning_Priority", "Required_Production_Qty",
                           "Internal_Production_Qty", "Allocated_Workload", "Unmet_Workload",
                           "Current_Unfulfilled_Qty"]].copy()
    compact_peers.insert(0, "Selected", _same(peers["Product Card Id"], product).to_numpy())
    st.markdown(t("rca.peers_title", plant=plant))
    _display_dataframe(compact_peers, hide_index=True, width="stretch")
    adjacent = views["adjacent_weeks"][["Order_Date", "Scenario_Qualified_Demand", "Beginning_Backlog",
                                        "Internal_Production_Qty", "Current_Unfulfilled_Qty", "Ending_Backlog"]].copy()
    adjacent["Order_Date"] = pd.to_datetime(adjacent.Order_Date).dt.strftime("%Y-%m-%d")
    st.markdown(t("rca.adjacent_title"))
    _display_dataframe(adjacent, hide_index=True, width="stretch")

    if st.toggle(t("rca.show_evidence"), key="investigation_show_evidence", help=t("rca.show_evidence_help")):
        _investigation_evidence(outputs, views, selection, manifest)


def _investigation_evidence(outputs: dict[str, pd.DataFrame], views: dict[str, pd.DataFrame],
                            selection: dict, manifest: dict | None) -> None:
    """Full investigation tables, lineage and per-artifact downloads (unchanged content, now on request)."""
    run_id, scenario = selection["Run_ID"], selection["Scenario"]
    plant, product, week = selection["Plant_ID"], selection["Product Card Id"], selection["Order_Date"]
    st.markdown(t('ui.root_cause_investigation.706e9d569554'))
    st.caption(t('ui.root_cause_investigation.5ba1b5ffa0dc' , p0=run_id, p1=scenario, p2=plant, p3=product, p4=pd.Timestamp(week)))
    selected = views["selected_week"]
    st.caption(t('ui.root_cause_investigation.64bd21a3ebc3' , p0=selected.iloc[0]['Product Name']))
    _display_dataframe(selected, hide_index=True, use_container_width=True)
    st.markdown(t('ui.root_cause_investigation.47ec66cf1ad5'))
    st.caption(t('ui.root_cause_investigation.cb672d4fb462'))
    _display_dataframe(views["shared_capacity"], hide_index=True, use_container_width=True)
    st.markdown(t('ui.root_cause_investigation.4991f413c316'))
    st.caption(t('ui.root_cause_investigation.0bae0c0202b7'))
    _display_dataframe(views["adjacent_weeks"], hide_index=True, use_container_width=True)
    st.markdown(t('ui.root_cause_investigation.80211168d8dd'))
    st.caption(t('ui.root_cause_investigation.ae48b46f3ca1'))
    _display_dataframe(views["allocation_peers"], hide_index=True, use_container_width=True)
    st.markdown(t('ui.root_cause_investigation.1263147d9ad0'))
    st.caption(t('ui.root_cause_investigation.4018265c1bf5'))
    evidence = dict(views)
    for name in ["scenario", "performance", *INVESTIGATION_EVIDENCE_COLUMNS]:
        if name not in outputs:
            st.info(t('ui.root_cause_investigation.cc09462add8b' , p0=name))
            continue
        evidence[name] = filter_investigation_evidence(outputs[name], run_id=run_id, scenario=scenario,
                                                       plant_id=plant, product_id=product, week=week)
    notes = {
        "initial_state": "Horizon opening state, not a weekly stock reset.",
        "eligibility_ledger": "Scenario-independent source demand records. No matching records may reflect covered zero demand; inspect coverage.",
        "external_receipts": "Scheduled supply usable in the selected week. No matching rows means no scheduled external receipts for this selection.",
        "performance": "Published plant-week KPIs, not product-week KPIs. 0/0 ratios remain N/A; weekly fulfillment is the current-week cohort.",
        "validation_result": "Run-level independent validation checks, not product-specific checks.",
    }
    if manifest:
        st.caption(t('ui.root_cause_investigation.f80d05b3c651' , p0=ui_shell.code_label(manifest.get('Data_Mode', 'Unavailable')), p1=ui_shell.code_label(manifest['Configuration'].get('planning_interpretation', 'Unavailable'))))
        evidence["source_status"] = investigation_source_status(manifest)
        statuses = evidence["source_status"]
        if not statuses.empty:
            if statuses.Source_Status.str.startswith("Unavailable").any():
                st.info(t('ui.root_cause_investigation.bad654eb4a3d'))
            if statuses.Source_Status.str.startswith("Invalid").any():
                st.warning(t('ui.root_cause_investigation.c7485499ec36'))
        with st.expander(t('ui.root_cause_investigation.f2b170376a90')):
            st.json({"Sources": manifest.get("Input_Validation", {}).get("Sources", []),
                     "Assumptions": manifest.get("Input_Validation", {}).get("Assumptions", []),
                     "Configuration": manifest["Configuration"], "Artifacts": manifest["Artifacts"]})
    artifact_names = {"selected_week": "allocation_result.csv", "adjacent_weeks": "allocation_result.csv",
                      "allocation_peers": "allocation_result.csv", "shared_capacity": "capacity_pools.csv",
                      "observed_signals": "derived from allocation_result.csv + capacity_pools.csv",
                      "scenario": "scenario_snapshot.csv", "performance": "performance_result.csv",
                      "source_status": "run_manifest.json"}
    for name, frame in evidence.items():
        with st.expander(t('ui.root_cause_investigation.a4f8e29dd2a8' , p0=name)):
            artifact = artifact_names.get(name, name + ".csv")
            st.caption(t('ui.root_cause_investigation.35bd85700ac8' , p0=artifact))
            if name in notes:
                st.caption(localize(notes[name]))
            if frame.empty:
                st.info(localize("No scheduled external receipts for this selection." if name == "external_receipts"
                        else "No matching published evidence rows; no records have been inferred."))
            else:
                _display_dataframe(frame, hide_index=True, use_container_width=True)
            st.download_button(t('ui.root_cause_investigation.4dea83904a8a' , p0=name), investigation_evidence_csv(frame, selection, artifact),
                               file_name=f"investigation_{name}.csv", mime="text/csv", key=f"evidence_download_{name}")


_RISK_TABS_KEY = "risk_tabs"


def _open_investigation(plant: object = None, product: object = None, week: object = None) -> None:
    """Seed Root Cause Investigation (any of plant / product / week) and switch the Risks page to that tab."""
    st.session_state["investigation_entry"] = {"plant": plant, "product": product, "week": week}
    for key in ["investigation_product", "investigation_plant", "investigation_week"]:
        st.session_state.pop(key, None)   # no stale week/product from an earlier investigation
    st.session_state[_RISK_TABS_KEY] = t("nav.root_cause_investigation")


def _seed_investigation(run_id: str, scenario: str, **entry) -> None:
    """Hand-off from another page: select the scenario, reset old selections and open the Risks page."""
    st.session_state["sequential_scenario"] = scenario
    st.session_state["investigation_scope"] = (run_id, scenario)
    _open_investigation(**entry)
    ui_shell.set_page("risks")  # Root Cause Investigation lives on the Risks page.


def _plant_products(allocation: pd.DataFrame, scenario: str, plant: str) -> pd.DataFrame:
    """Products at one plant ranked by unmet workload (display summary of engine rows; no new metric).

    Problem_Weeks counts weeks with Current_Unfulfilled_Qty > 0; Ending_Backlog is the last week's value.
    """
    rows = allocation[allocation.Scenario.eq(scenario) & _same(allocation.Plant_ID, plant)].copy()
    if rows.empty:
        return pd.DataFrame()
    rows["Order_Date"] = pd.to_datetime(rows.Order_Date, errors="coerce")
    rows["_problem"] = pd.to_numeric(rows.Current_Unfulfilled_Qty, errors="coerce").gt(1e-9)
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


def _first_problem_week(allocation: pd.DataFrame, scenario: str, product: str, plant: str | None = None) -> str | None:
    """First week where this product had demand not met in its own week (engine field
    Current_Unfulfilled_Qty), optionally at one plant; None when there is none."""
    rows = allocation[allocation.Scenario.eq(scenario) & _same(allocation["Product Card Id"], product)]
    if plant is not None:
        rows = rows[_same(rows.Plant_ID, plant)]
    rows = _problem_rows(rows)
    if rows.empty:
        return None
    return pd.to_datetime(rows.Order_Date).min().strftime("%Y-%m-%d")


_PRODUCT_CARDS = (("Demand_Fulfillment_Rate", "Demand_Fulfillment_Change", "higher"),
                  ("Production_Coverage_Rate", None, "higher"),
                  ("Ending_Inventory", None, "higher"),
                  ("Ending_Backlog", "Ending_Backlog_Change", "lower"),
                  ("Lost_Sales_Qty", "Lost_Sales_Change", "lower"))
_PRODUCT_SERIES = (("Scenario_Qualified_Demand", "risk.product.series.demand"),
                   ("Internal_Production_Qty", "risk.product.series.production"),
                   ("Ending_Inventory", "risk.product.series.inventory"),
                   ("Ending_Backlog", "risk.product.series.backlog"))


def _product_weekly(outputs: dict[str, pd.DataFrame], scenario: str, product: str) -> pd.DataFrame:
    """One product's engine rows per week, with its plant's utilization for the same week.

    Display only: quantities are the engine's Scenario × Plant × Product × Week values summed
    over plants (each product is single-sourced, so this is normally one row per week).
    """
    allocation = outputs["allocation"]
    rows = allocation[allocation.Scenario.eq(scenario)
                      & allocation["Product Card Id"].astype(str).eq(str(product))].copy()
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


def _product_dashboard(outputs: dict[str, pd.DataFrame], product_risks: pd.DataFrame,
                       scenario: str, product: str) -> None:
    """Single-product view (Owner request, 2026-12-05) built from published engine results only."""
    mine = product_risks[product_risks["Product Card Id"].astype(str).eq(str(product))]
    current = mine[mine.Scenario.eq(scenario)]
    if current.empty:
        return
    detail = current.iloc[0]
    changes = scenario_product_deterioration(product_risks, scenario)
    change = (changes[changes["Product Card Id"].astype(str).eq(str(product))].iloc[0]
              if not changes.empty and changes["Product Card Id"].astype(str).eq(str(product)).any() else None)

    st.markdown(f"#### {t('risk.product.title', name=detail.Product_Name, id=product)}")
    for card, (column, change_column, better) in zip(st.columns(len(_PRODUCT_CARDS)), _PRODUCT_CARDS):
        value = detail[column]
        ratio = column.endswith("Rate")
        rendered = "N/A" if pd.isna(value) else (ui_shell.format_ratio(value) if ratio else ui_shell.format_quantity(value))
        delta, color = None, _DELTA_COLOR[better]
        if change is not None and change_column and pd.notna(change[change_column]):
            delta = (ui_shell.format_points(change[change_column]) if ratio
                     else ui_shell.format_signed_quantity(change[change_column]))
            if float(change[change_column]) == 0:
                color = "off"
        card.metric(display_label(column, current_locale()), rendered, delta=delta, delta_color=color,
                    delta_description=t("shell.kpi.vs_baseline") if delta is not None else None,
                    help=help_text(column, current_locale()), border=True)
    st.caption(risk_text.translate(detail.Risk_Reason))

    weekly = _product_weekly(outputs, scenario, product)
    if not weekly.empty:
        with st.container(border=True):
            st.markdown(f"**{t('risk.product.weekly_title')}**")
            by_week = weekly.groupby("Order_Date", as_index=False)[[c for c, _ in _PRODUCT_SERIES]].sum()
            series = {column: t(key) for column, key in _PRODUCT_SERIES}
            st.altair_chart(ui_shell.weekly_line_chart(by_week, "Order_Date", series, y_title=t("risk.product.units"),
                                                       x_title=t("shell.unit.week")), width="stretch")
            problem = weekly[pd.to_numeric(weekly.Current_Unfulfilled_Qty, errors="coerce").gt(1e-9)]
            short = problem[pd.to_numeric(problem.Bottleneck_Plant_Weeks, errors="coerce").fillna(0).gt(0)]
            if problem.empty:
                st.caption(t("risk.product.no_problem_weeks"))
            else:
                st.caption(t("risk.product.problem_weeks", n=problem.Order_Date.nunique(), total=weekly.Order_Date.nunique(),
                             first=problem.Order_Date.min().strftime("%Y-%m-%d"), short=short.Order_Date.nunique()))
            with st.expander(t("risk.product.weekly_table")):
                table = weekly.copy()
                table["Order_Date"] = table.Order_Date.dt.strftime("%Y-%m-%d")
                flag = t("risk.product.plant_short")
                table[flag] = pd.to_numeric(table.Bottleneck_Plant_Weeks, errors="coerce").fillna(0).gt(0)
                table = table.drop(columns=["Bottleneck_Plant_Weeks"])
                _display_dataframe(table, hide_index=True, width="stretch")

    if mine.Scenario.nunique() > 1:
        with st.container(border=True):
            st.markdown(f"**{t('risk.product.scenarios_title')}**")
            order = {name: index for index, name in enumerate(_STRESS_ORDER)}
            compare = mine.assign(_order=mine.Scenario.map(order).fillna(len(order))).sort_values(
                ["_order", "Scenario"], kind="mergesort")
            _display_dataframe(compare[["Scenario", "Risk_Category", "Demand_Fulfillment_Rate",
                                        "Current_Demand_Unfulfilled_Qty", "Ending_Inventory", "Ending_Backlog",
                                        "Lost_Sales_Qty", "Risk_Reason"]], hide_index=True, width="stretch")

    st.button(t('ui.planning_risk_summary.cd5bf6fd2ea6'), key="investigate_product",
              help=t("risk.investigate_product_help"), on_click=_open_investigation,
              kwargs={"product": product, "week": _first_problem_week(outputs["allocation"], scenario, product)})


def _keep_plant(key: str, last_key: str) -> None:
    """Clicking the selected plant again clears a segmented control; keep the last plant instead."""
    if st.session_state.get(key) is None:
        st.session_state[key] = st.session_state.get(last_key)


def _plant_bottlenecks(outputs: dict[str, pd.DataFrame], plants: pd.DataFrame, scenario: str,
                       run_id: str | None = None) -> None:
    """Plant level first (cards, weekly use), then the affected products and a hand-off to the root cause.

    Display only: every figure is an engine capacity-pool or allocation value, or a sum/count of them.
    """
    if plants.empty:
        return
    ui_shell.info_tip(t("plant.intro"))
    if run_id is not None:   # one published run only, as in Root Cause Investigation
        outputs = {**outputs, "pools": outputs["pools"].loc[outputs["pools"].Run_ID.eq(run_id)],
                   "allocation": outputs["allocation"].loc[outputs["allocation"].Run_ID.eq(run_id)]}
    pools = outputs["pools"].loc[outputs["pools"].Scenario.eq(scenario)].copy()
    units = pools.groupby(pools.Plant_ID.astype(str)).Workload_Unit.first() if "Workload_Unit" in pools else pd.Series(dtype=str)
    rows = list(plants.itertuples(index=False))
    per_row = min(len(rows), 4)
    for start in range(0, len(rows), per_row):
        for column, plant in zip(st.columns(per_row), rows[start:start + per_row]):
            short = int(plant.Bottleneck_Weeks)
            with column.container(border=True):
                status = t("plant.card.short") if short else t("plant.card.ok")
                st.markdown(f"**{plant.Plant_ID}** · {':red' if short else ':green'}[{status}]")
                st.metric(t("plant.card.utilization"), ui_shell.format_ratio(plant.Capacity_Utilization))
                st.caption(t("plant.card.detail", short=short, weeks=int(plant.Plant_Weeks),
                             unmet=ui_shell.format_quantity(plant.Unmet_Workload),
                             unit=enterprise_views.unit_label(units.get(str(plant.Plant_ID), ""))))

    plant_ids = plants.Plant_ID.astype(str).tolist()
    key, last_key = f"risk_plant_{scenario}", f"risk_plant_last_{scenario}"
    if st.session_state.get(key) not in plant_ids:
        st.session_state[key] = plant_ids[0]   # most constrained plant (engine summary order)
    plant = st.segmented_control(t('ui.planning_risk_summary.5b95e6edfd45'), plant_ids, key=key,
                                 on_change=_keep_plant, args=(key, last_key)) or plant_ids[0]
    st.session_state[last_key] = plant

    weekly = pools.loc[pools.Plant_ID.astype(str).eq(plant)].sort_values("Order_Date", kind="mergesort").copy()
    weekly["Capacity_Utilization"] = weekly.Allocated_Workload.div(
        weekly.Available_Workload_Capacity.where(weekly.Available_Workload_Capacity.ne(0)))
    weekly["_short"] = pd.to_numeric(weekly.Unmet_Workload, errors="coerce").gt(1e-9)
    with st.container(border=True):
        st.markdown(f"**{t('plant.weekly_title', plant=plant)}**")
        labels = {"Order_Date": display_label("Order_Date", current_locale()),
                  "Capacity_Utilization": display_label("Capacity_Utilization", current_locale()),
                  "short": t("plant.chart.short"), "ok": t("plant.chart.ok")}
        st.altair_chart(ui_shell.plant_utilization_chart(weekly, labels=labels), width="stretch")
        short_weeks = weekly[weekly._short]
        if short_weeks.empty:
            st.caption(t("plant.weekly_ok"))
        else:
            st.caption(t("plant.weekly_short", short=len(short_weeks), weeks=len(weekly),
                         first=pd.Timestamp(short_weeks.Order_Date.iloc[0]).strftime("%Y-%m-%d")))
    extra = st.session_state.get("_active_extra")
    if extra and "line_results" in extra:
        st.caption(t("ent.lines.plant_note"))
        with st.container(border=True):
            enterprise_views.render_line_view(extra, scenario, plant, _display_dataframe)

    products = _plant_products(outputs["allocation"], scenario, plant)
    if products.empty:
        return
    with st.container(border=True):
        st.markdown(f"**{t('plant.products_title', plant=plant)}**")
        st.caption(t("plant.products_caption"))
        _display_dataframe(products[["Product Name", "Product Card Id",
                                     "Planning_Priority", "Unmet_Workload", "Problem_Weeks", "First_Problem_Week",
                                     "Ending_Backlog"]], hide_index=True, width="stretch")
        names = products.set_index(products["Product Card Id"].astype(str))["Product Name"]
        options = names.index.tolist()
        pick_key = f"risk_plant_product_{scenario}_{plant}"
        if st.session_state.get(pick_key) not in options:
            st.session_state[pick_key] = options[0]
        pick, go = st.columns([3, 1], vertical_alignment="bottom")
        product = pick.selectbox(t("plant.product_pick"), options, key=pick_key,
                                 format_func=lambda value: _product_label(names, value))
        go.button(t("plant.view_root_cause"), key="investigate_plant", type="primary", icon=":material/arrow_forward:",
                  help=t("risk.investigate_plant_help"), on_click=_open_investigation,
                  kwargs={"plant": plant, "product": product,
                          "week": _first_problem_week(outputs["allocation"], scenario, product, plant)})

    with st.expander(t("plant.details"), icon=":material/table:"):
        _display_dataframe(plants, hide_index=True, width="stretch")
        weekly_columns = ["Order_Date", "Available_Workload_Capacity", "Allocated_Workload",
                          "Remaining_Workload_Capacity", "Capacity_Utilization", "Unmet_Workload", "Workload_Shortage"]
        _display_dataframe(weekly[weekly_columns], hide_index=True, width="stretch")
        contributors = outputs["allocation"].loc[
            outputs["allocation"].Scenario.eq(scenario) & outputs["allocation"].Plant_ID.astype(str).eq(plant)
        ].groupby(["Product Card Id", "Product Name", "Planning_Priority"], as_index=False).agg(
            Allocated_Workload=("Allocated_Workload", "sum"),
            Unmet_Workload=("Unmet_Workload", "sum"),
            Required_Production_Qty=("Required_Production_Qty", "sum"),
            Internal_Production_Qty=("Internal_Production_Qty", "sum"),
        ).sort_values(["Unmet_Workload", "Allocated_Workload", "Planning_Priority"],
                      ascending=[False, False, False], kind="mergesort")
        st.markdown(t('ui.planning_risk_summary.a394e9e5b9c1'))
        _display_dataframe(contributors, hide_index=True, width="stretch")


def _planning_risk_summary(outputs: dict[str, pd.DataFrame], selected_scenario: str,
                           manifest: dict | None = None) -> None:
    """Render risk views from the already-published result artifacts."""
    try:
        product_risks = product_risk_ranking(outputs["allocation"], _risk_thresholds())
        plants = plant_bottleneck_summary(outputs["pools"])
        scenario_comparison = scenario_risk_comparison(outputs["performance"])
    except (KeyError, ValueError) as exc:
        st.warning(t('ui.planning_risk_summary.86545cf46740' , p0=exc))
        return
    if product_risks.empty or plants.empty:
        st.info(t('ui.planning_risk_summary.91c42de7a28e'))
        return

    labels = [t('nav.product_risk'), t('nav.plant_bottlenecks'), t('nav.root_cause_investigation'), t('nav.scenario_risk')]
    if st.session_state.get(_RISK_TABS_KEY) not in labels:  # e.g. after a language change
        st.session_state.pop(_RISK_TABS_KEY, None)
    # Keyed tabs so "Investigate product/plant" and hand-offs can open Root Cause Investigation.
    product_tab, plant_tab, driver_tab, scenario_tab = st.tabs(labels, key=_RISK_TABS_KEY, on_change="rerun")
    current_products = product_risks[product_risks.Scenario.eq(selected_scenario)].copy()
    with product_tab:
        ui_shell.info_tip(t('ui.planning_risk_summary.0d67cc257fa2'))
        columns = ["Risk_Category", "Product_Name", "Product Card Id", "Planning_Priority", "Plants",
                   "Qualified_Demand", "Demand_Fulfillment_Rate", "Current_Demand_Unfulfilled_Qty",
                   "Production_Coverage_Rate", "Ending_Inventory", "Ending_Backlog", "Lost_Sales_Qty",
                   "Unmet_Workload", "Backlog_Policy", "Risk_Reason"]
        # Default view: the decision columns; "Show technical columns" (Data → Advanced) shows all.
        compact = ["Risk_Category", "Product_Name", "Product Card Id", "Planning_Priority", "Plants",
                   "Demand_Fulfillment_Rate", "Current_Demand_Unfulfilled_Qty", "Ending_Backlog",
                   "Lost_Sales_Qty", "Risk_Reason"]
        order = {} if st.session_state.get("ui_show_technical", False) else {"column_order": compact}
        _display_dataframe(current_products[columns], hide_index=True, width="stretch", **order)
        product_ids = current_products["Product Card Id"].astype(str).tolist()
        if product_ids:
            selected_product = st.selectbox(t('ui.planning_risk_summary.fc629b4f441b'), product_ids, key=f"risk_product_{selected_scenario}")
            _product_dashboard(outputs, product_risks, selected_scenario, selected_product)

    current_plants = plants[plants.Scenario.eq(selected_scenario)].copy()
    with plant_tab:
        _plant_bottlenecks(outputs, current_plants, selected_scenario, manifest["Run_ID"] if manifest else None)

    with driver_tab:
        _root_cause_investigation(outputs, selected_scenario, manifest)

    with scenario_tab:
        st.caption(t('ui.planning_risk_summary.6633c852c384'))
        _display_dataframe(scenario_comparison, hide_index=True, use_container_width=True)
        if selected_scenario != "Baseline":
            product_changes = scenario_product_deterioration(product_risks, selected_scenario)
            plant_changes = scenario_plant_deterioration(outputs["performance"], selected_scenario)
            st.markdown(t('ui.planning_risk_summary.b21b25c166bb'))
            if product_changes.empty:
                st.info(t('ui.planning_risk_summary.81410b91ff2c'))
            else:
                _display_dataframe(product_changes[["Product_Name", "Product Card Id", "Demand_Fulfillment_Change",
                                              "Ending_Backlog_Change", "Lost_Sales_Change", "Baseline_Backlog_Policy",
                                              "Backlog_Policy", "Backlog_Policy_Changed", "Risk_Category", "Risk_Reason"]].head(10),
                             hide_index=True, use_container_width=True)
            st.markdown(t('ui.planning_risk_summary.3f6ef62a835c'))
            if plant_changes.empty:
                st.info(t('ui.planning_risk_summary.3a5f3bbb7287'))
            else:
                plant_change_columns = ["Plant_ID", "Demand_Fulfillment_Rate_Change", "Production_Coverage_Rate_Change",
                                        "Ending_Backlog_Change", "Lost_Sales_Qty_Change", "Capacity_Utilization_Change",
                                        "Baseline_Backlog_Policy", "Backlog_Policy", "Backlog_Policy_Changed"]
                if "Bottleneck_Plant_Weeks_Change" in plant_changes:
                    plant_change_columns.insert(6, "Bottleneck_Plant_Weeks_Change")
                _display_dataframe(plant_changes[plant_change_columns].head(10),
                             hide_index=True, use_container_width=True)


def _comparison_investigation_entry(run_id: str, scenario: str, product: str) -> None:
    """Seed Root Cause Investigation with the explicitly chosen comparison side's product."""
    _seed_investigation(run_id, scenario, product=product)
    st.session_state["ui_handoff"] = (run_id, scenario, product)


def _comparison_display(frame: pd.DataFrame) -> pd.DataFrame:
    """Make unavailable comparison values explicit without altering numeric results."""
    result = frame.copy(deep=True)
    for column in result:
        if result[column].isna().any():
            result[column] = result[column].map(
                lambda value: "N/A" if pd.isna(value) else str(value))
    return result


def _choose_pair(reference: str, candidate: str) -> None:
    st.session_state["wp2_reference"] = reference
    st.session_state["wp2_candidate"] = candidate


_CONTEXT_KPIS = ("Horizon_Service_Level", "Fulfilled_Quantity", "Current_Unfulfilled_Quantity", "Terminal_Backlog",
                 "Lost_Sales", "Allocated_Workload", "Unmet_Workload")


def _rounded(value: object, unit: str, *, delta: bool = False) -> str:
    """One decimal: ratios as percentages (changes in percentage points), quantities with their unit."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    if pd.isna(number):
        return "—"
    if unit in ("ratio", "percentage points"):
        if delta:
            return f"{number:+,.1f} {t('cmp.pp')}"
        return f"{number * 100:,.1f}%"
    text = f"{number:+,.1f}" if delta else f"{number:,.1f}"
    shown = {"EA": t("shell.unit.units")}.get(unit) or risk_text.unit_text(unit)
    return f"{text} {shown}".strip()


def comparison_context_tables(context: dict, metrics: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Readable comparison context (WP-5): scope, policies, input differences and the main KPIs, rounded."""
    scope = context.get("Scope", {})
    priorities = scope.get("selected_priorities") or []
    summary = context.get("Comparability_Summary", {})
    rows = [
        (t("cmp.ctx.pair"), f"{ui_shell.scenario_label(context['Reference_Scenario'])} → "
                            f"{ui_shell.scenario_label(context['Candidate_Scenario'])}"),
        (t("cmp.ctx.scope"), t("cmp.ctx.scope_value", products=len(scope.get("product_ids", [])),
                               plants=", ".join(map(str, scope.get("plant_ids", []))),
                               start=scope.get("start_week", "—"), end=scope.get("end_week", "—"))),
        (t("cmp.ctx.priorities"), ", ".join(map(str, priorities)) if priorities else t("cmp.ctx.none")),
        (t("cmp.ctx.policy"), f"{ui_shell.code_label(context.get('Reference_Backlog_Policy', '—'))} → "
                              f"{ui_shell.code_label(context.get('Candidate_Backlog_Policy', '—'))} · "
                              + t("cmp.policy." + str(context.get("Policy_Comparison")))),
        (t("cmp.ctx.inputs"), "; ".join(context.get("Input_Differences") or []) or t("cmp.ctx.none")),
        (t("cmp.ctx.comparable"), ", ".join(f"{STATUS[status][1 if current_locale() == 'zh-TW' else 0] if status in STATUS else status} "
                                            f"{count}" for status, count in summary.items())
                                  or t("cmp.ctx.none")),
        (t("cmp.ctx.priority_changed"), str(context.get("Priority_Changed_Product_Count", 0))),
    ]
    context_table = pd.DataFrame(rows, columns=[t("cmp.col.item"), t("cmp.col.value")])
    selected = metrics[metrics.Cohort_ID.eq("ALL") & metrics.Aggregation_Level.eq("Scenario")
                       & metrics.Metric_ID.isin(_CONTEXT_KPIS)].copy()
    selected["_order"] = selected.Metric_ID.map(_CONTEXT_KPIS.index)
    kpis = [{t("cmp.col.metric"): display_label(row.Metric_ID, current_locale()),
             t("cmp.col.reference"): _rounded(row.Reference_Value, row.Unit),
             t("cmp.col.candidate"): _rounded(row.Candidate_Value, row.Unit),
             t("cmp.col.change"): _rounded(row.Delta, row.Delta_Unit, delta=True)}
            for row in selected.sort_values("_order").itertuples(index=False)]
    return context_table, pd.DataFrame(kpis, columns=[t("cmp.col.metric"), t("cmp.col.reference"),
                                                      t("cmp.col.candidate"), t("cmp.col.change")])


def _scenario_tradeoff_analysis(run_dir: Path, manifest: dict) -> None:
    """Render WP2 from the pure comparison API; no planning is executed here."""
    from src.comparison_io import comparison_csv_exports, load_comparison_input
    from src.scenario_comparison import ComparisonInput, ComparisonScope, compare_published_results

    st.subheader(t('nav.scenario_trade_off_analysis'))
    ui_shell.info_tip(t('ui.scenario_tradeoff_analysis.95cf7d4c2eff'))
    scenarios = sorted(d["Scenario"] for d in manifest["Configuration"]["scenarios"])
    if st.session_state.get("wp2_run") != manifest["Run_ID"]:
        st.session_state["wp2_run"] = manifest["Run_ID"]
        # Explicit assignments synchronize the browser as well as server state.
        for key in ["wp2_reference", "wp2_candidate", "wp2_product"]:
            st.session_state[key] = None
        st.session_state["wp2_priorities"] = []
    if st.session_state.get("wp2_reference") not in scenarios:
        st.session_state["wp2_reference"] = None
    if "Baseline" in scenarios:
        # One-click pairs. The pair is still an explicit user choice; nothing is preselected.
        presets = st.container(horizontal=True, gap="small", vertical_alignment="center")
        presets.caption(t("shell.tradeoff.quick"))
        for other in [s for s in scenarios if s != "Baseline"]:
            presets.button(ui_shell.scenario_label(other), key=f"ui_quick_pair_{other}", type="secondary",
                           icon=":material/compare_arrows:", on_click=_choose_pair, args=("Baseline", other))
    reference = st.selectbox(t('ui.scenario_tradeoff_analysis.d085d703e7f0'), scenarios, index=None,
                             placeholder=t('ui.scenario_tradeoff_analysis.45aceec1ed9a'), key="wp2_reference",
                             format_func=lambda v, locale=current_locale(): ui_shell.scenario_label(v, locale))
    candidates = [s for s in scenarios if s != reference]
    if st.session_state.get("wp2_candidate") not in candidates:
        # Explicit state assignment also clears the browser's displayed value.
        st.session_state["wp2_candidate"] = None
    candidate = st.selectbox(t('ui.scenario_tradeoff_analysis.be83d15cbcbd'), candidates, index=None,
                             placeholder=t('ui.scenario_tradeoff_analysis.0d9aedfe4240'), key="wp2_candidate",
                             format_func=lambda v, locale=current_locale(): ui_shell.scenario_label(v, locale))
    priorities = st.multiselect(t('ui.scenario_tradeoff_analysis.ce18aa647d9e'), [1, 2, 3],
                               format_func=lambda p, locale=current_locale(): t("priority.label", locale=locale, value=p), key="wp2_priorities")
    st.caption(localize("Selected reference priorities: ") + (", ".join(map(str, sorted(priorities))) if priorities else
                                                  localize("None — SELECTED is empty / N/A")))
    if reference is None or candidate is None:
        st.info(t('ui.scenario_tradeoff_analysis.b8286fc9f389'))
        return
    try:
        a = load_comparison_input(run_dir, reference)
        b = ComparisonInput(a.manifest, a.tables, candidate)
        bounds = manifest["Scope"]["Planning_Horizon"]
        scope = ComparisonScope(tuple(str(p) for p in manifest["Scope"]["Product_IDs"]),
                                tuple(sorted(a.tables["initial_state"].Plant_ID.unique())),
                                bounds[0], bounds[1], tuple(sorted(priorities)))
        result = compare_published_results(a, b, scope)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        st.error(t('ui.scenario_tradeoff_analysis.b0bbd9d34b9c' , p0=exc))
        return
    st.markdown(t('ui.scenario_tradeoff_analysis.5f1a54c23f19'))
    # Planner/buyer SCOPE WP-5: a labelled, rounded table; the raw context stays in a collapsed expander.
    context_table, kpi_table = comparison_context_tables(result.context, result.metrics)
    st.dataframe(context_table, hide_index=True, width="stretch")
    st.dataframe(kpi_table, hide_index=True, width="stretch")
    with st.expander(t("cmp.details")):
        st.json({k: v for k, v in result.context.items() if k != "Plant_Capacity_Pool_Context"}, expanded=False)
    if result.context['Policy_Comparison'] == 'POLICY_CONTRAST':
        st.warning(t('ui.scenario_tradeoff_analysis.2255a08a7ddc'))
    if result.context['Input_Differences']:
        st.info(localize("Changed conditioning inputs: ") + ("; ".join(result.context['Input_Differences'])))
    st.metric(t('ui.scenario_tradeoff_analysis.fd7ebbcae50b'), result.context['Priority_Changed_Product_Count'])
    st.markdown(t('ui.scenario_tradeoff_analysis.fe1b3d2b174c'))
    _display_dataframe(_comparison_display(result.cohort_membership), hide_index=True, use_container_width=True)
    st.markdown(t('ui.scenario_tradeoff_analysis.2a8de18b4368'))
    _display_dataframe(_comparison_display(result.cohort_membership.loc[
        result.cohort_membership['Priority Changed'].eq(True)]), hide_index=True, use_container_width=True)
    summary_metrics = ["Horizon_Service_Level", "Terminal_Backlog", "Lost_Sales", "Allocated_Workload", "Unmet_Workload"]
    st.markdown(t('ui.scenario_tradeoff_analysis.107667359ca6'))
    summary = result.metrics.loc[result.metrics.Metric_ID.isin(summary_metrics)]
    _display_dataframe(_comparison_display(summary), hide_index=True, use_container_width=True)
    for group, label in [("ALL", "All Products"), ("SELECTED", "Selected Cohort"), ("COMPLEMENT", "Complement")]:
        with st.expander(localize(label)):
            _display_dataframe(_comparison_display(result.metrics.loc[result.metrics.Cohort_ID.eq(group)]),
                         hide_index=True, use_container_width=True)
    with st.expander(t('ui.scenario_tradeoff_analysis.76f4ed6440a1')):
        _display_dataframe(_comparison_display(result.metrics[["Cohort_ID", "Metric_ID", "Order_Date",
                                                       "Comparability_Status", "Reason"]]),
                     hide_index=True, use_container_width=True)
    with st.expander(t('ui.scenario_tradeoff_analysis.5d1162605ac3')):
        st.caption(t('ui.scenario_tradeoff_analysis.7ad0bb282529'))
        _display_dataframe(_comparison_display(pd.DataFrame(result.context['Plant_Capacity_Pool_Context'])),
                     hide_index=True, use_container_width=True)
    with st.expander(t('ui.scenario_tradeoff_analysis.3d6692708ba7')):
        _display_dataframe(result.evidence_refs, hide_index=True, use_container_width=True)
    exports = comparison_csv_exports(result)
    for name, label in [('metrics', 'Download Comparison CSV'), ('cohort_membership', 'Download Comparison Cohort'),
                        ('evidence_refs', 'Download Comparison Evidence References'), ('context', 'Download Comparison Context')]:
        st.download_button(localize(label), exports[name], file_name=f"{result.context['Comparison_ID']}_{name}.csv",
                           mime="text/csv", key=f"wp2_download_{name}")
    st.markdown(t('ui.scenario_tradeoff_analysis.323f3bd1ba18'))
    product = st.selectbox(t('ui.scenario_tradeoff_analysis.438a10baeecb'), sorted(scope.product_ids), index=None,
                           key="wp2_product")
    for side, scenario in [('Reference', reference), ('Candidate', candidate)]:
        st.button(t('ui.scenario_tradeoff_analysis.825974e2ff04' , p0=t('side.' + side.lower())), key=f"wp2_investigate_{side.lower()}", disabled=product is None,
                  on_click=_comparison_investigation_entry, args=(manifest['Run_ID'], scenario, product))
    st.caption(t('ui.scenario_tradeoff_analysis.f6b6bb772951'))


DEMO_CONFIG = "examples/planning/synthetic_demo/config.json"
# Owner decision 2026-12-03; demo v2 with lines and materials since 2026-12-14 (SCOPE WP-F).
EXTENDED_DEMO_CONFIG = "examples/planning/synthetic_enterprise/config.json"


def _run_packaged_config(config_text: str) -> bool:
    """Run a packaged JSON configuration and make its published run active."""
    try:
        path, configuration = load_packaged_config(config_text, REPOSITORY_ROOT)
        if "data_mode" in configuration:
            paths = run_csv_planning(configuration, inputs_dir=path.parent,
                                     output_root=_session_runtime_root() / "planning_upgrade_runs")
        else:
            paths = run_sequential_planning(DATA_ROOT, configuration, inputs_dir=path.parent,
                                           output_root=_session_runtime_root() / "planning_upgrade_runs")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        st.error(diagnostic(str(exc)))
        if hasattr(exc, "report"):
            _render_readiness_report(exc.report)
        return False
    _set_active_run(str(paths["run_manifest"].parent))
    if "data_mode" in configuration:
        enterprise_views.remember_run_source(st.session_state, configuration, path.parent)
    else:
        st.session_state.pop(enterprise_views.SOURCE_KEY, None)
    return True


def _set_active_run(path: str) -> None:
    st.session_state["sequential_run_dir"] = path
    st.session_state["ui_published_run_path"] = path


def _sync_published_path() -> None:
    st.session_state["sequential_run_dir"] = st.session_state.get("ui_published_run_path", "")


def _go_to(page: str) -> None:
    ui_shell.set_page(page)


def _active_run() -> dict | None:
    """Load the active published run, or None when no run is selected or it is invalid."""
    selected_path = st.session_state.get("sequential_run_dir", "")
    if not selected_path:
        return None
    try:
        run_dir = resolve_published_run(selected_path, REPOSITORY_ROOT, _session_runtime_root())
        outputs = load_sequential_outputs(run_dir, include_evidence=True)
        manifest = json.loads((run_dir / "run_manifest.json").read_text())
        extra = enterprise_views.load_enterprise_outputs(run_dir, manifest)
    except (OSError, ValueError, KeyError) as exc:
        st.warning(diagnostic(str(exc)))
        return None
    return {"run_dir": run_dir, "outputs": outputs, "manifest": manifest, "extra": extra}


def _recalculate(config: dict, inputs_dir: Path) -> bool:
    """Live adjustment panel (SCOPE WP-B): rerun the same inputs with new percentages, no re-upload."""
    try:
        paths = run_csv_planning(config, inputs_dir=inputs_dir,
                                 output_root=_session_runtime_root() / "planning_upgrade_runs")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        st.error(diagnostic(str(exc)))
        if hasattr(exc, "report"):
            _render_readiness_report(exc.report)
        return False
    _set_active_run(str(paths["run_manifest"].parent))
    enterprise_views.remember_run_source(st.session_state, config, inputs_dir)
    return True


def _copilot_dataset(run: dict | None) -> tuple[str, Path | None]:
    """Copilot data matching the plan on screen (Owner decision 2026-12-05, item 9c).

    The packaged demos map to their pinned fixtures; a user upload is read from its published Run.
    """
    manifest = (run or {}).get("manifest", {})
    if manifest.get("Data_Mode") == "USER_DATA" or manifest.get("Planning_Model") in {"LINES", "LINES_AND_MATERIALS"}:
        return "published_run", Path(run["run_dir"])
    configuration = manifest.get("Configuration", {})
    return ("extended_v1" if configuration.get("assumption_version") == "synthetic-realistic-v1" else "v1_1"), None


def _empty_state() -> None:
    """No plan loaded: one primary action (load the synthetic demo plan)."""
    ui_shell.page_header(t("shell.empty.title"), t("shell.empty.subtitle"))
    with st.container(border=True):
        st.markdown(t("shell.empty.body"))
        load, extended, own = st.columns([1, 1, 1], gap="small")
        if load.button(t("shell.empty.load_demo"), type="primary", key="ui_load_demo",
                       icon=":material/play_arrow:", width="stretch", help=t("shell.demo.small_help")):
            with st.spinner(t("shell.empty.loading")):
                if _run_packaged_config(DEMO_CONFIG):
                    st.rerun()
        if extended.button(t("shell.empty.load_extended"), key="ui_load_extended",
                           icon=":material/dataset:", width="stretch", help=t("shell.demo.extended_help")):
            with st.spinner(t("shell.empty.loading")):
                if _run_packaged_config(EXTENDED_DEMO_CONFIG):
                    st.rerun()
        own.button(t("shell.empty.own_data"), key="ui_go_data", on_click=_go_to, args=("data",),
                   icon=":material/upload:", width="stretch")


def _scenario_selector(summary: pd.DataFrame) -> str:
    """Global scenario switch shared by the Overview and Risks pages."""
    options = summary.Scenario.tolist()
    if st.session_state.get("sequential_scenario") not in options:
        st.session_state["sequential_scenario"] = options[0]
    selected = st.segmented_control(t("shell.scenario.label"), options, key="sequential_scenario",
                                    format_func=lambda v, locale=current_locale(): ui_shell.scenario_label(v, locale))
    if selected is None:
        selected = options[0]
        st.session_state["sequential_scenario"] = selected
    return selected


def _run_caption(manifest: dict) -> str:
    return t("shell.run.caption", run=manifest["Run_ID"],
             mode=ui_shell.code_label(manifest.get("Data_Mode", "reference input")))


# KPI tiles: (column, which direction is better). Deltas come from the KPI engine's
# "<KPI>_Change" columns (scenario minus Baseline at the same grain); none are computed here.
_KPI_TILES = (("Demand_Fulfillment_Rate", "higher"), ("Production_Coverage_Rate", "higher"),
              ("Capacity_Utilization", "neutral"), ("Ending_Backlog", "lower"), ("Lost_Sales_Qty", "lower"))
_DELTA_COLOR = {"higher": "normal", "lower": "inverse", "neutral": "off"}


def _is_ratio(column: str) -> bool:
    metric = METRICS.get(column)
    return (metric is not None and metric.kind == "ratio") or column.endswith(_RATIO_SUFFIXES)


def _kpi_tiles(row: pd.Series, weekly: pd.DataFrame, scenario: str) -> None:
    """Five KPI tiles with the engine's Baseline change and a weekly trend line."""
    for card, (column, better) in zip(st.columns(len(_KPI_TILES)), _KPI_TILES):
        ratio = _is_ratio(column)
        change = row.get(column + "_Change") if scenario != "Baseline" else None
        delta, color = None, _DELTA_COLOR[better]
        if change is not None and pd.notna(change):
            delta = ui_shell.format_points(change) if ratio else ui_shell.format_signed_quantity(change)
            if float(change) == 0:
                color = "off"
        trend = pd.to_numeric(weekly[column], errors="coerce").dropna().tolist() if column in weekly else []
        with card:
            st.metric(display_label(column, current_locale()),
                      ui_shell.format_ratio(row[column]) if ratio else ui_shell.format_quantity(row[column]),
                      delta=delta, delta_color=color,
                      delta_description=t("shell.kpi.vs_baseline") if delta is not None else None,
                      help=help_text(column, current_locale()), border=True,
                      chart_data=trend if len(trend) > 1 else None, chart_type="line")


def _risk_status(outputs: dict, scenario: str, row: pd.Series, *, link: bool = True,
                 counts: bool = True) -> None:
    """Status badges from the engine's product risk categories and bottleneck count."""
    try:
        categories = product_risk_ranking(outputs["allocation"], _risk_thresholds())
    except (KeyError, ValueError):
        return
    current = categories[categories.Scenario.eq(scenario)].Risk_Category.value_counts()
    at_risk, watch = int(current.get("At Risk", 0)), int(current.get("Watch", 0))
    badges = st.container(horizontal=True, gap="small", vertical_alignment="center")
    with badges:
        # On Overview (counts=False) the risk alert above already states the at-risk count.
        if counts and at_risk:
            st.badge(t("shell.status.at_risk", n=at_risk), icon=":material/error:", color="red")
        if watch and (counts or at_risk):
            st.badge(t("shell.status.watch", n=watch), icon=":material/visibility:", color="orange")
        if counts and not at_risk and not watch:
            st.badge(t("shell.status.healthy"), icon=":material/check_circle:", color="green")
        bottlenecks = row.get("Bottleneck_Plant_Weeks")
        if bottlenecks is not None and pd.notna(bottlenecks) and bottlenecks > 0:
            st.badge(t("shell.status.bottlenecks", n=int(bottlenecks)), icon=":material/factory:", color="gray")
        if not _risk_thresholds().is_default:
            st.badge(t("risk.cfg.custom_badge"), icon=":material/tune:", color="blue")
        if link:
            st.button(t("shell.status.view_risks"), key="ui_view_risks", type="tertiary",
                      icon=":material/arrow_forward:", on_click=_go_to, args=("risks",))


_RISK_BADGE = {"At Risk": ("red", ":material/error:"), "Watch": ("orange", ":material/visibility:")}


def _top_risks(outputs: dict, scenario: str, limit: int = 3) -> None:
    """The first products in the engine's risk order (no new ranking or threshold)."""
    with st.container(border=True):
        st.markdown(f"**{t('shell.overview.top_risks')}**")
        try:
            ranking = product_risk_ranking(outputs["allocation"], _risk_thresholds())
        except (KeyError, ValueError):
            st.caption(t("shell.overview.no_risks"))
            return
        current = ranking[ranking.Scenario.eq(scenario) & ranking.Risk_Category.isin(list(_RISK_BADGE))].head(limit)
        if current.empty:
            st.caption(t("shell.overview.no_risks"))
            return
        for record in current.itertuples(index=False):
            color, icon = _RISK_BADGE[record.Risk_Category]
            line = st.container(horizontal=True, gap="small", vertical_alignment="center")
            line.badge(localize(record.Risk_Category), icon=icon, color=color)
            line.markdown(f"**{record.Product_Name}**")
            st.caption(t("shell.overview.risk_line",
                         rate=ui_shell.format_ratio(record.Demand_Fulfillment_Rate),
                         backlog=ui_shell.format_quantity(record.Ending_Backlog)))
        st.button(t("shell.status.view_risks"), key="ui_top_risks_more", type="tertiary",
                  icon=":material/arrow_forward:", on_click=_go_to, args=("risks",))


_STRESS_ORDER = ("Baseline", "Demand_Surge", "Capacity_Disruption", "Combined_Stress")


def _product_risks(outputs: dict) -> pd.DataFrame | None:
    try:
        return product_risk_ranking(outputs["allocation"], _risk_thresholds())
    except (KeyError, ValueError):
        return None


def _risk_alert(outputs: dict, scenario: str) -> None:
    """One-sentence headline built from the engine's risk ranking and plant bottleneck summary."""
    ranking = _product_risks(outputs)
    if ranking is None:
        return
    current = ranking[ranking.Scenario.eq(scenario)]
    at_risk = current[current.Risk_Category.eq("At Risk")]
    watch = int(current.Risk_Category.eq("Watch").sum())
    name = ui_shell.scenario_label(scenario)
    plant_text = ""
    try:
        plants = plant_bottleneck_summary(outputs["pools"])
        plants = plants[plants.Scenario.eq(scenario)]
        if not plants.empty and plants.iloc[0].Bottleneck_Weeks > 0:
            top = plants.iloc[0]
            plant_text = ("" if ui_shell.locale_is_chinese() else " ") + t("shell.alert.plant", plant=top.Plant_ID, weeks=int(top.Bottleneck_Weeks),
                                 total=int(top.Plant_Weeks))
    except (KeyError, ValueError):
        pass
    if not at_risk.empty:
        st.error(t("shell.alert.at_risk", scenario=name, n=len(at_risk),
                   units=ui_shell.format_quantity(at_risk.Current_Demand_Unfulfilled_Qty.sum())) + plant_text,
                 icon=":material/warning:")
    elif watch:
        st.warning(t("shell.alert.watch", scenario=name, n=watch) + plant_text, icon=":material/visibility:")
    else:
        st.success(t("shell.alert.healthy", scenario=name) + plant_text, icon=":material/check_circle:")


def _plant_week_investigation_entry(run_id: str, scenario: str, plant: str, week: str) -> None:
    """Seed Root Cause Investigation with one plant-week (heat map click); the most affected
    product in that plant-week is selected."""
    _seed_investigation(run_id, scenario, plant=plant, week=week)
    st.session_state["ui_handoff"] = (run_id, scenario, f"{plant} · {week}")


def _heatmap_clicked(run_id: str, scenario: str) -> None:
    state = st.session_state.get("ui_overview_heatmap") or {}
    selection = state.get("selection", {}) if hasattr(state, "get") else {}
    points = selection.get("cell") or []
    if points and points[0].get("Plant_ID") and points[0].get("_date"):
        _plant_week_investigation_entry(run_id, scenario, str(points[0]["Plant_ID"]), str(points[0]["_date"]))


def _capacity_hotspots(performance: pd.DataFrame, pools: pd.DataFrame, scenario: str, run_id: str) -> None:
    """Plant × week utilization heat map from the engine's Scenario × Plant × Week rows."""
    rows = performance[performance.Aggregation_Level.eq("Scenario × Plant × Week") & performance.Scenario.eq(scenario)]
    with st.container(border=True):
        st.markdown(f"**{t('shell.overview.heatmap_title')}**")
        if rows.empty:
            st.caption(t("shell.overview.no_risks"))
            return
        labels = {column: display_label(column, current_locale())
                  for column in ("Capacity_Utilization", "Demand_Fulfillment_Rate", "Ending_Backlog")}
        labels.update({"Plant_ID": t("shell.overview.heatmap.plant"), "Order_Date": t("shell.unit.week")})
        st.altair_chart(ui_shell.capacity_heatmap(rows, labels=labels, height_per_plant=40), width="stretch",
                        key="ui_overview_heatmap", selection_mode="cell",
                        on_select=lambda: _heatmap_clicked(run_id, scenario))
        st.caption(t("shell.overview.heatmap_caption"))
        try:
            plants = plant_bottleneck_summary(pools)
        except (KeyError, ValueError):
            return
        plants = plants[plants.Scenario.eq(scenario)].sort_values("Plant_ID")
        line = st.container(horizontal=True, gap="small")
        for record in plants.itertuples(index=False):
            short = int(record.Bottleneck_Weeks)
            line.badge(t("shell.overview.plant_line", plant=record.Plant_ID,
                         util=ui_shell.format_ratio(record.Capacity_Utilization),
                         weeks=short, total=int(record.Plant_Weeks)),
                       icon=":material/factory:", color="red" if short else "gray")


def _select_scenario(scenario: str) -> None:
    st.session_state["sequential_scenario"] = scenario


def _scenario_risk_strip(outputs: dict, summary: pd.DataFrame, scenario: str) -> None:
    """Every scenario side by side: at-risk products and the engine's scenario KPIs."""
    ranking = _product_risks(outputs)
    if ranking is None:
        return
    counts = ranking[ranking.Risk_Category.eq("At Risk")].groupby("Scenario").size()
    order = [s for s in _STRESS_ORDER if s in set(summary.Scenario)] + \
        [s for s in summary.Scenario if s not in _STRESS_ORDER]
    with st.container(border=True):
        st.markdown(f"**{t('shell.overview.strip_title')}**")
        st.caption(t("shell.overview.strip_caption"))
        for column, name in zip(st.columns(len(order)), order):
            record = summary[summary.Scenario.eq(name)].iloc[0]
            n = int(counts.get(name, 0))
            with column, st.container(border=True):
                st.markdown(f"**{ui_shell.scenario_label(name)}**")
                if n:
                    st.badge(t("shell.status.at_risk", n=n), icon=":material/error:", color="red")
                else:
                    st.badge(t("shell.status.healthy"), icon=":material/check_circle:", color="green")
                bottlenecks = record.get("Bottleneck_Plant_Weeks")
                st.caption(t("shell.overview.strip_line",
                             rate=ui_shell.format_ratio(record.Demand_Fulfillment_Rate),
                             backlog=ui_shell.format_quantity(record.Ending_Backlog),
                             weeks=int(bottlenecks) if pd.notna(bottlenecks) else 0))
                if name == "Baseline":
                    st.caption(t("shell.overview.strip_reference"))
                else:
                    rate_change = record.get("Demand_Fulfillment_Rate_Change")
                    color = "red" if pd.notna(rate_change) and rate_change < 0 else "green" if pd.notna(rate_change) and rate_change > 0 else "gray"
                    st.markdown(f":{color}[{t('shell.overview.strip_delta', rate=ui_shell.format_points(rate_change), backlog=ui_shell.format_signed_quantity(record.get('Ending_Backlog_Change')))}]")
                if name == scenario:
                    st.caption(t("shell.overview.strip_current"))
                else:
                    st.button(t("shell.overview.strip_view"), key=f"ui_overview_strip_{name}", type="tertiary",
                              icon=":material/arrow_forward:", on_click=_select_scenario, args=(name,))


def _overview_page(run: dict) -> None:
    outputs, manifest = run["outputs"], run["manifest"]
    performance = outputs["performance"]
    summary = scenario_kpis(performance)
    ui_shell.page_header(t("shell.overview.title"), _run_caption(manifest))
    _first_use_guide()
    scenario = _scenario_selector(summary)
    row = summary[summary.Scenario.eq(scenario)].iloc[0]
    weekly = performance[performance.Aggregation_Level.eq("Scenario × Week")
                         & performance.Scenario.eq(scenario)].sort_values("Order_Date")
    # Control-tower layout (Owner request 2026-12-04): the problems first, then the detail.
    _risk_alert(outputs, scenario)
    _risk_status(outputs, scenario, row, counts=False)
    action_views.render_main_causes(run, scenario)   # SCOPE WP-9: where the shortfall comes from
    _kpi_tiles(row, weekly, scenario)
    if run.get("extra"):
        enterprise_views.render_kpi_tiles(run["extra"], scenario, outputs["allocation"])
    heat_column, risk_column = st.columns([2, 1], gap="medium")
    with heat_column:
        _capacity_hotspots(performance, outputs["pools"], scenario, manifest["Run_ID"])
    with risk_column:
        _top_risks(outputs, scenario, limit=5)
    _scenario_risk_strip(outputs, summary, scenario)
    with st.container(border=True):
        series = {column: display_label(column, current_locale())
                  for column in ("Ending_Inventory", "Ending_Backlog", "Lost_Sales_Qty")}
        st.markdown(f"**{t('shell.overview.chart_title')}**")
        st.altair_chart(ui_shell.weekly_line_chart(weekly, "Order_Date", series,
                                                   y_title=t("shell.unit.units"), x_title=t("shell.unit.week")),
                        width="stretch")
    with st.expander(t("shell.overview.capacity_table"), icon=":material/table:"):
        _display_dataframe(outputs["pools"][outputs["pools"].Scenario.eq(scenario)], hide_index=True,
                           width="stretch")
    st.caption(t('ui.sequential_views.1414d57755db'))


_COMPARISON_COLUMNS = ("Demand_Fulfillment_Rate", "Demand_Fulfillment_Rate_Change", "Production_Coverage_Rate",
                       "Capacity_Utilization", "Ending_Backlog", "Ending_Backlog_Change", "Lost_Sales_Qty",
                       "Lost_Sales_Qty_Change", "Bottleneck_Plant_Weeks")


def _comparison_view(summary: pd.DataFrame) -> pd.DataFrame:
    """Display copy of the key scenario KPIs; ratio changes are written in percentage points."""
    view = summary[["Scenario", *[c for c in _COMPARISON_COLUMNS if c in summary]]].copy()
    view["Scenario"] = view["Scenario"].map(ui_shell.scenario_label)
    for column in view.columns:
        if column.endswith("_Change"):
            base = column[:-len("_Change")]
            view[column] = view[column].map(ui_shell.format_points if _is_ratio(base)
                                            else ui_shell.format_signed_quantity)
    return view


def _scenarios_page(run: dict) -> None:
    outputs, manifest = run["outputs"], run["manifest"]
    summary = scenario_kpis(outputs["performance"])
    ui_shell.page_header(t("shell.scenarios.title"), t("shell.scenarios.subtitle"))
    with st.container(border=True):
        left, right = st.columns(2, gap="large")
        with left:
            st.altair_chart(ui_shell.scenario_bar_chart(
                summary, "Demand_Fulfillment_Rate", ratio=True,
                title=display_label("Demand_Fulfillment_Rate", current_locale())), width="stretch")
        with right:
            st.altair_chart(ui_shell.scenario_bar_chart(
                summary, "Ending_Backlog", ratio=False,
                title=display_label("Ending_Backlog", current_locale()) + " · " + t("shell.unit.units")),
                width="stretch")
        st.markdown(f"**{t('nav.scenario_comparison')}**")
        _display_dataframe(_comparison_view(summary), hide_index=True, width="stretch")
        with st.expander(t("shell.scenarios.all_columns"), icon=":material/table:"):
            # Display only: columns that are empty for every scenario (e.g. Plant_ID, Order_Date) add no information.
            _display_dataframe(summary.loc[:, summary.notna().any()], hide_index=True, width="stretch")
    with st.container(border=True):
        countermeasure_views.render_panel(run, summary.Scenario.tolist(), _recalculate,
                                          st.session_state.get(enterprise_views.SOURCE_KEY), _display_dataframe,
                                          lambda value: ui_shell.scenario_label(value, current_locale()))
    with st.container(border=True):
        _scenario_tradeoff_analysis(run["run_dir"], manifest)


_RISK_FIELDS = (("at_risk_fulfillment_below", "rate"), ("at_risk_unfulfilled_above", "qty"),
                ("at_risk_ending_backlog_above", "qty"), ("at_risk_lost_sales_above", "qty"),
                ("watch_coverage_below", "rate"), ("watch_ending_inventory_at_or_below", "qty"))


def _risk_thresholds() -> RiskThresholds:
    """The user's product risk criteria for this session; defaults equal the original rules."""
    stored = st.session_state.get("risk_thresholds")
    return stored if isinstance(stored, RiskThresholds) else DEFAULT_RISK_THRESHOLDS


def _update_risk_thresholds() -> None:
    values = {}
    for field, kind in _RISK_FIELDS:
        value = float(st.session_state.get(f"risk_cfg_{field}", 0.0))
        values[field] = value / 100 if kind == "rate" else value
    try:
        st.session_state["risk_thresholds"] = RiskThresholds(**values)
    except ValueError:
        pass  # The number inputs already enforce the ranges; keep the last valid criteria.


def _reset_risk_thresholds() -> None:
    st.session_state["risk_thresholds"] = DEFAULT_RISK_THRESHOLDS
    for field, _ in _RISK_FIELDS:
        st.session_state.pop(f"risk_cfg_{field}", None)


def _risk_threshold_settings() -> None:
    """Let the user adjust the At Risk / Watch criteria (display analysis only; no re-planning)."""
    limits = _risk_thresholds()
    title = t("risk.cfg.title") + ("" if limits.is_default else t("risk.cfg.custom_suffix"))
    with st.expander(title, icon=":material/tune:"):
        st.caption(t("risk.cfg.intro"))
        columns = dict(zip(("at_risk", "watch"), st.columns(2)))
        for group, column in columns.items():
            column.markdown(f"**{t(f'risk.cfg.{group}')}**")
        for field, kind in _RISK_FIELDS:
            key = f"risk_cfg_{field}"
            if key not in st.session_state:
                current = getattr(limits, field)
                st.session_state[key] = round(current * 100, 4) if kind == "rate" else float(current)
            column = columns["at_risk" if field.startswith("at_risk") else "watch"]
            column.number_input(t(f"risk.cfg.{field}"), min_value=0.0,
                                max_value=100.0 if kind == "rate" else None, step=1.0, key=key,
                                on_change=_update_risk_thresholds)
        st.button(t("risk.cfg.reset"), key="risk_cfg_button_reset", on_click=_reset_risk_thresholds,
                  icon=":material/restart_alt:", disabled=limits.is_default)


def _risks_page(run: dict) -> None:
    outputs, manifest = run["outputs"], run["manifest"]
    summary = scenario_kpis(outputs["performance"])
    ui_shell.page_header(t("shell.risks.title"), t("shell.risks.subtitle"))
    handoff = st.session_state.get("ui_handoff")
    handoff_active = bool(handoff and handoff[0] == manifest["Run_ID"])
    if handoff_active:
        st.info(t("workflow.handoff", scenario=ui_shell.scenario_label(handoff[1]), product=handoff[2]))
    scenario = _scenario_selector(summary)
    _risk_status(outputs, scenario, summary[summary.Scenario.eq(scenario)].iloc[0], link=False)
    _risk_threshold_settings()
    _planning_risk_summary(outputs, scenario, manifest)
    with st.expander(t("nav.capacity_allocation_detail"), icon=":material/table:"):
        frame = outputs["allocation"][outputs["allocation"].Scenario.eq(scenario)]
        columns = ["Order_Date", "Plant_ID", "Product Card Id", "Planning_Priority", "Allocation_Order",
                   "Scenario_Qualified_Demand", "Beginning_Inventory", "Beginning_Backlog", "External_Receipts_Qty",
                   "Required_Production_Qty", "Internal_Production_Qty", "Workload_Factor", "Allocated_Workload",
                   "Fulfilled_Backlog_Qty", "Fulfilled_Current_Qty", "Ending_Inventory", "Ending_Backlog", "Lost_Sales_Qty"]
        _display_dataframe(frame[columns].sort_values(["Order_Date", "Plant_ID", "Allocation_Order"]),
                           hide_index=True, use_container_width=True)


def _published_outputs(run: dict) -> None:
    """Downloads and the run's assumptions (Data page)."""
    run_dir, manifest = run["run_dir"], run["manifest"]
    st.markdown(f"**{t('ui.sequential_views.1658927c5cc2')}**")
    st.caption(t('ui.sequential_views.8a560f0492ce', p0=manifest['Run_ID'],
                 p1=ui_shell.code_label(manifest.get('Data_Mode', 'reference input')),
                 p2=manifest['Configuration']['assumption_version'],
                 p3=ui_shell.code_label(manifest['Configuration']['planning_interpretation'])))
    downloads = st.columns(3)
    for column, filename, label, mime in [
        (downloads[0], "performance_result.csv", "Download KPI results", "text/csv"),
        (downloads[1], "allocation_result.csv", "Download allocation detail", "text/csv"),
        (downloads[2], "run_manifest.json", "Download run manifest", "application/json"),
    ]:
        column.download_button(localize(label), (run_dir / filename).read_bytes(), file_name=filename, mime=mime,
                               key=f'ui_published_download_{filename}', icon=":material/download:")
    with st.expander(t('ui.sequential_views.c4f973bed87a')):
        st.json({"Configuration": manifest["Configuration"], "Scope": manifest.get("Scope", {}),
                 "Input_Validation": manifest.get("Input_Validation", {}), "Limitations": manifest["Limitations"]})


def _data_page() -> None:
    """Bring your own data; advanced options (packaged config, saved results, legacy model)."""
    ui_shell.page_header(t("shell.data.title"), t("shell.data.subtitle"))
    _upload_run_confirmation()
    demos = st.container(horizontal=True, gap="small", vertical_alignment="center")
    demos.markdown(f"**{t('shell.data.demo_plans')}**")
    for key, label, config, help_key in (("ui_data_load_demo", "shell.empty.load_demo", DEMO_CONFIG, "shell.demo.small_help"),
                                         ("ui_data_load_extended", "shell.empty.load_extended", EXTENDED_DEMO_CONFIG,
                                          "shell.demo.extended_help")):
        if demos.button(t(label), key=key, icon=":material/play_arrow:", help=t(help_key)):
            with st.spinner(t("shell.empty.loading")):
                if _run_packaged_config(config):
                    st.success(t('ui.sequential_views.c4663e34ece9'))
    with st.expander(t("shell.data.advanced"), icon=":material/tune:"):
        model = st.selectbox(t('ui.main.914d526ec39a'), ["Sequential workload", "Legacy independent weeks"],
                             key='ui_planning_model',
                             format_func=lambda value, locale=current_locale(): _planning_model_label(value, locale),
                             help=_planning_model_help(st.session_state.get('ui_planning_model', 'Sequential workload')))
        if model == "Sequential workload":
            st.session_state.setdefault('ui_sequential_config_path', DEMO_CONFIG)
            # The active run (demo, upload or typed path) is canonical; show it in the path field.
            if st.session_state.get("sequential_run_dir"):
                st.session_state["ui_published_run_path"] = st.session_state["sequential_run_dir"]
            config_text = st.text_input(t("ui.sequential_views.8ac82fd8e33c"),
                                        key='ui_sequential_config_path')
            if st.button(t('ui.sequential_views.674b67e4a20b'), key='ui_sequential_views_button_10'):
                if _run_packaged_config(config_text):
                    st.success(t('ui.sequential_views.c4663e34ece9'))
            st.text_input(t('ui.sequential_views.e1694cb96dd8'), key='ui_published_run_path',
                          on_change=_sync_published_path, help=t("workflow.path"))
            st.toggle(t("shell.data.show_technical"), key="ui_show_technical")
    _display_metadata_sidebar()
    if st.session_state.get("ui_planning_model", "Sequential workload") != "Sequential workload":
        _legacy_views()
        return
    run = _active_run()
    if run is not None:
        with st.container(border=True):
            _published_outputs(run)
    _restore_user_upload_state()
    _user_csv_upload_workflow()


def _legacy_views() -> None:
    """Legacy independent-weeks model (kept unchanged, reachable from Advanced)."""
    _run_controls()
    output_dir = Path(st.session_state.get("scenario_output_dir", _default_output_dir()))
    try:
        outputs = load_dashboard_outputs(output_dir)
    except (FileNotFoundError, ValueError) as exc:
        st.warning(t('ui.main.f3794f1bb357', p0=exc))
        return
    performance = outputs["performance"]
    scenario = scenario_kpis(performance)
    tabs = st.tabs([t('nav.scenario_overview'), t('nav.scenario_comparison'), t('nav.capacity_allocation_detail')])
    with tabs[0]:
        _overview(performance, scenario)
    with tabs[1]:
        _comparison(performance)
    with tabs[2]:
        _allocation_detail(outputs["allocation"])


def _plotly_bar(frame, **kwargs):
    view = frame.copy(deep=True)
    kwargs["title"] = localize(kwargs.get("title", ""))
    kwargs["labels"] = {str(c): display_label(str(c), current_locale()) for c in view.columns}
    if current_locale() == "zh-TW":
        if "KPI" in view:
            view["KPI"] = view["KPI"].map(lambda value: display_label(str(value), current_locale()))
        if "Performance_Status" in view:
            view["Performance_Status"] = view["Performance_Status"].map(localize)
    return px.bar(view, **kwargs)

_RATIO_SUFFIXES = ("_Rate", "Utilization", "Service_Level")


def _display_dataframe(frame, **kwargs):
    """Label and format columns through Streamlit display configuration.

    Values are not recalculated: ratios are shown as percentages, quantities as whole
    numbers or one decimal, midnight timestamps as dates, and technical columns are
    hidden (column_order) unless "Show technical columns" is on.
    """
    if hasattr(frame, "columns"):
        view = frame
        dates = [c for c in frame.columns if ui_shell.is_date_column(str(c)) and frame[c].dtype == object]
        if dates:
            view = frame.copy(deep=True)
            for column in dates:
                view[column] = view[column].map(
                    lambda v: v[:-9] if isinstance(v, str) and v.endswith(" 00:00:00") else v)
        scenario_columns = [c for c in view.columns if str(c) == "Scenario" or str(c).endswith("_Scenario")]
        if scenario_columns:
            # Display only: translated scenario names (the frame's stored values are unchanged).
            view = view.copy(deep=True) if view is frame else view
            for column in scenario_columns:
                view[column] = view[column].map(lambda v: v if pd.isna(v) else ui_shell.scenario_label(v))
        text_columns = [c for c in view.columns if str(c) in ("Risk_Reason", "Risk_Signals")]
        if text_columns:
            # Display only: engine explanations in the interface language (stored text unchanged).
            view = view.copy(deep=True) if view is frame else view
            for column in text_columns:
                view[column] = view[column].map(risk_text.translate)
        risk_columns = [c for c in view.columns if str(c).startswith("Risk_Category")]
        if risk_columns:
            # Display only: At Risk / Watch / Healthy in the interface language.
            view = view.copy(deep=True) if view is frame else view
            for column in risk_columns:
                view[column] = view[column].map(lambda v: v if pd.isna(v) else localize(v))
        config = {}
        for column in view.columns:
            name = str(column)
            title = localize(display_label(name, current_locale()))
            tip = help_text(name, current_locale()) + " · " + name
            if pd.api.types.is_numeric_dtype(view[column]) and not pd.api.types.is_bool_dtype(view[column]):
                metric = METRICS.get(name)
                ratio = (metric is not None and metric.kind == "ratio") or name.endswith(_RATIO_SUFFIXES)
                config[name] = st.column_config.NumberColumn(
                    title, help=tip, format=ui_shell.number_format(view[column], "ratio" if ratio else "quantity"))
            else:
                config[name] = st.column_config.Column(title, help=tip)
        kwargs.setdefault("column_config", config)
        if not st.session_state.get("ui_show_technical", False):
            kwargs.setdefault("column_order", [c for c in view.columns if str(c) not in ui_shell.TECHNICAL_COLUMNS])
        frame = view
    return st.dataframe(frame, **kwargs)


def _chart_copy(frame):
    """Display copy with readable series names in both languages (UI/UX U1)."""
    view = frame.copy(deep=True)
    view = (view.rename(columns={c: display_label(str(c), current_locale()) for c in view.columns})
            if hasattr(view, "columns") else view.rename(display_label(str(view.name), current_locale())))
    if view.index.name:
        view.index.name = display_label(str(view.index.name), current_locale())
    return view


def _display_line_chart(frame, **kwargs):
    return st.line_chart(_chart_copy(frame), **kwargs)


def _display_bar_chart(frame, **kwargs):
    return st.bar_chart(_chart_copy(frame), **kwargs)


def _apply_locale(request_key):
    """Only a locale change: capture submitted form values, never plan/validate."""
    _capture_user_upload_state()
    prefixes = ("upload_", "map_", "provenance_", "eligibility_", "wp2_",
                "investigation_", "risk_", "detail_", "ui_", "sequential_")
    snapshot = {key: value for key, value in st.session_state.items()
                if key.startswith(prefixes) and not key.startswith("upload_widget_")
                and key not in {"ui_locale", "ui_locale_restore", "ui_language_request", request_key}
                and "_button_" not in key
                and key not in {"ui_user_guide_toggle", "ui_user_guide_close", "ui_load_demo", "ui_go_data",
                                "ui_view_risks", "ui_top_risks_more", "ui_load_extended",
                                "ui_data_load_demo", "ui_data_load_extended"}
                and not key.startswith(("ui_quick_pair_", "ui_overview_"))
                and not key.startswith("ui_guide_nav_")
                and "_download_" not in key
                and not key.startswith("wp2_investigate_")}
    st.session_state["ui_locale_restore"] = snapshot
    requested = st.session_state.get(request_key)
    st.session_state["ui_locale"] = requested if requested in ("en", "zh-TW") else current_locale()
    # The menu always shows its "語言 / Language" placeholder (shortened 2026-12-14, SCOPE WP-8); the choice is applied above.
    st.session_state["ui_language_request"] = None


def _restore_locale_state():
    for key, value in st.session_state.pop("ui_locale_restore", {}).items():
        st.session_state[key] = value


def _toggle_user_guide():
    is_open = not st.session_state.get("ui_user_guide_open", False)
    st.session_state["ui_user_guide_open"] = is_open
    if is_open:
        st.session_state.setdefault("ui_guide_section", SECTION_IDS[0])


def _close_user_guide():
    st.session_state["ui_user_guide_open"] = False


def _select_guide_section(section_id: str):
    if section_id in SECTION_IDS:
        st.session_state["ui_guide_section"] = section_id


_TOUR_CLOSED_KEY = "ui_tour_closed"


def _close_first_use_guide() -> None:
    st.session_state[_TOUR_CLOSED_KEY] = True


def _reopen_first_use_guide() -> None:
    st.session_state[_TOUR_CLOSED_KEY] = False
    ui_shell.set_page("overview")


def _first_use_guide() -> None:
    """First-use card on Overview (planner/buyer SCOPE WP-7): three steps; closed for the rest of the session."""
    if st.session_state.get(_TOUR_CLOSED_KEY):
        return
    with st.container(border=True):
        title, close = st.columns([6, 1], vertical_alignment="center")
        title.markdown(f"**{t('tour.title')}**")
        close.button(t("tour.close"), key="ui_button_tour_close", on_click=_close_first_use_guide,
                     icon=":material/close:", width="stretch")
        steps = st.columns(3, gap="medium")
        for number, column in enumerate(steps, 1):
            column.markdown(f"**{number}. {t(f'tour.step{number}.title')}**")
            column.caption(t(f"tour.step{number}.body"))


def _render_user_guide() -> None:
    """Render the guide without unmounting the app or its Planning form."""
    if not st.session_state.get("ui_user_guide_open", False):
        return
    locale = current_locale()
    try:
        sections = load_sections(locale)
    except GuideContentError as exc:
        message_key = "guide.missing_translation" if "Missing guide translation" in str(exc) else "guide.content_error"
        st.error(t(message_key))
        return

    content_by_id = {section.section_id: section for section in sections}
    active_id = st.session_state.get("ui_guide_section", SECTION_IDS[0])
    if active_id not in content_by_id:
        active_id = SECTION_IDS[0]
        st.session_state["ui_guide_section"] = active_id
    section = content_by_id[active_id]
    with st.container(border=True):
        st.markdown('<div id="ui-v12-guide-top"></div>', unsafe_allow_html=True)
        title_column, close_column = st.columns([5, 1])
        with title_column:
            st.subheader(t("guide.title"))
            st.caption(t("guide.introduction"))
        with close_column:
            st.button(t("guide.close"), key="ui_user_guide_close", on_click=_close_user_guide)

        toc_column, content_column = st.columns([1.15, 3], gap="large", vertical_alignment="top")
        with toc_column:
            st.markdown(f"#### {t('guide.toc')}")
            for index, (section_id, label) in enumerate(navigation(locale), start=1):
                st.button(f"{index:02d}. {label}", key=f"ui_guide_nav_{section_id}",
                          on_click=_select_guide_section, args=(section_id,),
                          type="primary" if section_id == active_id else "secondary",
                          use_container_width=True)
            st.caption(t("guide.active", section=section.title))
            st.button(t("tour.reopen"), key="ui_guide_button_reopen_tour", on_click=_reopen_first_use_guide,
                      icon=":material/tour:", use_container_width=True)
        with content_column:
            st.markdown(f"### {section.title}")
            st.markdown(section.introduction)
            for subsection in section.subsections:
                with st.expander(subsection.title, expanded=False):
                    st.markdown(subsection.markdown)
            st.markdown(f"[↑ {t('guide.back_to_top')}](#ui-v12-guide-top)")


def _planning_model_label(value: str, locale: str | None = None) -> str:
    key = "model.sequential.label" if value == "Sequential workload" else "model.legacy.label"
    return t(key, locale=locale)


def _planning_model_help(value: str) -> str:
    key = "model.sequential.help" if value == "Sequential workload" else "model.legacy.help"
    return t(key)


def _display_metadata_sidebar():
    with st.expander(t("display.technical"), icon=":material/info:"):
        _display_dataframe(pd.DataFrame([
            {"Metric_ID": key, "Label": display_label(key, current_locale()),
             "Definition": help_text(key, current_locale())} for key in METRICS
        ]), hide_index=True)
        for code, values in STATUS.items():
            st.caption(code + " · " + values[3 if current_locale() == "zh-TW" else 2])
        for code, values in COHORTS.items():
            st.caption(code + " · " + values[1 if current_locale() == "zh-TW" else 0])

# Session keys kept when the user switches pages (widget state would otherwise be dropped).
_PAGE_STATE_PREFIXES = ("wp2_", "investigation_", "risk_", "detail_")
_PAGE_STATE_KEYS = ("ui_planning_model", "ui_sequential_config_path", "ui_published_run_path")


def _persist_page_state() -> None:
    for key in list(st.session_state.keys()):
        if ((key.startswith(_PAGE_STATE_PREFIXES) and not key.startswith("wp2_investigate_")
             and "_download_" not in key and "_button_" not in key) or key in _PAGE_STATE_KEYS):
            st.session_state[key] = st.session_state[key]
    ui_shell.persist_widget_state()


def _top_bar() -> str:
    """Brand, page navigation, language and User Guide in one row."""
    st.session_state.setdefault("ui_language_request", None)
    brand, nav, language, guide = st.columns([1.35, 5.3, 1.45, 1.3], gap="small",
                                             vertical_alignment="center")
    with brand:
        ui_shell.brand()
    with nav:
        page = ui_shell.navigation()
    with language:
        st.selectbox(t("locale.label"), ["zh-TW", "en"], key="ui_language_request", index=None,
                     placeholder=t("locale.menu"),
                     format_func=lambda value, current=current_locale(): (
                         ("English" if value == "en" else "繁體中文") + ("  ✓" if value == current else "")),
                     on_change=_apply_locale, args=("ui_language_request",),
                     label_visibility="collapsed")
    with guide:
        st.button(t("guide.entry"), key="ui_user_guide_toggle", on_click=_toggle_user_guide,
                  icon=":material/menu_book:", width="stretch",
                  type="primary" if st.session_state.get("ui_user_guide_open", False) else "secondary")
    ui_shell.rule()
    return page


def _autoload_enabled() -> bool:
    """Automatic demo loading; CONTROL_TOWER_AUTOLOAD_DEMO=0 turns it off (used by the test suite)."""
    return os.environ.get("CONTROL_TOWER_AUTOLOAD_DEMO", "1") != "0"


def main() -> None:
    st.set_page_config(page_title=t("shell.brand"), page_icon=":material/hub:", layout="wide")
    upload_cleanup.cleanup_once_per_process()   # SCOPE WP-8: upload folders older than 24 hours
    _restore_locale_state()
    _capture_user_upload_state()
    _persist_page_state()
    ui_shell.inject_style()
    page = _top_bar()
    _render_user_guide()
    if page == "data":
        _data_page()
        return
    run = _active_run()
    if run is None and _autoload_enabled() and not st.session_state.get("ui_demo_autoloaded"):
        # Owner request (2026-12-04): open straight into the control tower with the extended demo.
        # Once per session; the Data page still offers the small demo and the user's own data.
        st.session_state["ui_demo_autoloaded"] = True
        with st.spinner(t("shell.demo.autoloading")):
            if _run_packaged_config(EXTENDED_DEMO_CONFIG):
                run = _active_run()
                st.toast(t("shell.demo.autoloaded"), icon=":material/info:")
    st.session_state["_active_extra"] = (run or {}).get("extra")
    if run is not None and page in {"overview", "thisweek", "scenarios", "risks", "materials"}:
        enterprise_views.render_live_panel(st.session_state.get(enterprise_views.SOURCE_KEY), _recalculate)
    if page == "overview":
        # Owner decision (2026-12-03): the Copilot is part of the Overview page, below the plan.
        # It keeps its own synthetic Context, so it is available before a plan is loaded.
        if run is None:
            _empty_state()
        else:
            _overview_page(run)
        with st.container(border=True):
            render_copilot(*_copilot_dataset(run))
        return
    if run is None:
        _empty_state()
        return
    {"thisweek": _this_week_page, "scenarios": _scenarios_page, "risks": _risks_page,
     "materials": _materials_page}[page](run)


def _this_week_page(run: dict) -> None:
    """Planner/buyer action list (SCOPE WP-3): what to handle in planning week 1 and the next weeks."""
    summary = scenario_kpis(run["outputs"]["performance"])
    ui_shell.page_header(t("shell.thisweek.title"), t("shell.thisweek.subtitle"))
    scenario = _scenario_selector(summary)
    action_views.render_this_week(run, scenario)


def _materials_page(run: dict) -> None:
    """Buyer view (SCOPE WP-G): material shortages, supply timeline, planned purchase orders."""
    summary = scenario_kpis(run["outputs"]["performance"])
    ui_shell.page_header(t("shell.materials.title"), t("shell.materials.subtitle"))
    if not run.get("extra") or "material_results" not in run["extra"]:
        st.info(t("ent.materials.none"))
        return
    scenario = _scenario_selector(summary)
    supplier = buyer_views.supplier_filter(run["extra"])          # SCOPE WP-4 / D9
    enterprise_views.render_materials_page(
        run, run["extra"], scenario, _display_dataframe, supplier=supplier,
        after_shortages=lambda: buyer_views.render_buyer_sections(run, run["extra"], scenario, supplier, _display_dataframe))


if __name__ == "__main__":
    main()
