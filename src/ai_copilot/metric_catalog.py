"""Metric catalog, question frame and answer depth for the Cloud AI Copilot (Stage 8).

Pure data and deterministic functions: no I/O, no provider, no Planning calculation.
The Planning Engine stays the single source of truth for every value; this module
only describes what each returned field means so answers can be checked for
metric, period, aggregation and scenario substitution.
"""
from __future__ import annotations

from dataclasses import dataclass
import re
from types import MappingProxyType


@dataclass(frozen=True)
class MetricSpec:
    """Meaning of one numeric field returned by an approved Planning tool."""

    unit: str            # EA, EqWU, RATIO, WEEKS, PRIORITY, MULTIPLIER, PERCENT
    period: str          # HORIZON_TOTAL, HORIZON_END, HORIZON_START, WEEK, CONFIG, CHANGE
    en: str
    zh: str
    definition_en: str
    definition_zh: str


def _m(unit, period, en, zh, d_en, d_zh):
    return MetricSpec(unit, period, en, zh, d_en, d_zh)


METRICS = MappingProxyType({
    # Scenario configuration and demand
    "Demand_Multiplier": _m("MULTIPLIER", "CONFIG", "demand multiplier", "需求倍數",
        "Scenario demand relative to Baseline demand.", "情境需求相對於 Baseline 需求的倍數。"),
    "Capacity_Multiplier": _m("MULTIPLIER", "CONFIG", "capacity multiplier", "產能倍數",
        "Scenario capacity relative to Baseline capacity.", "情境產能相對於 Baseline 產能的倍數。"),
    # Owner decision 2026-12-14 (Copilot brief fix): the scenario's lost-sales share, already a percentage.
    "Lost_Sales_Pct": _m("PERCENT", "CONFIG", "lost sales % of unfilled orders", "未滿足訂單流失 %",
        "Share of each week's unfilled demand that is lost instead of carried to later weeks; the rest stays as backlog.",
        "每週未滿足的需求中，直接流失、不再留到之後週次的比例；其餘保留為積壓。"),
    "Scenario_Qualified_Demand": _m("EA", "HORIZON_TOTAL", "scenario qualified demand", "情境合格需求",
        "Demand in scope for planning after the scenario multiplier, summed over the horizon.",
        "套用情境倍數後、納入規劃範圍的需求，為整個規劃期間的加總。"),
    "Required_Production_Qty": _m("EA", "HORIZON_TOTAL", "required production quantity", "需求生產量",
        "Production needed after inventory and receipts, summed over weekly rows.",
        "扣除庫存與到貨後仍需生產的數量，為各週列的加總。"),
    "Internal_Production_Qty": _m("EA", "HORIZON_TOTAL", "internal production quantity", "內部生產量",
        "Quantity produced with allocated capacity over the horizon.", "規劃期間以已分配產能生產的數量。"),
    "External_Receipts_Qty": _m("EA", "HORIZON_TOTAL", "external receipts", "外部到貨量",
        "Planned receipts from outside sources.", "來自外部的預定到貨量。"),
    # Inventory and backlog
    "Beginning_Inventory": _m("EA", "HORIZON_START", "beginning inventory", "期初庫存",
        "Inventory at the start of the row's week.", "該週開始時的庫存。"),
    "Beginning_Backlog": _m("EA", "HORIZON_START", "beginning backlog", "期初積壓",
        "Unfilled demand carried into the row's week.", "帶入該週的未滿足需求。"),
    "Beginning_Opening_Backlog": _m("EA", "HORIZON_START", "beginning opening backlog", "期初既有積壓",
        "Backlog that existed before the planning horizon.", "規劃期間開始前就已存在的積壓。"),
    "Ending_Inventory": _m("EA", "HORIZON_END", "ending inventory", "期末庫存",
        "Inventory left at the end of the horizon (or row week).", "規劃期末（或該週末）剩餘的庫存。"),
    "Ending_Backlog": _m("EA", "HORIZON_END", "ending backlog", "期末積壓",
        "Unfilled demand at the end of the horizon (or row week); not a forecast.",
        "規劃期末（或該週末）仍未滿足的需求；不是預測。"),
    "Ending_Horizon_Backlog": _m("EA", "HORIZON_END", "ending horizon backlog", "期末期間內積壓",
        "Ending backlog that originated inside the planning horizon.", "期末積壓中源自規劃期間內的部分。"),
    "Ending_Opening_Backlog": _m("EA", "HORIZON_END", "ending opening backlog", "期末既有積壓",
        "Ending backlog that existed before the horizon.", "期末積壓中於規劃期間前就存在的部分。"),
    # Capacity
    "Allocated_Workload": _m("EqWU", "HORIZON_TOTAL", "capacity used", "已使用產能",
        "Capacity used by allocation, in capacity units (EqWU).", "分配所使用的產能（產能單位 EqWU）。"),
    "Available_Workload_Capacity": _m("EqWU", "HORIZON_TOTAL", "available capacity", "可用產能",
        "Capacity available in the scenario, in capacity units.", "情境中可用的產能（產能單位）。"),
    "Baseline_Workload_Capacity": _m("EqWU", "WEEK", "baseline capacity", "基準產能",
        "Plant-week capacity before scenario changes.", "情境調整前的廠週產能。"),
    "Remaining_Workload_Capacity": _m("EqWU", "HORIZON_TOTAL", "remaining capacity", "剩餘產能",
        "Capacity left unused after allocation.", "分配後未使用的產能。"),
    "Unmet_Workload": _m("EqWU", "HORIZON_TOTAL", "capacity shortfall", "產能缺口",
        "Capacity that was needed but could not be allocated because capacity ran out.", "因產能不足而排不進去的產能需求。"),
    "Capacity_Utilization": _m("RATIO", "HORIZON_TOTAL", "capacity utilization", "產能利用率",
        "Capacity used divided by available capacity.", "已使用產能除以可用產能。"),
    "Bottleneck_Plant_Weeks": _m("WEEKS", "HORIZON_TOTAL", "bottleneck plant-weeks", "瓶頸廠週數",
        "Number of plant-weeks with a capacity shortage.", "產能不足的廠週數量。"),
    "Capacity_Reduction_From_Baseline": _m("EqWU", "WEEK", "capacity reduction from Baseline", "相對 Baseline 的產能減少",
        "Plant-week capacity removed by the scenario.", "情境在該廠週減少的產能。"),
    "Plant_Week_Allocated_Workload": _m("EqWU", "WEEK", "plant-week capacity used", "廠週已使用產能",
        "Capacity used in one plant-week.", "單一廠週的已使用產能。"),
    "Plant_Week_Capacity_Utilization": _m("RATIO", "WEEK", "plant-week utilization", "廠週產能利用率",
        "Utilization of one plant-week.", "單一廠週的產能利用率。"),
    "Plant_Week_Unmet_Workload": _m("EqWU", "WEEK", "plant-week capacity shortfall", "廠週產能缺口",
        "Capacity shortfall in one plant-week.", "單一廠週的產能缺口。"),
    "Product_Allocated_Workload": _m("EqWU", "WEEK", "product capacity used", "產品已使用產能",
        "Capacity used by one product in that plant-week.", "該廠週單一產品使用的產能。"),
    "Product_Unmet_Workload": _m("EqWU", "WEEK", "product capacity shortfall", "產品產能缺口",
        "Capacity one product needed but could not get in that plant-week.", "該廠週單一產品需要但排不進去的產能。"),
    # Service
    "Demand_Fulfillment_Rate": _m("RATIO", "HORIZON_TOTAL", "demand fulfillment rate", "需求滿足率",
        "Fulfilled demand divided by qualified demand for the stated cohort; the plan's service-level measure.",
        "指定批次中已滿足需求除以合格需求；本計畫的服務水準指標。"),
    "Demand_Fulfillment_Numerator": _m("EA", "HORIZON_TOTAL", "fulfilled demand", "已滿足需求",
        "Numerator of the demand fulfillment rate.", "需求滿足率的分子。"),
    "Demand_Fulfillment_Denominator": _m("EA", "HORIZON_TOTAL", "fulfillment denominator", "滿足率分母",
        "Denominator of the demand fulfillment rate.", "需求滿足率的分母。"),
    # Fill rate option C (Owner decision 2026-12-11): the usual fill rate, delivered in the week the demand arose.
    "In_Week_Fill_Rate": _m("RATIO", "HORIZON_TOTAL", "in-week fill rate", "當週即時滿足率",
        "Demand delivered in the week it arose divided by that demand; later backlog deliveries are not counted. "
        "The usual meaning of fill rate.",
        "需求當週即交付的量除以該需求，不計之後補交的積壓；即一般所稱的 fill rate。"),
    "Fulfilled_Current_Qty": _m("EA", "HORIZON_TOTAL", "fulfilled current demand", "當期已滿足量",
        "Demand fulfilled in the week it arose.", "在需求發生當週即滿足的數量。"),
    "Fulfilled_Horizon_Backlog_Qty": _m("EA", "HORIZON_TOTAL", "fulfilled horizon backlog", "已滿足期間內積壓",
        "Backlog from inside the horizon that was later fulfilled.", "規劃期間內產生、之後補足的積壓。"),
    "Fulfilled_Opening_Backlog_Qty": _m("EA", "HORIZON_TOTAL", "fulfilled opening backlog", "已滿足既有積壓",
        "Pre-horizon backlog that was fulfilled.", "規劃期間前既有、已補足的積壓。"),
    "Lost_Sales_Qty": _m("EA", "HORIZON_TOTAL", "lost sales", "流失銷售量",
        "Demand dropped under the backlog policy.", "依積壓政策被放棄的需求。"),
    "Production_Coverage_Rate": _m("RATIO", "HORIZON_TOTAL", "production coverage rate", "生產覆蓋率",
        "Internal production divided by required production.", "內部生產量除以需求生產量。"),
    # Risk
    "Planning_Priority": _m("PRIORITY", "CONFIG", "planning priority", "規劃優先序",
        "Allocation priority of the product (the smallest number is the highest priority and is served first).", "產品的分配優先序（數字最小的最優先、最先分配）。"),
    # What-if inputs (simulation_inputs)
    "demand_multiplier": _m("MULTIPLIER", "CONFIG", "what-if demand multiplier", "模擬需求倍數",
        "Demand multiplier used in the what-if.", "模擬使用的需求倍數。"),
    "capacity_multiplier": _m("MULTIPLIER", "CONFIG", "what-if capacity multiplier", "模擬產能倍數",
        "Capacity multiplier used in the what-if.", "模擬使用的產能倍數。"),
    # What-if changes versus Baseline (computed by the KPI engine)
    "Demand_Fulfillment_Rate_Change": _m("RATIO_CHANGE", "CHANGE", "fulfillment rate change vs Baseline",
        "滿足率相對 Baseline 變化", "What-if fulfillment rate minus Baseline (KPI engine).",
        "模擬滿足率減去 Baseline（KPI 引擎計算）。"),
    "Capacity_Utilization_Change": _m("RATIO_CHANGE", "CHANGE", "utilization change vs Baseline",
        "利用率相對 Baseline 變化", "What-if utilization minus Baseline (KPI engine).",
        "模擬利用率減去 Baseline（KPI 引擎計算）。"),
    "Ending_Backlog_Change": _m("EA", "CHANGE", "ending backlog change vs Baseline", "期末積壓相對 Baseline 變化",
        "What-if ending backlog minus Baseline (KPI engine).", "模擬期末積壓減去 Baseline（KPI 引擎計算）。"),
    "Lost_Sales_Qty_Change": _m("EA", "CHANGE", "lost sales change vs Baseline", "流失銷售相對 Baseline 變化",
        "What-if lost sales minus Baseline (KPI engine).", "模擬流失銷售減去 Baseline（KPI 引擎計算）。"),
    "Baseline_Ending_Backlog": _m("EA", "HORIZON_END", "Baseline ending backlog", "Baseline 期末積壓",
        "Product ending backlog in Baseline at the horizon end.", "Baseline 情境下該產品的期末積壓。"),
    "WhatIf_Ending_Backlog": _m("EA", "HORIZON_END", "what-if ending backlog", "模擬期末積壓",
        "Product ending backlog in the what-if at the horizon end.", "模擬情境下該產品的期末積壓。"),    # Copilot product-week rows (re-run follow-up 2026-12-10).
    "Fulfilled_Backlog_Qty": _m("EA", "WEEK", "backlog delivered in the week", "當週補交的積壓量",
        "Earlier backlog delivered in this week.", "本週補交的先前積壓數量。"),
    "Current_Unfulfilled_Qty": _m("EA", "WEEK", "demand not delivered in its week", "當週未交量",
        "This week's demand not delivered in this week.", "本週需求中未於本週交付的數量。"),
    # Product total over the horizon (risk_detail; debug-view finding RB05.2, 2026-12-11).
    "Current_Demand_Unfulfilled_Qty": _m("EA", "HORIZON_TOTAL", "demand not delivered on time (in its week)",
        "未準時交付量（當週未交量合計）",
        "Demand not delivered in the week it arose, summed over the row's weeks (scenario, week or product).",
        "需求未於發生當週交付的數量，依該列涵蓋的週加總（情境、週或產品）。"),
    # Product opening position (2026-12-11, eval finding RB03.2).
    "Opening_Inventory_Qty": _m("EA", "HORIZON_START", "product opening inventory", "產品期初庫存",
        "Inventory on hand at the start of the plan's first week, summed over the product's plants.",
        "規劃第一週開始時的在庫量，依產品的工廠加總。"),
    "Opening_Backlog_Qty": _m("EA", "HORIZON_START", "product opening backlog", "產品期初積壓",
        "Backlog already open at the start of the plan's first week, summed over the product's plants.",
        "規劃第一週開始時已存在的積壓，依產品的工廠加總。"),
    "Allocation_Order": _m("ORDER", "WEEK", "allocation order in the plant-week", "廠週內分配順序",
        "Position of the product in the plant-week's capacity allocation (lowest is served first).",
        "該產品在該廠週產能分配中的順序（數值最小者最先分配）。"),
    # Copilot plant summary and what-if plant impact (Owner decisions 2026-12-06 item F, 2026-12-10).
    "Bottleneck_Weeks": _m("WEEKS", "HORIZON_TOTAL", "bottleneck weeks of the plant", "工廠瓶頸週數",
        "Weeks in which the plant had a capacity shortage.", "該工廠產能不足的週數。"),
    "Plant_Weeks": _m("WEEKS", "HORIZON_TOTAL", "plant weeks in the plan", "工廠週數",
        "Number of weeks of the plant in the plan.", "計畫中該工廠的週數。"),
    "Baseline_Bottleneck_Weeks": _m("WEEKS", "HORIZON_TOTAL", "Baseline bottleneck weeks of the plant",
        "Baseline 工廠瓶頸週數", "The plant's shortage weeks in Baseline.", "Baseline 情境下該工廠產能不足的週數。"),
    "Baseline_Unmet_Workload": _m("EqWU", "HORIZON_TOTAL", "Baseline capacity shortfall of the plant",
        "Baseline 工廠產能缺口", "The plant's capacity shortfall in Baseline.", "Baseline 情境下該工廠的產能缺口。"),
    "Baseline_Capacity_Utilization": _m("RATIO", "HORIZON_TOTAL", "Baseline capacity utilization of the plant",
        "Baseline 工廠產能利用率", "The plant's capacity used divided by available capacity in Baseline.",
        "Baseline 情境下該工廠已使用產能除以可用產能。"),
    # Product timeline (Owner decision 2026-12-12, item C) and what-if product shortfalls (item B).
    "First_Shortfall_Qty": _m("EA", "WEEK", "shortfall in the first short week", "首次缺貨週的未交量",
        "Demand not delivered in its week, in the product's first week with such a shortfall.",
        "產品第一次出現當週未交時，該週未交的數量。"),
    "Shortfall_Weeks": _m("WEEKS", "HORIZON_TOTAL", "weeks with an in-week shortfall", "當週未交的週數",
        "Number of weeks in which some of the product's demand was not delivered in its week.",
        "產品有需求未在當週交貨的週數。"),
    "Zero_Inventory_Weeks": _m("WEEKS", "HORIZON_TOTAL", "weeks ending with no inventory", "期末零庫存的週數",
        "Number of weeks the product ended with no inventory (summed over its plants).",
        "產品週末庫存為零的週數（依工廠加總）。"),
    "Baseline_Current_Demand_Unfulfilled_Qty": _m("EA", "HORIZON_TOTAL",
        "Baseline demand not delivered on time (in its week)", "Baseline 當週未交總量",
        "The product's demand not delivered in its week, summed over the plan, in Baseline.",
        "Baseline 情境下產品未在當週交貨的需求，整個計畫期間加總。"),
    "Baseline_Shortfall_Weeks": _m("WEEKS", "HORIZON_TOTAL", "Baseline weeks with an in-week shortfall",
        "Baseline 當週未交的週數", "The product's weeks with an in-week shortfall in Baseline.",
        "Baseline 情境下產品有當週未交的週數。"),
    # Copilot evaluation V2 follow-up (2026-12-26): values that code computes so the model need not.
    "Peak_Utilization": _m("RATIO", "WEEK", "highest weekly utilization", "最高單週產能利用率",
        "Highest utilization of the plant in one week.", "該工廠單週產能利用率的最高值。"),
    "Plant_Capacity_Change_Rate": _m("RATIO", "HORIZON_TOTAL", "capacity change of the plant vs Baseline", "工廠產能相對 Baseline 的變化率",
        "Share by which the plant's capacity differs from Baseline; negative means a cut.", "該工廠產能相對 Baseline 增減的比例；負值表示被削減。"),
    "Peak_Weekly_Backlog": _m("EA", "WEEK", "highest weekly backlog", "最高單週積壓",
        "Highest total backlog at the end of any week.", "各週週末總積壓的最高值。"),
    "Lowest_Utilization": _m("RATIO", "WEEK", "lowest weekly utilization", "最低單週產能利用率",
        "Lowest utilization of the plant in one week.", "該工廠單週產能利用率的最低值。"),
    "Unfulfilled_Change_From_Baseline": _m("EA", "CHANGE", "change of demand not delivered on time vs Baseline", "未準時交付量相對 Baseline 變化",
        "The product's demand not delivered in its week minus the same value in Baseline.", "產品當週未交總量減去 Baseline 的同一數值。"),
    "Total_Ending_Inventory": _m("EA", "HORIZON_END", "total ending inventory", "期末庫存合計",
        "Ending inventory of all products together.", "所有產品期末庫存的合計。"),
    "Total_Ending_Backlog": _m("EA", "HORIZON_END", "total ending backlog", "期末積壓合計",
        "Ending backlog of all products together.", "所有產品期末積壓的合計。"),
    "Products_Total": _m("COUNT", "HORIZON_TOTAL", "number of products", "產品總數",
        "Number of products in the plan.", "計畫中的產品數。"),
    "Products_At_Risk": _m("COUNT", "HORIZON_TOTAL", "At Risk products", "At Risk 產品數",
        "Number of products in the At Risk category.", "類別為 At Risk 的產品數。"),
    "Products_Watch": _m("COUNT", "HORIZON_TOTAL", "Watch products", "Watch 產品數",
        "Number of products in the Watch category.", "類別為 Watch 的產品數。"),
    "Products_Healthy": _m("COUNT", "HORIZON_TOTAL", "Healthy products", "Healthy 產品數",
        "Number of products in the Healthy category.", "類別為 Healthy 的產品數。"),
    "Products_With_Zero_Ending_Inventory": _m("COUNT", "HORIZON_TOTAL", "products with zero ending inventory", "期末零庫存產品數",
        "Number of products with no inventory at the end of the plan.", "期末沒有庫存的產品數。"),
    "Products_With_Ending_Backlog": _m("COUNT", "HORIZON_TOTAL", "products with ending backlog", "期末有積壓產品數",
        "Number of products with backlog at the end of the plan.", "期末仍有積壓的產品數。"),
    "Products_With_In_Week_Shortfall": _m("COUNT", "HORIZON_TOTAL", "products with an in-week shortfall", "有當週未交的產品數",
        "Number of products with demand not delivered in its week.", "有需求未在當週交付的產品數。"),
})

