"""One product's approved same-week supply and backlog transition, without I/O."""

from __future__ import annotations

import math

from src.planning_inputs import SHORTAGE_POLICIES


def transition_inventory(
    *,
    beginning_inventory: float,
    beginning_backlog: float,
    current_demand: float,
    external_receipts: float,
    internal_production: float,
    backlog_policy: str,
    opening_origin_backlog: float,
    lost_sales_pct: float | None = None,
) -> dict[str, float]:
    """Fulfill older backlog before current demand and conserve product units.

    Receipt quantity means supply explicitly declared usable in this week.
    opening_origin_backlog tracks obligations that predate the planning horizon;
    it is part of, not additional to, beginning_backlog.

    Shortage rule (Owner decision 2026-12-14, Q7): after fulfilment, a share
    lost_sales_pct/100 of ALL still-unfilled quantity (older backlog and this
    week's shortfall) is lost and the rest carries forward. CARRY_FORWARD is
    0% and LOST_SALES is 100%; when lost_sales_pct is omitted it follows the
    policy label.
    """
    values = [beginning_inventory, beginning_backlog, current_demand, external_receipts, internal_production, opening_origin_backlog]
    if any(isinstance(v, bool) or not math.isfinite(v) or v < 0 for v in values):
        raise ValueError("inventory transition inputs must be finite nonnegative quantities")
    if backlog_policy not in SHORTAGE_POLICIES:
        raise ValueError("explicit CARRY_FORWARD, LOST_SALES or PARTIAL_LOST_SALES policy required")
    if lost_sales_pct is None:
        if backlog_policy == "PARTIAL_LOST_SALES":
            raise ValueError("PARTIAL_LOST_SALES requires lost_sales_pct")
        lost_sales_pct = 0.0 if backlog_policy == "CARRY_FORWARD" else 100.0
    if isinstance(lost_sales_pct, bool) or not math.isfinite(lost_sales_pct) or not 0 <= lost_sales_pct <= 100:
        raise ValueError("lost_sales_pct must be from 0 to 100")
    expected = "CARRY_FORWARD" if lost_sales_pct == 0 else "LOST_SALES" if lost_sales_pct == 100 else "PARTIAL_LOST_SALES"
    if backlog_policy != expected:
        raise ValueError("backlog policy label conflicts with lost_sales_pct")
    if opening_origin_backlog > beginning_backlog + 1e-9:
        raise ValueError("opening-origin backlog cannot exceed total backlog")
    share = lost_sales_pct / 100.0
    supply = beginning_inventory + external_receipts + internal_production
    fulfilled_old = min(beginning_backlog, supply)
    fulfilled_opening = min(opening_origin_backlog, fulfilled_old)
    fulfilled_current = min(current_demand, supply - fulfilled_old)
    ending_inventory = max(supply - fulfilled_old - fulfilled_current, 0.0)
    current_unfilled = current_demand - fulfilled_current
    outstanding = beginning_backlog - fulfilled_old + current_unfilled
    lost = outstanding * share
    ending_backlog = outstanding - lost
    ending_opening = (opening_origin_backlog - fulfilled_opening) * (1.0 - share)
    return {
        "Fulfilled_Current_Qty": fulfilled_current,
        "Fulfilled_Backlog_Qty": fulfilled_old,
        "Fulfilled_Opening_Backlog_Qty": fulfilled_opening,
        "Fulfilled_Horizon_Backlog_Qty": fulfilled_old - fulfilled_opening,
        "Current_Unfulfilled_Qty": current_unfilled,
        "Ending_Inventory": ending_inventory,
        "Ending_Backlog": ending_backlog,
        "Ending_Opening_Backlog": ending_opening,
        "Ending_Horizon_Backlog": ending_backlog - ending_opening,
        "Lost_Sales_Qty": lost,
    }
