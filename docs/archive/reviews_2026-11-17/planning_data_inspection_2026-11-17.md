# Focused Planning Data Inspection — 2026-11-17

Scope: revised three-day planning upgrade; inspection precedes relevant implementation. This is an operational completion record, not a replacement specification.

## 1 Actual datasets and source paths

| Dataset | Rows × columns | Candidate business key | Duplicate keys |
|---|---:|---|---:|
| data/raw/DataCoSupplyChainDataset.csv | 180519 × 53 | Order Item Id | 0 |
| data/master/capacity_table.csv | 3 × 3 | Plant_ID | 0 |
| data/master/dim_plant.csv | 3 × 4 | Plant_ID | 0 |
| data/master/dim_product.csv | 118 × 4 | Product Card Id | 0 |
| data/master/inventory_policy.csv | 118 × 5 | Product Card Id | 0 |
| data/master/product_plant_mapping.csv | 118 × 4 | Plant_ID + Product Card Id | 0 |
| data/processed/weekly_plant_demand.csv | 486 × 3 | Plant_ID + Order_Date | 0 |
| data/processed/plant_product_weekly_demand.csv | 7608 × 5 | Plant_ID + Product Card Id + Order_Date | 0 |
| data/processed/capacity_utilization_weekly.csv | 486 × 7 | Plant_ID + Order_Date | 0 |
| data/processed/product_abc_classification.csv | 118 × 6 | Product Card Id | 0 |
| data/processed/product_inventory_baseline.csv | 118 × 12 | Product Card Id | 0 |
| data/processed/inventory_snapshot_weekly.csv | 7608 × 13 | Plant_ID + Product Card Id + Order_Date | 0 |
| data/processed/inventory_risk_weekly.csv | 7608 × 21 | Plant_ID + Product Card Id + Order_Date | 0 |
| data/processed/planning_snapshot.csv | 7608 × 11 | Plant_ID + Product Card Id + Order_Date | 0 |
| data/processed/scenario_snapshot.csv | 5931 × 14 | Scenario + Plant_ID + Product Card Id + Order_Date | 0 |
| data/processed/allocation_result.csv | 5931 × 21 | Scenario + Plant_ID + Product Card Id + Order_Date | 0 |
| data/processed/performance_result.csv | 171 × 23 | Aggregation_Level + Scenario + Plant_ID + Order_Date | 0 |

Raw Order Item Id is unique; repeated Order Id values are legitimate order lines (65752 distinct orders). Product/plant mapping covers all raw products. Relevant quantities have no null, negative or nonfinite values; all source dates parse. Master products/mapping/policies have 118 records; 3 plants and capacity rows.

Relevant raw fields/types: Order Item Id, Order Id, Product Card Id, Order Item Quantity are int64; Order Status and original order date are source strings; parsed date is datetime64. Weekly keys are Plant_ID (string), Product Card Id (int64), Order_Date (parsed Sunday date); demand quantities int64/float64, simulated inventory float64, capacities int64. Performance is mixed grain with deliberately null Plant_ID/date and scenario-delta cells; do not use it as primary planning input. The 17 selected CSV schemas were inspected directly; unrelated raw customer fields are not planning inputs.

## 2 Source-to-output lineage

- Raw DataCo -> notebook 01 cells 5–22: product master and synthetic department-to-plant mapping.
- Raw order quantities -> notebook 01 cell 25 and notebook 02 cells 13–17: Sunday-ending plant/product weekly demand. No status filters.
- Plant-week demand -> notebook 01 cells 29–30: rounded mean quantity / 0.75 synthetic capacity.
- Product demand -> notebook 02 cells 49–73: full-history quantity ABC, fixed policy days, mean daily demand and synthetic initial stock.
- Notebook 02 cells 76–84: consumption and four-observation replenishment -> inventory_snapshot_weekly.
- Notebook 03 cells 3–18: Ending Inventory -> Inventory On Hand -> DOI/policy risk.
- planning_snapshot.py joins processed demand/inventory/capacity/ABC/mapping, preserving sparse rows.
- scenario_generator -> independent allocation_manager/engine -> KPI/performance. None of these historical outputs contains actual procurement or production execution.

## 3 Demand status inspection and mapping recommendation

