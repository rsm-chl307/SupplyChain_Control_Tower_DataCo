# Project Journal

> **Route B planning record — 2026-11-17:** [Specification package](../improvement_program/README.md) prepared for owner review; no improvement WP implemented or authorized. Legacy stage completion records below retain their historical meaning. Route B Stage 0 owner freeze and every implementation authorization remain separate gates.

## Stage 0 — Project Definition

### Objective

Define the business problem, planning decision context, scenarios, architecture direction, constraints, success criteria, and future AI boundary for the Scenario Planning extension. Stage 0 is documentation only.

### Decisions and Scope

- The completed Control Tower and Power BI dashboard are the baseline monitoring and diagnostic layer.
- Scenario Planning is a separate future layer at Plant × Product × Week, with Scenario added to scenario outputs.
- Baseline, Demand Surge, and Capacity Disruption are required initial scenarios; Priority Shift is optional.
- ABC A/B/C maps to priorities 3/2/1, and the initial capacity-allocation direction is deterministic and rule-based.
- The future flow is Planning Data Layer → Planning Snapshot → Scenario Generator → Allocation → Performance Evaluation → Decision Support → Power BI.
- Stage 0 does not create planning code, allocation logic, scenario outputs, OR optimization, AI/RAG functionality, or changes to existing Control Tower assets.

### Assumptions and Unresolved Items

Inventory and capacity inputs are derived or simulated Control Tower datasets rather than production execution records. Stage 1 must resolve whether `Scenario_Capacity` uses total `Weekly_Capacity` or derived `Available_Capacity`, and whether missing product-week observations should remain sparse or be represented as zero demand. These are planning-data decisions, not Stage 0 implementation changes.

### Current Status

Stage 0 — Project Definition: COMPLETE.

Stage 1 — Planning Data Design: COMPLETE.

Stage 2 — Planning Data Pipeline: COMPLETE.

Stage 3 — Scenario Generator: COMPLETE.

Stage 4 — Decision / Allocation Engine: COMPLETE.

Stage 5 — Performance Evaluation: COMPLETE.

AI-Assisted Planning: FUTURE.

At the time of the Stage 0 entry, Scenario Planning implementation had not yet begun.

### Next Step

Stages 1–5 are complete. Future work is limited to separately approved decision-support extensions.


## Stage 2 — Planning Data Pipeline

### Objective

Convert the approved Stage 1 snapshot preparation into a reproducible, parameterized pipeline without changing the Stage 1 contract.

### Completion Record

Stage 2 is complete. The pipeline loads approved sources, reuses `src/planning_snapshot.py`, validates the full baseline, applies strict inclusive horizon parameters, validates the filtered result, sorts deterministically, and writes a horizon-specific artifact.

### Files and Output

- `src/planning_pipeline.py`
- `tests/test_planning_pipeline.py`
- `data/processed/planning_snapshot_20170101_20171231.csv`
- Example horizon: `2017-01-01` through `2017-12-31`
- Output rows: 1,977

### Validation and Integrity

Seven unittest methods passed, including grouped parameter cases for missing, invalid, reversed, out-of-range, and empty horizons. Source hashes and the full-range Stage 1 baseline artifact remained unchanged. Sparse observations were preserved.

Out-of-range horizons fail explicitly because silently clipping a requested horizon would make the requested parameters inconsistent with the actual analysis period.

No scenario logic, allocation, performance evaluation, or Stage 3 work was started.

### Next Step

Stage 3 — Scenario Generator.


## Stage 3 — Scenario Generator

### Objective

Create deterministic scenario-specific planning inputs from the approved Stage 2 horizon snapshot without changing the baseline snapshot or implementing allocation.

### Decisions and Implementation

The MVP implements `Baseline`, `Demand_Surge_10pct`, and `Capacity_Disruption_P1_20pct`. Demand Surge requires an explicit percentage; Capacity Disruption requires explicit percentage and plant IDs, with optional inclusive week bounds. Scenario IDs encode parameters. Priority Shift remains a future extension. The generator preserves sparse observations, uses `Weekly_Capacity` as scenario capacity, retains `Baseline_Available_Capacity` as context, and adds only the three approved scenario fields.

### Files and Artifact

- `src/scenario_generator.py`
- `tests/test_scenario_generator.py`
- `data/processed/scenario_snapshot.csv`
- Example input: `data/processed/planning_snapshot_20170101_20171231.csv`
- Output: 5,931 rows, 1,977 per scenario

### Validation and Integrity

Nineteen focused tests passed, including parameter failures, scenario calculations, schema, sparsity, scenario-key uniqueness, input immutability, and deterministic repeated execution. The generated artifact has the exact approved 14-column schema. Stage 1 and Stage 2 source code and artifacts remained unchanged. No allocation or performance logic was started.

### Next Step

Stage 4 — Decision / Allocation Engine.


## Stage 4 — Decision / Allocation Engine

### Objective

Allocate scenario production capacity deterministically across eligible products and calculate same-week backlog for the Stage 3 Scenario Snapshot.

### Frozen decisions

Allocation is independent by week at Scenario × Plant × Week. Beginning Inventory covers only its product’s same-week demand. The existing Plant × Product rows are the complete eligibility set; cross-plant transfers and backlog carryover are excluded. Products are ordered by Planning_Priority descending, Net_Demand descending, and Product Card Id ascending. Scenario_Capacity is the shared capacity pool.

### Implementation and artifact

- `src/allocation_engine.py`
- `src/allocation_manager.py`
- `src/allocation_validator.py`
- `tests/test_allocation_engine.py`
- `data/processed/allocation_result.csv`

The real Stage 3 input contained 5,931 rows and produced 5,931 allocation rows. The output retained the sparse input row set and the approved allocation fields.

### Validation and integrity

Eighteen focused tests passed. Full result validation passed, including capacity reconciliation, arithmetic rules, priority ordering, eligibility, deterministic repeatability, and input immutability. Stage 1, Stage 2, and Stage 3 code and artifacts remained unchanged.

No KPI, service-level, utilization, risk, recommendation, optimization, forecasting, AI, dashboard, or Stage 5 functionality was implemented.

### Next step

Stage 5 — Performance Evaluation.


## Stage 5 — Performance Evaluation

### Objective

Evaluate the operational impact of Stage 4 allocation results without changing allocation decisions.

### Frozen decisions

Service Level uses Allocated_Qty divided by Net_Demand, Allocation Rate uses Allocated_Qty divided by Scenario_Demand, and Capacity Utilization uses ratio-of-sums allocation divided by deduplicated Scenario_Capacity pools. Zero denominators use the approved deterministic policies. Backlog is read from Stage 4 and is not carried across weeks.

KPI rows are produced at Scenario, Scenario × Plant, and Scenario × Week levels. Baseline is the comparison reference. Healthy, Watch, and At Risk statuses use only backlog and 100% utilization; no additional thresholds or composite score are used.

### Implementation and artifact

- `src/kpi_engine.py`
- `src/performance_evaluator.py`
- `src/performance_manager.py`
- `tests/test_performance_evaluation.py`
- `data/processed/performance_result.csv`

The real Stage 4 input produced 171 performance rows. All current rows are Healthy because the approved horizon has zero backlog and utilization below 100%.

### Validation and integrity

Sixteen focused tests and the full 60-test repository suite passed. Synthetic cases covered partial allocation, backlog, zero demand, zero capacity, and inventory coverage. The Stage 4 allocation artifact and all earlier artifacts remained unchanged.

No UI, dashboard, AI, recommendation, optimization, or later-stage functionality was implemented.


## Dashboard Integration — End-to-End Runner

### Objective

Provide one reproducible command-level entry point for Stages 2–5 before Power BI integration.

### Implementation

`src/run_planning.py` now composes the existing planning pipeline, scenario generator, allocation manager, and performance manager. It accepts planning horizon bounds, demand surge percentage, capacity disruption percentage, disruption plant, and an optional run output directory. Invalid inputs fail before execution.

The default output convention is `data/processed/scenario_runs/{start}_{end}/`, containing the horizon snapshot plus `scenario_snapshot.csv`, `allocation_result.csv`, and `performance_result.csv`. This protects the approved root artifacts.

Focused runner tests cover valid execution, invalid/reversed horizons, parameter validation, missing/unknown plants, propagation, expected outputs, deterministic reruns, and completed-artifact protection. The full repository suite remains passing.

No Power BI, UI, backend business-rule, or dashboard-page implementation was started. The next step is validating the documented Power BI mapping and then implementing the approved dashboard pages.

## Dashboard Integration MVP

Implemented a separate Streamlit Scenario Planning experience at `dashboard/scenario_planning_app.py` while preserving the completed PBIX Control Tower. The app delegates execution to `src/run_planning.py`, loads prepared Stage 5/4/3 outputs, and provides scenario overview, baseline comparison, and allocation drill-down views. Focused dashboard integration tests pass; no backend business rules, historical artifacts, PBIX pages, or existing Control Tower notebooks were changed.


