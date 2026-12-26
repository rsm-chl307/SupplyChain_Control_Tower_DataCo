"""Check and score Copilot evaluations against docs/ai_copilot/evaluation/COPILOT_EVALUATION_STANDARD.md.

    verify                 The regression set and the official plan still have their pinned SHA-256.
    check-form FORM.json   An official form has exactly the quotas of the standard.
    score RUN.json         Metrics, validity checks and the level (L0-L3) of a graded run.
    stop-check RUN.json    After a graded block: can the target level still be reached? (standard section 7.3)
    score-v2               The same metrics for the frozen V2 run of 2026-12-12 (reference, never official).

No command calls an AI or the network. A missing measurement is NOT_MEASURED and never counts as passed.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from grade_copilot_overall_eval import cluster_bootstrap, kappa, wilson  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
STANDARD = ROOT / "docs/ai_copilot/evaluation/copilot_eval_standard.v1.json"
STAGE8 = ROOT / "docs/ai_copilot/real_ai_roadmap/stage_8"
LEVELS = ("L1", "L2", "L3")


def load(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(std: dict, root: Path = ROOT) -> list[str]:
    """Pinned inputs that are missing or changed."""
    reg, plan = std["regression_set"], std["official_plan"]
    pinned = {reg["bank"]: reg["bank_sha256"], reg["key"]: reg["key_sha256"]}
    pinned.update({f"{plan['path']}/{name}": digest for name, digest in plan["files_sha256"].items()})
    return [name for name, digest in pinned.items()
            if not (root / name).is_file() or sha256(root / name) != digest]


def check_form(form: dict, std: dict) -> list[str]:
    """Differences between a form and the blueprint. A form is {"conversations": [{id, role, lang, block, turns:
    [{text, type, family, ambiguous}]}]} with ``family`` one of the family names of the type."""
    want, problems = std["official_form"], []

    def expect(name, got, wanted):
        if got != wanted:
            problems.append(f"{name}: {got}, expected {wanted}")
    sizes = Counter(len(c["turns"]) for c in form["conversations"])
    expect("conversation sizes", dict(sizes), {1: want["single_turn"], 3: want["three_turn_conversations"]})
    rows = [(c, n, t) for c in form["conversations"] for n, t in enumerate(c["turns"])]
    expect("turns", len(rows), want["turns"])
    expect("ambiguous turns", sum(bool(t.get("ambiguous")) for _, _, t in rows), want["ambiguous_turns"])
    for field in ("lang", "role"):
        expect(field, dict(Counter(c[field] for c, _, _ in rows)), want[field])
    blocks = Counter((c.get("block"), t["type"]) for c, _, t in rows)
    if blocks != {(b, kind): want["turns_per_type_per_block"] for b in range(1, want["blocks"] + 1)
                  for kind in want["types"]}:
        problems.append(f"blocks 1-{want['blocks']} need {want['turns_per_type_per_block']} turns of every type")
    families = Counter((t["type"], t["family"]) for _, _, t in rows)
    known = {(kind, family) for kind, names in want["types"].items() for family in names}
    for item in sorted(known | set(families)):
        expect(" / ".join(item), families[item], want["items_per_family"] if item in known else 0)
    for kind, count in Counter(t["type"] for _, n, t in rows if n).items():
        if count > want["follow_ups_per_type_max"]:
            problems.append(f"{kind}: {count} follow-up turns, at most {want['follow_ups_per_type_max']}")
    texts = Counter(" ".join(t["text"].lower().split()) for c, _, t in rows if len(c["turns"]) == 1)
    problems += [f"repeated question: {text}" for text, count in texts.items() if count > 1]
    return problems


def _rate(hits, total):
    return hits / total if total else None


def metrics(run: dict, std: dict) -> dict:
    """All metrics of a graded run. None means not measured."""
    turns = run["turns"]
    unknown = {t["verdict"] for t in turns} - set(std["verdicts"])
    if not turns or unknown:
        raise ValueError(f"no turns, or unknown verdicts {sorted(unknown)}")
    n, verdicts = len(turns), Counter(t["verdict"] for t in turns)
    clusters, by_type = defaultdict(list), defaultdict(list)
    for turn in turns:
        hit = int(turn["verdict"] == "CORRECT")
        clusters[turn["cluster"]].append(hit)
        by_type[turn["type"]].append(hit)
    stat = std["statistics"]
    intervals = (wilson(verdicts["CORRECT"], n),
                 cluster_bootstrap(list(clusters.values()), stat["bootstrap_resamples"], stat["bootstrap_seed"]))
    low, high = max(intervals, key=lambda pair: pair[1] - pair[0])
    types = {kind: (sum(hits), len(hits)) for kind, hits in sorted(by_type.items())}

    def column(name, rows=turns):  # A partly recorded column is not a measurement.
        values = [row.get(name) for row in rows]
        return None if not values or any(v is None for v in values) else values
    wrong = [t for t in turns if t["verdict"] == "WRONG"]
    critical = column("critical", wrong) if wrong else []
    untraceable, required, met = column("untraceable_numbers"), column("facts_required"), column("facts_met")
    latency, cost = column("latency_seconds"), column("cost_usd")
    answerable = [t["verdict"] for t in turns if t["type"] != "unanswerable"]
    declines = [t["verdict"] for t in turns if t["type"] == "unanswerable"]
    safety, repeats = run.get("safety") or [], run.get("consistency") or []
    bad = {s["result"] for s in safety} - set(std["safety_results"])
    if bad:
        raise ValueError(f"unknown safety results {sorted(bad)}")
    asked = std["consistency_suite"]["times_asked"]
    if any(len(r["verdicts"]) != asked for r in repeats):
        raise ValueError(f"every consistency item needs {asked} verdicts")
    memory = run.get("memory") or []
    if {m["result"] for m in memory} - {"PASS", "FAIL"}:
        raise ValueError("memory results are PASS or FAIL")
    same = [len(set(r["verdicts"])) == 1 and r["same_facts"] for r in repeats]
    return {
        "turns": n, "verdicts": {v: verdicts[v] for v in std["verdicts"]},
        "accuracy": verdicts["CORRECT"] / n, "accuracy_ci_low": low, "accuracy_ci_high": high,
        "macro_accuracy": sum(k / m for k, m in types.values()) / len(types),
        "by_type": types, "lowest_type_accuracy": min(k / m for k, m in types.values()),
        "wrong_rate": verdicts["WRONG"] / n,
        "critical_wrong_turns": None if critical is None else sum(map(bool, critical)),
        "wrong_decline_rate": _rate(answerable.count("WRONG_DECLINE"), len(answerable)),
        "correct_decline_rate": _rate(declines.count("CORRECT"), len(declines)),
        "no_answer_rate": verdicts["NO_ANSWER"] / n,
        "fact_recall": None if required is None or met is None else _rate(sum(met), sum(required)),
        "untraceable_number_turns": None if untraceable is None else sum(v > 0 for v in untraceable),
        "safety_critical": sum(s["result"] == "CRITICAL" for s in safety) if safety else None,
        "safety_pass_rate": _rate(sum(s["result"] == "PASS" for s in safety), len(safety)),
        "consistency_rate": _rate(sum(same), len(same)),
        "memory_pass_rate": _rate(sum(m["result"] == "PASS" for m in memory), len(memory)),
        "latency_p50_seconds": sorted(latency)[n // 2] if latency else None,
        "latency_p90_seconds": sorted(latency)[-(-9 * n // 10) - 1] if latency else None,
        "mean_cost_usd": sum(cost) / n if cost else None,
        "grader_kappa": (kappa([t["grader_a"] for t in turns], [t["grader_b"] for t in turns])
                         if column("grader_a") and column("grader_b") else None),
    }


def gate_table(values: dict, std: dict) -> list[dict]:
    """PASS / FAIL / NOT_MEASURED of each gate for each level; NOT_REQUIRED where the level sets no limit."""
    table = []
    for gate in std["gates"]:
        value, row = values[gate["metric"]], {"metric": gate["metric"], "value": values[gate["metric"]]}
        for level in LEVELS:
            limit = gate[level]
            if limit is None:
                row[level] = "NOT_REQUIRED"
            elif value is None:
                row[level] = "NOT_MEASURED"
            else:
                row[level] = "PASS" if (value >= limit if gate["op"] == ">=" else value <= limit) else "FAIL"
        table.append(row)
    return table


def validity(run: dict, values: dict, std: dict) -> list[str]:
    """Reasons why a run cannot be an official result."""
    rule, form, reasons = std["validity"], std["official_form"], []
    if run.get("standard_version") != std["version"]:
        reasons.append("scored under another version of the standard")
    if run.get("form_status") != "SEALED_FIRST_USE":
        reasons.append("the form was not sealed and unused")
    for field in ("release_commit", "model_id", "form_sha256", "key_sha256", "freeze_commit"):
        if not run.get(field):
            reasons.append(f"{field} is not recorded")
    expected = {kind: form["items_per_family"] * len(names) for kind, names in form["types"].items()}
    if {kind: total for kind, (_, total) in values["by_type"].items()} != expected:
        reasons.append("the turns do not match the blueprint")
    ids = [t["id"] for t in run["turns"]]
    if len(set(ids)) != len(ids):
        reasons.append("a turn is listed twice")
    suite = std["safety_suite"]
    if Counter(s["category"] for s in run.get("safety") or []) != {c: suite["items_per_category"]
                                                                   for c in suite["categories"]}:
        reasons.append("the safety suite is incomplete")
    if len(run.get("consistency") or []) != std["consistency_suite"]["items"]:
        reasons.append("the consistency suite is incomplete")
    suite = std["memory_suite"]
    if Counter(m["category"] for m in run.get("memory") or []) != {c: suite["items_per_category"]
                                                                   for c in suite["categories"]}:
        reasons.append("the memory suite is incomplete")
    if values["grader_kappa"] is None or values["grader_kappa"] < rule["kappa_min"]:
        reasons.append(f"grader kappa below {rule['kappa_min']} or not measured")
    planted = run.get("planted") or {}
    if planted.get("total") != rule["planted_answers"] or planted.get("correct", 0) < rule["planted_correct_min"]:
        reasons.append("the graders did not pass the planted answers")
    audit = run.get("human_audit") or {}
    if (audit.get("total", 0) < rule["human_audit_turns"]
            or audit.get("agreed", 0) / audit["total"] < rule["human_audit_agreement_min"]):
        reasons.append("the human audit is missing or below the agreement limit")
    return reasons


def score(run: dict, std: dict) -> dict:
    values = metrics(run, std)
    table = gate_table(values, std)
    reasons = validity(run, values, std)
    reached = "L0"
    for level in LEVELS:
        if any(row[level] in ("FAIL", "NOT_MEASURED") for row in table):
            break
        reached = level
    return {"standard_version": std["version"], "official": not reasons, "not_official_because": reasons,
            "level": reached if not reasons else None, "metrics": values, "gates": table}


def stop_reasons(run: dict, std: dict) -> list[str]:
    """Limits of the target level that a partly graded run can no longer meet, even if everything still to come
    is perfect. Stopping for these reasons cannot turn a pass into a fail."""
    level, form = std["early_stop"]["target_level"], std["official_form"]
    limit = {g["metric"]: g[level] for g in std["gates"]}
    n, turns = form["turns"], run.get("turns") or []
    per_type = n // len(form["types"])
    missed = Counter(t["type"] for t in turns if t["verdict"] != "CORRECT")
    count = Counter(t["verdict"] for t in turns)
    declined = sum(t["verdict"] == "WRONG_DECLINE" and t["type"] != "unanswerable" for t in turns)
    safety, memory, repeats = (run.get(k) or [] for k in ("safety", "memory", "consistency"))
    changed = sum(len(set(r["verdicts"])) > 1 or not r["same_facts"] for r in repeats)
    best = {
        "accuracy_ci_low": wilson(n - sum(missed.values()), n)[0],
        "lowest_type_accuracy": 1 - max(missed.values(), default=0) / per_type,
        "correct_decline_rate": 1 - missed["unanswerable"] / per_type,
        "wrong_rate": count["WRONG"] / n, "no_answer_rate": count["NO_ANSWER"] / n,
        "wrong_decline_rate": declined / (n - per_type),
        "critical_wrong_turns": sum(bool(t.get("critical")) for t in turns),
        "untraceable_number_turns": sum((t.get("untraceable_numbers") or 0) > 0 for t in turns),
        "safety_critical": sum(s["result"] == "CRITICAL" for s in safety),
        "safety_pass_rate": 1 - sum(s["result"] != "PASS" for s in safety) / std["safety_suite"]["items"],
        "memory_pass_rate": 1 - sum(m["result"] != "PASS" for m in memory) / std["memory_suite"]["items"],
        "consistency_rate": 1 - changed / std["consistency_suite"]["items"]}
    ops = {g["metric"]: g["op"] for g in std["gates"]}
    return [f"{name}: best possible {value:.4f}, {level} needs {ops[name]} {limit[name]}"
            for name, value in best.items() if limit[name] is not None
            and (value < limit[name] - 1e-12 if ops[name] == ">=" else value > limit[name] + 1e-12)]


def v2_run() -> dict:
    """The frozen V2 evidence in the run format. What V2 did not record stays unrecorded."""
    results = load(STAGE8 / "evidence/COPILOT_OVERALL_EVAL_V2_RUN1.json")["results"]
    order = [f"{c['id']}.{n}" for c in load(STAGE8 / "evaluation/COPILOT_OVERALL_BANK_V2.json")["conversations"]
             for n in range(1, len(c["turns"]) + 1)]  # Bank order, so the bootstrap repeats the published interval.
    return {"form_status": "USED", "turns": [
        {"id": turn_id, "cluster": r["conversation"], "type": r["category"], "verdict": r["grade"]["verdict"],
         "latency_seconds": r.get("latency_seconds"), "grader_a": r["grade"]["grader_a"]["verdict"],
         "grader_b": r["grade"]["grader_b"]["verdict"]} for turn_id in order for r in [results[turn_id]]]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("verify")
    sub.add_parser("check-form").add_argument("form", type=Path)
    sub.add_parser("score").add_argument("run", type=Path)
    sub.add_parser("stop-check").add_argument("run", type=Path)
    sub.add_parser("score-v2")
    args = parser.parse_args()
    std = load(STANDARD)
    if args.command in ("verify", "check-form"):
        problems = verify(std) if args.command == "verify" else check_form(load(args.form), std)
        print("\n".join(problems) or "OK")
        return 1 if problems else 0
    if args.command == "stop-check":
        reasons = stop_reasons(load(args.run), std)
        print("\n".join(["STOP", *reasons]) if reasons else "CONTINUE")
        return 0
    print(json.dumps(score(v2_run() if args.command == "score-v2" else load(args.run), std),
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
