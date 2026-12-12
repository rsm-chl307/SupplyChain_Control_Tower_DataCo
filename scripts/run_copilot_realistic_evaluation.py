"""Copilot live evaluation on the realistic bank (coverage redesign Q10; drives the public app UI).

Asks the 30 multi-turn conversations of COPILOT_REALISTIC_BANK_V1.json in the deployed app, exactly as a
user would. Each conversation gets a fresh browser session (so the Q8 history holds only its own turns):
the runner unlocks the Copilot, chooses the viewpoint (Planner or Buyer), keeps the default scenario
(Baseline), and asks the turns in order. It records the answer text, the Sources panel, the status badge and
the outcome. The bank has no expected answers: scoring is done afterwards against the Planning Engine
outputs, never against AI output.

* The password is read only from the APP_TEST_PASSWORD environment variable and never written anywhere.
  No API key is involved: the app calls the provider itself.
* Spend is capped by request count x the per-question ceiling (US$0.04 since P2), an upper bound.
* A pacing rejection (nothing sent) waits and asks again; everything else is recorded.
* Stops on: monthly budget, --max-requests, estimated spend >= --usd-limit, a persistent rate limit (for
  example the app's daily question limit), or three consecutive UI errors. Evidence is checkpointed after
  every turn, and a re-run skips finished turns.

    APP_TEST_PASSWORD=... tmp/wp2_browser_uat_phase_a/venv/bin/python -B \\
        scripts/run_copilot_realistic_evaluation.py --chrome <chrome-headless-shell> \\
        --out docs/ai_copilot/real_ai_roadmap/stage_8/evidence/COPILOT_REALISTIC_EVAL_AFTER.json
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from decimal import Decimal
import json
import os
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_copilot_accuracy_evaluation as base  # noqa: E402  (shared UI helpers)

BANK = Path("docs/ai_copilot/real_ai_roadmap/stage_8/evaluation/COPILOT_REALISTIC_BANK_V1.json")
RESERVE_USD = Decimal("0.04")  # Per-question cost ceiling (P2), an upper bound.
MIN_GAP_SECONDS = 22.0


def read_answer(frame) -> dict:
    """Answer prose (outside captions and the Sources panel), the Sources panel text and the status badge."""
    data = frame.evaluate("""() => {
        const messages = [...document.querySelectorAll('[data-testid="stChatMessage"]')];
        const box = messages[messages.length - 1];
        if (!box) return null;
        // stText: a short answer without segments (for example a decline) is shown with st.text.
        const parts = [...box.querySelectorAll('[data-testid="stMarkdown"], [data-testid="stText"]')]
            .filter(e => !e.closest('[data-testid="stCaptionContainer"]') && !e.closest('[data-testid="stExpander"]'))
            .map(e => e.innerText.trim());
        const captions = [...box.querySelectorAll('[data-testid="stCaptionContainer"]')]
            .filter(e => !e.closest('[data-testid="stExpander"]')).map(e => e.innerText.trim());
        const sources = [...box.querySelectorAll('[data-testid="stExpander"]')].map(e => e.textContent.trim());
        return {parts, captions, sources, all: box.innerText};
    }""")
    if not data:
        return {"answer_text": None}
    parts = [p for p in data["parts"] if p and not p.startswith(("部分回答", "此計畫沒有", "標示（解讀）", "✓ ",
                                                                  "AI 對示範", "AI 可能會犯錯"))]
    recommendations = [p for p in parts if p.startswith("建議（非已驗證結果）")]
    prose = [p for p in parts if p not in recommendations]
    return {"answer_text": "\n".join(prose), "recommendations": "\n".join(recommendations) or None,
            "captions": data["captions"], "sources": "\n".join(data["sources"]) or None,
            "status_badge": next((c for c in data["captions"] if c.startswith(("部分回答", "此計畫沒有"))), None),
            "whatif_inputs": next((c for c in data["captions"] if c.startswith("模擬使用的參數")), None),
            "no_planning_data": "這個回答沒有使用計畫資料" in data["all"]}


DRAFTS_LABEL = "未通過檢查的草稿"


def ask_with_drafts(frame, question: str) -> dict:
    """base.ask, plus the rejected-draft diagnostics the app shows in its debug view (copilot_debug=1)."""
    record = _base_ask(frame, question)
    if record["outcome"] == "FAIL_CLOSED":
        try:
            texts = frame.evaluate("""(label) => [...document.querySelectorAll('[data-testid="stExpander"]')]
                .filter(e => e.innerText.includes(label)).map(e => e.textContent.trim())""", DRAFTS_LABEL)
            record["rejected_drafts"] = texts[-1] if texts else None  # Chat room: the newest turn is last.
        except Exception:  # Diagnostics only; never fail the turn.
            record["rejected_drafts"] = None
    return record


_base_ask = base.ask


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--chrome", required=True)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--only", nargs="*", help="Run only these conversation IDs (pilot).")
    parser.add_argument("--max-requests", type=int, default=90)
    parser.add_argument("--usd-limit", default="3.60")
    parser.add_argument("--bank", type=Path, default=BANK)
    parser.add_argument("--snapshots", type=Path, help="Folder for timeout screenshots (outside docs/).")
    parser.add_argument("--debug-drafts", action="store_true",
                        help="Open the app with copilot_debug=1 and record rejected-draft diagnostics.")
    args = parser.parse_args()
    if args.snapshots:
        args.snapshots.mkdir(parents=True, exist_ok=True)
        base.SNAPSHOT_DIR = args.snapshots
    base.read_answer = read_answer  # base.ask() reads answers through this name.
    if args.debug_drafts:
        base.URL = base.URL + ("&" if "?" in base.URL else "?") + "copilot_debug=1"
        base.ask = ask_with_drafts
    password = os.environ["APP_TEST_PASSWORD"]
    bank = json.loads(args.bank.read_text(encoding="utf-8"))
    evidence = (json.loads(args.out.read_text(encoding="utf-8")) if args.out.exists() else
                {"bank": bank["version"], "app_url": base.URL, "scenario": "Baseline (app default)",
                 "spend_basis": f"request count x per-question ceiling US${RESERVE_USD}",
                 "started_at_utc": datetime.now(timezone.utc).isoformat(), "results": {}})
    results = evidence["results"]
    sent = sum(1 for r in results.values() if r["outcome"] not in base.NOT_SENT)
    conversations = [c for c in bank["conversations"] if not args.only or c["id"] in args.only]
    from playwright.sync_api import sync_playwright
    errors, stop, last_ask = 0, None, 0.0
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, executable_path=args.chrome, args=["--disable-dev-shm-usage"])
        for conversation in conversations:
            # Bank V1 turns are strings; bank V2 turns are {"text", "category"} objects.
            turns = [(f"{conversation['id']}.{n}", turn["text"] if isinstance(turn, dict) else turn)
                     for n, turn in enumerate(conversation["turns"], 1)]
            if stop or all(turn_id in results for turn_id, _ in turns):
                continue
            if any(turn_id in results for turn_id, _ in turns):
                # A partly finished conversation is asked again from turn 1 so the history is complete.
                for turn_id, _ in turns:
                    results.pop(turn_id, None)
            try:
                context, frame = base.open_session(browser, password)
                base.choose_role(frame, conversation["role"])
            except Exception as exc:  # Setup failure: record and try the next conversation.
                print(conversation["id"], "setup failed:", type(exc).__name__, str(exc)[:200], flush=True)
                errors += 1
                if errors >= 3:
                    stop = "THREE_CONSECUTIVE_UI_ERRORS"
                continue
            for turn_id, question in turns:
                if sent >= args.max_requests:
                    stop = "MAX_REQUESTS_REACHED"
                    break
                try:
                    for _attempt in range(3):
                        wait = MIN_GAP_SECONDS - (time.time() - last_ask)
                        if wait > 0:
                            time.sleep(wait)
                        last_ask = time.time()
                        record = base.ask(frame, question)
                        if record["outcome"] != "RATE_LIMITED":
                            break
                        time.sleep(65)  # Pacing window; not an AI outcome.
                except Exception as exc:
                    record = {"outcome": "UI_ERROR", "error": type(exc).__name__ + ": " + str(exc)[:200]}
                if record["outcome"] not in base.NOT_SENT:
                    sent += 1
                record.update(id=turn_id, conversation=conversation["id"], role=conversation["role"],
                              lang=conversation["lang"], question=question,
                              category=(conversation["turns"][int(turn_id.rsplit(".", 1)[1]) - 1].get("category")
                                        if isinstance(conversation["turns"][0], dict) else conversation["category"]),
                              asked_at_utc=datetime.now(timezone.utc).isoformat())
                results[turn_id] = record
                evidence["requests_sent"] = sent
                evidence["estimated_usd_upper_bound"] = str(sent * RESERVE_USD)
                args.out.write_text(json.dumps(evidence, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
                print(turn_id, record["outcome"], record.get("latency_seconds"),
                      (record.get("answer_text") or record.get("reject_ref") or "")[:70].replace("\n", " "), flush=True)
                errors = errors + 1 if record["outcome"] in ("UI_TIMEOUT", "UI_ERROR", "APP_EXCEPTION") else 0
                if record["outcome"] == "BUDGET_REACHED":
                    stop = "MONTHLY_BUDGET_REACHED"
                elif record["outcome"] == "RATE_LIMITED":
                    stop = "RATE_LIMIT_PERSISTENT"
                elif sent * RESERVE_USD >= Decimal(args.usd_limit):
                    stop = "USD_LIMIT_REACHED"
                elif errors >= 3:
                    stop = "THREE_CONSECUTIVE_UI_ERRORS"
                if stop:
                    break
            context.close()
        browser.close()
    outcomes: dict[str, int] = {}
    for record in results.values():
        outcomes[record["outcome"]] = outcomes.get(record["outcome"], 0) + 1
    evidence["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
    evidence["stop_reason"] = stop
    evidence["summary"] = {"turns": len(results), "outcomes": outcomes}
    args.out.write_text(json.dumps(evidence, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("stop:", stop, "| requests:", sent, "| upper-bound USD:", sent * RESERVE_USD, "|", evidence["summary"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