RATIO_UNITS = frozenset({"RATIO", "MULTIPLIER"})

# Static unit descriptions (Owner decision 2026-12-02: concept answers may state
# formulas, units and static definitions, never live Planning values). The only digit
# allowed anywhere in this static text is the constant "100" (ratio x 100 = percentage).
UNIT_TEXT = MappingProxyType({
    "EA": ("units (each)", "件（數量）"),
    "EqWU": ("capacity units (EqWU): capacity one product unit uses times the units made", "產能單位（EqWU）：每件耗用產能 × 生產件數"),
    "RATIO": ("ratio; multiply by 100 to show it as a percentage", "比率；乘以 100 即為百分比"),
    "WEEKS": ("count of weeks or plant-weeks", "週數或廠週數（計數）"),
    "COUNT": ("number of products", "產品數（計數）"),
    "PRIORITY": ("priority rank (the smallest number is the highest priority and is served first)", "優先序（數字最小的最優先、最先分配）"),
    "ORDER": ("position in an order (first is served first)", "順序位置（越前面越先分配）"),
    "MULTIPLIER": ("multiplier applied to the Baseline value", "套用於 Baseline 數值的倍數"),
    "PERCENT": ("a percentage, already multiplied by 100", "百分比（已乘以 100）"),
    "RATIO_CHANGE": ("change of a ratio; multiply by 100 to show it in percentage points",
                     "比率的變化；乘以 100 即為百分點"),
})

