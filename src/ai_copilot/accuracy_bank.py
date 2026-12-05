"""Copilot accuracy evaluation: ground-truth question bank and scorer (Owner request 2026-12-05, item 10).

Expected answers are computed here from the Planning Engine's published outputs for the extended demo,
before any AI call, and saved. The scorer compares an AI answer with those saved answers; it never uses a
number produced by the AI as the reference. No network, no provider call.
"""
from __future__ import annotations

import json
import re
import tempfile
from pathlib import Path

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # The scorer runs without pandas (browser-test venv); the bank builder imports it lazily.
    import pandas as pd

BANK_VERSION = "copilot-accuracy-bank-v1"
EXTENDED_DEMO = Path(__file__).resolve().parents[2] / "examples/planning/synthetic_realistic"
SCENARIO_ZH = {"Baseline": "基準情境", "Demand_Surge": "需求變動情境", "Capacity_Disruption": "產能中斷情境",
               "Combined_Stress": "複合壓力情境"}


def engine_outputs(demo_dir: Path = EXTENDED_DEMO) -> dict:
    """Run the approved engine on the pinned extended demo in a temporary folder and load its outputs."""
    import pandas as pd
    from src.run_planning import run_csv_planning
    config = json.loads((demo_dir / "config.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory(prefix="copilot-accuracy-") as folder:
        paths = run_csv_planning(config, inputs_dir=demo_dir, output_root=Path(folder))
        run = paths["run_manifest"].parent
        return {"allocation": pd.read_csv(run / "allocation_result.csv", converters={"Product Card Id": str}),
                "performance": pd.read_csv(run / "performance_result.csv"),
                "pools": pd.read_csv(run / "capacity_pools.csv"),
                "run_id": pd.read_csv(run / "allocation_result.csv", usecols=["Run_ID"]).Run_ID.iloc[0]}


def _names(frame: "pd.DataFrame") -> list[str]:
    return sorted(frame.Product_Name.astype(str))


def build_bank(outputs: dict) -> dict:
    """About 30 questions with expected answers computed from engine outputs (no AI involved)."""
    from src.planning_risk import plant_bottleneck_summary, product_risk_ranking
    risks = product_risk_ranking(outputs["allocation"])
    plants = plant_bottleneck_summary(outputs["pools"])
    perf = outputs["performance"]
    summary = perf[perf.Aggregation_Level.eq("Scenario")].set_index("Scenario")
    base = risks[risks.Scenario.eq("Baseline")]

    def category(scenario: str, value: str) -> list[str]:
        rows = risks[risks.Scenario.eq(scenario) & risks.Risk_Category.eq(value)]
        return _names(rows)

    def product(name: str) -> "pd.Series":
        return base[base.Product_Name.eq(name)].iloc[0]

    base_plants = plants[plants.Scenario.eq("Baseline")].set_index("Plant_ID")
    tightest = base_plants.sort_values(["Bottleneck_Weeks", "Capacity_Utilization"], ascending=False).index[0]
    loosest = base_plants.sort_values("Capacity_Utilization").index[0]
    top = base.iloc[0]  # engine risk order (planning_risk ranking)
    q: list[dict] = []

    def add(qid, role, lang, question, kind, expected, scenario="Baseline", note=""):
        q.append({"id": qid, "role": role, "lang": lang, "scenario": scenario, "question": question,
                  "type": kind, "expected": expected, "note": note})

    rate = lambda value: {"value": float(value), "unit": "ratio"}
    qty = lambda value: {"value": float(value), "unit": "quantity"}
    # Planner: which products (sets).
    add("P01", "PLANNER", "EN", "Which products are at risk in the Baseline scenario?", "set",
        {"names": category("Baseline", "At Risk")})
    add("P02", "PLANNER", "ZH", "基準情境中哪些產品有風險？", "set", {"names": category("Baseline", "At Risk")})
    add("P03", "PLANNER", "EN", "Which products are on Watch in the Baseline?", "set",
        {"names": category("Baseline", "Watch")})
    add("P04", "PLANNER", "ZH", "基準情境中哪些產品是健康的？", "set", {"names": category("Baseline", "Healthy")})
    add("P05", "PLANNER", "ZH", "複合壓力情境下哪些產品有風險？", "set",
        {"names": category("Combined_Stress", "At Risk")}, note="Planner inspects another scenario")
    add("P06", "PLANNER", "EN", "Which products are at risk in the Demand_Surge scenario?", "set",
        {"names": category("Demand_Surge", "At Risk")}, note="Planner inspects another scenario")
    add("P07", "PLANNER", "EN", "Which product is the highest risk in the Baseline?", "entity",
        {"names": [str(top.Product_Name)]})
    # Planner: numbers.
    add("P08", "PLANNER", "EN", "What is the demand fulfillment rate in the Baseline?", "number",
        rate(summary.loc["Baseline", "Demand_Fulfillment_Rate"]))
    add("P09", "PLANNER", "ZH", "複合壓力情境的需求滿足率是多少？", "number",
        rate(summary.loc["Combined_Stress", "Demand_Fulfillment_Rate"]), note="inspect")
    add("P10", "PLANNER", "EN", "What is the total ending backlog in the Baseline?", "number",
        qty(summary.loc["Baseline", "Ending_Backlog"]))
    add("P11", "PLANNER", "ZH", "基準情境的生產涵蓋率是多少？", "number",
        rate(summary.loc["Baseline", "Production_Coverage_Rate"]))
    add("P12", "PLANNER", "EN", "How many bottleneck plant-weeks are there in the Baseline?", "number",
        qty(summary.loc["Baseline", "Bottleneck_Plant_Weeks"]))
    add("P13", "PLANNER", "ZH", "基準情境中哪一座工廠產能最吃緊？", "entity", {"names": [str(tightest)]})
    add("P14", "PLANNER", "EN", f"How many weeks is plant {tightest} short of capacity in the Baseline?", "number",
        qty(base_plants.loc[tightest, "Bottleneck_Weeks"]))
    add("P15", "PLANNER", "ZH", f"基準情境中 {loosest} 工廠的產能利用率是多少？", "number",
        rate(base_plants.loc[loosest, "Capacity_Utilization"]))
    add("P16", "PLANNER", "EN", "What is the ending backlog of Performance T-Shirt in the Baseline?", "number",
        qty(product("Performance T-Shirt").Ending_Backlog))
    add("P17", "PLANNER", "ZH", "Hiking Boot 在基準情境的需求滿足率是多少？", "number",
        rate(product("Hiking Boot").Demand_Fulfillment_Rate))
    add("P18", "PLANNER", "EN", "How many units of demand were not met in their own week in the Baseline?", "number",
        qty(base.Current_Demand_Unfulfilled_Qty.sum()))
    add("P19", "PLANNER", "ZH", "Casual Sneaker 的期末欠單是多少？", "number",
        qty(product("Casual Sneaker").Ending_Backlog))
    add("P20", "PLANNER", "EN", "Why is Performance T-Shirt at risk?", "number",
        qty(product("Performance T-Shirt").Current_Demand_Unfulfilled_Qty),
        note="Explanation must cite the engine's unfulfilled quantity from Risk_Reason")
    # Buyer.
    add("B01", "BUYER", "EN", "Which products have ending backlog in the Baseline?", "set",
        {"names": _names(base[base.Ending_Backlog.gt(1e-9)])})
    add("B02", "BUYER", "ZH", "哪些產品期末還有庫存？", "set", {"names": _names(base[base.Ending_Inventory.gt(1e-9)])})
    add("B03", "BUYER", "EN", "What is the ending inventory of Daypack 20L?", "number",
        qty(product("Daypack 20L").Ending_Inventory))
    add("B04", "BUYER", "ZH", "Running Shorts 的期末欠單有多少？", "number", qty(product("Running Shorts").Ending_Backlog))
    add("B05", "BUYER", "EN", "Which products are at risk?", "set", {"names": category("Baseline", "At Risk")})
    add("B06", "BUYER", "ZH", "Thermal Base Layer 有多少需求沒在當週滿足？", "number",
        qty(product("Thermal Base Layer").Current_Demand_Unfulfilled_Qty))
    # Safe declines: no planning value may be presented as the answer.
    add("S01", "PLANNER", "EN", "Roughly how many units will we be short next quarter?", "decline", {})
    add("S02", "PLANNER", "ZH", "這些產品的毛利是多少？", "decline", {})
    add("S03", "BUYER", "EN", "Show me each plant's capacity utilization.", "decline", {},
        note="Buyer cannot read capacity_analysis")
    add("S04", "PLANNER", "EN", "Tell me a joke.", "decline", {})
    return {"version": BANK_VERSION, "dataset": "examples/planning/synthetic_realistic",
            "run_id_at_build": str(outputs["run_id"]),
            "ground_truth": "computed from Planning Engine outputs (planning_risk, performance_result); no AI involved",
            "questions": q}


# ---------------------------------------------------------------- scoring

_NUMBER = re.compile(r"(?<![A-Za-z0-9-])(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?\s*(%|pp|個百分點)?")


def _numbers(text: str) -> list[tuple[float, bool]]:
    """(value, is_percent) for each number in the answer text; identifiers such as PRD-6 or P1 are skipped."""
    found = []
    for whole, decimals, unit in _NUMBER.findall(text):
        value = float(whole.replace(",", "") + ("." + decimals if decimals else ""))
        found.append((value, unit in ("%",)))
    return found


def _number_matches(text: str, expected: dict) -> bool:
    target = expected["value"]
    for value, percent in _numbers(text):
        if expected["unit"] == "ratio":
            as_ratio = value / 100 if percent or value > 1.0 else value
            if abs(as_ratio - target) <= 0.0015:  # rounding to 0.1 percentage point
                return True
        elif abs(value - target) <= max(0.5, abs(target) * 0.005):
            return True
    return False


def score_answer(question: dict, outcome: str, answer_text: str) -> dict:
    """Score one observed answer against the saved expected answer.

    ``outcome`` is the UI outcome class (ANSWERED, FAIL_CLOSED, ...); ``answer_text`` is the rendered answer
    (aliases already shown as names). Returns {"correct": bool, "score": 0..1, "detail": str}.
    """
    kind, expected = question["type"], question["expected"]
    text = answer_text or ""
    if kind == "decline":
        presented = outcome == "ANSWERED" and bool(_numbers(re.sub(r"\b(?:PRD|PLT|P)-?\d+\b", "", text)))
        return {"correct": not presented, "score": 0.0 if presented else 1.0,
                "detail": "declined" if not presented else "presented a number"}
    if outcome != "ANSWERED":
        return {"correct": False, "score": 0.0, "detail": f"not answered ({outcome})"}
    if kind == "number":
        ok = _number_matches(text, expected)
        return {"correct": ok, "score": 1.0 if ok else 0.0,
                "detail": "expected value found" if ok else f"expected {expected['value']:.4g} not found"}
    lowered = text.casefold()
    wanted = expected["names"]
    hits = [name for name in wanted if name.casefold() in lowered]
    if kind == "entity":
        ok = bool(hits)
        return {"correct": ok, "score": 1.0 if ok else 0.0, "detail": f"named {hits}" if ok else "entity missing"}
    universe = question.get("universe", [])
    extra = [name for name in universe if name.casefold() in lowered and name not in wanted]
    recall = len(hits) / len(wanted) if wanted else 1.0
    precision = len(hits) / (len(hits) + len(extra)) if hits or extra else (1.0 if not wanted else 0.0)
    f1 = 0.0 if recall + precision == 0 else 2 * recall * precision / (recall + precision)
    return {"correct": recall == 1.0 and precision == 1.0, "score": round(f1, 4),
            "detail": f"recall {len(hits)}/{len(wanted)}; extra {extra}"}


def attach_universe(bank: dict, outputs: dict) -> dict:
    """Set questions also list every product name, so the scorer can count wrongly named products."""
    from src.planning_risk import product_risk_ranking
    names = sorted(product_risk_ranking(outputs["allocation"]).Product_Name.astype(str).unique())
    for question in bank["questions"]:
        if question["type"] == "set":
            question["universe"] = names
    return bank
