"""Presentation-level risk summaries derived from published sequential outputs."""

from __future__ import annotations

import math
from dataclasses import dataclass, fields

import numpy as np
import pandas as pd


def _require_columns(frame: pd.DataFrame, columns: list[str], label: str) -> None:
    missing = sorted(set(columns) - set(frame.columns))
    if missing:
        raise ValueError(f"{label} is missing required risk fields: {', '.join(missing)}")


def _require_finite_values(frame: pd.DataFrame, columns: list[str], label: str) -> pd.DataFrame:
    """Return a copy with numeric columns parsed, rejecting missing/invalid values."""
    result = frame.copy()
    for column in columns:
        parsed = pd.to_numeric(result[column], errors="coerce")
        invalid = parsed.isna() | ~np.isfinite(parsed)
        if invalid.any():
            raise ValueError(f"{label} contains missing or non-finite values in {column}")
        result[column] = parsed
    return result


_EPS = 1e-9
_RATE_THRESHOLDS = frozenset({"at_risk_fulfillment_below", "watch_coverage_below"})


@dataclass(frozen=True)
class RiskThresholds:
    """User-adjustable product risk criteria (Owner request, 2026-12-04).

    The defaults reproduce the original fixed rules exactly: any unfulfilled demand-week
    quantity, ending backlog, lost sales, or horizon fulfillment below 100% is At Risk;
    otherwise production coverage below 100% or no ending inventory is Watch.
    Rates are fractions (1.0 = 100%); quantities are product units.
    """

    at_risk_fulfillment_below: float = 1.0
    at_risk_unfulfilled_above: float = 0.0
    at_risk_ending_backlog_above: float = 0.0
    at_risk_lost_sales_above: float = 0.0
    watch_coverage_below: float = 1.0
    watch_ending_inventory_at_or_below: float = 0.0

    def __post_init__(self) -> None:
        for item in fields(self):
            value = getattr(self, item.name)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f"risk threshold {item.name} must be a finite number")
            if value < 0 or (item.name in _RATE_THRESHOLDS and value > 1):
                raise ValueError(f"risk threshold {item.name} is out of range")

    @property
    def is_default(self) -> bool:
        return self == RiskThresholds()


DEFAULT_RISK_THRESHOLDS = RiskThresholds()


