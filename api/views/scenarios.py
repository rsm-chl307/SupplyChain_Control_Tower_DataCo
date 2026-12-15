"""Scenarios page view model: comparison summary and the published trade-off comparison.

Copied reading of dashboard/scenario_planning_app._scenarios_page and _scenario_tradeoff_analysis.
The comparison itself is ``src.scenario_comparison.compare_published_results`` (no planning here).
"""
from __future__ import annotations

from typing import Any

import pandas as pd

from api.plan import LoadedPlan, PlanError
from api.views.common import records, scenario_kpis

COMPARISON_COLUMNS = ("Demand_Fulfillment_Rate", "Demand_Fulfillment_Rate_Change", "Production_Coverage_Rate",
                      "Capacity_Utilization", "Ending_Backlog", "Ending_Backlog_Change", "Lost_Sales_Qty",
                      "Lost_Sales_Qty_Change", "Bottleneck_Plant_Weeks")
CONTEXT_KPIS = ("Horizon_Service_Level", "Fulfilled_Quantity", "Current_Unfulfilled_Quantity", "Terminal_Backlog",
                "Lost_Sales", "Allocated_Workload", "Unmet_Workload")
SUMMARY_METRICS = ("Horizon_Service_Level", "Terminal_Backlog", "Lost_Sales", "Allocated_Workload", "Unmet_Workload")


def scenarios(plan: LoadedPlan) -> dict[str, Any]:
    summary = scenario_kpis(plan.outputs["performance"])
    all_columns = summary.loc[:, summary.notna().any()]
    return {
        "scenarios": summary.Scenario.tolist(),
        "comparison_columns": [c for c in COMPARISON_COLUMNS if c in summary],
        "comparison": records(summary, ("Scenario", *COMPARISON_COLUMNS)),
        "all_columns": list(all_columns.columns),
        "all": records(all_columns),
        "tradeoff_scenarios": sorted(d["Scenario"] for d in plan.manifest["Configuration"]["scenarios"]),
        "product_ids": sorted(str(p) for p in plan.manifest["Scope"]["Product_IDs"]),
    }


def load_comparison_input(plan: LoadedPlan, scenario: str):
    """Copy of src.comparison_io.load_comparison_input that uses the API's loader.

    The ``src`` version imports the Streamlit app for its loader, so it cannot run here.
    """
    from src.scenario_comparison import ARTIFACT_TABLES, ComparisonInput, validate_comparison_input

    tables = {name: frame.copy(deep=True) for name, frame in plan.outputs.items()}  # never mutate the plan
    for artifact, name in ARTIFACT_TABLES.items():
        if len(tables[name]) != plan.manifest["Artifacts"][artifact]["Rows"]:
            raise ValueError(f"Published artifact row count mismatch: {artifact}")
    result = ComparisonInput(plan.manifest, tables, scenario)
    validate_comparison_input(result)
    return result


def tradeoff(plan: LoadedPlan, reference: str, candidate: str, priorities: list[int]) -> dict[str, Any]:
    """Run the published-result comparison for one scenario pair (cached per pair and priorities)."""
    from src.comparison_io import comparison_csv_exports
    from src.scenario_comparison import ComparisonInput, ComparisonScope, compare_published_results

    names = {d["Scenario"] for d in plan.manifest["Configuration"]["scenarios"]}
    if reference not in names or candidate not in names or reference == candidate:
        raise PlanError("PAIR_INVALID")
    if any(p not in (1, 2, 3) for p in priorities):
        raise PlanError("PRIORITY_INVALID")
    key = ("tradeoff", reference, candidate, tuple(sorted(set(priorities))))
    if key in plan.cache:
        return plan.cache[key]
    try:
        a = load_comparison_input(plan, reference)
        b = ComparisonInput(a.manifest, a.tables, candidate)
        bounds = plan.manifest["Scope"]["Planning_Horizon"]
        scope = ComparisonScope(tuple(str(p) for p in plan.manifest["Scope"]["Product_IDs"]),
                                tuple(sorted(a.tables["initial_state"].Plant_ID.unique())),
                                bounds[0], bounds[1], tuple(sorted(set(priorities))))
        result = compare_published_results(a, b, scope)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        raise PlanError("COMPARISON_FAILED", str(exc)) from exc
    context = result.context
    metrics = result.metrics
    selected = metrics[metrics.Cohort_ID.eq("ALL") & metrics.Aggregation_Level.eq("Scenario")
                       & metrics.Metric_ID.isin(CONTEXT_KPIS)].copy()
    selected["_order"] = selected.Metric_ID.map(CONTEXT_KPIS.index)
    membership = result.cohort_membership
    exports = comparison_csv_exports(result)
    body = {
        "reference": reference, "candidate": candidate, "priorities": sorted(set(priorities)),
        "context": {
            "scope": context.get("Scope", {}),
            "reference_policy": context.get("Reference_Backlog_Policy"),
            "candidate_policy": context.get("Candidate_Backlog_Policy"),
            "policy_comparison": context.get("Policy_Comparison"),
            "input_differences": context.get("Input_Differences") or [],
            "comparability": context.get("Comparability_Summary", {}),
            "priority_changed": int(context.get("Priority_Changed_Product_Count", 0)),
            "comparison_id": context.get("Comparison_ID"),
        },
        "raw_context": {k: v for k, v in context.items() if k != "Plant_Capacity_Pool_Context"},
        "kpis": records(selected.sort_values("_order"),
                        ("Metric_ID", "Reference_Value", "Candidate_Value", "Delta", "Unit", "Delta_Unit")),
        "membership": records(membership),
        "membership_changed": records(membership.loc[membership["Priority Changed"].eq(True)]),
        "summary": records(metrics.loc[metrics.Metric_ID.isin(SUMMARY_METRICS)]),
        "metrics": records(metrics),
        "pool_context": records(pd.DataFrame(context.get("Plant_Capacity_Pool_Context") or [])),
        "evidence": records(result.evidence_refs),
        "exports": sorted(exports),
    }
    plan.cache[key] = body
    plan.cache[("tradeoff_csv",) + key[1:]] = exports
    return body


def tradeoff_csv(plan: LoadedPlan, reference: str, candidate: str, priorities: list[int], name: str) -> tuple[str, bytes]:
    tradeoff(plan, reference, candidate, priorities)
    exports = plan.cache[("tradeoff_csv", reference, candidate, tuple(sorted(set(priorities))))]
    if name not in exports:
        raise PlanError("EXPORT_UNKNOWN")
    comparison_id = plan.cache[("tradeoff", reference, candidate, tuple(sorted(set(priorities))))]["context"]["comparison_id"]
    data = exports[name]
    return f"{comparison_id}_{name}.csv", data if isinstance(data, bytes) else str(data).encode()

