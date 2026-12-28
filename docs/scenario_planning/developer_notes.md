# Developer Notes — Scenario Planning Extension

> **Scope notice — 2026-11-17:** The implementation records below describe the legacy baseline. [Route B permanent specification](../improvement_program/README.md) documents approved future direction and unresolved decisions. Documentation planning alone does not authorize implementation or alter historical rules, code or artifacts.

## Purpose and Boundary

The existing DataCo-based Control Tower is the completed monitoring baseline. Its notebooks, processed CSV datasets, risk calculations, and Power BI dashboard remain unchanged. It answers what happened in demand, inventory, capacity, and service risk. Scenario Planning is a separate future planning layer that will reuse those outputs to evaluate what-if decisions.

## Target Architecture and Data Flow

```text
Existing Control Tower data
  → Planning Data Layer
  → Planning Snapshot (Plant × Product × Week)
  → Scenario Generator (adds Scenario)
  → Decision / Allocation Engine
  → Performance Evaluation
  → Decision Support
  → Power BI-ready outputs
```

The Planning Data Layer will map existing demand, inventory, capacity, ABC classification, and master data into a canonical representation. The Planning Snapshot is the stable baseline before scenario changes. Scenario outputs use the same weekly Plant × Product × Week grain with a Scenario dimension.

## Module Boundaries

- Scenario Generator applies approved demand and capacity assumptions; it does not allocate capacity.
- Decision / Allocation Engine operates on one shared `Scenario × Plant × Week` capacity pool and returns explainable allocation results.
- Performance Evaluation calculates service, utilization, backlog, and risk measures from allocation results.
- Decision Support converts evaluated results into transparent recommendations and root-cause views.
- Power BI consumes published outputs; it is not part of core business logic.

The initial allocation direction is deterministic and rule-based: calculate `Net Demand = max(Scenario Demand - Beginning Inventory, 0)`, rank by Priority (1 is the highest since 2026-12-28), Net Demand descending, and Product ID ascending, then allocate `min(Net Demand, Remaining Capacity)`. This direction is documented only at Stage 0 and is not implemented here.

## Technical Assumptions and Constraints

Core modules should use Python, Pandas, and NumPy with type hints, clear interfaces, and no unnecessary frameworks. Engines must remain independent of CSV I/O; a pipeline or notebook may orchestrate reads and writes. Existing field names and source provenance should be preserved or explicitly mapped. Stage 1 must resolve whether planning capacity means total `Weekly_Capacity` or derived `Available_Capacity`, and whether absent product-week observations remain absent or become explicit zero-demand rows.

The two-week MVP excludes OR solvers, advanced forecasting, real-time or ERP integration, production deployment, and AI/RAG functionality. The modular boundary leaves room for future optimization or AI explanation layers to consume validated deterministic outputs without replacing the core planning rules.


## Stage 2 Implementation Record

Stage 2 separates repeatable source loading and horizon selection from the Stage 1 in-memory snapshot contract. `src/planning_pipeline.py` loads the five approved source datasets, composes `build_planning_snapshot(...)` from `src/planning_snapshot.py`, validates the full baseline, applies inclusive `planning_start_week` and `planning_end_week` parameters, validates again, sorts deterministically, and writes a horizon-specific artifact.

Strict horizon validation fails for missing or invalid parameters, reversed dates, dates outside the available source range, and empty selected ranges. Sparse observations remain warnings only. Outputs use `planning_snapshot_{start}_{end}.csv`, preserving the full-range `planning_snapshot.csv` baseline. Seven unittest methods cover valid, invalid, boundary, reuse, determinism, schema, sparse-data, and baseline-protection behavior. Scenario logic, allocation, performance evaluation, and Stage 3 functionality were intentionally excluded.


## Stage 3 Implementation Record

Stage 3 adds a separate, in-memory Scenario Generator on top of the completed Stage 2 horizon-specific Planning Snapshot. `src/scenario_generator.py` validates the exact Stage 2 baseline schema, requires explicit scenario parameters, and reuses the baseline fields without reloading source datasets.

The MVP supports Baseline, parameterized Demand Surge, and parameterized Capacity Disruption. It preserves the sparse Plant × Product × Week row set and adds only `Scenario`, `Scenario_Demand`, and `Scenario_Capacity`. Scenario IDs encode the major parameters, output ordering is deterministic, and the input DataFrame is never mutated. The generator has no CSV I/O; the example artifact is written by an external run step.

Validation fails loudly for invalid schemas, dates, values, duplicate keys, unsupported Priority Shift, missing parameters, invalid percentages, unknown plants, and out-of-range disruption weeks. Nineteen focused tests cover calculations, boundaries, schema, sparsity, immutability, uniqueness, and reproducibility. Stage 3 intentionally excludes allocation, backlog/KPI/performance logic, optimization, forecasting, AI, and dashboard changes.


## Stage 4 Implementation Record

Stage 4 adds a lean in-memory allocation layer over the Stage 3 Scenario Snapshot. `allocation_engine.py` processes one Scenario × Plant × Week group, `allocation_manager.py` orchestrates all groups, and `allocation_validator.py` enforces input and output business rules. No module reads or writes CSV files.

The frozen rules are weekly independent allocation, product/plant eligibility from the existing Scenario Snapshot, no cross-plant transfers, product-specific same-week inventory coverage, shared `Scenario_Capacity`, and deterministic ordering by Planning Priority (1 is the highest since 2026-12-28), Net Demand descending, and Product Card Id ascending. The result adds Net_Demand, Allocated_Qty, Backlog, Remaining_Capacity, Allocation_Order, Allocation_Strategy, and Allocation_Reason.

Eighteen focused tests passed. The real Stage 3 artifact produced `data/processed/allocation_result.csv` with 5,931 rows. Stage 4 does not calculate KPIs, service level, utilization, risk, recommendations, forecasting, optimization, AI, or dashboard changes.