def product_risk_ranking(allocation: pd.DataFrame,
                         thresholds: RiskThresholds | None = None) -> pd.DataFrame:
    """Rank products by explicit service, backlog, loss, and production signals.

    Flows are summed across weeks. Ending stock/backlog is taken only from each
    Plant × Product's final week, then summed across plants. Rates use the same
    horizon-origin definitions as ``src.kpi_engine``. ``thresholds`` sets the risk
    criteria; ``None`` uses the default (original) rules.
    """
    limits = DEFAULT_RISK_THRESHOLDS if thresholds is None else thresholds
    required = [
        "Scenario", "Plant_ID", "Product Card Id", "Product Name", "Order_Date",
        "Planning_Priority", "Scenario_Qualified_Demand", "Required_Production_Qty",
        "Internal_Production_Qty", "Fulfilled_Current_Qty", "Fulfilled_Horizon_Backlog_Qty",
        "Current_Unfulfilled_Qty", "Ending_Inventory", "Ending_Backlog", "Lost_Sales_Qty",
        "Allocated_Workload", "Unmet_Workload", "Workload_Factor", "Beginning_Inventory",
        "Workload_Unit", "Beginning_Backlog", "Allocation_Order", "Backlog_Policy",
    ]
    _require_columns(allocation, required, "allocation_result")
    if allocation.empty:
        return pd.DataFrame()

    numeric_fields = [
        "Planning_Priority", "Scenario_Qualified_Demand", "Required_Production_Qty",
        "Internal_Production_Qty", "Fulfilled_Current_Qty", "Fulfilled_Horizon_Backlog_Qty",
        "Current_Unfulfilled_Qty", "Ending_Inventory", "Ending_Backlog", "Lost_Sales_Qty",
        "Allocated_Workload", "Unmet_Workload", "Workload_Factor", "Beginning_Inventory",
        "Beginning_Backlog", "Allocation_Order",
    ]
    source = _require_finite_values(allocation, numeric_fields, "allocation_result")
    source["Order_Date"] = pd.to_datetime(source["Order_Date"], errors="coerce")
    if source.Order_Date.isna().any():
        raise ValueError("allocation_result contains invalid Order_Date values")
    group_keys = ["Scenario", "Product Card Id"]
    for column in ["Product Name", "Planning_Priority", "Workload_Factor", "Backlog_Policy"]:
        if source.groupby(group_keys, dropna=False)[column].nunique(dropna=False).gt(1).any():
            raise ValueError(f"allocation_result has inconsistent {column} within a product scenario")

    flows = source.groupby(group_keys, as_index=False, sort=True, dropna=False).agg(
        Product_Name=("Product Name", "first"),
        Planning_Priority=("Planning_Priority", "first"),
        Backlog_Policy=("Backlog_Policy", "first"),
        Qualified_Demand=("Scenario_Qualified_Demand", "sum"),
        Required_Production_Qty=("Required_Production_Qty", "sum"),
        Internal_Production_Qty=("Internal_Production_Qty", "sum"),
        Fulfilled_Current_Qty=("Fulfilled_Current_Qty", "sum"),
        Fulfilled_Horizon_Backlog_Qty=("Fulfilled_Horizon_Backlog_Qty", "sum"),
        Current_Demand_Unfulfilled_Qty=("Current_Unfulfilled_Qty", "sum"),
        Lost_Sales_Qty=("Lost_Sales_Qty", "sum"),
        Allocated_Workload=("Allocated_Workload", "sum"),
        Unmet_Workload=("Unmet_Workload", "sum"),
        Workload_Factor=("Workload_Factor", "first"),
        Workload_Unit=("Workload_Unit", "first"),
        Plants=("Plant_ID", lambda values: ", ".join(sorted(set(values.astype(str))))),
    )

    per_plant_product = source.sort_values("Order_Date").groupby(
        ["Scenario", "Plant_ID", "Product Card Id"], sort=False, dropna=False
    )
    openings = per_plant_product.head(1).groupby(group_keys, as_index=False, sort=True, dropna=False).agg(
        Opening_Inventory_Qty=("Beginning_Inventory", "sum"),
        Opening_Backlog_Qty=("Beginning_Backlog", "sum"),
    )
    endings = per_plant_product.tail(1).groupby(group_keys, as_index=False, sort=True, dropna=False).agg(
        Ending_Inventory=("Ending_Inventory", "sum"),
        Ending_Backlog=("Ending_Backlog", "sum"),
    )
    result = flows.merge(openings, on=group_keys, validate="one_to_one").merge(
        endings, on=group_keys, validate="one_to_one"
    )
    numerator = result.Fulfilled_Current_Qty + result.Fulfilled_Horizon_Backlog_Qty
    result["Demand_Fulfillment_Rate"] = numerator.div(result.Qualified_Demand.where(result.Qualified_Demand.ne(0)))
    result["Production_Coverage_Rate"] = result.Internal_Production_Qty.div(
        result.Required_Production_Qty.where(result.Required_Production_Qty.ne(0))
    )

    at_risk = (
        result.Current_Demand_Unfulfilled_Qty.gt(limits.at_risk_unfulfilled_above + _EPS)
        | result.Ending_Backlog.gt(limits.at_risk_ending_backlog_above + _EPS)
        | result.Lost_Sales_Qty.gt(limits.at_risk_lost_sales_above + _EPS)
        | result.Demand_Fulfillment_Rate.lt(limits.at_risk_fulfillment_below - _EPS)
    )
    watch = ~at_risk & (
        result.Production_Coverage_Rate.lt(limits.watch_coverage_below - _EPS)
        | ((result.Qualified_Demand.gt(0)) & result.Ending_Inventory.le(limits.watch_ending_inventory_at_or_below + _EPS))
    )
    result["Risk_Category"] = np.select([at_risk, watch], ["At Risk", "Watch"], default="Healthy")
    result["Risk_Reason"] = result.apply(_product_risk_reason, axis=1, limits=limits)
    result["_Risk_Order"] = result.Risk_Category.map({"At Risk": 0, "Watch": 1, "Healthy": 2})
    return result.sort_values(
        ["_Risk_Order", "Current_Demand_Unfulfilled_Qty", "Ending_Backlog", "Lost_Sales_Qty",
         "Demand_Fulfillment_Rate", "Planning_Priority", "Product Card Id"],
        ascending=[True, False, False, False, True, False, True], na_position="last", kind="mergesort",
    ).drop(columns="_Risk_Order").reset_index(drop=True)


def _product_risk_reason(row: pd.Series, limits: RiskThresholds = DEFAULT_RISK_THRESHOLDS) -> str:
    reasons: list[str] = []
    if row.Current_Demand_Unfulfilled_Qty > 1e-9:
        reasons.append(f"{row.Current_Demand_Unfulfilled_Qty:g} units were not fulfilled in their demand week")
    if row.Ending_Backlog > 1e-9:
        reasons.append(f"{row.Ending_Backlog:g} units of backlog remain at horizon end")
    if row.Lost_Sales_Qty > 1e-9:
        reasons.append(f"{row.Lost_Sales_Qty:g} units are lost sales")
    if pd.notna(row.Demand_Fulfillment_Rate) and row.Demand_Fulfillment_Rate < 1 - 1e-9:
        reasons.append(f"horizon demand fulfillment is {row.Demand_Fulfillment_Rate:.1%}")
    if row.Unmet_Workload > 1e-9:
        reasons.append(f"{row.Unmet_Workload:g} {row.Workload_Unit} of production requirement was unmet")
    if row.Risk_Category == "Watch" and row.Production_Coverage_Rate < limits.watch_coverage_below - _EPS:
        reasons.append("internal production covered less than the calculated requirement; inventory/receipts may have covered demand")
    if (row.Risk_Category == "Watch" and row.Qualified_Demand > 0
            and row.Ending_Inventory <= limits.watch_ending_inventory_at_or_below + _EPS):
        reasons.append("no inventory remains at horizon end" if limits.watch_ending_inventory_at_or_below <= 0
                       else f"ending inventory of {row.Ending_Inventory:g} units is at or below the watch level")
    return "; ".join(reasons) if reasons else "No modeled service, backlog, loss, or production-coverage risk signal"