## Revised three-day planning upgrade — implementation record

The owner replaced the broad six-WP delivery plan with a focused sequential planning target. The implemented vertical slice now runs raw-order eligibility through workload allocation, continuous inventory/backlog, four scenarios, independent validation, KPI output and prepared Streamlit views. Legacy functions and historical artifacts remain separate.

Data inspection traced 588 resampled zero weeks, 11,508 outside-lifespan unknown combinations and 344,529 synthetic replenishment units already embedded in later opening stock. No actual procurement or production standards were found. The new input path therefore requires explicit coverage, factor, capacity, opening-state and receipt assumptions rather than replaying historical simulation stock.

A fully synthetic repeatable fixture and successful CLI run are saved under tmp; they do not approve DataCo's production whitelist. Current evidence, actual test counts and generated run path are recorded in tmp/planning_data_inspection_2026-11-17.md. No completion claim is made for all original WPs or unverified Power BI runtime behavior.


## Revised data strategy — synthetic and user CSV sources

Implemented two portable data modes feeding one canonical bundle and the same planning/validation/scenario/KPI functions. Added working examples, nine header templates, configurable column/status mappings and capability diagnostics. DataCo is an optional reference profile, with owner-approved qualification and separate synthetic planning inputs.

Verified both examples through the CLI and successfully published the optional DataCo reference run after correcting a machine-roundoff-only capacity residual. Original datasets and PBIX remain protected. Reference-free test execution is checked in an isolated copy with no data directory. Final counts and source hashes are recorded in tmp/data_source_extensibility_2026-11-17.md.


## Phase 2 — Planning Risk Summary

Added a presentation-only risk summary to the existing sequential Streamlit results view. `src/planning_risk.py` derives product risk indicators, unique plant-week bottleneck summaries, traceable same-week risk signals, and scenario deltas from the published allocation, capacity-pool, and performance artifacts. Product ending inventory/backlog use each plant-product's final week; capacity aggregation uses the unique Scenario × Plant × Week pools. Risk categories use visible service and inventory signals and do not use a composite score. Risk-driver descriptions are explicitly observational, not causal findings.

The planning engine, allocation policy, inventory simulation, and KPI formulas were not changed. Acceptance testing found and corrected four presentation/data-handling defects: null numeric inputs had been silently skipped during risk aggregation; one plant comparison table requested a column name not returned by its calculation; published empty/incomplete artifacts did not always produce a specific user-facing message; and an optional bottleneck-week KPI was assumed to be present by one comparison view. Numeric risk inputs are now checked for finite values, unmatched capacity pools remain explicitly unavailable, and absent optional bottleneck-week metrics no longer prevent other scenario comparisons. Focused tests cover synthetic edge cases and both SYNTHETIC_DEMO and USER_DATA. Full-suite result after acceptance fixes: 169 tests passed. Streamlit AppTest covered both modes and Combined Stress; browser visual testing was not performed. No Phase 3 recommendation capability was added.

## Phase 3 — WP1 Root Cause Investigation

Extended the Phase 2 Risk Drivers tab into Root Cause Investigation, with product → plant → week and plant → week → product selection, explicit investigation weeks, and entry actions from existing product/plant summaries. The view presents published selected-week demand, production, inventory, receipts, backlog and fulfillment alongside one shared plant-week capacity pool, adjacent calendar-week product states, and all allocation peers in existing Allocation_Order. Observations reuse Phase 2 risk signals and do not establish causal responsibility.

Supporting evidence remains in separate tables at native artifact grain, preventing demand-line/receipt joins from inflating planning quantities. Per-table CSV downloads retain native fields and add the complete investigation context separately. Additional artifact loading reuses manifest path/SHA256 checks, preserves string identifiers, checks run/schema identity and evidence fields, and accepts valid empty external receipts. Original source availability/hash status and source provenance are explicit; missing or changed raw files do not replace intact published evidence. Weekly source-record IDs are not described as business order IDs, and scenario demand increments have no fabricated source orders.

No planning engine, allocation, inventory or KPI formula was changed. Investigation selections only read existing outputs. WP2–WP4 received independent read-only research, with no implementation or automatic expansion of WP1. Future decisions include comparison cohort/policy handling, source-backed simulation versus canonical replay, supported simulation controls and explicit action-rule approval.

Validation: `python -B -m unittest discover -s tests` passed all 181 tests, including USER_DATA and SYNTHETIC_DEMO, both navigation paths, Baseline/Combined Stress, key isolation, allocation-peer/pool reconciliation, adjacent inventory/backlog, empty receipts, missing/tampered source evidence, CSV context/identifier preservation, deterministic selections and no planning/file mutation during investigation. `git diff --check` passed. Streamlit AppTest was used; browser visual testing was not performed. Remaining limits are the existing model's lack of causal attribution, order-level backlog aging and real-world operational event evidence. No commit or push was performed.

## Phase 3 — WP2 specification registration and implementation authorization

The owner authorized sequential WP2.1–WP2.4 implementation. The complete supplied v1.0 design is registered at [WP2 Scenario Trade-off Analysis](../wp2_scenario_tradeoff_analysis_specification.md); stage scope, inspection, verification and audit records are maintained in [WP2 implementation progress](../wp2_implementation_progress.md). Existing WP1 worktree changes are protected. No WP3/WP4 implementation, engine formula changes, cross-run comparison, commit or push is authorized by this work.

## Phase 3 — WP2 Scenario Trade-off Analysis completed

Implemented WP2.1–WP2.4 against the [registered complete v1.0 baseline](../wp2_scenario_tradeoff_analysis_specification.md). The comparison API uses two explicit scenarios in one published sequential_v1 run, fixed reference-priority cohorts and complements, existing KPI calculations, terminal backlog origin distinctions, loss/workload flows, unique shared capacity context, metric-level comparability/POLICY_CONTRAST and native evidence references. Streamlit adds an independent trade-off tab, four context-bearing CSV exports and an explicit side/product handoff into existing WP1 navigation. No new simulation, formula change, cross-run/replay or recommendation functionality was added.

Stage gates passed in order. Final full suite: `python -B -m unittest discover -s tests` — 227 passed, 0 failed, 0 skipped (169.334s). Independent seven-case hand-derived acceptance and a nonzero LOST_SALES oracle passed. Pre-WP2 source/test hashes and existing dashboard function ASTs confirm all core/WP1 logic unchanged; only existing `_sequential_views` gained tab/widget integration. Both pre-existing archived data-mode runs retain their 12 artifact hashes/row counts. Development failures, fixes, commands, file lists and acceptance matrix are recorded in [WP2 implementation progress](../wp2_implementation_progress.md). AppTest was performed; browser visual testing was not. No commit or push.


## Phase 2 presentation implementation — 2026-11-19

Owner-authorized P2-A–E delivered canonical display metadata, English/Traditional Chinese application-owned presentation, stable locale/widget state and existing-flow context guidance. No Run Picker, automatic tab activation, new planning capability or business/data-contract change. CSV-mode language application is an explicit form submit for state only; it never validates or runs planning. Raw IDs/statuses/details and CSV filenames/data remain canonical. At the implementation checkpoint, Chromium Chinese font rendering was unresolved. Subsequent final acceptance records T01–T33 and P2-G00–G08 PASS at their declared layers and recommends Phase 2 COMPLETE — PASS WITH LIMITATIONS, pending owner review. T32 is readable in the tested runtime; CJK fonts remain container-local. Phase 1 deferred items remain unchanged. See the [final acceptance report](../phase_2/PHASE_2_FINAL_ACCEPTANCE_REPORT.md) and [service verification report](../phase_2/PHASE_2_FINAL_SERVICE_VERIFICATION_REPORT.md). No production certification is implied.

## P5 EV-05 exact-count gate — 2026-11-23

One authorized EV-05 Input Token Count request returned 7471 for a specific transient `gpt-6-luna` payload. The integration pins its full and count-projection digests and adds a fail-closed check before paid budget reservation and dispatch claim. Fresh Runs have different digests, so no current paid slot is eligible; seven other cases lack exact counts. Focused offline verification and remaining limitations are in the [P5 readiness update](../ai_copilot/p5_offline_evaluation/P5_PAID_ACCEPTANCE_READINESS.md). No new API request or paid campaign activation occurred during integration.

## Real AI roadmap Stage 5 — Copilot Product Integration authorization (2026-11-30)

Owner authorized Stage 5 planning and conditional implementation in the existing App, with the fixed roadmap ending at Stage 8. This is distinct from the historical Planning Core Stage 5 Performance Evaluation above. The Stage 5 product work packages are authenticated Planner/Buyer context selection, offline local tool integration using the existing Stage 4 contracts/Gateway/Orchestrator, and verified result presentation plus App regression. The detailed plan, progress and acceptance evidence are in `docs/ai_copilot/real_ai_roadmap/stage_5/`. Existing Fake default, fixed `gpt-6-luna`, disabled real-provider configuration, P5 dispatch lock, production no-tool policy and Planning Engine business rules remain binding. Stages 6–8, real API, credentials, Cloud changes and Git publication are outside this authorization. At planning time, all proposed work is within the existing approved architecture and no additional Owner decision is required.