## Stage 5 Implementation Record

Stage 5 evaluates the immutable Stage 4 allocation result through three separated in-memory modules: `kpi_engine.py` calculates numerical KPIs, `performance_evaluator.py` applies the approved status rules, and `performance_manager.py` orchestrates aggregation and Baseline comparison. Capacity is deduplicated at Scenario × Plant × Week before ratio-of-sums utilization is calculated.

The consolidated `data/processed/performance_result.csv` contains Scenario, Scenario × Plant, and observed Scenario × Week KPI rows plus status and scenario-comparison fields. Backlog is read from Stage 4, never recalculated or carried across weeks. Sixteen synthetic-focused tests and the full repository suite passed. Stage 5 does not modify allocation, add product KPI artifacts, create composite scores, or implement UI, dashboards, AI, or recommendations.


## End-to-End Runner Implementation Record

`src/run_planning.py` provides the single `run_planning(...)` orchestration entry point for the completed Stage 2–5 backend. It calls `run_planning_pipeline`, `generate_scenarios`, `run_allocation`, and `evaluate_allocation` in sequence; all business logic remains in those existing modules.

The runner requires a planning start/end week and disruption plant, with approved example defaults of 10% demand surge and 20% capacity reduction. It writes horizon-specific outputs beneath `data/processed/scenario_runs/{start}_{end}/` by default, protecting historical artifacts. It validates arguments, preserves deterministic schemas/order, and supports reproducible reruns.

## Dashboard Integration MVP

A separate Streamlit presentation layer is implemented at `dashboard/scenario_planning_app.py`. It preserves the existing Power BI Control Tower and consumes the runner outputs (`performance_result.csv`, `allocation_result.csv`, and `scenario_snapshot.csv`) without duplicating scenario, allocation, or KPI logic. The app exposes planning horizon, demand surge, capacity disruption, and disruption plant controls, invokes `src/run_planning.py`, and provides Scenario Overview, Scenario Comparison, and Capacity Allocation Detail views.


## Revised three-day sequential upgrade — implemented vertical slice

The owner authorized the reduced scope after the original planning-only program. Actual executable contract: [sequential_v1](../improvement_program/04_data_contracts.md). This is not completion of every original Route B WP.

Implemented:
- Explicit dual demand with source-line exclusions and no embedded DataCo whitelist.
- Coverage-aware input preparation; UNKNOWN/partial weeks block execution.
- Product equivalent workload, separate plant-week pools, explicit calibration inputs.
- Multiweek inventory, same-week production, external receipt events, both shortage modes and isolated scenarios.
- Existing product-priority allocation retained through an explicit caller policy; backlog served first within each product.
- Four configurable scenario kinds without rewriting historical demand.
- Independent source/requirement/greedy/cohort/conservation checks; stronger legacy validation.
- Production coverage versus demand fulfillment, terminal stock/backlog, loss flows and workload metrics.
- Isolated manifest-backed runs and prepared-result loading in the existing Streamlit app. Optional Plotly absence no longer blocks table/new-mode imports.

New source files: planning_inputs.py, demand_preparation.py, workload_model.py, inventory_engine.py, sequential_planner.py, sequential_validator.py.
Existing source changes: allocation_engine.py, allocation_validator.py, scenario_generator.py, kpi_engine.py, run_planning.py and dashboard/scenario_planning_app.py.
Five focused test files cover inputs, independent corruption checks, transitions, sequential integration and pipeline publication.

The persisted demonstration under tmp/planning_upgrade_demo_2026-11-17 is entirely synthetic test data; it does not resolve real DataCo eligibility or establish actual manufacturing/procurement facts. Reproduce with the command in the root README. Existing data/master, raw, processed baselines and PBIX are protected.

Remaining real-source choices: status whitelist (particularly hold/payment/pending states), actual or explicitly synthetic opening supply, and any change from retained product-first priority to a global backlog-first override. Input CSVs/configuration must identify source/provenance; no unspecified values become production defaults.

Deferred: full original Route B scope, new risk thresholds/probabilities, DOI/safety-stock model expansion, automatic procurement, forecast generation, plant-specific factors, configurable production lead times and PBIX page consolidation. No new permanent hierarchy was created.


## Source-independent CSV intake — implemented 2026-11-17

Current external contract: [Planning CSV Inputs](../planning_csv_inputs.md). SYNTHETIC_DEMO and USER_DATA both create CanonicalPlanningInputs and share the existing scenario, sequential planner, independent validator and KPI call sequence. No duplicate planning engine was introduced.

New source adapter: src/csv_planning_inputs.py. Canonical bundle lives in src/planning_inputs.py; source-neutral order preparation is separate from the backward-compatible DataCo wrapper. Runner API run_csv_planning requires no data root. Config-relative CSVs support canonical-to-source column mappings, custom status meanings and string/leading-zero identifiers.

Permanent examples and nine CSV templates are under examples/planning. The synthetic example preserves the previous fixture's quantities/workload; the user example uses custom headers and SKUs. Optional DataCo is a USER_DATA profile with the approved whitelist and explicitly synthetic stock/workload/capacity assumptions. Its prior whitelist/opening-method blockers are resolved for that demonstration; no profile rule is universal.

Intake reports identify missing capabilities, explicit assumptions, source classifications and canonical keys/types. Missing demand stays UNKNOWN. Unit/foreign-key/cardinality checks precede simulation. Optional factors, receipts, backlog and zero initialization require explicit settings when absent. DataCo/reference-dependent regression classes skip only when their optional artifacts are unavailable; portable engine tests remain executable without a data directory.

An actual DataCo reference run exposed a -1.14e-13 machine-roundoff capacity balance. The shared planner now normalizes only negligible negative residuals and still rejects over-allocation beyond the existing numeric tolerance. A hand-reproduced regression and KPI pool-balance checks cover the fix.

