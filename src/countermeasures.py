"""Countermeasure levers for one extra scenario (Planner/Buyer SCOPE WP-2, Owner-approved 2026-12-14).

A scenario definition may carry an optional ``Countermeasures`` mapping. It changes planning
inputs only for that scenario; allocation, priority order and every other rule are unchanged.

    {"Base_Scenario": "Combined_Stress",
     "Extra_Line_Hours":     [{"Line_ID": "P1-FW1", "Week": "2017-01-08", "Hours": 16}],
     "Extra_Plant_Capacity": [{"Plant_ID": "P1", "Week": "2017-01-08", "Capacity": 100}],
     "PO_Arrival_Changes":   [{"PO_ID": "PO-0002", "New_Week": "2017-01-29"}],
     "Priority_Changes":     [{"Product_ID": "1003", "Planning_Priority": 3}]}

Limits (SCOPE D1-D3):
- extra line hours: positive; the line's hours in that week may not exceed 168 (D2);
- extra plant capacity (single-pool runs): positive, at most 100% of that week's capacity (D2b);
- PO arrival change: earlier than the original arrival, not before planning week 1;
  quantity is unchanged; assumed agreed with the supplier, no feasibility check (D3);
- priority change: 1, 2 or 3 (D1c).

No file I/O. Parsing checks the shape; the engines check the values against the run's data.
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

import pandas as pd

MAX_WEEK_HOURS = 168.0
FIELD = "Countermeasures"
_KNOWN = {"Base_Scenario", "Extra_Line_Hours", "Extra_Plant_Capacity", "PO_Arrival_Changes", "Priority_Changes"}


class CountermeasureError(ValueError):
    """A countermeasure lever is malformed or outside its approved limit."""


@dataclass(frozen=True)
class Countermeasures:
    """Validated levers of one countermeasure scenario, keyed in engine identifiers."""

    base: str
    line_hours: dict[tuple[str, pd.Timestamp], float] = field(default_factory=dict)
    plant_capacity: dict[tuple[str, pd.Timestamp], float] = field(default_factory=dict)
    po_arrivals: dict[str, pd.Timestamp] = field(default_factory=dict)
    priorities: dict[str, int] = field(default_factory=dict)

    @property
    def is_empty(self) -> bool:
        return not (self.line_hours or self.plant_capacity or self.po_arrivals or self.priorities)


def _week(value: object, name: str) -> pd.Timestamp:
    week = pd.to_datetime(value, errors="coerce")
    if pd.isna(week) or week != week.normalize() or week.dayofweek != 6:
        raise CountermeasureError(f"{name}: a Sunday week-ending date is required, got {value!r}")
    return pd.Timestamp(week)


def _positive(value: object, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
        raise CountermeasureError(f"{name}: a positive number is required, got {value!r}")
    return float(value)


def _text(value: object, name: str) -> str:
    if not isinstance(value, (str, int)) or isinstance(value, bool) or not str(value).strip():
        raise CountermeasureError(f"{name}: an identifier is required")
    return str(value).strip()


def _rows(spec: Mapping, key: str, columns: Sequence[str]) -> list[Mapping]:
    rows = spec.get(key, [])
    if not isinstance(rows, list) or not all(isinstance(row, Mapping) and set(columns) <= set(row) for row in rows):
        raise CountermeasureError(f"{key}: a list of records with {list(columns)} is required")
    return rows


def parse_countermeasures(definition: Mapping) -> Countermeasures | None:
    """Return the levers of a scenario definition, or None when it has none."""
    spec = definition.get(FIELD)
    if spec is None:
        return None
    if not isinstance(spec, Mapping) or set(spec) - _KNOWN or "Base_Scenario" not in spec:
        raise CountermeasureError(f"{FIELD}: Base_Scenario and only {sorted(_KNOWN - {'Base_Scenario'})} are allowed")
    base = _text(spec["Base_Scenario"], "Base_Scenario")
    line_hours: dict[tuple[str, pd.Timestamp], float] = {}
    for row in _rows(spec, "Extra_Line_Hours", ["Line_ID", "Week", "Hours"]):
        key = (_text(row["Line_ID"], "Line_ID"), _week(row["Week"], "Extra_Line_Hours.Week"))
        if key in line_hours:
            raise CountermeasureError(f"Extra_Line_Hours: duplicate line-week {key[0]} {key[1].date()}")
        line_hours[key] = _positive(row["Hours"], "Extra_Line_Hours.Hours")
    plant_capacity: dict[tuple[str, pd.Timestamp], float] = {}
    for row in _rows(spec, "Extra_Plant_Capacity", ["Plant_ID", "Week", "Capacity"]):
        key = (_text(row["Plant_ID"], "Plant_ID"), _week(row["Week"], "Extra_Plant_Capacity.Week"))
        if key in plant_capacity:
            raise CountermeasureError(f"Extra_Plant_Capacity: duplicate plant-week {key[0]} {key[1].date()}")
        plant_capacity[key] = _positive(row["Capacity"], "Extra_Plant_Capacity.Capacity")
    po_arrivals: dict[str, pd.Timestamp] = {}
    for row in _rows(spec, "PO_Arrival_Changes", ["PO_ID", "New_Week"]):
        po = _text(row["PO_ID"], "PO_ID")
        if po in po_arrivals:
            raise CountermeasureError(f"PO_Arrival_Changes: duplicate purchase order {po}")
        po_arrivals[po] = _week(row["New_Week"], "PO_Arrival_Changes.New_Week")
    priorities: dict[str, int] = {}
    for row in _rows(spec, "Priority_Changes", ["Product_ID", "Planning_Priority"]):
        product = _text(row["Product_ID"], "Product_ID")
        value = row["Planning_Priority"]
        if product in priorities:
            raise CountermeasureError(f"Priority_Changes: duplicate product {product}")
        if isinstance(value, bool) or value not in (1, 2, 3):
            raise CountermeasureError(f"Priority_Changes: priority must be 1, 2 or 3, got {value!r}")
        priorities[product] = int(value)
    result = Countermeasures(base, line_hours, plant_capacity, po_arrivals, priorities)
    if result.is_empty:
        raise CountermeasureError(f"{FIELD}: at least one lever is required")
    return result


def countermeasures_by_scenario(definitions: Sequence[Mapping]) -> dict[str, Countermeasures]:
    """Levers per scenario name; the base must be another scenario without levers."""
    names = {str(definition.get("Scenario")) for definition in definitions}
    found = {str(d["Scenario"]): cm for d in definitions if (cm := parse_countermeasures(d)) is not None}
    for name, cm in found.items():
        if name == "Baseline":
            raise CountermeasureError("Baseline cannot carry countermeasures")
        if cm.base == name or cm.base not in names or cm.base in found:
            raise CountermeasureError(f"{name}: Base_Scenario must name another scenario without countermeasures")
    return found


def apply_po_arrivals(open_pos: pd.DataFrame | None, cm: Countermeasures | None, weeks: pd.DatetimeIndex) -> pd.DataFrame | None:
    """Open purchase orders with pulled-in arrival weeks (Order_Date = arrival week)."""
    if open_pos is None or cm is None or not cm.po_arrivals:
        if cm is not None and cm.po_arrivals and open_pos is None:
            raise CountermeasureError("PO_Arrival_Changes need open purchase orders in the input")
        return open_pos
    result = open_pos.copy(deep=True)
    ids = result.PO_ID.astype(str)
    for po, week in cm.po_arrivals.items():
        mask = ids.eq(po)
        if not mask.any():
            raise CountermeasureError(f"PO_Arrival_Changes: purchase order {po} is not an open purchase order of this plan")
        if mask.sum() != 1:
            raise CountermeasureError(f"PO_Arrival_Changes: purchase order {po} is not unique")
        original = pd.Timestamp(result.loc[mask, "Order_Date"].iloc[0])
        if week not in weeks:
            raise CountermeasureError(f"PO_Arrival_Changes: {po} new week {week.date()} is outside the planning horizon")
        if week >= original:
            raise CountermeasureError(f"PO_Arrival_Changes: {po} can only arrive earlier than {original.date()}")
        result.loc[mask, "Order_Date"] = week
    return result


def line_hours_with_extra(base_hours: float, extra: float, line: str, week: pd.Timestamp) -> float:
    """Scenario line hours plus extra hours, refused above 168 hours in a week (D2)."""
    total = base_hours + extra
    if extra > 0 and total > MAX_WEEK_HOURS + 1e-9:
        raise CountermeasureError(
            f"Extra_Line_Hours: {line} {week.date()} would have {total:g} hours; a week has at most "
            f"{MAX_WEEK_HOURS:g} (at most {max(MAX_WEEK_HOURS - base_hours, 0.0):g} extra hours)")
    return total
