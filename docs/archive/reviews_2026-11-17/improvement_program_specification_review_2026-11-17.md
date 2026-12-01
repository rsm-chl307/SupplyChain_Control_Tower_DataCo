# Improvement Program Specification Review

Project: SupplyChain_Control_Tower_DataCo  
Program: Business Logic Enhancement Route B  
Specification version: 1.0  
Date: 2026-11-17  
Execution: specification finalization, repository reassessment and implementation planning only.

## 1 Executive Summary

The permanent [Route B specification](../../improvement_program/README.md) retains owner decisions D01–D11, 34 stable business rules, versioned target data contracts, six repository-aligned WP specifications and a controlled Stage 0–6 roadmap. No development WP was implemented or authorized.

The package is ready for owner review, not a claim that all business rules are frozen: P01–P23 remain explicitly unresolved where values/policies are unspecified. Documentation is complete enough to authorize a bounded validation foundation while keeping dependent demand, workload, sequential and KPI behavior gated.

## 2 Repository Reassessment

Fresh inspection covered AGENTS.md, the actual lowercase readme.md, ai_agent_implementation_spec.md, docs definitions and stage/developer records, all ten src modules, six tests, notebook source, CSV headers and scenario output schemas, Streamlit helpers and PBIX layout.

Current behavior remains legacy independent-week quantity allocation with a source-preserving sparse snapshot. No workload factors, continuous scenario stock/backlog, explicit shortage modes, external receipt event feed, run manifest or four-scenario combined treatment exists in the inspected modules.

Actual PBIX pages are Executive Summary, Demand Driver, Inventory Risk, Capacity Utilization Analysis and Service Risk Analysis. Current Streamlit has three scenario tabs. They do not already implement the owner's target five-page arrangement.

Reuse: pure module boundaries, existing product/plant mapping, deterministic priority, legacy regression tests and ratio-of-sums capacity handling. Modify in future authorized stages: validation, input assembly, group workload contract, scenario generator, KPI/evaluator/manager, runner/publication and approved dashboard mapping. Add only focused missing responsibilities as proposed in the dependency map. Empty notebook and historical/disconnected artifacts were not deleted.

The previous comprehensive review was used as supporting context, not assumed to be current repository truth.

## 3 Approved Decisions Incorporated

All D01–D11 are retained in the permanent [approved decisions register](../../improvement_program/01_approved_decisions.md): independent validation; dual demand; equivalent workload; sequential trajectories; explicit loss/carry modes; separate procurement/production; same-week production; expanded KPI definitions; five-page logical structure; complete pipeline/manifests; and combined stress demonstration.

No status whitelist, factor values, capacity recipe, receipt schedule, backlog sequence, risk thresholds or final shock parameters were invented. Production lead-time configuration and procurement optimization remain outside scope.

## 4 Documentation Created

Permanent source of truth: docs/improvement_program/.

- README.md
- 00_program_charter.md
- 01_approved_decisions.md
- 02_business_rules.md
- 03_target_architecture.md
- 04_data_contracts.md
- 05_work_package_specifications.md
- 06_module_dependency_map.md
- 07_implementation_roadmap.md
- 08_testing_and_acceptance.md
- 09_pending_decisions.md
- 10_change_management.md
- work_packages/WP1_validation.md
- work_packages/WP2_demand_capacity.md
- work_packages/WP3_sequential_planning.md
- work_packages/WP4_kpi_dashboard.md
- work_packages/WP5_data_pipeline.md
- work_packages/WP6_scenario_demonstration.md

The temporary report is a completion record; no business rule or approval exists only in tmp.

## 5 Actual File to WP Mapping