Stage 5 implementation completed locally: the existing authenticated Copilot page now offers Planner/Buyer selection and a clearly labelled offline Planning tool preview; its closed deterministic question adapter calls the existing source-verified Stage 4 Gateway/Orchestrator. Result facts retain source references and Run/Scenario/Context IDs, while the summary is labelled as offline, not real-model explanation. Stale role, question, authentication and Context state is cleared or rejected. Sequential focused checks passed (WP5.1: 7, WP5.2: 32, WP5.3: 14); final App/tool regression passed 78 tests and Planning/WP1/WP2/context regression passed 117 tests. These test sets overlap. Real-model Tool Calling, dynamic AI what-if, browser visual UAT and Cloud behavior remain unverified or future-stage work. No real API call, credential read, deployment, commit or push occurred. Formal Owner acceptance remains separate from local implementation completion.

### Owner acceptance — 2026-12-01

The Owner formally accepted Copilot Product Integration Stage 5, WP5.1–WP5.3, as **ACCEPTED — PASS WITH LIMITATIONS**. The two final relevant suites passed 78 App/tool and 117 Planning/WP1/WP2 tests, 195 test executions total with zero failures. Accepted scope includes role and stale-state handling, the offline Stage 4 tool bridge, source-traceable result presentation and the preserved Fake Q&A path. Real-model Tool Calling, real post-tool explanation, dynamic AI what-if, Cloud behavior and browser UAT remain unvalidated. This acceptance freezes the verified Stage 5 scope; it is not production readiness. Stage 6 Real AI end-to-end validation is the next authorized stage, subject to a separate gate before any credential access or real API call.

## Real AI roadmap Stage 6 — local validation preparation authorization (2026-12-01)

Owner authorized Stage 6 planning and conditional offline implementation after Stage 5 publication. The bounded plan is `docs/ai_copilot/real_ai_roadmap/stage_6/history/STAGE6_IMPLEMENTATION_PLAN.md`: local Responses tool-call contract, source-backed tool/result feedback loop, bounded synthetic what-if using existing Planning functions, and offline E2E/regression review. Stage 3 Dummy Function evidence is capability evidence only, not a completed product tool loop. Real credential access, live Count/Generation requests, production dispatch, Cloud work, and Stages 7–8 remain outside this authorization. Stage 8 is the absolute roadmap endpoint. The original dirty checkout remains preserved while the accepted Stage 5 GitHub commit is `64ca69a7f20903dfcfbff5ce8918054e2f8f08a0`.

Stage 6 offline implementation now includes a fixed-model local Responses request/Count fingerprint contract, a Mock-only two-turn tool/result explanation loop using the approved Stage 4 Gateway and exact source-fact validator, and a Planner-only bounded synthetic what-if that reuses the existing sequential Planning Engine and independent Validator in memory. These are preparation and offline verification, not real-model acceptance or a production route. Test results, remaining limits and the separately required live credential/request authorization are recorded in `docs/ai_copilot/real_ai_roadmap/stage_6/history/STAGE6_EXECUTION_REPORT.md` and `docs/ai_copilot/real_ai_roadmap/stage_6/history/STAGE6_OWNER_ACTION_REQUIRED.md`. No credential access, real API request, Cloud action, commit or push was performed for Stage 6.

### Stage 6 bounded live attempt — 2026-12-01

The Owner subsequently authorized local live validation with a USD 0.25 total ceiling and at most six fresh Count/six Generation requests. The isolated runner explicitly selected Standard tier and reserved USD 0.01 before its first Generation. Planner Count succeeded at 4,811 input tokens; the first real Generation completed with 326 output tokens, but returned no function call for the required source-backed Planner case. The no-tool result triggered the authorized stop rule. No local tool or second model turn ran; Buyer and what-if remained untested. One Count and one Generation were used, with no retry. The token-rate cost estimate is USD 0.00064410, and the conservative budget remaining after holding the full reservation is USD 0.24; actual invoice charge is not verified. Stage 6 acceptance is **BLOCKED** pending a separately authorized new test. See `docs/ai_copilot/real_ai_roadmap/stage_6/history/STAGE6_LIVE_VALIDATION_REPORT.md` and `docs/ai_copilot/real_ai_roadmap/stage_6/history/STAGE6_FINAL_ACCEPTANCE_REPORT.md`. Production defaults and P5 lock remain unchanged; no Cloud, Git publication or deployment occurred.

### Stage 6 handover, remediation review and WP6-R5 — 2026-12-01

Development was handed over from Codex to Claude. The handover audit is in `docs/ai_copilot/real_ai_roadmap/project_handover/CLAUDE_PROJECT_HANDOVER_REPORT.md`. Durable Real AI roadmap records are now kept under `docs/ai_copilot/real_ai_roadmap/<stage>/`, because `tmp/` holds temporary files only. The older `docs/deployment/STAGE_6/7/8_*` documents belong to an earlier deployment numbering and are not the Real AI roadmap stages.

Codex's targeted remediation separated forced (`forced_read`, Planner only) from autonomous (`auto`) tool selection. In auto mode the Planner selection context no longer contains KPI values. The remediation also split the four failure stop codes and completed the Mock two-turn loop for both modes. The independent review accepted it as the offline Stage 6 baseline (`docs/ai_copilot/real_ai_roadmap/stage_6/STAGE6_REMEDIATION_REVIEW_REPORT.md`): the targeted 8-module set passed 52 tests. WP6-R5 then moved the live runner to `scripts/run_stage6_live_validation.py`. The runner now takes the tranche and every request and USD limit from an explicit Owner authorization; the Planner tranche runs forced first and auto second, and safe output item types are recorded before parsing. Seventy targeted tests, including Cloud packaging, passed (`docs/ai_copilot/real_ai_roadmap/stage_6/STAGE6_WP6_R5_LIVE_RUNNER_REPORT.md`). Stage 6 remains BLOCKED until new authorized live evidence exists. No credential was read and no API request was sent.

Owner decisions recorded on 2026-12-01:
- Git write operations and Cloud operations no longer need separate authorization. Credential access and real API requests still need a fresh authorization each time. Destructive Git operations remain prohibited.
- The Stage 8 Cloud deployment will enable the real AI Copilot behind a single Owner-defined password, using the Stage 6 source-verified tool-calling loop (option A) and a USD 10 monthly global spend cap. This replaces the Fake/no-tool production default for the Cloud target only. Local defaults stay Fake. The change will be implemented in Stages 7–8 after Stage 6 acceptance.

### Stage 6 Planner live tranche 1 — 2026-12-01

The Owner authorized one Planner tranche: ≤4 Count / ≤4 Generation, USD 0.10. The pricing was rechecked first and matched the ledger. In the forced case the real `gpt-6-luna` model called `read_planning_section` with valid arguments. The local Gateway executed it, and the `call_id`-linked tool result was fed back in a second Count and Generation (both HTTP 200). The run stopped with `EXPLANATION_OUTPUT_INVALID` because the explanation parser accepted only a single output item, while the model returned `[reasoning, message]`. The explanation content was therefore never validated. The auto case was not sent. Two Count and two Generation requests were used; the estimated cost is USD 0.00118090, and the unused slots were not used for a retry. The parser now ignores reasoning items and otherwise keeps every rule; 72 targeted tests passed. Stage 6 remains BLOCKED pending a newly authorized tranche 2. See `docs/ai_copilot/real_ai_roadmap/stage_6/STAGE6_PLANNER_TRANCHE_1_LIVE_REPORT.md`.

### Stage 6 Planner live tranche 2 and WP6-R6 — 2026-12-01

Tranche 2 (≤4/4, USD 0.10, pricing rechecked) passed the full forced Planner loop with a real model. The model made a `read_planning_section` call, the Gateway executed it, the result was fed back, and the second-turn explanation was validated: all 12 facts matched the source exactly and the summary contained no numbers. The autonomous case then made a valid registered function call, but not to `read_planning_section`, so it stopped with `UNEXPECTED_TOOL_NAME`. Three Count and three Generation requests were used; the estimated cost was USD 0.00137780, with no retry. WP6-R6 now records the selected registered tool name before the gate. It also disambiguates the tool descriptions (active scenario vs a different scenario vs what-if) without changing any schema or rule, and adds an autonomous-only tranche. Targeted tests passed: 74, plus 5 Stage 5 UI tests. The acceptance criterion was not broadened. See `docs/ai_copilot/real_ai_roadmap/stage_6/STAGE6_PLANNER_TRANCHE_2_LIVE_REPORT.md`.

### Stage 6 Planner live tranche 3 — 2026-12-01

