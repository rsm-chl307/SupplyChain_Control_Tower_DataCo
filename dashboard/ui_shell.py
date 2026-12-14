"""Application shell for the Graphite UI (UI/UX redesign U1, Owner-approved 2026-12-03).

Presentation only: top navigation, a small scoped style layer and display
formatting. No Planning, KPI or Copilot logic lives here, and canonical data
frames are never modified (formatting works on display copies).
"""
from __future__ import annotations

import math

import altair as alt
import pandas as pd
import streamlit as st

from dashboard.i18n import current_locale, dictionary, localize, t

# Stable page identifiers (tests and session state use these, never labels).
# Copilot is part of Overview (Owner decision 2026-12-03); Materials added 2026-12-14 (SCOPE WP-G).
PAGES = ("overview", "thisweek", "scenarios", "risks", "materials", "data")
PAGE_ICONS = {
    "overview": ":material/space_dashboard:",
    "thisweek": ":material/checklist:",
    "scenarios": ":material/compare_arrows:",
    "risks": ":material/report:",
    "materials": ":material/inventory_2:",
    "data": ":material/database:",
}
NAV_KEY = "ui_workspace"
PAGE_KEY = "ui_page"

# Widget values that must survive a page switch (Streamlit drops the state of
# widgets that are not rendered in a run).
PERSISTED_KEYS = ("sequential_scenario", "ui_show_technical")

# Columns that describe provenance or versions rather than planning results.
# Hidden by default; "Show technical columns" on the Data page reveals them.
TECHNICAL_COLUMNS = frozenset({
    "Aggregation_Level", "Capacity_Version", "Provenance_Type", "Factor_Version", "Workload_Unit",
    "Schema_Version", "Run_ID", "Quantity_Unit", "Coverage_Basis", "Eligibility_Version",
    "Backlog_Policy", "Assumption_Version", "Data_Mode", "Source_SHA256",
})

# Scoped style layer. Theme colors and the font stack come from .streamlit/config.toml;
# this loads the free Google Fonts (OFL) for that stack, tightens spacing and styles
# the top bar and KPI tiles.
_CSS = """
<style>
@import url("https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Noto+Sans+TC:wght@400;500;700&display=swap");
.block-container, [data-testid="stMainBlockContainer"] {padding-top: 4.25rem !important; padding-bottom: 3rem; max-width: 1280px;}
div[data-testid="stMetric"] {padding: 2px 0;}
div[data-testid="stMetricLabel"] p {font-size: 0.8rem; opacity: 0.75;}
div[data-testid="stMetricValue"] {font-variant-numeric: tabular-nums;}
.ui-brand {display: flex; align-items: center; gap: 10px; font-weight: 700; font-size: 1.25rem;
  white-space: nowrap; padding-top: 4px;}
.ui-brand-mark {width: 26px; height: 26px; border-radius: 6px; background: var(--primary-color, #2f5bd3);
  display: inline-block; flex: none;}
.ui-page-title {margin: 0.25rem 0 0.1rem 0;}
.ui-step {display: flex; align-items: center; gap: 10px; font-weight: 600; margin: 1.1rem 0 0.35rem 0;}
.ui-step-n {width: 24px; height: 24px; border-radius: 50%; display: inline-flex; align-items: center;
  justify-content: center; font-size: 0.8rem; color: #fff; background: var(--primary-color, #2f5bd3); flex: none;}
hr.ui-rule {margin: 0.4rem 0 1rem 0; border: 0; border-top: 1px solid rgba(128, 128, 128, 0.22);}
</style>
"""


# Dark theme: the light primary (#7f9cf5) needs dark text for WCAG AA (white text is only 2.6:1).
_DARK_CSS = """
<style>
[data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primaryFormSubmit"],
[data-testid="stBaseButton-primary"] p, [data-testid="stBaseButton-primaryFormSubmit"] p {color: #0f1115 !important;}
</style>
"""


def inject_style() -> None:
    """Add the scoped style layer once per run."""
    st.markdown(_CSS, unsafe_allow_html=True)
    theme = getattr(st.context, "theme", None)
    if getattr(theme, "type", None) == "dark":
        st.markdown(_DARK_CSS, unsafe_allow_html=True)


def persist_widget_state() -> None:
    """Keep selected widget values across page switches."""
    for key in PERSISTED_KEYS:
        if key in st.session_state:
            st.session_state[key] = st.session_state[key]


def page_label(page: str, locale: str | None = None) -> str:
    return PAGE_ICONS[page] + " " + t("shell.nav." + page, locale=locale or current_locale())


