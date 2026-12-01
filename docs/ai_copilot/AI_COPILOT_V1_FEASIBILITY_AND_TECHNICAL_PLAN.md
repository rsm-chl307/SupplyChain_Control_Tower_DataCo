# AI Decision Copilot V1 — Feasibility Assessment and Technical Plan

Assessment date: 2026-11-20 (UTC). Status: **planning only; no implementation or provider invocation**.

## 1. Executive Summary

Option E, a hybrid deterministic/AI architecture, is feasible for a read-only, evidence-linked planning explanation feature. The existing cross-week pipeline already publishes sufficient demand, inventory, backlog, capacity, service, validation, and provenance information for a useful first AI Analysis Brief. Existing risk and comparison functions can supply deterministic interpretations without asking an LLM to calculate anything.

**Recommended verdict: proceed with an offline Brief Foundation; conditionally feasible for paid AI execution and protected Cloud access.** Durable one-call authorization across Cloud restarts, provider-account spending configuration, password-widget handling, privacy approval, and independently verified Cloud deployment remain release gates. None of these capabilities currently exists simply because this report proposes it.

A Brief must distinguish actual published facts from existing deterministic views, optional user-selected investigation/comparison results, unavailable business context, and new Brief metadata. The existing system does not establish causal responsibility, monetary impact, supplier performance, or alternative scenario outcomes that have not been run. AI recommendations must remain advisory, with no mutation tools or planning execution privileges.

One real initial acceptance invocation is proposed, only after all offline gates and an explicit owner authorization. Zero real provider invocations are permitted for development, tests, prompt experiments, retries, or this assessment.

## 2. Current System Architecture Findings

### 2.1 Verified repository baselines

| Repository | Branch / local HEAD | Read-only remote main verification | Working state |
|---|---|---|---|
| Original `/workspace/SupplyChain_Control_Tower_DataCo` | `main` / `6e451b9660dd3be09e632e10ff8698b39a267b07` | `git ls-remote origin refs/heads/main` returned the same SHA | Existing modified/untracked V1.1/V1.2/V1.2.1 code, guides, tests, reports, diagnostics and 10 tracked `.pyc` modifications; index empty |
| Deployment `/tmp/sct-community-deployment` | `main` / `281ac77ba0745c1ebea041fc8f347ade07b8b6b2` | Same command returned `281ac77ba0745c1ebea041fc8f347ade07b8b6b2` | Clean; index empty |

Deployment remote: `https://github.com/rsm-chl307/SupplyChain-Control-Tower-Demo.git`. Original remote remains the separate DataCo repository. The deployment baseline is actual local/remote evidence, not an assumption based on the previous conversation. Neither remote was changed. No fetch, commit, push, deployment, or Cloud UI acceptance was performed in this assessment. Cloud redeployment/browser acceptance remain independently unconfirmed.

`src/kpi_engine.py`, `planning_risk.py`, `scenario_comparison.py`, `comparison_io.py`, `csv_planning_inputs.py`, `sequential_planner.py`, `inventory_engine.py`, and `sequential_validator.py` are byte-identical between repositories. `src/run_planning.py` differs: deployment strengthens legacy output protection and generates unique temporary paths. Entry points intentionally differ in data access, available UI paths, and security controls. Do not port the original entry point over the deployment version.

### 2.2 Supported path and ownership of calculations

`dashboard/scenario_planning_app.py::_user_csv_upload_workflow` or `_sequential_views` → `src/run_planning.py::run_csv_planning` → `run_sequential_planning` → `src/csv_planning_inputs.py::load_csv_planning_inputs` → existing scenario/workload/inventory allocation → `validate_sequential_results` → `calculate_sequential_kpis` → publication.

The publisher writes twelve CSVs with `Run_ID` and `Schema_Version=sequential_v1`, records hashes and row counts, and sets `Execution_Status=SUCCEEDED`, `Validation_Status=PASSED`, `Publication_Status=PUBLISHED` only after success. Failed attempts remain unpublished. The schema must not be changed to accommodate AI.

The dashboard's `load_sequential_outputs(..., include_evidence=True)` verifies publication, artifact containment/hash, identities and required columns. `src/comparison_io.py::load_comparison_input` additionally checks artifact row counts and `validate_comparison_input`. The proposed Brief boundary must apply session authorization **before** either loader: a loader that verifies internal artifact containment is not itself an authorization service for arbitrary Run paths.

`src/planning_risk.py` constructs risk summaries and investigation views when requested; these are not separately published risk CSVs. `src/scenario_comparison.py::compare_published_results` returns an in-memory `ComparisonResult` for a valid, explicit same-Run comparison. It is not a persistent comparison registry. The current UI does not expose a reusable authenticated Copilot context; that interface would be new work.

### 2.3 Proposed trust boundary

Existing engine → published results → current-session authorized selection → read-only verified load → existing deterministic risk/comparison results → proposed Brief builder → proposed semantic/schema/privacy checks → exact Markdown/JSON preview → human approval bound to its digest → server-side execution gate → OpenAI adapter → proposed response checks → safe presentation.

No provider adapter may import a planning runner, execute code, access arbitrary paths, run tools, publish results, or initiate another scenario. Use plain input data, not an agent with repository/file-system permissions.

## 3. Existing Data and Artifact Inventory

All following CSVs are emitted by `src/run_planning.py::run_sequential_planning` and described in `run_manifest.json.Artifacts.<name>.{Path,SHA256,Rows}`. Each has `Run_ID` and `Schema_Version`; Scenario exists only where actually present. Numeric quantities are validated finite/nonnegative where required. Loader converts IDs to strings; do not coerce them to integers or lose leading zeroes.

| Artifact (`<name>.csv`) | Native grain / key (in addition to Run) | Relevant exact fields | Normal cross-week / deployment availability |
|---|---|---|---|
| `eligibility_ledger` | Source record/order line; WEEKLY record can use `Source_Record_ID`; ORDER_LINES uses `Order Item Id` | `Plant_ID`, `Product Card Id`, `Order_Date`, `Gross_Demand`, `Qualified_Demand`, `Excluded_Demand`, `Is_Qualified`, `Exclusion_Reason`, `Eligibility_Version` | Both supported CSV modes; identifiers vary by demand format; never treat generated scenario demand as a source order |
| `weekly_demand` | Plant × Product × Sunday-ending Week | `Gross_Demand`, `Qualified_Demand`, `Excluded_Demand`, `Coverage_Status`, `Coverage_Basis`, `Eligibility_Version` | Both; source-qualified, scenario-independent |
| `demand_coverage` | Plant × Product × Week | Same coverage/demand fields and keys | Both; unknown/out-of-scope demand must not become zero |
| `initial_state` | Plant × Product at horizon opening | `Beginning_Inventory`, `Beginning_Backlog`, `Provenance_Type`, `Initial_State_Version` | Both; explicit data or allowed declared assumptions |
| `external_receipts` | `Receipt_ID`, optionally Scenario, with Plant/Product/usable Week | `External_Receipts_Qty`, `Provenance_Type`, `Receipt_Schedule_Version` | Both; legitimately empty when no modeled receipts |
| `workload_factors` | Product | `Workload_Factor`, `Factor_Version`, `Workload_Unit`, `Provenance_Type` | Both; factor is positive, units/version constrained |
| `capacity_baseline` | Plant; optionally Week for a calendar | `Baseline_Workload_Capacity`, `Capacity_Version`, `Factor_Version`, `Workload_Unit`, `Provenance_Type`, optional `Order_Date` | Both; distinguish uploaded vs calibrated synthetic capacity |
| `scenario_snapshot` | Scenario × Plant × Product × Week | `Scenario_Qualified_Demand`, `Incremental_Demand`, `Planning_Priority`, `Backlog_Policy`, `Quantity_Unit`, coverage fields | Both; scenario assumptions are modeled, not forecasts |
| `capacity_pools` | Scenario × Plant × Week | `Baseline_Workload_Capacity`, `Available_Workload_Capacity`, `Allocated_Workload`, `Remaining_Workload_Capacity`, `Unmet_Workload`, `Workload_Shortage`, unit/version | Both; shared capacity must not be counted once per product |
| `allocation_result` | Scenario × Plant × Product × Week | Opening/current/ending quantities, workload, priority and allocation order listed in §5 | Both; quantities and workload are distinct units |
| `performance_result` | Four independent grains: Scenario; Scenario × Plant; Scenario × Week; Scenario × Plant × Week | `Aggregation_Level`, applicable Plant/Week, service numerator/denominator, workload/utilization, terminal stocks, losses | Both; unused Plant/Week dimensions can be null; never sum overlapping aggregation levels |
| `validation_result` | Validation-check occurrence | `Check_ID`, `Message`, `Passed`, `Rows_Checked` | Both; `Check_ID` can repeat, so it is not a unique row key |
| `run_manifest.json` | One Run | `Run_ID`, `Schema_Version`, three lifecycle statuses, `Configuration`, `Scope`, `Input_Validation`, `Source_Hashes`, `Artifacts`, `Limitations`, timestamps, `Environment` | Both CSV paths; some legacy adapter metadata differs and is outside public Demo scope |