| WP | Existing file scope for future authorized work | Proposed additions, not created now |
|---|---|---|
| WP1 | src/allocation_validator.py; snapshot validation; allocation tests | data_contracts.py, validation_report.py, independent validation tests |
| WP2 | src/planning_snapshot.py; planning_pipeline.py source boundary; notebooks 01/02 as references | demand_preparation.py, workload_model.py, demand/capacity tests and future versioned assumptions |
| WP3 | allocation_engine.py, allocation_manager.py compatibility, scenario_generator.py, snapshot/validators and associated tests | inventory_engine.py, sequential_planner.py, inventory_validator.py, sequential tests |
| WP4 | kpi_engine.py, performance_evaluator.py, performance_manager.py, Streamlit, PBIX after P20, metric/dashboard tests | Grain-specific future run outputs, no extra engine by default |
| WP5 | run_planning.py, planning_pipeline.py, runner/pipeline/dashboard tests and loaders | run_management.py, upstream_pipeline.py, publication tests and reviewed dependency declaration |
| WP6 | scenario_generator.py, approved scenario views/tests | Demonstration tests and future isolated approved scenario configuration |

Canonical file ownership and dependency direction: [permanent module map](../../improvement_program/06_module_dependency_map.md). This table is a scope summary, not implementation permission.

## 6 Architecture and Dependency Findings

- Keep schema/report definitions as leaves. Validators must not import production engines as their expected-value source.
- Preserve legacy APIs/artifacts and add explicitly versioned Route B contracts; do not silently change old capacity units or Service_Level meaning.
- Demand facts remain sparse. A separate coverage/calendar and state ledger is necessary for sequential continuity; missing demand is never automatically zero.
- Separate unique plant-week workload pools from product allocations so capacity cannot be double-counted.
- Route B current demand, beginning backlog, stock, receipt flows, production, cohort fulfillment and closing state remain separate.
- WP1 foundation precedes model changes; complete D01 continuity checks depend on WP3.
- WP5 IDs/manifests and safe-publication contracts are defined early. Minimal infrastructure may be separately authorized before live outputs/UI; complete integration remains Stage 5.
- Five-page mapping conflicts are recorded for owner review; existing PBIX was not edited.

## 7 Pending Decision Register

The authoritative [pending register](../../improvement_program/09_pending_decisions.md) records reason, options, recommendation, affected modules, whether work can proceed and temporary-assumption safety for every entry.

Required original decisions: P01 whitelist; P02 retained historical date and calendar/as-of detail; P03 workload values/method; P04 new workload capacity; P05 plant factors; P06 receipt schedule; P07 cross-product backlog priority; P08 old/current service sequence; P09 opening inventory; P10 thresholds; P11 final stress parameters; P12 retrospective/as-of/future interpretation.

Additional ambiguities: P13 divisibility/precision; P14 net requirement and secondary sort; P15 KPI/cohort/DOI definitions; P16 sparse coverage/calendar; P17 ABC recalibration basis; P18 production target/stock build; P19 scenario transformation scope; P20 five-page placement; P21 burden counting; P22 within-week receipt availability; P23 opening/terminal cohorts.

All remain Pending. Recommendations are not defaults. P02 does not silently replace the owner-approved Order Date basis.

## 8 Implementation Roadmap

| Stage | Scope | Key exit condition | Relative complexity |
|---|---|---|---|
| 0 | Owner specification/business-rule review and freeze | Owner review/freeze recorded, distinct from implementation authorization | Medium |
| 1 | WP1 independent validation foundation | Independent frozen checks and negative tests; no false claim of complete sequential validator | Medium |
| 2 | WP2 dual demand and workload capacity | Approved mapping/factors/recipe, reconciliation and compatible units | High |
| 3 | WP3 sequential state and both modes | Inventory/obligation/workload conservation and isolated trajectories | High |
| 4 | WP4 KPI/five-page decision support | Approved formulas/mapping and backend-to-view reconciliation | High |
| 5 | WP5 full raw-to-dashboard publication | Reproducible run, complete manifest, failure-safe same-run loading | High |
| 6 | WP6 combined stress demonstration | Four correctly composed scenarios with honest trade-off evidence | Medium |

