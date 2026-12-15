"""Copilot accuracy evaluation runner (Owner request 2026-12-05, item 10; drives the public app UI).

Asks the questions of COPILOT_ACCURACY_BANK_V1.json (expected answers computed beforehand from the
Planning Engine, never from AI output) in the deployed app, exactly as a user would: the app opens in
Traditional Chinese on the Overview page with the extended demo loaded; the runner unlocks the Copilot,
chooses the role and scenario, types the question, presses "詢問 AI" and reads the rendered answer.
Each answer is scored with ``src.ai_copilot.accuracy_bank.score_answer``.

* The password is read only from the APP_TEST_PASSWORD environment variable and never written anywhere.
  No API key is involved: the app calls the provider itself.
* Spend is capped by request count. The usage caption was removed (Owner item 8), so the estimate uses the
  per-question reserve ceiling (US$0.0208 at the configured prices), which is an upper bound.
* A pacing rejection (not an AI outcome, nothing sent) waits and asks again; everything else is recorded.
* Stops on: monthly budget, --max-requests reached, estimated spend >= --usd-limit, or three consecutive UI
  errors. Evidence is checkpointed after every question.

    APP_TEST_PASSWORD=... tmp/wp2_browser_uat_phase_a/venv/bin/python -B \\
        scripts/run_copilot_accuracy_evaluation.py --chrome <chrome-headless-shell> \\
        --out docs/ai_copilot/real_ai_roadmap/stage_8/evidence/COPILOT_ACCURACY_ROUND1.json
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from decimal import Decimal
import json
import os
from pathlib import Path
import re
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.ai_copilot.accuracy_bank import score_answer  # noqa: E402

URL = "https://supplychain-control-tower-demo-ue5zgscfhjn7ujvlnxwqbs.streamlit.app/"
BANK = Path("docs/ai_copilot/real_ai_roadmap/stage_8/evaluation/COPILOT_ACCURACY_BANK_V1.json")
RESERVE_USD = Decimal("0.0208")  # 2 x 64,000 x 0.10e-6 + 2 x 8,000 x 0.50e-6 (upper bound per question)
SESSION_SIZE = 8
MIN_GAP_SECONDS = 22.0
ANSWER_TIMEOUT = 240.0
ROLE_ZH = {"PLANNER": "規劃員", "BUYER": "採購"}
SCENARIO_ZH = {"Baseline": "基準情境", "Demand_Surge": "需求變動", "Capacity_Disruption": "產能中斷",
               "Combined_Stress": "複合壓力"}
FAILURE_MARKERS = (  # zh-TW locale texts of dashboard/copilot_view.py -> outcome class
    ("請換個問法", "FAIL_CLOSED"),
    ("本月 AI 額度已用完", "BUDGET_REACHED"),
    ("已達 AI 請求限制", "RATE_LIMITED"),
    ("這次使用已達 AI 用量上限", "SESSION_LIMIT"),
    ("AI 尚未設定", "CONFIG_ERROR"),
    ("AI 沒有回應或結果不明確", "PROVIDER_ERROR"),
    ("問題或資料無效", "QUERY_INVALID"),
    ("問題和資料太長", "INPUT_LIMIT"),
    ("AI 回答太長", "OUTPUT_LIMIT"),
    ("AI 存取遭拒", "ACCESS_DENIED"),
)
SNAPSHOT_DIR: Path | None = None
NOT_SENT = {"RATE_LIMITED", "BUDGET_REACHED", "SESSION_LIMIT", "ACCESS_DENIED", "CONFIG_ERROR", "UI_ERROR"}


def app_frame(page, timeout: float = 480.0):
    end = time.time() + timeout
    while time.time() < end:
        for frame in page.frames:
            try:
                if "決策輔助" in frame.inner_text("body", timeout=2000):
                    return frame
            except Exception:
                pass
        page.wait_for_timeout(2000)
    raise TimeoutError("app frame with the Copilot not found")


def wait_for(frame, pattern: str, timeout: float = 90.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        try:
            if re.search(pattern, frame.inner_text("body")):
                return True
        except Exception:
            pass
        frame.page.wait_for_timeout(1000)
    return False


def ask_button(frame):
    return frame.get_by_role("button", name=re.compile(r"詢問 AI$"))


def choose_scenario(frame, scenario: str) -> None:
    box = frame.locator('[data-testid="stSelectbox"]').filter(has_text="情境（示範資料）").first
    if SCENARIO_ZH[scenario] in box.inner_text():
        return
    box.click()
    frame.get_by_role("option", name=SCENARIO_ZH[scenario], exact=True).click()
    frame.page.wait_for_timeout(3000)
    if not wait_for(frame, r"詢問 AI", 180):
        raise RuntimeError("Copilot not ready after the scenario change")


def choose_role(frame, role: str) -> None:
    frame.get_by_role("button", name=ROLE_ZH[role], exact=True).first.click()
    frame.page.wait_for_timeout(2500)


def open_session(browser, password: str):
    context = browser.new_context(viewport={"width": 1400, "height": 1400}, locale="zh-TW")
    page = context.new_page()
    page.goto(URL, wait_until="domcontentloaded", timeout=180_000)
    frame = app_frame(page)
    if not wait_for(frame, "AI 存取密碼", 120):
        raise RuntimeError("password form missing")
    frame.fill("input[type=password]", password)
    frame.get_by_role("button", name=re.compile("解鎖 AI 預覽")).click()
    if not wait_for(frame, r"詢問 AI", 240):  # The brief is prepared automatically for the active run.
        raise RuntimeError("Copilot not ready (no '詢問 AI' button; real AI path enabled?)")
    return context, frame


def read_answer(frame) -> dict:
    """Answer prose and recommendations from the assistant message (aliases already shown as names)."""
    data = frame.evaluate("""() => {
        const messages = [...document.querySelectorAll('[data-testid="stChatMessage"]')];
        const box = messages[messages.length - 1];
        if (!box) return null;
        const parts = [...box.querySelectorAll('[data-testid="stMarkdown"]')]
            .filter(e => !e.closest('[data-testid="stCaptionContainer"]'))
            .map(e => e.innerText.trim());
        const captions = [...box.querySelectorAll('[data-testid="stCaptionContainer"]')].map(e => e.innerText.trim());
        return {parts, captions, all: box.innerText};
    }""")
    if not data:
        return {"answer_text": None}
    parts = []
    for part in (p for p in data["parts"] if p):
        if part.startswith("[n]"):  # Legend caption: the answer ends here (captions and sources follow).
            break
        if not part.startswith(("部分回答", "此計畫沒有")):  # Status badge caption.
            parts.append(part)
    recommendations = [p for p in parts if p.startswith("建議（非已驗證結果）")]
    prose = [p for p in parts if p not in recommendations]
    return {"answer_text": "\n".join(prose), "recommendations": "\n".join(recommendations) or None,
            "status_badge": next((c for c in data["captions"] if c.startswith(("部分回答", "此計畫沒有"))), None),
            "whatif_inputs": next((c for c in data["captions"] if c.startswith("模擬使用的參數")), None),
            "no_planning_data": "這個回答沒有使用計畫資料" in data["all"]}


def _transient_alerts(frame) -> str:
    """Alerts outside the chat log (a refusal before any AI request)."""
    return " ".join(frame.evaluate("""() => [...document.querySelectorAll('[data-testid="stAlert"]')]
        .filter(e => !e.closest('[data-testid="stChatMessage"]')).map(e => e.innerText)"""))


def _failure_alerts(frame) -> str:
    return " ".join(frame.locator('[data-testid="stAlert"]').all_inner_texts())


def _settled(frame, seconds: float = 30.0) -> None:
    """Wait until Streamlit has finished the current rerun (no 'running' status widget)."""
    end = time.time() + seconds
    while time.time() < end:
        try:
            if not frame.locator('[data-testid="stStatusWidget"]').count():
                return
        except Exception:
            pass
        frame.page.wait_for_timeout(500)


CLARIFY_DEFAULT = "兩者都要（預設）"


def ask(frame, question: str) -> dict:
    """Ask one question and read only the result that belongs to it.

    Round 1 (2026-12-06) showed stale reads: Streamlit keeps the previous answer or error on screen
    until the new run replaces it. A result counts only when the user bubble shows this question
    (answers) or when a failure message appears that was not on screen before the click.
    """
    box = frame.locator("textarea").first
    box.fill(question)
    box.press("Tab")  # Commit the widget value before pressing the button.
    frame.page.wait_for_timeout(2500)
    _settled(frame)
    # Chat room (2026-12-11): earlier turns stay on screen; a result is the new user/assistant pair at the end
    # of the log, or a one-off alert outside the chat (nothing sent).
    messages_before = frame.locator('[data-testid="stChatMessage"]').count()
    before = _transient_alerts(frame)
    probe = question.strip()[:40]
    started = time.time()
    ask_button(frame).click()
    frame.page.wait_for_timeout(3000)
    outcome = "UI_TIMEOUT"
    clarified = None
    while time.time() - started < ANSWER_TIMEOUT:
        frame.page.wait_for_timeout(1500)
        try:
            # Item A (2026-12-11): an ambiguous term shows fixed options first; the runner takes the default.
            default = frame.get_by_role("button", name=CLARIFY_DEFAULT, exact=True)
            if clarified is None and default.count():
                prompts = [text.strip() for text in frame.locator('[data-testid="stAlert"]').all_inner_texts()
                           if "哪一種" in text]
                clarified = (prompts[-1] if prompts else "options shown")[:200]
                default.first.click()
                frame.page.wait_for_timeout(3000)
                continue
            messages = frame.locator('[data-testid="stChatMessage"]')
            count = messages.count()
            if count >= messages_before + 2 and probe in messages.nth(count - 2).inner_text():
                last_message = messages.nth(count - 1)
                last = last_message.inner_text()
                outcome = next((name for marker, name in FAILURE_MARKERS if marker in last), None)
                if outcome is None:
                    # Refusal feedback phase 1 (2026-12-15): a refusal is the *error* alert in the assistant turn
                    # (its sentence depends on the cause class). Answers may show info alerts, for example
                    # "這個回答沒有使用計畫資料" (live check RE05.1, 2026-12-15), so only st.error counts.
                    outcome = ("FAIL_CLOSED" if last_message.locator('[data-testid="stAlertContentError"]').count()
                               else "ANSWERED")
                break
            alerts = _transient_alerts(frame)
            running = frame.locator('[data-testid="stStatusWidget"]').count() > 0
        except Exception:
            continue
        hit = next((name for marker, name in FAILURE_MARKERS if marker in alerts), None)
        if hit and not running and alerts != before:
            outcome = hit
            break
        if frame.locator('[data-testid="stException"]').count():
            outcome = "APP_EXCEPTION"
            break
    record = {"outcome": outcome, "latency_seconds": round(time.time() - started, 1)}
    if clarified is not None:
        record["clarification"] = clarified
    if outcome in ("UI_TIMEOUT", "APP_EXCEPTION") and SNAPSHOT_DIR is not None:
        # Diagnostics only (no secrets on the page): screenshot and the visible page text.
        stamp = datetime.now(timezone.utc).strftime("%H%M%S")
        try:
            frame.page.screenshot(path=str(SNAPSHOT_DIR / f"{outcome}_{stamp}.png"), full_page=True)
            (SNAPSHOT_DIR / f"{outcome}_{stamp}.txt").write_text(frame.inner_text("body")[-6000:], encoding="utf-8")
            record["snapshot"] = f"{outcome}_{stamp}"
        except Exception:
            pass
    if outcome == "FAIL_CLOSED":  # Safe rule identifier shown by the app, e.g. ROLE_FORBIDDEN (newest one).
        refs = re.findall(r"(?:\(ref: |錯誤代碼（供支援用）：|Error code \(for support\): )([A-Z][A-Z0-9_]{2,47})",
                          frame.inner_text("body"))
        record["reject_ref"] = refs[-1] if refs else None
        try:  # What the user saw (2026-12-15): cause sentence, tips, checked numbers and suggested questions.
            turns = frame.locator('[data-testid="stChatMessage"]')
            record["refusal_text"] = turns.nth(turns.count() - 1).inner_text()[:2000] if turns.count() else None
        except Exception:
            record["refusal_text"] = None
    if outcome == "ANSWERED":
        # Round 2 (P17): the user bubble can render before the answer text; wait for the text.
        end = time.time() + 20
        record.update(read_answer(frame))
        while not record.get("answer_text") and time.time() < end:
            frame.page.wait_for_timeout(1000)
            record.update(read_answer(frame))
    return record


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--chrome", required=True)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--round", type=int, default=1)
    parser.add_argument("--only", nargs="*", help="Run only these question IDs (pilot).")
    parser.add_argument("--max-requests", type=int, default=30)
    parser.add_argument("--usd-limit", default="0.75")
    parser.add_argument("--bank", type=Path, default=BANK)
    parser.add_argument("--snapshots", type=Path, help="Folder for timeout screenshots (outside docs/).")
    args = parser.parse_args()
    global SNAPSHOT_DIR
    if args.snapshots:
        args.snapshots.mkdir(parents=True, exist_ok=True)
        SNAPSHOT_DIR = args.snapshots
    password = os.environ["APP_TEST_PASSWORD"]
    bank = json.loads(args.bank.read_text(encoding="utf-8"))
    evidence = (json.loads(args.out.read_text(encoding="utf-8")) if args.out.exists() else
                {"bank": bank["version"], "round": args.round, "app_url": URL,
                 "dataset": bank["dataset"], "spend_basis": "request count x reserve ceiling US$0.0208",
                 "started_at_utc": datetime.now(timezone.utc).isoformat(), "results": {}})
    done = set(evidence["results"])
    questions = [q for q in bank["questions"] if q["id"] not in done and (not args.only or q["id"] in args.only)]
    sent = sum(1 for r in evidence["results"].values() if r["outcome"] not in NOT_SENT)
    from playwright.sync_api import sync_playwright
    errors, stop, last_ask = 0, None, 0.0
    sessions = []
    for role in ("PLANNER", "BUYER"):
        items = [q for q in questions if q["role"] == role]
        sessions += [items[i:i + SESSION_SIZE] for i in range(0, len(items), SESSION_SIZE)]
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, executable_path=args.chrome, args=["--disable-dev-shm-usage"])
        for number, session in enumerate(sessions, 1):
            if stop:
                break
            try:
                context, frame = open_session(browser, password)
                choose_role(frame, session[0]["role"])
            except Exception as exc:  # Setup failure: record and try the next session.
                print("session", number, "setup failed:", type(exc).__name__, str(exc)[:200], flush=True)
                errors += 1
                if errors >= 3:
                    stop = "THREE_CONSECUTIVE_UI_ERRORS"
                continue
            for q in session:
                if sent >= args.max_requests:
                    stop = "MAX_REQUESTS_REACHED"
                    break
                try:
                    choose_scenario(frame, q["scenario"])
                    for _attempt in range(3):
                        wait = MIN_GAP_SECONDS - (time.time() - last_ask)
                        if wait > 0:
                            time.sleep(wait)
                        last_ask = time.time()
                        record = ask(frame, q["question"])
                        if record["outcome"] != "RATE_LIMITED":
                            break
                        time.sleep(65)  # Pacing window; not an AI outcome.
                except Exception as exc:
                    record = {"outcome": "UI_ERROR", "error": type(exc).__name__ + ": " + str(exc)[:200]}
                if record["outcome"] not in NOT_SENT:
                    sent += 1
                scored_outcome = "FAIL_CLOSED" if record["outcome"] == "FAIL_CLOSED" else record["outcome"]
                record["score"] = score_answer(q, scored_outcome, record.get("answer_text") or "")
                record.update(id=q["id"], role=q["role"], lang=q["lang"], type=q["type"], scenario=q["scenario"],
                              question=q["question"], session=number,
                              asked_at_utc=datetime.now(timezone.utc).isoformat())
                evidence["results"][q["id"]] = record
                evidence["requests_sent"] = sent
                evidence["estimated_usd_upper_bound"] = str(sent * RESERVE_USD)
                args.out.write_text(json.dumps(evidence, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
                print(q["id"], record["outcome"], record["score"]["correct"], record["score"]["detail"][:80],
                      record.get("latency_seconds"), flush=True)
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
    results = evidence["results"].values()
    evidence["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
    evidence["stop_reason"] = stop
    evidence["summary"] = {"questions": len(evidence["results"]),
                           "correct": sum(1 for r in results if r["score"]["correct"]),
                           "mean_score": round(sum(r["score"]["score"] for r in results) / max(1, len(results)), 4)}
    args.out.write_text(json.dumps(evidence, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("stop:", stop, "| requests:", sent, "| upper-bound USD:", sent * RESERVE_USD, "|", evidence["summary"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