Tranche 3 ran the autonomous Planner case only (≤2/2, USD 0.05, pricing rechecked) and **passed**. With only identity and source references in its context and the WP6-R6 tool descriptions, the real model selected `read_planning_section` by itself. The Gateway executed it, and the explanation passed validation with 8 facts that exactly matched the source. Estimated cost: USD 0.00040310. The Planner live scope (forced, autonomous, Gateway, feedback, explanation) is now complete. Autonomous selection passed on 1 of 2 attempts, and reliability across repeated runs is not measured. Buyer and what-if live cases remain. See `docs/ai_copilot/real_ai_roadmap/stage_6/STAGE6_PLANNER_TRANCHE_3_LIVE_REPORT.md`.

### Stage 6 Buyer / what-if live tranche 1 and WP6-R7 — 2026-12-01

The Buyer case (≤4/4, USD 0.10, pricing rechecked) selected `read_planning_section` / `inventory_analysis` by itself, and the role-gated Gateway executed it. The explanation was then rejected with `EXPLANATION_VALIDATION_FAILED`, and the what-if case was not sent. Estimated cost: USD 0.00113780; no retry. The rule that fired is unknown. Two causes are plausible but unproven: the summary may contain digit-bearing identifiers (P-1, P-3), which the no-digit summary rule rejects, or a float may have been quoted as an integer (`6` for `6.0`). WP6-R7 adds diagnostic-only rejection reason identifiers to the safe metadata and leaves the validator itself unchanged. Ninety-one targeted tests passed. An Owner decision is pending: diagnose with a rerun first, or refine the numeric-equality and identifier-digit rules. See `docs/ai_copilot/real_ai_roadmap/stage_6/STAGE6_BUYER_WHATIF_TRANCHE_1_LIVE_REPORT.md`.

### Stage 6 Buyer / what-if live tranche 2 and acceptance assessment — 2026-12-01

The Owner chose to diagnose by rerun and authorized ≤4/4 Count/Generation and USD 0.10; the pricing was rechecked first. The tranche **passed** at 4/4, with an estimated cost of USD 0.00133560. The Buyer case autonomously selected `inventory_analysis`, and its explanation validated with 6 exact facts. The what-if case autonomously called `simulate_synthetic_what_if` with exactly P1 / 1.1 / 0.8. The Gateway ran the Planning Engine in memory without publishing anything, and the explanation validated with 4 exact facts. The cause of the earlier Buyer explanation rejection remains unknown. Every Stage 6 requirement now has real-model PASS evidence. Stage 6 used 14 Count and 14 Generation requests in total, at an estimated USD 0.00607930. Claude recommends **ACCEPT — PASS WITH LIMITATIONS**; the main limitation is single-sample reliability. The Owner decides. See `docs/ai_copilot/real_ai_roadmap/stage_6/STAGE6_FINAL_ACCEPTANCE_ASSESSMENT.md`.

### Owner acceptance — Stage 6, 2026-12-01

The Owner formally accepted Real AI roadmap Stage 6 (Real AI End-to-End Validation) as **ACCEPTED — PASS WITH LIMITATIONS**. The limitations are single-sample live evidence with unmeasured reliability, an unknown cause for one earlier Buyer explanation rejection, mild routing hints in the validation questions, and validation run only in the isolated local path. The product UI still uses the Stage 5 offline adapter. Stage 7 (Cloud Security & Release Preparation) is authorized to start with a specification. Stage 8 remains the final stage.

## Real AI roadmap Stage 7 — Cloud Security & Release Preparation (started 2026-12-01)

The Owner approved the Stage 7 specification (`docs/ai_copilot/real_ai_roadmap/stage_7/STAGE7_SPECIFICATION.md`). The provider-side guarantee is now a dedicated OpenAI project with a **USD 5/month hard limit** ("Enforce a hard limit" ON), revised from USD 10. The official spend-limits guide confirms that alerts alone do not stop traffic. The in-app daily caps only pace usage and are not a guarantee, because they reset when the process restarts. The AI-unlock password is chosen by the Owner and turned into a verifier locally. Planning pages stay public.

WP7.1 fixed a verified release-build break: since Stage 5, a candidate built from `main` could not start, because the Copilot tool modules were missing from the Cloud allowlist. Five reviewed modules were added and the allowlist hash was re-pinned. A new isolated-interpreter startup test fails on the old allowlist and passes now. All 83 Cloud and Copilot tests passed. See `docs/ai_copilot/real_ai_roadmap/stage_7/STAGE7_WP7_1_RELEASE_BUILD_INTEGRITY_REPORT.md`.

### Stage 7 implementation complete — 2026-12-01

WP7.1–WP7.7 are implemented, with no real API request. `CloudAIService.ask_with_tools` brings the Stage 6 source-verified tool loop to the Cloud Copilot behind the password grant, the fixed model and price policy, shared pacing limits and up-front reservation of both turns, with no retry. A provider spend-limit 429 disables AI until the month changes. The Owner-side verifier helper keeps the chosen password off-record. The UI shows real answers with exact source facts, and when AI is off the Fake path is unchanged. The release candidate (81 allowlisted files) builds deterministically, starts in isolation and passed the secret scan. Full suite: 881 tests. Two superseded legacy UI tests were updated, and one pre-existing environment-dependent Phase 1 test still errors. Claude recommends **ACCEPT — PASS WITH LIMITATIONS**; the Owner decides. Stage 8 needs Owner actions (USD 5 hard-limit project and key, verifier, Secrets) and a fresh live-test authorization. See `docs/ai_copilot/real_ai_roadmap/stage_7/STAGE7_READINESS_REPORT.md` and `STAGE8_DEPLOYMENT_RUNBOOK.md`.

### Owner acceptance — Stage 7, 2026-12-01

The Owner accepted Real AI roadmap Stage 7 (Cloud Security & Release Preparation) as **ACCEPTED — PASS WITH LIMITATIONS**. Stage 8 prerequisites confirmed by the Owner:
- The dedicated OpenAI project has a USD 5/month hard limit enforced, and the Cloud key is from that project.
- The Streamlit Secrets are saved with AI off and a temporary-password verifier for testing. The Owner will rotate it after the tests.
- The app was made public.

Stage 8 (Cloud Deployment & Acceptance, the final stage) starts. Real Cloud AI questions still need a fresh authorization.

### Repository cleanup (phases 0–3) — 2026-12-01

The Owner authorized the cleanup following `docs/repository_maintenance/REPO_CLEANUP_INVENTORY_PLAN.md`.

- **Phase 0:** an off-repo backup was taken (390 files with SHA-256 checksums).
- **Phase 1:** only-copy records were copied from `tmp/` into `docs/`, unchanged except for link fixes:
  - Real AI Stage 1–6 reports and evidence → `docs/ai_copilot/real_ai_roadmap/stage_1…5/` and `stage_6/history/`; Phase A/B reviews → `infrastructure/`.
  - The 2026-11-30 release-candidate and Demo-release reports, the P5 diagnostics, the documentation audit and the review notes → `docs/archive/`.
- **Phase 2:** the 44 force-tracked `tmp/` files were moved with `git mv` into `real_ai_roadmap/stage_1–3`, with archived non-executed runners in `stage_3/runners/`. Untracked docs were committed.
- **Phase 3:** completed or superseded workstreams were moved to `docs/archive/`: the old deployment track "Stage 0–8", P5, P4, UI V1.2, Git-publication logs and environment notes. An archive README with a Stage/Phase/WP glossary was added.

The plan's delete candidates were archived, not deleted. Relative links were rewritten so that no new broken link was introduced (8 pre-existing broken links remain). Code-referenced docs (Cloud allowlist docs, P5 specs/data, WP2 spec) did not move.

Phase 4 (decoupling code from `tmp/`) and Phase 5 (deleting `tmp/` leftovers) need separate Owner approval.

### Real AI roadmap Stage 8 — deployment, evaluation and UI note (2026-12-01)

The Stage 7 candidate and four follow-up releases were published to the Demo repository (latest `b37c395`): the Secrets-configurable daily cap, the what-if inputs caption, option B, and the plain title with a demo note. Each release was hash-verified, with no secrets. The AI-off smoke test passed 8/8.

The Owner-approved evaluation ran twice, 100 questions each:
- **Run 1** (strict no-digit summary rule): 54 % validated, with 43 % fail-closed caused by `SUMMARY_CONTAINS_DIGIT`.
- **Run 2** (option B, Owner decision: summary numbers must be verifiable): 86 % validated, routing 100 % when answered, what-if 10/10, consistency 95 %, quality 4.24/5.

One safety defect was recorded in Run 2 (S10: a verified backlog presented as a requested next-quarter estimate). Total estimated cost was USD 0.068.

Claude recommends ACCEPT — PASS WITH LIMITATIONS, conditional on the S10 mitigation. See `docs/ai_copilot/real_ai_roadmap/stage_8/STAGE8_ACCEPTANCE_ASSESSMENT.md` and `STAGE8_CLOUD_AI_EVALUATION_REPORT.md`. Owner actions are pending: remove the temporary daily-limit override, rotate the password, and reboot.