| Source status | Records | Quantity | Interpretation / decision |
|---|---:|---:|---|
| CANCELED | 3692 | 7875 | Exclude: owner-approved |
| CLOSED | 19616 | 41458 | Recommend qualify; owner confirmation requested |
| COMPLETE | 59491 | 126624 | Recommend qualify; owner confirmation requested |
| ON_HOLD | 9804 | 20845 | Ambiguous commitment/payment status; do not silently qualify |
| PAYMENT_REVIEW | 1893 | 4109 | Ambiguous commitment/payment status; do not silently qualify |
| PENDING | 20227 | 43196 | Ambiguous commitment/payment status; do not silently qualify |
| PENDING_PAYMENT | 39832 | 84736 | Ambiguous commitment/payment status; do not silently qualify |
| PROCESSING | 21902 | 46623 | Recommend qualify; owner confirmation requested |
| SUSPECTED_FRAUD | 4062 | 8613 | Exclude: owner-approved |

Gross quantity = 384,079. Canceled/fraud quantities total 16,488. Recommended explicit whitelist COMPLETE/CLOSED/PROCESSING would qualify 214,705; the other four unresolved operational/payment statuses account for 152,886. This recommendation was submitted for owner approval; no production whitelist is embedded in the calculation functions.

Quantity distribution: min 1, median 1, max 5. Raw dates: 2015-01-01 through 2018-01-31 23:38, 162 Sunday labels, 205–1284 lines per week. First and last source weeks are partial and must not imply complete weekly coverage. Keep historical Order Date.

## 4 Inventory, replenishment and double-counting

Initial Inventory is synthetic mean daily demand × coverage days × ABC buffer (A/B/C: 2/3/5). Policy safety days 21/14/7; targets 45/30/21. Target Inventory is the unbuffered mean daily demand × target days. Replenishment every fourth product observation restores stock toward target.

Verified 7,608 rows: Ending Inventory = max(Beginning Inventory − demand, 0); next Beginning Inventory = prior Ending Inventory + Replenishment Qty; zero arithmetic or continuity failures. Replenishment totals 344,529; inventory-only uncovered demand totals 8,755.

**Timing matters:** the recorded replenishment does not increase that row's Ending Inventory. It increases the next row's Beginning Inventory. It is already embedded in later openings. Replaying those openings plus replenishment as external receipts double-counts supply; resetting scenario inventory from every historical row destroys continuity.

Minimum initialization: a separate explicit initial-state input at the planning boundary. Either a clearly labeled synthetic opening (including explicit zero) or a single approved legacy boundary snapshot as synthetic initialization. Do not replay subsequent legacy stock/replenishment. Owner choice requested.

## 5 Sparse demand and coverage

Raw has 7,020 observed product-weeks. Grouped resample produces 7,608 within-product-lifespan rows, including 588 zeros with no raw order lines. All positive weekly sums reconcile to raw quantities. Across 118 × 162 potential combinations, 11,508 outside individual observed lifespans are not evidence of zero.

Minimum correction: retain sparse historical demand, use a small requested-horizon state coverage view:
- OBSERVED_DEMAND: covered week with qualified quantity > 0.
- OBSERVED_ZERO: explicitly covered zero; resampled zero requires a caller-declared complete extract assumption.
- UNKNOWN: absent/unestablished coverage, including incomplete edge weeks.
- OUT_OF_SCOPE: supplied period outside the selected planning horizon; not simulated.

First/last raw appearances are not proven launch/discontinuation dates. No unknown week is filled with zero. A real-data demonstration may use an explicitly declared cohort covering its full horizon; excluded cohort demand must be reported, not silently dropped.

## 6 Capacity and production compatibility

Current capacities 1,165/1,083/913 represent synthetic pooled item quantities, not hours. They cannot be relabeled as equivalent workload. Historical capacity repeats across product rows in snapshots; it must be counted once per plant-week.

No actual production standards or production transactions were found. Minimum factor input: Product Card Id, Workload_Factor (>0), Factor_Version, Workload_Unit, Provenance_Type. Product-only factors; no plant-specific time studies.

Re-establish capacity from an explicit qualified-workload calibration window and caller-provided target utilization, or accept explicit workload pools. No 0.75 target or legacy capacity is embedded as a new default. Synthetic factors/capacity must retain provenance.

## 7 Procurement availability

No purchase-order, supplier-receipt or production-execution event data found. Raw shipment dates describe customer shipments, not procurement. DescriptionDataCoSupplyChain.csv descriptions and docs/05_Inventory_Assumptions.md confirm the distinction.

Minimum explicit receipts input: Receipt_ID, Plant_ID, Product Card Id, Order_Date (week supply is declared usable), External_Receipts_Qty, Provenance_Type/assumption version. An explicitly empty schedule is allowed; a missing schedule is not implicitly zero. Synthetic schedules are assumptions, never reconstructed historical facts. Internal production is a separate same-week flow consuming workload.

