# Supply Chain Control Tower Comprehensive Project Review

Review date: 2026-11-17  
Repository: SupplyChain_Control_Tower_DataCo  
Scope: Independent technical and supply chain business assessment.

The investigation was read only. Following the owner's subsequent instruction, this report is the only project file created, under the newly created project-root tmp directory. No source code, existing documentation, configuration, datasets, dependencies, branches, or Git history were changed.

Evidence references below are repository-relative. Notebook cell numbers are zero-based JSON cell indices, allowing the referenced calculation to be located without executing a notebook.

## 1. Executive Summary

The project is a credible portfolio foundation with a clear deterministic allocation architecture, traceable historical demand, and implemented scenario generation, allocation, KPI evaluation, and dashboard presentation code. The modular backend is substantially better structured than the original notebook pipeline.

The strongest verified result is numerical consistency: historical product-week demand can be reconstructed from raw transactions; the canonical planning snapshot can be rebuilt in memory; and the stored scenario, allocation, and performance results agree with fresh in-memory calculations. The 53 existing file-free backend tests executed during this review all passed.

Passing those checks does not establish operational planning validity. The largest weakness is the combination of independently simulated weekly opening inventory and independent weekly allocation. The simulation replenishes inventory outside the constrained production model, and scenarios reuse that baseline inventory without propagating the scenario's consumption or production to subsequent weeks. Consequently, the current example demonstrates isolated weekly production coverage rather than a physically balanced multiweek manufacturing plan.

For the 2017 example:

| Scenario | Demand | Net production requirement | Allocated | Backlog | Capacity utilization |
|---|---:|---:|---:|---:|---:|
| Baseline | 108,395 | 1,632 | 1,632 | 0 | 1.0067% |
| Capacity disruption P1 20% | 108,395 | 1,632 | 1,632 | 0 | 1.0897% |
| Demand surge 10% | 119,234.5 | 2,008.6 | 2,008.6 | 0 | 1.2390% |

All 171 stored performance rows are Healthy. These results are reproducible under the approved rules, but they provide little evidence of realistic scarcity, priority trade-offs, or resilience to a sustained disruption.

Other material findings:

- The allocation validator can accept false net demand, duplicate business rows with different planning keys, and priority-violating allocation results.
- Manufacturing capacity treats unlike product quantities as interchangeable units, without processing-time or resource-load factors.
- Historical demand includes canceled and suspected-fraud transactions. Whether these belong in the intended demand definition remains a business decision.
- The upstream pipeline cannot be reproduced from a clean environment through a single supported workflow: many notebook export cells are disabled, and dependency declarations are absent.
- Streamlit presentation code exists, but its import fails in the inspected environment because Plotly is not installed.
- Power BI layout definitions contain SUM aggregations for demand growth and utilization in some visuals, despite README guidance to average ratios.
- Service-risk classifications are deterministic exposure indicators, not observed delivery performance, calibrated probabilities, or demonstrated causal root causes.

No Critical severity finding is assigned: the inspected stored backend outputs reconcile with their implemented formulas. Several High severity defects and limitations must be resolved before presenting this as operational manufacturing planning.

The recommended direction is targeted correction and clearer business contracts. Preserve the existing engine boundaries and deterministic allocation rules unless the owner explicitly approves a business-model change. A wholesale software rewrite is unnecessary.

## 2. Current System Architecture

### 2.1 Implemented dependency map

    DataCo raw transactions
        |
        +--> notebooks/01_data_modeling.ipynb
        |       +--> Product master
        |       +--> Virtual plant master
        |       +--> Product-to-plant mapping
        |       +--> Plant-week demand
        |       +--> Demand-derived capacity assumptions
        |
        +--> notebooks/02_risk_metrics.ipynb
                +--> Capacity utilization and capacity status
                +--> Plant-product-week demand
                +--> Top demand drivers and demand growth
                +--> Historical quantity-based ABC
                +--> Inventory policy and initial inventory
                +--> Periodic-review inventory simulation
                         |
                         +--> notebooks/03_inventory_risk.ipynb
                                  +--> Inventory risk
                                           |
    Capacity risk -------------------------+
                                           |
                         notebooks/04_service_risk.ipynb
                                  +--> Combined service-risk indicators
                                           |
                         notebooks/05_dashboard_dataset.ipynb
                                  +--> Executive/dashboard summaries
                                           |
                         dashboard/supply_chain_control_tower.pbix

    Existing processed demand, capacity, inventory, ABC and mapping
        |
        +--> src/planning_snapshot.py
        |       Canonical sparse Plant x Product x Week snapshot
        |
        +--> src/planning_pipeline.py
        |       Load sources, validate, select horizon, persist snapshot
        |
        +--> src/scenario_generator.py
        |       Baseline / Demand Surge / Capacity Disruption
        |
        +--> src/allocation_manager.py
        |       Group by Scenario x Plant x Week
        |           |
        |           +--> src/allocation_engine.py
        |           +--> src/allocation_validator.py
        |
        +--> src/kpi_engine.py
        +--> src/performance_evaluator.py
        +--> src/performance_manager.py
                |
                +--> Scenario / Scenario x Plant / Scenario x Week KPIs

    src/run_planning.py orchestrates the planning sequence and CSV outputs.
    dashboard/scenario_planning_app.py invokes the runner and presents outputs.

### 2.2 Entry points

- Historical preparation: individual notebooks, with mixed active and disabled export cells.
- Backend workflow: src/run_planning.py, exposing run_planning(...) and an argparse main().
- Snapshot-only pipeline: src/planning_pipeline.py, exposing run_planning_pipeline(...).
- Scenario UI: dashboard/scenario_planning_app.py, exposing main() behind a module execution guard.
- Monitoring dashboard: dashboard/supply_chain_control_tower.pbix.
- Tests: six unittest modules under tests/.

### 2.3 Architectural strengths

Core scenario, allocation and KPI functions operate in memory. CSV reads and writes are concentrated in orchestration modules. Scenario generation does not duplicate allocation logic, and presentation code delegates numerical planning to the backend.

The allocation manager uses the correct approved shared capacity grain. The KPI engine deduplicates repeated product-row capacity at Scenario x Plant x Week before aggregation. This avoids a major and common overstatement of available capacity.

Snapshot joins use explicit one-to-one and many-to-one merge validation in src/planning_snapshot.py:242–260.

### 2.4 Architectural gaps

The reproducible planning runner begins with processed historical artifacts; it does not regenerate the upstream control tower from raw data. Monitoring inventory replenishment and scenario production allocation are separate supply mechanisms without a shared material-balance model.

Monitoring and planning also use different utilization meanings: demand divided by capacity versus allocated production divided by capacity. Both can be useful, but their labels and scope must remain explicit.

Configuration is distributed across notebook constants, module constants, runner defaults, and UI controls. No dependency manifest, run manifest, versioned assumption registry, or CI configuration was found in the inspected repository.

## 3. Repository and Module Status