The Streamlit entry now defaults to the portable sequential mode; reference inputs are not read on initial load. Full upload/mapping wizards remain deferred. Detailed tests, run IDs and protected-data checks are in tmp/data_source_extensibility_2026-11-17.md.

P5 EV-05 exact-count integration is recorded in the [P5 readiness update](../ai_copilot/p5_offline_evaluation/P5_PAID_ACCEPTANCE_READINESS.md). The one measured count is bound to transient payload bytes, and paid reservation now fails closed on missing or changed exact-count evidence. This does not alter planning business rules or activate paid execution.

## Phase 3 WP2 — Scenario Trade-off Analysis (2026-11-18)

Owner-authorized implementation follows the complete [WP2 v1.0 specification](../wp2_scenario_tradeoff_analysis_specification.md), independently of historical Route B work-package numbering. [Implementation progress and acceptance evidence](../wp2_implementation_progress.md) records sequential WP2.1–WP2.4 gates.

`src/scenario_comparison.py` provides explicit same-run ComparisonInput/Scope/Result contracts and pure comparison; `src/comparison_io.py` reuses the WP1 published loader, adds row-count validation and exports comparison context/metrics/cohort/evidence CSVs. Service and terminal backlog use the existing sequential KPI engine; workload and current-week-unfulfilled flows aggregate native allocation rows. Fixed reference priorities define SELECTED and its complement; candidate priority changes never reclassify products. Comparisons distinguish COMPARABLE, DESCRIPTIVE_ONLY and BLOCKED, with POLICY_CONTRAST, input differences, N/A and workload incompatibility reasons.

The existing Streamlit sequential view has one additional Scenario Trade-off Analysis tab, explicit unselected scenario controls, empty-by-default priorities, three-group comparisons, source references/downloads and an explicit side/product handoff into existing WP1 navigation. Shared capacity stays separate and unique at plant-week grain. WP1 investigation helpers/exports, upload workflow, planning/allocation/inventory/KPI formulas and existing tests are unchanged from the pre-WP2 worktree. No cross-run comparison, replay, new scenarios, actions, AI, dependencies or PBIX changes.


## Phase 2 — Integrated presentation implementation (2026-11-19)

The earlier intake entry stating that the upload/mapping wizard remained deferred is historical; the current Streamlit application implements that workflow. Reuse it, do not build a second intake engine.

Central display metadata and the en/zh-TW JSON catalogs provide application-owned labels/help. English is default. CSV-mode language selection is inside the existing form: Apply language and keep form inputs transmits pending values without validation or planning. Other modes use the sidebar. Explicit widget identities and locale-state capture preserve valid selections while retaining original Run/Candidate reset rules. Workflow/context captions distinguish global scenario from the independent WP2 pair; WP1 navigation remains manual.

Backend/raw diagnostic details, IDs, machine statuses, filenames and exported values remain canonical. No engine, schema, comparison/cohort/export logic, Run or dependency change was made. The implementation-time screenshots initially showed missing Traditional Chinese glyphs; subsequent final acceptance records T32 PASS in the remediated tested runtime. T01–T33 and P2-G00–G08 pass at their declared layers; Phase 2 is recommended COMPLETE — PASS WITH LIMITATIONS, pending owner review. CJK fonts remain container-local. See the [final acceptance report](../phase_2/PHASE_2_FINAL_ACCEPTANCE_REPORT.md) and [service verification report](../phase_2/PHASE_2_FINAL_SERVICE_VERIFICATION_REPORT.md). This is not a production/operational-data certification or a Phase 1 limitation fix.


## Stage 8 — Cloud AI answer format v2 (2026-12-02)

The Cloud Copilot path (`CloudAIService.ask_with_tools`) requests `answer_format="v2"`. The selection payload then carries the code-derived `answer_depth`, `requested_frame` and `glossary`, which `verify_tool_request` recomputes. The explanation turn uses `EXPLANATION_V2_SCHEMA` (segments, status, facts with ids), validated by `structured_answer_check` in `local_tool_orchestrator.py`. The offline Stage 6 rehearsal and the Fake path keep v1 (`{summary, facts}`). Metric meanings, synonyms and unavailable concepts live only in `src/ai_copilot/metric_catalog.py`. Add a catalog entry for any new numeric tool field; a test fails otherwise. What-if decision records (`local_whatif._decision_records`) read engine outputs only. Copilot modules must be listed in both `docs/deployment/STREAMLIT_CLOUD_ALLOWLIST.txt` and `CLOUD_COPILOT_MODULES`, with `ALLOWLIST_SHA256` updated. Glossary formulas (`metric_catalog._FORMULAS`) must hold on engine output. `FormulaEngineTests` re-checks them, so add a formula only after verifying it there. The no-tool path may repeat number tokens from `static_number_text` (static glossary text, whose only digit is 100) but never Planning values. Interpretation sentences are rendered with the `ai_interpretation_tag` label, not italics.



## UI/UX redesign U1 — application shell (2026-12-03)

`dashboard/ui_shell.py` is presentation only: theme style layer, brand, top navigation and display formatters. Keep Planning, KPI and Copilot logic out of it.

- **Pages:** page IDs are stable machine values (`overview`, `scenarios`, `risks`, `copilot`, `data`). The canonical page is `st.session_state["ui_page"]`. Switch pages from callbacks with `ui_shell.set_page()`, never by writing `ui_workspace`: the segmented control stores its translated label and is re-synchronized from `ui_page` on every run.
- **Hidden widgets:** Streamlit drops the state of widgets that a run does not render. Values that must survive a page switch are re-assigned in `_persist_page_state()` (`_PAGE_STATE_PREFIXES`, `_PAGE_STATE_KEYS`, `ui_shell.PERSISTED_KEYS`).
- **Active run:** `sequential_run_dir` is the canonical active run. The Data page path field is synced from it before the widget renders.
- **Locale snapshot:** buttons must be excluded from the `_apply_locale` snapshot.
- **Theme fonts:** Streamlit accepts one font URL per theme option and drops the whole theme on a multi-family URL. Keep `font` a plain stack; the style layer loads the fonts.
- **Tests:** AppTest suites navigate with `tests/ui_nav.py`.
- **Deployment:** new dashboard modules must be added to the Cloud allowlist with `ALLOWLIST_SHA256` updated.


