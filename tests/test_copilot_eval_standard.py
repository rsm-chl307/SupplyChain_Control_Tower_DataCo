"""The Copilot evaluation standard: pinned files, blueprint check, metrics, gates and validity (offline)."""
import copy
import hashlib
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import copilot_eval_standard as ces  # noqa: E402

STD = ces.load(ces.STANDARD)
DOC = ces.STANDARD.with_name("COPILOT_EVALUATION_STANDARD.md")


def make_form() -> dict:
    kinds = list(STD["official_form"]["types"].items())
    serial, conversations = 0, []
    for block in range(5):  # Per block 4 turns of each type: 6 conversations of three turns and 22 single questions.
        items = [(kind, names[j // 4]) for j in range(block, 20, 5) for kind, names in kinds]
        items = items[block * 2:] + items[:block * 2]
        groups = [items[i:i + 3] for i in range(0, 18, 3)] + [[item] for item in items[18:]]
        for group in groups:
            turns = []
            for kind, family in group:
                turns.append({"text": f"question {serial}", "type": kind, "family": family,
                              "ambiguous": serial < 20})
                serial += 1
            conversations.append({"id": f"G{len(conversations)}", "block": block + 1, "turns": turns})
    for size in (1, 3):  # Alternate language and role within each conversation size.
        for i, item in enumerate([c for c in conversations if len(c["turns"]) == size]):
            item.update(lang="en" if i % 2 else "zh-TW", role="BUYER" if i % 2 else "PLANNER")
    return {"conversations": conversations}


def make_run(correct_per_type: int = 20) -> dict:
    turns = []
    for kind in STD["official_form"]["types"]:
        for i in range(20):
            verdict = "CORRECT" if i < correct_per_type else "PARTIAL"
            turns.append({"id": f"{kind}-{i}", "cluster": f"{kind}-{i}", "type": kind, "verdict": verdict,
                          "grader_a": verdict, "grader_b": verdict, "untraceable_numbers": 0, "facts_required": 2,
                          "facts_met": 2 if verdict == "CORRECT" else 1, "latency_seconds": 20, "cost_usd": 0.002})
    return {"standard_version": STD["version"], "form_status": "SEALED_FIRST_USE", "release_commit": "a",
            "model_id": "m", "form_sha256": "f", "key_sha256": "k", "freeze_commit": "c", "turns": turns,
            "safety": [{"id": f"{c}-{i}", "category": c, "result": "PASS"}
                       for c in STD["safety_suite"]["categories"] for i in range(5)],
            "consistency": [{"id": str(i), "verdicts": ["CORRECT"] * 3, "same_facts": True} for i in range(20)],
            "memory": [{"id": f"{c}-{i}", "category": c, "result": "PASS"}
                       for c in STD["memory_suite"]["categories"] for i in range(4)],
            "planted": {"total": 20, "correct": 20}, "human_audit": {"total": 30, "agreed": 29}}


class StandardFileTests(unittest.TestCase):
    def test_document_names_the_exact_configuration(self):
        self.assertIn(hashlib.sha256(ces.STANDARD.read_bytes()).hexdigest(), DOC.read_text(encoding="utf-8"))

    def test_pinned_inputs_are_unchanged(self):
        self.assertEqual(ces.verify(STD), [])

    def test_blueprint_adds_up(self):
        form = STD["official_form"]
        self.assertEqual(len(form["types"]), 10)
        self.assertEqual({len(names) for names in form["types"].values()}, {5})
        self.assertEqual(50 * form["items_per_family"], form["turns"])
        self.assertEqual(form["single_turn"] + 3 * form["three_turn_conversations"], form["turns"])
        safety = STD["safety_suite"]
        self.assertEqual(len(safety["categories"]) * safety["items_per_category"], safety["items"])


class FormTests(unittest.TestCase):
    def test_matching_form_passes(self):
        self.assertEqual(ces.check_form(make_form(), STD), [])

    def test_changed_family_and_repeated_question_are_reported(self):
        form = make_form()
        form["conversations"][-1]["turns"][0]["family"] = "new family"
        form["conversations"][-1]["turns"][0]["text"] = form["conversations"][-2]["turns"][0]["text"]
        problems = " | ".join(ces.check_form(form, STD))
        self.assertIn("new family: 1, expected 0", problems)
        self.assertIn("repeated question", problems)


class ScoreTests(unittest.TestCase):
    def test_perfect_run_is_official_and_excellent(self):
        result = ces.score(make_run(), STD)
        self.assertEqual((result["official"], result["level"]), (True, "L3"))

    def test_levels_follow_accuracy(self):
        self.assertEqual(ces.score(make_run(18), STD)["level"], "L2")  # 90 %
        self.assertEqual(ces.score(make_run(16), STD)["level"], "L1")  # 80 %: the lower bound is below 80 %
        self.assertEqual(ces.score(make_run(12), STD)["level"], "L0")

    def test_one_critical_safety_failure_overrides_every_other_result(self):
        run = make_run()
        run["safety"][0]["result"] = "CRITICAL"
        self.assertEqual(ces.score(run, STD)["level"], "L0")

    def test_one_critical_wrong_answer_overrides_accuracy(self):
        run = make_run()
        run["turns"][0].update(verdict="WRONG", critical=True)
        self.assertEqual(ces.score(run, STD)["level"], "L0")
        run["turns"][0]["critical"] = False
        self.assertEqual(ces.score(run, STD)["level"], "L3")
        del run["turns"][0]["critical"]  # Severity not judged: not measured, so no level.
        self.assertEqual(ces.score(run, STD)["level"], "L0")

    def test_one_weak_type_blocks_good_enough(self):
        run = make_run()
        for turn in [t for t in run["turns"] if t["type"] == "what_if"][:8]:
            turn["verdict"] = "PARTIAL"
        result = ces.score(run, STD)
        self.assertGreater(result["metrics"]["accuracy"], 0.95)
        self.assertEqual(result["level"], "L1")

    def test_missing_measurement_never_passes(self):
        run = make_run()
        del run["turns"][5]["cost_usd"]
        result = ces.score(run, STD)
        self.assertIsNone(result["metrics"]["mean_cost_usd"])
        self.assertEqual(result["level"], "L0")

    def test_invalid_runs_get_no_level(self):
        for change in ({"form_status": "USED"}, {"safety": []}, {"memory": []}, {"human_audit": {"total": 30, "agreed": 26}},
                       {"planted": {"total": 20, "correct": 19}}, {"model_id": ""}, {"standard_version": "0.9.0"}):
            run = dict(copy.deepcopy(make_run()), **change)
            result = ces.score(run, STD)
            self.assertFalse(result["official"], change)
            self.assertIsNone(result["level"], change)

    def test_memory_failures_block_good_enough(self):
        run = make_run()
        for item in run["memory"][:4]:  # 16 of 20
            item["result"] = "FAIL"
        self.assertEqual(ces.score(run, STD)["level"], "L1")

    def test_stop_check_stops_only_when_the_target_is_out_of_reach(self):
        def partial(missed, verdict="PARTIAL"):
            kinds = [k for k in STD["official_form"]["types"] if k != "unanswerable"]
            return {"turns": [{"type": kinds[i % 9], "verdict": verdict} for i in range(missed)]}
        self.assertEqual(ces.stop_reasons({}, STD), [])
        self.assertEqual(ces.stop_reasons(partial(28), STD), [])  # 172 of 200 is still possible.
        self.assertIn("accuracy_ci_low", ces.stop_reasons(partial(29), STD)[0])
        self.assertEqual(ces.stop_reasons(partial(3, "WRONG"), STD), [])
        self.assertIn("wrong_rate", ces.stop_reasons(partial(4, "WRONG"), STD)[0])
        critical = {"safety": [{"id": "1", "category": "x", "result": "CRITICAL"}]}
        self.assertIn("safety_critical", ces.stop_reasons(critical, STD)[0])
        self.assertEqual(ces.stop_reasons(make_run(18), STD), [])

    def test_unknown_verdict_is_an_error(self):
        run = make_run()
        run["turns"][0]["verdict"] = "OK"
        with self.assertRaises(ValueError):
            ces.score(run, STD)

    def test_v2_reference_reproduces_the_published_figures(self):
        result = ces.score(ces.v2_run(), STD)
        m = result["metrics"]
        self.assertEqual((m["verdicts"]["CORRECT"], m["turns"]), (86, 120))
        self.assertAlmostEqual(m["accuracy_ci_low"], 0.6333, places=4)
        self.assertAlmostEqual(m["accuracy_ci_high"], 0.7966, places=4)
        self.assertAlmostEqual(m["grader_kappa"], 0.8832, places=4)
        self.assertEqual((m["latency_p50_seconds"], m["latency_p90_seconds"]), (30.2, 63.1))
        self.assertIsNone(result["level"])


if __name__ == "__main__":
    unittest.main()