Implementation status below reflects inspected code and references, not filenames or historical completion claims.

| Component | Status | Evidence and qualification |
|---|---|---|
| Raw ingestion | Implemented notebook; environment dependent | notebooks/read_data.ipynb cell 1 downloads via kagglehub and copies files; not executed during this review |
| Product and virtual plant masters | Implemented and populated | notebooks/01_data_modeling.ipynb cells 5–22; 118 products and 3 plants in CSVs |
| Product-to-plant mapping | Implemented | One mapping per product; all 118 raw products mapped |
| Historical demand aggregation | Implemented and verified | notebooks/01_data_modeling.ipynb cell 25 and 02_risk_metrics.ipynb cell 16; raw-to-product-week reconstruction agrees |
| Capacity assumptions and risk | Implemented | Demand-derived capacity, utilization and threshold status in notebooks 01 and 02 |
| Demand drivers and growth | Implemented with analytical limits | notebooks/02_risk_metrics.ipynb cells 22–44 |
| Statistical demand-risk alerts | Missing as executable functionality located in review | Rolling CV and 8-week surge/spike rules are described in docs/02_Risk_Dictionary.md; no corresponding calculation was found in inspected pipeline code |
| ABC and inventory policy | Implemented | notebooks/02_risk_metrics.ipynb cells 49–73 |
| Inventory simulation | Implemented; simplified supply model | notebooks/02_risk_metrics.ipynb cells 76–84 |
| Inventory risk | Implemented | notebooks/03_inventory_risk.ipynb |
| Observed service performance | Not implemented in inspected analytics pipeline | OTD and delay metrics are documented in the risk dictionary, but the service notebook uses inventory/capacity classifications |
| Combined service risk | Implemented | notebooks/04_service_risk.ipynb |
| Root cause support | Partially implemented | Rule-based driver labels and demand summaries exist; no causal validation |
| Monitoring dashboard datasets | Implemented artifacts; incomplete clean regeneration path | notebooks/05_dashboard_dataset.ipynb; dashboard_capacity_summary export references a variable not defined in the notebook |
| Power BI monitoring dashboard | Implemented layout | Five report pages and visual definitions verified inside the PBIX archive; live refresh and model semantics not fully verifiable here |
| Planning snapshot | Implemented and verified | src/planning_snapshot.py; rebuilt snapshot equals stored canonical data after ordering |
| Horizon pipeline | Implemented | src/planning_pipeline.py |
| Scenario generator | Implemented and tested | src/scenario_generator.py; Baseline, demand surge, targeted capacity disruption |
| Allocation engine/manager | Implemented and tested | src/allocation_engine.py and allocation_manager.py |
| Allocation validation | Partially effective | Normal arithmetic checks exist; adversarial probes expose contract gaps |
| KPI/performance layer | Implemented and tested | kpi_engine.py, performance_evaluator.py, performance_manager.py |
| End-to-end planning runner | Implemented; execution not performed because it writes files | src/run_planning.py; sequence inspected and pure components exercised directly |
| Streamlit presentation | Implemented code; currently blocked at import | Missing Plotly in inspected environment |
| Action recommendation engine | Not implemented as a separate operational layer | UI provides deterministic observations; Stage 6 recommendations remain deferred in specification |
| AI extension | Intentionally deferred | No AI core planning logic found; consistent with approved scope |
| Optimization, alternate routing, BOM/material constraints | Intentionally absent | Not part of the approved MVP |
| Automated tests | Six modules present | Three file-free modules executed; write-producing tests inspected but skipped |
| notebooks/03_control_tower_dashboard.ipynb | Empty placeholder | Zero bytes; not a valid executable notebook |

Overlapping or disconnected components:

- Product schema columns are repeated in planning_snapshot.py and scenario_generator.py. This is a maintainability opportunity, not justification for immediate refactoring.
- Root-level and scenario_runs outputs duplicate example artifacts and can diverge without provenance checks.
- The UI loads scenario_snapshot.csv but primarily uses performance and allocation tables; assumptions are not meaningfully displayed from the loaded scenario dataset.
- PBIX layout queries reference source fact tables directly. Dashboard summary CSVs are not all visibly consumed by report visuals; complete model usage cannot be established from layout metadata alone.
- check_data.ipynb is exploratory inspection, not an automated validation suite.

## 4. Detailed Technical Review

### 4.1 Separation of concerns and maintainability

The backend boundaries are appropriate for the current size. Preserve the generator/engine/manager/validator/KPI/evaluator separation.

The older notebook module 02 has several responsibilities: capacity risk, demand analytics, ABC, inventory policy and state simulation. This makes upstream reruns and isolated validation harder. Extracting a reproducible orchestration path would be valuable after contracts are agreed; a broad refactor is not required to fix current correctness gaps.

### 4.2 Error handling and silent failures

Useful checks include required files, exact scenario schema, duplicate planning keys, negative values, valid dates, consistent group capacity and baseline comparison availability.

Important gaps were confirmed with in-memory probes:

1. A valid single-row input with demand 10, opening inventory 0 and capacity 20 was allocated normally. Its result was then altered to Net_Demand = 0, Allocated_Qty = 0, Backlog = 0 and Remaining_Capacity = 20. validate_allocation_results accepted it, even when supplied the original scenario input. evaluate_allocation consequently reported Service_Level = 1 and Healthy.
2. Two rows with the same Scenario, Plant_ID, Product Card Id and Order_Date but different Planning_Key values passed input validation and both received allocation.
3. A result assigning scarce capacity to the lower-priority product, with internally consistent backlog and running capacity, passed result validation.
4. Scenario_Demand = positive infinity passed scenario input validation and produced infinite net demand and backlog.

These are confirmed validator defects. They do not prove that current stored outputs are incorrect; the normal engine calculations reproduced those outputs.

Sources: src/allocation_validator.py:26–93; src/allocation_engine.py:20–45; src/scenario_generator.py:78–102.

The validators often convert columns with pd.to_numeric only for checking, then operate on the original frame. Numeric-looking strings can therefore pass validation while later arithmetic still operates on strings. Type normalization or explicit rejection should be consistent.

### 4.3 Reproducibility and dependency management

No requirements.txt, pyproject.toml, environment lockfile, or equivalent dependency declaration was found.

Inspected installed versions:

| Dependency | Inspected environment |
|---|---|
| Python | 3.10 |
| pandas | 2.3.3 |
| NumPy | 2.2.6 |
| Streamlit | 1.56.0 |
| pytest | 9.0.3 |
| Plotly | Not installed |
| kagglehub | Not installed |

Importing dashboard.scenario_planning_app fails with ModuleNotFoundError: No module named 'plotly'. No dependency was installed or upgraded.

Historical preparation has numerous disabled export cells. notebooks/05_dashboard_dataset.ipynb cell 6 contains a disabled export for dashboard_capacity_summary, but that variable is not defined by the notebook. Existing CSV presence therefore cannot be taken as proof of reproducible generation from a clean checkout.