An existing historical synthetic manifest was inspected read-only at `tmp/planning_source_runs/sequential_20261117T130829_37d2418290d1/run_manifest.json`, together with headers of its twelve files. It confirms actual persisted names and shapes; it is **not** evidence that this historical folder exists or is authorized in the deployed Cloud session. No row values or personal information were needed. Deployment has no tracked `data/` or `tmp/` paths; its current session must first generate approved results. Absence of a selected published Run means Brief generation must be unavailable.

## 4. AI Analysis Brief Proposed Schema

### 4.1 Closed V1 shape (design, not generated data)

```json
{
  "brief_version": "1.0",
  "brief_status": "DRAFT",
  "run_context": {},
  "data_scope": {},
  "data_quality": {},
  "planning_summary": {},
  "capacity_analysis": {},
  "service_analysis": {},
  "inventory_analysis": {},
  "risk_analysis": {},
  "root_cause_evidence": {},
  "scenario_comparison": {},
  "system_limitations": {},
  "source_manifest": []
}
```

The empty objects above illustrate section boundaries, not valid completed content. Do not default to `VALIDATED`. Proposed status lifecycle is `DRAFT → VALIDATED` or `BLOCKED`; `VALIDATED` is assigned only by the future validator, not copied from a Run's `PASSED` or from AI. A valid Brief may contain optional sections explicitly marked unavailable.

Every analysis section has required `availability`, `reason`, `records`, `source_refs`, and `selection` fields. Availability is one of the five requested classifications. Unavailable sections have empty records, an explicit reason, and no invented zero. Selection is the fixed applicable Run/scenario/grain/filter context, not a free-text instruction. Scalar records use the **exact existing field names** from §5; no free-form arbitrary source columns. Selection of bounded rows is allowed; report truncation explicitly and never claim a subset represents the full Run.

Each record's source reference resolves to a local provenance entry. Scalar missing values serialize as JSON `null`, with an explicit per-value reason in a `value_states` map (`UNDEFINED_DENOMINATOR`, `SOURCE_MISSING`, `NOT_APPLICABLE`, `EMPTY_SELECTION`, `UNSUPPORTED`). These are new transport labels, not replacements for existing machine statuses. Keep original statuses alongside them.

Use strict versioned JSON Schema with `additionalProperties:false`, required keys, constrained enums, typed date strings, finite numbers, bounded arrays/text and conditional semantic rules. Closed record schemas differ by artifact or existing deterministic view. Do not accept arbitrary dictionaries, Python objects, NaN, Infinity, paths, or executable content. This report proposes the contract; an executable JSON Schema is not implemented here.

### 4.2 Binding the nested record types

`run_context`, `data_scope` and `data_quality` are typed objects with only the leaf fields explicitly listed in §5. The six analytical sections use the common section envelope and closed artifact/view-specific record arrays. `scenario_comparison` adds the typed `context`, `metrics`, `membership` and `pool_context` children from §5; an absent comparison leaves all those collections empty. `system_limitations` has controlled text records and references. `source_manifest` is the source-reference registry, not the full original manifest.

Envelope `availability` is assigned from the verified source/selection condition; `reason` must be a controlled explanation rather than a fabricated fact. `selection` is derived solely from the current authorized Run/scenario and applicable existing investigation/comparison selection. `source_refs` are opaque registry IDs derived from artifact hash plus fields/keys; `record_keys` retain the exact source names. For validation rows without unique keys, use a byte-hash-bound row position, explicitly marked as a locator rather than a source business ID. `value_states` describes existing unavailable values without changing them. These wrapper leaves have no direct historic CSV column; they are explicitly proposed metadata, never classified as pre-existing business output.

The schema's rule for an empty record is source-specific: empty receipts may be valid, empty optional comparison is explicitly unavailable, and missing required performance is blocking. `records` is not an escape hatch for unlisted fields. Future additions require a new mapped contract version and privacy review.

### 4.3 What is new metadata rather than a discovered system fact?

`brief_version`, `brief_status`, availability/reason, `source_refs`, `value_states`, selection/truncation descriptors, content digest, redaction aliases and future authorization identifiers are proposed packaging/control metadata. Their origins are builder configuration, validated selectors and verifier results—not a historical source field or a newly calculated KPI. Distinguish them from existing business facts. A content digest covers the exact canonical JSON bytes, selection, schema/definition versions and privacy policy version. Approval covers the full outbound body, including instructions and response schema; changing any of it invalidates approval.

## 5. Complete Field-to-Source Mapping

This is the complete V1 **business-field allowlist**; grouped fields in a row share its source, type, grain and availability unless noted. No additional leaf field is implicitly authorized. Paths `M`, `P`, `A`, `C`, `S`, `V` mean manifest, performance, allocation, capacity pools, scenario snapshot, validation. Artifact names resolve to the inventory above, in both repositories. Dates are ISO strings after serialization; numbers remain original finite numeric values. CSV-loaded numeric columns have no single guaranteed Pandas dtype, so runtime type checks are necessary. IDs are strings; nullable dimensions are allowed only where defined.

Availability: **A** AVAILABLE (direct supported output); **D** DERIVABLE (projection, formatting, joining provenance, or reusing an existing deterministic view, no new KPI); **C** CONDITIONAL; **N** NOT_AVAILABLE; **O** REQUIRES_OWNER_DECISION. “Both” means available after successful supported cross-week execution, not guaranteed at page opening. Existing deterministic view reuse must preserve the existing definition and be labeled separately from persisted facts.

