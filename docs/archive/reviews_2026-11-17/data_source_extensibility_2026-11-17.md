# Data Source Extensibility — Completion Record

Date: 2026-11-17. Scope: stable CSV intake, reproducible synthetic demo and basic user data; no enterprise integration platform.

## Outcome

Implemented SYNTHETIC_DEMO and USER_DATA as two source modes feeding the same CanonicalPlanningInputs bundle. Both use the same existing scenario generation, sequential planning, independent result validation and KPI sequence. DataCo is an optional USER_DATA reference configuration.

Permanent input authority: [Planning CSV Inputs](../../planning_csv_inputs.md). [Working examples](../../../examples/planning/README.md) include the existing fixture converted to portable files, a custom-header/string-ID user example, an optional DataCo profile and nine CSV header templates.

## Repository assessment and implementation choices

Inspected the existing sequential runner's source reads, demand helper, canonical/key checks, workload model, planner, validator, KPI logic, Streamlit loader and existing synthetic fixture. The dependency was in the input path: fixed raw/master/ABC locations and raw column labels. The engine itself already accepted independent weekly facts and state.

The smallest correction was a CSV adapter plus a common bundle, not a second engine or a replacement architecture. Neutral external fields map to existing internal compatibility labels. Arbitrary IDs including SKU-A, 001 and NA are preserved. No user dataset needs DataCo headers, statuses, integer product IDs or an ABC file.

Implemented:
- Configurable canonical-to-source column mapping and dataset-specific status eligibility.
- Weekly demand, including status-separated totals, or order-line input.
- Gross/qualified/excluded reconciliation with row-level source trace.
- Product/plant/key/relationship, finite numeric, coverage, unit and scenario-reference checks.
- Explicit optional-input assumptions, separated from provided sources and derived values.
- Capability reports identifying BLOCKED inputs rather than fabricating facts.
- Primary Streamlit mode/config now uses the portable synthetic example; optional reference files are not read automatically.
- Validation-only CLI and source-independent run_csv_planning Python entry point.

The former DataCo helper remains as a backward-compatible reference adapter. It is not used to impose status spellings on the portable user interface. The retained internal Product Card Id name is a compatibility alias for generic Product_ID, not a data-source restriction.

## Schemas and assumptions

Required logical data: Product Master, Plant Master, Demand, Product-Plant Mapping, Weekly Capacity and Initial Inventory. The contract explains explicit initialization or synthetic capacity-calibration alternatives.

Optional Workload Factors, External Receipts and Opening Backlog are supported. Missing factors require an explicit uniform factor/unit assumption; omitted receipts require NONE; omitted opening backlog requires ZERO. Zero stock initialization also requires explicit ZERO. Partial balances or unknown demand are never silently filled.

One plant per product, one quantity unit per aggregate cohort and Sunday-ending buckets remain current model limits. Different source quantities/units need a supported cohort or explicit upstream conversion. No ERP routing, automatic procurement or forecast generation was added.

## DataCo reference configuration

[Optional DataCo configuration](../../../examples/planning/dataco_reference/config.json):
- Qualified: COMPLETE, CLOSED, PROCESSING.
- Forced excluded: CANCELED, SUSPECTED_FRAUD.
- Other/unrecognized statuses excluded unless explicitly configured.
- Separate versioned synthetic zero opening inventory; no historical inventory or replenishment file read.
- Explicit synthetic product workload weights and workload-capacity calibration.
- Explicit 54-product covered cohort for 2017-01-01 through 2017-03-26; source/cohort scope recorded.

Full source totals: Gross 384,079; Qualified 214,705; Excluded 169,374. Selected horizon qualified demand is 19,374; this cohort omits no qualified demand from that chosen horizon. The workload weights, zero supply assumptions and 0.75 capacity target are configurable synthetic demonstration parameters, not actual manufacturing standards or universal user-data defaults.

## Actual successful runs

| Example | Data mode | Status | Product-week states | Plant-week pools | KPI rows | Manifest |
|---|---|---|---:|---:|---:|---|
| synthetic_demo | SYNTHETIC_DEMO | PUBLISHED | 24 | 12 | 32 | [run](../../../tmp/planning_source_runs/sequential_20261117T130829_37d2418290d1/run_manifest.json) |
| user_data | USER_DATA | PUBLISHED | 24 | 12 | 32 | [run](../../../tmp/planning_source_runs/sequential_20261117T130829_fe4ecbfc745e/run_manifest.json) |
| dataco_reference | USER_DATA | PUBLISHED | 2808 | 156 | 224 | [run](../../../tmp/planning_source_runs/sequential_20261117T130830_bf9605d7c325/run_manifest.json) |