# Formulas checked against Planning Engine output (performance_result, all rows,
# 2026-12-02). Only these may be offered; each operand is a catalog field except the
# pre-scenario qualified demand, which is described in words.
_FORMULAS = {
    "Demand_Fulfillment_Rate": ("Demand_Fulfillment_Numerator", "÷", "Demand_Fulfillment_Denominator"),
    "In_Week_Fill_Rate": ("Fulfilled_Current_Qty", "÷", "Scenario_Qualified_Demand"),
    "Capacity_Utilization": ("Allocated_Workload", "÷", "Available_Workload_Capacity"),
    "Production_Coverage_Rate": ("Internal_Production_Qty", "÷", "Required_Production_Qty"),
    "Remaining_Workload_Capacity": ("Available_Workload_Capacity", "−", "Allocated_Workload"),
    "Ending_Backlog": ("Ending_Opening_Backlog", "+", "Ending_Horizon_Backlog"),
    "Scenario_Qualified_Demand": (("qualified demand before the scenario", "情境套用前的合格需求"),
                                  "×", "Demand_Multiplier"),
}
FORMULA_FIELDS = frozenset(_FORMULAS)


def formula(field: str, language: str) -> str | None:
    """Engine-verified formula of a field in words, or None when none is approved."""
    parts = _FORMULAS.get(field)
    if parts is None:
        return None
    zh = language == "zh-TW"

    def name(item) -> str:
        if isinstance(item, tuple):
            return item[1] if zh else item[0]
        return METRICS[item].zh if zh else METRICS[item].en

    left, operator, right = parts
    return f"{name(field)} = {name(left)} {operator} {name(right)}"