| Proposed section / leaf fields | Exact verified source / producer | Type / native grain / identities | Class; original/deployment; organization needed |
|---|---|---|---|
| `brief_version` | New builder contract constant, no existing source | string / Brief | D metadata; future in both |
| `brief_status` | New validator result; input gate checks M lifecycle and V, but no existing Brief status | enum / Brief | D metadata; cannot assert currently implemented |
| `run_context.Run_ID`, `Schema_Version` | M same names; `run_sequential_planning` | string / Run | A; both; copy |
| `run_context.Execution_Status`, `Validation_Status`, `Publication_Status` | M same names | string / Run | A; both; require SUCCEEDED/PASSED/PUBLISHED |
| `run_context.Started_At`, `Finished_At` | M same names | date-time strings / Run | A on published Runs; both |
| `run_context.Scenario` | Explicit current selection constrained to M `Configuration.scenarios[].Scenario` and A/P `Scenario` | string / Run × Scenario | C; both; no automatic Baseline |
| `run_context.Comparison_ID` | `ComparisonResult.context.Comparison_ID` | string / explicit comparison | C; both only when valid comparison exists; null otherwise |
| `data_scope.Planning_Horizon` | M `Scope.Planning_Horizon` | two ISO dates / Run | A; both |
| `data_scope.Product_IDs`, `Selected_Products`, `Quantity_Unit`, `Demand_Basis` | M `Scope` same fields; CSV adapter `scope` | string[] / int / string / string; Run | A CSV workflow; both; pseudonymize IDs outbound |
| `data_scope.Plant_IDs` | `initial_state.Plant_ID` unique identifiers | string[] / Run | D; both; extract distinct existing scope, not a KPI |
| `data_scope.native_grains` | Inventory/`scenario_comparison::_evidence` grain dictionary plus schema registry | string descriptors / source | D metadata; both; never infer from label alone |
| `data_scope.Data_Mode` | M `Data_Mode` | enum string / Run | A CSV; both SYNTHETIC_DEMO or USER_DATA |
| `data_quality.Status`, `Capabilities`, `Unavailable_Capabilities` | M `Input_Validation` same names; CSV adapter report | string / constrained object / string[]; input validation | A CSV; both; retain READY vs READY_WITH_ASSUMPTIONS distinction |
| `data_quality.Errors`, `Warnings`, `Assumptions`, `Derived_Values` | M `Input_Validation` same arrays | typed arrays / Run or named assumption | A CSV; both; select safe named values and redact free text; no blanket report forwarding |
| `data_quality.Sources` | M `Input_Validation.Sources[]`: `Dataset`, `Rows`, `Classification`, `Version`; `Columns`, `Column_Mapping`, `Path` exist but excluded outbound | string/int metadata / source dataset | A; both; sanitize, do not expose local paths or arbitrary user headers |
| `data_quality.Coverage_Status_Counts` | M `Scope.Coverage_Status_Counts` | object of status→int / scoped coverage | A CSV; both; no new aggregation |
| `data_quality.checks[].Check_ID`, `Message`, `Passed`, `Rows_Checked` | V same fields; `validate_sequential_results` | string/string/bool/int / check occurrence with Run | A; both; `Message` sanitize; row locator not unique Check_ID alone |
| `data_quality.source_availability` | `investigation_source_status(M)` outputs `Source_SHA256`, `Source_Status` | string / original source dataset | C; both; original uploads may already be gone; do not reread arbitrary paths for AI |
| `planning_summary.Configuration` selected leaves: `assumption_version`, `planning_interpretation`, `planning_start_week`, `planning_end_week`, `quantity_step`, `allocation_policy`; scenario `Scenario`, `Demand_Multiplier`, `Capacity_Multiplier`, `Disruption_Plants`, `Disruption_Weeks`, `Backlog_Policy` | M `Configuration` / scenario config | strings, dates, numbers, arrays/null / Run or Scenario | A CSV; both; whitelist these leaves, exclude `files` paths; alias plant IDs |
| `planning_summary.Aggregation_Level`, `Scenario`, `Plant_ID`, `Order_Date`, `Backlog_Policy` | P same columns; `calculate_sequential_kpis` | strings/date, nullable dimensions / one of four grains + Run | A; both; default one Scenario-level row, not all four summed |
| `planning_summary.Scenario_Qualified_Demand`, `Required_Production_Qty`, `Internal_Production_Qty`, `External_Receipts_Qty` | P same columns | number / selected P grain | A; both; flow measures already aggregated by engine |
| `planning_summary.Gross_Demand`, `Qualified_Demand`, `Excluded_Demand` | P optional preserved columns; scope also contains differently scoped totals | number / selected P grain | C column presence; both; never substitute a differently scoped denominator |
| `capacity_analysis.pools[]`: `Scenario`, `Plant_ID`, `Order_Date`, `Baseline_Workload_Capacity`, `Available_Workload_Capacity`, `Allocated_Workload`, `Remaining_Workload_Capacity`, `Unmet_Workload`, `Workload_Shortage`, `Workload_Unit`, `Factor_Version`, `Capacity_Version` | C exact fields; `simulate_sequential` / scenario pool preparation | numeric/bool/string/date / Scenario × Plant × Week + Run | A; both; unique pool rows, never multiply by product count |
| `capacity_analysis.summary`: `Capacity_Utilization`, `Available_Workload_Capacity`, `Allocated_Workload`, `Remaining_Workload_Capacity`, `Bottleneck_Plant_Weeks` | P exact columns | numbers / selected P grain | A; both; copy existing utilization, do not recalculate in builder |
| `capacity_analysis.plant_summary`: `Scenario`, `Plant_ID`, `Available_Workload_Capacity`, `Allocated_Workload`, `Remaining_Workload_Capacity`, `Unmet_Workload`, `Bottleneck_Weeks`, `Plant_Weeks`, `Capacity_Utilization` | `planning_risk::plant_bottleneck_summary(C)` | string + numeric / Scenario × Plant | D existing view; both; preserve exact implementation and source refs |
| `service_analysis`: `Demand_Fulfillment_Rate`, `Demand_Fulfillment_Numerator`, `Demand_Fulfillment_Denominator`, `Fulfillment_Basis`, `Production_Coverage_Rate`, `Ratio_Zero_Policy` | P same columns; `calculate_sequential_kpis` | number/null, string / selected P grain | A; both; definition in §6 |
| `service_analysis`: `Fulfilled_Current_Qty`, `Fulfilled_Horizon_Backlog_Qty`, `Fulfilled_Opening_Backlog_Qty`, `Lost_Sales_Qty` | P same columns or A at detailed scope | number / original grain, explicitly specified | A; both; do not mix grain across sources |
| `service_analysis.detail`: `Current_Unfulfilled_Qty`, `Unmet_Production_Qty`, `Unmet_Workload` | A exact columns | number / Scenario × Plant × Product × Week + Run | A; both; demand misses ≠ production shortfall ≠ workload |
| `inventory_analysis.detail`: `Beginning_Inventory`, `Beginning_Backlog`, `Beginning_Opening_Backlog`, `External_Receipts_Qty`, `Ending_Inventory`, `Ending_Backlog`, `Ending_Opening_Backlog`, `Ending_Horizon_Backlog`, `Backlog_Policy`, `Quantity_Unit` | A exact columns; `transition_inventory` / `simulate_sequential` | numbers + strings / Scenario × Plant × Product × Week + Run | A; both; no cross-week stock sums |
| `inventory_analysis.terminal`: `Ending_Inventory`, `Ending_Backlog`, `Ending_Opening_Backlog`, `Ending_Horizon_Backlog` | P same columns | number / terminal selected period of each product, aggregated only per engine's P grain | A; both; record horizon and policy |
| `risk_analysis.products`: `Scenario`, `Product Card Id`, `Product_Name`, `Planning_Priority`, `Risk_Category`, `Risk_Reason`, `Demand_Fulfillment_Rate`, `Production_Coverage_Rate`, `Ending_Backlog`, `Lost_Sales_Qty`, `Unmet_Workload` | `planning_risk::product_risk_ranking(A)` | string/number / Scenario × Product across its plants and horizon | D existing view; both; no persisted Risk_Category column assumed |
| `risk_analysis.drivers`: `Product_Unmet_Workload`, `Product_Allocated_Workload`, `Plant_Week_Allocated_Workload`, `Plant_Week_Unmet_Workload`, `Plant_Week_Capacity_Utilization`, `Capacity_Reduction_From_Baseline`, `Capacity_Shortage`, `Risk_Signals`; selection `Scenario`, `Plant_ID`, `Product Card Id`, `Order_Date` | `planning_risk::risk_driver_details(A,C)` | number/nullable bool/string / product-week view with separate shared pool context | D existing view; both; signals are observations, not causal proof |
| `root_cause_evidence.selection`: `Run_ID`, `Scenario`, `Plant_ID`, `Product Card Id`, `Order_Date` | Current valid `INVESTIGATION_KEY` selection; `investigation_views` | strings/date / one investigation record | C; both; absent unless user explicitly chooses a valid record |
| `root_cause_evidence.views`: `selected_week`, `shared_capacity`, `allocation_peers`, `adjacent_weeks`, `observed_signals` | `investigation_views(A,C,...)` dictionary | A schema / C schema / A peer schema / adjacent A schema / driver schema | C; both; reuse separate tables; do not join source rows into product totals |
| `root_cause_evidence.source_records`: `Source_Record_ID` or `Order Item Id`, `Is_Qualified`, `Exclusion_Reason`, `Gross_Demand`, `Qualified_Demand`, `Excluded_Demand` | `filter_investigation_evidence` on eligibility ledger | ID/bool/string/numbers / original record grain | C demand format/source availability; both; retain record locator locally, minimize outbound |
| `scenario_comparison.context`: `Comparison_ID`, `Comparison_Schema_Version`, `Reference_Run_ID`, `Candidate_Run_ID`, `Reference_Scenario`, `Candidate_Scenario`, `Schema_Version`, `Data_Mode`, `Scope`, `Manifest_SHA256`, `Reference_Backlog_Policy`, `Candidate_Backlog_Policy`, `Policy_Comparison`, `Input_Differences`, `Comparability_Summary`, `Priority_Changed_Product_Count` | `ComparisonResult.context` from `compare_published_results` | strings/typed scope/string[]/counts/int / explicit same-Run comparison | C; both only when valid explicit pair/scope exists; do not silently construct a comparison in Brief builder |
| comparison `Scope` leaves: `product_ids`, `plant_ids`, `start_week`, `end_week`, `selected_priorities`, `cohort_basis`, `metric_ids`, `output_grain` | `ComparisonScope` normalized into context | string[]/dates/int[]/strings / full defined comparison scope | C; both; fixed Reference priority membership |
| `scenario_comparison.metrics[]`: `Comparison_ID`, `Cohort_ID`, `Metric_ID`, `Aggregation_Level`, `Plant_ID`, `Order_Date`, `Unit`, `Fulfillment_Basis`, `Reference_Value`, `Candidate_Value`, `Reference_Unit`, `Candidate_Unit`, `Reference_Numerator`, `Reference_Denominator`, `Candidate_Numerator`, `Candidate_Denominator`, `Delta`, `Delta_Unit`, `Comparability_Status`, `Reason` | `ComparisonResult.metrics` | identity/string + number/null / comparison × cohort × metric × grain × applicable Plant/Week | C; both; forward status/reason, not CSV display strings as new numeric values |
| `scenario_comparison.membership` | `ComparisonResult.cohort_membership`; required forwarded V1 leaves `Product Card Id`, `Cohort Membership`, `Priority Changed` | string/string/bool / Product within comparison | C; both; do not regroup using Candidate priority |
| `scenario_comparison.pool_context` | context `Plant_Capacity_Pool_Context`: `Side`, `Run_ID`, `Scenario`, `Plant_ID`, `Order_Date`, `Workload_Unit`, `Available_Workload_Capacity`, `Allocated_Workload`, `Remaining_Workload_Capacity`, `Unmet_Workload` | strings/date/numbers / side × plant-week | C; both; distinct from cohort-level capacity claims |
| `system_limitations.records` | M `Limitations`; input `Warnings`, `Unavailable_Capabilities`; comparison `Reason`; source availability | safe text arrays / corresponding scope | A for M; C other sections; both; approved code/static limitation wording is D metadata |
| `source_manifest[].artifact_name`, `artifact_sha256`, `rows` | M `Artifacts.<name>` key, `SHA256`, `Rows` | string/hash/int / artifact within Run | A; both; verify bytes before use |
| `source_manifest[].field_names`, `native_grain`, `record_keys`, `record_locator`, `source_ref_id`, `definition_ref` | Actual projected columns, verified keys from inventory/`KEYS`, schema registry, deterministic view definition; exact byte-row position only when no unique source key exists | bounded strings / selected artifact or view | D packaging; both; no invented business identifier |
| `source_manifest[].comparison_evidence` | comparison evidence refs `Comparison_ID`, `Side`, `Run_ID`, `Scenario`, `Artifact_Name`, `Artifact_SHA256`, `Native_Grain`, `Key_Filter`, `Metric_Definition_Reference`; `Artifact_Path`, `Provenance` exist locally but not forwarded wholesale | strings/parsed bounded filter / artifact × side | C; both; sanitize paths, free text and provenance |
| `source_manifest[].original_source_hash` | M `Source_Hashes` keyed by absolute source paths | hash / input source | C match to Sources; both; keep path private and expose safe dataset alias only |
| `risk_analysis.confirmed_root_cause`, financial loss/ROI, action cost, forecast accuracy, supplier reliability, actual shipment lateness, SLA breach threshold | No verified supported output/definition | unavailable | N; both; never fill from model knowledge |
| New severity thresholds, preferred service/utilization target, action priority policy, business objective weights | No approved owner policy for AI recommendations | proposed policy only | O; both; require owner decision; AI's qualitative assessment must not overwrite existing system risk categories |