## UI/UX redesign U2–U5 (2026-12-03)

- **KPI deltas:** read the engine's `<KPI>_Change` columns; never compute a KPI or delta in the UI.
- **Translated widget values:** `segmented_control` and `pills` store their formatted label, so a language change returns `None`. Keep a canonical state key, re-sync the widget from it before rendering, record changes in `on_change`, and bind the locale in `format_func` (`lambda v, locale=current_locale(): ...`). Used for navigation (`ui_page`) and the Copilot role (`copilot_role_choice`).
- **Enum codes:** show config and engine codes with `ui_shell.code_label()` (`shell.code.<CODE>` strings); stored and exported values stay unchanged.
- **Dark theme:** the light primary color needs dark button text; `ui_shell.inject_style()` adds it when `st.context.theme.type == "dark"`.
- **zh-TW Markdown:** write bold labels as `**標籤**：`, not `**標籤：**`. A closing `**` after full-width punctuation followed by CJK text is not parsed as bold.
- **Copilot auto-prepare:** `copilot_view._auto_prepare()` builds the Context and Brief after unlock and on scenario change; "Close" sets `copilot_auto_paused`.


## Enterprise realism phase (2026-12-14)

Scope: `docs/enterprise_realism/SCOPE.md` (Q1–Q22, Owner-approved).

- **Optional layer:**
  - Line/material planning switches on only when the config lists a `lines` file (`CanonicalPlanningInputs.line_material`).
  - Without it, the legacy EqWU path is unchanged.
  - Engine: `src/line_material_planner.py`. Validator: `src/line_material_validator.py`, which runs before publication. KPIs: `src/line_material_kpis.py`. None of them do file I/O.
- **Derived values:**
  - With lines, workload factors are 1 / primary run rate (hours per unit, unit `HOURS`).
  - Plant capacity is the sum of line hours.
  - Supplying `workload_factors`, `weekly_capacity` or a calibration together with `lines` is an input error.
- **Shortage policy:**
  - `resolve_shortage_policy()` in `src/planning_inputs.py` is the single place that maps `Lost_Sales_Pct` and the legacy `Backlog_Policy`.
  - Do not re-derive the label elsewhere.
- **Artifacts:**
  - Line runs publish extra tables: `line_results`, `material_results`, `planned_purchase_orders`, `past_due_releases`, `line_material_kpis`, `line_master`, `material_master`.
  - `dashboard/enterprise_views.load_enterprise_outputs()` verifies their hashes and Run_ID.
  - The Copilot (`src/synthetic_context.py`) tolerates exactly these names and never reads them.
  - Adding another artifact requires updating `_TOLERATED_EXTRA_ARTIFACTS`.
- **Live panel:**
  - `enterprise_views.remember_run_source()` stores the base config and the inputs folder of the active run (`ui_run_source`).
  - `build_live_config()` rewrites only the scenario multipliers and `Lost_Sales_Pct`.
  - Uploads are kept in a `tempfile.mkdtemp` folder for the session so recalculation needs no re-upload.
- **Demo v2:**
  - `scripts/generate_synthetic_enterprise.py` writes `examples/planning/synthetic_enterprise/`.
  - Keep v1 (`synthetic_realistic`) for the frozen Copilot evaluation.
  - Calibration and storyline tests are in `tests/test_enterprise_demo_v2.py`. Re-run them after any generator change.
- **Display:**
  - `risk_text._short_number` keeps two significant digits below 0.1, so hours-per-unit factors no longer show as 0.
  - Use `enterprise_views.unit_label()` for `HOURS`.
- **Cloud:**
  - The new modules and the v2 demo files are in `docs/deployment/STREAMLIT_CLOUD_ALLOWLIST.txt`, and `ALLOWLIST_SHA256` has been updated.
  - A release is still a separate Owner decision.

## Planner/Buyer usability phase (2026-12-14)

Scope: `docs/planner_buyer_usability/SCOPE.md` (grill Q1–Q30, Owner-approved). Display-only. The engine, the frozen rules and the published artifacts are unchanged.

- **Upload (WP-1):**
  - `CSV_INPUT_SCHEMAS` in `dashboard/scenario_planning_app.py` lists the eight line/material datasets (`LINE_DATASETS`, `MATERIAL_DATASETS`).
  - Group rules are in `_line_material_upload_errors()`.
  - When lines are present, `REPLACED_BY_LINES` uploads and the factor/calibration options are disabled, and `_build_upload_config()` skips their requirements.
  - Schema labels must equal the en `dataset.*` locale values, because `localize()` maps them back.
- **Cause logic (WP-3, WP-9):**
  - `dashboard/action_views.py` holds the one place that turns allocation rows into causes (`_short_rows`, `cause_text`).
  - Line runs use `Binding_Constraint`; single-pool runs use pool `Unmet_Workload` (PLANT_CAPACITY/OTHER).
  - The cause split equals `line_material_kpis`, and the tests check this.
- **This week page:**
  - Thisweek page = planning week 1.
  - Done marks live only in `st.session_state["_action_done"]`.
  - CSV export uses `utf-8-sig`.
- **Buyer (WP-4):**
  - `dashboard/buyer_views.py` implements D7 (expedite = pull in the earliest later open PO not yet suggested, each PO once, shortage weeks in date order; else emergency order) and D8 (coverage weeks from on-hand plus open POs, without planned POs).
  - Open PO IDs come from the run's `open_purchase_orders` source file through the existing loader. Without that file it falls back to `Open_PO_Receipts` with PO_ID "—".
