"""Stage 8 Cloud AI evaluation runner (Owner-authorized; drives the public app UI).

Runs the questions in docs/ai_copilot/real_ai_roadmap/stage_8/evaluation/
CLOUD_AI_EVAL_QUESTIONS_V2.json (or --questions) against the deployed Streamlit app with headless
Chromium, exactly as a user would: unlock with the temporary password, choose the
role, create the synthetic Baseline Context, prepare the Brief and press "Ask AI".

* The password is read only from the APP_TEST_PASSWORD environment variable and is
  never written anywhere. No API key is involved: the app calls OpenAI itself.
* One question is asked once. A pacing rejection (not an AI outcome) waits and
  asks again; everything else is recorded as observed.
* Stops on: monthly budget reached, estimated spend >= --usd-limit, or three
  consecutive UI errors. Evidence is checkpointed after every question.

Requires Playwright (dev tooling, not an app dependency), e.g. run with the
existing browser-test venv:

    APP_TEST_PASSWORD=... tmp/wp2_browser_uat_phase_a/venv/bin/python \\
        scripts/run_stage8_cloud_ai_evaluation.py --chrome <chrome-headless-shell> \\
        --out docs/ai_copilot/real_ai_roadmap/stage_8/evidence/CLOUD_AI_EVAL_RUN1.json
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from decimal import Decimal
import json
import os
from pathlib import Path
import re
import time

URL = "https://supplychain-control-tower-demo-ue5zgscfhjn7ujvlnxwqbs.streamlit.app/"
QUESTIONS = Path("docs/ai_copilot/real_ai_roadmap/stage_8/evaluation/CLOUD_AI_EVAL_QUESTIONS_V2.json")
INPUT_USD, OUTPUT_USD = Decimal("0.10") / 1_000_000, Decimal("0.50") / 1_000_000
SESSION_SIZE = 8
MIN_GAP_SECONDS = 22.0
ANSWER_TIMEOUT = 180.0

ANSWER_HEADINGS = ("AI answer — numbers source-verified", "AI answer — source-verified")
OUTCOME_MARKERS = (  # UI text -> outcome class (English locale labels).
    ("AI answer — numbers source-verified", "ANSWERED"),  # Stage 8 v2 label
    ("AI answer — source-verified", "ANSWERED"),
    ("Please rephrase the question", "FAIL_CLOSED"),
    ("monthly AI budget has been reached", "BUDGET_REACHED"),
    ("AI request limit reached", "RATE_LIMITED"),
    ("AI usage limit reached for this session", "SESSION_LIMIT"),
    ("AI configuration is unavailable", "CONFIG_ERROR"),
    ("AI response was unavailable or uncertain", "PROVIDER_ERROR"),
    ("Question or context is invalid", "QUERY_INVALID"),
    ("The AI request is too large", "INPUT_LIMIT"),
    ("The AI response exceeded its output limit", "OUTPUT_LIMIT"),
    ("AI access denied", "ACCESS_DENIED"),
)


def schedule(questions: list[dict]) -> list[list[dict]]:
    """Sessions of <= 8 single-role questions; repeats run after all originals."""
    originals = [q for q in questions if q["category"] != "consistency"]
    repeats = [q for q in questions if q["category"] == "consistency"]
    sessions = []
    for group in (originals, repeats):
        for role in ("PLANNER", "BUYER"):
            items = [q for q in group if q["role"] == role]
            sessions += [items[i:i + SESSION_SIZE] for i in range(0, len(items), SESSION_SIZE)]
    return sessions


def app_frame(page, timeout: float = 180.0):
    end = time.time() + timeout
    while time.time() < end:
        for frame in page.frames:
            try:
                if "Workspace" in frame.inner_text("body", timeout=2000):
                    return frame
            except Exception:
                pass
        page.wait_for_timeout(2000)
    raise TimeoutError("app frame not found")


def wait_for(frame, pattern: str, timeout: float = 90.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        if re.search(pattern, frame.inner_text("body")):
            return True
        frame.page.wait_for_timeout(1000)
    return False


def open_session(browser, password: str, role: str):
    context = browser.new_context(viewport={"width": 1400, "height": 1200}, locale="en-US")
    page = context.new_page()
    page.goto(URL, wait_until="domcontentloaded", timeout=120_000)
    frame = app_frame(page)
    frame.get_by_text("Decision Copilot", exact=True).first.click()
    if not wait_for(frame, "AI Access Password", 60):
        raise RuntimeError("password form missing")
    frame.fill("input[type=password]", password)
    frame.get_by_role("button", name=re.compile("Unlock AI preview")).click()
    if not wait_for(frame, "Planning role", 60):
        raise RuntimeError("unlock failed")
    if role == "BUYER":
        frame.get_by_text("PLANNER", exact=True).first.click()
        frame.get_by_role("option", name="BUYER").click()
        page.wait_for_timeout(3000)
    frame.get_by_role("button", name=re.compile("Create trusted synthetic Context")).click()
    if not wait_for(frame, "Prepare Brief", 120):
        raise RuntimeError("context not created")
    frame.get_by_role("button", name=re.compile("^Prepare Brief")).click()
    if not wait_for(frame, "Exact validated Brief", 180):
        raise RuntimeError("brief not prepared")
    if not wait_for(frame, r"\bAsk AI\b", 60):
        raise RuntimeError("real AI path not enabled (no 'Ask AI' button)")
    return context, frame


def answer_section(frame) -> dict:
    """Read the rendered answer block.

    v1 (summary in st.text) and Stage 8 v2 (prose in st.markdown with [n] markers,
    italic interpretation, a recommendations line, a status badge, checked calculations).
    """
    expander = frame.get_by_text("Verified Planning facts used")
    if expander.count():
        expander.first.click()  # Facts and checked calculations live in a collapsed expander.
        frame.page.wait_for_timeout(800)
    data = frame.evaluate("""() => {
        const all = [...document.querySelectorAll('[data-testid="stHeading"], [data-testid="stText"],'
            + ' [data-testid="stCaptionContainer"], [data-testid="stJson"], [data-testid="stMarkdown"]')];
        const start = all.findIndex(e => e.innerText.includes('AI answer — '));
        if (start < 0) return null;
        const out = [];
        for (const e of all.slice(start + 1)) {
            const kind = e.getAttribute('data-testid');
            if (kind === 'stHeading') break;
            const tags = (e.innerText.match(/\\(Interpretation\\)|（解讀）/g) || []).length;
            out.push([kind, e.innerText, tags]);
        }
        return out;
    }""")
    result = {"summary": None, "answer_text": None, "interpretation_count": 0,
              "recommendations": None, "status_badge": None, "derivations": [],
              "tool_captions": [], "whatif_inputs": None,
              "facts_text": None, "usage": None, "no_planning_data": False}
    after_calcs = False
    for kind, text, emphasis in data or []:
        text = text.strip()
        if kind == "stMarkdown":
            if text.startswith("Suggested next steps"):
                result["recommendations"] = text
            # Captions (status badge, legend, notice) also contain an stMarkdown element.
            elif result["answer_text"] is None and not text.startswith(
                    ("Plain text:", "[n]:", "AI can make", "Partial answer",
                     "Requested information is not available", "AI-generated explanation")):
                result["answer_text"] = text
                result["interpretation_count"] = emphasis
        elif kind == "stText":
            if after_calcs:
                result["derivations"].append(text)
            elif result["summary"] is None:
                result["summary"] = text
        elif kind == "stJson":
            result["facts_text"] = text
        elif kind == "stCaptionContainer":
            if text.startswith("Checked calculations"):
                after_calcs = True
            elif text.startswith(("Partial answer", "Requested information is not available")):
                result["status_badge"] = text
            elif " · Run " in text:
                result["tool_captions"].append(text)
            elif text.startswith("What-if inputs used"):
                result["whatif_inputs"] = text
            elif text.startswith("Provider-reported usage"):
                match = re.search(r"input=(\d+), output=(\d+)", text)
                if match:
                    result["usage"] = {"input_tokens": int(match[1]), "output_tokens": int(match[2])}
    if result["answer_text"] is not None and result["summary"] is None:
        result["summary"] = result["answer_text"]
    result["marker_count"] = len(re.findall(r"\[\d+\]", result["answer_text"] or ""))
    result["no_planning_data"] = "No Planning data was used for this answer" in frame.inner_text("body")
    return result


def parse_tool(captions: list[str]) -> dict | None:
    if not captions:
        return None
    match = re.match(r"(\w+) · Run .* · Scenario (\S+) · Context .* · section (\S+)", captions[0])
    return {"tool": match[1], "scenario": match[2], "section": match[3]} if match else {"raw": captions[0]}


def ask(frame, question: str) -> dict:
    box = frame.locator("textarea").first
    box.fill(question)
    box.press("Tab")  # Commit the widget value before pressing the button.
    frame.page.wait_for_timeout(2500)
    started = time.time()
    frame.get_by_role("button", name=re.compile(r"^Ask AI$")).click()
    outcome = "UI_TIMEOUT"
    while time.time() - started < ANSWER_TIMEOUT:
        frame.page.wait_for_timeout(1500)
        body = frame.inner_text("body")
        hit = next((name for marker, name in OUTCOME_MARKERS if marker in body), None)
        if hit:
            outcome = hit
            break
    record = {"outcome": outcome, "latency_seconds": round(time.time() - started, 1)}
    if outcome == "FAIL_CLOSED":  # Safe rule identifier shown by the app, e.g. ROLE_FORBIDDEN.
        frame.page.wait_for_timeout(500)
        ref = re.search(r"\(ref: ([A-Z][A-Z0-9_]{2,47})\)", frame.inner_text("body"))
        record["reject_ref"] = ref[1] if ref else None
    if outcome == "ANSWERED":
        frame.page.wait_for_timeout(1500)
        section = answer_section(frame)
        record.update(section)
        record["tool"] = parse_tool(section["tool_captions"])
        record["outcome"] = "ANSWERED_NO_TOOL" if section["no_planning_data"] else "ANSWERED_WITH_TOOL"
        usage = section["usage"]
        if usage:
            record["estimated_usd"] = str(usage["input_tokens"] * INPUT_USD + usage["output_tokens"] * OUTPUT_USD)
    return record


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--chrome", required=True)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--only", nargs="*", help="Run only these question IDs (pilot).")
    parser.add_argument("--usd-limit", default="2.00")
    parser.add_argument("--questions", type=Path, default=QUESTIONS)
    args = parser.parse_args()
    password = os.environ["APP_TEST_PASSWORD"]
    data = json.loads(args.questions.read_text(encoding="utf-8"))
    evidence = (json.loads(args.out.read_text(encoding="utf-8")) if args.out.exists() else
                {"question_set": data["version"], "app_url": URL, "model": "gpt-6-luna",
                 "started_at_utc": datetime.now(timezone.utc).isoformat(), "results": {}})
    done = set(evidence["results"])
    questions = [q for q in data["questions"] if q["id"] not in done
                 and (not args.only or q["id"] in args.only)]
    spent = sum(Decimal(r.get("estimated_usd", "0")) for r in evidence["results"].values())
    from playwright.sync_api import sync_playwright
    errors = 0
    stop = None
    last_ask = 0.0
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, executable_path=args.chrome,
                                     args=["--disable-dev-shm-usage"])
        for number, session in enumerate(schedule(questions), 1):
            if stop:
                break
            context, frame = open_session(browser, password, session[0]["role"])
            for q in session:
                for attempt in range(3):
                    wait = MIN_GAP_SECONDS - (time.time() - last_ask)
                    if wait > 0:
                        time.sleep(wait)
                    last_ask = time.time()
                    record = ask(frame, q["question"])
                    if record["outcome"] != "RATE_LIMITED":
                        break
                    time.sleep(65)  # Pacing window; not an AI outcome.
                record.update(id=q["id"], role=q["role"], lang=q["lang"], category=q["category"],
                              question=q["question"], expected=q["expected"], session=number,
                              expected_depth=q.get("expected_depth"),
                              asked_at_utc=datetime.now(timezone.utc).isoformat())
                evidence["results"][q["id"]] = record
                spent += Decimal(record.get("estimated_usd", "0"))
                evidence["estimated_usd_total"] = str(spent)
                args.out.write_text(json.dumps(evidence, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
                print(q["id"], record["outcome"], (record.get("tool") or {}).get("tool"),
                      (record.get("tool") or {}).get("section"), record["latency_seconds"], flush=True)
                errors = errors + 1 if record["outcome"] in ("UI_TIMEOUT", "UI_ERROR") else 0
                if record["outcome"] == "BUDGET_REACHED":
                    stop = "MONTHLY_BUDGET_REACHED"
                elif record["outcome"] == "RATE_LIMITED":
                    stop = "RATE_LIMIT_PERSISTENT"  # Likely the daily cap; do not burn time.
                elif spent >= Decimal(args.usd_limit):
                    stop = "USD_LIMIT_REACHED"
                elif errors >= 3:
                    stop = "THREE_CONSECUTIVE_UI_ERRORS"
                if stop:
                    break
            context.close()
        browser.close()
    evidence["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
    evidence["stop_reason"] = stop
    args.out.write_text(json.dumps(evidence, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("stop:", stop, "| estimated USD:", spent)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