### 4.4 Output integrity and run management

src/run_planning.py:89–125 writes all runs for a given horizon into the same default directory, regardless of surge/disruption parameters. Different assumptions can overwrite a previous run with the same horizon. Writes are sequential rather than transactional, so a later failure can leave a mixture of newly written and older outputs.

The output guard at run_planning.py:56–60 only rejects the exact processed root. It is not comprehensive protection of every existing artifact or directory.

These are potential operational and reproducibility risks, not evidence that an inspected run was mixed or corrupted. The UI and runner currently target a small prototype workflow; concurrency would increase these risks.

### 4.5 Performance and scaling

Repeated group validation, copying, row-wise allocation and three KPI grouping passes are acceptable at the inspected scale. No performance benchmark was executed, and there is no evidence requiring distributed processing or a different engine.

Notebook inventory simulation uses repeated per-product filtering and cell updates, which would become expensive at materially larger scale. Prioritize correctness and reproducibility before vectorizing or changing architecture.

### 4.6 Testing assessment

Executed existing tests with Python bytecode writing disabled:

| Test module | Result |
|---|---:|
| tests/test_allocation_engine.py | 18 passed |
| tests/test_performance_evaluation.py | 16 passed |
| tests/test_scenario_generator.py | 19 passed |
| Total | 53 passed |

The executed suite covers normal and constrained cases, zero demand, zero capacity, inventory-covered demand, deterministic repeatability and input immutability.

Additional checks:

- Parsed all 17 Python files under src, dashboard and tests using ast.parse; all passed.
- Rebuilt demand directly from raw transactions in memory; all 7,608 product-week rows matched after date normalization.
- Rebuilt the canonical planning snapshot in memory; it matched the stored snapshot after sorting.
- Regenerated scenario, allocation and performance data in memory; matched 5,931, 5,931 and 171 stored rows respectively using numerical tolerances of 1e-10.
- Confirmed the validator weaknesses described above.
- Inspected PBIX ZIP layout and visual query definitions without extraction or mutation.
- Inspected CSV keys, missingness, numeric finiteness and inventory continuity.

The performance comparison emitted pandas FutureWarnings concerning None/NA versus NaN comparisons. Numeric results matched; this does not establish byte-identical serialization.

Not executed:

- Planning-pipeline and runner integration tests, because they create directories and write CSVs.
- The full dashboard test module, because it includes temporary-directory creation and its import is blocked by missing Plotly.
- Notebook execution, ingestion downloads, UI server startup, PBIX refresh, or any pipeline that regenerates outputs.

Thus, historical documentation claims that a full suite passed are not independently reconfirmed by this review.

## 5. Supply Chain Business Logic Review

### 5.1 Demand

Implemented demand is the sum of Order Item Quantity, aggregated to Sunday week-ending periods through resample('W').

The calculation is mathematically sound for gross ordered quantity. Raw total, product-week total and plant-week total all equal 384,079 units.

Business interpretation remains unresolved:

- All statuses are included, including 7,875 units from CANCELED records and 8,613 from SUSPECTED_FRAUD records.
- Order date is used rather than a requested production, requested delivery or committed ship date.
- The result is historical ordered quantity, not an independently generated future forecast.
- Multiple statuses such as pending payment and on hold may or may not represent executable manufacturing demand.

Do not silently remove those records. The demand basis must be explicitly approved.

### 5.2 Demand growth and contribution

Growth is (current demand - previous demand) / previous demand. Infinite growth after a zero-demand prior week is converted to missing. First observations are also undefined. This is mathematically defensible, but the dashboard should distinguish new demand, zero-base recovery and unavailable comparison.

Within each observed product lifespan, weekly dates are continuous; no internal non-seven-day gaps were found. The dataset is sparse across product lifespans, not arbitrarily missing internal weeks.

Contribution divides product demand by plant-week demand. Zero plant demand creates undefined shares; 23 top-driver rows have missing contribution.

Dense ranking <= 10 produces 31 rows in the largest plant-week and more than 10 rows in 141 plant-weeks. This is ten rank levels, not necessarily ten products.

The fastest-growth view is sourced from a dataset already filtered to the largest demand ranks. An in-memory calculation found 550 positive-growth product-weeks excluded from that driver dataset. The dashboard therefore cannot represent the full universe of fastest-growing products.

Evidence: notebooks/02_risk_metrics.ipynb cells 22–41; top_product_driver_weekly.csv; PBIX Demand Driver page.

### 5.3 Capacity and utilization

Monitoring utilization = gross demand / weekly capacity. This is a workload-to-capacity indicator, not actual production utilization.

Weekly capacity is estimated as historical average weekly demand / 0.75, rounded to integers. Current capacities are P1 1,165, P2 1,083 and P3 913.

The calculation is reproducible but demand-calibrated: it does not independently establish feasible production output. Full-history calibration also uses data beyond a selected historical planning date. This is acceptable for a declared retrospective demonstration, but not a prospective backtest without an as-of boundary.

The assumption that one unit of every product consumes equal plant capacity is especially weak across apparel, footwear, equipment and specialty products. Without standard hours or equivalent-unit factors, product quantity is only a simplified workload proxy.

Threshold status uses >= 95% for Critical and >= 85% for Warning. The risk dictionary describes strict > boundaries in places, creating a documentation discrepancy.

### 5.4 Inventory and replenishment

Initial inventory:

    Average weekly demand / 7
    x Target coverage days
    x ABC-dependent buffer factor

Policies are A: 21 safety / 45 target days; B: 14 / 30; C: 7 / 21. Initial buffers are 2, 3 and 5.

Every fourth observation, replenishment restores ending inventory to the unbuffered target inventory. The four-observation review is a four-week review within continuous observed product histories.

Verified across 7,608 rows:

- Ending inventory equals max(beginning inventory - demand, 0).
- Next beginning inventory equals prior ending inventory plus replenishment.
- No arithmetic or continuity discrepancies were found.
- 1,386 rows have demand exceeding beginning inventory.
- Total uncovered demand in the inventory simulation is 8,755 units.
- Total replenishment is 344,529 units.

The key business limitation is that replenishment is available for the next week without lead time, supplier availability, production-resource consumption or material constraints. Demand beyond inventory is clipped rather than explicitly conserved as backlog or lost sales in this simulation.

The simulation can support policy illustration. It cannot demonstrate achievable replenishment service or manufacturing feasibility.

### 5.5 Safety stock and DOI

DOI = ending inventory / average daily demand. It is an expected-demand coverage estimate using a full-history mean, not a prediction of exact days until stockout.

Safety stock days are fixed by ABC class. They are policy assumptions, not statistically calculated stock protecting a target service level against demand/lead-time variability.

Higher initial buffers for lower-volume classes may be useful for a demonstration, but should be sensitivity-tested rather than presented as established optimal policy.

