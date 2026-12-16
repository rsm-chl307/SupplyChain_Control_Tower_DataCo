"""Countermeasure simulation for the web app (planner/buyer SCOPE WP-2, decisions D1–D6).

Copied from ``dashboard/countermeasure_views.py`` (option A; checked by ``api/tests/test_w2_parity.py``).
One active set per session lives in ``session.data['cm_set']``. Running it republishes the session's plan
with a fifth scenario "<Base>_Countermeasures" built by the engine (``src/countermeasures.py``), which
applies and re-checks every lever; this module only collects levers, pre-checks the approved limits for
a clear message, and compares results. Nothing here changes a planning rule.
"""
from __future__ import annotations

import copy
from typing import Any

import pandas as pd

from api.plan import LoadedPlan
from api.views.common import stress_order
from api.views.overview import LINE_CAUSES, POOL_CAUSES, _short_rows

SUFFIX = "_Countermeasures"
STATE = "cm_set"
KINDS = ("Extra_Line_Hours", "Extra_Plant_Capacity", "PO_Arrival_Changes", "Priority_Changes")
MAX_WEEK_HOURS = 168.0
_IDENTITY = {"Extra_Line_Hours": ("Line_ID", "Week"), "Extra_Plant_Capacity": ("Plant_ID", "Week"),
             "PO_Arrival_Changes": ("PO_ID",), "Priority_Changes": ("Product_ID",)}


class CountermeasureError(ValueError):
    """A lever was refused; ``code`` and ``params`` word the message (cm.err.* keys)."""

    def __init__(self, code: str, **params: Any):
        super().__init__(code)
        self.code = code
        self.params = params


# ---------------------------------------------------------------- names and set

def name_for(base: str) -> str:
    return f"{base}{SUFFIX}"


def base_of(scenario: object) -> str | None:
    text = str(scenario)
    return text[: -len(SUFFIX)] if text.endswith(SUFFIX) and len(text) > len(SUFFIX) else None


def current_set(state: dict) -> dict | None:
    value = state.get(STATE)
    return value if isinstance(value, dict) and value.get("base") else None


def ensure_set(state: dict, base: str) -> dict:
    cm = current_set(state)
    if cm is None:
        cm = {"base": base, "levers": {kind: [] for kind in KINDS}}
        state[STATE] = cm
    return cm


def reset(state: dict) -> None:
    state.pop(STATE, None)


def _identity(kind: str, record: dict) -> tuple:
    return tuple(record[field] for field in _IDENTITY[kind])


def add_lever(state: dict, base: str, kind: str, record: dict) -> dict:
    """Add or replace one lever; a later entry for the same line-week, plant-week, PO or product wins."""
    cm = ensure_set(state, base)
    levers = cm["levers"].setdefault(kind, [])
    levers[:] = [row for row in levers if _identity(kind, row) != _identity(kind, record)] + [dict(record)]
    return cm


def remove_lever(state: dict, kind: str, index: int) -> None:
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
        raise CountermeasureError("base_missing", base=cm["base"])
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

def _cause_split(allocation: pd.DataFrame, pools: pd.DataFrame, scenario: str) -> tuple[pd.DataFrame, float]:
    """Production shortfall per cause (action_views.cause_breakdown's split and total)."""
    rows = _short_rows(allocation, pools, scenario)
    causes = LINE_CAUSES if "Binding_Constraint" in allocation.columns else POOL_CAUSES
    totals = rows.groupby("Cause").Unmet_Production_Qty.sum() if not rows.empty else pd.Series(dtype=float)
    split = pd.DataFrame({"Cause": list(causes), "Unmet_Production_Qty": [float(totals.get(c, 0.0)) for c in causes]})
    return split, float(split.Unmet_Production_Qty.sum())


