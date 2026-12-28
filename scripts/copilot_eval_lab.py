"""Development tools for the Copilot evaluation (docs/ai_copilot/evaluation/COPILOT_IMPROVEMENT_PLAYBOOK.md).

    data-check  free: are the facts of the answer key in what the Copilot's tools return?
    replay      free: send recorded model replies through the current code (validator, retry, display)
    ask         asks the model, through the Codex CLI or the API, and records every raw reply

``ask`` changes nothing in the Copilot: the tool loop, number checks, retry and memory are the product's own; only the
transport is replaced. It refuses to start unless ``--confirm-questions`` equals the number of questions, and the API
engine also needs ``--usd-limit``. Results of the Codex engine are for development and are never an accuracy figure.
No key, password or access token is written to the evidence.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.ai_brief.workflow import prepare_brief  # noqa: E402
from src.ai_copilot.cloud_access import authenticate_ai_access, password_verifier  # noqa: E402
from src.ai_copilot.cloud_ai_service import CloudAIRejected, CloudAIService  # noqa: E402
from src.ai_copilot.cloud_question import CloudHTTPResponse, HTTPSResponsesTransport  # noqa: E402
from src.ai_copilot.local_tool_contracts import LocalToolRejected  # noqa: E402
from src.ai_copilot.local_tool_gateway import LocalPlanningToolGateway  # noqa: E402
from src.ai_copilot.metric_catalog import glossary  # noqa: E402
from src.ai_copilot.stage6_local_validation import reply_language  # noqa: E402
from src.synthetic_context import SyntheticHarness  # noqa: E402

EVAL = ROOT / "docs/ai_copilot/real_ai_roadmap/stage_8/evaluation"
BANK, KEY = EVAL / "COPILOT_OVERALL_BANK_V2.json", EVAL / "COPILOT_OVERALL_GOLD_V2_1.json"
MODEL = "gpt-6-luna"
QUESTION_CEILING_USD = 0.04  # The app's own reservation limit per question: an upper bound, not an estimate.
# Standard prices per million tokens, read on the model page on 2026-12-26. Check them again before a later run.
PRICES_USD = {"input": 0.10, "cached": 0.01, "cache_write": 0.125, "output": 0.50}
CODEX_TIMEOUT_SECONDS = 240
# Codex's own tools, connected apps and helpers. They are not part of the Copilot, so they are switched off.
CODEX_OFF = ("apps", "browser_use", "browser_use_external", "browser_use_full_cdp_access", "code_mode_host",
             "computer_use", "daemon_auto_start", "goals", "hooks", "image_generation", "in_app_browser",
             "multi_agent", "plugins", "remote_plugin", "shell_tool", "skill_mcp_dependency_install", "tool_suggest",
             "unified_exec", "view_image", "workspace_dependencies")


# --- Recording and replay ------------------------------------------------------------------------
def fingerprint(payload: bytes) -> dict[str, str]:
    """Hashes of the parts of a request, without the random context ID, to see what changed between two runs."""
    body = json.loads(re.sub(rb"ctx-[A-Za-z0-9_-]+", b"ctx", payload))
    return {name: hashlib.sha256(json.dumps(body.get(name), sort_keys=True).encode()).hexdigest()[:16]
            for name in ("instructions", "input", "tools")}


class RecordingTransport:
    """Passes each request on and keeps the raw reply. The API key is never stored."""

    def __init__(self, inner):
        self.inner, self.exchanges = inner, []

    def create(self, payload, *, api_key, timeout_seconds):
        try:
            response = self.inner.create(payload, api_key=api_key, timeout_seconds=timeout_seconds)
        except Exception as exc:  # A lost reply may still be billed, so the attempt is part of the evidence.
            self.exchanges.append({"request": fingerprint(payload), "error": type(exc).__name__})
            raise
        self.exchanges.append({"request": fingerprint(payload), "status_code": response.status_code,
                               "body": response.body.decode("utf-8", "replace"), "request_id": response.request_id,
                               **getattr(self.inner, "last_details", {})})
        return response


class ReplayTransport:
    """Returns recorded replies in order. ``changed`` lists the parts of a request that differ from the recording;
    ``exhausted`` is set when the current code wants a reply that was never recorded."""

    def __init__(self, exchanges):
        self.exchanges, self.position = exchanges, 0
        self.changed, self.exhausted = set(), False

    def create(self, payload, *, api_key, timeout_seconds):
        if self.position >= len(self.exchanges):
            self.exhausted = True
            raise ConnectionError("no recorded reply left")
        recorded = self.exchanges[self.position]
        self.position += 1
        now = fingerprint(payload)
        self.changed |= {name for name, digest in recorded["request"].items() if now[name] != digest}
        if "error" in recorded:
            raise (TimeoutError if "imeout" in recorded["error"] else ConnectionError)("recorded failure")
        return CloudHTTPResponse(recorded["status_code"], recorded["body"].encode(), recorded["request_id"])


def cost_of(exchanges: list[dict]) -> dict:
    """Cost of the recorded API replies from the token counts the provider reported, at ``PRICES_USD``.

    ``unknown`` counts attempts without a token count (timeout, error). Their cost is not known, so it is never
    shown as zero; the spending guard assumes the ceiling of a whole question for each.
    """
    total = {"requests": len(exchanges), "input": 0, "cached": 0, "cache_write": 0, "output": 0, "unknown": 0}
    for exchange in exchanges:
        try:
            usage = json.loads(exchange["body"])["usage"]
            details = usage.get("input_tokens_details") or {}
            total["input"] += usage["input_tokens"]
            total["output"] += usage["output_tokens"]
            total["cached"] += details.get("cached_tokens") or 0
            total["cache_write"] += details.get("cache_write_tokens") or 0
        except (KeyError, TypeError, ValueError):
            total["unknown"] += 1
    plain = total["input"] - total["cached"] - total["cache_write"]
    usd = (plain * PRICES_USD["input"] + sum(total[n] * PRICES_USD[n] for n in ("cached", "cache_write", "output"))) / 1e6
    return {**total, "usd": round(usd, 6)}


# --- Codex adapter ---------------------------------------------------------------------------------
_CALLS = {"type": "array", "maxItems": 8, "items": {
    "type": "object", "additionalProperties": False, "required": ["name", "arguments"],
    "properties": {"name": {"type": "string"},
                   "arguments": {"type": "string", "description": "The arguments as a JSON object in a string."}}}}


def codex_schema(body: dict) -> dict:
    """The reply shape Codex must return: function calls, or the answer in the format the request asks for."""
    form = body["text"]["format"]
    answer = form["schema"] if form["type"] == "json_schema" else {"type": "string"}
    if not body["tools"]:
        return {"type": "object", "additionalProperties": False, "required": ["answer"], "properties": {"answer": answer}}
    return {"type": "object", "additionalProperties": False, "required": ["function_calls", "answer"],
            "properties": {"function_calls": _CALLS, "answer": {"anyOf": [answer, {"type": "null"}]}}}


def codex_prompt(body: dict) -> str:
    parts = ["Act as the language model behind an API. Everything you need is in this message. Do not run commands, "
             "read files, search the web or use any tool of your own: they are switched off.", "# INSTRUCTIONS\n" + body["instructions"]]
    if body["tools"]:
        parts.append("# FUNCTIONS (called by the application, not by you)\n" + json.dumps(body["tools"], ensure_ascii=False)
                     + "\nTo call functions, list them in function_calls and set answer to null. To answer, leave "
                       "function_calls empty and fill answer.")
    lines = []
    for item in body["input"]:
        if item.get("type") == "function_call":
            lines.append(f"[you called {item['name']} as {item['call_id']}] {item['arguments']}")
        elif item.get("type") == "function_call_output":
            lines.append(f"[result of {item['call_id']}] {item['output']}")
        elif item.get("role"):
            lines.append(f"[{item['role']}] {item['content']}")
    return "\n\n".join([*parts, "# INPUT\n" + "\n".join(lines)])


class CodexTransport:
    """Answers a Responses API request with ``codex exec`` (ChatGPT sign-in), in an empty read-only folder."""

    def __init__(self, run=subprocess.run):
        self._run, self._count, self.last_details = run, 0, {}

    def create(self, payload, *, api_key, timeout_seconds):
        response = self._create(payload)
        # Codex used a tool of its own: not comparable, so once more. "exec" is switched off and returns nothing.
        if set(self.last_details["codex_other_items"]) - {"tool_call:exec"}:
            first = self.last_details
            response = self._create(payload)
            self.last_details["codex_repeated_after"] = first
        return response

    def _create(self, payload):
        body = json.loads(payload)
        self._count += 1
        # No API key may reach Codex: with one it could bill the API instead of the ChatGPT plan.
        env = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "CODEX_HOME", "LANG", "TERM")}
        with tempfile.TemporaryDirectory(prefix="copilot-codex-") as folder:
            work, schema, out = Path(folder, "empty"), Path(folder, "schema.json"), Path(folder, "answer.json")
            work.mkdir()
            schema.write_text(json.dumps(codex_schema(body)), encoding="utf-8")
            started = time.monotonic()
            try:
                done = self._run(["codex", "exec", "--model", body["model"], "--sandbox", "read-only", "--ephemeral",
                                  "--ignore-user-config", "--ignore-rules", "--skip-git-repo-check", "--json",
                                  "--config", 'approval_policy="never"', "--config", 'web_search="disabled"',
                                  *(part for name in CODEX_OFF for part in ("--disable", name)),
                                  "--cd", str(work), "--output-schema", str(schema),
                                  "--output-last-message", str(out), "-"],
                                 input=codex_prompt(body), text=True, capture_output=True, env=env,
                                 timeout=CODEX_TIMEOUT_SECONDS)
            except subprocess.TimeoutExpired:
                raise TimeoutError("codex") from None
            if done.returncode != 0 or not out.is_file():
                raise ConnectionError("codex failed: " + (done.stderr or "")[-300:])
            reply = json.loads(out.read_text(encoding="utf-8"))
        events = [json.loads(line) for line in done.stdout.splitlines() if line.startswith("{")]
        kinds = {":".join(filter(None, (e["item"].get("type"), e["item"].get("tool")))) for e in events
                 if isinstance(e.get("item"), dict)}
        self.last_details = {"codex_seconds": round(time.monotonic() - started, 1),
                             "codex_usage": next((e["usage"] for e in reversed(events) if "usage" in e), None),
                             # Anything else means Codex used a tool of its own; the reply is then not comparable.
                             "codex_other_items": sorted(k for k in kinds if k not in ("agent_message", "reasoning", "error"))}
        if reply.get("function_calls"):
            output = [{"type": "function_call", "id": f"fc_{self._count}_{n}", "call_id": f"call_cx{self._count}_{n}",
                       "status": "completed", "name": c["name"], "arguments": c["arguments"]}
                      for n, c in enumerate(reply["function_calls"])]
        else:
            answer = reply.get("answer")
            text = answer if isinstance(answer, str) else json.dumps(answer, ensure_ascii=False)
            output = [{"type": "message", "role": "assistant", "status": "completed",
                       "content": [{"type": "output_text", "text": text}]}]
        # Codex counts its own instructions, so the loop gets a size estimate; the real count is in the details.
        sizes = [max(1, len(payload) // 4), max(1, len(json.dumps(output)) // 4)]
        data = {"id": f"resp_codex{self._count}", "object": "response", "status": "completed", "model": body["model"],
                "output": output, "usage": {"input_tokens": sizes[0], "output_tokens": sizes[1],
                                            "total_tokens": sum(sizes)}}
        return CloudHTTPResponse(200, json.dumps(data).encode(), f"req_codex{self._count}")


# --- Asking ------------------------------------------------------------------------------------------
def conversations(bank: Path, only: list[str] | None) -> list[dict]:
    """The chosen conversations. ``only`` takes conversation IDs, because a follow-up needs its earlier questions;
    ``C05:2`` asks only the first two questions of C05."""
    every = {c["id"]: c for c in json.loads(bank.read_text(encoding="utf-8"))["conversations"]}
    if not only:
        return list(every.values())
    turns = {name.partition(":")[0]: name.partition(":")[2] for name in only}
    wrong = [n for n, t in turns.items()
             if n not in every or (t and not (t.isdigit() and 1 <= int(t) <= len(every[n]["turns"])))]
    if wrong or len(turns) != len(only):
        raise SystemExit("unknown or repeated conversations, or a wrong number of questions: " + ", ".join(sorted(wrong)))
    return [{**c, "turns": c["turns"][:int(turns[n] or len(c["turns"]))]} for n, c in every.items() if n in turns]


def _settings(api_key: str) -> tuple[dict, str]:
    """In-process access settings with a throw-away password; prices only feed the app's own spending guard."""
    password, salt = os.urandom(16).hex(), os.urandom(32)
    return {"AI_ACCESS_SALT_HEX": salt.hex(), "AI_ACCESS_SCRYPT_HEX": password_verifier(password, salt).hex(),
            "AI_REAL_PROVIDER_ENABLED": True, "AI_MODEL_ID": MODEL, "AI_PRICE_MODEL_ID": MODEL,
            "AI_PRICE_INPUT_USD_PER_MILLION": "0.10", "AI_PRICE_OUTPUT_USD_PER_MILLION": "0.50",
            "AI_SESSION_ESTIMATED_USD_LIMIT": "0.35", "OPENAI_API_KEY": api_key}, password