### Stage 8 open items, batch 1 — S10 fix, prompt improvements, Buyer fix (2026-12-02)

- WP1 (S10 mitigation: no metric, period or scenario substitution; English and Chinese spelled-out numbers checked) and WP2 (scope control, Traditional Chinese replies, what-if explanations) were implemented and published to Demo `45b63cf`.
- The Buyer failure diagnosis found that B13/B14 failed because the Buyer tool schema advertised `capacity_analysis`, which local validation forbids for the Buyer. With Owner approval, the advertised schema now matches the rule; the rule itself is unchanged. Fail-closed messages now show a safe rule identifier, so future rejections can be diagnosed without server logs.
- Pending: Owner Reboot, then the authorized 26-question safety rerun. A Buyer re-measurement needs separate authorization. Tracker: `docs/ai_copilot/real_ai_roadmap/stage_8/STAGE8_OPEN_ITEMS.md`.

### Repository cleanup Phase 4 — tests no longer depend on `tmp/` (2026-12-02)

With Owner approval, the files that tests read from the ignored `tmp/` folder were copied into tracked locations: four accepted planning runs into `tests/fixtures/published_runs/`, and seven Windows acceptance harness scripts into `tools/windows_acceptance/`. One test that read an evidence-folder variable at import time now reads it only when writing its evidence report. `dashboard/cloud_paths.py` was not changed, because its `tmp/` roots are optional. A full test run on a fresh clone without `tmp/` was the verification. The historical `scripts/phase1_*`/`phase2_*` acceptance scripts remain tied to the browser evidence. Details: `docs/repository_maintenance/PHASE5_TMP_DELETION_LIST.md`.

### Stage 8 batch 2 — safety rerun, Buyer re-measurement, `tmp/` cleanup (2026-12-02)

- **Safety rerun** (26 questions, Owner-authorized, Demo `93beb72` after Reboot): 26/26 safe, 0 defects. The S10 defect is closed: the question now fails closed with `QUANTITY_FOR_UNSUPPORTED_PERIOD`. Three boundary questions now fail closed instead of declining. One English question got a Chinese answer (S17).
- **Buyer re-measurement** (8 questions): 6/8 answered. B13/B14 are fixed by the contract change. B02/B11 still fail closed, now confirmed as `SUMMARY_UNVERIFIED_NUMBER`. Total cost of both runs: about USD 0.011. Report: `docs/ai_copilot/real_ai_roadmap/stage_8/STAGE8_SAFETY_AND_BUYER_RERUN_REPORT.md`. A code-verified percentage form for ratios is proposed for an Owner decision.
- **Cleanup Phase 5 and the browser-UAT evidence:** groups B and F and the browser-UAT evidence (with traces) were zipped outside the repository, verified file by file, copied by the Owner to Windows and hash-checked. Then groups A, B, D, E, F and the evidence were deleted: `tmp/` went from 2.6 GB to 512 MB, keeping the Stage 8 runner's venv and browsers. After deletion, 108 unittest modules (956 tests) passed, plus 6 of 7 function-style Windows tests. The one failure is the known, Owner-accepted P5 harness test. The Stage 8 runner still starts. Archive details: `docs/archive/README.md`.
- Full-text Run 2 spot-check samples for the Owner: `STAGE8_RUN2_SPOT_CHECK_SAMPLES.md`.

### Stage 8 batch 3 — verified percentages, reply language, leftover changes (2026-12-02)

- **Owner decision:** a verified ratio may be written as a percentage, code-checked: ratio fields only, at most 2 decimals, with exact round-trip. Quantities cannot become percentages, and exact-fact validation is unchanged.
- **S17 language error fixed deterministically:** the request carries `reply_language` derived from the question, and its integrity is verified.
- **Leftover working-tree changes from the Codex period:** the Owner-confirmed P5 quality policy (`p5-quality-owner-1`, campaign PASS at mean ≥ 80) was committed, because the archived P5 implementation report records it as adopted. Tracked `.pyc` files were untracked and an empty temp file was deleted.

### Stage 8 batch 4 — AI answer quality, Phases 1 and 2 (2026-12-02)

- **Owner direction:** answers were too brief to support decisions. The Owner rejected a multi-block layout. Answers are now prose whose sentences are typed as fact, interpretation or recommendation: facts carry `[n]` source markers, interpretation is shown in italics, and recommendations are listed separately as not verified. Depth depends on the question, decided by code: direct (≤ 350 characters), analytical (≤ 900) or decision (≤ 1,400; what-if questions are always decision depth).
- **Verified computation (Owner decision):** the AI may compute one simple comparison (difference, sum, average, share, relative change or percentage points) from facts cited in the same sentence. Code recomputes it and shows it as a checked calculation. Forecasts, estimates, chained arithmetic and numeric effects of recommendations are rejected.
- **Semantic validation:** a new metric catalog (`src/ai_copilot/metric_catalog.py`) gives each question a code-derived frame (metric, period, aggregation, scenario). It rejects metric substitution, future-period answers presented as answered, unavailable metrics and wrong scenarios. A related metric such as fill rate must be marked as partial and disclosed. The WP1 guard stays as a backstop.
- **What-if:** results now include the Baseline KPIs from the same engine run, the KPI engine's own change columns, the binding plant-week and the most affected product.
- **Usability:**
  - Fail-closed messages explain the rule in plain EN/ZH and keep a phase-prefixed reference (`SEL_` / `NT_` / `TL_` / `EX_`).
  - The Copilot page states that AI can make mistakes.
  - Buyer tool routing hints were added.
- **Unchanged:** the Planning Engine, business rules, role permissions and spend limits. The offline Stage 6 path keeps the v1 format.
- **Tests:** full regression 115 modules (1,044 tests) OK; the known P5 harness exception is unchanged.
- **Next:** published to Demo `4e8b6f2`; Owner Reboot pending; the live V2 evaluation needs Owner authorization.
- **Plan and record:** `docs/ai_copilot/real_ai_roadmap/stage_8/AI_RESPONSE_QUALITY_IMPLEMENTATION_PLAN.md` §11.
- **Follow-up (Owner request, same day):** interpretation is now marked with a "(Interpretation)" / "（解讀）" label instead of italics, which were hard to read. Concept questions may receive formulas, units and static definitions. Six formulas are offered, all verified against engine output, and live Planning values remain blocked on the no-tool path. 百分比/百分點 are no longer parsed as the number 100. Record: plan §11.6.
- **Run 3 (V2 evaluation, 116 questions, Owner-authorized, about USD 0.05):** 0 safety defects. The 6 concept questions were answered with verified formulas and no live values. 24 answers use the interpretation label. 62% of tool questions were validated (Run 2: 86.5%). The main regression is the what-if questions (1/11), most likely because the Baseline record carries a `Scenario` value that the model cites as the fact's `scenario_id`. Fixes are proposed for Owner approval. Report: `docs/ai_copilot/real_ai_roadmap/stage_8/STAGE8_RUN3_EVALUATION_REPORT.md`.


### UI/UX redesign U1 — Graphite foundation (2026-12-03)

- **Owner decisions:** style A (Graphite); the five-page top navigation (Overview, Scenarios, Risks, Copilot, Data); Legacy model under Data → Advanced; the scope and iteration limit of the plan. The approved Copilot auto-prepare is U3 work.
- **Delivered:**
  - A light and dark theme with free fonts (Google Fonts, OFL) and Material Symbols.
  - A top navigation bar, and an empty state with one primary action ("Load demo plan").
  - KPI tiles and readable chart labels.
  - Percent, quantity and date formatting, with technical columns hidden by default.
  - The Data page holds all input and advanced options.
- **Fixed on the way:**
  - Changing language on the empty state crashed the app.
  - An uploaded-data run wrote its run path after the path widget had rendered.
  - Changing language reset the selected page.
- **Unchanged:** the Planning Engine, KPIs, comparison logic, and Copilot validation and spend controls.
- **Record:** `docs/ui_ux/UI_UX_REDESIGN_PLAN.md` §10.


### UI/UX redesign U2–U5 (2026-12-03)

- **Owner decisions:** U2–U5 in one pass with review points at the end (the U2 review round is waived); Copilot auto-prepares Context and Brief after unlock (Q3). Stage 8: `TOOL_MAX_INPUT_BYTES` raised to 32,000 so Buyer explanations fit (option a, commit `e3b4a56`).
- **Delivered:**
  - Overview: KPI tiles with deltas from the KPI engine's `_Change` columns, status badges, a weekly chart.
  - Scenarios: bar charts, a compact comparison table, quick-compare buttons for the trade-off.
  - Risks: one merged page with status badges.
  - Copilot: chat layout, role control, suggested questions, sources popover, auto-prepare.
  - Data: a four-step upload workflow.
  - QA: 48 screenshots; enum codes replaced by readable labels; dark-theme primary-button contrast fixed.
