# Planning Context Schema Design — planning-context-1.0

## Source and lineage

`build_context(ValidatedBrief, role, now)` in `src/ai_copilot/decision_prep.py` accepts only an issued, revalidated Brief. The Brief is produced by `load_context` → `build_draft` → `validate_draft` from a published synthetic Planning Run. The builder copies existing values and source references; it performs no Planning KPI calculation. Its `context_id` derives deterministically from the Brief digest. `source_manifest` contains only references used by the selected role; the underlying Brief validation retains artifact hash lineage and private source locators. The snapshot is limited to 32 KiB.

## Versioned fields

| Context field | Source contract | Rule |
|---|---|---|
| `context_schema_version` | New contract | Fixed `planning-context-1.0`. |
| `context_id`, `brief_digest` | `ValidatedBrief.content_digest` | Bind snapshot to validated Brief. |
| `planning_run_id`, `scenario_id`, `comparison_id` | Brief `run_context` | Comparison is Planner-only and may be null. |
| `generated_at`, `source_finished_at` | UTC clock; Brief `Finished_At` | Freshness checked; generated time is not source time. |
| `planning_period`, `quantity_unit`, `data_status` | Brief `data_scope` | Published horizon, unit and `SYNTHETIC_DEMO`. |
| `source_data_version` | Brief `definition_version` | Definition lineage; not a fabricated dataset version. |
| `sections` | Brief named sections | Selected records retain `kind`, `values`, `value_states`, `source_ref`, availability, row counts and truncation status. |
| `source_manifest` | Brief source manifest | Evidence refs are hash bound by the validator. |
| `data_limitations` | Role policy | Buyer missing data dependencies are explicit. |

## Existing section mapping

- Demand: `planning_summary.summary` (`Scenario_Qualified_Demand`, production quantities), `scenario_config` demand multiplier. No forecast model or external forecast period.
- Inventory: `inventory_analysis.inventory` and `terminal`; beginning/ending inventory and backlog, receipts. Missing values retain null reasons.
- Capacity: `capacity_analysis.capacity` and `pool`; utilization, workload capacity/allocation/shortage, plant-week bottlenecks.
- Service: `service_analysis.service`; demand fulfillment rate and basis, fulfilled quantities, lost sales.
- Priority and risk: `risk_analysis.risk` exposes `Planning_Priority`, `Risk_Category`, backlog/unmet workload; `risk_analysis.driver` exposes product/plant-week evidence. `ABC_Class` exists upstream but is not exported by the validated Brief and is therefore unavailable here.
- Investigation: `root_cause_evidence` is conditional on explicit WP1 selection. Driver values are observations; causal claims remain hypotheses.
- Scenarios: `scenario_comparison` is conditional on a verified WP2 comparison, with comparability status and reference/candidate metrics. Without a comparison, no best-scenario conclusion is supported.

## Profiles and validation

Planner receives all validated sections. Buyer receives inventory, service, priority/risk, root-cause and basic summary sections, but not scenario comparison. Buyer can rank **product/inventory risk** based on evidence; material-specific procurement claims are blocked by absent BOM/material, supplier, PO, MOQ, price and lead-time contracts. Neither profile can create orders or execute Planning.

The builder rejects missing/unissued or stale Run, invalid Run identity, future timestamps, inconsistent section Run/Scenario, unresolved evidence refs, missing null reasons, inconsistent quantity unit, empty or overbound Context and unsupported role. Existing Brief validation rejects unsupported fields, conflicting values, unsafe text and altered source hashes. Prompt creation re-derives the context from the issued Brief to detect edits. The response contract is closed and verifies Context/Run/Scenario IDs and evidence refs. Narrative correctness still requires human review; schema validity alone is not factual acceptance.
