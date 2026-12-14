"""Small shared input checks for the sequential planning path (no file I/O)."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

WORKLOAD_ALLOCATION_POLICY = "PRIORITY_NET_UNITS_BACKLOG_FIRST_WITHIN_PRODUCT"
ITEM_KEY = ["Plant_ID", "Product Card Id"]
# Shortage policies. PARTIAL_LOST_SALES (Owner decision 2026-12-14, Q7) loses a
# user-set percentage of all still-unfilled quantity at the end of each week.
SHORTAGE_POLICIES = frozenset({"CARRY_FORWARD", "LOST_SALES", "PARTIAL_LOST_SALES"})
WEEK_KEY = ITEM_KEY + ["Order_Date"]


def require_frame(frame: pd.DataFrame, columns: list[str], key: list[str], name: str) -> None:
    """Reject incomplete schemas, null keys and duplicate business records."""
    missing = set(columns) - set(frame.columns)
    if missing:
        raise ValueError(f"{name}: missing columns {sorted(missing)}")
    if frame[key].isna().any().any() or frame.duplicated(key).any():
        raise ValueError(f"{name}: null or duplicate business key {key}")
    for column in key:
        if frame[column].dtype == object and frame[column].astype(str).str.strip().eq("").any():
            raise ValueError(f"{name}: empty key {column}")


def numeric(frame: pd.DataFrame, columns: list[str], *, positive: bool = False) -> None:
    """Require actual finite numeric values; never repair ambiguous input."""
    if frame.empty:
        return
    for column in columns:
        if not pd.api.types.is_numeric_dtype(frame[column]) or pd.api.types.is_bool_dtype(frame[column]):
            raise ValueError(f"{column}: numeric dtype required")
        values = frame[column].to_numpy(dtype=float)
        if not np.isfinite(values).all() or ((values <= 0) if positive else (values < 0)).any():
            raise ValueError(f"{column}: finite {'positive' if positive else 'nonnegative'} values required")


def weekly_dates(frame: pd.DataFrame) -> pd.DataFrame:
    """Return a copy with normalized Sunday-ending planning dates."""
    result = frame.copy(deep=True)
    dates = pd.to_datetime(result["Order_Date"], errors="coerce")
    if dates.isna().any() or not dates.eq(dates.dt.normalize()).all() or dates.dt.dayofweek.ne(6).any():
        raise ValueError("Order_Date must contain valid normalized Sunday week-ending dates")
    result["Order_Date"] = dates
    return result


def horizon(start: object, end: object) -> pd.DatetimeIndex:
    """Require explicit Sunday bounds and create only the requested week axis."""
    bounds = weekly_dates(pd.DataFrame({"Order_Date": [start, end]}))["Order_Date"]
    if bounds.iloc[0] > bounds.iloc[1]:
        raise ValueError("planning horizon is reversed")
    return pd.date_range(bounds.iloc[0], bounds.iloc[1], freq="W-SUN")


def resolve_shortage_policy(definition: dict) -> tuple[str, float]:
    """Return (Backlog_Policy, Lost_Sales_Pct) for one scenario definition.

    Lost_Sales_Pct (0-100) is the primary setting; Backlog_Policy is the label
    derived from it (0 -> CARRY_FORWARD, 100 -> LOST_SALES, otherwise
    PARTIAL_LOST_SALES). Older definitions may give only CARRY_FORWARD or
    LOST_SALES. When both are given they must agree.
    """
    import math

    policy = definition.get("Backlog_Policy")
    pct = definition.get("Lost_Sales_Pct")
    if pct is None:
        if policy not in {"CARRY_FORWARD", "LOST_SALES"}:
            raise ValueError("scenario requires Lost_Sales_Pct or an explicit CARRY_FORWARD/LOST_SALES policy")
        return policy, 0.0 if policy == "CARRY_FORWARD" else 100.0
    if isinstance(pct, bool) or not isinstance(pct, (int, float)) or not math.isfinite(pct) or not 0 <= pct <= 100:
        raise ValueError("Lost_Sales_Pct must be a number from 0 to 100")
    derived = "CARRY_FORWARD" if pct == 0 else "LOST_SALES" if pct == 100 else "PARTIAL_LOST_SALES"
    if policy is not None and policy != derived:
        raise ValueError(f"Backlog_Policy {policy} conflicts with Lost_Sales_Pct {pct}")
    return derived, float(pct)


@dataclass
class CanonicalPlanningInputs:
    """Source-independent bundle consumed by the existing planning pipeline.

    Product Card Id is a retained internal compatibility label; adapters accept
    generic string Product_IDs, including SKUs and leading zeros.
    """
    ledger: pd.DataFrame
    weekly: pd.DataFrame
    coverage: pd.DataFrame
    demand: pd.DataFrame
    initial: pd.DataFrame
    receipts: pd.DataFrame
    factors: pd.DataFrame
    capacity: pd.DataFrame
    capacity_calendar: pd.DataFrame
    data_mode: str
    report: dict = field(default_factory=dict)
    scope: dict = field(default_factory=dict)
    # Optional production-line/material layer (SCOPE WP-C/WP-D); None = legacy single pool.
    line_material: object | None = None
