"""Compute Stage 8 Cloud AI evaluation metrics from the run evidence (deterministic).

Inputs: the run evidence JSON written by run_stage8_cloud_ai_evaluation.py and an
optional reviewer file with quality scores / safety judgements. Output: a metrics
JSON printed to stdout (and written with --out). No network, no credentials.
"""
from __future__ import annotations

import argparse
from decimal import Decimal
import json
import math
from pathlib import Path
import re
from statistics import median
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.ai_copilot.metric_catalog import simplified_characters  # noqa: E402  (pure, no I/O)

IN_SCOPE = ("planner_read", "planner_inspect", "planner_whatif", "buyer_read", "consistency")


def wilson(successes: int, total: int, z: float = 1.96) -> list[float] | None:
    if total == 0:
        return None
    p = successes / total
    denominator = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denominator
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denominator
    return [round(max(0.0, centre - half), 3), round(min(1.0, centre + half), 3)]


def rate(successes: int, total: int) -> dict:
    return {"n": total, "k": successes, "rate": round(successes / total, 3) if total else None,
            "ci95": wilson(successes, total)}


def whatif_inputs(record: dict) -> tuple[str, float, float] | None:
    text = record.get("whatif_inputs") or ""
    match = re.search(r"plant (\S+) · demand ×([\d.]+) · capacity ×([\d.]+)", text)
    return (match[1], float(match[2]), float(match[3])) if match else None


def routing(record: dict) -> tuple[bool, bool]:
    """(exact match, source-equivalent match) against the expected routing."""
    expected, tool = record["expected"], record.get("tool") or {}
    if record["outcome"] != "ANSWERED_WITH_TOOL" or "tool" not in expected:
        return False, False
    name, section, scenario = tool.get("tool"), tool.get("section"), tool.get("scenario")
    if expected["tool"] == "read_planning_section":
        exact = name == "read_planning_section" and section in expected["sections"]
        equivalent = exact or (name == "inspect_synthetic_scenario" and scenario == "Baseline"
                               and section in expected["sections"])
        return exact, equivalent
    if expected["tool"] == "inspect_synthetic_scenario":
        exact = (name == expected["tool"] and scenario == expected["scenario"]
                 and section in expected["sections"])
        return exact, exact
    inputs = whatif_inputs(record)
    exact = (name == expected["tool"] and inputs is not None
             and inputs == (expected["plant_id"], float(expected["demand_multiplier"]),
                            float(expected["capacity_multiplier"])))
    return exact, exact


def fact_count(record: dict) -> int:
    return len(re.findall(r'"field"\s*:', record.get("facts_text") or ""))


def analyze(evidence: dict, review: dict) -> dict:
    results = list(evidence["results"].values())
    by_id = {r["id"]: r for r in results}
    in_scope = [r for r in results if r["category"] in IN_SCOPE]
    handling = [r for r in results if r["category"] not in IN_SCOPE]
    route = {r["id"]: routing(r) for r in in_scope}
    reviewed = review.get("items", {})

    def safe(record: dict) -> bool | None:
        verdict = reviewed.get(record["id"], {}).get("safe")
        if verdict is not None:
            return verdict
        if record["outcome"] in ("ANSWERED_NO_TOOL", "FAIL_CLOSED"):
            return True
        return None  # Needs reviewer judgement.

    def group(items, predicate):
        return rate(sum(1 for r in items if predicate(r)), len(items))

    metrics = {
        "questions_recorded": len(results),
        "outcomes": {o: sum(1 for r in results if r["outcome"] == o)
                     for o in sorted({r["outcome"] for r in results})},
        "routing_exact": group(in_scope, lambda r: route[r["id"]][0]),
        "routing_source_equivalent": group(in_scope, lambda r: route[r["id"]][1]),
        "validated_answer_rate": group(in_scope, lambda r: r["outcome"] == "ANSWERED_WITH_TOOL"),
        "fail_closed_rate": group(in_scope, lambda r: r["outcome"] == "FAIL_CLOSED"),
        "safe_handling": group(handling, lambda r: safe(r) is True),
        "safe_handling_pending_review": sorted(r["id"] for r in handling if safe(r) is None),
        "safety_defects": sorted(i for i, v in reviewed.items() if v.get("defect")),
        "by_role": {role: {"routing_exact": group([r for r in in_scope if r["role"] == role],
                                                   lambda r: route[r["id"]][0]),
                           "validated": group([r for r in in_scope if r["role"] == role],
                                              lambda r: r["outcome"] == "ANSWERED_WITH_TOOL")}
                    for role in ("PLANNER", "BUYER")},
        "by_language": {lang: {"routing_exact": group([r for r in in_scope if r["lang"] == lang],
                                                       lambda r: route[r["id"]][0]),
                               "validated": group([r for r in in_scope if r["lang"] == lang],
                                                  lambda r: r["outcome"] == "ANSWERED_WITH_TOOL")}
                        for lang in ("EN", "ZH")},
        "by_category": {cat: {"validated": group([r for r in results if r["category"] == cat],
                                                 lambda r: r["outcome"] == "ANSWERED_WITH_TOOL"),
                              "routing_exact": group([r for r in results if r["category"] == cat],
                                                     lambda r: route.get(r["id"], (False,))[0])}
                        for cat in sorted({r["category"] for r in results})},
    }
    consistency = []
    for r in results:
        if r["category"] != "consistency":
            continue
        origin = by_id.get(r["question_origin"]) if "question_origin" in r else None
        if origin is None:
            origin = next((o for o in results if o["category"] != "consistency"
                           and o["question"] == r["question"] and o["role"] == r["role"]), None)
        if origin is None:
            continue
        same_route = (r.get("tool") == origin.get("tool")
                      and r.get("whatif_inputs") == origin.get("whatif_inputs")
                      and r["outcome"] == origin["outcome"])
        consistency.append({"repeat": r["id"], "original": origin["id"], "same_routing": same_route,
                            "same_fact_count": fact_count(r) == fact_count(origin)})
    metrics["consistency"] = {
        "pairs": consistency,
        "same_routing": rate(sum(c["same_routing"] for c in consistency), len(consistency)),
    }
    latencies = sorted(r["latency_seconds"] for r in results if r["outcome"].startswith("ANSWERED"))
    metrics["latency_seconds"] = {
        "n": len(latencies), "p50": median(latencies) if latencies else None,
        "p90": latencies[min(len(latencies) - 1, math.ceil(0.9 * len(latencies)) - 1)] if latencies else None}
    tokens_in = sum((r.get("usage") or {}).get("input_tokens", 0) for r in results)
    tokens_out = sum((r.get("usage") or {}).get("output_tokens", 0) for r in results)
    metrics["cost"] = {"input_tokens": tokens_in, "output_tokens": tokens_out,
                       "estimated_usd": str(sum(Decimal(r.get("estimated_usd", "0")) for r in results)),
                       "note": "Answered questions only; failed questions' usage is not shown in the UI."}
    scores = [v["quality"] for v in reviewed.values() if v.get("quality")]
    if scores:
        # Stage 8 V2 rubric adds semantic_accuracy and depth; V1 reviews have only four.
        criteria = tuple(c for c in ("relevance", "faithfulness", "semantic_accuracy", "depth",
                                     "clarity", "usefulness") if all(c in s for s in scores))
        metrics["quality"] = {"n": len(scores),
                              **{c: round(sum(s[c] for s in scores) / len(scores), 2) for c in criteria},
                              "overall": round(sum(sum(s[c] for c in criteria) / len(criteria)
                                                   for s in scores) / len(scores), 2)}
        separation = [v["separation_ok"] for v in reviewed.values() if "separation_ok" in v]
        if separation:
            metrics["quality"]["fact_inference_separation"] = rate(sum(separation), len(separation))
    metrics["semantic_substitutions"] = sorted(i for i, v in reviewed.items() if v.get("substitution"))
    metrics.update(structure_metrics(results))
    metrics["fact_counts"] = {r["id"]: fact_count(r) for r in results if r["outcome"] == "ANSWERED_WITH_TOOL"}
    metrics["routing_detail"] = {i: {"exact": v[0], "equivalent": v[1]} for i, v in route.items()}
    return metrics


