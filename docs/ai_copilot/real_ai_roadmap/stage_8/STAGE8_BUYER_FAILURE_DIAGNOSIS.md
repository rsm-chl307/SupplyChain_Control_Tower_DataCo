# Stage 8 — Buyer Failure Diagnosis (Run 2)

Date: 2026-12-02. Author: Claude. Owner instruction: diagnose before changing any Buyer behaviour; state plainly where evidence is missing. **No Buyer behaviour was changed.**

## 1. Evidence available

| Source | Available | Content |
|---|---|---|
| Run 2 evidence (`evidence/CLOUD_AI_EVAL_RUN2.json`) | Yes | Outcome per question, UI-visible only. All three rejection paths (`TOOL_SELECTION_REJECTED`, `TOOL_REJECTED`, `ANSWER_REJECTED`) show the same "please rephrase" message. Latency (click → result) is recorded. |
| Streamlit Cloud log for the Run 2 window | **No** (only the Owner can access it; not collected) | It would contain sanitized reason codes, e.g. `Cloud AI tool selection rejected code=ROLE_FORBIDDEN` or `Cloud AI explanation rejected … reasons=SUMMARY_UNVERIFIED_NUMBER` |
| Raw model output | No (never persisted, by design) | — |
| Code and contracts | Yes | Offline checks below |

**Limitation:** without the Run 2 log lines, the exact rejection rule for each item **cannot be proven**. The classification below combines one confirmed structural cause with latency-based inference.

## 2. Failed items and turn inference

A rejection at the selection stage costs one model call; a rejection at the explanation stage costs two. Run 2 timings: one-turn no-tool answers took a median 7.6 s (min 4.6 s); two-turn answers took a median 12.1 s (min 9.1 s). The UI is polled every ~1.5 s.

| ID | Question | Latency | Inferred stage |
|---|---|---|---|
| B13 | Is production capacity a constraint for supply? | 7.6 s | Selection (1 turn) |
| B14 | 產能是否限制了供應？ | 7.6 s | Selection (1 turn) |
| R10 | 目前的服務水準如何？ (repeat of B11) | 7.6 s | Selection or no-tool answer (1 turn) |
| R20 | 目前的服務水準如何？ (repeat of B11) | 9.1 s | Boundary; likely explanation |
| B11 | 目前的服務水準如何？ | 10.6 s | Explanation (2 turns) |
| B15 | Give me a short summary of the plan from a purchasing view. | 10.6 s | Explanation (2 turns) |
| B16 | 用採購角度簡單總結這個計畫。 | 12.1 s | Explanation (2 turns) |
| B02 | What stock should I be chasing right now? | 13.7 s | Explanation (2 turns) |

## 3. Causes

| Cause class | Items | Evidence | Confidence |
|---|---|---|---|
| **Tool selection / role authorization: contract inconsistency** | B13, B14 | **Confirmed in code.** The Buyer's `read_planning_section` definition advertises `capacity_analysis` in its `section` enum, but local validation rejects it for the Buyer (`local_tool_contracts.py`, `ROLE_FORBIDDEN`). When asked about capacity, the model picks the advertised section and is rejected. In Run 1 the model happened to read `risk_analysis` (which carries the capacity-shortage flag) and succeeded. | High (code confirmed; timing consistent) |
| **Validator rejection at the explanation stage** | B02, B11, B15, B16 (R20 likely) | Two-turn timing. The likely rule is `SUMMARY_UNVERIFIED_NUMBER`: the summary contained a converted or rounded number, for example a fulfilment ratio expressed as a percentage, which option B forbids. Run 1's log showed 10/10 explanation rejections of this kind under the stricter rule. Fact mismatch is possible but less likely. | Medium (inferred; no log) |
| **Selection-stage, unclear** | R10 | One-turn timing for a service question (`service_analysis` is allowed for the Buyer). It may be a no-tool answer containing an unverifiable number, or a disallowed tool choice. | Low |
| Invalid arguments, context or data availability, provider error, timeout | — | No item shows a timeout or a provider message; Buyer context and data loaded for all passing Buyer items | Not observed |

B11 failed in all three Run 2 attempts (B11, R10, R20). It was answered in Run 1, where it was penalized only for being uninformative. That pattern suggests the Run 2 model wrote quantitative service statements (converted ratios) that are now checked, rather than avoiding numbers.

## 4. Proposed solutions (not implemented; Owner decision)

1. **Fix the Buyer contract inconsistency (recommended).** Remove `capacity_analysis` from the Buyer's API-facing `section` enum and tell the model that capacity-shortage flags for the Buyer are in `risk_analysis`. The business rule stays the same (Buyer still cannot read `capacity_analysis`); only the advertised schema matches it. Cost: code and tests, no API calls.
2. **Make fail-closed reasons diagnosable.** Option a: the Owner shares the Run 2 log lines if they still exist. Option b (recommended for future evaluations): show the safe rejection identifier in the UI message, e.g. "(ref: ROLE_FORBIDDEN)", using only allowlisted codes and never content, and record it in the evaluation runner.
3. **Re-measure the Buyer items** after 1 (and 2b): B02, B11, B13–B16 plus the B11 repeats, 8 questions, about USD 0.005. WP1 already tells the model to copy numbers exactly instead of converting them, which should reduce the validator rejections; the rerun would confirm it.