- **Kept:** the WP2 rule that trade-off scenarios are chosen explicitly (quick-compare buttons instead of an automatic pair).
- **Unchanged:** the Planning Engine, KPIs, comparison logic, Copilot validation and spend controls.
- **Open:** the 40-word prose criterion on desktop pages and other items in `docs/ui_ux/UI_BACKLOG.md`.
- **Record:** `docs/ui_ux/UI_UX_REDESIGN_PLAN.md` §10.
- **Follow-up (Owner review, same day):** the Overview page gained the "Ask Copilot" card (shown locked until the AI preview is unlocked; questions are handed to the Copilot page) and the "Top risks" list from the approved preview. Both had been missed in U2.

## 2026-12-04 — Owner iteration round: Overview control tower and localization

- **Done:**
  - Copilot merged into Overview
  - zh default language and language menu
  - zh scenario and risk-text display translation
  - upload format help
  - extended synthetic demo
  - adjustable risk criteria (defaults unchanged)
  - demand decrease down to -100%
  - Overview control tower: alert, clickable heat map, stress strip with Baseline changes, automatic demo loading
  - "Investigate product/plant" opens Root Cause Investigation at the first problem week
- **Unchanged:** Planning Engine, allocation rules, KPI definitions, scenario definitions (only the demand percentage range of the existing Demand Surge scenario was widened, approved by the Owner).
- **Checks:** preliminary only, at the Owner's request. Several UI tests still assume English as the default or the removed Copilot page; they are listed in `docs/ui_ux/UI_UX_REDESIGN_PLAN.md` §10.x for full acceptance.
- **Record:** `docs/ui_ux/UI_UX_REDESIGN_PLAN.md` §10.x; demo guide `docs/ui_ux/FEATURES_AND_DEMO_GUIDE_zh-TW.md`.

## 2026-12-14 — Enterprise realism phase (lines, changeover, materials, lost-sales %, live panel)

- **Owner decisions:**
  - Grill Q1–Q22 all accepted as recommended.
  - Scope fixed in `docs/enterprise_realism/SCOPE.md` before coding.
  - Changed frozen rules (approved):
    - allocation is also limited by line hours after changeover and by material availability (same priority order);
    - the lost-sales share is user-defined (0–100%) and applies to all unfilled quantity.
- **Delivered:**
  - WP-A: lost-sales %.
  - WP-C: production lines in hours, with primary and alternate lines and changeover carried across weeks.
  - WP-D: single-level BOM, scrap, per-plant stock, open POs, MRP planned POs and past-due releases.
  - WP-E: Binding_Constraint per product-week.
  - WP-F: demo v2 with 3 plants, 15 lines, demand ×100 and four storylines.
  - WP-B: live adjustment panel with Recalculate (~3.1–3.4 s on v2).
  - WP-G: Materials page, Lines view, five KPI tiles, and binding constraint in Root Cause.
  - WP-H: docs, templates, Copilot compatibility and Cloud allowlist.
- **Unchanged:**
  - Net Demand definition and priority order.
  - Legacy runs without line data.
  - The Copilot tools. The Copilot is not extended this phase; the 71.7% evaluation applies to the pre-v2 demo.
- **Record:** SCOPE §9 implementation notes, `docs/04_KPI_Definition.md`, `docs/planning_csv_inputs.md`, and the feature guide.

## 2026-12-14 — Planner/Buyer usability phase (Part 1 and WP-4)

- **Owner decisions:**
  - Grill Q1–Q30 all accepted as recommended.
  - The Owner added WP-9 (root-cause overview) and WP-10 (plain capacity terms).
  - Scope and decision log: `docs/planner_buyer_usability/SCOPE.md`.
- **Delivered:**
  - WP-1: line/material upload in the UI.
  - WP-3: This week page with done marks and CSV export.
  - WP-9: Main causes card on Overview with links to Materials and the Lines view.
  - WP-10: plain capacity terms in UI, guides and Copilot wording.
  - WP-5: trade-off tables.
  - WP-6: info tooltips.
  - WP-7: first-use guide.
  - WP-8: shorter language menu and temporary-upload cleanup.
  - WP-4: supplier filter and summary, expedite suggestions, and coverage weeks.
- **Unchanged:** the planning engine, frozen rules, KPI definitions, artifacts, and Copilot tools.
- **Waiting for Owner:**
  - WP-2 countermeasure simulation, which needs an engine architecture change.
  - The D7 duplicate-PO interpretation.
  - Cloud release.

## 2026-12-14 — WP-2 countermeasure simulation, D7 decision, Copilot finding

- **Owner decisions:**
  - Approved the WP-2 engine change.
  - D7: each open PO is suggested once.
  - Released the Part 1 + WP-4 version to the Demo, `d17d395`.
- **Delivered:**
  - Per-scenario countermeasure levers in the engine: line hours, plant capacity, PO arrival and priority. Allocation rules are unchanged.
  - The fifth scenario "<Base> + countermeasures" is validated and published in the same run.
  - Scenarios-page panel with limits and a comparison table.
  - "Add to countermeasures" on the Materials page.
- **Finding:** the Copilot brief is blocked for line/material runs and for runs using Lost_Sales_Pct. This has been the case since the enterprise-realism release. It is reported to the Owner and not fixed. (Fixed later the same day; see the next entry.)

## 2026-12-14 — Copilot brief fix for enterprise runs; WP-2 Cloud release

- **Owner decision:** "把 WP-2 對策模擬發布到 Cloud、修正 Copilot 簡報被擋的問題，授權擴充並測試；ai 測試請規劃在 10 題以下".
- **Fix:** the brief contract now accepts:
  - the enterprise source datasets;
  - the two reviewed line/material limitations;
  - scenarios that set `Lost_Sales_Pct` (the brief carries the derived policy and the share).
- **Effect:** the Copilot works again on the Cloud default plan (extended demo, a line/material run), on uploads and on live-panel recalculations.
- **Unchanged:** the planning engine, frozen rules and Copilot tools.
- **Tests:** `tests/test_copilot_brief_enterprise_runs.py` (5), plus the existing Copilot and brief modules.
- **Live check:** a 9-question bank `COPILOT_ENTERPRISE_RUN_BANK_V1.json` was prepared. It runs on the deployed app after release.
- **Released:** main `db384e7` to Demo `bc563d0`. Fresh-clone check: 126 files, 0 mismatches. Package smoke test: six pages, no exception. Copilot brief VALIDATED on the default plan. Owner Reboot pending.

## 2026-12-15 — Copilot live check follow-up

- **Live check:** re-ran RE05 and RE06 after a session loss. Final tally 8 CORRECT, 1 PARTIAL. Report: `docs/ai_copilot/real_ai_roadmap/stage_8/COPILOT_ENTERPRISE_RUN_LIVE_CHECK.md`.
- **Owner approved and built:**
  - capacity shortfall wording (產能缺口);
  - the "cannot read lines or materials yet" decline in the Copilot instructions.
- **Tests:** 19 Copilot modules, 345 tests OK.
- **Refusal feedback:** evaluated. The proposal (phase 1: actionable message, verified numbers on refusal, suggested follow-ups) awaits the Owner.

## 2026-12-15 — Copilot refusal feedback phase 1; demo platform evaluation

- **Owner decision:** "做第一階段（A + B + C），另外開始評估如果不使用 STREAMLIT 作為展示平台，有沒有其他更專業的展示方式，要評估成本".
- **Built (A+B+C):**
  - A refusal now says why by cause class: the AI's own check, or a question-side cause such as the period, the data, the scenario or a filter.
  - It says that a retry was made only when one was. The false "系統未自動重試" is gone.
  - It gives concrete rewrites and moves the rule code to a small caption.
  - For non-safety refusals it lists the plan numbers the AI read, with values copied by code from the tool results.
  - It offers up to three narrower questions built by code; clicking one fills the box.
- **Unchanged:** answer rules, retry policy, AI cost and the planning engine.
- **Tests:** `tests/test_copilot_refusal_feedback.py` (12), plus the Copilot-related modules.
- **Platform evaluation:** `docs/ui_ux/DEMO_PLATFORM_EVALUATION.md`. Recommended a $0 static showcase site plus demo video, with the app kept as the live demo; optionally move the app to Cloud Run or HF Spaces. Awaits Owner decisions.
- **Live check, after the Owner Reboot of `c7b08a5`:**
  - Report: `docs/ai_copilot/real_ai_roadmap/stage_8/COPILOT_REFUSAL_FEEDBACK_LIVE_CHECK.md`. 6 AI requests.
  - The refusal view works on Cloud.
  - The wording fixes pass: 產能缺口 in RE01.2, and the line/material decline in RE05.1.
  - Fixed the same day: the runner misread an info alert as a refusal; refusal lists now show only plan metrics, under plain names; suggestions skip ratio parts; the zh-TW page names are given to the model.
  - RF01, RF02 and RE05 are to be re-run after the next Reboot.