def unit_text(field: str, language: str) -> str:
    """Static unit description of a catalog field."""
    pair = UNIT_TEXT[METRICS[field].unit]
    return pair[1] if language == "zh-TW" else pair[0]

# Concepts the synthetic plan does not contain (no field may be presented as them).
UNAVAILABLE_CONCEPTS = (
    ("lead time", "前置時間"), ("cost", "成本"), ("price", "價格"), ("margin", "毛利"),
    ("profit", "利潤"), ("revenue", "營收"), ("customer", "客戶"),
    ("supplier performance", "供應商績效"), ("purchase order", "採購單"), ("MOQ", "最小訂購量"),
    ("bill of materials", "物料清單"), ("forecast for future periods", "未來期間預測"),
)

# --- Question frame ---------------------------------------------------------------
# Frame metric key, synonym pattern, status, fields. EQUIVALENT means the field answers the request;
# RELATED means it is a different metric that may only be shown with disclosure.
_SYNONYMS = (
    ("SERVICE_LEVEL", r"service level|服務水準|服務水平|fulfil?l?ment rate|(?<!訂單)(?<!即時)滿足率|達交率", "EQUIVALENT",
     ("Demand_Fulfillment_Rate",)),
    # Option C (Owner decision 2026-12-11; was RELATED to Demand_Fulfillment_Rate since 2026-12-02): fill rate is
    # answered by In_Week_Fill_Rate; the answer also shows the demand fulfillment rate and the difference.
    ("FILL_RATE", r"fill rate|填充率|訂單滿足率|即時滿足率", "EQUIVALENT", ("In_Week_Fill_Rate",)),
    ("BACKLOG", r"backlog|積壓|欠交|unmet demand|未滿足需求", "EQUIVALENT",
     ("Ending_Backlog", "Ending_Horizon_Backlog", "Ending_Opening_Backlog", "Beginning_Backlog",
      "Baseline_Ending_Backlog", "WhatIf_Ending_Backlog", "Ending_Backlog_Change", "Total_Ending_Backlog", "Peak_Weekly_Backlog",
      "Products_With_Ending_Backlog", "Opening_Backlog_Qty", "Fulfilled_Backlog_Qty")),
    # Owner default 2026-12-02: shortage = current-horizon unmet demand, backlog or capacity
    # shortage flags, with the period stated; never a forecast.
    ("SHORTAGE", r"shortage|短缺|缺貨|缺料", "EQUIVALENT",
     ("Ending_Backlog", "Ending_Horizon_Backlog", "Unmet_Workload", "Product_Unmet_Workload",
      "Plant_Week_Unmet_Workload", "Lost_Sales_Qty", "Ending_Inventory", "Workload_Shortage",
      "Capacity_Shortage", "Baseline_Ending_Backlog", "WhatIf_Ending_Backlog",
      "Ending_Backlog_Change", "Current_Demand_Unfulfilled_Qty", "Current_Unfulfilled_Qty", "Shortfall_Weeks",
      "First_Shortfall_Week", "First_Shortfall_Qty", "Unfulfilled_Change_From_Baseline",
      "Products_With_In_Week_Shortfall", "Products_With_Zero_Ending_Inventory", "Bottleneck_Weeks",
      "Bottleneck_Week_Dates", "Risk_Category", "Risk_Rank", "Newly_Short")),
    ("UTILIZATION", r"utili[sz]ation|利用率|稼動率", "EQUIVALENT",
     ("Capacity_Utilization", "Plant_Week_Capacity_Utilization", "Capacity_Utilization_Change",
      "Baseline_Capacity_Utilization", "Peak_Utilization", "Lowest_Utilization")),
    ("LOST_SALES", r"lost sales|流失銷售|銷售損失", "EQUIVALENT", ("Lost_Sales_Qty", "Lost_Sales_Qty_Change")),
    ("ENDING_INVENTORY", r"ending inventory|期末庫存", "EQUIVALENT",
     ("Ending_Inventory", "Total_Ending_Inventory", "Products_With_Zero_Ending_Inventory")),
    ("PRODUCTION_COVERAGE", r"production coverage|生產覆蓋", "EQUIVALENT", ("Production_Coverage_Rate",)),
)
_UNAVAILABLE = re.compile(
    r"lead[- ]?time|\bcost|\bprice|\bmargin|\bprofit|\brevenue|\bcustomers?\b|supplier performance"
    r"|purchase order|\bMOQ\b|bill of materials|\bBOM\b"
    r"|前置時間|前置时间|交期|成本|價格|价格|毛利|利潤|利润|營收|营收|客戶|客户|採購單|最小訂購量|物料清單",
    re.IGNORECASE)
