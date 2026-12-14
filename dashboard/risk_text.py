"""Display translation of the engine's risk explanation text (Owner request, 2026-12-04).

``src.planning_risk`` writes Risk_Reason and Risk_Signals as English sentences. Those values
are data: exports, the AI brief and tests keep the original text. This module only rewrites
them for display, phrase by phrase, using templates from the locale files. Unknown phrases
are left unchanged.
"""
from __future__ import annotations

import re

from dashboard.i18n import current_locale, t

_NUMBER = r"([-+]?\d+(?:\.\d+)?(?:e[-+]?\d+)?%?)"
# (pattern, locale key, placeholder names). Longer phrases that contain "; " come first.
_PHRASES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (r"internal production covered less than the calculated requirement; inventory/receipts may have covered demand",
     "risk.text.coverage_short", ()),
    (rf"Priority: (\S+); allocation order: (\S+)", "risk.text.priority", ("priority", "order")),
    (rf"{_NUMBER} units were not fulfilled in their demand week", "risk.text.unfulfilled", ("n",)),
    (rf"{_NUMBER} units of backlog remain at horizon end", "risk.text.ending_backlog", ("n",)),
    (rf"{_NUMBER} units are lost sales", "risk.text.lost_sales", ("n",)),
    (rf"horizon demand fulfillment is {_NUMBER}", "risk.text.fulfillment", ("rate",)),
    (rf"{_NUMBER} (\S+) of production requirement was unmet", "risk.text.unmet_workload", ("n", "unit")),
    (r"no inventory remains at horizon end", "risk.text.no_ending_inventory", ()),
    (rf"ending inventory of {_NUMBER} units is at or below the watch level", "risk.text.low_ending_inventory", ("n",)),
    (r"No modeled service, backlog, loss, or production-coverage risk signal", "risk.text.none", ()),
    (r"Plant-week capacity pool is unavailable", "risk.text.pool_unavailable", ()),
    (r"Plant-week capacity pool had unmet workload", "risk.text.pool_unmet", ()),
    (r"Scenario capacity is below the run baseline", "risk.text.capacity_below", ()),
    (r"Scenario demand exceeds baseline demand", "risk.text.demand_above", ()),
    (r"Backlog was already open at the start of this week", "risk.text.opening_backlog", ()),
    (r"No inventory was available at the start of this week", "risk.text.no_opening_inventory", ()),
    (rf"Workload factor: {_NUMBER} workload units per product unit", "risk.text.workload_factor", ("n",)),
)


def _short_number(text: str) -> str:
    """Display rounding to one decimal (e.g. 169.083 -> 169.1); percentages are kept as written."""
    if text.endswith("%"):
        return text
    try:
        number = float(text)
    except ValueError:
        return text
    if 0 < abs(number) < 0.1:
        return f"{number:.2g}"  # small rates such as hours per unit (line model) must not show as 0
    return f"{number:,.0f}" if abs(number - round(number)) < 0.05 else f"{number:,.1f}"


def unit_text(unit: str, locale: str | None = None) -> str:
    """Readable capacity unit: HOURS (line model) and EqWU (equivalent capacity units) in plain words."""
    if unit == "HOURS":
        return t("ent.unit.hours", locale=locale)
    if unit == "EqWU":
        return t("ent.unit.capacity_units", locale=locale)
    return unit


def translate(value: object, locale: str | None = None) -> object:
    """Return the engine explanation in the interface language (English stays unchanged)."""
    locale = locale or current_locale()
    if not isinstance(value, str):
        return value
    # English is rewritten too (planner/buyer SCOPE WP-10): the engine's "workload" wording is
    # shown with the plain capacity terms in both languages; the stored text is unchanged.
    text = value
    for pattern, key, names in _PHRASES:
        text = re.sub(pattern, lambda match, key=key, names=names: t(key, locale=locale, **{
            name: _short_number(group) if name == "n" else unit_text(group, locale) if name == "unit" else group
            for name, group in zip(names, match.groups())}), text)
    return text.replace("; ", "；") if locale == "zh-TW" else text
