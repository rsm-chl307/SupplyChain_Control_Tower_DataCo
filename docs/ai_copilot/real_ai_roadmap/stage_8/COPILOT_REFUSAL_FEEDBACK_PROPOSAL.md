# Copilot refusals the user cannot act on — evaluation and proposal (2026-12-15)

**Owner request:** "目前 copilot 對於某些問題會擋下來，但是使用者無法得知為什麼被擋下來，也沒辦法根據 ai 的回覆來調整發問方式，評估解決方案".

Status:
- Phase 1 (A + B + C) was approved by the Owner on 2026-12-15 and is built. See §6.
- D and E are not built.

## 1. What the user sees today

When an answer is refused, the chat shows one sentence from a reason group (`dashboard/copilot_view.py` `_REASON_GROUPS`), then a generic line and a code. An example:

> 回答中有數字無法與規劃結果核對，因此不予顯示。無法產生來源已核對的回答。請換個問法；系統未自動重試。(ref: EX_DERIVED_NUMBER_UNVERIFIED)

What happens behind it (`src/ai_copilot/cloud_ai_service.py` `explain`):
1. The answer is checked.
2. On failure, it is retried once automatically.
3. Segments that can be verified are salvaged.
4. Safety violations refuse the whole answer.

The rejected drafts are visible only with `copilot_debug=1`.

## 2. Why the user cannot act on it

1. **The cause is usually the AI, not the question.** Recent live runs refused 5–7 % of questions:
   - REALISTIC_EVAL_AFTER: 6 of 90.
   - AFTER_FIXES: 5 of 90.
   - OVERALL_V2: 6 of 120.
   - ENTERPRISE: 1 of 9.

   About two thirds of these are `DERIVED_NUMBER_UNVERIFIED`: the model computed a number that code could not recompute. "Rephrase" gives no direction for that.
2. **The text is wrong in one place.** "系統未自動重試" is false for answer checks, because one automatic retry is made.
3. **Codes are jargon.** `ref: EX_...` helps an evaluator but not a planner.
4. **Nothing is shown.** The numbers the AI read and cited are verified by code, yet the user sees none of them.
5. **No path forward.** Even for question-side causes (future period, unavailable data, wrong scenario), the user is not told what the Copilot can answer instead.

## 3. Options

| | Option | What it does | AI cost | Risk |
|---|---|---|---|---|
| A | Actionable message by cause class | Split refusals into "your question" and "the AI's own check failed". Say plainly what happened and that a retry was already made. Give 2–3 concrete rewrites per class. Move the code into a small "error code (for support)" caption. | none | low |
| B | Show the verified numbers anyway | On a number or format refusal, show the plan numbers the AI read and cited, as the existing "使用的計畫數字" table. These values are copied by code from the tool results, so they are verified. No AI prose is shown. The user gets the data and can ask a narrower follow-up. | none | low: only code-verified values, labelled "AI 說明未通過核對" |
| C | Suggested follow-up buttons | 2–3 clickable questions under the refusal, built by code from the question's product, plant, week and section, for example "只問 Trail Running Shoe 的期末欠單". Clicking asks normally. | one normal request per click | low |
| D | "Try again" button | Re-ask the same question with one click. The AI output varies, so a second ask often passes. | one request | low, but it is a request each time |
| E | Second automatic retry with a "no calculations" instruction | Code retries once more with "copy numbers only, do not compute". | about +US$0.02 and +20–30 s per refused question | medium: changes the Q2c retry policy (Owner decision) |
| F | Show the rejected draft to users | As in the debug view. | none | **high: it shows unverified numbers. Not recommended.** |

## 4. Recommendation

Phase 1 is A + B + C. No AI cost is added and no answer rule changes.

The message per class:

**AI check failed (number, format, identifier, depth).**
"AI 的說明中有計算無法核對（已自動重試一次），為避免顯示錯誤數字，未顯示說明。下面是 AI 讀到的計畫數字（已核對）。可以試試：一次只問一個數字；指定產品、工廠或週；需要比較時先問兩個數字。" Then the verified fact table and the suggestion buttons.

**Question-side causes.** Keep the current reason sentence and add what can be asked instead:
- **Future period:** "目前規劃期間 2017-01-08～2017-04-23".
- **Unavailable data:** list what the Copilot can read: products, plants, weeks, capacity, backlog and inventory. Lines and materials are not readable.
- **Scenario:** name the active scenario.
- **Range:** keep the current text, which already lists the allowed values.

**Safety refusals** (real-data claim, metric substitution): keep refusing, show no numbers, and give the class sentence plus rewrites.

**Code:** remove "系統未自動重試" and put the code in a caption.

**Phase 2 (optional):** add D, the "Try again" button. Decide on E after measuring how often phase 1 still leaves the user without numbers.

Phase 1 work:
- **Code:** `dashboard/copilot_view.py` (message classes, fact table on refusal, suggestion buttons) and `cloud_ai_service` (attach the verified cited facts to the refusal, as the diagnostics already do).
- **Tests:** offline tests per class.
- **Locales and the in-app guide:** zh-TW and en.
- **Effort:** about one day.
- **Live check:** at most 5 questions that are known to refuse, under the ≤ US$1 pre-authorization.

## 5. Decisions needed

1. Build phase 1 (A + B + C)?
2. Is it acceptable to show code-verified numbers when the AI's own explanation was refused (option B)?
3. Add the "Try again" button (D) now or later?
4. Keep the second automatic retry (E) out for now?

## 6. Owner decision and build (2026-12-15)

**Decisions:**
- Phase 1 (A + B + C) was approved; that includes B, showing code-verified numbers.
- D (try again) and E (second retry) stay out for now.

**Built:**
- `cloud_ai_service`: `CloudAIRejected.retried`, `verified_facts` and `executions`.
- `local_tool_orchestrator.verified_cited_facts`.
- `copilot_view`: `refusal_kind`, `refusal_details`, `refusal_suggestions` and `_render_refusal`.
- The in-app guide (zh-TW and en): "Reading an answer".
- Tests: `tests/test_copilot_refusal_feedback.py`.

**Live check:** to be run after the Cloud release. It uses at most 5 questions that are known to refuse, under the ≤ US$1 pre-authorization.
