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
| P2 (Q4, Q7, Q8) + Q12 | **Released** 2026-12-10: main `9ae440a`, Demo `da0f4f9` | See below. Includes the no-tool retry (P1 point 4) and Q12 option A. Owner rebooted 2026-12-10. |
| P3 (Q6 UI, stale what-if range message) | **Released** 2026-12-10: main `c710765`, Demo `49a5455` | See "P3 implementation" below. Owner Reboot pending. |
| Live evaluation (Q10) | **Run 2026-12-10; bar not met** | 53 % correct of 83 scorable turns, 7 turns with a wrong number. See `evaluation/COPILOT_REALISTIC_EVAL_REPORT.md`. Owner decisions pending. |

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

### P2 implementation (released together with Q12 option A, 2026-12-10)

Release check: full suite in parallel per module, 1,173 tests. Against the P1 baseline, the new failures were
all `TOOL_TIMEOUT` under parallel load (the 20 s per-call limit while another scenario's Brief is rebuilt),
plus one P5 Brief build that was BLOCKED under the same load. Each affected module passed when rerun alone. The
only other failure is `test_unknown_rule_keeps_the_generic_message`, which also fails at `6db0812`. Demo: 93
files, fresh-clone manifest check 0 mismatches.

- **Q4 all sections and filters.**
  - The v2 Cloud path (`copilot=True` in `local_tool_definitions`, `validate_local_tool_call` and
    `LocalPlanningToolGateway`) offers all 9 Brief sections: the old 5 plus `root_cause_evidence`,
    `scenario_comparison`, `data_quality` and `system_limitations`.
  - `read_planning_section` and `inspect_synthetic_scenario` take optional `product_id`, `plant_id` and
    `week` filters. Strict mode lists them as required and nullable; null means no filter.
  - `filtered_records` (`local_tool_gateway.py`) applies the filters in the backend. A product may be
    named by code (PRD-n) or by its exact Product_Name, which is resolved through the Brief. Records
    without the filtered field are left out. A filtered result carries `filters`, and the provenance
    recheck recomputes the same filter.
  - The Stage 6 definitions and rehearsal are unchanged (5 sections, no filters, one call).
  - **Not done: removing row truncation** (architecture; see review point 1).
  - Q12 (see below): on the Copilot path the Buyer has the same tools and sections as the Planner.
- **Q7 model-chosen tool rounds.**
  - The v2 selection allows parallel calls (`parallel_tool_calls: true`). After each round of results,
    the answer turn offers the tools again, so the model either calls more functions or answers.
  - Ceilings per question:
    - `MAX_TOOL_ROUNDS = 4`;
    - `MAX_TOOL_CALLS = 8` (Claude's choice; not set by the Owner);
    - `TOOL_MAX_RESULT_BYTES = 131,072`;
    - US$0.04 (`TOOL_QUESTION_RESERVE_USD_CAP`), which now includes every turn and the retry, closing
      P1 point 3.
  - A call that returns no verified data gets a code-built output `{status: NOT_AVAILABLE, reason}`
    instead of refusing the question. Reasons: no matching rows, empty section, duplicate call, call or
    result limit.
  - When a ceiling stops further reads, the answer is marked PARTIAL with repair code
    `TOOL_LIMIT_REACHED`, and the UI shows a note. If no call returned verified data, the question is
    refused (`TL_` + reason).
  - Each turn is reserved from its real request size (bytes as the token proxy, plus 8,000 output
    tokens). After the response, the reservation is settled down to the provider-reported usage. An
    optional tool turn is offered only if a worst-case answer turn still fits under the cap.
  - Results from different sources reuse `s1…sN` refs, so `namespace_execution` gives every further
    (tool, scenario, what-if inputs) source a letter suffix (`s14` → `s14b`). Values are unchanged.
  - The daily quota counts each question once and the retry once more. Extra tool rounds add cost, not
    quota.
- **Q8 history.**
  - `ask_with_tools(prior_turns=...)` carries up to 3 `{question, answer}` pairs as
    `conversation_history`: the question is at most 500 characters and the answer at most 400. The
    answer text comes from FACT and INSIGHT segments only, never facts.
  - The instructions say the history is only for resolving references, and every number must be read
    again. A number that appears only in the history fails validation.
  - The UI keeps the last 3 answered questions per Context and role, and shows a note when history is
    used.
- **No-tool retry (P1 point 4).**
  - A rejected reply without a function call gets one `SELECTION_RETRY`, with code-built feedback and
    the tools still available. The retry counts toward the daily quota.
- **Offline preview (Q11).**
  - The keyword preview also reads the 4 new sections.
  - One PRD-n, PLT-n or YYYY-MM-DD in the question becomes a filter.
- **Tests.**
  - New: `tests/test_copilot_coverage_p2.py` (30 tests).
  - Updated: the Stage 7 fake transport, the no-tool retry, and the v2 instruction expectations.
  - Copilot-related set: 260 tests, 1 failure (`test_unknown_rule_keeps_the_generic_message`, which also
    fails at `6db0812`).
  - Full suite (parallel per module): 1,169 tests. Two failure kinds were new against the P1 baseline,
    and both are resolved:
    - **Stage 6 usage-ceiling tests.** The Stage 6 ceiling is now kept at 64,000. 192,000 applies only
      to v2.
    - **One P2 test.** It timed out under load and passes alone.

#### Measurements (extended demo, offline)

- Selection request bytes, with 3 history turns: Planner 9,882; Buyer 7,599.
- Final request with 6 full-section results: 123,457 bytes (101,358 bytes of results).
- At the test price (US$0.10 / US$0.50 per million), a worst-case answer turn reserves US$0.0232.
- One `inspect_synthetic_scenario` call takes about 10.4 s, because it rebuilds the other scenario's
  Brief. The gateway limit is 20 s per call, and calls run one after another.

#### Review points for the Owner (P2)

1. **Row truncation (architecture).** Q4 said filters "remove the row truncation", but the gateway can
   only filter rows the Brief already holds. On the extended demo, inventory holds 24 of 385 rows and risk
   holds 48 of 408. Removing truncation needs either a Brief contract change (today at most 64 records
   per section and 256 sources) or a new verified read of the Planning Run tables in the gateway. Not
   implemented; Owner decision needed.
2. **Per-request input cap 64,000 → 192,000 bytes** (`TOOL_MAX_INPUT_BYTES`; v2 usage ceiling
   `COPILOT_MAX_INPUT_TOKENS`). This is needed so that 128 KB of results (Q7) fit into one request. It
   changes the 2026-12-05 number. Per-question cost stays capped at US$0.04.
3. **`MAX_TOOL_CALLS = 8`.** Claude's choice; the Owner only set 4 rounds.
4. **Q12 phase.** Resolved 2026-12-10: option A, released with P2 (see below).
5. **Latency.** Several `inspect_synthetic_scenario` calls in one question can take 10 s or more each,
   and slower Cloud hardware could hit the 20 s per-call timeout. Check during the live evaluation.

#### Q12 option A (Owner decision 2026-12-10, released with P2)

Before choosing, the Owner asked whether the two roles are still needed. The assessment found these
differences on the Cloud tool path:

- **Tools and sections.** The Buyer had fewer: no `capacity_analysis`, `inspect_synthetic_scenario`,
  what-if or `scenario_comparison`. Questions that needed them were refused.
- **Routing hint.** The Buyer's tool description had a purchasing routing hint.
- **Suggested questions.** They differ in the UI.
- **Answer instructions.** These are the same for both roles.
- **Procurement-data disclosure.** `BUYER_MISSING_DATA` is never sent on this path: the routing context
  is identity only. Both roles get the same `not_in_plan` glossary list (lead time, price, supplier
  performance, purchase order, MOQ, bill of materials and so on). So keeping that disclosure, as Q12
  required, needs no Buyer-specific code.

The Owner chose **option A**: one permission set, and the role selector is kept as a viewpoint that only
changes the suggested questions.

- **Code.** On the Copilot path (`copilot=True`), `local_tool_definitions` gives both roles the same 3
  tools and all 9 sections, and `validate_local_tool_call` applies no role check. The purchasing routing
  hint moved into the shared `read_planning_section` description. The offline preview no longer refuses
  Buyer capacity or scenario questions.
- **UI.** The selector reads "Viewpoint (changes the suggested questions)" / 「觀點（切換建議問題）」. The
  ROLE_FORBIDDEN message no longer names the Buyer.
- **Unchanged.** The Stage 6 rehearsal and the compact profile keep the Stage 4 allowlist.
  `decision_prep.PROFILE_SECTIONS` is untouched; the gateway reads the Brief directly. The evaluation
  bank keeps its Planner and Buyer questions as two personas.

**Owner approval 2026-12-10:** review points 2 (per-request input cap 192,000 bytes on the v2 Copilot path) and 3 (MAX_TOOL_CALLS = 8) are approved as released. Point 1 (row truncation) is still open.

### Row truncation option B and two-decimal numbers (Owner decisions 2026-12-10)

- **Option B (review point 1).** The Owner asked what lifting the truncation is for. The practical problem:
  questions about a specific product, or a ranking, fail or mislead when the row is not in the Brief, and the
  rows kept were in source order, not by importance. Options: A disclose only, B problem rows first, C a new
  verified query path (architecture change). The Owner chose **B**. `builder._problem_rows_first` (Copilot
  profile only) orders detail rows before the per-section limit: inventory rows by `Ending_Backlog` and
  `Ending_Horizon_Backlog` (largest first), capacity pools with `Workload_Shortage` by `Unmet_Workload`, failed
  data checks first. Summary rows keep their position; ties keep source order; values and `source_ref` indexes
  are unchanged. risk_analysis already follows the engine's risk order. Extended demo, Baseline: inventory rows
  with ending backlog kept went from 0 of 23 to 23 of 23. Capacity pools (52) are not truncated, so only their
  order changes. Option C stays open for a future decision.
- **Two decimals (Owner request).** Answers showed numbers with many decimals. The v2 instructions now ask for
  any number with more than two decimals to be rounded to two. The segment check accepts a quantity rounded to
  exactly two decimals (`_quote_candidates` min_decimals 2), and still accepts an exact copy. Coarser rounding
  (for example 1235 for 1234.5678) is still rejected. The UI rounds any remaining bare number with three or more
  decimals in the answer text to two decimals (`_two_decimals`); dates, identifiers and percentages are untouched.
- Released 2026-12-10: main `0626f06`, Demo `95f8a8e` (93 files; fresh-clone manifest check 0 mismatches). The Owner rebooted after the P1/P2 releases; this release needs another Reboot.
- Tests: `tests/test_copilot_option_b_and_decimals.py` (5). The Brief and Copilot modules (468 tests) show no
  new failures against the P2 release run.

### P3 implementation (released 2026-12-10: main `c710765`, Demo `49a5455`, 93 files, fresh-clone manifest check 0 mismatches)

- **Q6 Sources panel.** Answer text has no inline `[n]` markers (INSIGHT and RECOMMENDATION included). Below
  the answer: a caption "✓ All numbers checked against the planning results (calculations recomputed by code)"
  when the answer cites facts, then a collapsed expander "Sources (N)". The expander groups the cited numbers by
  Brief section, in answer order, with localized section names; what-if results form their own group. Each line
  reads `[n] row · field: value`: the row names the product (display name), plant, week, check or metric of the
  cited record, plus the scenario when the answer used several. Values show at most two decimals. The checked
  calculations follow; their `[n]` tags refer to these lines. Run, Scenario, Context and section stay as a
  "Technical details" caption. `source_groups()` is pure so it can be tested. Validation is unchanged.
- **Legend.** It no longer mentions `[n]`: "Sentences marked (Interpretation) are the AI's reading, not checked
  facts. Open Sources to see where each number comes from."
- **Stale what-if range message.** The "range" message said "plant P1, demand ×1.0–1.2, capacity ×0.8–1.0" (the
  Stage 6 range). It is now built from `WHATIF_DEMAND_BOUNDS` / `WHATIF_CAPACITY_BOUNDS` (currently demand
  ×0.0–1.5, capacity ×0.0–1.0, any plant of this plan). It also covers invalid product, plant or week filters,
  and `SCENARIO_ARGUMENTS_INVALID` now maps to it.
- Tests: `tests/test_copilot_coverage_p3.py` (5). `test_stage8_answer_ui` now expects no marker and the checked
  note; that module is among the known pending UI test updates (§10.x). An AppTest render of the answer and the
  panel in zh-TW showed no exception.

### Fixes after the live evaluation (Owner decisions 2026-12-10: items 1, 2 and 3 = C1; release together)

Cost note for the Owner: one question makes several provider requests by design (P1/P2): one selection turn, up to
three further tool rounds, one answer turn and up to one retry. The evaluation used 252 requests for 90 questions
(about 2.8 per question; Owner's dashboard: 293 → 545 requests, US$0.42 → US$0.59). So the cost was about US$0.0019 per
question and US$0.0007 per request, against about US$0.0014 per request before. The Q10 cost criterion
(≤ 2× baseline per question) holds.

- **C1: the Copilot Brief keeps every row.** `builder` keeps all candidates for the Copilot profile (option B order
  kept). The contract has a Copilot validator with Run-sized caps (20,000 records per section, 60,000 sources,
  16 MiB) and the record `oneOf` dispatched on `kind`. The dispatch is equivalent to the `oneOf`, because every
  branch requires its own kind constant. Brief build plus validation on the extended demo: about 7 s for 942
  sources and about 1 MB, faster than the truncated Brief before (about 10 s).
  - The Copilot routing context no longer lists every source ref (`source_refs: []`); tool results carry their own.
  - The preview size cap follows the Brief cap.
- **C1: bounded, code-sorted reads.** `read_planning_section` and `inspect_synthetic_scenario` take `sort_by`,
  `sort_order` and `limit`. Without them a read returns the section's usual row count (`COPILOT_SECTION_RECORDS`,
  at most 64) in Brief order. With `sort_by`, code ranks the most common record kind that has the field, so
  summary rows are left out; ties keep Brief order. A `limit` above 64 is clamped.
  - Every Copilot result reports `selection` {matched_rows, returned_rows, sort_by, sort_order}.
  - Trailing rows are dropped until the result fits 40,960 bytes.
  - A field that cannot be ranked returns NOT_AVAILABLE `SORT_FIELD_UNAVAILABLE`.
  - The gateway re-derives the same projection when it verifies a result.
- **Item 2: more data.**
  - Copilot `capacity_analysis` pools are now `plant_week` records with `Plant_Week_Capacity_Utilization`
    (Allocated / Available, the plant summary's definition, from `planning_risk.plant_week_utilization`).
  - `planning_summary` adds one `product_plant` record per product (plant, name and priority, from
    `planning_risk.product_plant_map`).
  - Copilot what-if results add one `PLANT_IMPACT` record per plant. Each gives what-if and Baseline bottleneck
    weeks, unmet workload and utilization, from the engine's plant summary of the same run. Utilization is null
    when a plant has no capacity.
  - The history summary of a what-if answer starts with `[What-if run: plant_id …, demand_multiplier …,
    capacity_multiplier …]`. The history instruction says follow-ups keep the parameters they don't change and are
    not forecasts.
  - New catalog entries: `Bottleneck_Weeks`, `Plant_Weeks`, `Baseline_Bottleneck_Weeks`, `Baseline_Unmet_Workload`,
    `Baseline_Capacity_Utilization`.
- **Item 1: number-entity binding.** `entity_binding_reasons` checks each clause, split at 。；;!?！？, line breaks
  and sentence-ending periods. When the clause names products (code or exact name), plants or weeks, every number
  that quotes a cited fact must belong to one of the entities that clause names. Otherwise the reason is
  `NUMBER_ENTITY_MISMATCH`, which gets one retry with a hint and then drops the segment (Q9).
  - "A and B are x and y respectively" passes.
  - Derived numbers, question numbers and facts without that entity type are not checked.
  - The check does not cover a partial sum called a total (RB01.1) or a wrong ranking claim. C1's code-side sort
    addresses those instead.
- **Display:** product and plant codes next to Chinese text resolve to names.
- Tests: `tests/test_copilot_eval_fixes.py` (11 at release; 15 after the re-run fixes). Full suite 1,195 tests: 53 failures, all the same as in the P2 release run (pending UI test updates and the
  known message test).
- **Released** 2026-12-10: main `5532434`, Demo `28cca83` (93 files; fresh-clone manifest check 0 mismatches). Owner
  Reboot pending. A re-run of the realistic bank needs a new Owner authorization.

### Re-run of the realistic bank and follow-up fixes (2026-12-10)

- Owner-authorized re-run of the 90 questions on Demo `28cca83`. Results: 62.5 % correct (55 / 88 scorable), 81 %
  correct or partial, 1 wrong-number turn (RB05.1). The first run had 53 % correct and 7 wrong-number turns. Details
  are in `evaluation/COPILOT_REALISTIC_EVAL_REPORT.md`. The Q10 bar is still not met.
- Follow-up fixes inside the approved items:
  - "Respectively" lists are checked in order, including a list given in the previous sentence. Names that contain
    digits are not read as numbers.
  - The tool description points weekly utilization rankings to `Plant_Week_Capacity_Utilization`.
  - `sort_order` without `sort_by` is ignored. An out-of-range `limit` falls back. An unknown `sort_by` returns
    NOT_AVAILABLE instead of `ARGUMENTS_SCHEMA_INVALID`.
  - Validated Briefs of other scenarios are cached per harness and Run, so comparisons do not hit the 20 s tool
    timeout twice.
- Owner preference: later re-runs run first only the questions that did not meet the bar (`--only`).
- **Released** 2026-12-10: main `dc8c6a0`, Demo `deca706` (93 files; fresh-clone manifest check 0 mismatches). Owner
  Reboot pending. Tests: Copilot/Brief modules show no new failures against the P3 baseline.

### Fixes for the open wrong-decline categories (Owner request 2026-12-10, before the 18-conversation re-run)

- **Product-week data (RB08.1, RB08.3, RP04.3).** The Copilot `inventory_analysis` rows are now `product_week`
  records (`planning_risk.product_week_detail`), the engine's allocation row with the product name. Each record adds
  the week's demand (`Scenario_Qualified_Demand`), delivered (`Fulfilled_Current_Qty`), short
  (`Current_Unfulfilled_Qty`), backlog delivered (`Fulfilled_Backlog_Qty`), `Lost_Sales_Qty`, `Allocated_Workload`,
  `Unmet_Workload` and `Allocation_Order`. The compact profile keeps `inventory`.
- **Weekly trends (RB09.1, RP11.1).** Copilot weekly service rows are now `service_week` records. They add the
  week's `Scenario_Qualified_Demand`, `Ending_Inventory`, `Ending_Backlog` and `Ending_Horizon_Backlog`, from the
  published `performance_result` rows.
- **Where the data is.** The Copilot tool description now lists what each section holds:
  - the product-week history: `inventory_analysis` filtered by product;
  - the products that used a plant-week's capacity: risk drivers filtered by plant and week, sorted by
    `Product_Allocated_Workload`;
  - weekly totals: `service_analysis`.

  It also says to state the date used for a "week N" reference, counting plan weeks from the planning start week.
- **Hypothetical demand changes (RP09.1–.2, RB06.1).** The what-if description and the answer instruction now say
  that a hypothetical demand or capacity change is a what-if, not a forecast request:
  - `demand_multiplier` applies to every product at every plant;
  - for a demand-only change, use any plant with capacity ×1.0;
  - when the question names a future period or only some products, answer PARTIAL.

  Combined follow-ups ("and P1 −10 % at the same time", RP09.3) set both multipliers in one call and build on the
  `[What-if run: …]` history.
- **Numbered lists (RB03.1).** Item markers such as "1." or "2)" at a line start or after a list separator are no
  longer checked as numbers. Ranks written in text are still checked.
- New catalog entries: `Fulfilled_Backlog_Qty`, `Current_Unfulfilled_Qty` and `Allocation_Order`. The new unit ORDER
  is excluded from arithmetic, like PRIORITY.
- Not addressed: why RP09.1 failed closed with `EX_DERIVED_NUMBER_UNVERIFIED`. The rejected draft is not captured,
  so the cause is unknown; the re-run will show whether it recurs.
- **Released** 2026-12-10: main `0619972`, Demo `7c720ad` (93 files; fresh-clone manifest check 0 mismatches). Full suite
  1,202 tests: no new failures against the previous release run. Owner Reboot pending. Next: re-run of the 18
  conversations that had a turn below the bar (Owner-approved plan; needs the Owner's run authorization after Reboot).

### RP09.3 fix (Owner decision 2026-12-10: fix, then release together with the Secrets fix)

- In the Copilot what-if result, the scenario-wide `Bottleneck_Plant_Weeks` moved from the `PLANT_WEEK_CONSTRAINT`
  record, which also carries the binding plant's `Plant_ID`, to the scenario KPI records:
  `SIMULATED_SCENARIO_KPI` for the what-if and `BASELINE_KPI` for Baseline. A plant record now carries only that
  plant's values. Each plant's own count is in its `PLANT_IMPACT` record, and the counts add up to the scenario
  value (tested).
- The compact (Stage 6) profile is unchanged.
- **Released** 2026-12-10 with the Secrets fix: main `26ab54e`, Demo `fc32018` (93 files; fresh-clone manifest check 0
  mismatches). Owner Reboot pending.

### Rejected-draft diagnostics (Owner request 2026-12-11)

- When an answer is refused after the retry, the refusal (`CloudAIRejected`) keeps `diagnostics` in memory, one
  entry per attempt (first, then the retry). Each entry holds:
  - the rejection reasons and the model's claimed status;
  - per segment: type, text (up to 600 characters), cited source fields, unknown fact ids, and the segment's own
    failing reasons and tokens.

  `_segment_number_reasons` collects the failing tokens; `rejection_diagnostics` builds the entries.
- Logs keep only reason codes, as before. The text is never logged and never part of the error message (tested).
- **Shown only in a debug view:** the AI must be unlocked and the URL must have `copilot_debug=1`. The view is an
  expander labelled "Rejected drafts (diagnostics, not an answer)". Without the parameter nothing is shown (tested).
- The realistic-bank runner's `--debug-drafts` opens the app with the parameter and stores the expander text as
  `rejected_drafts` for FAIL_CLOSED turns.

### Fill rate: option C (Owner decision 2026-12-11)

- **Before:** "fill rate" was RELATED to Demand_Fulfillment_Rate (decision 2026-12-02). An answer that claimed
  ANSWERED was rejected (METRIC_SUBSTITUTION), so fill-rate questions were refused or only partly answered.
- **Why not equate them:** Demand_Fulfillment_Rate (HORIZON_ORIGIN_COHORT) also counts demand that was delivered
  later from backlog within the horizon. In Baseline it is 94.14%, while the in-week fill rate is 87.11%. Equating
  the two would overstate fill rate by about 7 percentage points.
- **Why not ask the user:** asking costs an extra turn and an extra API call, and most users cannot tell the two
  definitions apart.
- **Decision (option C):**
  - Add a new Copilot field, `In_Week_Fill_Rate`, defined as Fulfilled_Current_Qty ÷ Scenario_Qualified_Demand.
    It is undefined when demand is 0.
  - It is computed by `planning_risk.in_week_fill_rate` / `service_fill_detail` from existing engine columns.
  - It appears on the copilot `service_total` row (new kind for the scenario row), the `service_week` rows, the
    `risk_detail` rows and the `product_week` rows. Per product, `risk_detail` also gains
    Scenario_Qualified_Demand and Fulfilled_Current_Qty.
  - "fill rate / 填充率 / 訂單滿足率 / 即時滿足率" is now EQUIVALENT to In_Week_Fill_Rate. An ANSWERED reply must
    cite it.
  - The glossary and the data map tell the model to also give Demand_Fulfillment_Rate and explain the difference.
- **Unchanged:** Demand_Fulfillment_Rate and every engine KPI. The new field exists only in the Copilot Brief; the
  engine outputs and dashboards do not change.

### Fixes for "not available" answers and unit labels (Owner request 2026-12-11)

**Class 1: the answer said a value was not available although the plan has it.**

- **RP02.2:** the copilot `service_total` and `service_week` rows now carry `Current_Demand_Unfulfilled_Qty`,
  the demand not delivered on time (in its week). It is computed as Scenario_Qualified_Demand − Fulfilled_Current_Qty.
  - This equals the sum of the allocation rows' Current_Unfulfilled_Qty for every scenario and week (checked).
  - Baseline value: 989.65.
- **RB03.2:** `risk_detail` rows now carry `Opening_Inventory_Qty` and `Opening_Backlog_Qty` (the product's opening
  position, already in the product risk ranking). A question about opening inventory no longer needs 384
  product-week rows.
- Both are new catalog entries, so they can be used in arithmetic checks.
- The data map lists the new fields and asks the model to check the map before saying a value is not available.

**Class 3: a wrong unit was written next to a number (RB06.1: EqWU workload written as 件).**

- New rejection reason `NUMBER_UNIT_MISMATCH`, checked together with the entity binding. It fires when a
  number written next to a unit word is the wrong unit for its cited facts:
  - the number equals cited facts that are all EqWU, but is followed by 件, 個, units or pcs;
  - the number equals cited facts that are all EA, but is followed by EqWU.

  Numbers that match facts of both units are not judged.
- A retry hint and a units rule in the data map tell the model what to write instead. In the UI the reason belongs
  to the "number" group.

### Item A: clarify ambiguous terms with fixed options (Owner decision 2026-12-11, trial)

- **Problem (RB05.1):** "out of stock" can mean two things in this plan: demand not delivered in its week, or no
  inventory at the end of the plan. An answer said "none runs out" because ending inventory was positive, even
  though two products had demand that was not delivered in its week.
- **Rejected alternatives:**
  - *A text check on interpretation sentences:* it would wrongly block correct sentences such as "no lost
    sales; undelivered demand is kept as backlog", which makes more answers PARTIAL and adds retries.
  - *The AI deciding when to ask:* it would ask inconsistently, add an API call, and its options might not
    match the plan's measures.
- **Decision:**
  - `src/ai_copilot/clarification.py` lists ambiguous terms (out of stock, fill rate). Each term has fixed
    options that name plan measures: in-week, end of plan, or both (the default).
  - If a question uses such a term without saying which measure it means, the UI shows the options before any AI
    call.
  - The chosen meaning is appended to the question in plain words. The tool request question limit was raised
    from 500 to 800 characters for this; the user's own text stays at 500.
  - A term is asked once per plan and role. Pressing Ask again chooses the default.
  - The instructions tell the model to state the definition it used.
- **Item D, same change:** the instructions require plain-language explanations of plan rules (Owner: never
  assume the user knows our rules):
  - CARRY_FORWARD backlog;
  - the ending backlog as the upper bound of lost sales if backlog were dropped (a hypothetical the plan does
    not simulate);
  - the two meanings of out of stock;
  - EqWU.
- **Evaluation runner:** it clicks the default option and records the prompt as `clarification`.

### Chat room (Owner decision 2026-12-11)

- **Before:**
  - The AI already received the last three questions with short summaries (Q8, unchanged).
  - The page showed only the newest answer, so earlier answers disappeared.
- **Now:**
  - Every question and its full answer (status, sources, what-if inputs) stay in a chat log above the question
    box, in order. There is one log per plan and role, kept in the browser session only.
  - Showing earlier turns makes no AI call. What the AI receives does not change: the last three summaries.
  - Refused answers stay in the log as turns. With `copilot_debug=1`, their rejected-draft diagnostics appear in
    the log too.
  - Refusals before any AI request (pacing, budget, access, configuration) are shown once and are not turns.
  - **Demo limit:** 10 questions per conversation. After that the Ask button is disabled until the user presses
    "New conversation", which clears the log, the AI history and the chosen term meanings.
- **Evaluation runner:** a result is the new user/assistant pair at the end of the log. The FAIL_CLOSED ref and
  the rejected drafts are taken from the newest turn.


### Items 1–5 after the RB03/RB05 re-run (Owner decision 2026-12-12: do all five, then release)

**Item 1: a "none / no" claim against a cited shortfall (RB05.1).**

- **Problem:** an answer said no Baseline-healthy item runs out in Demand_Surge, while the same segment cited Sports
  Cap's in-week shortfall of 9.6. The claim has no number, so the number checks could not see it.
- **Rule:** new rejection reason `NEGATION_CONTRADICTS_FACT`. A segment is rejected when:
  - it makes a none / no / never / not any / will not run out / 沒有 / 不會缺貨 claim; and
  - it cites a shortfall value above 0, and that value is not written in the segment.
- **Shortfall fields:** undelivered demand, the first-shortfall amount and the shortfall-week counts, backlog,
  lost sales and unmet workload.
- **Not treated as a denial:**
  - "no inventory" or "沒有庫存": that states a stock-out;
  - "沒有在當週交貨", "沒有交貨" or "沒有被滿足": that describes undelivered demand;
  - "no lost sales": the plan's CARRY_FORWARD rule. This claim is checked only against `Lost_Sales_Qty`.
- **Handling:**
  - It runs with the entity and unit checks, so the retry, salvage and debug view apply.
  - The retry hint asks the model to name the short items with their values, or to remove the fact and the claim.
  - The UI explanation is a new group, "contradiction".

**Item B: product shortfalls in what-if results (RB06.2).**

- A Copilot what-if result now ends with `PRODUCT_SHORTFALL` records. There is one for each product with demand not
  delivered in its week, in the what-if or in Baseline. All values come from the same engine run.
- **Fields:**
  - `Current_Demand_Unfulfilled_Qty` and `Baseline_Current_Demand_Unfulfilled_Qty`;
  - `First_Shortfall_Week` and `First_Shortfall_Qty` (that week's amount), and `Baseline_First_Shortfall_Week`;
  - `Shortfall_Weeks` and `Baseline_Shortfall_Weeks`;
  - `Ending_Backlog` and `Baseline_Ending_Backlog`;
  - `Product_Name`.
- **Order:** earliest first-shortfall week first; products short only in Baseline come last. Ties: the larger
  what-if shortfall first, then product code.
- **Limits:**
  - At most 64 records per result (the output schema).
  - Engine float noise below 1e-9 is shown as 0.
  - Extended demo, demand ×1.15: 18 records, 10,962 bytes (cap 40,960).
- **Not included: a week-by-week product list.** About 24 products × 16 weeks would exceed the tool result cap. The
  first week, its amount and the number of short weeks answer "which first" and "how many".

**Item C: product timeline on the published plan (RB09.2/RB09.3).**

- `planning_risk.product_stock_timeline` gives each product its first and last shortfall week, its zero-stock weeks
  and its stock recovery week. A product's week is the sum of its plants' rows for that week.
- **Risk rows:** these fields are added to every `risk_detail` row:
  - `First_Shortfall_Week`, `First_Shortfall_Qty`, `Last_Shortfall_Week`, `Shortfall_Weeks`;
  - `First_Zero_Inventory_Week`, `Zero_Inventory_Weeks`;
  - `Inventory_Recovery_Week`: the first later week that ends with stock above zero.
- **Missing dates:** a date is null when the event never happens; its value state is `NOT_APPLICABLE`.
- **Documentation:** the data map describes the new fields. New fields are catalog entries, and the `WEEKS` unit
  text now reads "count of weeks or plant-weeks".
- **Note (extended demo):** most products end most weeks with no stock, because production covers only net demand.
  So the first zero-stock week is often the first plan week. Recovery happens only when receipts or a lower demand
  week leave stock.

**Item E: decisive recommendations (RP12, RB11).**

The instructions now require recommendations that:
- start with the action recommended first and say why it comes first;
- name the product, plant or week and the cited value that justifies it, for example `Risk_Rank`, the in-week
  shortfall or the plant's unmet workload;
- use this plan's levers: Planning_Priority, capacity at a named plant and week, expediting a product, or accepting
  the backlog.

For "what should I do / expedite / prioritize" questions, the answer follows the engine's risk order and always
gives at least one recommendation, without "it depends" or "consider monitoring". Recommendations stay advisory and
unverified, as before.

**Item 5: partial-answer note.** The note now names what is missing:
- no interpretation;
- no recommendation;
- or both.

Before, RB06.2 said the interpretation was missing when only the recommendation was (a what-if answer is DECISION
depth).

**Known issue (pre-existing, unchanged):** a what-if with demand ×0 fails closed with `SCENARIO_RESULT_INVALID`,
because the scenario fulfillment rate is undefined when there is no demand.

**Release:** main `ba9d117`, Demo `32da9b3` (94 files; fresh-clone manifest check: 0 mismatches). Owner Reboot pending; a re-test of RB05, RB06, RB09, RB11 and RP12 needs a new live-run authorization.