NaN DOI would fall through classify_inventory_status to Normal because neither comparison is true. No such DOI missingness was found in the current inventory dataset; this is a latent input-quality risk.

### 5.6 Frozen allocation rules

The normal allocation engine correctly implements:

    Net_Demand = max(Scenario_Demand - Beginning_Inventory, 0)
    Order = Planning_Priority DESC, Net_Demand DESC, Product Card Id ASC
    Allocated_Qty = min(Net_Demand, Remaining_Capacity)
    Backlog = Net_Demand - Allocated_Qty

Capacity is shared at Scenario x Plant x Week. The stable sort and product-ID tie-break make allocation deterministic.

A/B/C maps to priorities 3/2/1. ABC is based on historical quantity contribution: five A products represent approximately 68.44% of quantity, 18 B products 21.35%, and 95 C products 10.21%.

This is a transparent volume proxy. It does not establish customer criticality, margin, contractual priority or shortage cost. Within a priority class, largest net demand first can favor large requirements over smaller orders; that is an approved heuristic, not an optimization of order fulfillment.

Fractional allocations and scenario quantities are allowed. This is consistent with the arithmetic, but indivisible finished goods or minimum lots would require an approved additional business rule.

### 5.7 Service, backlog and capacity gap

The frozen planning Service_Level is production allocated / net production requirement. It excludes demand already covered by inventory from the denominator.

For illustration only: demand 100, inventory 90 and allocated production 5 yields current Service_Level = 50%, but inventory-plus-production demand coverage = 95%. Current Allocation_Rate would be 5%. These are three different questions.

The formulas are implemented according to the approved specification. Their generic dashboard names can nevertheless invite incorrect customer-service interpretation.

Backlog is unmet same-week net demand. It is not carried forward. Aggregating it across weeks describes the sum of independent shortfall observations, not necessarily open backlog at the end of the horizon.

Capacity_Gap is exactly capacity minus allocated quantity, identical to Remaining_Capacity. It is unused capacity, not required shortage capacity. It cannot become negative when the engine respects capacity. This is a redundant KPI with potentially misleading terminology, not a formula implementation error.

Evidence: src/kpi_engine.py:64–79; docs/scenario_planning/stage_5_design_proposal.md; ai_agent_implementation_spec.md:585–644.

### 5.8 Risk and root causes

Monitoring service risk is High when inventory and capacity are both Critical, Medium when either is Critical, and Low otherwise.

Observed distribution:

| Service risk | Rule-derived driver | Rows |
|---|---|---:|
| High | Inventory + Capacity | 96 |
| Medium | Inventory | 3,156 |
| Medium | Capacity | 148 |
| Low | None | 4,208 |

This is a classification of concurrent exposure. No measured delivery failures or probability calibration are used to validate it.

Executive_Risk_Score sums critical plant counts, critical product counts and high service-risk counts. It combines different grains and counts correlated underlying events more than once. It can be described as an alert burden index, but not as a calibrated enterprise risk measure.

Because High requires both inventory and capacity criticality, restricting a driver chart to High would make every row Inventory + Capacity. The actual PBIX service visuals filter Risk_Driver != None, admitting Medium as well as High, despite README language describing high-risk-only detail. The implementation and narrative should be reconciled.

## 6. Data Quality and Reliability Assessment

### 6.1 Verified data properties

The repository contains 31 CSV files, including raw inputs and duplicated scenario-run artifacts.

- Raw transaction dataset: 180,519 rows, 53 columns.
- Order Item Id is unique across all 180,519 raw records.
- Product master: 118 rows and unique product identifiers.
- Product-to-plant mapping: 118 unique products, no missing mapping for raw products.
- Plant master and capacity master: 3 unique plants.
- Inventory policy: 118 unique product records.
- Plant-week demand and capacity: 486 rows, 162 week-ending dates.
- Plant-product-week demand, inventory and service-risk datasets: 7,608 rows.
- Canonical snapshot: 7,608 rows.
- 2017 snapshot: 1,977 rows.
- Scenario and allocation outputs: 5,931 rows each.
- Performance output: 171 rows.
- No duplicate business keys were found in inspected current processed tables at their intended grains.
- Inspected principal demand, capacity, inventory and ABC numeric tables contained finite values.
- Demand aggregation and inventory arithmetic checks reconciled.

This is good evidence of current artifact integrity, but not a replacement for enforcing these conditions at ingestion.

### 6.2 Sparse data and capacity denominator

In 2017, P1 and P3 have 53 represented plant-weeks in planning inputs; P2 has only 48. Five P2 weeks exist in the plant capacity table with zero demand but have no product rows:

- 2017-10-15
- 2017-10-22
- 2017-10-29
- 2017-11-05
- 2017-11-12

The planning KPI engine can count capacity only from represented allocation rows. Therefore, baseline reported capacity is 162,118 rather than 167,533 if all three plants are assumed available in all 53 weeks. The difference is 5,415 capacity units.

The sparse row policy is approved. The unresolved issue is whether reported utilization means utilization over represented planning pools or over the complete operational calendar. No missing demand should be invented to resolve this.

### 6.3 Missing values and serialization

- Top driver output has 100 missing prior-demand and demand-change values, 470 missing growth values, and 23 missing contribution values.
- Performance output has structurally missing plant/date fields and non-scenario comparison values because several aggregation levels share one file. These are expected under its current contract.
- Default pandas CSV parsing converts the literal driver category None into NaN. There are 4,208 such rows. The source category is present when read with default NA conversion disabled.
- A single generic missing-value policy is therefore inappropriate across all files.

### 6.4 Join cardinality and master consistency

No current many-to-many expansion was observed. The demand-to-mapping relationship is one-to-one at product master level, and snapshot joins explicitly validate cardinality.

Older notebook merges generally do not specify cardinality validation. A future duplicate in a policy or mapping master could inflate facts silently.

The Stage 1 design describes validation against product and plant masters, including product labels. The implemented source loader reads demand, capacity, inventory, ABC and product mapping only. It does not load dim_product or dim_plant, so that full master contract is not enforced.

### 6.5 Actual versus synthetic lineage

DataCo order quantities and dates are observed source fields. Manufacturing plants, eligibility assignment, production capacity, inventory policy, stock positions and replenishment are modeled assumptions.

The README says all data is simulated, which obscures this mixed provenance. Conversely, describing all results as actual operational monitoring would overstate the manufacturing evidence.

A useful distinction is observed historical demand plus synthetic manufacturing and inventory assumptions, with scenario outputs derived from both.

### 6.6 Unverified areas

The PBIX archive exposes report layout and diagram metadata, but its compressed DataModel was not decoded. DAX formulas, Power Query transformations, relationship cardinalities, refresh paths, embedded data freshness and live filter behavior were not fully validated.

The demand reconstruction establishes agreement with the checked-in raw file, not external verification of that source's completeness or authenticity.

No clean-environment installation or full raw-to-dashboard execution was attempted.

## 7. Scenario Planning Assessment