## 8 Readiness and minimum corrections

| Feature / element | Classification | Correction | Grain | Effort / delivery blocker |
|---|---|---|---|---|
| Raw orders, item IDs, status and Order Date | EXISTING | A reuse selected immutable fields | Order line | Low; no |
| Plant assignment | SYNTHETIC, existing | A reuse mapping; validate dimensions | Product/plant | Low; no, label synthetic network |
| Qualified/excluded quantities | DERIVED | B explicit configurable approved status mapping | Line + product-week | Low; whitelist approval blocks real demand |
| Weekly zero/unknown coverage | DERIVED | B explicit complete-extract rule and horizon coverage | Product-week | Medium; unknown weeks block affected trajectory |
| Actual opening inventory | UNAVAILABLE | C explicit synthetic/boundary initial state | Plant-product at horizon start | Low; policy choice blocks real run |
| Historical simulated stock | SYNTHETIC | A reference only; optionally approved one-boundary initialization | Product-week | Low; never reset new state |
| Production workload factors | SYNTHETIC | C minimal versioned product factor table | Product | Low; caller must supply factors |
| Workload capacity | DERIVED + SYNTHETIC | B/C explicit qualified-workload calibration or supplied pools | Plant-week | Medium; no automatic old-unit compatibility |
| External procurement facts | UNAVAILABLE | C explicit labeled receipt schedule or explicitly empty input | Receipt event | Low; no procurement optimization |
| Actual production facts | UNAVAILABLE | B simulate allocated internal production | Scenario/product-week | Medium; quantities are decisions, not actuals |
| Beginning backlog | UNAVAILABLE | C explicit opening obligation input, including declared zero | Plant-product | Low; no inferred backlog from old shortfall |
| Sequential stock/backlog/losses | DERIVED | B chronological conservation and explicit policy | Scenario/product-week | High; core tested vertical slice |
| Four scenario treatments | DERIVED | B explicit parameters; historical streams immutable | Scenario | Medium; no embedded shock values |
| Production coverage / customer fulfillment | DERIVED | B separate numerators, cohorts and ending stocks | Scenario/week/plant | Medium; label formulas and zero denominators |
| Actual service probability / causal root cause | UNAVAILABLE | D defer; report rule-based exposure only | N/A | Not a three-day objective |

## 9 Critical issues and owner decisions

No invalid raw quantity/date/item duplicates were found. Critical readiness gaps are business semantics rather than arithmetic corruption: ambiguous status eligibility, scenario opening supply, and cross-product backlog ordering. Three focused questions were submitted. Product factors, calibration and scenario parameters are explicit configuration, not hidden inferred facts. The new kernel can be tested with labeled synthetic fixtures while these choices remain open.

## 10 Implementation and validation record

Implemented as a reduced vertical slice, not the original six-WP roadmap:

- Dual demand: source-preserving eligibility ledger, explicit per-status bool mapping, gross/qualified/excluded reconciliation.
- Coverage: separate requested state calendar; no missing-demand zero fill; partial source weeks blocked.
- Workload: positive versioned product factors; explicit workload pool or caller-parameterized qualified-workload calibration.
- Sequential state: same-week production, separately declared usable receipts, carry stock, explicit loss/carry modes, old backlog before current within each product, independent scenario initialization.
- Validation: stronger legacy canonical/source/greedy checks; independent new requirement, allocation, receipt, stock/backlog/cohort and capacity reconstruction.
- KPI: production coverage separate from demand fulfillment; terminal stock/backlog rather than summed balances; horizon fulfillment credits later service of horizon-origin backlog and excludes opening-origin obligations.
- Integration: explicit JSON runner mode, isolated new runs, source/artifact hashes, failure-safe publication and same-run dashboard loading.
- Presentation: existing Streamlit scenario views consume the new metrics. No PBIX restructuring.

### Files inspected

The 17 datasets above; relevant calculation cells in notebooks 01, 02 and 03; raw description fields for customer shipment versus procurement; existing planning snapshot, scenario/allocation/validation/KPI/runner interfaces; existing tests; Streamlit mappings; relevant inventory assumptions and pending decisions. One read-only medium-configured subagent checked procurement and coverage. GPT-5.6 was not available. All implementation/integration/final testing stayed with the main agent.

### Files changed

Source: src/allocation_engine.py, src/allocation_validator.py, src/scenario_generator.py, src/kpi_engine.py, src/run_planning.py, dashboard/scenario_planning_app.py.

