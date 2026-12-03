"""Application shell for the Graphite UI (UI/UX redesign U1, Owner-approved 2026-12-03).

Presentation only: top navigation, a small scoped style layer and display
formatting. No Planning, KPI or Copilot logic lives here, and canonical data
frames are never modified (formatting works on display copies).
"""
from __future__ import annotations

import math

import pandas as pd
import streamlit as st

from dashboard.i18n import current_locale, t

# Stable page identifiers (tests and session state use these, never labels).
PAGES = ("overview", "scenarios", "risks", "copilot", "data")
PAGE_ICONS = {
    "overview": ":material/space_dashboard:",
    "scenarios": ":material/compare_arrows:",
    "risks": ":material/report:",
    "copilot": ":material/forum:",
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
.ui-brand {display: flex; align-items: center; gap: 10px; font-weight: 650; font-size: 1rem;
  white-space: nowrap; padding-top: 6px;}
.ui-brand-mark {width: 22px; height: 22px; border-radius: 6px; background: var(--primary-color, #2f5bd3);
  display: inline-block; flex: none;}
.ui-page-title {margin: 0.25rem 0 0.1rem 0;}
hr.ui-rule {margin: 0.4rem 0 1rem 0; border: 0; border-top: 1px solid rgba(128, 128, 128, 0.22);}
</style>
"""


def inject_style() -> None:
    """Add the scoped style layer once per run."""
    st.markdown(_CSS, unsafe_allow_html=True)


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


def rule() -> None:
    st.markdown('<hr class="ui-rule">', unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Display formatting (copies only; canonical values unchanged)
# ---------------------------------------------------------------------------
def scenario_label(scenario: object) -> str:
    """Readable scenario name: canonical identifier with spaces."""
    return str(scenario).replace("_", " ")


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


def _finite(value: object) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def is_date_column(name: str) -> bool:
    return name.endswith("Date") or name in {"Week", "Order_Week"}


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