def run_conversation(conversation: dict, make_transport, *, harness, review, api_key="sk-unused-" + "0" * 40,
                     may_ask=lambda results: True) -> list[dict]:
    """Ask the turns in order with the product's own loop and memory (last three questions sent)."""
    from api.copilot import view
    settings, password = _settings(api_key)
    service, session, clock, history, results = CloudAIService(), {}, time.time(), [], []
    if not authenticate_ai_access(password, settings, session, now=clock):
        raise RuntimeError("access setup failed")
    for number, turn in enumerate(conversation["turns"], 1):
        if not may_ask(results):
            break
        turn_id, question = f"{conversation['id']}.{number}", turn["text"] if isinstance(turn, dict) else turn
        transport = make_transport(turn_id)
        started = time.monotonic()
        record = {"id": turn_id, "question": question, "role": conversation["role"]}
        try:
            answer = service.ask_with_tools(session, settings, review, harness, conversation["role"], question,
                                            transport=transport, prior_turns=tuple((item["question"], item["summary"]) for item in history),
                                            now=clock + number)
        except CloudAIRejected as exc:
            record.update(outcome="REJECTED", code=exc.code, ref=exc.ref)
            if exc.code not in view.NOT_SENT_CODES:
                history = view.remember(history, question)
        else:
            record.update(outcome="ANSWERED", answer=view.answer_payload(answer, review))
            history = view.remember(history, question, answer.answer)
        record["seconds"] = round(time.monotonic() - started, 1)
        for name in ("exchanges", "exhausted"):
            if hasattr(transport, name):
                record[name] = getattr(transport, name)
        if hasattr(transport, "changed"):
            record["changed"] = sorted(transport.changed)
        results.append(record)
    return results