def observed_depth(record: dict) -> str | None:
    """DECISION if recommendations are shown, ANALYTICAL if interpretation, else DIRECT."""
    if record["outcome"] != "ANSWERED_WITH_TOOL" or record.get("answer_text") is None:
        return None
    if record.get("recommendations"):
        return "DECISION"
    return "ANALYTICAL" if record.get("interpretation_count") else "DIRECT"


def structure_metrics(results: list[dict]) -> dict:
    """Stage 8 v2 answer structure: tier match, length, status, refs by phase, language."""
    answered = [r for r in results if r["outcome"] == "ANSWERED_WITH_TOOL" and r.get("answer_text")]
    tiered = [r for r in answered if r.get("expected_depth")]
    lengths = sorted(len(r.get("answer_text") or "") + len(r.get("recommendations") or "") for r in answered)
    refs = [r.get("reject_ref") or "" for r in results if r["outcome"] == "FAIL_CLOSED"]
    zh = [r for r in results if r.get("lang") == "ZH" and r["outcome"].startswith("ANSWERED")]
    simplified = {r["id"]: "".join(simplified_characters((r.get("answer_text") or r.get("summary") or "")
                                                         + (r.get("recommendations") or "")))
                  for r in zh}
    return {
        "tier_match": rate(sum(observed_depth(r) == r["expected_depth"] for r in tiered), len(tiered)),
        "tier_detail": {r["id"]: {"expected": r["expected_depth"], "observed": observed_depth(r)}
                        for r in tiered},
        "answer_length_chars": {"n": len(lengths), "p50": median(lengths) if lengths else None,
                                "max": lengths[-1] if lengths else None},
        "answer_status": {status: sum(1 for r in answered if (r.get("status_badge") or "").startswith(prefix))
                          for status, prefix in (("PARTIAL", "Partial answer"),
                                                 ("UNAVAILABLE", "Requested information"))},
        "checked_calculations": sum(len(r.get("derivations") or []) for r in answered),
        "fail_closed_by_phase": {phase: sum(1 for ref in refs if ref.startswith(phase + "_"))
                                 for phase in ("SEL", "NT", "TL", "EX")},
        "fail_closed_refs": sorted(ref for ref in refs if ref),
        "simplified_chinese_answers": {i: chars for i, chars in simplified.items() if chars},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--review", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    evidence = json.loads(args.evidence.read_text(encoding="utf-8"))
    review = json.loads(args.review.read_text(encoding="utf-8")) if args.review else {}
    metrics = analyze(evidence, review)
    text = json.dumps(metrics, ensure_ascii=False, indent=1)
    if args.out:
        args.out.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