FUTURE_PERIOD = re.compile(
    r"\b(next|coming|upcoming|following)\s+(day|week|month|quarter|year)s?\b|\bforecast|\bpredict"
    r"|\bprojection|\bin the future\b|下(個|一|个)?(週|周|月|季|年|期)|明年|明天|未來|未来|預測|预测",
    re.IGNORECASE)
_AGGREGATION = (
    ("WEEK", r"\bweekly\b|per week|each week|by week|week by week|每週|每周|逐週|各週"),
    ("PLANT", r"by plant|per plant|each plant|which plant|各廠|每個廠|哪個廠|哪一個廠|哪個工廠|哪座工廠"),
    ("PRODUCT", r"by product|per product|each product|which product|各產品|每個產品|哪個產品|哪一個產品|哪些產品"),
)
SCENARIO_IDS = ("Baseline", "Demand_Surge", "Capacity_Disruption", "Combined_Stress")


def _scenario_pattern(scenario: str) -> str:
    return re.escape(scenario).replace("_", "[ _]")


def requested_scenarios(text: str) -> frozenset[str]:
    return frozenset(s for s in SCENARIO_IDS
                     if re.search(_scenario_pattern(s), text, re.IGNORECASE))


def parse_requested_frame(question: str) -> dict[str, str]:
    """Deterministic reading of what the question asks for; UNSPECIFIED when unclear.

    Several matching metrics, aggregations or scenarios also give UNSPECIFIED so that
    a broad question is never rejected for substitution.
    """
    text = question if isinstance(question, str) else ""
    if _UNAVAILABLE.search(text):
        metric = "UNAVAILABLE"
    else:
        hits = [key for key, pattern, _, _ in _SYNONYMS if re.search(pattern, text, re.IGNORECASE)]
        metric = hits[0] if len(hits) == 1 else "UNSPECIFIED"
    aggregations = [name for name, pattern in _AGGREGATION if re.search(pattern, text, re.IGNORECASE)]
    scenarios = requested_scenarios(text)
    return {
        "metric": metric,
        "period": "FUTURE" if FUTURE_PERIOD.search(text) else "UNSPECIFIED",
        "aggregation": aggregations[0] if len(aggregations) == 1 else "UNSPECIFIED",
        "scenario": next(iter(scenarios)) if len(scenarios) == 1 else "UNSPECIFIED",
    }