Critical path and conditional early WP5-min prerequisites are detailed in the [roadmap](../../improvement_program/07_implementation_roadmap.md). No precise person-day claims are made.

## 9 Risks and Constraints

Approval of a direction is not approval of a particular whitelist, factor, capacity target, ranking policy or KPI denominator. Legacy freezes remain active for legacy artifacts. New scope requires explicit stage authorization.

Historical stock already embeds synthetic replenishment; resetting from it or copying replenishment as actual external receipts would double-count supply. Old quantity capacity is not workload capacity. Repeated backlog balances are stocks, not new demand. Scenario demand treatment cannot rewrite historical demand provenance.

Power BI live model/refresh remains unverified by archive inspection. No dependency/environment changes were made. No write-producing pipeline/notebook/dashboard execution was run.

## 10 Tests and Inspections Performed

Actual fresh execution: 53 existing file-free backend unittest tests passed (18 allocation, 16 performance, 19 scenario). Python bytecode writing was disabled. These test existing legacy behavior, not future Route B implementation.

Fresh inspections: module definitions/import boundaries, all CSV headers, notebook calculation sources, relevant documented freezes/implementation records, PBIX page layout, working tree and pre-task file fingerprints.

The permanent testing catalog defines 31 future acceptance test IDs. They are PLANNED, not claimed implemented or passed.

Documentation and protected-file verification results:

- 18 permanent documents present; all six WP specifications contain all 15 required sections.
- 68 local links in authored permanent documents/completion report resolved; the four added historical-document pointers were also verified.
- All 34 registry rule IDs referenced by WPs resolve; all rule test references resolve to the 31 planned test IDs.
- P01–P12 and added P13–P23 all present, explicitly Pending with required decision fields.
- Material read-only agent QC corrections incorporated: cohort fulfillment bounds; zero old-backlog fulfillment in LOST_SALES; independent reconstruction of production requirement; terminal backlog origin attribution; Stage 2 opening-state schema versus populated-state gate; and stage-scoped publication/required-metric gates.
- Pre-task SHA-256 fingerprints covered 94 existing files. Exactly four existing documentation files changed; the other 90 existing files, including every source/test/data/notebook/dashboard/runtime artifact and the previous report, were byte-for-byte unchanged.
- Changes comprise 18 new permanent specifications, this completion report and four documentation-only scope pointers. No future source/test/config/assumption files proposed in the WPs were created.
- Git diff of existing tracked files contains eight inserted notice lines across the four documentation files, without rewriting historical content.
- Validation scope is the authored specification and new pointers. Historical repository documentation inconsistencies remain recorded in the charter; they were not silently rewritten.

## 11 Files Created or Modified

Created: the 18 permanent Markdown documents listed above and this temporary completion report.

Modified existing documentation only:
- readme.md: program link and legacy-scope notice.
- ai_agent_implementation_spec.md: historical baseline/Route B authorization notice.
- docs/scenario_planning/developer_notes.md: scope pointer preserving historical records.
- docs/scenario_planning/project_journal.md: specification-only planning entry, no development completion claim.

Original review tmp/comprehensive_project_review_2026-11-17.md remains unchanged. No obsolete artifact was deleted.

## 12 Confirmation of No Source Code Changes

No source, existing test, dataset, notebook, dashboard, runtime configuration, dependency or Git history change was authorized or performed. Hash verification is recorded with the final documentation checks above.

Three subagents used explicitly selected gpt-6.1-sol with medium reasoning and narrow non-overlapping read-only scopes. They returned evidence and later checked relevant specification sections; they created no competing files. Main agent performed all authorized documentation writes.

## 13 Recommended Next Step

Owner review this specification and pending decisions; record Stage 0 freeze or requested amendments. Then, if desired, separately authorize Route B Stage 1 / WP1 Validation Foundation with its exact file/test scope. Do not start WP2 or choose pending business defaults as part of WP1.

Full D01 acceptance continues with the later workload/sequential checks; no claim that the entire program can run before those stages exist.
