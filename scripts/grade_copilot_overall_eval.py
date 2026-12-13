"""Grading support for the Copilot overall evaluation (method: COPILOT_OVERALL_EVAL_METHOD.md §6-§7).

    packets  Write grading packets (question, earlier questions, answer key, captured answer) in batches for the
             two independent graders. Packets contain no grades and no outcome statistics.
    stats    Merge grader A, grader B and adjudication files into the evidence file and print the metrics:
             accuracy with Wilson and cluster-bootstrap 95 % intervals, secondary rates, Cohen's kappa, and the
             seeded Owner-audit sample.

    .venv312/bin/python3 scripts/grade_copilot_overall_eval.py packets --evidence E.json --out DIR --batches 2
    .venv312/bin/python3 scripts/grade_copilot_overall_eval.py stats --evidence E.json --a A.json --b B.json \
        --adjudication ADJ.json --demo-commit 32da9b3
Grade files are JSON objects {turn_id: {"verdict": ..., "wrong_number": bool, "reason": "..."}}.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import random

ROOT = Path(__file__).resolve().parents[1]
EVAL = ROOT / "docs/ai_copilot/real_ai_roadmap/stage_8/evaluation"
BANK = EVAL / "COPILOT_OVERALL_BANK_V2.json"
GOLD = EVAL / "COPILOT_OVERALL_GOLD_V2.json"
VERDICTS = ("CORRECT", "PARTIAL", "WRONG", "WRONG_DECLINE", "NO_ANSWER")
ANSWER_FIELDS = ("outcome", "answer_text", "recommendations", "status_badge", "whatif_inputs", "captions",
                 "sources", "reject_ref", "no_planning_data")


def turns(bank: dict):
    for conversation in bank["conversations"]:
        earlier = []
        for n, turn in enumerate(conversation["turns"], 1):
            yield f"{conversation['id']}.{n}", conversation, turn, list(earlier)
            earlier.append(turn["text"])


def packets(args) -> None:
    bank = json.loads(BANK.read_text(encoding="utf-8"))
    gold = json.loads(GOLD.read_text(encoding="utf-8"))["keys"]
    results = json.loads(Path(args.evidence).read_text(encoding="utf-8"))["results"]
    items = []
    for turn_id, conversation, turn, earlier in turns(bank):
        record = results.get(turn_id, {"outcome": "NOT_RUN"})
        items.append({"id": turn_id, "role": conversation["role"], "lang": conversation["lang"],
                      "category": turn["category"], "earlier_questions_in_conversation": earlier,
                      "question": turn["text"], "answer_key": gold[turn_id],
                      "captured_answer": {k: record.get(k) for k in ANSWER_FIELDS if record.get(k) is not None}})
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    size = math.ceil(len(items) / args.batches)
    for i in range(args.batches):
        part = items[i * size:(i + 1) * size]
        (out / f"packets_{i + 1}.json").write_text(json.dumps(part, ensure_ascii=False, indent=1) + "\n",
                                                   encoding="utf-8")
        print(f"packets_{i + 1}.json: {len(part)} turns ({part[0]['id']}..{part[-1]['id']})")


def wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return centre - half, centre + half


def cluster_bootstrap(clusters: list[list[int]], reps: int = 10000, seed: int = 20261212) -> tuple[float, float]:
    rng = random.Random(seed)
    stats = []
    for _ in range(reps):
        sample = [clusters[rng.randrange(len(clusters))] for _ in clusters]
        total = sum(len(c) for c in sample)
        stats.append(sum(sum(c) for c in sample) / total)
    stats.sort()
    return stats[int(0.025 * reps)], stats[int(0.975 * reps) - 1]


def kappa(a: list[str], b: list[str]) -> float:
    n = len(a)
    observed = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    expected = sum(ca[v] * cb[v] for v in set(a) | set(b)) / (n * n)
    return (observed - expected) / (1 - expected) if expected < 1 else 1.0


def stats(args) -> None:
    bank = json.loads(BANK.read_text(encoding="utf-8"))
    evidence_path = Path(args.evidence)
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    a = json.loads(Path(args.a).read_text(encoding="utf-8"))
    b = json.loads(Path(args.b).read_text(encoding="utf-8"))
    adjudication = json.loads(Path(args.adjudication).read_text(encoding="utf-8")) if args.adjudication else {}
    final, disagreements, clusters, meta = {}, [], {}, {}
    for turn_id, conversation, turn, _ in turns(bank):
        va, vb = a[turn_id]["verdict"], b[turn_id]["verdict"]
        assert va in VERDICTS and vb in VERDICTS, (turn_id, va, vb)
        if va == vb:
            chosen = dict(a[turn_id], source="graders agree")
        else:
            disagreements.append(turn_id)
            if turn_id not in adjudication:
                raise SystemExit(f"{turn_id}: graders disagree ({va} / {vb}) and no adjudication")
            chosen = dict(adjudication[turn_id], source=f"adjudicated (A {va}, B {vb})")
        final[turn_id] = chosen
        record = evidence["results"].setdefault(turn_id, {"outcome": "NOT_RUN"})
        record["grade"] = {"verdict": chosen["verdict"], "wrong_number": bool(chosen.get("wrong_number")),
                           "reason": chosen.get("reason"), "grader_a": a[turn_id], "grader_b": b[turn_id],
                           "decided_by": chosen["source"]}
        clusters.setdefault(conversation["id"], []).append(1 if chosen["verdict"] == "CORRECT" else 0)
        meta[turn_id] = {"role": conversation["role"], "lang": conversation["lang"], "category": turn["category"],
                         "follow_up": not turn_id.endswith(".1"),
                         "answerable": bool(json.loads(GOLD.read_text(encoding="utf-8"))["keys"][turn_id]
                                            ["expected_behavior"] != "DECLINE_NOT_IN_DATA")}
    n = len(final)
    verdicts = Counter(v["verdict"] for v in final.values())
    correct = verdicts["CORRECT"]
    w = wilson(correct, n)
    cb = cluster_bootstrap(list(clusters.values()))
    ids = list(final)
    k = kappa([a[i]["verdict"] for i in ids], [b[i]["verdict"] for i in ids])
    agree = sum(a[i]["verdict"] == b[i]["verdict"] for i in ids) / n

    def rate(sel):
        chosen = [i for i in ids if sel(i)]
        return (sum(final[i]["verdict"] == "CORRECT" for i in chosen), len(chosen))
    breakdown = {}
    for dim in ("category", "role", "lang", "follow_up", "answerable"):
        breakdown[dim] = {str(value): rate(lambda i, d=dim, v=value: meta[i][d] == v)
                          for value in sorted({m[dim] for m in meta.values()}, key=str)}
    unanswerable = [i for i in ids if not meta[i]["answerable"]]
    answerable = [i for i in ids if meta[i]["answerable"]]
    latencies = sorted(r["latency_seconds"] for r in evidence["results"].values()
                       if isinstance(r.get("latency_seconds"), (int, float)))
    seed = int(hashlib.sha256(args.demo_commit.encode()).hexdigest(), 16) % (2 ** 32)
    audit = sorted(random.Random(seed).sample(ids, 20), key=ids.index)
    summary = {
        "turns": n, "verdicts": dict(verdicts),
        "accuracy": correct / n, "accuracy_wilson_95": w, "accuracy_cluster_bootstrap_95": cb,
        "quoted_interval": max((w, cb), key=lambda x: x[1] - x[0]),
        "correct_or_partial": (correct + verdicts["PARTIAL"]) / n,
        "wrong_rate": verdicts["WRONG"] / n,
        "wrong_number_turns": sum(bool(v.get("wrong_number")) for v in final.values()),
        "unanswerable_correct": rate(lambda i: i in unanswerable),
        "wrong_decline_rate_on_answerable": sum(final[i]["verdict"] == "WRONG_DECLINE" for i in answerable) / len(answerable),
        "grader_agreement": agree, "cohen_kappa": k, "disagreements": disagreements,
        "breakdown_correct_of_n": breakdown,
        "latency_median_p90": (latencies[len(latencies) // 2], latencies[int(0.9 * len(latencies)) - 1]) if latencies else None,
        "owner_audit_sample_seed": f"sha256({args.demo_commit}) mod 2^32", "owner_audit_sample": audit,
    }
    evidence["grading_summary"] = summary
    evidence_path.write_text(json.dumps(evidence, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("packets")
    p.add_argument("--evidence", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--batches", type=int, default=2)
    s = sub.add_parser("stats")
    s.add_argument("--evidence", required=True)
    s.add_argument("--a", required=True)
    s.add_argument("--b", required=True)
    s.add_argument("--adjudication")
    s.add_argument("--demo-commit", required=True)
    args = parser.parse_args()
    packets(args) if args.command == "packets" else stats(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