def metric_group(metric: str) -> tuple[str, frozenset[str]] | None:
    """(EQUIVALENT|RELATED, fields) for a frame metric key, or None when not a catalog group."""
    for key, _, status, fields in _SYNONYMS:
        if key == metric:
            return status, frozenset(fields)
    return None


# --- Answer depth ---------------------------------------------------------------------
DEPTHS = ("DIRECT", "ANALYTICAL", "DECISION")
# Owner decision 2026-12-05 (Copilot item 10): 1,400 / 3,600 / 6,000 characters (was 350 / 900 / 1,400).
DEPTH_BUDGETS = MappingProxyType({"DIRECT": 1400, "ANALYTICAL": 3600, "DECISION": 6000})
_DECISION = re.compile(
    r"what[- ]if|\bsimulat|\bshould\b|recommend|prioriti[sz]|\ballocate|what (can|do|should) (i|we)"
    r"|how (can|do|should) (i|we)|next step|action|mitigat"
    r"|模擬|假設|如果|建議|應該|該怎麼|怎麼辦|如何因應|如何改善|優先|分配|行動|對策|下一步",
    re.IGNORECASE)
_ANALYTICAL = re.compile(
    r"\bwhy\b|cause|driver|compar|differ|versus|\bvs\b|which .*\b(most|highest|lowest|worst|largest)"
    r"|\brisk|bottleneck|impact|explain|analy[sz]|constraint|trend"
    r"|為什麼|原因|導致|驅動|比較|差異|相比|風險|瓶頸|影響|解釋|分析|限制|哪個最|哪一個最|最嚴重|最高|最低",
    re.IGNORECASE)


def answer_depth(question: str) -> str:
    """Depth tier from the question alone (decided by code, verified in the request)."""
    text = question if isinstance(question, str) else ""
    if _DECISION.search(text):
        return "DECISION"
    if _ANALYTICAL.search(text):
        return "ANALYTICAL"
    return "DIRECT"


def effective_depth(question_depth: str, tool_name: str | None, section: str | None) -> str:
    """The tool raises the tier: what-if is a decision; risk/capacity/comparison is analytical."""
    rank = DEPTHS.index(question_depth) if question_depth in DEPTHS else 0
    if tool_name == "simulate_synthetic_what_if":
        rank = 2
    elif tool_name == "inspect_synthetic_scenario" or section in ("risk_analysis", "capacity_analysis"):
        rank = max(rank, 1)
    return DEPTHS[rank]


