# Copilot refusals: why users do not understand them, and options to improve

Status: **research report for the Owner (2026-12-16).** The Owner asked for research and options before any change, after the W1 screenshot review.

**Decision 2026-12-16:** the Owner approved the first batch (O1, O2, O7, O8) and the second batch (O3, O6). Built in the web app the same day (`api/copilot/refusal.py`, `web/src/components/copilot/RefusalView.tsx`). O3 needed no `src/` change: the API reads the question with the engine's own `parse_requested_frame`, the parser the checks use. O4 and O5 are deferred (Owner 2026-12-16: decide after testing how batches 1 and 2 work); O9 is not approved. The Streamlit Copilot keeps the phase-1 panel.

## 1. What the user sees today (refusal feedback phase 1, A+B+C)

When code verification withholds an answer, the panel shows:

1. A red reason sentence, picked by reason group, for example 「回答未使用您詢問的指標，因此不予顯示。」
2. For some groups, one line of context (the planning period, or the active scenario).
3. Generic tips for that group.
4. "Plan numbers the AI read, checked by code": fact groups with field names and values.
5. Up to 3 rephrase buttons, built by code from the cited facts plus the role's suggested questions.
6. The error code in small print.

## 2. Diagnosis: why it is still hard to understand

| # | Problem | Example |
|---|---|---|
| P1 | The reason names an internal check, not the user's words. The user does not learn *which* metric was asked and *which* was used. | 「回答未使用您詢問的指標」: which metric? |
| P2 | The panel does not say whose problem it is. "The AI made a mistake that we caught" and "your question is outside the plan data" look the same: same red box, same layout. | A METRIC_SUBSTITUTION and a "no records" refusal both start with a red error. |
| P3 | The system's reading of the question is hidden. Code already parses the requested metric, scenario, level and period (`frame` in `src/ai_copilot/local_tool_orchestrator.py`), but none of it is shown. | The user cannot see that "缺口" was read as a capacity metric. |
| P4 | Checked numbers are shown with no answer. The user sees the right-looking numbers and wonders why they were not simply given an answer. | Fact groups under a red "withheld" box. |
| P5 | Tips are the same for every question in a group, so they read like boilerplate. | "Ask about the current planning horizon." |
| P6 | The rephrase buttons come from the facts the AI happened to cite, so they can drift from what the user meant. | User asked about backlog; a button asks about allocated quantity. |

## 3. Options

Effort: L = low, M = medium, H = high. "Owner decision" marks options that change an approved rule.

| # | Option | Fixes | Effort | Owner decision? |
|---|---|---|---|---|
| O1 | **Three plain cause types with different looks.** (a) 「AI 的回答有錯，已被攔下」: not the user's fault; it was already retried once; try again or ask a narrower question. Shown amber, not red. (b) 「計畫裡沒有這項資料」: the question is outside the plan data; show what is available. Shown as info. (c) 「問題可以有幾種意思」: ambiguous; offer choices. Budget and rate limits keep a separate operational message. | P2 | L | No |
| O2 | **Name the specifics in the reason.** Fill the sentence from the user's own words and the facts, for example 「你問的是**期末欠單**，但 AI 的回答引用了**已分配產能**，所以沒有顯示。」 The code and fact groups move into a collapsed 「技術細節」. | P1 | L–M | No |
| O3 | **Show the system's reading of the question.** One line: 「系統理解為：指標＝期末欠單 · 情境＝需求及產能變動 · 層級＝產品 · 期間＝全部」, with the mismatched part highlighted. Needs an additive `src/` change: expose the parsed question frame on the refusal, the same way `verified_facts` was added. | P1, P3 | M | No (additive `src/`) |
| O4 | **Answer with the checked numbers when the AI's wording fails.** If the AI cited the requested metric but its text failed a check, show the code-copied numbers as a plain answer: 「AI 的說明未通過核對；以下是計畫中的數字」, with no AI prose. | P4 | M | **Yes**: today a refused answer shows no answer at all |
| O5 | **Partial answer.** Show the sentences that passed verification and remove only the failing one, with a note. Research shows partial answers are judged much better than flat refusals (Zheng et al., EMNLP 2025 Findings). | P4 | H | **Yes**: changes the verify-then-withhold policy |
| O6 | **Rephrase buttons that match the question.** Build them from the parsed question frame (O3), not from the cited facts, using templates known to pass the checks; label them 「可以直接回答的問法」. | P6 | M | No |
| O7 | **Edit the question in place.** An 「修改問題」 button puts the original question back in the input with the problem word highlighted. | P5 | L | No |
| O8 | **Say up front what the Copilot can answer.** A short line in the empty state, for example 「可回答：各情境 × 工廠 × 週的服務水準、欠單、產能缺口、風險產品；不含成本、價格、原料明細」. This prevents out-of-data refusals before they happen. | P2 | L | No |
| O9 | **"Was this block wrong?" feedback.** Records the question, reason code and facts in the session (no AI call), and lets them be exported for the eval set to catch false refusals. | quality | L | Storage beyond the session needs a decision |

## 4. Recommendation

- **First batch: O1 + O2 + O7 + O8.** All are low effort, all are display changes only, and they answer "why was it blocked, and whose problem is it?" directly.
- **Second batch: O3 + O6.** These need a small additive `src/` change. They make the reason concrete and the buttons relevant.
- **Decide separately: O4, then possibly O5.** They give the user an answer instead of a refusal, but they change the approved rule that a failed answer shows nothing. O4 keeps the guarantee that every number shown is checked; O5 also keeps it, but shows AI prose next to a removed sentence.
- **Where to build:** in the web app (`api/copilot/`, `web/`) during or after W2. Port to Streamlit only if the Owner wants it (backlog).

## 5. Sources (verified unless marked)

- Nielsen Norman Group, *Error-Message Guidelines*: https://www.nngroup.com/articles/error-message-guidelines/
- Google PAIR, *People + AI Guidebook: Errors + Graceful Failure*: https://pair.withgoogle.com/chapter/errors-failing/
- Microsoft HAX Toolkit pattern library (G2, G9, G10, G11): https://www.microsoft.com/en-us/haxtoolkit/library/pattern/
- Databricks Genie: https://docs.databricks.com/aws/en/genie/talk-to-genie
- ThoughtSpot Sage: https://docs.thoughtspot.com/cloud/latest/ask-sage. Verified from search snippets only.
- Snowflake Cortex Analyst, suggested questions: https://docs.snowflake.com/en/user-guide/snowflake-cortex/cortex-analyst/suggested-questions-feature. Verified from search snippets only.
- Shape of AI: https://www.shapeof.ai/
- Zheng et al., *Let Them Down Easy!*, Findings of EMNLP 2025: https://arxiv.org/abs/2506.00195
- Wester et al., CHI 2024, doi 10.1145/3613904.3642135. Verified from the abstract snippet only.
- Not verified: the exact refusal wording used by Microsoft Copilot, Power BI Copilot and Perplexity, and a 2026 preprint on explained refusals.