Scope and source references accompany every table, not merely the entire document. No separate `Scenario_ID` field was verified in the supported artifacts: Scenario is an exact named string scoped by `Run_ID`. Represent that compound identity; do not invent a numeric Scenario_ID. `Comparison_ID` exists only in comparison results. IDs in an outbound payload may be pseudonyms, with a private reversible mapping to these real identities.

## 6. Availability, Semantics and Missing-Data Policy

### 6.1 KPI semantics that must survive packaging

`calculate_sequential_kpis` computes `Demand_Fulfillment_Rate`, not a universal persisted `Service_Level` column for cross-week results. At Scenario/Scenario × Plant grains, its numerator is `Fulfilled_Current_Qty + Fulfilled_Horizon_Backlog_Qty`, denominator `Scenario_Qualified_Demand`; pre-horizon backlog fulfillment is excluded. At week-bearing grains the numerator is only current-week demand served in that week. `Fulfillment_Basis` identifies `HORIZON_ORIGIN_COHORT` or `CURRENT_WEEK_COHORT`. The display labels Horizon/Weekly Service Level and comparison Metric_IDs must be linked to this definition; do not rename all rates into the same KPI.

`Production_Coverage_Rate = Internal_Production_Qty / Required_Production_Qty`, rather than demand service. `Capacity_Utilization` is already calculated from unique workload pools (with the existing engine's cap and zero policy); copy it, including the denominator context. Zero denominator is undefined/NaN, never an implicit 100%. `Ending_*` in performance uses the terminal row per product for the selected period, not the sum of weekly stocks. `Unmet_Workload` and lost sales are flows; terminal backlog is a stock. Under LOST_SALES, zero backlog is not evidence of complete service. Preserve opening/horizon-origin backlog distinctions and quantity/workload units.

Existing product risk categories are `At Risk`, `Watch`, `Healthy`. They arise from deterministic conditions in `product_risk_ranking`, including same-week misses, terminal backlog/loss and fulfillment. These are not the AI response's High/Medium/Low severity. The latter is advisory and must cite a declared rationale or approved policy.

### 6.2 Status and omission behavior

- Required Run identity/publication/hash/schema failure: Brief BLOCKED, no preview represented as validated, no API eligibility.
- Valid empty receipts: explicit no-receipt data/assumption, not a loader error. Empty non-receipt required published artifacts are rejected by the current loader; never work around that for AI.
- No selected investigation/comparison: section CONDITIONAL with `records:[]` and reason. Do not generate a pair silently or compare unrelated Runs.
- Missing optional source field: null and reason; source-format-specific record ID alternatives are explicit. Never invent an order ID for weekly rows.
- N/A/non-finite ratios: JSON null plus reason and original unit/denominator; reject Infinity or non-finite quantities. Do not turn every null into zero.
- Unsupported legacy/historical data: NOT_AVAILABLE in public Demo. Do not crawl historical data to complete a section.
- Hash-verified artifact ≠ verified historical truth. USER_PROVIDED describes provenance. Synthetic assumptions and synthetic fixtures remain labeled.
- Raw current source paths may have disappeared after upload execution. Prefer published evidence. Do not reconstruct or silently replace original evidence.
- Cap row counts per source, preserve exact key filters, order and coverage/truncation descriptors. If a safe complete summary cannot fit, fail preview rather than silently changing scope.

## 7. AI Decision Response Contract

Use strict JSON and a separate safe UI renderer. No raw model-generated HTML; no arbitrary Markdown links or executable code. The contract is proposed; none is implemented.

| Required response property | Closed shape and validation |
|---|---|
| `response_version` | fixed version string |
| `brief_digest` | exact approved digest; response cannot choose another Run |
| `executive_assessment` | bounded summary and principal concern; evidence refs required for material factual assertions |
| `key_findings` | 0–5 items: `finding_id`, `description`, `evidence_refs`, `numerical_evidence`, `potential_operational_impact`, `severity` ∈ High/Medium/Low, `severity_rationale` |
| `root_cause_interpretation` | separate arrays `observed_facts`, `system_identified_drivers`, `ai_interpretations`, `unverified_hypotheses`, `missing_evidence`; each assertion has evidence refs or an explicit unverified label |
| `recommendations` | 0–3 principal items: `recommendation_id`, `priority` ∈ High/Medium/Low, `proposed_action`, `rationale`, `expected_impact`, `trade_offs`, `required_validation`, `evidence_refs` |
| `decision_trade_offs` | 0–5 statements with references, comparison status, affected product groups and measures; empty/unavailable when evidence absent |
| `further_investigation` | bounded questions, reason, missing evidence and responsible review role if known; no fabricated organizational names |
| `limitations_and_confidence` | `data_completeness`, `evidence_quality`, `directly_supported_conclusions`, `inferences`, `unsupported_questions`, qualitative `confidence` ∈ Limited/Moderate/Strong and rationale; no percentage/probability score |

Numerical evidence item: `{source_ref_id, field_name, record_keys, value, unit}`. Each item must resolve to the approved Brief, match its numeric value and unit, and use the same scope/denominator/grain. `record_keys` are validated selectors, not arbitrary SQL/path strings. Model cannot create new references. References to unavailable sections cannot support factual claims. At most 3 principal recommendations; allow none when evidence insufficient.

All material numerical claims should be rendered from structured evidence slots; prohibit unreferenced numerals in prose other than formatting/IDs. Validate count limits, finite values, reference coverage and exact numeric equality with a documented serialization tolerance, not a tolerance that permits altered KPIs. Original numbers remain available beside rounded display text. A schema-valid response is not necessarily truthful: check unsupported outcome claims, causal language, mismatched groups, changed KPI semantics and recommendation impacts. Rejected/refused/incomplete output is not automatically repaired by another paid call.

Expected impacts are qualitative hypotheses unless they quote an already existing comparable scenario result. Never produce “capacity change will improve service by X” from an unrun alternative. Observed unmet workload may support “review capacity,” not proof of a bottleneck's causal responsibility or a guaranteed improvement. Do not recommend actions as executable commands.

## 8. OpenAI Integration Architecture

### 8.1 Replaceable boundaries

Proposed modules (names indicative, not created): read-only authorized context adapter; Brief builder; Brief schema/semantic/privacy validator; deterministic preview renderer; prompt builder; provider-neutral `DecisionProvider`; OpenAI adapter; response validator; execution/authorization ledger; protected Streamlit presenter. Inputs/outputs are immutable typed DTOs. A provider adapter receives only approved text/JSON bytes and model limits, never file-system access or Run runners.

No new dependency is needed for the assessment. Future dependency changes require review: a local schema library and OpenAI SDK can be selected/pinned during implementation; existing deployment requirements contain only Streamlit, Pandas, NumPy and Plotly. Do not assume an SDK is installed or cloud account access exists.

Responses API with a strict supported JSON Schema is an appropriate initial endpoint. Schema structure cannot prove evidence accuracy; handle refusals, incomplete output and API errors independently. No tools, web search, file upload, retrieval service, conversation history or agent loop. Use a fixed system instruction treating all Brief text as untrusted data. OpenAI's [Structured Outputs guide](https://developers.openai.com/api/docs/guides/structured-outputs) documents these constraints.

### 8.2 Model and cost proposal

Provisional low-cost candidate: `gpt-5.4-mini-2026-03-17`, pending owner confirmation, account availability and release-time recheck. Its official page lists Responses/Structured Outputs and standard text pricing of $0.75 input / $4.50 output per million tokens. These are documentation facts, not proof the owner's account can use it. [Model documentation](https://developers.openai.com/api/docs/models/gpt-5.4-mini).

The current official GPT-5 mini page marks it deprecated, so do not select it merely because it is cheaper. [GPT-5 mini documentation](https://developers.openai.com/api/docs/models/gpt-5-mini). GPT-6.1 Terra is another supported candidate at $1 input / $5 output per million tokens; quality/latency advantages have not been measured for this task. [GPT-6.1 Terra documentation](https://developers.openai.com/api/docs/models/gpt-6.1-terra).

Selection criteria: active supported snapshot, strict response support, bounded reasoning/output behavior, bilingual quality, evidence-reference reliability, project permissions and estimated upper cost. Do not run model comparisons or prompt experiments to choose a model; select using documentation and offline fixtures, then evaluate the one authorized response. No automatic fallback model after errors.

Proposed application caps, all requiring owner approval before a real request:

- Serialized Brief ≤32 KiB; full outbound request ≤64 KiB; input ≤8,000 tokens including instructions and schema. If a local tokenizer cannot establish the cap conservatively, block rather than call a provider token-count service.
- `max_output_tokens=2500`, including any charged reasoning output within the selected model's documented output budget; visible narrative target ≤1,200 words and principal recommendations ≤3.
- Synchronous request, no background mode or streaming, 60-second total application deadline, bounded connection/read timeouts, `max_retries=0` at SDK and transport/proxy/application layers. Cancellation or timeout does not prove the request was unbilled.
- Nominal upper estimate for 8k input + 2.5k output at the provisional rates: $0.006 + $0.01125 = **$0.01725**. This is planning arithmetic, not a supply-chain KPI or account charge. No cache discount assumed; fees/tax/regional or other pricing must be included if applicable. Propose a reserved per-request envelope of $0.03, not an unapproved authorization.
- Recheck current pricing and exact account/model limits before execution. Log predicted token/cost reservation, provider usage input/output/reasoning/cache details when returned, estimated actual charge, and whether accounting is final or unknown. A response token count is not an invoice.

Official SDK docs show automatic retries by default; explicitly disable them. Do not rely on SDK defaults or an empty UI button flag. [Python SDK retry/timeout documentation](https://developers.openai.com/api/reference/python).

### 8.3 Spending controls and secrets

Use a dedicated project-scoped credential with minimal permissions, API execution disabled by default, an owner-controlled global initial call allowance of one, atomic budget reservation, model allowlist, token/byte caps, concurrency one, and no bypass path. Reject a zero/missing/expired budget configuration. Credentials remain server-side only; they never enter Briefs, prompts, logs or source code.

The official spend-limit guide currently distinguishes alerts from enforced hard project/organization limits and warns enforcement is not instantaneous. Require owner-configured hard limits if available; do not assume an alert is a cap or claim an absolute cent-level billing guarantee. Provider limits complement the application's reservation, not replace it. [Spend-limit documentation](https://developers.openai.com/api/docs/guides/spend-limits).

Credential “validation” in Stage A means configuration presence and local checks only, not `/models`, ping or trial requests. Account permission errors can only be discovered on the one authorized execution unless owner supplies prior account evidence. Any extra network validation call requires separate approval. Do not assume ChatGPT Go subscription funding transfers to API billing; owner must establish API billing/budget independently, with no entitlement claim made here.

## 9. API Authorization and One-Call Execution Design

### 9.1 Stage A — entirely offline

Authenticate first for hosted Copilot access. Retrieve only current-session published Run; verify identity and allowed artifact paths. Assemble data with the field allowlist, validate types/semantics, apply minimization/redaction, and produce canonical JSON plus Markdown Preview. Show unavailable sections and source links resolved locally. Owner sees exact outbound body, model, schema/prompt versions, caps, cost estimate and disclosure that data leaves the app. No key is required for these operations, and tests must block all provider network paths.

### 9.2 Stage B — exactly one planned initial invocation

Reserve **one initial paid acceptance attempt globally**, not one per session/Run/button. Explicit owner confirmation binds owner authorization, Brief digest, request digest, selected Run/scenario/comparison, pseudonymization version, prompt/schema/model and max-cost envelope. Confirmation expires on any change or lock/logout. Authentication and request approval are distinct actions.

The authorization must be consumed atomically before handing the request to the network transport. Record a pending/in-progress execution and reserve its worst-case budget durably. A losing concurrent submit receives the existing execution state rather than starting a second request. Store the digest of actual submitted bytes. A Streamlit rerun must read execution state and render it; it must never perform submission because a value remains true in session state.

| Execution state | Meaning and permitted behavior |
|---|---|
| `NOT_STARTED` | No network submission; may prepare/approve, or reject locally without spending the authorization |
| `IN_PROGRESS` | Authorization consumed and budget reserved before send; disable all resubmission |
| `SUCCEEDED` | Provider completed and response passed local checks; store immutable evidence links/usage |
| `FAILED` | Definitive failure or local response rejection, with separate provider outcome/cost status; do not infer zero cost |
| `UNKNOWN` | Timeout, disconnect, process crash or ambiguous outcome after reservation/send; retain full budget reservation, block resubmission pending owner reconciliation |

Also record provider response status separately (e.g. refusal/incomplete/API error) and local validation status. A refused or schema-rejected response can still be charged. Crash after success but before ledger update is UNKNOWN, not NOT_STARTED. No automatic release of one-call allowance on error. A second paid attempt would require a **new owner decision outside this initial one-call plan**; no “retry” button silently creates it.

### 9.3 Ledger durability and idempotency

Proposed ledger fields: execution_id, request/Brief digest, authorized scope and redaction-policy hash, approval nonce/expiry, model/version, attempt count, reserved/actual/unknown cost, state timestamps, provider request/response IDs, sanitized error, response validation outcome, lock/version. No raw password/key or source paths. Unique constraint on acceptance campaign allowance plus request identity; compare-and-swap transition or transactional insert prevents concurrent sends. A lock in one Python process is not durable/distributed coordination.

A SQLite ledger on owner-controlled persistent local disk can support local offline preparation and local one-call acceptance, but is a **proposed new store**, not approved infrastructure or a created database. On Community Cloud, local SQLite/JSON files and session state are ephemeral: they cannot enforce a lifetime one-call allowance across restarts, deployments, multiple processes or sessions. Downloading a ledger afterward is an audit aid, not atomic duplicate prevention. A missing ledger must lock paid execution rather than create an empty allowance.

Owner must choose a durable coordinator/store or accept a strictly owner-operated local paid-execution step with Cloud kept preview-only. No external database/storage/service is provisioned or authorized by this report. If durable Cloud coordination is rejected, the full hosted paid feature is BLOCKED under the stated durable controls; the offline Brief remains feasible.

Official request-ID documentation describes `X-Client-Request-Id` for tracing, not a provider-side exactly-once billing promise. The pages reviewed do not establish a Responses-create idempotency guarantee for retries. Do not assume an `Idempotency-Key` header, response ID, local execution ID, or one SDK method call deduplicates billing. If release-time official documentation explicitly supports such a mechanism for this endpoint, assess its retention/scope/failure semantics before relying on it. Use the client request ID only for reconciliation/support; never automatically resubmit UNKNOWN. [Request-ID documentation](https://developers.openai.com/api/reference/overview).

## 10. Demo Password Security Design

The existing deployment has no inspected password gate or `st.secrets` integration. A separate server-side Copilot gate is feasible without changing public Planning access. It must wrap **all** Copilot operations, including Brief building, previews, downloads and paid submission—not merely hide the button. The gate is not permission to access another browser session's Run.

Propose an owner-managed password verifier in Cloud Secrets (prefer salted password hash with suitable password KDF; secrets access server-side only), separate API credential and feature-enable/budget configuration. No secrets are added now. Use constant-time digest verification where appropriate, strong owner-chosen password, redacted errors, no URL parameters or custom browser storage. Only a short-lived `copilot_authenticated` flag, server-generated nonce and expiry may persist in application session state; never retain the submitted password as a business-state value.

**Streamlit-specific caveat:** a native `st.text_input(type="password", key=...)` submits its value to Streamlit and temporarily exposes it in widget/session state. A callback can verify and immediately remove/clear the widget key and avoid copying it to another state/cache, but cannot honestly promise that the raw password never transiently exists inside framework widget state. Owner must clarify whether “do not store raw password in session state” means no persistent application storage (feasible) or literally no transient framework storage (not satisfied by a native password widget). The strict latter requirement needs a separately approved authentication boundary/integration; do not silently weaken it or implement custom insecure HTML authentication.

Proposed throttling: maximum 5 failed attempts per session per 15 minutes plus deployment-wide controls; exponential cooldown capped at 15 minutes, uniform failures, no password logging, no unbounded password input. Session-only limits are reset by reconnect/browser changes and are inadequate against distributed brute force. Process-wide counters also reset on Cloud restart. Strong restart-safe throttling shares the ledger durability decision. IP-based controls require trusted proxy context and privacy review; do not trust client-supplied headers or add IP logging by default.

Lock/logout clears authentication/approval/nonces and Copilot caches/references, not existing Planning files or the public form. Automatic inactivity expiry (proposed 15 minutes) and reauthentication before paid execution; password rotation invalidates sessions using verifier-version binding. Do not cache authenticated Briefs globally or cache successful password checks across users.

A shared password does not identify an individual owner, provide MFA/SSO, revoke a single person's access, or stop sharing. It is only a limited Demo access control; anyone possessing it can impersonate the owner at that gate. Explicit execution approval still requires the agreed owner-controlled authorization mechanism and one-call ledger. Missing secrets, unavailable throttle/ledger or configuration errors must fail closed.

## 11. Deployment Repository Compatibility Assessment

Existing protections verified in the deployed source:

- `_MAX_UPLOAD_FILE_BYTES=2*1024*1024`, `_MAX_UPLOAD_TOTAL_BYTES=5*1024*1024`, `_MAX_UPLOAD_ROWS=50_000`; CSV upload type; `.streamlit/config.toml` sets `maxUploadSize=2`, `maxMessageSize=10`.
- `_session_output_root()` uses a generated `_deployment_session_token` and `tmp/planning_upgrade_runs/<token>`. Existing run calls use that root.
- `_sequential_views` resolves `selected_path` and requires containment in current-session root. JSON settings are fixed to `examples/planning/synthetic_demo/config.json`; no arbitrary config path UI.
- `load_sequential_outputs` resolves artifact paths, requires each artifact parent equal the selected Run directory, validates hashes, identities and columns. Preserve both outer authorization and inner containment checks.
- Deployment `run_planning.py` rejects output under `data/processed`, rejects existing explicit directories and uses unique temporary legacy paths. Public entry point remains `model="Sequential workload"`; no independent-week entry.
- `tests/test_deployment_safety.py` contains six tests for unique legacy defaults, refusal of existing/default/processed outputs and CSV size/row limits. They are historical reported PASS; not rerun in this planning task.
- `.streamlit/config.toml` has no inspected auth configuration; no credential values were read. A password/API secret integration would be proposed new work.

Integration must begin in the original development project with a small presentation/read-only adapter, then port reviewed files against deployment baseline. Never copy the full original entrypoint. Do not reuse development arbitrary-path capabilities in Cloud. Brief read API should accept a validated current-session Run handle, not user/LLM paths. Re-resolve containment/hash on each preparation and immediately before send, invalidate approval if files or selection change, and prevent time-of-check/time-of-use substitutions. Source provenance may refer to disappeared uploads, but the Brief must not use recorded source paths as authorization to read arbitrary files.

Development supports historical/legacy paths and folder selection absent from Cloud. Deployment keeps older CSV UI limitations (calibration recipe placement and order-line completeness control reachability) documented in its guide. Copilot must consume a valid existing Run, not repair those paths, expand capabilities, synthesize unavailable evidence or require unapproved raw datasets.

No public Cloud Run is guaranteed to exist at restart. Return “complete planning in this browser session first” when unavailable. Password authentication never grants access to another session's workspace. A restart invalidates active approval and locks paid execution until durable ledger reconciliation.

## 12. Data Privacy and Minimization

Default initial acceptance data: the already approved `SYNTHETIC_DEMO` workflow only. USER_DATA must require separate explicit transfer consent and privacy review. A synthetic mode label is provenance, not proof arbitrary supplied strings are safe.

Outbound minimum: selected scenario and period, bounded existing summary metrics and numerator/denominator, a few selected product/plant risk records, explicitly requested investigation/comparison evidence, assumptions/limitations, and opaque provenance references. Do not send raw CSVs, source order rows by default, full manifest, original paths, filename strings supplied by users, Source_Hashes keys, raw `Configuration.files`, Column_Mapping values, product names, personal/customer names, addresses, emails, credentials, or access logs.

Alias Product/Plant/Run/Comparison identifiers per Brief where possible, keeping a private session-scoped reverse map. Preserve stable linkage across Reference/Candidate within the same Brief; no shared cross-user map. Product/plant IDs can reveal commercial relationships; include actual IDs only when the owner explicitly approves their necessity. Hashing low-entropy identifiers alone does not anonymize them. Preserve numeric evidence, semantic scope and units during redaction; do not perturb KPI values to claim privacy.

Avoid arbitrary free-text passthrough: source messages, scenario names, assumptions and labels can contain sensitive content or prompt injections. Use a whitelist of codes/controlled descriptions, bounded sanitized text, and an outbound payload review. Treat all data text as untrusted, with no model tool execution. Redaction scans are defense in depth, not certification that no sensitive content exists.

Default logs: execution state, digests, schema/model versions, pseudonymous scope, request ID, token usage, approved cost envelope and sanitized errors. Do not log request bodies or full responses to console, Git or public diagnostics. Keep approval previews and responses private with a retention/delete policy; do not store them in existing Run artifact directories. No conversation history in V1. Suggested private response retention for the owner is a downloadable copy; durable logging needs the same storage decision as the ledger.

Set `store=false` for future Responses requests, but do not equate that with zero retention. Official data controls distinguish training, abuse-monitoring logs and application state; standard API abuse-monitoring retention can apply, and Zero Data Retention requires eligibility/configuration. Owner must approve applicable processing terms before real data transfer. [OpenAI data controls](https://developers.openai.com/api/docs/guides/your-data).

## 13. Testing and Acceptance Plan — Zero LLM Calls

The following are future tests, not claims they were executed here. Use local fixtures/mocks with provider egress denied. Never run tests with a real API key. Freeze protected-file fingerprints; temporary outputs must be outside existing Runs and deleted only if created by that test.

| Component | Required cases | Measurable acceptance gate |
|---|---|---|
| Brief schema/serialization | All sections, strict keys/types, date bounds, finite numbers, null reasons, UTF-8, deterministic canonical JSON | 100% valid fixtures accepted and deliberately invalid fixtures rejected; repeat digest identical |
| Field-source mapping | Every allowed leaf, missing columns, native keys, scenario-independent sources, zero receipts | Every emitted business scalar has resolvable verified source refs; no unmapped scalar |
| Identity/auth context | mixed Run IDs, nonexistent scenario, stale selection, mismatched Comparison_ID, cross-session paths, symlinks/path traversal | All adversarial cases rejected before file access or provider construction |
| Publication/provenance | hash/row mismatch, changed manifest, unpublished Run, duplicate keys, repeated Check_ID | Block invalid input; precise reasons; check occurrences traceable without fake business IDs |
| KPI semantics | zero denominators, horizon vs weekly cohort, opening backlog, mixed policies, terminal stocks, workload/quantity units, overlapping grains | Byte/numeric equality to existing outputs; no new KPI calculation; no double-counted pool or stock |
| Optional data | no comparison, empty cohort, absent investigation, unavailable originals, unsupported independent-week workflow | Explicit unavailable/null handling; never zero-fill or fetch unrelated data |
| Preview/payload | Markdown tables/escaping, malicious strings, large arrays, hidden fields, redacted IDs | Preview matches exact approved data; no secrets/paths/PII test markers; byte/token caps enforced |
| Response schema | local fixtures with invented refs/numbers, >3 recommendations, invalid severity, false causality, unsupported quantified impact, refusal/incomplete | Reject every invalid fixture; renderer shows direct facts vs inference; no HTML execution |
| Password/auth | absent secrets, wrong/correct verifier, logout/expiry/rotation, attempted direct builder/preview/download/submit | No Brief building or provider access before valid auth; no retained raw application password; resolve widget caveat before PASS |
| Throttling | sixth failure, new session, concurrent guesses, restart | Required global limits persist or feature fails closed; no false distributed-protection claim |
| API authorization | page load, select Run, rerun, preview, expired/mutated approval, missing key/budget, disabled feature | Mock provider call count 0 except explicit fully approved submit; one valid initial submission calls mock exactly once |
| Duplicate prevention | double click, concurrent sessions/processes, crash before/after send, unknown timeout, replay, ledger loss | One atomic allowance claim; UNKNOWN never resent; missing ledger locks; spending reservation not released ambiguously |
| Error handling | 401/403/429/5xx, connect/read timeout, provider refusal, post-response validation failure | No automatic retry/fallback/repair call; records outcome/cost uncertainty and IDs safely |
| Deployment regression | existing six safety cases plus session containment/config restriction/secret leak checks | Original protections unchanged and pass; no independent-week entry or expanded file access |
| Existing Planning/UI | focused CSV, sequential, risk, comparison, bilingual/Guide/pending-form tests | Relevant existing tests pass; all outputs/identities/contracts unchanged; no AI trigger during normal Planning |
| Integrity | source/data/Run/evidence fingerprints and staged-file scope | No protected-file changes; no credentials/data/test outputs in deployment allowlist |

Exactly one future paid E2E acceptance after these gates: owner selects one approved synthetic Run (and optional already-valid comparison), reviews exact preview/request/model/cap, explicitly approves, system performs one synchronous submission, validates response, displays evidence links and records usage/outcome. If failure or UNKNOWN, record it and stop; the initial acceptance has consumed its attempt and cannot be made PASS by silent retry. No test prompts or connectivity checks precede it.

Browser acceptance remains a separate test gate. AppTest cannot establish layout, accessibility or actual unsubmitted browser-form buffer preservation. Existing reported tests can inform the plan, not substitute for future Copilot tests.

## 14. Risks and Unresolved Owner Decisions

| Decision / risk | Recommendation / gate |
|---|---|
| Durable Cloud execution ledger absent | Decide persistent coordinator approval or keep Cloud preview-only and perform paid acceptance locally; do not provision now |
| Absolute “no raw password in session state” | Clarify transient native-widget handling vs literal prohibition; block native-gate acceptance if literal requirement remains |
| Shared password ≠ owner identity | Confirm limited Demo threat model and independent execution authorization; no enterprise claim |
| Global brute-force controls | Same durability decision; reconnect-reset session counters are insufficient |
| Numeric recommendation severity/priority policy | Approve qualitative rubric; cite deterministic category separately; no fabricated urgency/ROI |
| Data transfer | Start synthetic-only; separately authorize real operational information and permitted identifiers/retention |
| Model, budget and account access | Confirm selected snapshot, $0.03 proposed envelope, project hard controls and billing setup before execution; no account checks now |
| Response grounding | Require strict schema plus source/numeric/semantic checks and human review; structured output alone is insufficient |
| Optional comparison/investigation | Require explicit existing valid selection; do not silently add planning or calculate alternative outcomes |
| Source file loss | Use published evidence and explicit source availability; no arbitrary path reconstruction |
| Cloud deployment status | Verify existing App and revision independently before future feature release; no Cloud assumption based on GitHub push |
| Cost ambiguity | Timeouts/crashes can be billed; UNKNOWN consumes allowance until reconciled; no exactly-once billing promise |

## 15. Recommended Implementation Work Packages

Reorder the proposed sequence so authentication and execution control precede any hosted paid integration:

1. **Owner contract decisions:** freeze the Brief field allowlist, severity policy, privacy scope and password-widget interpretation. Define acceptance campaign with zero live calls until explicitly unlocked.
2. **V1.1 — Brief Foundation (offline):** read-only current-context adapter; JSON contract, source refs, missing-value semantics, minimization, preview and offline tests. No API dependency/key. On public Cloud, even this feature must be behind the agreed Copilot gate, because the owner forbids Brief construction before authentication.
3. **V1.3a — Access and execution safety foundation (before V1.2 paid path):** server-side gate/logout/throttling plus selected durable-ledger solution, default-off enablement, approval digest and spending reservation. Mock-only provider. If Cloud durability is unresolved, finish local-only preparation and leave Cloud execution locked.
4. **V1.2 — Response contract and OpenAI adapter:** replaceable provider interface, strict schema, prompt, retries disabled, usage recording, no tools/history, local fixture/mocked integration tests. No real provider calls during implementation.
5. **Single authorized E2E acceptance:** one synthetic payload after all gates; record true success/failure/unknown. Any additional call requires a new explicit owner authorization.
6. **V1.3b — Reviewed deployment port and browser acceptance:** retain security baseline, extend allowlist minimally, owner-controlled Cloud Secrets configuration, verify real version/logs and protected/public boundaries. This report does not authorize deployment or secrets entry.

Do not delay hard cost controls until after a working paid prototype. Do not add agents, multi-turn chat, automatic scenario generation or a database as a routine prerequisite without the separate owner decision.

## 16. Explicit Out-of-Scope Items and Inspection Record

No Brief builder, schema implementation, password gate, provider adapter, prompts in source code, key/secret configuration, dependency installation, database, billing changes, API call, connectivity test, test execution, planning Run generation, commit, push or deployment was performed. Official documentation browsing is not an LLM inference API call and sent no repository payloads to a model endpoint.

Inspected files (original unless explicitly noted):

- `src/run_planning.py`, `src/kpi_engine.py`, `src/planning_risk.py`, `src/scenario_comparison.py`, `src/comparison_io.py`, `src/csv_planning_inputs.py`, `src/sequential_planner.py`, `src/sequential_validator.py` (targeted source reads).
- `src/inventory_engine.py` (read for byte comparison; transition behavior also traced through planner/validator).
- `dashboard/scenario_planning_app.py` in **both** repositories; deployment security/read paths examined in detail.
- `dashboard/display_metadata.py`; deployment `requirements.txt`, `.streamlit/config.toml`, `tests/test_deployment_safety.py`.
- `tests/test_planning_risk.py` (fixture/test interfaces); test filenames discovered for `test_sequential_pipeline_upgrade.py`, `test_csv_planning_inputs.py`, `test_phase1_risks.py`, `test_comparison_acceptance.py`, `test_comparison_dashboard.py`, `test_scenario_comparison.py`, `test_sequential_upgrade.py` (discovery only, not all executed/read).
- `examples/planning/synthetic_demo/config.json` (selected settings; no raw user dataset copied).
- `tmp/planning_source_runs/sequential_20261117T130829_37d2418290d1/run_manifest.json`, plus its `eligibility_ledger.csv`, `weekly_demand.csv`, `demand_coverage.csv`, `initial_state.csv`, `external_receipts.csv`, `workload_factors.csv`, `capacity_baseline.csv`, `scenario_snapshot.csv`, `capacity_pools.csv`, `allocation_result.csv`, `performance_result.csv`, `validation_result.csv` (headers only; no evidence modified).
- Original and deployment `.git` state/refs/remotes via read-only Git inspection. No credential files/secrets values inspected.
- `/root/.codex/skills/.system/openai-docs/SKILL.md` for official-documentation workflow.

Remote baseline checks were read-only `git ls-remote`, run through the existing network approval mechanism. No cloud App or API account was contacted for inference/authentication tests. Repository commands read current dirty working files, not just HEAD; the original dirty state remains significant and separate from the clean deployment revision.

**Only new project file:** `docs/ai_copilot/AI_COPILOT_V1_FEASIBILITY_AND_TECHNICAL_PLAN.md` (this report). Existing source, tests, configuration, datasets, Runs, evidence and deployment files were not modified. Existing tracked/untracked user work was preserved. All planning-only constraints remain in force.

Official documentation consulted, checked 2026-11-20 (no provider account capability inferred):

- [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs)
- [GPT-5.4 mini](https://developers.openai.com/api/docs/models/gpt-5.4-mini), [GPT-5 mini](https://developers.openai.com/api/docs/models/gpt-5-mini), [GPT-6.1 Terra](https://developers.openai.com/api/docs/models/gpt-6.1-terra), [pricing](https://developers.openai.com/api/docs/pricing)
- [Python SDK](https://developers.openai.com/api/reference/python), [SDK overview](https://developers.openai.com/api/docs/libraries)
- [Request IDs / API overview](https://developers.openai.com/api/reference/overview)
- [Spend limits](https://developers.openai.com/api/docs/guides/spend-limits)
- [Data controls](https://developers.openai.com/api/docs/guides/your-data)

## 17. Final Feasibility Verdict

**Offline AI Analysis Brief: FEASIBLE WITH A BOUNDED, VERIFIED FIELD ALLOWLIST.** Current supported cross-week outputs provide the essential facts, units, lineage and deterministic risk/comparison interpretations. The builder must organize existing data and reuse existing definitions, not create new KPIs or causal conclusions.

**OpenAI advisory response: CONDITIONALLY FEASIBLE.** Evidence-constrained structured output, separate semantic validation, owner approval of exact bytes, no automatic retries and one initial invocation are technically reasonable. This assessment has not measured model quality or verified account access; no inference API was called and no API credits/cost were incurred by this task.

**Durable one-call execution in the current ephemeral Cloud environment: BLOCKED UNTIL THE OWNER SELECTS A DURABLE AUTHORIZATION/LEDGER APPROACH.** Local/session flags alone cannot satisfy restart-safe duplicate prevention or absolute billing guarantees. Password/throttling semantics and account spending settings must also be approved before the feature is enabled.

Recommended next step: authorize **V1.1 offline Brief Foundation only**, using existing synthetic published outputs, source mapping and preview validation; resolve the listed control/privacy decisions before any paid or Cloud execution work. No implementation is authorized or started by this report.