# --- Plan rules (Copilot evaluation V2, 2026-12-26) -----------------------------------------------
# Half of the V2 definition questions failed because the model was never told the plan's own rules. Each rule is
# stated only when the question touches its topic. Checked against planning_risk.product_risk_ranking,
# sequential_planner and allocation_engine. Rules hold no Planning values.
_RULES = (
    (r"\bwatch\b|\bhealthy\b|at[- ]risk|risk (?:categor|level|status|class)|the risk on|風險(?:等級|類別|分類|狀態)",
     "Risk categories (default limits). At Risk: some demand was not delivered in its week, or backlog remains at "
     "the end of the plan, or sales were lost, or the demand fulfillment rate is below 100%. Watch: not At Risk, but "
     "internal production covered less than the required production (coverage below 100%), or no inventory remains at "
     "the end of the plan. Healthy: none of these.",
     "風險類別（預設門檻）。At Risk：有需求未在當週交付，或期末仍有積壓，或有流失銷售，或需求滿足率低於 100%。Watch：不屬於 "
     "At Risk，但內部生產少於需求生產量（生產覆蓋率低於 100%），或期末沒有庫存。Healthy：以上皆無。"),
    (r"net (?:requirement|demand)|淨需求|在途|in[- ]transit|(?:scheduled|external) receipt|預定(?:到貨|收貨)|外部到貨",
     "Net requirement (Required_Production_Qty) of a product in a week = backlog carried in + the week's demand - "
     "inventory at the start of the week - external receipts arriving that week, never below zero. External receipts "
     "are goods already scheduled to arrive (in transit); they are deducted in their arrival week.",
     "淨需求（Required_Production_Qty，每產品每週）＝帶入的積壓＋當週需求－週初庫存－當週到貨的外部到貨量，最低為零。外部到貨量"
     "就是已排定會到的貨（在途），在到貨那一週扣除。"),
    (r"priorit|優先|allocation order|分配順序|(?:push(?:ed)?|move[ds]?) (?:out|back)|postpone|defer|delay|延後|延遲|延期|先延|往後排|往後延|往後挪|排到後面|先犧牲|讓出產能",
     "Priority: Planning_Priority is set per product in the product master data, from 1 to 3; 1 is the highest and "
     "is served first. When a plant's capacity for a week is short, products are planned by priority (highest first), "
     "then by larger net requirement, then by product ID; lower ones get what remains. Within a product, backlog is "
     "served before new demand. The products to postpone first at a plant are therefore those with the lowest priority "
     "there (the largest Planning_Priority number), not those with the best risk rank; among equal priority, the "
     "smaller net requirement is postponed first.",
     "優先級：Planning_Priority 是產品主檔中逐項設定的值，從 1 到 3，1 最高、最先分配。某工廠當週產能不足時，先依優先級（1 最先），"
     "再依淨需求（大的先），再依產品編號排序，排在後面的只能用剩下的產能；同一產品內先補積壓、再交新需求。因此某工廠要先延後的，"
     "是該廠優先級最低（Planning_Priority 數字最大）的產品，而不是風險排名較後的產品；優先級相同時，淨需求較小的先延後。"),
    (r"backlog|積壓|欠交|欠單|cancel|取消",
     "Backlog is demand that was not delivered in its week and is still owed: it is carried to later weeks and "
     "delivered when capacity allows. It holds no cancelled orders; demand that is given up is counted separately as "
     "Lost_Sales_Qty, and only when the scenario's backlog policy allows lost sales.",
     "積壓（backlog）是未在當週交付、仍欠客戶的需求：會帶到之後的週，等有產能再補交。積壓不包含取消的訂單；放棄的需求另外計入 "
     "Lost_Sales_Qty，而且只有情境的積壓政策允許流失銷售時才會發生。"),
    (r"稼動率|稼働率|機台|設備|良率|\bmachines?\b|\bOEE\b|\buptime\b|\byield\b",
     "The plan has no machine data: no machine uptime, OEE or yield. Say this first. Capacity_Utilization is another "
     "measure (planned capacity used ÷ available capacity of a plant); give it only under that name.",
     "計畫沒有機台層級資料：沒有機台稼動率、OEE 或良率，請先說明這一點。Capacity_Utilization 是另一個指標（工廠已使用產能 ÷ 可用"
     "產能），只能以「產能利用率」的名稱提供。"),
    (r"\bEqWU\b|產能單位|工作負荷|工作量單位|workload (?:units?|factors?)|units? of workload|equivalent workload",
     "Workload unit: EqWU, equivalent workload units. Each product has its own workload factor, the capacity one piece "
     "uses; workload = pieces × factor. Pieces are not used because products need different amounts of plant capacity "
     "per piece, so equal piece counts can fill a plant very differently. The factors are an input of the plan; the "
     "Copilot does not list them, but Allocated_Workload ÷ Internal_Production_Qty of a product shows its factor.",
     "工作負荷單位是 EqWU（等效工作負荷單位）。每個產品都有自己的工作負荷係數，也就是每件耗用的產能；工作負荷＝件數 × 係數。不直接用件數，"
     "是因為不同產品每件耗用的工廠產能不同，同樣件數占用的產能可能差很多。係數是計畫的輸入資料；Copilot 不直接列出，但用某產品的 "
     "Allocated_Workload ÷ Internal_Production_Qty 就能看出。"),
    (r"(?:over|above|exceed\w*|beyond|超過|大於|高於)\s*100\s*%|100\s*%\s*以上"
     r"|(?:what|how|define|definition|mean)[^?？]{0,40}(?:bottleneck|utili[sz]ation)[^?？]{0,30}(?:mean|count|calculat|defin|comput)"
     r"|what (?:counts as|is) an? .{0,3}bottleneck|(?:瓶頸|利用率)[^？?]{0,8}(?:定義|怎麼算|怎麼定|是什麼|什麼意思|如何計算)",
     "Capacity utilization = allocated workload ÷ available capacity. The plan never allocates more than the capacity, so "
     "utilization cannot exceed 100%, neither for a plant-week nor on average; work that does not fit is recorded as "
     "Unmet_Workload (capacity shortfall). A bottleneck is a plant-week with a capacity shortfall: it runs at 100%. Close to "
     "100% without a shortfall is not a bottleneck.",
     "產能利用率＝已分配工作負荷 ÷ 可用產能。計畫不會分配超過可用產能的工作，因此單週或平均利用率都不會超過 100%；排不進去的工作記為 "
     "Unmet_Workload（產能缺口）。瓶頸是指有產能缺口的廠週，該週利用率為 100%；只是接近 100% 而沒有缺口，不算瓶頸。"),
    (r"換線|換模|換產|change[- ]?overs?|set-?up times?",
     "Changeover time: a plan without line data does not model changeovers; plant capacity is one weekly total and no "
     "changeover time is deducted. Only a plan with line data charges changeover hours. Read system_limitations to "
     "tell: if no limitation there mentions changeover, say clearly that this plan does not model changeovers and "
     "holds no changeover times.",
     "換線時間：沒有產線資料的計畫不會模擬換線，工廠產能只是每週一個總量，不扣除換線時間；只有含產線資料的計畫才會計入換線工時。請讀取 "
     "system_limitations 判斷：如果其中沒有任何一條提到 changeover，就要明確說明這份計畫沒有考慮換線，也沒有換線時間資料。"),
)