def brand() -> None:
    st.markdown('<div class="ui-brand"><span class="ui-brand-mark"></span>'
                + t("shell.brand") + "</div>", unsafe_allow_html=True)


def _on_navigation() -> None:
    selected = st.session_state.get(NAV_KEY)
    if selected in PAGES:  # Clicking the selected page again clears the control; keep the page.
        st.session_state[PAGE_KEY] = selected


def set_page(page: str) -> None:
    """Switch page from a callback (for example a handoff); takes effect on this run."""
    if page in PAGES:
        st.session_state[PAGE_KEY] = page


def navigation() -> str:
    """Top navigation; returns the selected page identifier.

    The canonical page lives in ``PAGE_KEY``. The segmented control keeps its value
    as the translated label, so it is re-synchronized from ``PAGE_KEY`` on every run;
    a language change therefore never resets the page.
    """
    page = st.session_state.get(PAGE_KEY)
    if page not in PAGES:
        page = "overview"
        st.session_state[PAGE_KEY] = page
    st.session_state[NAV_KEY] = page
    st.segmented_control(
        t("shell.nav.label"), PAGES, key=NAV_KEY,
        format_func=lambda page, locale=current_locale(): page_label(page, locale),
        on_change=_on_navigation, label_visibility="collapsed")
    return page


def page_header(title: str, subtitle: str | None = None) -> None:
    """Compact page title with one optional line of context."""
    st.markdown(f"## {title}")
    if subtitle:
        st.caption(subtitle)


def step(number: int, title: str) -> None:
    """Numbered step heading for multi-step flows (Data page)."""
    st.markdown(f'<div class="ui-step"><span class="ui-step-n">{number}</span>{title}</div>',
                unsafe_allow_html=True)


def info_tip(text: str) -> None:
    """Explanation moved off the page into a hover tooltip (planner/buyer SCOPE WP-6; wording unchanged)."""
    st.caption(t("shell.more_info"), help=text)