- **Terms (WP-10):**
  - Display terms are in the locale files: Capacity used per unit, Capacity Used, Capacity Shortfall, capacity units.
  - `risk_text.unit_text()` renders units; `translate()` now also rewrites English engine text.
  - Canonical column names and engine text are unchanged.
  - Copilot wording in `src/ai_copilot` (metric catalog, instructions, unit regex) was synced; no tool or logic changed.
- **Shell:**
  - `ui_shell.PAGES` includes `thisweek`.
  - `ui_shell.info_tip()` puts long captions into a help tooltip.
  - Session-state keys of buttons that start with `ui_` must contain `_button_`. Otherwise `_apply_locale()` restores them on a language switch, and Streamlit raises an error.
- **Upload cleanup (WP-8):**
  - `dashboard/upload_cleanup.py` removes only `control_tower_upload_*` directories inside `supply_chain_copilot_*` directories.
  - It never follows symlinks.
  - It runs once per process, plus after each successful upload.
- **WP-2 countermeasures (engine change approved by the Owner 2026-12-14):**
  - `src/countermeasures.py` parses and checks the optional scenario field `Countermeasures`; no file I/O.
  - `generate_sequential_scenarios` applies `Priority_Changes` and `Extra_Plant_Capacity`.
  - `simulate_line_material(..., countermeasures=)` and `plan_material_requirements` apply `Extra_Line_Hours` and `PO_Arrival_Changes`; `validate_line_material_results(..., countermeasures)` uses the same PO weeks and checks 168 h per line-week.
  - `run_planning` rejects line/PO levers in single-pool runs, and the line planner rejects plant-capacity levers.
  - UI: `dashboard/countermeasure_views.py` (one set in `st.session_state["_cm_set"]`); the scenario name is `<Base>_Countermeasures`, labelled by `ui_shell.scenario_label`. `build_live_config` re-attaches the set to the rebuilt base scenario.
  - Tests: `tests/test_countermeasures.py` (standard scenarios unchanged, each lever, limits, single pool, determinism, Copilot reads the standard scenarios), `tests/test_countermeasure_ui.py`.
- **Copilot brief for enterprise runs (found and fixed 2026-12-14, Owner approved the contract extension):**
  - **Symptom:** the Copilot brief was BLOCKED for line/material runs and for any run whose scenarios use `Lost_Sales_Pct`. Since the extended demo became the Cloud default (cb7c450), this included the default Cloud plan.
  - **Fix in `src/ai_brief`:**
    - `builder.LIMITATIONS` lists the two reviewed line/material limitations.
    - `contract.KINDS['source'].Dataset` accepts the optional enterprise datasets (opening backlog, priorities, lines, materials, BOM, open POs and the others).
    - `scenario_config` carries `Backlog_Policy` and `Lost_Sales_Pct`, both from `planning_inputs.resolve_shortage_policy` (projection only, no new rule).
    - `src/ai_copilot/metric_catalog.py` has a `Lost_Sales_Pct` entry with the new unit `PERCENT` (already a percentage). The orchestrator accepts it written with or without the % sign.
  - **Unchanged:**
    - The Copilot still has no line or material tools (SCOPE §2).
    - Its `simulate_synthetic_what_if` stays the single-pool Stage 6 what-if, so on a line run its result is an approximation.
    - The countermeasure scenario is not offered in the Copilot scenario list.
  - **Tests:** `tests/test_copilot_brief_enterprise_runs.py`.
- **Copilot wording (Owner decisions 2026-12-15, live check findings):** `stage6_local_validation.COPILOT_HISTORY_SENTENCE` tells the model two things:
  - Write Unmet_Workload as 產能缺口 (capacity shortfall), and never translate field names word by word.
  - For line or material questions, say that the Copilot cannot read those results yet and point to the Materials and This week pages. Never say that the plan has no such data.
- **Refusal feedback phase 1 (Owner decision 2026-12-15, options A+B+C of `docs/ai_copilot/real_ai_roadmap/stage_8/COPILOT_REFUSAL_FEEDBACK_PROPOSAL.md`):**
  - `CloudAIRejected` carries `retried` (set by `ask_with_tools` from the tool loop), and for a non-safety answer refusal `verified_facts` + `executions`.
  - `local_tool_orchestrator.verified_cited_facts` takes only the citation from the refused drafts; every value is copied from the tool result (max 12). Safety refusals carry no numbers.
  - `copilot_view.refusal_kind` maps the rule code to a cause class (`ai_check` for the number/contradiction groups and unknown EX_/NT_/SEL_ rules; question-side `future`, `unavailable`, `scenario`, `range`, `role`, `no_records`; safety `real_data`, `metric`, `level`; else `generic`).
  - `refusal_details` builds the stored chat entry: tips per class (`_REFUSAL_TIPS`), context (planning period from `data_scope.Planning_Horizon`, active scenario), fact groups (`source_groups`) and up to 3 code-built questions (`refusal_suggestions`: one per cited metric, then the role suggestions). Clicking one only fills the question box; no AI call.
  - `_ai_failure_message` no longer says "nothing was retried" and no longer appends `(ref: …)`; the code is a caption "錯誤代碼（供支援用）".
  - Not built: D (try-again button), E (second automatic retry).
  - Live-check fixes (2026-12-15):
    - The refusal list shows only `METRICS` fields, under their catalog names.
    - Suggestions skip CONFIG fields and `*_Numerator`/`*_Denominator`.
    - The eval runner counts only `stAlertContentError` as a refusal.
  - Tests: `tests/test_copilot_refusal_feedback.py` (12).
- **Header layout (2026-12-14):** the top-bar columns are `[1.35, 5.3, 1.45, 1.3]`, so the six English page buttons fit in one row at 1440 px.

## FastAPI + React web app — W0 foundations (2026-12-15)