### 7.1 Correctly implemented behavior

The generator preserves baseline identity and fields, adds scenario demand/capacity columns, requires explicit parameters, and validates unsupported scenarios and unknown plants.

Demand surge scales demand by 1 + percentage/100. Capacity disruption scales selected plant/week capacity by 1 - percentage/100. Percentage bounds and finite percentage parameters are checked.

Baseline uses total Weekly_Capacity rather than already-netted Available_Capacity. This is correct under the approved design and avoids subtracting baseline demand twice.

Inputs are copied, output sorting is deterministic, and scenario identifiers encode principal parameters. All 19 generator tests passed.

### 7.2 Main credibility limitation

The 2017 baseline has no production requirement in 1,703 of 1,977 product-week rows. Only 1,632 units of 108,395 demand become net production requirement.

Weekly opening inventory is inherited from the independent baseline inventory simulation. A demand surge consumes more stock in the scenario calculation, but that consumption does not reduce the next week's opening inventory. Disrupted production similarly does not alter later state.

This means a full-year output is a collection of independent weekly what-if evaluations. It is not one feasible annual scenario trajectory. This is explicitly consistent with frozen weekly independence, but materially limits the claimed business use.

### 7.3 Resource realism and decisions

The engine constrains only a scalar plant-week output pool. It has no processing time, shifts, yield, changeovers, BOMs, material supply, lead times, production receipts, alternate routing or transfer capacity.

These are deliberate MVP limitations. A credible next manufacturing extension should first introduce a documented common capacity unit or product workload conversion. An optimizer would not repair invalid resource units.

The current scenarios are stressors, not mitigation alternatives: changing demand and reducing capacity tests exposure, but does not choose overtime, outsourcing or rebalancing. Recommendations should remain hypotheses until those feasible actions and constraints are modeled.

### 7.4 Demonstrating trade-offs

Current examples do not exhibit scarcity. Synthetic tests prove that shortage allocation is implemented, but the presentation needs an explicitly named constrained case with plausible assumptions to demonstrate who loses service and why.

Do not modify canonical baseline inventory or capacity merely to manufacture an interesting graph. Keep any demonstration fixture or stress case distinct, approved and explained.

### 7.5 Risk interpretation

Planning statuses are Healthy unless backlog exists or aggregate utilization reaches 100%. A fully loaded plant-week can be hidden inside a less-than-100% horizon average, and the output omits the joint Scenario x Plant x Week KPI grain.

Backlog flags do survive aggregation because shortfalls are nonnegative, but full-utilization Watch signals can be diluted. The rule is implemented as specified; local pressure needs an additional approved view rather than silently changed thresholds.

## 8. Issue Register

Classification: Confirmed defect means directly demonstrated incorrect contract enforcement, executable failure, or verified implementation/documentation mismatch. Design limitation means implemented or approved behavior with restricted business validity. Potential risk means a failure path exists but was not observed in current stored data. Unverified assumption requires an owner decision or unavailable evidence.

Priority P1: correctness or credibility foundation. P2: reliability and analytical improvement. P3: lower-impact cleanup.

