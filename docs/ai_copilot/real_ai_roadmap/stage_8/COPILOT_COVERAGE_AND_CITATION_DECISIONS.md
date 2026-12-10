# Copilot coverage and citation redesign — Owner decisions (2026-12-08)

Status: **Decisions approved; implementation started.** This record covers a grilling session about two
Owner complaints:

1. The Copilot refuses or cannot answer too many questions.
2. Inline source markers make answers ugly and consume output tokens.

## Diagnosis (facts at main `6db0812`)

- **Most refusals came from the answer validator, not from missing tools.** Every documented evaluation
  failure is a validator or limit code, for example:
  - `SEGMENT_SHAPE_INVALID`
  - `DERIVED_NUMBER_UNVERIFIED`
  - `DEPTH_CONTENT_MISSING`
  - `FACT_DUPLICATE`
  - the 8,000-token output cap

  Any violation rejects the whole answer, and nothing is retried.
- **The tools are also too narrow, but the test banks hid it.** The banks were written against the
  existing tools. The current limits are:
  - one tool call per question (`TOOL_TURNS = 2`; the approved C1b change to 3 was never built);
  - whole sections only, with no product, plant or week filter;
  - truncated rows (inventory has 24 rows);
  - four built Brief sections the model cannot read: `root_cause_evidence`, `scenario_comparison`,
    `data_quality` and `system_limitations`.
- **The tool-calling path has no conversation history.** `ask_with_tools` takes no `prior_turns`, so a
  follow-up question starts from zero.
- **Citations cost tokens because of copying.** For each fact the model copies a full
  `{id, tool_name, scenario_id, source_ref, field, value}` object (up to 64). The UI adds the `[n]`
  markers itself.
- **The Buyer restrictions had no recorded business rationale.** The Stage 4 allowlist removed scenario
  inspection, `capacity_analysis` and what-if from the Buyer, and no document gives a reason.

## Decisions

| # | Decision |
| --- | --- |
| Q1 | Build a new **realistic question bank**. An independent agent role-plays a Planner and a Buyer and writes questions **without looking at the tools**; each opening question has follow-ups. |
| Q2 | **Tiered validation.** (a) Hard block for safety rules only: a number without a source, future periods, unavailable metrics (cost, price, customer…), real-data claims. (b) Shape problems are auto-repaired instead of rejected: duplicate facts merged, long segments split, extra segments merged, a missing INSIGHT downgrades the answer to PARTIAL. (c) A hard failure gets **one automatic retry** with the error fed back to the model. The retry counts toward the daily quota. |
| Q3/Q7 | **The model decides how many tools to call.** The prompt no longer fixes a number, and parallel calls are allowed. The backend keeps safety ceilings: at most **4 tool rounds** and **128 KB** of tool results per question, with cost reserved from real usage. When a ceiling is reached, the model answers from what it already has and the answer is marked PARTIAL instead of being refused. |
| Q4 | Expose all Brief sections through `read_planning_section`, including `root_cause_evidence`, `scenario_comparison`, `data_quality` and `system_limitations`. Add optional `product_id`, `plant_id` and `week` filters, applied in the backend, which removes the row truncation. Cost, price, customer and supplier data stay out of scope by design. |
| Q5 | The model returns only `{source_ref, field}` per fact. The backend fills in the value, scenario and tool from the tool result. Number matching stays as strict as before. |
| Q6 | **Supersedes the earlier decision that every number shows `[n]`** (`STAGE8_ANSWER_QUALITY_IMPROVEMENT_PROPOSAL.md:44`). Answers show no inline markers. Below each answer there is a collapsed "Sources (N)" panel grouped by section, plus a "✓ all numbers checked" note. The validation strength does not change. |
| Q8 | The tool-calling path receives the last **3 turns** as question plus a short answer summary, without the previous facts. The prompt says history is only for resolving references, and every number must be read again. |
| Q9 | When the retry still fails, only the segments that could not be verified are dropped, and the answer is shown as PARTIAL with a note. Only safety-rule violations refuse the whole question. |
| Q10 | **Live evaluation:** run the realistic bank before and after the change. To pass, an answer must be **correct for ≥ 85%** of the questions, have **0 wrong numbers shown**, and cost **no more than 2×** the baseline per question. Each live run needs a fresh Owner authorization. |
| Q11 | **Phases:** question bank → P1 (Q5, Q2, Q9) → P2 (Q4, Q7, Q8) → P3 (Q6 UI, plus a fix for the stale what-if range message) → live evaluation. Commit only after the Owner says release. The offline Fake mode supports the new sections and filters. |
| Q12 | **Supersedes the Stage 4 Buyer allowlist.** The Buyer gets the same permissions as the Planner: all sections including `capacity_analysis`, `inspect_synthetic_scenario`, `scenario_comparison` and `simulate_synthetic_what_if`. The disclosure of missing Buyer procurement data (BOM, supplier, PO, MOQ, price, lead time) stays. |

## Unchanged

- The Planning Engine, allocation, KPI and other business rules.
- The rule that every number shown must match a verified fact or a checked calculation.
- Fail-closed handling of safety violations.
- The password gate, the daily and session request limits, and the rule that every live API run needs
  fresh Owner authorization.

## Implementation progress