Scope: `docs/web_app/SCOPE.md` (Owner-approved 2026-12-15, option A isolation). The Streamlit app is not touched.

- **Layout:**
  - `api/` holds the FastAPI back end: `main.create_app`, `settings`, `sessions`, `deps`, `jobs`, `routers/`, `tests/`, a `Dockerfile` with its own `.dockerignore`, and its own `requirements*.txt`.
  - `web/` holds the Vite + React + TypeScript front end: MUI, ECharts, React Router, TanStack Query, i18next, Vitest.
- **Local setup:**
  - `.venv312/bin/python -m venv .venv-api && .venv-api/bin/pip install -r api/requirements-test.txt`
  - `cd web && npm install`
  - Run both servers with `web/scripts/dev.sh`: the API on :8000 and the web app on :5173, with `/api` proxied.
- **Sessions:**
  - The cookie `ct_session` holds only `<id>.<HMAC-SHA256>`. Session state lives in memory on one instance: 4 h idle expiry, at most 200 sessions, the least recently used dropped first.
  - Deployed (`WEB_COOKIE_SECURE=1`): `WEB_SESSION_SECRET` (32+ chars) is required, the cookie is `SameSite=None; Secure`, and the OpenAPI docs are off.
- **CSRF:** a state-changing route depends on `deps.require_csrf`. It needs an existing session, an allowed `Origin` (`WEB_ORIGINS`) when the header is present, and an `X-CSRF-Token` equal to the session token from `GET /api/session`. CORS allows only `WEB_ORIGINS`.
- **Jobs:**
  - `JobRunner` runs on a 2-thread pool. A job is readable only by the session that created it (`GET /api/jobs/{id}`).
  - On failure the client sees only an error code; the traceback goes to the log.
- **Version:** `GET /api/version` returns the API version, the commit (`APP_GIT_COMMIT` or git) and `sequential_v1`. A test pins that value to `src/run_planning.py`.
- **Locales:**
  - `web/scripts/sync-locales.mjs` copies `dashboard/locales/*.json` (read-only) into the git-ignored `web/src/locales/generated/` before dev, build and test.
  - Web-only keys use the `web.` prefix in `web/src/locales/web.*.json`. A test fails if one overrides a Streamlit key.
  - i18next uses single-brace placeholders and no key separator, matching the Streamlit files.
- **Theme:** `web/src/theme.ts` copies the Graphite tokens from `.streamlit/config.toml` (light and dark). The page ids and order match `dashboard/ui_shell.PAGES`.
- **Isolation tests** (`api/tests/test_isolation.py`):
  - `dashboard/`, `requirements.txt`, `.streamlit/` and the Cloud allowlist are unchanged since `862c84c`.
  - `src/` changes are additions only.
  - `api/` never imports `dashboard` or `streamlit`.
  - `api/tests/test_w0_foundations.py` skips itself in the Streamlit venv, so root discovery stays green.
- **Tests:**
  - API: `.venv-api/bin/python -m unittest api.tests.test_w0_foundations api.tests.test_isolation` (18).
  - Web: `cd web && npm test` (11).
- **Known:**
  - The JS bundle is 760 kB (243 kB gzip) because it carries both full locale files plus MUI. Code-splitting per page comes with W1.
  - Starlette warns that its TestClient will move to `httpx2`. We keep the approved `httpx` for now.
  - The Dockerfile is not built locally (no Docker here). Cloud Build verifies it in W4.

## FastAPI + React web app — W1 Overview, Scenarios and Copilot (2026-12-15)

- **Plan API** (`api/plan.py`, `api/views/`, `api/routers/plan.py`):
  - Each session runs the packaged extended demo in its own temporary folder (`POST /api/plan/demo`, a job). `POST /api/plan/recalculate` takes the live demand, capacity and lost-sales settings (same bounds as Streamlit).
  - `GET /api/plan/overview?scenario=` and `GET /api/plan/scenarios` return raw numbers and codes; the front end formats them like `ui_shell`.
  - The run and comparison loaders are copied, because `src/comparison_io` imports the dashboard.
- **Copilot API** (`api/copilot/`, `api/routers/copilot.py`):
  - `texts.py` and `view.py` are copies of the `dashboard/copilot_view.py` labels and pure view logic. `api/tests/test_copilot_parity.py` compares them with the original (runs in `.venv312`; it is the one file under `api/` allowed to import the dashboard).
  - `service.py` keeps the Streamlit session-state flow in `session.data['copilot']`: unlock (`authenticate_ai_access`, 5 wrong → 15 min lockout), the 10-question chat and 3-question history per plan run, scenario and role, clarification, and `CloudAIService.ask_with_tools` (unchanged checks, retry, salvage and budgets).
  - The trusted Context is built from the session's published run (`SyntheticHarness(fixture_id='published_run')`, about 8 s) and rebuilt when fewer than 90 s of its 300 s remain.
  - Settings come from environment variables with the Streamlit Secrets names (`AI_ACCESS_SALT_HEX`, `AI_ACCESS_SCRYPT_HEX`, `AI_REAL_PROVIDER_ENABLED`, `AI_MODEL_ID`, `AI_PRICE_*`, `AI_SESSION_ESTIMATED_USD_LIMIT`, `AI_PROCESS_DAILY_QUESTION_LIMIT`, `OPENAI_API_KEY`). The web service gets its own values (approval A5).
  - Endpoints: `GET /api/copilot`, `POST /api/copilot/unlock|lock|new|ask`. An ask returns a clarification at once, or a job whose result is a chat turn or a not-sent message.
  - Tests inject `app.state.copilot_settings` and `app.state.copilot_transport` (a scripted model); the network is blocked.
- **Web:** `OverviewPage` renders `components/copilot/CopilotPanel` below the plan; answers and refusals are plain text (no markdown or HTML). Copilot labels are `web.copilot.<Streamlit key>`.
- **Tests:**
  - API: `.venv-api/bin/python -m unittest api.tests.test_w0_foundations api.tests.test_isolation api.tests.test_w1_plan api.tests.test_w1_copilot` (40).
  - Parity: `.venv312/bin/python -m unittest api.tests.test_copilot_parity` (4).
  - Web: `cd web && npm test` (23).