def plant_bottleneck_summary(capacity_pools: pd.DataFrame) -> pd.DataFrame:
    """Summarize unique plant-week pools without counting product rows as capacity."""
    required = ["Scenario", "Plant_ID", "Order_Date", "Available_Workload_Capacity",
                "Allocated_Workload", "Remaining_Workload_Capacity", "Unmet_Workload"]
    _require_columns(capacity_pools, required, "capacity_pools")
    if capacity_pools.empty:
        return pd.DataFrame()
    keys = ["Scenario", "Plant_ID", "Order_Date"]
    if capacity_pools.duplicated(keys).any():
        raise ValueError("capacity_pools must contain one row per Scenario × Plant × Week")
    numeric_fields = ["Available_Workload_Capacity", "Allocated_Workload",
                      "Remaining_Workload_Capacity", "Unmet_Workload"]
    source = _require_finite_values(capacity_pools, numeric_fields, "capacity_pools")
    if "Workload_Shortage" not in source:
        source["Workload_Shortage"] = source.Unmet_Workload.gt(1e-9)
    else:
        source["Workload_Shortage"] = source.Workload_Shortage.where(
            source.Workload_Shortage.notna(), source.Unmet_Workload.gt(1e-9)
        )
    source["Workload_Shortage"] = source.Workload_Shortage.astype(bool)
    summary = source.groupby(["Scenario", "Plant_ID"], as_index=False, sort=True).agg(
        Available_Workload_Capacity=("Available_Workload_Capacity", "sum"),
        Allocated_Workload=("Allocated_Workload", "sum"),
        Remaining_Workload_Capacity=("Remaining_Workload_Capacity", "sum"),
        Unmet_Workload=("Unmet_Workload", "sum"),
        Bottleneck_Weeks=("Workload_Shortage", "sum"),
        Plant_Weeks=("Order_Date", "nunique"),
    )
    summary["Capacity_Utilization"] = summary.Allocated_Workload.div(
        summary.Available_Workload_Capacity.where(summary.Available_Workload_Capacity.ne(0))
    )
    return summary.sort_values(
        ["Scenario", "Bottleneck_Weeks", "Unmet_Workload", "Capacity_Utilization", "Plant_ID"],
        ascending=[True, False, False, False, True], na_position="last", kind="mergesort",
    ).reset_index(drop=True)


def plant_week_utilization(capacity_pools: pd.DataFrame) -> pd.DataFrame:
    """Each plant-week pool with its capacity utilization (Copilot Brief, Owner decision 2026-12-10).

    Plant_Week_Capacity_Utilization = Allocated_Workload / Available_Workload_Capacity, the same definition as
    the plant summary's Capacity_Utilization, for one pool; undefined (NaN) when nothing was available.
    Rows keep the input order.
    """
    required = ["Scenario", "Plant_ID", "Order_Date", "Available_Workload_Capacity", "Allocated_Workload",
                "Remaining_Workload_Capacity", "Unmet_Workload"]
    _require_columns(capacity_pools, required, "capacity_pools")
    result = capacity_pools.copy()
    available = result.Available_Workload_Capacity.astype(float)
    result["Plant_Week_Capacity_Utilization"] = result.Allocated_Workload.astype(float).div(available.where(available.ne(0)))
    return result


def plant_week_extremes(capacity_pools: pd.DataFrame) -> pd.DataFrame:
    """Complete week lists per Scenario × Plant (Copilot evaluation V2: S21.1, C13.2 named only some weeks).

    ``Bottleneck_Week_Dates`` are the weeks with a capacity shortage; ``Peak_Utilization`` / ``Lowest_Utilization``
    are the extremes of the weekly utilization and ``..._Week_Dates`` every week that reaches them. Lists are ISO
    dates joined by ", " ("none" when empty). Nothing is planned here; values come from the plant-week pools.
    """
    weeks = plant_week_utilization(capacity_pools)
    weeks["_week"] = pd.to_datetime(weeks.Order_Date).dt.date.astype(str)
    rows = []
    for (scenario, plant), group in weeks.groupby(["Scenario", "Plant_ID"], sort=True):
        group = group.sort_values("_week", kind="mergesort")
        used = group.Plant_Week_Capacity_Utilization

        def dates(mask) -> str:
            return ", ".join(group.loc[mask, "_week"]) or "none"

        high, low = used.max(), used.min()
        rows.append({"Scenario": scenario, "Plant_ID": plant,
                     "Bottleneck_Week_Dates": dates(group.Unmet_Workload.astype(float).gt(_EPS)),
                     "Peak_Utilization": high, "Peak_Utilization_Week_Dates": dates(used.ge(high - _EPS)),
                     "Lowest_Utilization": low, "Lowest_Utilization_Week_Dates": dates(used.le(low + _EPS))})
    return pd.DataFrame(rows)