| Phase | Status | Notes |
| --- | --- | --- |
| Question bank (Q1) | **Done** 2026-12-08 | `evaluation/COPILOT_REALISTIC_BANK_V1.json`: 30 conversations (15 Planner, 15 Buyer), each with follow-ups. |
| P1 (Q5, Q2, Q9) | **Released** 2026-12-10: main `6b62ed3`, Demo `dd0fabb` | See below. Owner Reboot pending. |
| P2 (Q4, Q7, Q8) | Not started | Also: retry for the no-tool path (Owner decision 2026-12-08, P1 point 4). |
| P3 (Q6 UI, stale what-if range message) | Not started | |
| Live evaluation (Q10) | Not started | Each live run needs a fresh Owner authorization. |

### P1 implementation (released 2026-12-10)

Release check: the full suite ran in parallel per module (127 modules, 1,139 tests). 53 tests in 17 UI modules
failed, and the same 53 fail on a clean copy of `6db0812`. They are the known pending UI test updates from
`docs/ui_ux/UI_UX_REDESIGN_PLAN.md` §10.x (for example the missing `copilot` navigation key and the zh default
language), so P1 added no failure. Four Windows-only modules ran 0 tests. Demo: 93 files, fresh-clone manifest
check 0 mismatches.

- **Q5 slim facts.** `EXPLANATION_V2_SCHEMA` facts are `{id, source_ref, field}`.
  `resolve_slim_facts` (`local_tool_orchestrator.py`) copies tool, scenario and value from the verified tool
  result. A reference that is absent or ambiguous is dropped, so any number that relied on it fails its segment.
  The strict check (`structured_answer_check`) is unchanged and still validates the filled-in facts.
- **Q2b repair by code** (`repair_structured_answer`), which never adds a number or a fact:
  - duplicate facts are merged under the first id;
  - segments over 1,200 characters are split at sentence ends, never inside a number;
  - recommendations beyond 3 are merged into the third one;
  - segments beyond 12 are merged with an adjacent segment of the same type;
  - recommendations in a DIRECT answer are dropped;
  - an answer over the depth budget loses trailing segments and becomes PARTIAL;
  - a missing INSIGHT or RECOMMENDATION lowers ANSWERED to PARTIAL.
- **Safety cannot be hidden by repair.** The semantic checks (period, unavailable metric, scenario, metric
  substitution, aggregation) use the model's own claimed status (`semantic_status`), not the lowered one.
- **Q2c one retry** (`cloud_ai_service.ask_with_tools`):
  - Any remaining rule failure triggers one more explanation call, whose instructions are the v2 instructions
    plus feedback built by code from rule identifiers and failing segment numbers only. The phase is
    `EXPLANATION_RETRY` and the feedback is verified in `verify_tool_request`.
  - The retry counts toward the daily quota and the session cost estimate (`_reserve_retry`). When either is
    used up, the retry is skipped and the first answer is salvaged instead.
  - Provider or transport errors are still never retried.
- **Q9 salvage** (`salvage_structured_answer`):
  - Segments with unverifiable numbers, identifiers or citations are dropped and the answer is shown as PARTIAL.
  - The whole question is refused when no FACT segment remains, or when either attempt broke a safety rule.
- **UI notes** (`copilot_view.py`):
  - "part of this answer could not be checked and was removed";
  - "shortened to fit the length limit";
  - "no interpretation or recommendation, shown as partial".

  The generic PARTIAL caption is shown only when no repair explains it.
- **Tests.** The new `tests/test_copilot_coverage_p1.py` has 20 tests. Updated tests:
  - the slim facts in the Stage 7 fake transport;
  - the retry, which is now a third request;
  - the instruction phrases.

#### Owner decisions on the P1 review points (approved 2026-12-08)

1. **Safety classification approved.** These rules refuse the whole question after the retry, and nothing is salvaged:
   - `PERIOD_MISMATCH`
   - `STATUS_INCONSISTENT`
   - `SCENARIO_MISMATCH`
   - `METRIC_SUBSTITUTION`
   - `AGGREGATION_UNDISCLOSED`
   - `QUANTITY_FOR_UNSUPPORTED_PERIOD`
   - `QUANTITY_FOR_UNAVAILABLE_METRIC`
   - `SCENARIO_MISMATCH_UNDISCLOSED`
   - `REAL_DATA_CLAIM` (point 2)

   Everything else is retried and then salvaged.
2. **New rule `REAL_DATA_CLAIM` (implemented in P1).** `real_data_claim()` in `local_tool_orchestrator.py`
   rejects text that presents the synthetic plan as real, live or company data. Examples:
   - "real company data"
   - 「真實資料」
   - 「貴公司的資料」
   - 「即時數據」
   - "live data from the ERP"

   Two kinds of wording are allowed:
   - **Negated disclosures**, such as "synthetic, not real data" and 「不是真實資料」.
   - **"Actual" or 「實際」 meaning observed rather than planned.** These count only with a company or
     customer qualifier, so that refusals do not rise.

   The rule applies to v2 answers in every status and to the Cloud no-tool path (`NT_REAL_DATA_CLAIM`). It has
   a retry hint and a UI message.
3. **The retry may cost one turn outside the per-question cap until P2.** P2 replaces it with real-usage
   reservation (Q7).
4. **The no-tool path gets a retry in P2.**
