# USER_DATA End-to-End Acceptance Test

Date: 2026-11-17  
Result: **PASS with usability gaps; no reproducible core planning defect found.**  
All test inputs in this report are explicitly synthetic.

## Scope and test case

Inspected the USER_DATA CSV example/config, nine CSV templates, CSV contract, input validator, CLI/runner, output manifest/artifacts, sequential result validator, and Streamlit sequential view/loader. The supplied example has two products at one plant, so it demonstrates the interface but does not exercise multi-plant capacity. For broader acceptance coverage, created a disposable case under `tmp/user_data_acceptance_2026-11-17/` by reusing its arbitrary-column mapping pattern and template schemas.

The synthetic case has four products across two plants, three Sunday-ending weeks, three priorities, workload factors 1/2/3 EqWU per EA, explicit weekly capacity, initial stock, one receipt per plant, RELEASED and excluded HELD demand, and five configured scenarios. Combined stress applies +10% demand and -20% Plant-1 capacity. A paired combined-stress scenario uses LOST_SALES; the other stress scenarios use CARRY_FORWARD. These are demonstration assumptions, not manufacturing facts.

## Exact commands

Run from repository root:

```sh
python -B -m src.run_planning --sequential-config examples/planning/user_data/config.json --validate-inputs
python -B -m src.run_planning --sequential-config examples/planning/user_data/config.json --output-dir tmp/user_data_acceptance_2026-11-17/example_runs
python -B -m src.run_planning --sequential-config tmp/user_data_acceptance_2026-11-17/config.json --validate-inputs
python -B -m src.run_planning --sequential-config tmp/user_data_acceptance_2026-11-17/config.json --output-dir tmp/user_data_acceptance_2026-11-17/runs
```

The invalid-input check used a temporary copy of the synthetic config with `status_eligibility` changed to `{"HELD": false}`, leaving RELEASED unmapped:

```sh
python -B -m src.run_planning --sequential-config tmp/user_data_acceptance_2026-11-17/config_invalid_status.json --validate-inputs
```

It exited with code 2 and returned `Status: BLOCKED`, `unmapped demand statuses: ['RELEASED']`, and `Unavailable_Capabilities: [Demand_Qualification]`. It did not run or publish a planning result.

## Result summary

Both the supplied USER_DATA example and the expanded multi-plant case validated as READY and ran to `SUCCEEDED / PASSED / PUBLISHED`. The expanded run is [sequential_20261117T133913_e22d0f430e98](../../../tmp/user_data_acceptance_2026-11-17/runs/sequential_20261117T133913_e22d0f430e98/run_manifest.json).

Input validation reported all nine required canonical input datasets, source paths, mapped columns, provenance, row counts, key grains, assumptions, and capability readiness. All five capabilities reported READY. The test intentionally included two held rows to verify the demand ledger retained excluded demand.

### Independent checks

- Demand ledger totals: Gross **41 EA** = Qualified **39 EA** + Excluded **2 EA**; maximum reconciliation difference **0**.
- Capacity: **30** unique Scenario × Plant × Week pools. All reconciled `Available = Allocated + Remaining`; none allocated above capacity. Baseline plant capacity totals were 12 EqWU each; Plant-1 stress capacity was 9.6 EqWU, Plant-2 remained 12 EqWU.
- Inventory: independently checked all **60** product-week rows using `Beginning Inventory + External Receipts + Internal Production - Fulfilled Backlog - Fulfilled Current = Ending Inventory`; maximum difference **0**. Independent backlog/lost-sales conservation and carry-over were also corroborated by all result-validator checks passing.
- Scenario state is separated by scenario; each starts from the same explicit initial inventory/backlog and receipts are available only on declared usable weeks.
- The Streamlit published-output loader accepted the run, checked artifact hashes and run identity, and loaded performance (60 rows), allocation (60), pools (30), and scenario (60).

### Scenario-level KPIs

Scenario aggregates from `performance_result.csv`; capacity utilization is workload based.

| Scenario | Demand fulfillment | Production coverage | Utilization | Ending backlog | Lost sales |
|---|---:|---:|---:|---:|---:|
| Baseline | 41.03% | 17.29% | 100% | 23.0 EA | 0.0 EA |
| Demand surge (+10%) | 37.30% | 15.17% | 100% | 26.9 EA | 0.0 EA |
| Capacity disruption (-20% Plant-1) | 37.95% | 14.88% | 100% | 24.2 EA | 0.0 EA |
| Combined stress, carry-forward | 34.50% | 13.09% | 100% | 28.1 EA | 0.0 EA |
| Combined stress, lost-sales | 34.50% | 23.85% | 100% | 0.0 EA | 28.1 EA |

Production coverage and demand fulfillment measure different things, so their values are not expected to match. In particular, backlog policy changes whether unserved units remain obligations or are recorded as lost sales. The paired stress outputs reconcile to the same service and shortage quantity in this case, with the shortage classified differently.

### Risk and cause visible in the outputs

Combined-stress terminal item balances identify the largest shortages at SKU-B and SKU-D (9 EA backlog each), followed by SKU-A (5.2) and SKU-C (4.9). Plant-1 and Plant-2 both use 100% of available workload in all three weeks, with six bottleneck plant-weeks total. Allocation detail shows the mechanism: higher priority consumes the scarce workload first. Under the configured priorities and factors, SKU-A (priority 3, factor 2) receives 4.8 EA of production over the horizon while lower-priority SKU-B receives none; SKU-C (priority 2, factor 3) receives 4 EA while SKU-D receives none. This is a priority/capacity trade-off exposed by the planning result, not evidence of an actual factory constraint.

## Defects and usability gaps

**Reproducible defects:** none found in the tested path. The independent result checks, conservation checks, capacity identities, manifest publication checks, and dashboard artifact load passed.

**Usability gaps (not run blockers):**

1. Streamlit accepts a filesystem path to a JSON config; there is no in-app CSV upload or column-mapping editor. A user can complete the workflow with the templates and documented CLI, but must edit JSON/config files and run a terminal command.
2. The dashboard presents scenario KPIs, plant pools, and item allocation detail, but does not rank risky products or write the causal narrative/trade-off recommendation. A planner must infer risk from the tables (priority, workload factor, remaining capacity, unmet production, backlog).
3. KPI labels alone do not explain the denominators for Production Coverage and Demand Fulfillment in the dashboard. Their distinction is documented, but a first-time dashboard user can misread low Production Coverage alongside higher Demand Fulfillment.

These gaps limit in-app self-service and interpretation, but do not prevent a technically capable new user from preparing, validating, running, and inspecting a case using the published CSV/JSON workflow.

## Tests and changes

- `python -B -m unittest discover -s tests -p 'test_csv_planning_inputs.py'`: **24 passed**.
- `python -B -m unittest discover -s tests -p 'test_sequential_pipeline_upgrade.py'`: **8 passed**.
- CLI validation: supplied example READY; expanded case READY; deliberately unmapped status BLOCKED with actionable status/path report.
- End-to-end run: both supplied example and expanded USER_DATA case published successfully.
- Independent arithmetic assertions: pass; dashboard output loader and manifest/artifact hash checks: pass.
- No core source, configuration, template, or existing dataset was modified. Only disposable synthetic test inputs, their invalid-config check, and generated outputs were created in this `tmp/` directory. No subagents were used.

## Recommendation

Acceptance criteria for the CSV/JSON + CLI workflow pass. Freeze the core planning engine for this acceptance milestone. If authorized later, prioritize small user-facing improvements demonstrated by this test: formula/denominator tooltips, a product/plant risk summary with visible driver fields, and a CSV upload/mapping flow. No further feature work was started.