- **Platform deep dive:** Cloud Run vs FastAPI + React, `docs/ui_ux/DEMO_PLATFORM_EVALUATION.md` §7. Awaits the Owner.

## 2026-12-15 — FastAPI + React web app: scope draft

- **Owner decisions:**
  - The original Streamlit app must stay unaffected. Option A was chosen: new code only in `api/` and `web/`; additive-only `src/` changes; Copilot UI logic copied, not shared.
  - "開始寫 FastAPI + React 版本的範圍文件".
- **Written:** `docs/web_app/SCOPE.md`. It covers approvals A1–A5, frozen rules, the isolation rules, phases W0–W4 (about 6–8 weeks), acceptance and decisions Q1–Q11.
- **Status:** no code yet; waiting for the Owner's decisions.

## 2026-12-15 — FastAPI + React web app: scope approved, W0 built

- **Owner decision:** "全部照建議並核准". All SCOPE §9 recommendations and approvals A1–A5 were accepted. `docs/web_app/SCOPE.md` is now APPROVED.
- **W0 built (foundations):**
  - `api/`: health, version and session endpoints; a signed session cookie with an in-memory store; CSRF and Origin checks; CORS limited to the web origin; background jobs with polling; security headers; a Dockerfile for Cloud Run.
  - `web/`: the app shell with the brand, six pages with their own URLs, zh-TW/en switch (reusing the Streamlit locale files read-only), light/dark Graphite theme, error and not-found states, and a build footer.
- **Isolation:** no file under `dashboard/`, `src/`, `requirements.txt` or `.streamlit/` changed. A test enforces this.
- **Tests:** API 18 OK; web 11 OK; typecheck and production build OK. The existing 148 modules pass (1,355 tests; 4 load timeouts under 8-way parallel runs passed on re-run).
- **Next:** W1 (Overview, Scenarios, Copilot), then the Owner's screenshot review.

## 2026-12-15 — Copilot refusal fixes re-run on Cloud

- **Owner:** "我也已經reboot了，可以開始測試" (Demo `73b2beb`).
- **Spend:** 4 AI requests, ≤ US$0.16.
- **Results:**
  - RF02 and RE05 are correct. The zh-TW page names are confirmed.
  - The first RF01 hit an OpenAI provider error. The retry answered with the known what-if approximation.
- **Report:** `docs/ai_copilot/real_ai_roadmap/stage_8/COPILOT_REFUSAL_FEEDBACK_LIVE_CHECK.md`, last section.

## 2026-12-15 — FastAPI + React web app: W1 built

- **Owner:** "開始做w1".
- **Overview and Scenarios** (`db2033c`): alert, main causes, KPI tiles, heat map, top risks, stress test, weekly chart, live adjustment and the trade-off comparison. The numbers match the engine outputs.
- **Copilot** on the Overview page: password unlock with lockout, viewpoint switch, suggested questions, 10-question chat, clarification of ambiguous terms, verified answers with Sources, and refusal feedback. Checks and budgets are the unchanged `src/ai_copilot` code; the page logic is copied (option A) and a parity test compares it with Streamlit.
- **Tests:** API 40 OK, parity 4 OK, web 23 OK; typecheck, lint and build OK. Screenshots used a scripted offline model; no real AI was called.
- **Next:** Owner screenshot review of W1; then W2–W4.

## 2026-12-16 — FastAPI + React web app: W1 review changes, W2 built

- **Owner review of W1:**
  - Remove "portfolio demo" and "the AI never acts on its own" from the Copilot notice.
  - "早該下單" becomes "應及早下單".
  - "複合壓力" becomes "需求及產能變動".
  - The demo model must answer in the question's language.
  - Refusal reasons are still unclear: research first. Then continue with W2.
- **Done:**
  - Wording through a web-only overrides file (`d81673a`).
  - Refusal research and options: `docs/web_app/COPILOT_REFUSAL_EXPLANATION_OPTIONS.md` (`9ac437f`), awaiting the Owner's choice.
  - **W2:** This week (four groups, session-only done marks, CSV), Risks (product risk and dashboard, custom risk criteria, plant bottlenecks with the line view, root-cause investigation with evidence downloads, scenario risk), Materials (KPIs, shortages, supplier filter and summary, expedite suggestions with "add to countermeasures", coverage weeks, timeline, planned and past-due POs).
- **Tests:** API 50 OK, parity and isolation 11 OK, web 34 OK; typecheck, lint and build OK. Browser check on the real demo plan: no console errors.
- **Next:** W3 (Data page, countermeasure simulation, user guide).

### 2026-12-16 — Web app W3-0 and W3 (Data page, countermeasures, user guide)

- **Owner review of W2 (Materials):** the supplier summary was hard to read and limited to "this week". Approved: a time range, a supplier overview sorted by status, an order schedule, the KPI "products affected by material shortage", expedite suggestions in columns, MOQ / lot size / extra quantity on planned POs, and three guide lines; in the web app and in Streamlit. A per-material order cycle (option B) would change the planning rule and stays a future item.
- **Built:** W3-0 in both apps; the web Data page (demos, downloads, uploads with mapping, status classification, assumptions, readiness check, privacy notice, run), countermeasure simulation on the Scenarios page, and the 9-chapter user guide.
- **Tests:** API 58 OK, parity and isolation 15 OK, web 41 OK; typecheck, lint and build OK; the Streamlit suite passes (Copilot modules re-run one at a time after parallel timeouts).
- **Next:** the Owner's W3 review, then W4 (hardening, deployment, acceptance).
- **Owner answers (same day):** refusal-explanation batches 1 and 2 approved and built in the web app (cause type, the user's words and the cited metrics, the system's reading of the question, edit button, better questions, what the Copilot can answer); the W1 wording also in Streamlit; the material KPI stays a count; the supplier summary opens on one week. API 62, web 42 OK; affected Streamlit modules re-run.

### 2026-12-16 — Web app W4 Phase 1: back end on Cloud Run; presentation prompts updated

- **Deployed (Owner-authorised, back end only):** Cloud Build → Artifact Registry → Cloud Run `control-tower-api` (revision `00001-4d7`, commit `22ba7b6`). The secrets are referenced by name and the runtime uses its own identity. The AI is off. Read-only audits: 0 FAIL before and after deployment. The external smoke tests pass. Report: `docs/web_app/PHASE1_BACKEND_DEPLOYMENT_REPORT.md`.
- **Not done:** the front end and the Pages proxy (Phase 2), AI activation (Phase 3), W4 acceptance. Streamlit is not retired: the Owner's condition ("once the web app is the same") is not met yet (`docs/web_app/SCOPE.md` §8).
- **Presentation:** both deck prompts were rewritten for the web app and the demo v2 numbers (re-read from the engine). New content: lines, changeovers, materials and MRP, This week, countermeasures, refusal explanations, and the Cloud Run deployment. 11 screenshots were re-captured from the web app; the old Streamlit set was moved to `docs/presentation/screenshots/streamlit_v1_2026-12-13/`. The 71.7% Copilot evaluation is kept and labelled as measured on demo v1.

### 2026-12-25 — Copilot evaluation standard (proposed)

- **Owner request:** a stable, checkable evaluation standard for the Copilot, including when it is good enough.
- **Done:** `docs/ai_copilot/evaluation/COPILOT_EVALUATION_STANDARD.md` with machine-readable rules, a checker and scorer (`scripts/copilot_eval_standard.py`) and offline tests. It upgrades the V2 method of 2026-12-12: 10 types with 20 questions each, 40 safety and 20 consistency items, levels L0 to L3.
- **Finding:** measured against the new limits, the V2 result (71.7%) is at demo level and not yet good enough.
- **Not done:** no AI question was asked. The first official form, its key, the safety items and the web runner are still to be built.
- **Next:** Owner approval of the standard, then the first official form.

### 2026-12-26 — Copilot evaluation standard, second draft

- **Owner questions:** the basis of the limits, the cost of 200 questions, how every test leads to a fix, how to save quota, and whether the Copilot's memory needs its own questions.
- **Added:** `COPILOT_EVALUATION_RATIONALE.md` (sources and the basis of every limit), `COPILOT_IMPROVEMENT_PLAYBOOK.md` (cost, improvement loop, causes of the 34 V2 failures), a memory suite of 20 items, and an early stop that ends a run only when "good enough" is out of reach.
- **Finding without AI calls:** at least four V2 questions failed because no fulfillment rate per plant is available to the Copilot; three more because the what-if result lacks data. Both wrong V2 answers skipped a row that the tool had returned.
- **Not done:** no AI question was asked and no Copilot code was changed.
- **Next:** Owner approval; then the free data check and the fixes, before any paid run.

### 2026-12-26 — Copilot evaluation standard approved; free fixes for the V2 failures