| ID | Category | Severity | Classification | Affected module and evidence | Problem | Impact | Recommendation | Priority |
|---|---|---|---|---|---|---|---|---|
| I01 | Business Logic | High | Confirmed defect | src/allocation_validator.py:57–93; false-net probe | Does not independently recompute net demand or verify full source-field preservation | Corrupt input can report Healthy and 100% production service | Recompute frozen invariants and compare keyed source fields | P1 |
| I02 | Data | High | Confirmed defect | src/allocation_validator.py:33–54; duplicate-row probe | Uniqueness checks use supplied Planning_Key rather than canonical business grain | Duplicate demand can receive allocation twice | Validate Scenario + Plant + Product + normalized Week and key derivation | P1 |
| I03 | Data | High | Confirmed defect | allocation_validator.py:26–30; scenario_generator.py:90–93; infinity probe | Nonnegative checks accept infinity; coercion checks do not normalize types | Invalid quantities propagate or later arithmetic fails | Require finite numeric columns and consistent types at boundaries | P1 |
| I04 | Business Logic | High | Confirmed defect | allocation_validator.py:81–93; reversed-priority probe | Result validator checks totals but not frozen sequence or greedy allocation | Lower-priority allocation can pass as valid | Independently validate rank, allocation quantity and order uniqueness | P1 |
| I05 | Architecture | High | Design limitation | 02_risk_metrics.ipynb cell 82; allocation_manager.py:17–20; Stage 4 freeze | Baseline stock/replenishment is reused across independent scenario weeks | Sustained shocks and production disruption are not state consistent | Explicitly scope to weekly stress testing; seek approval for sequential material balance if needed | P1 |
| I06 | Business Logic | High | Design limitation | 01_data_modeling.ipynb cells 29–30; allocation_engine.py:26–45 | Heterogeneous product units consume identical capacity units | Plant bottleneck and product-mix conclusions lack a manufacturing basis | Define equivalent units or standard processing hours | P1 |
| I07 | Business Logic | High | Unverified business assumption | 01_data_modeling.ipynb cell 25; 02_risk_metrics.ipynb cells 13–16; raw status totals | All order statuses count as demand, including canceled and suspected fraud | Demand may differ materially from executable requirements | Approve demand basis; retain gross-versus-qualified reconciliation | P1 |
| I08 | Architecture | High | Confirmed reproducibility gap | Notebook disabled exports; 05_dashboard_dataset.ipynb cell 6 | Clean raw-to-processed regeneration is not supported end to end | Artifacts may be stale or depend on manual notebook history | Establish one explicit upstream execution path with required exports | P1 |
| I09 | Testing | High | Confirmed environment failure | dashboard/scenario_planning_app.py:12–14; import probe | Plotly unavailable and no dependency manifest found | UI cannot import in inspected environment | Declare tested dependencies and validate clean setup after authorization | P1 |
| I10 | Analytics | High | Design limitation | src/kpi_engine.py:75–79; frozen KPI specification | Service_Level is net production coverage; Allocation_Rate is production share; Capacity_Gap duplicates slack | Users can misread customer fill rate or shortage size | Clarify labels and examples; approve separate customer-demand coverage KPI if wanted | P1 |
| I11 | Dashboard | High | Confirmed configuration/documentation mismatch | PBIX Report/Layout, Demand Driver table/chart and Capacity Utilization table | Some visuals SUM growth or utilization despite README ratio guidance | Multirow selections can yield invalid ratios | Use explicit measures with approved aggregation and test selections | P1 |
| I12 | Data | Medium | Design limitation | src/kpi_engine.py:58–63; five absent P2 pools | Capacity denominator excludes calendar weeks without product rows | Full-calendar utilization is overstated relative to all available weeks | Define represented-pool versus calendar denominator; use separate capacity calendar if approved | P2 |
| I13 | Analytics | Medium | Design limitation | 04_service_risk.ipynb cells 6–9; 05_dashboard_dataset.ipynb cell 16 | Rule-derived drivers imply causation; executive score combines grains and correlated alerts | Risk significance and root causes may be overstated | Label exposure rules, show disaggregated measures and validate against service outcomes | P2 |
| I14 | Analytics | Medium | Design limitation | 02_risk_metrics.ipynb cells 23, 32; top-driver audit | Dense top-ten ranks exceed ten products; growth universe is prefiltered | Fast-growing smaller products are missed | Separate demand contribution and growth universes; define tie policy | P2 |
| I15 | Architecture | Medium | Potential risk | src/run_planning.py:89–125 | Same-horizon runs overwrite parameter variants; sequential writes lack atomic publication | Prior runs can be lost or files mixed after failure/concurrency | Parameter-aware run identity, complete-run publication and provenance | P2 |
| I16 | Data | Medium | Confirmed contract gap | Stage 1 source-field table versus planning_pipeline.py:19–24 and planning_snapshot.py:147–215 | Product/plant masters and labels are not fully validated as documented | Consistently wrong identities can pass local mapping checks | Validate authoritative masters and label agreement at ingestion | P2 |
| I17 | Testing | Medium | Confirmed coverage gap | Six inspected test modules; adversarial checks | Current tests do not catch I01–I04 or validate legacy pipeline invariants comprehensively | Passing tests provide excessive confidence | Add independent invariant and failure-injection cases in authorized correction work | P1 |
| I18 | Dashboard | Medium | Potential risk | performance_result.csv; dashboard loader:58–77 | Mixed aggregation grains and minimal cross-file validation | Consumers can double count totals or combine stale runs | Publish grain-specific views or mandatory grain filters and run identity checks | P2 |
| I19 | Dashboard | Medium | Confirmed documentation mismatch | PBIX Service Risk filters Risk_Driver != None; README high-only claim | Detail visuals admit Medium risk while documentation describes High-only views | User interprets an inconsistent risk population | Choose intended population and synchronize filters and wording | P2 |
| I20 | Dashboard | Medium | Confirmed presentation limitation | dashboard/scenario_planning_app.py allocation detail sorting | Display sorts priority then product ID, omitting net-demand sequence and Allocation_Order | Display can obscure actual allocation sequence within a priority | Display and sort by prepared Allocation_Order; explain running remaining capacity | P2 |
| I21 | Architecture | Medium | Improvement opportunity | No run manifests found; distributed assumption constants | Source version, as-of boundary and assumptions are not preserved as run metadata | Reproduction and scenario comparisons become harder over time | Add compact source hashes, parameters, versions and timestamps to run metadata | P2 |
| I22 | Data | Medium | Confirmed serialization behavior | service_risk_weekly.csv; default pd.read_csv probe | Literal None driver converts to NaN for 4,208 rows | No-driver category can be silently treated as missing | Use an unambiguous category or explicit parser NA policy | P2 |
| I23 | Business Logic | Medium | Potential risk | 03_inventory_risk.ipynb cell 7; 02_risk_metrics.ipynb cell 8 | Missing DOI/utilization can fall through to Normal classifications | Invalid upstream data can look healthy | Reject missing inputs or emit an explicit Unknown status | P2 |
| I24 | Architecture | Low | Confirmed artifact defect | notebooks/03_control_tower_dashboard.ipynb | Empty zero-byte notebook | Confuses execution order and project completeness | Document as unused or remove only with explicit authorization | P3 |
| I25 | Analytics | Medium | Design limitation | performance_evaluator.py:17–28; KPI aggregation levels | Horizon/plant averages can dilute local 100% Watch pressure | Local bottleneck weeks are difficult to identify | Add plant-week pressure views while retaining approved aggregate rules | P2 |
| I26 | Architecture | Medium | Confirmed documentation drift | README; docs/03_Data_Model.md; implementation records | README omits current scenario UI, calls all data simulated; model doc mixes 75% and 85% capacity assumptions | Portfolio setup and business explanation are inconsistent | Consolidate current instructions and preserve historical rationale separately | P2 |

## 9. Improvement Options

These options are proposals only. No corrections or new business rules were implemented.

### 9.1 Input and allocation integrity — I01–I04, I16, I17, I23

| Option | Change | Advantages | Disadvantages | Complexity and dependencies | Expected benefit |
|---|---|---|---|---|---|
| A Minimal | Add finite checks, canonical duplicate checks and net-demand arithmetic checks | Fast, preserves frozen rules | Does not fully establish ordering or source integrity | Low; no new dependency | Prevents the most direct silent correctness failures |
| B Recommended | Independent contract validator checks source preservation, priority order, greedy allocation, running capacity and authoritative identities | Strong explainability and regression protection | More validation code and test fixtures | Medium; stable input schemas and master contracts | Trustworthy output validation without redesign |
| C Comprehensive | Versioned validation contracts across all upstream/downstream tables with end-to-end quality gates | Broad governance and easier integration | More maintenance than this prototype currently needs | High; upstream pipeline and run metadata | Useful if scope grows beyond a small portfolio prototype |

The validator should verify frozen formulas independently rather than calling the allocation engine and merely comparing two executions of the same implementation.

### 9.2 Temporal stock and manufacturing capacity — I05, I06, I07, I12, I21

| Option | Change | Advantages | Disadvantages | Complexity and dependencies | Expected benefit |
|---|---|---|---|---|---|
| A Minimal | Explicitly label weekly independent stress tests; document equivalent-unit assumption and demand basis | Honest scope with no frozen-rule change | Does not create a feasible multiweek plan | Low; owner agreement on wording | Immediately improves credibility |
| B Recommended | After approval, add sequential inventory/production balance and product workload conversion at the existing module boundaries | Sustained shocks and product mix become meaningful | Requires business decisions about receipts, timing, shortages and units | Medium–High; authoritative capacity unit, opening stock, lead times and backlog/lost-sales policy | Stronger manufacturing interpretation while retaining deterministic allocation |
| C Comprehensive | Finite-capacity scheduling with routings, materials, setups, alternatives and economic objectives | Can support richer operational decisions | Major scope and data expansion; substantial validation burden | Very High; detailed manufacturing data and approved architecture expansion | Appropriate only when a real business use case demands it |

Option C is not recommended for the current MVP. Do not add a solver before the supply and resource units are valid.

### 9.3 KPI semantics, risk and dashboard correctness — I10, I11, I13, I18–I20, I25

| Option | Change | Advantages | Disadvantages | Complexity and dependencies | Expected benefit |
|---|---|---|---|---|---|
| A Minimal | Clarify KPI labels/tooltips, correct ratio visual aggregation, align risk filters and display allocation order | Small scope and quick user-facing benefit | Additional diagnostic measures remain absent | Low–Medium; approved KPI glossary and PBIX editing environment | Prevents common interpretation errors |
| B Recommended | Keep approved metrics and add explicitly distinct demand-coverage, plant-week pressure, shortage and exposure views | Connects results to operational questions | New KPI definitions need approval | Medium; grain and denominator decisions | Better bottleneck and service investigation |
| C Comprehensive | Outcome-validated risk analytics and economic action evaluation | Stronger prioritization and measured business impact | Requires observed delivery outcomes, costs and realistic supply constraints | High; historical execution and finance data | Moves from proxy alerts toward validated decision support |