def _baseline():
    harness = SyntheticHarness(fixture_id="extended_v1")
    return harness, prepare_brief(harness, harness.issue("Baseline"), profile="copilot").review


def _save(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf-8")


def ask(args) -> int:
    chosen = conversations(args.bank, args.only)
    count = sum(len(c["turns"]) for c in chosen)
    if args.confirm_questions != count:
        print(f"Not started: this asks {count} questions through {args.engine}. After the Owner has agreed, repeat with "
              f"--confirm-questions {count}.")
        return 2
    key = os.environ.get("OPENAI_API_KEY", "")
    if args.engine == "api":
        if not key or args.usd_limit is None or args.usd_limit < QUESTION_CEILING_USD:
            print(f"Not started: the API engine needs OPENAI_API_KEY and --usd-limit of at least {QUESTION_CEILING_USD}.")
            return 2
    if args.out.exists():
        print("Not started: the evidence file exists already.")
        return 2
    evidence = {"engine": args.engine, "model": MODEL, "bank": args.bank.name, "development_only": args.engine == "codex",
                "started_at_utc": datetime.now(timezone.utc).isoformat(), "results": {}}
    if args.engine == "api":
        evidence.update(usd_limit=args.usd_limit, prices_usd_per_million=PRICES_USD)
    harness, review = _baseline()
    failures = 0

    def spent(records) -> dict:
        return cost_of([e for r in records for e in r["exchanges"]])

    def within_limit(new_records) -> bool:
        """Ask only if the question fits under the limit even at the app's own ceiling."""
        if args.engine != "api":
            return True
        cost = spent([*evidence["results"].values(), *new_records])
        return cost["usd"] + (cost["unknown"] + 1) * QUESTION_CEILING_USD <= args.usd_limit

    try:
        for conversation in chosen:
            inner = HTTPSResponsesTransport() if args.engine == "api" else CodexTransport()
            extra = {"api_key": key} if args.engine == "api" else {}
            for record in run_conversation(conversation, lambda _: RecordingTransport(inner), harness=harness,
                                           review=review, may_ask=within_limit, **extra):
                if args.engine == "api":
                    record["cost"] = spent([record])
                evidence["results"][record["id"]] = record
                print(record["id"], record["outcome"], record.get("code", ""), record["seconds"],
                      f"US${record['cost']['usd']:.5f}" if "cost" in record else "", flush=True)
                failures = failures + 1 if str(record.get("code", "")).startswith("PROVIDER") else 0
            if args.engine == "api":
                evidence["cost"] = spent(evidence["results"].values())
            _save(args.out, evidence)
            if not within_limit([]) and len(evidence["results"]) < count:
                print("Stopped: the next question might pass the spending limit.")
                return 1
            if failures >= 3:
                print("Stopped: three provider errors in a row.")
                return 1
    finally:
        harness.close()
    return 0


def replay(args) -> int:
    recorded = json.loads(args.evidence.read_text(encoding="utf-8"))["results"]
    every = json.loads(args.bank.read_text(encoding="utf-8"))["conversations"]
    chosen = [{**c, "turns": c["turns"][:sum(t.startswith(c["id"] + ".") for t in recorded)]} for c in every]
    chosen = [c for c in chosen if c["turns"]]
    harness, review = _baseline()
    results = {}
    try:
        for conversation in chosen:
            for record in run_conversation(
                    conversation, lambda t: ReplayTransport(recorded.get(t, {}).get("exchanges", [])),
                    harness=harness, review=review):
                before = recorded.get(record["id"], {}).get("outcome")
                results[record["id"]] = record
                print(record["id"], before, "->", "NEEDS_NEW_REPLY" if record["exhausted"] else record["outcome"],
                      record.get("ref", "") or "", "changed: " + ",".join(record["changed"]) if record["changed"] else "")
    finally:
        harness.close()
    if args.out:
        _save(args.out, {"replay_of": args.evidence.name, "results": results})
    return 0


# --- Data check ----------------------------------------------------------------------------------------
SCENARIOS = ("Baseline", "Demand_Surge", "Capacity_Disruption", "Combined_Stress")
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def what_ifs(text: str) -> list[tuple[str, float, float]]:
    """(plant, demand, capacity) of the simulations named in the key's scope, e.g. 'P1 capacity x0.6, demand x1.0'."""
    found = []
    for part in re.split(r"[;()]", text):
        demand = re.search(r"demand x(\d(?:\.\d+)?)", part)
        plant = re.search(r"\b(P[123])\b(?: capacity)? x(\d(?:\.\d+)?)", part)
        if demand or plant:
            found.append((plant[1] if plant else "P1", float(demand[1]) if demand else 1.0,
                          float(plant[2]) if plant else 1.0))
    return found


def _same(expected, actual) -> bool:
    if isinstance(expected, bool) or isinstance(actual, bool):
        return expected is actual
    if isinstance(expected, (int, float)):
        return isinstance(actual, (int, float)) and abs(expected - actual) <= max(6e-5, abs(expected) * 1e-6)
    return isinstance(actual, str) and (expected == actual or (bool(_DATE.fullmatch(expected))
                                                               and expected in actual.split(", ")))


# The metric a fact names -> what the field name must contain. Without this, 1.0 or 0 matches some unrelated field.
_FIELD_HINTS = ((r"\b(?:fulfil?lment|fill)\b", "Fulfillment_Rate"), (r"inventory|stock", "Inventory"), (r"backlog", "Backlog"),
                (r"utili[sz]ation", "Utilization"), (r"unmet workload", "Unmet_Workload"), (r"production", "Production"),
                (r"unfulfilled|not delivered|shortfall qty", "Unfulfilled"), (r"\bdemand,", "Demand"),
                (r"remaining workload", "Remaining"), (r"priorit", "Priority"),
                (r"bottleneck|weeks at 100", "Bottleneck"))
_DIFFERENCE = re.compile(r"increase|differen|drop|lower|change", re.IGNORECASE)


def _hints(text: str) -> list[str]:
    return [field for pattern, field in _FIELD_HINTS if re.search(pattern, text, re.IGNORECASE)]


def _in_record(items, record: dict, hints: list[str]) -> bool:
    def usable(item, field):
        return isinstance(item, str) or not hints or any(h in field for h in hints)
    return all(any(_same(item, value) and usable(item, field) for field, value in record.items()) for item in items)


def check_fact(fact: dict, records: list[dict], names: set[str]) -> str:
    """FOUND (in one record together with the named product or plant), DERIVED (difference of two values of the same
    field), RULE_OR_JUDGEMENT (text that code cannot compare) or MISSING (to be read by a person)."""
    value, about = fact.get("value"), [n for n in sorted(names) if re.search(rf"\b{re.escape(n)}\b", fact["fact"])]
    if isinstance(value, dict):
        rows = [[k, *(v if isinstance(v, list) else [v])] for k, v in value.items()]
        rows = [[item for item in row if item not in SCENARIOS] + about for row in rows]
    elif isinstance(value, list):
        rows = [row if isinstance(row, list) else [row] for row in value]
        if len(about) == 1:
            rows = [row + about for row in rows]
    else:
        rows = [[value] + (about if len(about) == 1 else [])]
    rows = [[i for i in row if i is not None] for row in rows]
    if not rows or value is None or value in ("yes", "no") or any(isinstance(i, bool) or (isinstance(i, str) and i not in names and " " in i
                                                               and i != "At Risk") for row in rows for i in row):
        return "RULE_OR_JUDGEMENT"
    hints = _hints(fact["fact"])
    if all(any(_in_record(row, r, hints) for r in records) for row in rows):
        return "FOUND"
    if isinstance(value, (int, float)) and _DIFFERENCE.search(fact["fact"]):
        target = abs(value) / (100 if fact.get("unit") == "pp" else 1)
        for field in {k for r in records for k, v in r.items() if type(v) in (int, float)}:
            numbers = sorted({r[field] for r in records if type(r.get(field)) in (int, float)})
            if any(abs(b - a - target) <= max(6e-5, target * 1e-5) for a in numbers for b in numbers):
                return "DERIVED"
    return "MISSING"


def _plan_of(key: dict) -> tuple[str, tuple[str, ...], list[tuple[str, float, float]]]:
    """The text that names products, the scenarios to read and the simulations to run for one key."""
    facts = [f for reading in key["readings"] for f in reading["required_facts"]]
    text = " ".join([key["scope"], key["question"], *(json.dumps(f, ensure_ascii=False) for f in facts)])
    simulated = what_ifs(key["scope"])
    named = tuple(s for s in SCENARIOS if s in text)
    if not simulated and (not named or (named == ("Baseline",) and "Baseline" not in key["scope"])):
        named = SCENARIOS  # The key names no scenario of its own, for example "Increase vs Baseline".
    return text, named, simulated


def _evidence(source) -> tuple[object, list[tuple[str | None, dict]]]:
    """All tool records of one scenario (name) or one group of simulations: (product read or simulation, values)."""
    keys = json.loads(KEY.read_text(encoding="utf-8"))["keys"]
    alias = {f"PLT-{n}": f"P{n}" for n in (1, 2, 3)}
    harness, review = _baseline()
    gateway = LocalPlanningToolGateway(review, role="PLANNER", harness=harness, copilot=True)

    def tool(name: str, **arguments) -> list[dict]:
        try:
            result = gateway.execute({"type": "function_call", "name": name, "arguments": json.dumps(arguments),
                                      "call_id": "call_check"}).result
        except LocalToolRejected as exc:
            if exc.code != "NO_MATCHING_RECORDS":
                raise
            return []
        return [{k: alias.get(v, v) if isinstance(v, str) else v for k, v in r["values"].items()}
                for r in result["records"]]

    try:
        if not isinstance(source, str):
            return source, [(what_if, row) for what_if in source for row in tool(
                "simulate_synthetic_what_if", plant_id=f"PLT-{what_if[0][1]}", demand_multiplier=what_if[1],
                capacity_multiplier=what_if[2])]
        name, base = (("read_planning_section", {}) if source == "Baseline" else
                      ("inspect_synthetic_scenario", {"scenario": source}))
        rows = [(None, row) for section in ("service_analysis", "risk_analysis", "capacity_analysis")
                for row in tool(name, section=section, limit=64, **base)]
        plans = [_plan_of(key) for key in keys.values()]
        products = {row["Product_Name"] for _, row in rows if "Product_Name" in row}
        for product in sorted(p for p in products if any(p in text and source in named for text, named, _ in plans)):
            rows += [(product, row) for row in tool(name, section="inventory_analysis", product_id=product, **base)]
        return source, rows
    finally:
        harness.close()


def _check_turn(turn_id: str, key: dict, evidence: dict) -> dict:
    text, named, simulated = _plan_of(key)
    records = [row for s in named for product, row in evidence[s] if product is None or product in text]
    records += [row for what_if in simulated for row in evidence[what_if]]
    names = {row["Product_Name"] for s in SCENARIOS for _, row in evidence[s] if "Product_Name" in row} | {"P1", "P2", "P3"}
    help_text = glossary(key["question"], reply_language(key["question"]))
    return {"id": turn_id, "question": key["question"], "expected": key["expected_behavior"],
            "readings": [{f["fact"]: check_fact(f, records, names) for f in r["required_facts"]} for r in key["readings"]],
            "rules": len(help_text["rules"]), "metrics": len(help_text["metrics"])}


def data_check(args) -> int:
    keys = json.loads(KEY.read_text(encoding="utf-8"))["keys"]
    ids = [i for i in keys if not args.only or i in args.only or i.split(".")[0] in args.only]
    with ProcessPoolExecutor(args.workers) as pool:
        runs = sorted({w for i in ids for w in _plan_of(keys[i])[2]})
        sources = [*SCENARIOS, *(g for g in (tuple(runs[n::4]) for n in range(4)) if g)]
        evidence: dict = {}
        for source, rows in pool.map(_evidence, sources):
            if isinstance(source, str):
                evidence[source] = rows
            for what_if, row in rows if not isinstance(source, str) else ():
                evidence.setdefault(what_if, []).append(row)
    results = {i: _check_turn(i, keys[i], evidence) for i in ids}
    counts: dict[str, int] = {}
    for turn_id in ids:
        result = results[turn_id]
        # One complete reading is enough: a question may be answered in more than one way.
        complete = [r for r in result["readings"] if "MISSING" not in r.values()]
        if not result["readings"]:
            result["status"] = "NO_DATA_EXPECTED"
        elif not complete:
            result["status"] = "MISSING"
        elif any(set(r.values()) <= {"FOUND", "DERIVED"} for r in complete):
            result["status"] = "FOUND"
        else:
            result["status"] = "READ_BY_PERSON"
        counts[result["status"]] = counts.get(result["status"], 0) + 1
        if result["status"] != "FOUND" and not args.quiet:
            print(turn_id, result["status"], f"rules={result['rules']}", result["question"][:60],
                  json.dumps(result["readings"], ensure_ascii=False) if result["status"] == "MISSING" else "")
    print(json.dumps({"questions": len(ids), **counts}))
    if args.out:
        _save(args.out, {"key": KEY.name, "counts": counts, "results": {i: results[i] for i in ids}})
    return 1 if counts.get("MISSING") else 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("data-check")
    check.add_argument("--only", nargs="*")
    check.add_argument("--workers", type=int, default=8)
    check.add_argument("--quiet", action="store_true")
    check.add_argument("--out", type=Path)
    asking = commands.add_parser("ask")
    asking.add_argument("--engine", choices=("codex", "api"), required=True)
    asking.add_argument("--bank", type=Path, default=BANK)
    asking.add_argument("--only", nargs="*", help="conversation IDs; C05:2 = its first two questions")
    asking.add_argument("--confirm-questions", type=int)
    asking.add_argument("--usd-limit", type=float)
    asking.add_argument("--out", type=Path, required=True)
    again = commands.add_parser("replay")
    again.add_argument("evidence", type=Path)
    again.add_argument("--bank", type=Path, default=BANK)
    again.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    return {"data-check": data_check, "ask": ask, "replay": replay}[args.command](args)


if __name__ == "__main__":
    raise SystemExit(main())