def plant_capacity_change(capacity_pools: pd.DataFrame) -> pd.DataFrame:
    """Capacity of each plant against its Baseline capacity over the horizon (Copilot check 2026-12-26, S38.1).

    ``Plant_Capacity_Change_Rate`` is -0.2 when a scenario cuts the plant by 20% in every week, 0 when it is unchanged
    and missing when the plant has no Baseline capacity. It names the plant whose cut causes a scenario's shortfall.
    """
    fields = ["Available_Workload_Capacity", "Baseline_Workload_Capacity"]
    _require_columns(capacity_pools, ["Scenario", "Plant_ID", *fields], "capacity_pools")
    total = capacity_pools.astype({f: float for f in fields}).groupby(
        ["Scenario", "Plant_ID"], as_index=False, sort=True)[fields].sum()
    change = total[fields[0]].div(total[fields[1]].where(total[fields[1]].gt(_EPS))).sub(1.0)
    total["Plant_Capacity_Change_Rate"] = change.where(change.abs().gt(_EPS) | change.isna(), 0.0).round(12)
    return total[["Scenario", "Plant_ID", "Plant_Capacity_Change_Rate"]]


def backlog_peak(weekly: pd.DataFrame) -> dict[str, float | str]:
    """The highest weekly total backlog of one scenario and every week that reaches it (C08.2: a wrong week named)."""
    _require_columns(weekly, ["Order_Date", "Ending_Backlog"], "performance")
    backlog = weekly.Ending_Backlog.astype(float)
    if weekly.empty or not backlog.max() > _EPS:
        return {"Peak_Weekly_Backlog": 0.0, "Peak_Backlog_Week_Dates": "none"}
    weeks = pd.to_datetime(weekly.Order_Date).dt.date.astype(str)[backlog.ge(backlog.max() - _EPS)]
    return {"Peak_Weekly_Backlog": float(backlog.max()), "Peak_Backlog_Week_Dates": ", ".join(sorted(weeks))}


def risk_overview(product_risk: pd.DataFrame) -> dict[str, float | int]:
    """Counts and totals over every product of one scenario (Copilot evaluation V2: S04.1, S06.1, C04.1).

    The model skipped a product when it added or counted rows itself; these are computed by code.
    """
    category = product_risk.Risk_Category
    return {"Products_Total": int(len(product_risk)),
            "Products_At_Risk": int(category.eq("At Risk").sum()),
            "Products_Watch": int(category.eq("Watch").sum()),
            "Products_Healthy": int(category.eq("Healthy").sum()),
            "Products_With_Zero_Ending_Inventory": int(product_risk.Ending_Inventory.le(_EPS).sum()),
            "Products_With_Ending_Backlog": int(product_risk.Ending_Backlog.gt(_EPS).sum()),
            "Products_With_In_Week_Shortfall": int(product_risk.Current_Demand_Unfulfilled_Qty.gt(_EPS).sum()),
            "Total_Ending_Inventory": float(product_risk.Ending_Inventory.sum()),
            "Total_Ending_Backlog": float(product_risk.Ending_Backlog.sum())}


def in_week_fill_rate(fulfilled_current: pd.Series, demand: pd.Series) -> pd.Series:
    """In-week fill rate (Owner decision 2026-12-11, option C): demand delivered in the week it arose divided by
    that demand. Later backlog deliveries are excluded, unlike Demand_Fulfillment_Rate. Undefined (NaN) when the
    demand is zero."""
    demand = demand.astype(float)
    return fulfilled_current.astype(float).div(demand.where(demand.ne(0)))


def service_fill_detail(performance: pd.DataFrame) -> pd.DataFrame:
    """Performance rows (scenario or weekly) with their In_Week_Fill_Rate (Copilot Brief). Rows keep the order."""
    _require_columns(performance, ["Scenario_Qualified_Demand", "Fulfilled_Current_Qty"], "performance")
    result = performance.copy()
    result["In_Week_Fill_Rate"] = in_week_fill_rate(result.Fulfilled_Current_Qty, result.Scenario_Qualified_Demand)
    # Demand not delivered in the week it arose (2026-12-11, eval finding RP02.2); equals the sum of the allocation
    # rows' Current_Unfulfilled_Qty for the same rows (checked in tests).
    result["Current_Demand_Unfulfilled_Qty"] = (result.Scenario_Qualified_Demand.astype(float)
                                                - result.Fulfilled_Current_Qty.astype(float))
    return result


def product_week_detail(allocation: pd.DataFrame) -> pd.DataFrame:
    """Each product-week allocation row with the product name (Copilot Brief, Owner decision 2026-12-10).

    The engine's own row values (demand, delivered, short, inventory, backlog, allocated workload and allocation
    order); only ``Product Name`` is also given as ``Product_Name``. Rows keep the input order.
    """
    required = ["Scenario", "Plant_ID", "Product Card Id", "Product Name", "Order_Date", "Scenario_Qualified_Demand",
                "Fulfilled_Current_Qty", "Current_Unfulfilled_Qty", "Ending_Inventory", "Ending_Backlog",
                "Allocated_Workload", "Unmet_Workload", "Allocation_Order", "Internal_Production_Qty"]
    _require_columns(allocation, required, "allocation")
    result = allocation.copy()
    result["Product_Name"] = result["Product Name"]
    result["In_Week_Fill_Rate"] = in_week_fill_rate(result.Fulfilled_Current_Qty, result.Scenario_Qualified_Demand)
    return result


