"""Offline tests of scripts/copilot_eval_lab.py: no model, no Codex process and no network."""
from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import socket
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from scripts import copilot_eval_lab as lab
from src.ai_copilot.cloud_question import CloudHTTPResponse


def reply(output, n):
    body = {"id": f"resp_{n}", "object": "response", "status": "completed", "model": lab.MODEL, "output": output,
            "usage": {"input_tokens": 100, "output_tokens": 20, "total_tokens": 120}}
    return CloudHTTPResponse(200, json.dumps(body).encode(), f"req_{n}")


class Model:
    """Reads the risk section, then answers with the total ending inventory. No network."""

    def __init__(self):
        self.count = 0

    def create(self, payload, *, api_key, timeout_seconds):
        self.count += 1
        items = json.loads(payload)["input"]
        outputs = [json.loads(i["output"]) for i in items if i.get("type") == "function_call_output"]
        if not outputs:
            return reply([{"type": "function_call", "call_id": f"call_{self.count}", "name": "read_planning_section",
                           "status": "completed", "arguments": json.dumps({"section": "risk_analysis"})}], self.count)
        first = outputs[0]["records"][0]
        answer = {"answer_status": "ANSWERED", "facts": [
            {"id": 1, "source_ref": first["source_ref"], "field": "Total_Ending_Inventory"}],
            "segments": [{"type": "FACT", "text": "Total ending inventory is 119 units in Baseline.", "fact_ids": [1]}]}
        return reply([{"type": "message", "role": "assistant", "status": "completed",
                       "content": [{"type": "output_text", "text": json.dumps(answer)}]}], self.count)


class RecordAndReplayTests(unittest.TestCase):
    def test_a_conversation_is_recorded_and_replayed_without_the_model(self):
        secret = "sk-secret-" + "x" * 40
        conversation = {"id": "T01", "role": "PLANNER", "turns": [{"text": "what is the total ending inventory?"},
                                                                 "and again, total ending inventory please?"]}
        with patch.object(socket.socket, "connect", side_effect=AssertionError("No network")):
            harness, review = lab._baseline()
            try:
                model = Model()
                recorded = lab.run_conversation(conversation, lambda _: lab.RecordingTransport(model), harness=harness,
                                                review=review, api_key=secret)
                self.assertEqual([r["outcome"] for r in recorded], ["ANSWERED"] * 2, recorded)
                stored = json.loads(json.dumps(recorded, default=str))
                self.assertNotIn(secret, json.dumps(stored))
                self.assertEqual(model.count, 4)
                by_id = {r["id"]: r for r in stored}
                again = lab.run_conversation(conversation, lambda t: lab.ReplayTransport(by_id[t]["exchanges"]),
                                             harness=harness, review=review)
                self.assertEqual(model.count, 4)
                for record in again:
                    self.assertEqual((record["outcome"], record["changed"], record["exhausted"]), ("ANSWERED", [], False))
                short = lab.run_conversation(conversation, lambda t: lab.ReplayTransport(by_id[t]["exchanges"][:1]),
                                             harness=harness, review=review)
                self.assertTrue(short[0]["exhausted"])
            finally:
                harness.close()

    def test_a_refused_question_is_remembered_as_in_the_web_app(self):  # C08.2
        class RefusedFirst(Model):
            asked = []

            def create(self, payload, *, api_key, timeout_seconds):
                user = next(json.loads(i["content"]) for i in json.loads(payload)["input"] if i.get("role") == "user")
                self.asked.append(user)
                answer = super().create(payload, api_key=api_key, timeout_seconds=timeout_seconds)
                if user["question"].startswith("Under demand surge"):  # A number that is not in the plan.
                    return CloudHTTPResponse(200, answer.body.replace(b"119 units", b"12.5 units"), answer.request_id)
                return answer

        harness, review = lab._baseline()
        try:
            model = RefusedFirst()
            conversation = {"id": "T03", "role": "PLANNER",
                            "turns": ["Under demand surge, what is the inventory?", "what is the total ending inventory?"]}
            results = lab.run_conversation(conversation, lambda _: model, harness=harness, review=review)
        finally:
            harness.close()
        self.assertEqual([r["outcome"] for r in results], ["REJECTED", "ANSWERED"])
        self.assertEqual(model.asked[-1]["conversation_history"], [
            {"question": conversation["turns"][0], "answer": "[No answer was given to this question.]"}])