Do not replace current service or capacity formulas silently. Renaming, adding an alternative KPI and changing a frozen metric are different decisions.

### 9.4 Reproducibility and output publication — I08, I09, I15, I21, I26

| Option | Change | Advantages | Disadvantages | Complexity and dependencies | Expected benefit |
|---|---|---|---|---|---|
| A Minimal | Declare tested dependencies, document notebook execution order and make required exports explicit | Low effort and immediate onboarding improvement | Manual execution remains fragile | Low–Medium; dependency/environment changes require authorization | Reproducible portfolio walkthrough |
| B Recommended | One upstream preparation entry point, source hashes, assumption manifest, parameter-aware run directories and atomic publication | Auditable, reliable reruns with limited architecture change | Requires orchestrating existing notebook calculations | Medium; stable contracts and approved file-output conventions | Strong end-to-end reproducibility |
| C Comprehensive | Orchestrator, database, schema migration and central metadata service | Better multiuser operations | Unnecessary infrastructure for current data scale | High; hosting and operational requirements | Only worthwhile for a materially expanded deployment |

### 9.5 Demand analytics and data categories — I14, I22

Minimal correction: specify whether top ten means ten products or ten rank levels; preserve undefined growth and no-driver categories intentionally.

Recommended improvement: calculate growth over the full eligible product universe, with separate new-demand, zero-base and declining-demand categories. Keep contribution ranking as a separate analytical view.

A comprehensive demand forecasting/risk service is optional and outside the current task. Documented rolling CV, surge and spike alerts should be either implemented in a separately approved stage or identified as unimplemented reference design.

### 9.6 Low-impact repository cleanup — I24

Document the empty notebook's status first. Deletion or replacement should happen only within explicitly authorized cleanup. This issue should not delay business correctness work.

Potential future refactor: share canonical column contracts and separate legacy notebook responsibilities. No such refactor was performed, and neither is a prerequisite for repairing validator correctness.

## 10. Overall Project Assessment

Rating scale: 1 = weak or largely absent; 2 = basic implementation with material gaps; 3 = useful prototype; 4 = strong and well-validated; 5 = mature for its explicitly defined scope.

| Dimension | Score | Reasoning and main gap |
|---|---:|---|
| Architecture maturity | 3/5 | Good planning module boundaries and I/O separation; upstream execution and shared supply state remain fragmented |
| Data quality and reliability | 3/5 | Current keys, totals and balances reconcile; missing contract enforcement, mixed provenance and incomplete run lineage limit reliability |
| Supply chain business logic | 2/5 | Frozen arithmetic is implemented well; capacity units, replenishment feasibility, demand qualification and service semantics need stronger contracts |
| Analytical sophistication | 2/5 | Useful descriptive monitoring and ABC; heuristic risk, selected-universe growth and no outcome validation limit depth |
| Scenario planning credibility | 2/5 | Deterministic parameterized scenarios work; independent inventory replay and unconstrained examples weaken realistic trade-offs |
| Software engineering quality | 3/5 | Modular pure functions and meaningful basic tests; validator holes, missing dependencies and non-transactional outputs remain material |
| Decision-support value | 3/5 | Supports investigation and explainable allocation; limited feasible mitigation evaluation and local pressure visibility |
| Portfolio and interview readiness | 3/5 | Demonstrable end-to-end story and reproducible backend examples; setup failure and overstated service/root-cause claims need correction |

These scores assess the inspected prototype, not production readiness. A production APS rating would be an inappropriate comparison.

### 10.1 Five biggest weaknesses

1. The annual scenario is not a conserved multiweek supply/inventory trajectory.
2. Capacity quantities lack a common manufacturing workload basis.
3. Validators do not enforce several essential correctness claims.
4. KPI names and dashboard aggregations can mislead business interpretation.
5. A clean raw-to-dashboard setup and execution path is incomplete.

### 10.2 Five most valuable improvements

1. Close the proven validator holes and add independent failure-injection tests.
2. Approve demand, capacity-unit, timing and service definitions before expanding functionality.
3. Make the existing workflow reproducible with declared dependencies and auditable runs.
4. Correct dashboard aggregation and expose plant-week constraints and true allocation sequence.
5. Add an explicitly separated constrained demonstration; if multiweek planning is required, approve and validate sequential state balance.

### 10.3 Components that should remain

- Scenario generation separated from allocation.
- Allocation engine operating on one shared Scenario x Plant x Week pool.
- Deterministic priority sort and product-ID tie-break.
- Product-specific same-week inventory netting under the current approved scope.
- Managers orchestrating pure functions, with file I/O at the boundary.
- KPI ratio-of-sums logic and deduplication of repeated group capacity.
- Immutable inputs and deterministic result ordering.
- Existing observed/synthetic source artifacts preserved as historical evidence.
- Deferred AI and optimization scope.

These strengths should be preserved while validation and semantics improve.

### 10.4 Components requiring targeted redesign

The planning supply-state model requires redesign only if the business wants a feasible multiweek trajectory. The approved independent-week model can remain for clearly scoped weekly what-if analysis.

The manufacturing resource representation requires a better workload basis if product-mix allocation is to support manufacturing conclusions.

The upstream execution path and run publication need targeted engineering redesign for reproducibility. This does not require replacing the core Pandas architecture.

Risk scoring and dashboard measure definitions need a semantic redesign or clearer labeling; they should not be treated as validated probability or causal analytics.

### 10.5 What would improve credibility with a real manufacturer

A company would need explicit and reconcilable definitions of demand, common production load units, opening stock, receipt timing, production receipts and shortage disposition.

The most persuasive evidence would be a small, auditable example in which a known capacity reduction creates a predictable shortage, priority rules determine the affected products, inventory balances reconcile across time if modeled, and the dashboard shows the same result.

Observed delivery or fulfillment outcomes would allow proxy service risk to be evaluated. Costs, lead times and available actions would allow recommendations to be assessed. These are more valuable than adding AI-generated explanations to an unvalidated supply model.

## 11. Recommended Improvement Roadmap

No phase below has been started as implementation.

### Phase 1 Essential contracts and correctness

Objective: make current output claims trustworthy without changing frozen business rules.

Target modules: allocation_validator.py, planning_snapshot.py, scenario_generator.py, tests, KPI glossary.

Required changes: approve demand basis and scope wording; enforce finite types, canonical business keys, source preservation, net-demand formula, priority sequence and allocation reconciliation.

Dependencies: business decisions where definitions change; none for checking the existing frozen formulas.

Expected outcome: current deterministic allocation has an independently enforced contract.