TIMELINE_DATE_FIELDS = ("First_Shortfall_Week", "Last_Shortfall_Week", "First_Zero_Inventory_Week",
                        "Inventory_Recovery_Week")
TIMELINE_COUNT_FIELDS = ("Shortfall_Weeks", "Zero_Inventory_Weeks")


def product_stock_timeline(allocation: pd.DataFrame) -> pd.DataFrame:
    """When each product first ran short or out of stock, and whether it recovered (Owner decision 2026-12-12, C).

    One row per Scenario × Product. A product's week is the sum of its plants' rows for that week (the same
    product-level view as ``product_risk_ranking``). Read from the engine's own row values; nothing is planned.

    * ``First_Shortfall_Week`` / ``Last_Shortfall_Week``: first and last week with demand not delivered in its
      week (``Current_Unfulfilled_Qty`` > 0); ``First_Shortfall_Qty`` is that first week's amount;
      ``Shortfall_Weeks`` counts such weeks.
    * ``First_Zero_Inventory_Week``: first week that ends with no inventory; ``Zero_Inventory_Weeks`` counts such
      weeks; ``Inventory_Recovery_Week`` is the first later week that ends with inventory above zero.

    A date is None when the event never happens. Dates are ISO strings (YYYY-MM-DD).
    """
    required = ["Scenario", "Product Card Id", "Order_Date", "Current_Unfulfilled_Qty", "Ending_Inventory"]
    _require_columns(allocation, required, "allocation_result")
    columns = ["Scenario", "Product Card Id", *TIMELINE_DATE_FIELDS, "First_Shortfall_Qty", *TIMELINE_COUNT_FIELDS]
    if allocation.empty:
        return pd.DataFrame(columns=columns)
    source = _require_finite_values(allocation, ["Current_Unfulfilled_Qty", "Ending_Inventory"], "allocation_result")
    source["Order_Date"] = pd.to_datetime(source["Order_Date"], errors="coerce")
    if source.Order_Date.isna().any():
        raise ValueError("allocation_result contains invalid Order_Date values")
    weekly = (source.groupby(["Scenario", "Product Card Id", "Order_Date"], sort=True, dropna=False)
              [["Current_Unfulfilled_Qty", "Ending_Inventory"]].sum().reset_index())

    def iso(value) -> str | None:
        return None if value is None else pd.Timestamp(value).date().isoformat()

    rows = []
    for (scenario, product), group in weekly.groupby(["Scenario", "Product Card Id"], sort=True, dropna=False):
        group = group.sort_values("Order_Date", kind="mergesort")
        short = group[group.Current_Unfulfilled_Qty.gt(_EPS)]
        zero = group[group.Ending_Inventory.le(_EPS)]
        first_zero = zero.Order_Date.iloc[0] if len(zero) else None
        recovery = None
        if first_zero is not None:
            later = group[group.Order_Date.gt(first_zero) & group.Ending_Inventory.gt(_EPS)]
            recovery = later.Order_Date.iloc[0] if len(later) else None
        rows.append({
            "Scenario": scenario, "Product Card Id": product,
            "First_Shortfall_Week": iso(short.Order_Date.iloc[0]) if len(short) else None,
            "Last_Shortfall_Week": iso(short.Order_Date.iloc[-1]) if len(short) else None,
            "First_Zero_Inventory_Week": iso(first_zero),
            "Inventory_Recovery_Week": iso(recovery),
            "First_Shortfall_Qty": float(short.Current_Unfulfilled_Qty.iloc[0]) if len(short) else 0.0,
            "Shortfall_Weeks": int(len(short)), "Zero_Inventory_Weeks": int(len(zero)),
        })
    return pd.DataFrame(rows, columns=columns)


def product_plant_map(allocation: pd.DataFrame) -> pd.DataFrame:
    """One row per product of a scenario: its plant, name and Planning_Priority (Copilot Brief, 2026-12-10).

    Taken as is from the allocation rows; a product with more than one plant or priority is rejected.
    """
    required = ["Scenario", "Product Card Id", "Product Name", "Plant_ID", "Planning_Priority"]
    _require_columns(allocation, required, "allocation")
    rows = allocation[required].drop_duplicates()
    if rows.duplicated(["Scenario", "Product Card Id"]).any():
        raise ValueError("A product must map to one plant and one priority per scenario")
    rows = rows.rename(columns={"Product Name": "Product_Name"})
    return rows.sort_values(["Scenario", "Plant_ID", "Product Card Id"], kind="mergesort").reset_index(drop=True)