def comparison(outputs: dict, extra: dict | None, base: str) -> pd.DataFrame | None:
    """Without vs with countermeasures: DFR, units not produced, ending backlog, lost sales, material availability."""
    target = name_for(base)
    performance = outputs["performance"]
    summary = performance[performance.Aggregation_Level.eq("Scenario")].set_index("Scenario")
    if target not in summary.index or base not in summary.index:
        return None
    extra = extra or {}
    allocation, pools = outputs["allocation"], outputs["pools"]
    split = {name: _cause_split(allocation, pools, name) for name in (base, target)}
    rows = [("Demand_Fulfillment_Rate", float(summary.at[base, "Demand_Fulfillment_Rate"]),
             float(summary.at[target, "Demand_Fulfillment_Rate"]), "rate"),
            ("Units_Not_Produced", split[base][1], split[target][1], "qty"),
            ("Ending_Backlog", float(summary.at[base, "Ending_Backlog"]), float(summary.at[target, "Ending_Backlog"]), "qty"),
            ("Lost_Sales_Qty", float(summary.at[base, "Lost_Sales_Qty"]), float(summary.at[target, "Lost_Sales_Qty"]), "qty")]
    kpis = extra.get("line_material_kpis")
    if kpis is not None and not kpis.empty:
        scenario_rows = kpis[kpis.Aggregation_Level.eq("Scenario")].set_index("Scenario")
        if {base, target} <= set(scenario_rows.index) and scenario_rows.Material_Availability_Rate.notna().any():
            rows.append(("Material_Availability_Rate", float(scenario_rows.at[base, "Material_Availability_Rate"]),
                         float(scenario_rows.at[target, "Material_Availability_Rate"]), "rate"))
    after = dict(zip(split[target][0].Cause, split[target][0].Unmet_Production_Qty))
    for cause, value in zip(split[base][0].Cause, split[base][0].Unmet_Production_Qty):
        rows.append((f"cause:{cause}", float(value), float(after.get(cause, 0.0)), "qty"))
    return pd.DataFrame([{"Metric": metric, "Without": without, "With": with_, "Change": with_ - without, "Kind": kind}
                         for metric, without, with_, kind in rows])


# ---------------------------------------------------------------- panel view model

def _day(value) -> str:
    return pd.Timestamp(value).strftime("%Y-%m-%d")


def _weeks(plan: LoadedPlan, base: str) -> list[pd.Timestamp]:
    allocation = plan.outputs["allocation"]
    return sorted(pd.to_datetime(allocation[allocation.Scenario.eq(base)].Order_Date).unique())


def _names(plan: LoadedPlan) -> dict[str, str]:
    extra = plan.extra or {}
    names: dict[str, str] = {}
    master = extra.get("line_master")
    if master is not None and not master.empty:
        names.update({str(r.Line_ID): f"{r.Line_Name} ({r.Line_ID})" if "Line_Name" in master and pd.notna(r.Line_Name)
                      else str(r.Line_ID) for r in master.itertuples(index=False)})
    allocation = plan.outputs["allocation"]
    if "Product Name" in allocation:
        names.update({str(p): f"{n} ({p})" for p, n in zip(allocation["Product Card Id"], allocation["Product Name"])})
    return names


def standard_scenarios(plan: LoadedPlan) -> list[str]:
    scenarios = plan.outputs["performance"]
    scenarios = scenarios[scenarios.Aggregation_Level.eq("Scenario")].Scenario.astype(str).tolist()
    return [s for s in stress_order(scenarios) if base_of(s) is None]


def _open_pos(plan: LoadedPlan) -> pd.DataFrame:
    from api.views.materials import open_purchase_orders   # materials imports this module
    materials = (plan.extra or {}).get("material_results")
    if materials is None or materials.empty:
        return pd.DataFrame(columns=["PO_ID", "Plant_ID", "Material_ID", "Arrival_Week", "PO_Qty"])
    pos = open_purchase_orders(materials, plan.source)
    return pos[pos.PO_ID.ne("—")]


def panel(plan: LoadedPlan, state: dict, base: str | None = None) -> dict[str, Any]:
    """Everything the Scenarios page needs to collect levers for ``base`` and show the result."""
    standard = standard_scenarios(plan)
    cm = current_set(state)
    if cm is not None and cm["base"] in standard:
        base = cm["base"]       # the active set fixes its base (levers may come from the Materials page)
    if base not in standard:
        base = "Combined_Stress" if "Combined_Stress" in standard else standard[0]
    extra = plan.extra or {}
    line_results = extra.get("line_results")
    line_model = line_results is not None and not line_results.empty
    names = _names(plan)
    weeks = _weeks(plan, base)
    allocation = plan.outputs["allocation"]
    products = allocation[allocation.Scenario.eq(base)][["Product Card Id", "Planning_Priority"]].drop_duplicates("Product Card Id")
    from api.views.thisweek import material_names
    material = material_names(extra)
    pos = _open_pos(plan)
    result = comparison(plan.outputs, extra, base)
    return {
        "available": plan.source is not None, "base": base, "bases": standard, "locked": lever_count(cm) > 0,
        "line_model": line_model, "weeks": [_day(w) for w in weeks], "max_week_hours": MAX_WEEK_HOURS,
        "lines": [{"id": line, "name": names.get(line, line)} for line in
                  (sorted(line_results.Line_ID.astype(str).unique()) if line_model else [])],
        "plants": sorted(plan.outputs["pools"].Plant_ID.astype(str).unique()),
        "pos": [{"po": str(r.PO_ID), "material": material.get(str(r.Material_ID), str(r.Material_ID)), "plant": str(r.Plant_ID),
                 "week": _day(r.Arrival_Week), "qty": float(r.PO_Qty),
                 "earlier": [_day(w) for w in weeks if w < pd.Timestamp(r.Arrival_Week)]} for r in pos.itertuples(index=False)],
        "products": [{"id": str(p), "name": names.get(str(p), str(p)), "priority": int(v)}
                     for p, v in sorted(zip(products["Product Card Id"].astype(str), products.Planning_Priority))],
        "set": public_set(cm, names),
        "target": name_for(base),
        "comparison": None if result is None else result.to_dict("records"),
    }