class LongReasoningTests(unittest.TestCase):
    def test_a_reply_with_long_reasoning_is_read_and_a_larger_one_refused(self):  # S49.1
        class Padded(Model):
            def __init__(self, size):
                super().__init__()
                self.size = size

            def create(self, payload, **options):
                response = super().create(payload, **options)
                body = json.loads(response.body)
                if body["output"][0]["type"] == "message":  # Reasoning of a tool turn is sent back and has its own limit.
                    body["output"].insert(0, {"type": "reasoning", "id": "rs_1", "summary": [],
                                              "encrypted_content": "x" * self.size})
                return CloudHTTPResponse(200, json.dumps(body).encode(), response.request_id)
        harness, review = lab._baseline()
        try:
            for size, outcome in ((8_000 * 24, ("ANSWERED", None)), (400_000, ("REJECTED", "OUTPUT_LIMIT_EXCEEDED"))):
                conversation = {"id": "T01", "role": "PLANNER", "turns": ["what is the total ending inventory?"]}
                record = lab.run_conversation(conversation, lambda _: Padded(size), harness=harness, review=review)[0]
                self.assertEqual((record["outcome"], record.get("code")), outcome)
        finally:
            harness.close()


SCHEMA = {"type": "object", "properties": {"x": {"type": "string"}}, "required": ["x"], "additionalProperties": False}


def request(tools=(), form=None):
    return {"model": lab.MODEL, "instructions": "Rules.", "input": [{"role": "user", "content": "Question?"}],
            "tools": list(tools), "text": {"format": form or {"type": "text"}}}


class CodexTests(unittest.TestCase):
    TOOL = {"type": "function", "name": "read_planning_section", "parameters": {}}

    def ask(self, body, answer, *, returncode=0, events=()):
        calls = []

        def run(command, **options):
            calls.append((command, options, json.loads(Path(command[command.index("--output-schema") + 1]).read_text())))
            if returncode == 0:
                Path(command[command.index("--output-last-message") + 1]).write_text(json.dumps(answer))
            return subprocess.CompletedProcess(command, returncode, "\n".join(map(json.dumps, events)), "")
        transport = lab.CodexTransport(run)
        with patch.dict("os.environ", {"OPENAI_API_KEY": "sk-must-not-leak"}):
            response = transport.create(json.dumps(body).encode(), api_key="sk-must-not-leak", timeout_seconds=1)
        return json.loads(response.body), calls[0], transport

    def test_function_calls_and_isolation(self):
        arguments = json.dumps({"section": "risk_analysis"})
        data, (command, options, schema), transport = self.ask(
            request([self.TOOL]), {"function_calls": [{"name": "read_planning_section", "arguments": arguments}],
                                   "answer": None},
            events=[{"type": "item.completed", "item": {"type": "command_execution"}},
                    {"type": "turn.completed", "usage": {"input_tokens": 9}}])
        self.assertEqual((data["output"][0]["type"], data["output"][0]["arguments"]), ("function_call", arguments))
        self.assertRegex(data["output"][0]["call_id"], r"^call_[A-Za-z0-9_-]+$")
        self.assertNotIn("sk-must-not-leak", json.dumps([command, options["input"], options["env"]]))
        for option in ("read-only", "--ephemeral", "--ignore-user-config", "--ignore-rules"):
            self.assertIn(option, command)
        self.assertEqual(set(schema["required"]), {"function_calls", "answer"})
        self.assertEqual(command.count("--disable"), len(lab.CODEX_OFF))
        # Codex used a tool of its own, so the request was repeated once and both attempts are recorded.
        self.assertEqual(data["id"], "resp_codex2")
        self.assertEqual(transport.last_details["codex_repeated_after"]["codex_other_items"], ["command_execution"])

    def test_structured_answer_and_failure(self):
        form = {"type": "json_schema", "name": "n", "schema": SCHEMA, "strict": True}
        data, (_, _, schema), _ = self.ask(request(form=form), {"answer": {"x": "ok"}})
        self.assertEqual(json.loads(data["output"][0]["content"][0]["text"]), {"x": "ok"})
        self.assertEqual(schema["properties"]["answer"], SCHEMA)
        with self.assertRaises(ConnectionError):
            self.ask(request(), {}, returncode=1)