def risk_driver_details(allocation: pd.DataFrame, capacity_pools: pd.DataFrame) -> pd.DataFrame:
    """Join product-week outcomes to shared plant-week context for drill-down."""
    allocation_fields = ["Scenario", "Plant_ID", "Product Card Id", "Order_Date", "Product Name",
                         "Planning_Priority", "Scenario_Qualified_Demand", "Incremental_Demand",
                         "Beginning_Inventory", "Beginning_Backlog", "Workload_Factor", "Allocation_Order",
                         "Workload_Unit",
                         "Required_Production_Qty", "Internal_Production_Qty", "Unmet_Production_Qty",
                         "Allocated_Workload", "Unmet_Workload", "Ending_Backlog", "Lost_Sales_Qty",
                         "Current_Unfulfilled_Qty"]
    pool_fields = ["Scenario", "Plant_ID", "Order_Date", "Baseline_Workload_Capacity",
                   "Available_Workload_Capacity", "Allocated_Workload", "Remaining_Workload_Capacity",
                   "Unmet_Workload"]
    _require_columns(allocation, allocation_fields, "allocation_result")
    _require_columns(capacity_pools, pool_fields, "capacity_pools")
    allocation_numeric = ["Planning_Priority", "Scenario_Qualified_Demand", "Incremental_Demand",
                          "Beginning_Inventory", "Beginning_Backlog", "Workload_Factor",
                          "Allocation_Order", "Required_Production_Qty", "Internal_Production_Qty",
                          "Unmet_Production_Qty", "Allocated_Workload", "Unmet_Workload",
                          "Ending_Backlog", "Lost_Sales_Qty", "Current_Unfulfilled_Qty"]
    allocation = _require_finite_values(allocation, allocation_numeric, "allocation_result")
    pool_numeric = ["Baseline_Workload_Capacity", "Available_Workload_Capacity", "Allocated_Workload",
                    "Remaining_Workload_Capacity", "Unmet_Workload"]
    capacity_pools = _require_finite_values(capacity_pools, pool_numeric, "capacity_pools")
    keys = ["Scenario", "Plant_ID", "Order_Date"]
    if capacity_pools.duplicated(keys).any():
        raise ValueError("capacity_pools must contain one row per Scenario × Plant × Week")
    product = allocation[allocation_fields].rename(columns={
        "Unmet_Workload": "Product_Unmet_Workload",
        "Allocated_Workload": "Product_Allocated_Workload",
    })
    pools = capacity_pools[pool_fields].rename(columns={
        "Allocated_Workload": "Plant_Week_Allocated_Workload",
        "Unmet_Workload": "Plant_Week_Unmet_Workload",
    })
    result = product.merge(pools, on=keys, how="left", validate="many_to_one")
    result["Plant_Week_Capacity_Utilization"] = result.Plant_Week_Allocated_Workload.div(
        result.Available_Workload_Capacity.where(result.Available_Workload_Capacity.ne(0))
    )
    result["Capacity_Reduction_From_Baseline"] = (
        result.Baseline_Workload_Capacity - result.Available_Workload_Capacity
    ).clip(lower=0)
    pool_available = result.Plant_Week_Unmet_Workload.notna()
    result["Capacity_Shortage"] = pd.Series(pd.NA, index=result.index, dtype="boolean")
    result.loc[pool_available, "Capacity_Shortage"] = result.loc[
        pool_available, "Plant_Week_Unmet_Workload"
    ].gt(1e-9)
    result["Risk_Signals"] = result.apply(_risk_signals, axis=1)
    return result.sort_values(
        ["Scenario", "Plant_Week_Unmet_Workload", "Product_Unmet_Workload", "Incremental_Demand",
         "Order_Date", "Allocation_Order"],
        ascending=[True, False, False, False, True, True], na_position="last", kind="mergesort",
    ).reset_index(drop=True)


def _risk_signals(row: pd.Series) -> str:
    signals: list[str] = []
    if pd.isna(row.Plant_Week_Unmet_Workload):
        signals.append("Plant-week capacity pool is unavailable")
    elif row.Plant_Week_Unmet_Workload > 1e-9:
        signals.append("Plant-week capacity pool had unmet workload")
    if row.Capacity_Reduction_From_Baseline > 1e-9:
        signals.append("Scenario capacity is below the run baseline")
    if row.Incremental_Demand > 1e-9:
        signals.append("Scenario demand exceeds baseline demand")
    if row.Beginning_Backlog > 1e-9:
        signals.append("Backlog was already open at the start of this week")
    if row.Beginning_Inventory <= 1e-9 and row.Scenario_Qualified_Demand > 0:
        signals.append("No inventory was available at the start of this week")
    signals.append(f"Workload factor: {row.Workload_Factor:g} workload units per product unit")
    signals.append(f"Priority: {row.Planning_Priority}; allocation order: {row.Allocation_Order}")
    return "; ".join(signals)