- **Known:**
  - Like Streamlit, the password lockout is per session; a new session starts a new count. The process-wide daily and monthly budgets still apply.
  - The EChart chunk is 1.1 MB (361 kB gzip) and loads with the Overview page.

## FastAPI + React web app — W2 This week, Risks and Materials (2026-12-16)

- **API** (`api/views/thisweek.py`, `risks.py`, `materials.py`; `api/routers/pages.py`): view models of the session's published run; nothing plans.
  - This week: `GET /api/plan/thisweek?scenario&window` (2/4/8 weeks) returns the four groups. Causes come back as `{cause, detail}` codes; the web words them with the `reason.*` / `cause.*` keys. Done marks: `POST /api/plan/thisweek/done`, kept in the session only (scoped by run, scenario, group and item). The CSV export is built in the browser (UTF-8 with BOM).
  - Risks: `GET /api/plan/risks`, `/risks/product`, `/risks/plant` (with the line view), `/risks/allocation`, `/investigation` (plant → product → week; missing levels resolved like Streamlit's hand-off) and `/investigation/{name}.csv` (evidence with the investigation context columns). `POST /api/plan/risk-thresholds` sets or resets the session's custom risk criteria (display only); the Overview badge follows.
  - Materials: `GET /api/plan/materials?scenario&supplier&plant&material` returns KPIs, shortages, supplier summary, expedite suggestions (D7), coverage weeks (D8), the timeline for one plant · material, planned and past-due POs. `POST /api/plan/countermeasures/pull-in` adds a pull-in suggestion to the session's countermeasure set (`session.data['cm_set']`, same shape as Streamlit `_cm_set`); the simulation runs in W3.
- **Copied logic (option A):** buyer rules D7–D9, the action list, plant products, the product weekly view and the investigation resolver are copies. `api/tests/test_w2_parity.py` compares them with `dashboard/action_views`, `buyer_views` and `scenario_planning_app` (runs in `.venv312`; allowed by `test_isolation.py`).
- **Web:** `pages/ThisWeekPage`, `RisksPage` (four tabs; `?tab`, `plant`, `product`, `week`, `line` in the URL so Overview hand-offs work), `MaterialsPage` (`?supplier`, `plant`, `material`). `lib/riskText.ts` is a copy of `dashboard/risk_text.py`; its test uses strings produced by the Python version.
- **Wording overrides:** `web/src/locales/overrides.{zh-TW,en}.json` rewords a few Streamlit strings for the web app only (Owner W1 review); a locale test checks they only reword existing keys and keep placeholders.
- **Tests:**
  - API: add `api.tests.test_w2_pages` to the W1 command (50 in total).
  - Parity: `.venv312/bin/python -m unittest api.tests.test_copilot_parity api.tests.test_w2_parity api.tests.test_isolation` (11).
  - Web: `cd web && npm test` (34). The page tests use `src/test/fixtures/pages.json`, generated from the real API (Baseline).
- **Known:** the Data page settings "show technical columns" do not exist yet (W3), so the product risk table shows the compact columns only; the full allocation detail is in the collapsible table.

## FastAPI + React web app — W3-0 Materials review and W3 Data, countermeasures, guide (2026-12-16)

- **W3-0 (web and Streamlit, Owner-requested):** display only; no planning rule or engine output changed.
  - `dashboard/buyer_views.py`: `supplier_summary` is replaced by `supplier_overview(extra, suggestions, scenario, end)` (status URGENT / EXPEDITE / ORDER / NONE, materials, lead time, shortage weeks per plant, first shortage week, orders to release in the range, pull-ins, emergency orders, expedite quantity, past due) and `order_schedule(extra, scenario, end)`. The range is `RANGE_CHOICES = (1, 4, 8, 0)` weeks (0 = whole horizon; default 4) through `range_end`.
  - `dashboard/enterprise_views.py`: KPI `material_affected_products` (distinct products with a week whose binding constraint is MATERIAL and unmet quantity > 0) replaces the unmet-from-material KPI; three guide lines on the Materials page; planned POs add `Extra_Order_Qty` = planned PO − net requirement.
  - The expedite table is split into columns with a "remaining N still arrives in week W" note.
  - `api/views/materials.py` and `overview.py` hold the copies; `api/tests/test_w2_parity.py` compares them for every range. `api/tests/test_isolation.py` lists the Owner-requested dashboard files in `OWNER_REQUESTED`; any other `dashboard/` change still fails the test.
- **Countermeasure simulation** (`api/views/countermeasures.py`, routes in `api/routers/pages.py`): a copy of `dashboard/countermeasure_views.py`. The set lives in `session.data['cm_set']`.
  - `GET /api/plan/countermeasures?base` returns the panel (bases, lock, line model, weeks, lines, plants, POs with earlier weeks, products, the set, the comparison).
  - `POST /api/plan/countermeasures/levers|remove|run|reset`. A refused lever is 422 `{"code": "CM_<CODE>", "params": {...}}`; the web words `cm.err.<code>` with the params (line-hour limit 168 − available hours; plant capacity up to 100 % of the base week).
  - Loading a demo or running uploaded data clears the set (its levers name the old lines, POs and products).
- **User guide** (`api/views/guide.py`, `GET /api/guide?locale`): reads `dashboard/user_guide/locales/*.md` read-only with a copy of `guide_content` parsing; parity test against the Streamlit parser. `api/Dockerfile` copies only that folder of `dashboard/`. The web `GuideDrawer` renders it with `lib/markdown.tsx` (paragraphs, lists, pipe tables, bold, inline code; no HTML) and can reopen the first-use tour.
- **Data page** (`api/views/data.py`, `api/routers/data.py`): copies of `CSV_INPUT_SCHEMAS`, `CSV_FIELD_ALIASES`, `_csv_preview`, `_suggested_column`, `_suggested_horizon`, `_build_upload_config`, `_line_material_upload_errors` (parity-tested). Validation is only `src.csv_planning_inputs.load_csv_planning_inputs`; the run is `run_config`.
  - Uploads are raw CSV bodies: `PUT /api/data/uploads/{dataset}?name=` (no multipart parser, no new dependency); 10 MB per file, 40 MB per session; bytes stay in the session until a run writes them into the session's temporary folder (the previous upload folder is removed).
  - `GET /api/data/schema`, `/templates/{dataset}`, `POST /api/data/inspect` (order statuses, plants, suggested horizon), `/check` (READY / BLOCKED report), `/run` (re-checks, then a plan job), `GET /api/data/run` and `/outputs/{file}` (KPI results, allocation detail, run manifest). `POST /api/plan/demo?which=small|extended`.
- **Tests:** API: add `api.tests.test_w3_countermeasures api.tests.test_w3_data` to the W2 command. Parity: `api.tests.test_w2_parity` now also has `W3Parity`. Web: `src/pages/W3Pages.test.tsx`; fixtures for the panel and the Data page are generated from the real API.

### Owner answers after the W3 review (2026-12-16)

- **Copilot refusal explanations (web only; O1, O2, O3, O6, O7, O8):** `api/copilot/refusal.py` `explain()` adds `cause` (ai_error / not_in_data / out_of_range), `retried`, `reading` (the engine's `parse_requested_frame` of the question: metric, level, scenario, period, plus the part the failed check is about), `specific` (asked vs cited metrics, the unavailable or future words), `highlight` (the problem words) and frame-built `suggestions` to the copied `view.refusal_details` output. The copy itself is unchanged, so `test_copilot_parity` still compares it with Streamlit. The metric phrases in the suggestions are words the question parser recognises. `web/src/components/copilot/RefusalView.tsx` words it; entries without `cause` still render the phase-1 panel. Test: `api.tests.test_copilot_refusal_explain`.
- **W1 wording in Streamlit:** the web overrides moved into `dashboard/locales` and `dashboard/copilot_view.py` (and its copy `api/copilot/texts.py`); `dashboard/copilot_view.py` is in `OWNER_REQUESTED`.
- **Supplier summary default:** `DEFAULT_RANGE = 1` in `buyer_views` and its copy; `buy.summary_caption_week` words a one-week range.
- **Known limits (seen in the browser with a scripted model):** the reading shows what the engine's parser recognises, so "各工廠" alone reads as level 未指定 (the parser wants wording such as "by plant"). When a refusal has a safety reason the engine attaches no cited facts, so the metric sentence falls back to "the AI's answer did not use that metric".

## FastAPI + React web app — W4 Phase 1: back end on Cloud Run (2026-12-16)

- **Build and deploy:** `api/cloudbuild.yaml` has three steps:
  - build with `--file=api/Dockerfile` and `APP_GIT_COMMIT=$SHORT_SHA`;
  - push to `asia-east1-docker.pkg.dev/$PROJECT_ID/control-tower/control-tower-api:$COMMIT_SHA`;
  - `gcloud run deploy`.
- **Service settings:**
  - secrets come from Secret Manager by name (`--set-secrets`): `OPENAI_API_KEY`, `AI_ACCESS_SALT_HEX`, `AI_ACCESS_SCRYPT_HEX`, `WEB_SESSION_SECRET`;
  - the other settings are substitutions passed with `--set-env-vars=^@^…`;
  - `_AI_REAL_PROVIDER_ENABLED` defaults to `false`;
  - max 1 instance with `--no-cpu-throttling`, because sessions, jobs and Copilot counters live in process memory.
- **Trigger:** `deploy-web-api` runs on a push to `main` that touches `api/**`, `src/**`, `examples/**` or `dashboard/user_guide/locales/**`. Changes to `docs/`, `deploy/` and `web/` do not deploy.
- **Audit:** `deploy/gcp/audit_readonly.py` is read-only (the Owner runs it in Cloud Shell):
  - an allow-list of gcloud command prefixes; any command containing `access` is refused; `user:` members are masked;
  - the default mode checks IAM, secrets, Artifact Registry cleanup, triggers and the GitHub connection;
  - `--post-deploy` checks the running service.
- **Test:** `api.tests.test_w4_deploy_config` (text checks of the YAML, the Dockerfile and its ignore file).
- **Known:**
  - Cold start is about 8 s.
  - `WEB_ORIGINS` is empty until the front end is deployed.
  - A cross-site cookie (`pages.dev` → `run.app`) is blocked by Safari and Incognito; a same-origin proxy is proposed for Phase 2.
  - Report: `docs/web_app/PHASE1_BACKEND_DEPLOYMENT_REPORT.md`.

### W4 Phase 2: same-origin proxy on Cloudflare Pages (2026-12-16)

- `web/functions/api/[[path]].ts` re-exports `onRequest` from `web/src/proxy/apiProxy.ts`. Pages deploys it from the `web` root directory automatically.
- What the proxy does:
  - It forwards method, headers and a buffered body to `${API_ORIGIN}${path}${query}`.
  - It refuses with 502 when `API_ORIGIN` is not a bare `https://host`, and with 404 outside `/api`.
  - The API's own Origin and CSRF checks are unchanged. `WEB_ORIGINS` must list the `*.pages.dev` origin (set through `_WEB_ORIGINS` in `api/cloudbuild.yaml`).
- Build: leave `VITE_API_BASE` unset. If it is set, the browser calls Cloud Run directly and the cookie becomes third-party again.
- Test: `web/src/proxy/apiProxy.test.ts`. `new Request(url, request)` does not copy the method in Node, so the proxy builds the init explicitly.