Estimated complexity: Medium.

Validation criteria:

- Existing normal, constrained, zero-capacity, zero-demand, inventory-covered and deterministic cases pass.
- False net demand, duplicate business rows, infinity and priority inversion are rejected.
- Current approved artifacts reproduce numerically unless an explicitly approved definition changes.
- No unrelated output or architecture changes.

### Phase 2 Essential reproducibility and publication

Objective: reproduce the project from declared inputs in a supported environment.

Target modules: upstream notebook orchestration, dependency declarations, run_planning.py, project run instructions.

Required changes: document/install approved dependencies; establish one raw-to-processed preparation path; preserve parameter variants; record input hashes and assumption versions; publish complete runs together.

Dependencies: Phase 1 contracts and approval for dependency/environment changes.

Expected outcome: another reviewer can reproduce the same artifacts and distinguish runs.

Estimated complexity: Medium.

Validation criteria:

- Clean-environment backend and dashboard import succeed.
- An authorized isolated end-to-end execution reproduces expected schemas and totals.
- Two same-horizon runs with different parameters remain separately identifiable.
- A simulated later-stage failure does not publish a mixed run.
- Historical approved artifacts remain unchanged.

### Phase 3 Essential dashboard and analytical corrections

Objective: make displayed metrics answer their stated business questions.

Target modules: PBIX measures/visuals, scenario_planning_app.py, KPI/risk documentation, demand driver preparation.

Required changes: correct ratio aggregation, align service filters, show allocation order, distinguish service concepts, separate growth and contribution universes, define capacity denominator and missing-category behavior.

Dependencies: approved KPI, population and calendar definitions; PBIX authoring environment.

Expected outcome: executive and operational users can interpret metrics consistently.

Estimated complexity: Medium.

Validation criteria:

- Visual totals match independently calculated measures at one-week and multiweek selections.
- Growth rankings include eligible smaller products.
- Medium/High risk populations match labels.
- Allocation drill-down reproduces engine sequence and running capacity.
- Represented-pool versus full-calendar utilization is explicit.
- Stored run identity is consistent across all loaded tables.

### Phase 4 Essential demonstration of scarcity

Objective: demonstrate the implemented priority trade-off with transparent assumptions.

Target modules: approved demonstration inputs, existing generator/engine/KPI layers and presentation.

Required changes: create a separately identified constrained case after approval; do not alter the canonical baseline to force shortage.

Dependencies: Phases 1–3 and owner approval of demonstration assumptions.

Expected outcome: the portfolio can explain which products lose allocation and why.

Estimated complexity: Low–Medium.

Validation criteria:

- The expected constrained plant-week and products are identified in advance.
- Allocations reconcile with shared capacity and frozen sequence.
- Backlog equals unmet net demand.
- Scenario comparisons and dashboard values agree.
- Baseline and demonstration provenance remain distinct.

### Phase 5 Conditional manufacturing realism

Objective: support a physically meaningful multiweek planning use case if requested.

Target modules: planning input contract, inventory/supply orchestration, capacity representation, allocation integration.

Required changes: introduce an approved sequential stock/supply balance, workload conversion and explicit receipt timing; decide backlog versus lost sales and replenishment resource use.

Dependencies: explicit architecture and business-rule approval; credible workload and supply inputs.

Expected outcome: sustained demand and capacity shocks affect future available stock and production requirements.

Estimated complexity: High relative to the current MVP.

Validation criteria:

- Stock/production/receipt/fulfillment balance conserves quantities across weeks.
- Production load never exceeds the approved resource pool.
- A multiweek disruption depletes stock or creates shortfall in an explainable sequence.
- No receipt appears without a declared source and timing rule.
- Independent hand-calculated multiweek cases match implementation.

### Phase 6 Optional enhancements

Objective: add decision value only after foundations are reliable.

Targets: observed service performance, implemented demand-risk alerts, mitigation alternatives, cost impact and sensitivity analysis.

Dependencies: appropriate data and separately approved scope.

Expected outcome: exposure indicators can be validated against outcomes, and feasible actions can be compared.

Estimated complexity: Medium–High depending on data availability.

Validation criteria: outcome definitions and evaluation baselines are explicit; recommendations respect modeled constraints; new features do not alter frozen allocation silently.

AI, optimization, real-time integration and enterprise infrastructure remain optional future work. None is needed to repair the findings in Phases 1–4.

## 12. Questions Requiring Business Owner Decisions

1. Is the intended planning product a set of independent weekly stress tests or one feasible multiweek supply plan?
2. Does demand mean gross ordered quantity, qualified executable orders, requested shipments or a forecast? Which statuses and dates belong?
3. Are canceled and suspected-fraud quantities intentionally retained for a gross-demand demonstration?
4. What common resource does plant capacity represent: identical pieces, equivalent units, standard hours or another workload unit?
5. If product workload differs, which conversion factors are defensible and how will they be sourced?
6. Is replenishment external procurement, internal production, or an intentionally unconstrained simulation receipt?
7. When do receipts become usable, and should lead time or capacity constrain them?
8. Is unserved demand lost sales, same-week shortfall, or backlog carried forward?
9. Should Service_Level retain its frozen production-coverage meaning with clearer labeling, and should a separate customer-demand coverage KPI be added?
10. Should Capacity_Gap remain a synonym for remaining capacity, be renamed, or be supplemented by a separately defined shortage-load measure?
11. Is utilization measured over represented planning pools or every available plant-calendar week?
12. Is volume-based ABC sufficient allocation priority, or should customer commitment, strategic criticality or economics influence a future approved rule?
13. Are fractional finished-product quantities acceptable for this prototype?
14. Should service detail include Medium and High exposure or High only?
15. Should Executive_Risk_Score be explicitly labeled an alert burden index, decomposed, or replaced by a newly approved measure?
16. Is the historical evaluation retrospective, or must all calibration obey an as-of planning date?
17. Should a separately named constrained demonstration be added while preserving canonical example artifacts?
18. Which actual delivery or fulfillment outcomes could be used to validate the service-risk indicators?

### Delivery and change record

Files inspected: all 10 src modules; the Streamlit module; six test modules; historical notebook code, exploratory notebook and empty placeholder; master and processed CSV structures and principal data; raw transaction demand fields; PBIX archive/layout; README, AGENTS.md, implementation specification and relevant design/development records.

Files changed: no pre-existing project files.

Files created: tmp/comprehensive_project_review_2026-11-17.md, following the owner's explicit instruction to save the report.

Tests performed and results: 53 existing file-free tests passed; 17 Python files parsed successfully; demand, snapshot and stored backend results reconciled in memory; adversarial validator gaps and missing Plotly import confirmed.

Outputs generated: this report only. No datasets were generated or overwritten.

Known review limits: full file-writing test suites, notebook reruns, dependency installation, UI execution and live Power BI model/refresh validation were not performed. The compressed PBIX data model remains unverified.