def scenario_risk_comparison(performance: pd.DataFrame) -> pd.DataFrame:
    """Present existing scenario KPIs and explicit Baseline deltas."""
    required = ["Aggregation_Level", "Scenario", "Scenario_Qualified_Demand", "Demand_Fulfillment_Rate",
                "Production_Coverage_Rate", "Ending_Backlog", "Lost_Sales_Qty", "Capacity_Utilization"]
    _require_columns(performance, required, "performance_result")
    optional = [column for column in ["Backlog_Policy", "Bottleneck_Plant_Weeks", "Gross_Demand", "Excluded_Demand"]
                if column in performance]
    rows = performance.loc[performance.Aggregation_Level.eq("Scenario"), required[1:] + optional].copy()
    baseline = rows.loc[rows.Scenario.eq("Baseline")]
    delta_fields = ["Scenario_Qualified_Demand", "Demand_Fulfillment_Rate", "Production_Coverage_Rate",
                    "Ending_Backlog", "Lost_Sales_Qty", "Capacity_Utilization", "Bottleneck_Plant_Weeks"]
    for field in delta_fields:
        if field not in rows:
            continue
        change = field + "_Change"
        rows[change] = np.nan
        if not baseline.empty:
            rows[change] = rows[field] - float(baseline.iloc[0][field])
    return rows.sort_values("Scenario", kind="mergesort").reset_index(drop=True)


def scenario_product_deterioration(product_risk: pd.DataFrame, scenario: str,
                                   baseline: str = "Baseline") -> pd.DataFrame:
    """Compare existing product-level outcomes for one scenario against Baseline."""
    if product_risk.empty or scenario == baseline:
        return pd.DataFrame()
    _require_columns(product_risk, ["Scenario", "Product Card Id", "Demand_Fulfillment_Rate",
                                   "Ending_Backlog", "Lost_Sales_Qty"], "product risk summary")
    base = product_risk.loc[product_risk.Scenario.eq(baseline)].set_index("Product Card Id")
    current = product_risk.loc[product_risk.Scenario.eq(scenario)].copy()
    if base.empty or current.empty:
        return pd.DataFrame()
    reference = base[["Demand_Fulfillment_Rate", "Ending_Backlog", "Lost_Sales_Qty"]].rename(columns={
        "Demand_Fulfillment_Rate": "Baseline_Demand_Fulfillment_Rate",
        "Ending_Backlog": "Baseline_Ending_Backlog",
        "Lost_Sales_Qty": "Baseline_Lost_Sales_Qty",
    })
    current = current.join(reference, on="Product Card Id", how="left", validate="many_to_one")
    if "Backlog_Policy" in current and "Backlog_Policy" in base:
        policy = base.Backlog_Policy.rename("Baseline_Backlog_Policy")
        current = current.join(policy, on="Product Card Id", how="left", validate="many_to_one")
        current["Backlog_Policy_Changed"] = current.Backlog_Policy.ne(current.Baseline_Backlog_Policy)
    else:
        current["Baseline_Backlog_Policy"] = "Unavailable"
        current["Backlog_Policy_Changed"] = False
    current["Demand_Fulfillment_Change"] = current.Demand_Fulfillment_Rate - current.Baseline_Demand_Fulfillment_Rate
    current["Ending_Backlog_Change"] = current.Ending_Backlog - current.Baseline_Ending_Backlog
    current["Lost_Sales_Change"] = current.Lost_Sales_Qty - current.Baseline_Lost_Sales_Qty
    return current.sort_values(
        ["Demand_Fulfillment_Change", "Ending_Backlog_Change", "Lost_Sales_Change", "Planning_Priority"],
        ascending=[True, False, False, False], na_position="last", kind="mergesort",
    ).reset_index(drop=True)


def scenario_plant_deterioration(performance: pd.DataFrame, scenario: str,
                                 baseline: str = "Baseline") -> pd.DataFrame:
    """Compare existing plant KPI rows for one scenario against Baseline."""
    if scenario == baseline:
        return pd.DataFrame()
    fields = ["Scenario", "Plant_ID", "Demand_Fulfillment_Rate", "Production_Coverage_Rate",
              "Ending_Backlog", "Lost_Sales_Qty", "Capacity_Utilization"]
    optional = [column for column in ["Backlog_Policy", "Bottleneck_Plant_Weeks"] if column in performance]
    fields.extend(optional)
    _require_columns(performance, ["Aggregation_Level", *fields], "performance_result")
    rows = performance.loc[performance.Aggregation_Level.eq("Scenario × Plant"), fields]
    base = rows.loc[rows.Scenario.eq(baseline)].set_index("Plant_ID")
    current = rows.loc[rows.Scenario.eq(scenario)].copy()
    if base.empty or current.empty:
        return pd.DataFrame()
    compare_metrics = ["Demand_Fulfillment_Rate", "Production_Coverage_Rate", "Ending_Backlog",
                       "Lost_Sales_Qty", "Capacity_Utilization"]
    if "Bottleneck_Plant_Weeks" in base:
        compare_metrics.append("Bottleneck_Plant_Weeks")
    reference = base[compare_metrics].rename(columns={
        column: f"Baseline_{column}" for column in compare_metrics
    })
    current = current.join(reference, on="Plant_ID", how="left", validate="many_to_one")
    if "Backlog_Policy" in current:
        policy = base.Backlog_Policy.rename("Baseline_Backlog_Policy")
        current = current.join(policy, on="Plant_ID", how="left", validate="many_to_one")
        current["Backlog_Policy_Changed"] = current.Backlog_Policy.ne(current.Baseline_Backlog_Policy)
    else:
        current["Baseline_Backlog_Policy"] = "Unavailable"
        current["Backlog_Policy_Changed"] = False
    for column in ["Demand_Fulfillment_Rate", "Production_Coverage_Rate", "Ending_Backlog",
                   "Lost_Sales_Qty", "Capacity_Utilization"]:
        current[f"{column}_Change"] = current[column] - current[f"Baseline_{column}"]
    if "Bottleneck_Plant_Weeks" in current:
        current["Bottleneck_Plant_Weeks_Change"] = current.Bottleneck_Plant_Weeks - current.Baseline_Bottleneck_Plant_Weeks
    return current.sort_values(
        ["Demand_Fulfillment_Rate_Change", "Ending_Backlog_Change", "Lost_Sales_Qty_Change", "Plant_ID"],
        ascending=[True, False, False, True], na_position="last", kind="mergesort",
    ).reset_index(drop=True)