def public_set(cm: dict | None, names: dict[str, str] | None = None) -> dict[str, Any]:
    """The active set with display names for lines and products (lever texts are worded by the client)."""
    names = names or {}
    levers = {kind: [] for kind in KINDS}
    if cm is not None:
        for kind in KINDS:
            for row in cm["levers"].get(kind, []):
                item = dict(row)
                if kind == "Extra_Line_Hours":
                    item["Name"] = names.get(str(row["Line_ID"]), str(row["Line_ID"]))
                elif kind == "Priority_Changes":
                    item["Name"] = names.get(str(row["Product_ID"]), str(row["Product_ID"]))
                levers[kind].append(item)
    return {"base": None if cm is None else cm["base"], "count": lever_count(cm), "levers": levers}


def add(plan: LoadedPlan, state: dict, base: str, kind: str, request: dict) -> dict[str, Any]:
    """Pre-check and add the levers of one request (several weeks for hours or capacity)."""
    if base not in standard_scenarios(plan):
        raise KeyError(base)
    cm = current_set(state)
    if cm is not None and lever_count(cm) > 0 and cm["base"] != base:
        raise CountermeasureError("base_locked", base=cm["base"])
    weeks = {_day(w): w for w in _weeks(plan, base)}
    extra = plan.extra or {}
    if kind in ("Extra_Line_Hours", "Extra_Plant_Capacity"):
        chosen = request.get("weeks") or []
        if not chosen or any(w not in weeks for w in chosen):
            raise CountermeasureError("week_unknown")
        if kind == "Extra_Line_Hours":
            line_results = extra.get("line_results")
            line, hours = str(request.get("line", "")), float(request.get("hours", 0))
            if line_results is None or line not in set(line_results.Line_ID.astype(str)):
                raise CountermeasureError("line_unknown")
            if not 1 <= hours <= MAX_WEEK_HOURS:
                raise CountermeasureError("value_range")
            for week in chosen:
                limit = line_hours_limit(line_results, base, line, weeks[week])
                if hours > limit + 1e-9:
                    raise CountermeasureError("hours", line=_names(plan).get(line, line), week=week, max=f"{limit:g}")
            for week in chosen:
                add_lever(state, base, kind, {"Line_ID": line, "Week": week, "Hours": hours})
        else:
            pools = plan.outputs["pools"]
            plant, capacity = str(request.get("plant", "")), float(request.get("capacity", 0))
            if plant not in set(pools.Plant_ID.astype(str)):
                raise CountermeasureError("plant_unknown")
            if capacity < 0.1:
                raise CountermeasureError("value_range")
            for week in chosen:
                limit = plant_capacity_limit(pools, base, plant, weeks[week])
                if capacity > limit + 1e-9:
                    raise CountermeasureError("capacity", plant=plant, week=week, max=f"{limit:,.1f}")
            for week in chosen:
                add_lever(state, base, kind, {"Plant_ID": plant, "Week": week, "Capacity": capacity})
    elif kind == "PO_Arrival_Changes":
        pos = _open_pos(plan)
        po, new_week = str(request.get("po", "")), str(request.get("week", ""))
        match = pos[pos.PO_ID.astype(str).eq(po)]
        if match.empty:
            raise CountermeasureError("po_unknown")
        if new_week not in weeks or weeks[new_week] >= pd.Timestamp(match.Arrival_Week.iloc[0]):
            raise CountermeasureError("week_unknown")
        add_lever(state, base, kind, {"PO_ID": po, "New_Week": new_week})
    elif kind == "Priority_Changes":
        allocation = plan.outputs["allocation"]
        product, priority = str(request.get("product", "")), request.get("priority")
        if product not in set(allocation["Product Card Id"].astype(str)):
            raise CountermeasureError("product_unknown")
        if priority not in (1, 2, 3):
            raise CountermeasureError("value_range")
        add_lever(state, base, kind, {"Product_ID": product, "Planning_Priority": int(priority)})
    else:
        raise CountermeasureError("kind_unknown")
    return public_set(current_set(state), _names(plan))