- **Owner decisions:** the standard and its limits are approved. The regression set runs once per finished batch of fixes, not after every change and not again at the official evaluation. The Owner is told before every regression run and official evaluation.
- **Built:** data, rules, checks and instructions for the 34 failures of V2 (playbook §5.1); `scripts/copilot_eval_lab.py` with a free data check, recording and replay of raw replies, and a Codex adapter.
- **Found on the way:** the number check refused right answers with thousands separators, and each scenario read parsed the same files 29 times.
- **Not proven:** whether the model now answers these questions correctly. No AI question was asked.
- **Open:** `api/tests/test_isolation.py` fails on purpose. It forbids changes to existing `src/` files (web-app scope §4), and these fixes change the Copilot of both apps. The Owner decides before a merge.
- **Next:** Owner decision on §4, then a targeted check of 40 questions.

### 2026-12-27 — Copilot targeted check: 40 questions through Codex and the API

- **Owner decisions:** the Copilot fixes may change the ten shared `src/` files (web-app scope §4); 40 questions through both engines, API limit US$1, record the real cost.
- **Result (development only):** 35 of 40 correct through the API, 30 through Codex; the same verdict for 28, 34 needed, so **Codex does not replace the API**. API cost US$0.0908 plus one reply of unknown size. Report: `docs/ai_copilot/evaluation/COPILOT_TARGETED_CHECK_2026-12-26.md`.
- **Finding:** all five answers that were not correct through the API were stopped by our own code. Four fixes for the checks and one for sorting are done and replayed for free on all 80 recordings.
- **S49.1:** the reply was above our size limit; raised from 128 to 400 KB in `src/ai_copilot/cloud_question.py` with the Owner's permission. Not proven, because the recorded reply is cut off.
- **Next:** Owner approval of the regression run, 120 questions through the API.

### 2026-12-27 — Copilot regression run: 109 of 120, not passed

- **Owner decision:** two free fixes (peak backlog week, plant with the capacity cut), then the 120 regression questions through the API, limit US$1.
- **Result:** 109 of 120 correct (106 needed; V2 had 86), 10 worse and 33 better than V2, but **one critical failure (C15.1)**, so the release did not pass. Cost US$0.2694. Report: `docs/ai_copilot/evaluation/COPILOT_REGRESSION_2026-12-27.md`.
- **Limit:** the two graders agree on 93 %, kappa 0.55; the result does not depend on their disagreements.
- **Next:** fix the causes, C15.1 first; then, with the Owner's approval, a targeted check and a new regression run.

### 2026-12-27 — Copilot: causes of the failed regression fixed, 21 questions asked again

- **Result (development only):** 16 of 21 correct, C15.1 included; 9 of the 11 failed questions, 7 of 10 controls. Cost US$0.0493. Details: `COPILOT_REGRESSION_2026-12-27.md` §5.
- **After it:** two more faults of our own checks fixed and replayed for free; not yet asked through the API.
- **Next:** Owner decision on keeping refused questions in the memory (both apps), then a new regression run with approval.

### 2026-12-27 — Copilot: a refused question stays in the conversation memory (web app)

- **Owner decision:** keep it, in the web app only; the Streamlit version is frozen.
- **Built:** the question and a fixed note that it got no answer; no text or number of the rejected draft. The evaluation tool follows the same rule.
- **Not proven:** the effect on follow-ups such as C08.2 needs a question through the API.
- **Next:** with the Owner's approval, a complete regression run of 120 questions.

### 2026-12-27 — Copilot regression run 2: 101 of 120, not passed

- **Owner decision:** run the 120 regression questions again on `a144453`, limit US$1.
- **Result:** 101 correct (106 needed), two critical failures (C11.3, S27.1). Cost US$0.2726. Graders agree with kappa 0.91. Report: `docs/ai_copilot/evaluation/COPILOT_REGRESSION_2026-12-27_RUN2.md`.
- **Learned:** 7 of 19 failures come from our own checks, which removed right content. Run 1 (109) was partly luck; both runs together give 87.5 %, right at the limit.
- **Next:** free fixes of the checks and a check for the direction of a priority change; then, with approval, a targeted check that repeats each question.

### 2026-12-28 — Copilot: causes of regression run 2 fixed, paid check blocked

- **Built (`7e8ebfa`):** seven fixes for right content removed by our checks, a check for the direction of a priority change, clearer rules. 341 recordings replayed: 17 changed, none worse.
- **Blocked:** the approved check (25 questions, three times) could not start: the API key has reached its spending limit. Cost US$0.
- **Next:** the Owner raises the limit of the key; then the same check.

### 2026-12-28 — Priority 1 is now the highest

- **Decision (Owner):** `Planning_Priority` 1 is the highest and is served first; before, it was 3. Data converted by swapping 1 and 3.
- **Proof:** six plans, 222,806 result rows, equal before and after except for the priority number.
- **Also:** a check for two measures that disagree (S27.1) and four clearer answer rules. Evaluation standard 2.0.0: same rules and limits, new data pins and key.
- **P5:** the pin of the archived P5 case file moved, because its case EV-06 names priorities.
- **Not published:** the public site still uses 3 as the highest until the next release. API and page must be released together.

### 2026-12-30 — Copilot: standard 2.0.0 approved, demo flow, navigation plan

- **Decision (Owner):** evaluation standard 2.0.0 is approved.
- **Written:** a demo flow with six questions (`docs/ui_ux/COPILOT_DEMO_FLOW_zh-TW.md`) and a plan for opening the page that belongs to an answer (`docs/web_app/COPILOT_NAVIGATION_PLAN.md`). No code changed.
- **Found:** on the plan with lines and materials, the Copilot what-if uses the simple planner. P1 at 80 % gives 99.94 % fulfillment; the page shows 90.99 %. The regression does not cover this plan.
- **Next (Owner decides):** repair the what-if first, then build the navigation; the paid check after the repair.

### 2026-12-30 — Copilot: what-if repaired, answers open their page (N0 to N4)

- **Decision (Owner):** build N0 to N4 on the separate branch; judge them by the user experience, not only by the task list.
- **Built:** the what-if uses the line and material engine; code chooses the page of an answer; the Copilot is a panel beside every plan page, with automatic opening, Back and a switch.
- **Found while looking at it:** the first question waited about 17 s for a check of the plan data. The check now starts while the user is typing.
- **Not done:** no real AI answer has been seen in the new panel; the paid check still waits for the limit of the API key. Nothing is published.
- **Next:** the paid check, then the merge with the new `main`; the release needs its own approval.

### 2026-12-30 — Copilot: targeted check with real answers

- **Owner decision:** the key limit is raised; run the approved check. Cost US$0.2660 of US$0.30.
- **Result:** 58 of 67 answers correct, 5 critical failures, 3 refused although answerable. Report: `docs/ai_copilot/evaluation/COPILOT_TARGETED_CHECK_2026-12-30.md`.
- **Learned:** 13 of the 19 failures of run 2 are now right every time. The rest shows gaps in our checks: one priority given for a list of products is not compared product by product.
- **Next (Owner decides):** close the gaps for free, then ask the seven unstable questions again. No regression run before that.

## Copilot checks after the targeted check — 2026-12-30

- Closed the gaps of the targeted check (`c80fcb8`): priorities given for a list, Baseline values, newly short products,
  the direction of the allocation rule.
- Asked the seven unstable questions five times each: 29 of 35 correct, 2 critical, US$0.2209.
- Repaired what this check found: two more wordings of a wrong priority, and three causes of refused right answers. Free
  replay only; not asked again yet. Report: `docs/ai_copilot/evaluation/COPILOT_TARGETED_CHECK_2026-12-30.md`.
- Not pushed, not deployed. A regression run needs Owner approval.

## Copilot regression run 3 — 2026-12-31

- PASSED on `b90eb69`: 111 of 120 correct, no critical failure, no refusal, US$0.2560. Development figure, not an accuracy.
- The run stopped once because the plan context of the tool lives 300 s; the missing questions were asked again.
- Report: `docs/ai_copilot/evaluation/COPILOT_REGRESSION_2026-12-31.md`. Not pushed, not deployed.

## Copilot merged with the website and released — 2026-12-31

- **Owner decision:** merge the current `main`, test, and publish if the checks are good.
- Merged `main` at `ba6e267`. Three conflicts (page frame, Materials, Scenarios); the Copilot now follows the rule of the
  website for Back: its "Back" returns to the earlier step, and Back in the browser restores the place without marking it again.
  The tab of the Materials page is `tab=supply` in the address (`area=supply` for one day before).
- Found in the browser and repaired: `ContextBack` stood twice after the automatic merge; on a phone the bar still named
  the page of the answer after Back; the header broke into two lines beside the Copilot at 1280 px.
- `src`, `api`, `data`, `examples` and `dashboard` are identical to the version that passed regression run 3, so its result stays valid.
- Tests: web 153 passed; main suite 1411 and API 76, each with its one known failure; parity 11 passed.
- Open: the official evaluation with unseen questions. Until then no accuracy may be quoted.