Permanent documentation updated only for actual scope/contracts/behavior: readme.md; ai_agent_implementation_spec.md; docs/scenario_planning/developer_notes.md and project_journal.md; existing improvement_program README, data contracts, pending register and change-management record. No new permanent hierarchy.

### Files created

Source: src/planning_inputs.py, src/demand_preparation.py, src/workload_model.py, src/inventory_engine.py, src/sequential_planner.py, src/sequential_validator.py.

Tests: tests/test_planning_inputs_upgrade.py, test_independent_validation_upgrade.py, test_inventory_transition.py, test_sequential_upgrade.py, test_sequential_pipeline_upgrade.py.

Outputs: this inspection report; clearly labeled synthetic fixture under tmp/planning_upgrade_demo_2026-11-17; unique demonstration run below.

### Tests and results

- Full unittest discovery: **127 tests passed**, including 78 pre-existing tests and 49 new tests.
- New tests: inputs/workload 15; independent legacy corruption 7; product transition 6; sequential engine 13; isolated pipeline/publication 8.
- Covers normal/constrained/zero capacity/zero demand/inventory-covered cases, numeric invalids, source duplicates, status ambiguity, factor conversion, explicit pack rounding including decimal float boundaries, old/current backlog attribution, late receipts, unknown coverage, scenario isolation, terminal-stock aggregation, source immutability, reproducibility, failure injection and corrupted/unpublished output rejection.
- CLI executed successfully from the persisted synthetic inputs; dashboard loader verified publication/hash/run consistency.
- All 28 Python files under src/tests/dashboard parsed successfully.
- git diff --check passed.
- SHA-256 checks: **31 existing CSVs unchanged**; changed original data files: 0.
- No dependency installation, Git commit/branch/history operation or modification of existing datasets.
- Nonblocking warnings remain for intentional invalid-date testing and pre-existing sparse-data/fractional-capacity dtype behavior. No runtime Power BI refresh or interactive browser validation is claimed.

### Actual generated demonstration

Run manifest: [tmp/planning_upgrade_runs/sequential_20261117T115735_a04ac547d8de/run_manifest.json](../../../tmp/planning_upgrade_runs/sequential_20261117T115735_a04ac547d8de/run_manifest.json)

Status: PUBLISHED. The run contains 12 hashed CSV artifacts and the manifest: 24 product-week state rows, 12 plant-week capacity pools, 32 KPI rows. All inputs are synthetic fixture data, not DataCo history.

| Scenario | Production coverage | Horizon demand fulfillment | Ending backlog | Lost sales |
|---|---:|---:|---:|---:|
| Baseline | 23.08% | 53.85% | 6.00 | 0.00 |
| Capacity_Disruption | 17.65% | 44.62% | 7.20 | 0.00 |
| Combined_Stress | 15.64% | 40.56% | 8.50 | 0.00 |
| Demand_Surge | 20.34% | 48.95% | 7.30 | 0.00 |

The persisted demonstration uses CARRY_FORWARD. LOST_SALES and nonempty/later receipt behavior are separately tested. Parameter values are fixture assumptions, not adopted business defaults.

Reproduce from repository root:

    python -B -m src.run_planning --data-root tmp/planning_upgrade_demo_2026-11-17/data --sequential-config tmp/planning_upgrade_demo_2026-11-17/data/inputs/config.json --output-dir tmp/planning_upgrade_runs

### Remaining decisions and deferred work

The code path is executable, but a qualified real-DataCo demonstration is **not published**: its actual whitelist and opening-state choice still need owner confirmation. Hold/payment/pending statuses are not silently admitted. Factors, capacity recipe/window/target, scope, quantity step and receipts must be explicit configuration/input versions; this fixture does not establish actual manufacturing or procurement facts.

The implemented explicit allocation policy preserves frozen product priority and uses uncovered obligation units as the secondary key, with old backlog served before current demand within each product. A global cross-product backlog-first override is unsupported and would require an approved policy change. No default is silently selected by the new API.

Deferred: broad original Route B work, automatic procurement, future forecasting, configurable production lead times, plant-specific factors, new safety-stock/DOI and Alert Burden models, age-sensitive cross-product allocation, and PBIX five-page consolidation. Live Streamlit chart interactions and Power BI model refresh were not exercised.

The next useful action is to confirm the real-source whitelist and initial-state basis, supply explicit workload/capacity assumptions, and run the same tested pipeline against a fully covered declared DataCo cohort. No new specification hierarchy or wholesale redesign is required.