class GateTests(unittest.TestCase):
    def test_nothing_is_asked_without_the_exact_count_and_a_limit(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(lab, "_baseline", side_effect=AssertionError("started")):
            out = str(Path(folder, "e.json"))
            for extra in (["--engine", "codex"], ["--engine", "codex", "--confirm-questions", "119"],
                          ["--engine", "api", "--confirm-questions", "120"],
                          ["--engine", "api", "--confirm-questions", "120", "--usd-limit", "0.03"]):
                with (self.subTest(extra), patch.dict("os.environ", {"OPENAI_API_KEY": "sk-x"}),
                      contextlib.redirect_stdout(io.StringIO()) as printed):
                    self.assertEqual(lab.main(["ask", "--out", out, *extra]), 2)
                self.assertIn("Not started", printed.getvalue())
            self.assertFalse(Path(out).exists())


    def ask_api(self, limit, only, count, inner):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder, "e.json")
            with (patch.object(lab, "HTTPSResponsesTransport", return_value=inner),
                  patch.dict("os.environ", {"OPENAI_API_KEY": "sk-x" + "0" * 40}),
                  contextlib.redirect_stdout(io.StringIO()) as printed):
                code = lab.main(["ask", "--engine", "api", "--only", *only, "--confirm-questions", str(count),
                                 "--usd-limit", str(limit), "--out", str(out)])
            return code, json.loads(out.read_text()), printed.getvalue()

    def test_real_cost_is_recorded_and_the_limit_stops_the_run(self):
        code, evidence, _ = self.ask_api(1, ["S01", "S04"], 2, Model())
        self.assertEqual((code, len(evidence["results"])), (0, 2))
        self.assertEqual(evidence["cost"]["requests"], sum(r["cost"]["requests"] for r in evidence["results"].values()))
        self.assertGreater(evidence["cost"]["usd"], 0)
        # A lost reply has an unknown cost, so it counts as the ceiling of a whole question.
        broken = Model()
        broken.create = lambda *_, **__: (_ for _ in ()).throw(TimeoutError())
        code, evidence, printed = self.ask_api(0.05, ["S01", "S04", "S06"], 3, broken)
        self.assertEqual((code, len(evidence["results"])), (1, 1))
        self.assertGreaterEqual(evidence["cost"]["unknown"], 1)
        self.assertIn("spending limit", printed)

    def test_cost_uses_every_reported_price(self):
        body = json.dumps({"usage": {"input_tokens": 1_000_000, "output_tokens": 100_000, "input_tokens_details": {
            "cached_tokens": 400_000, "cache_write_tokens": 200_000}}})
        cost = lab.cost_of([{"body": body}, {"error": "TimeoutError"}])
        self.assertEqual((cost["usd"], cost["unknown"]), (0.119, 1))  # 0.04 + 0.004 + 0.025 + 0.05

    def test_part_of_a_conversation(self):
        chosen = lab.conversations(lab.BANK, ["C05:2", "S01"])
        self.assertEqual([(c["id"], len(c["turns"])) for c in chosen], [("S01", 1), ("C05", 2)])
        for wrong in (["C05:4"], ["C05:0"], ["X1"], ["C05", "C05:1"]):
            with self.subTest(wrong), self.assertRaises(SystemExit):
                lab.conversations(lab.BANK, wrong)


class DataCheckTests(unittest.TestCase):
    NAMES = {"Headlamp", "P1", "P3"}

    def check(self, fact, *records, **extra):
        return lab.check_fact({"fact": fact, **extra}, list(records), self.NAMES)

    def test_a_value_counts_only_for_the_right_product_and_metric(self):
        row = {"Plant_ID": "P3", "In_Week_Fill_Rate": 1.0, "Demand_Fulfillment_Rate": .9}
        self.assertEqual(self.check("P3 fulfillment rate", row, value=.9), "FOUND")
        self.assertEqual(self.check("P3 fulfillment rate", row, value=1.0), "MISSING")
        self.assertEqual(self.check("P1 fulfillment rate", row, value=.9), "MISSING")

    def test_differences_lists_and_texts(self):
        rows = [{"Product_Name": "Headlamp", "Ending_Backlog": 5.0}, {"Plant_ID": "P1", "Ending_Backlog": 2.0}]
        self.assertEqual(self.check("Increase of backlog", *rows, value=3.0), "DERIVED")
        self.assertEqual(self.check("Backlog", *rows, value=3.0), "MISSING")
        self.assertEqual(self.check("Top backlog", *rows, value=[["Headlamp", 5.0]]), "FOUND")
        self.assertEqual(self.check("Top backlog", *rows, value=[["Headlamp", 2.0]]), "MISSING")
        self.assertEqual(self.check("Weeks", {"Week_Dates": "2017-01-08, 2017-01-15"}, value=["2017-01-15"]), "FOUND")
        self.assertEqual(self.check("Rule", value="a long explanation"), "RULE_OR_JUDGEMENT")

    def test_simulations_are_read_from_the_scope(self):
        self.assertEqual(lab.what_ifs("what-if: plant P2 capacity x0.7, demand x1.0, all weeks"), [("P2", 1.0, .7)])
        self.assertEqual(lab.what_ifs("what-if: demand x1.3, capacity unchanged"), [("P1", 1.3, 1.0)])
        self.assertEqual(lab.what_ifs("Baseline"), [])


if __name__ == "__main__":
    unittest.main()