All three final runs passed independent validation and hash/run-identity checks in the dashboard loader. Synthetic/user examples do not read any reference-data paths.

A preliminary optional-reference execution exposed a -1.14e-13 floating capacity residual and remained UNPUBLISHED. The planner now normalizes only machine-roundoff residuals and rejects excess beyond the existing numerical tolerance; KPI balance checks and a regression fixture cover it. Failed run records were retained, not relabeled successful.

## Tests performed and results

- Full repository suite with reference artifacts present: **152 tests passed**, no skips.
- Isolated copy containing src, tests, examples and dashboard code but **no data directory**: **108 tests passed; 44 explicitly reference-dependent tests skipped** (152 discovered, exit 0).
- New CSV intake tests: 24 passed. Includes custom headers/IDs, identical canonical inputs and outcomes for both modes, no DataCo/ABC dependency, missing optional data/explicit assumptions, unknown periods, status mapping, unit mismatch, duplicate keys, invalid numerics, supplied future plans, blocked publication and receipt-scenario foreign keys.
- Added regression: negligible capacity-sum roundoff cannot create negative slack or utilization above one.
- Existing reference regression classes still execute normally when files exist; they skip with explicit reasons only when optional reference artifacts are unavailable.
- CLI validation and complete execution exercised; published output loading exercised.
- Syntax/link/diff checks are recorded in the final verification below.
- Browser interaction and live Power BI refresh are not claimed tested. Input/schema/helpers and published-run loaders are tested.

## Files created

- src/csv_planning_inputs.py: CSV adapter and structured InputValidationError.
- tests/test_csv_planning_inputs.py: 24 targeted tests.
- docs/planning_csv_inputs.md: active external CSV/API/CLI contract.
- examples/planning/: portable synthetic/user files, nine templates and optional DataCo reference assumptions/configuration (33 files).
- This temporary completion report and unique run artifacts under tmp/planning_source_runs/.

## Existing files modified

- src/planning_inputs.py: canonical bundle and shared policy constant.
- src/demand_preparation.py: generic mapped-order preparation separated from legacy reference restrictions.
- src/run_planning.py: portable intake branch, common execution/publication and validation-only CLI.
- src/sequential_planner.py and src/kpi_engine.py: tested numerical pool-residual correction and balance guards.
- dashboard/scenario_planning_app.py: portable default, source/diagnostic display, lossless ID loading and optional reference handling.
- tests/test_sequential_upgrade.py: numeric regression.
- tests/test_scenario_generator.py, test_dashboard_app.py, test_run_planning.py and test_planning_pipeline.py: explicit optional-reference availability gates.
- Root README/specification and existing permanent developer/journal/contract/pending/change records: current strategy and resolved DataCo-specific decisions.

No source dataset, baseline output, PBIX or historical completion report was rewritten. No dependency install, database, ERP integration, authentication, Git commit or branch operation.

## Protected artifacts and final verification

SHA-256 comparison: **31 original CSV files unchanged**. Changed originals: 0. Original PBIX unchanged: true.

Final verification:
- 46 local links in current/authored contracts, examples, report and entry-point documents resolved.
- All 30 source/test/dashboard Python files parsed successfully.
- Nine CSV templates and 33 example/configuration files are present.
- git diff --check passed.
- Existing root README image placeholders were not changed as unrelated historical content.
- Final successful manifests are linked above; input reports expose six canonical dataset summaries, provenance and scope. No report-only business rule exists outside permanent documentation.

## Remaining UI work and limits

Delivered interface: CSV + JSON column/status mapping, validation CLI, canonical Python API and the existing config-path runner. A multi-file upload wizard or interactive mapping editor is deferred as requested.

Historical facts are not reconstructed for missing inventory/procurement/production data. Synthetic assumptions are explicitly classified; USER_PROVIDED is a declared origin, not independent factual verification. Legacy warning messages about intentionally invalid test dates and older fractional-capacity dtype handling remain nonblocking.

Next use: copy the working user example, supply real CSVs and matching units/coverage, change provenance appropriately, validate inputs, then run the same engine. No DataCo approval or repository dataset is required.