INVESTIGATION_KEY = ["Run_ID", "Scenario", "Plant_ID", "Product Card Id", "Order_Date"]


def investigation_views(
    allocation: pd.DataFrame, pools: pd.DataFrame, *, run_id: str,
    scenario: str, plant_id: str, product_id: str, week: object,
) -> dict[str, pd.DataFrame]:
    """Select published observations without joining source detail into quantities.

    Capacity remains a separate, unique plant-week row. Adjacent weeks are the
    selected product's previous/selected/next calendar week, not stock totals.
    """
    _require_columns(allocation, INVESTIGATION_KEY, "allocation_result")
    _require_columns(pools, ["Run_ID", "Scenario", "Plant_ID", "Order_Date"], "capacity_pools")
    source = allocation.loc[allocation.Run_ID.eq(run_id) & allocation.Scenario.eq(scenario)].copy()
    capacity = pools.loc[pools.Run_ID.eq(run_id) & pools.Scenario.eq(scenario)].copy()
    source["Order_Date"] = pd.to_datetime(source.Order_Date, errors="raise")
    capacity["Order_Date"] = pd.to_datetime(capacity.Order_Date, errors="raise")
    if source[INVESTIGATION_KEY].isna().any().any() or source.duplicated(INVESTIGATION_KEY).any():
        raise ValueError("allocation_result has null or duplicate investigation keys")
    trajectory = source.loc[source.Plant_ID.eq(plant_id) & source["Product Card Id"].eq(product_id)]
    selected_week = pd.Timestamp(week)
    selected = trajectory.loc[trajectory.Order_Date.eq(selected_week)].copy()
    if len(selected) != 1:
        raise ValueError("selected investigation record is unavailable or ambiguous")
    pool = capacity.loc[capacity.Plant_ID.eq(plant_id) & capacity.Order_Date.eq(selected_week)].copy()
    if len(pool) != 1:
        raise ValueError("selected plant-week capacity pool is unavailable or ambiguous")
    peers = source.loc[source.Plant_ID.eq(plant_id) & source.Order_Date.eq(selected_week)].sort_values(
        "Allocation_Order", kind="mergesort"
    )
    # Reuse Phase 2 observations, isolated to one run before its plant-week join.
    signals = risk_driver_details(peers, pool)
    signals = signals.loc[signals["Product Card Id"].eq(product_id)].copy()
    signals["Run_ID"] = run_id
    adjacent = trajectory.loc[trajectory.Order_Date.between(
        selected_week - pd.Timedelta(weeks=1), selected_week + pd.Timedelta(weeks=1)
    )].sort_values("Order_Date", kind="mergesort")
    return {"selected_week": selected, "shared_capacity": pool,
            "allocation_peers": peers.copy(), "adjacent_weeks": adjacent.copy(),
            "observed_signals": signals}


def filter_investigation_evidence(
    frame: pd.DataFrame, *, run_id: str, scenario: str, plant_id: str,
    product_id: str, week: object,
) -> pd.DataFrame:
    """Filter one independently displayed artifact at its native grain.

    Caller validates the artifact schema. Scenario-independent inputs stay
    scenario-independent; no source rows are manufactured for scenario demand.
    """
    _require_columns(frame, ["Run_ID", "Schema_Version"], "investigation evidence")
    result = frame.loc[frame.Run_ID.eq(run_id)].copy()
    for column, value in [("Scenario", scenario), ("Plant_ID", plant_id),
                          ("Product Card Id", product_id)]:
        if column in result:
            result = result.loc[result[column].eq(value)]
    if "Order_Date" in result:
        dates = pd.to_datetime(result.Order_Date, errors="raise")
        result = result.loc[dates.eq(pd.Timestamp(week))].copy()
    if "Aggregation_Level" in result:
        result = result.loc[result.Aggregation_Level.eq("Scenario × Plant × Week")].copy()
    return result.reset_index(drop=True)


def investigation_evidence_csv(frame: pd.DataFrame, selection: dict[str, object],
                               artifact: str) -> str:
    """Export native evidence plus explicit investigation context, without joins."""
    result = frame.copy(deep=True)
    result.insert(0, "Evidence_Artifact", artifact)
    for field in reversed(INVESTIGATION_KEY):
        result.insert(0, "Investigation_" + field, selection[field])
    return result.to_csv(index=False, date_format="%Y-%m-%d")