def plan_rules(question: str, language: str) -> list[str]:
    """The plan's rules on the topics the question mentions (static text, no Planning values)."""
    text = question if isinstance(question, str) else ""
    return [zh if language == "zh-TW" else en for pattern, en, zh in _RULES
            if re.search(pattern, text, re.IGNORECASE)]


# A question about what a term or rule means. It needs no current value of the metric it names (V2 C08.3).
_DEFINITION = re.compile(
    r"what (?:does|do|is|are) .{0,60}\b(?:mean|count|include|stand for|defined)|\bmeaning of\b|\bdefin(?:e|ition)"
    r"|how (?:is|are) .{0,60}\b(?:calculated|computed|defined|decided|set)\b|\bdiff(?:erence)? between\b"
    r"|是什麼意思|什麼意思|代表什麼|定義|怎麼算|如何計算|怎麼定|如何決定|規則是|差在哪", re.IGNORECASE)


def definition_question(question: str | None) -> bool:
    return isinstance(question, str) and bool(_DEFINITION.search(question))


def glossary(question: str, language: str) -> dict:
    """Static definitions, engine-verified formulas and units for the metrics a question
    mentions, plus concepts the plan does not contain.

    Contains no Planning values; the only digit is the static constant 100 in ratio
    unit descriptions, which ``static_number_text`` exposes to the no-tool check.
    """
    zh = language == "zh-TW"
    frame = parse_requested_frame(question)
    names: list[str] = []
    text = question if isinstance(question, str) else ""
    for _, pattern, _, fields in _SYNONYMS:
        if re.search(pattern, text, re.IGNORECASE) and fields[0] not in names:
            names.append(fields[0])
    for name in METRICS:
        if re.search(re.escape(name), text, re.IGNORECASE) and name not in names:
            names.append(name)
    if "In_Week_Fill_Rate" in names and "Demand_Fulfillment_Rate" not in names:
        names.insert(names.index("In_Week_Fill_Rate") + 1, "Demand_Fulfillment_Rate")  # Option C: both rates.
    entries = {}
    for name in names[:4]:
        spec = METRICS[name]
        text = (spec.zh + "：" + spec.definition_zh) if zh else (spec.en + ": " + spec.definition_en)
        rule = formula(name, language)
        if rule:
            text += ("公式：" + rule + "。") if zh else (" Formula: " + rule + ".")
        text += ("單位：" + unit_text(name, language) + "。") if zh else (" Unit: " + unit_text(name, language) + ".")
        entries[name] = text
    if frame["metric"] == "FILL_RATE":
        entries["note"] = ("fill rate 以當週即時滿足率回答；同時列出需求滿足率（含之後補交的積壓），並說明兩者差異。"
                           if zh else
                           "Answer fill rate with the in-week fill rate; also show the demand fulfillment rate "
                           "(which counts later backlog deliveries) and say how the two differ.")
    return {"metrics": entries, "rules": plan_rules(question, language),
            "not_in_plan": [pair[1] if zh else pair[0] for pair in UNAVAILABLE_CONCEPTS]}


def static_number_text(question: str, language: str) -> str:
    """Static glossary text whose numbers a no-tool concept answer may repeat."""
    static = glossary(question, language)
    return "\n".join([*static["metrics"].values(), *static["rules"]])


# --- Simplified Chinese (record only, Owner decision 2026-12-02) ----------------------
SIMPLIFIED_ONLY = frozenset(
    "这们个为产时会说对发应经动务实现进过还没让计划货运单输测满库减势额风险质项题门间关与从开机构"
    "负责将书长话记见观规级压齐断续积际数据资价购场厂线显变释议确认优")


def simplified_characters(text: str) -> tuple[str, ...]:
    """Simplified-only characters found in a Traditional Chinese answer (sorted, unique)."""
    return tuple(sorted({char for char in text if char in SIMPLIFIED_ONLY}))
