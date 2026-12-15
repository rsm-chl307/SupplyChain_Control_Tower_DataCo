"""JSON helpers for view models: NaN → null, dates → YYYY-MM-DD. Values are never recalculated."""
from __future__ import annotations

import math
from typing import Any, Iterable

import numpy as np
import pandas as pd

STRESS_ORDER = ("Baseline", "Demand_Surge", "Capacity_Disruption", "Combined_Stress")


def scalar(value: Any) -> Any:
    """Convert one pandas/numpy value to a JSON-safe Python value."""
    if value is None:
        return None
    if isinstance(value, (pd.Timestamp, np.datetime64)):
        stamp = pd.Timestamp(value)
        return None if pd.isna(stamp) else stamp.strftime("%Y-%m-%d")
    if isinstance(value, (np.bool_, bool)):
        return bool(value)
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        number = float(value)
        return number if math.isfinite(number) else None
    if value is pd.NaT:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    return value


def records(frame: pd.DataFrame, columns: Iterable[str] | None = None) -> list[dict[str, Any]]:
    """Rows of ``frame`` (optionally only ``columns`` that exist) as JSON-safe dicts."""
    if columns is not None:
        frame = frame[[c for c in columns if c in frame.columns]]
    return [{k: scalar(v) for k, v in row.items()} for row in frame.to_dict(orient="records")]


def scenario_kpis(performance: pd.DataFrame) -> pd.DataFrame:
    """Scenario-level KPI rows (copied from dashboard.scenario_planning_app.scenario_kpis)."""
    return performance.loc[performance["Aggregation_Level"].eq("Scenario")] \
        .sort_values("Scenario", kind="mergesort").reset_index(drop=True)


def stress_order(scenarios: Iterable[str]) -> list[str]:
    """Standard stress scenarios first, then any other scenario in its given order."""
    names = list(scenarios)
    return [s for s in STRESS_ORDER if s in names] + [s for s in names if s not in STRESS_ORDER]