def rule() -> None:
    st.markdown('<hr class="ui-rule">', unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Display formatting (copies only; canonical values unchanged)
# ---------------------------------------------------------------------------
def scenario_label(scenario: object, locale: str | None = None) -> str:
    """Display name of a scenario (translated for the four standard scenarios, Owner request
    2026-12-03); other identifiers are shown with spaces. Stored values are unchanged."""
    text = str(scenario)
    if text.endswith("_Countermeasures") and len(text) > len("_Countermeasures"):  # SCOPE WP-2 fifth scenario
        return f"{scenario_label(text[:-len('_Countermeasures')], locale)} + {t('cm.suffix', locale=locale)}"
    key = f"scenario.{scenario}"
    return t(key, locale=locale) if key in dictionary("en") else text.replace("_", " ")


def format_quantity(value: object) -> str:
    """Whole numbers without decimals, otherwise one decimal; '—' when missing."""
    number = _finite(value)
    if number is None:
        return "—"
    return f"{number:,.0f}" if float(number).is_integer() else f"{number:,.1f}"


def format_ratio(value: object) -> str:
    number = _finite(value)
    return "—" if number is None else f"{number:.1%}"


def format_points(value: object) -> str:
    """Percentage-point difference of two ratios, signed."""
    number = _finite(value)
    return "—" if number is None else f"{number * 100:+.1f} pp"


def format_signed_quantity(value: object) -> str:
    """Signed change of a quantity: whole numbers without decimals, otherwise one decimal."""
    number = _finite(value)
    if number is None:
        return "—"
    return f"{number:+,.0f}" if float(number).is_integer() else f"{number:+,.1f}"


def _finite(value: object) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def is_date_column(name: str) -> bool:
    return name.endswith("Date") or name in {"Week", "Order_Week"}


def code_label(value, locale: str | None = None) -> str:
    """Readable label for an engine/config code (display only; stored values are unchanged)."""
    key = f"shell.code.{value}"
    return t(key, locale=locale) if key in dictionary("en") else localize(value, locale=locale)


def display_copy(frame: pd.DataFrame) -> pd.DataFrame:
    """Copy for display: dates as YYYY-MM-DD; technical columns removed unless requested."""
    view = frame.copy(deep=True)
    if not st.session_state.get("ui_show_technical", False):
        view = view[[column for column in view.columns if str(column) not in TECHNICAL_COLUMNS]]
    for column in view.columns:
        if is_date_column(str(column)):
            parsed = pd.to_datetime(view[column], errors="coerce")
            if parsed.notna().any():
                view[column] = parsed.dt.strftime("%Y-%m-%d").where(parsed.notna(), view[column])
    return view


def number_format(series: pd.Series, kind: str) -> str | None:
    """Streamlit NumberColumn format for a column: ratio, whole or one decimal."""
    if kind == "ratio":
        return "percent"
    values = pd.to_numeric(series, errors="coerce").dropna()
    if values.empty:
        return None
    return "%d" if (values % 1 == 0).all() else "%.1f"


def locale_is_chinese() -> bool:
    return current_locale() == "zh-TW"


# ---------------------------------------------------------------------------
# Charts (Altair, bundled with Streamlit; colors come from the theme)
# ---------------------------------------------------------------------------
def weekly_line_chart(frame: pd.DataFrame, date_column: str, series: dict[str, str], *,
                      y_title: str, x_title: str, height: int = 260) -> alt.Chart:
    """Weekly lines for several measures. ``series`` maps canonical column -> display label."""
    data = frame[[date_column, *series]].copy()
    data[date_column] = pd.to_datetime(data[date_column], errors="coerce")
    long = data.melt(id_vars=date_column, var_name="_measure", value_name="_value")
    long["_series"] = long["_measure"].map(series)
    order = list(series.values())
    return (alt.Chart(long).mark_line(point=alt.OverlayMarkDef(size=28), strokeWidth=2)
            .encode(x=alt.X(f"{date_column}:T", title=x_title, axis=alt.Axis(format="%b %d", grid=False)),
                    y=alt.Y("_value:Q", title=y_title),
                    color=alt.Color("_series:N", title=None, sort=order,
                                    legend=alt.Legend(orient="bottom")),
                    tooltip=[alt.Tooltip(f"{date_column}:T", title=x_title, format="%Y-%m-%d"),
                             alt.Tooltip("_series:N", title=" "),
                             alt.Tooltip("_value:Q", title=y_title, format=",.1f")])
            .properties(height=height))


def scenario_bar_chart(frame: pd.DataFrame, value: str, *, title: str, ratio: bool,
                       muted: str | None = "Baseline", height: int = 200) -> alt.Chart:
    """One measure per scenario; the reference scenario (Baseline) is drawn in gray."""
    data = frame[["Scenario", value]].copy()
    data["_label"] = data["Scenario"].map(scenario_label)
    data["_is_muted"] = data["Scenario"].eq(muted)
    axis_format = ".0%" if ratio else ",.0f"
    return (alt.Chart(data, title=alt.TitleParams(title, anchor="start", fontSize=13, fontWeight=600))
            .mark_bar(cornerRadiusEnd=3, height=18)
            .encode(y=alt.Y("_label:N", title=None, sort=None),
                    x=alt.X(f"{value}:Q", title=None, axis=alt.Axis(format=axis_format)),
                    color=alt.condition("datum._is_muted", alt.value("#9aa3b2"), alt.value("#2f5bd3")),
                    tooltip=[alt.Tooltip("_label:N", title=" "),
                             alt.Tooltip(f"{value}:Q", title=title, format=".1%" if ratio else ",.1f")])
            .properties(height=height))


def capacity_heatmap(frame: pd.DataFrame, *, labels: dict[str, str], height_per_plant: int = 34) -> alt.Chart:
    """Plant × week grid colored by the engine's Capacity_Utilization; "!" marks bottleneck weeks.

    ``frame`` holds the engine's Scenario × Plant × Week rows. ``labels`` maps the plant, week and
    measure columns to display titles. No value is recalculated here.
    """
    columns = ["Plant_ID", "Order_Date", "Capacity_Utilization", "Bottleneck_Plant_Weeks",
               "Demand_Fulfillment_Rate", "Ending_Backlog"]
    data = frame[columns].copy()
    data["Order_Date"] = pd.to_datetime(data["Order_Date"], errors="coerce")
    data["_week"] = data["Order_Date"].dt.strftime("%m/%d")
    data["_short"] = pd.to_numeric(data["Bottleneck_Plant_Weeks"], errors="coerce").fillna(0).gt(0)
    data["_date"] = data["Order_Date"].dt.strftime("%Y-%m-%d")
    week_order = data.sort_values("Order_Date")["_week"].drop_duplicates().tolist()
    base = alt.Chart(data).encode(
        x=alt.X("_week:O", title=None, sort=week_order, axis=alt.Axis(labelAngle=0, ticks=False, domain=False)),
        y=alt.Y("Plant_ID:N", title=None, sort="ascending", axis=alt.Axis(ticks=False, domain=False)))
    # Clicking a cell selects that plant-week (read by the page through st.altair_chart on_select).
    cell = alt.selection_point(name="cell", fields=["Plant_ID", "_date"], on="click", clear=False)
    cells = base.mark_rect(cornerRadius=3, stroke="#ffffff", strokeWidth=2, cursor="pointer").add_params(cell).encode(
        color=alt.Color("Capacity_Utilization:Q", title=labels["Capacity_Utilization"],
                        scale=alt.Scale(domain=[0, 0.7, 0.9, 1.0],
                                        range=["#eceff4", "#f6dfa0", "#ee9a3a", "#c2362b"], clamp=True,
                                        interpolate="rgb"),
                        legend=alt.Legend(orient="bottom", format=".0%", gradientLength=220)),
        tooltip=[alt.Tooltip("Plant_ID:N", title=labels["Plant_ID"]),
                 alt.Tooltip("Order_Date:T", title=labels["Order_Date"], format="%Y-%m-%d"),
                 alt.Tooltip("Capacity_Utilization:Q", title=labels["Capacity_Utilization"], format=".1%"),
                 alt.Tooltip("Demand_Fulfillment_Rate:Q", title=labels["Demand_Fulfillment_Rate"], format=".1%"),
                 alt.Tooltip("Ending_Backlog:Q", title=labels["Ending_Backlog"], format=",.1f")])
    marks = base.transform_filter("datum._short").mark_text(fontWeight="bold", fontSize=13, color="#ffffff").encode(
        text=alt.value("!"))
    # A fixed step per plant row: a numeric height collapses discrete rows in Streamlit's renderer.
    return alt.layer(cells, marks).properties(height=alt.Step(height_per_plant))



def plant_utilization_chart(frame: pd.DataFrame, *, labels: dict[str, str], height: int = 220) -> alt.Chart:
    """One bar per week of the engine's Capacity_Utilization for one plant; short weeks in red.

    ``frame`` holds Order_Date, Capacity_Utilization and a boolean ``_short`` (Unmet_Workload > 0 in
    the engine's capacity pool). ``labels`` maps Order_Date, Capacity_Utilization, short and ok to
    display titles. A dashed line marks 100 %. A week with no available capacity has no utilization
    (0/0 stays N/A); it is drawn as a red triangle on the axis so a full outage is not an empty gap.
    No value is recalculated here.
    """
    data = frame[["Order_Date", "Capacity_Utilization", "_short"]].copy()
    data["Order_Date"] = pd.to_datetime(data["Order_Date"], errors="coerce")
    data["_status"] = data["_short"].map({True: labels["short"], False: labels["ok"]})
    data["_no_capacity"] = data["Capacity_Utilization"].isna()
    data["_axis"] = 0.0
    data = data.sort_values("Order_Date", kind="mergesort")
    data["_week"] = data["Order_Date"].dt.strftime("%m/%d")   # one wide band per week
    week = alt.X("_week:O", title=None, sort=data["_week"].tolist(), axis=alt.Axis(labelAngle=0, ticks=False))
    bars = alt.Chart(data).mark_bar(cornerRadiusEnd=2, width=alt.RelativeBandSize(0.7)).encode(
        x=week,
        y=alt.Y("Capacity_Utilization:Q", title=labels["Capacity_Utilization"], axis=alt.Axis(format=".0%")),
        color=alt.Color("_status:N", title=None,
                        scale=alt.Scale(domain=[labels["short"], labels["ok"]], range=["#c2362b", "#9aa3b2"]),
                        legend=alt.Legend(orient="bottom")),
        tooltip=[alt.Tooltip("Order_Date:T", title=labels["Order_Date"], format="%Y-%m-%d"),
                 alt.Tooltip("Capacity_Utilization:Q", title=labels["Capacity_Utilization"], format=".1%"),
                 alt.Tooltip("_status:N", title=" ")])
    line = alt.Chart(pd.DataFrame({"y": [1.0]})).mark_rule(strokeDash=[4, 3], color="#5b6475").encode(y="y:Q")
    outage = alt.Chart(data).transform_filter("datum._no_capacity").mark_point(
        shape="triangle-up", filled=True, size=90, color="#c2362b").encode(
        x=week, y="_axis:Q",
        tooltip=[alt.Tooltip("Order_Date:T", title=labels["Order_Date"], format="%Y-%m-%d"),
                 alt.Tooltip("_status:N", title=" ")])
    return alt.layer(bars, line, outage).properties(height=height)
