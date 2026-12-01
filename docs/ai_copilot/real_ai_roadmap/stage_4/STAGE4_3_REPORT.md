# Stage 4.3 — Offline End-to-End Validation

**PASS WITH LIMITATIONS.** The authorized local workflow from a scripted Mock intent to a Responses-shaped function call, role/argument validation, read-only Gateway, source-backed Planning result and deterministic offline answer passed. No real model, actual tool execution in production, Cloud activation or dynamic what-if simulation was tested.

## Representative scenarios

| Scenario | Result | Authoritative comparison / safety check |
|---|---|---|
| Demand query | PASS | `Scenario_Qualified_Demand` copied exactly from issued `planning_summary` record |
| Buyer inventory risk | PASS | `inventory_analysis` values copied from same validated Brief; Buyer role allowed |
| Capacity bottleneck | PASS | `Bottleneck_Plant_Weeks` copied from `capacity_analysis` |
| Service level | PASS | `Demand_Fulfillment_Rate` copied from `service_analysis` |
| Controlled scenario | PASS for published-scenario analysis | `Demand_Surge` service records equal a separate `prepare_brief` of the same disposable published run |
| Two-tool request | PASS | Demand and service sections both returned; every structured answer fact equals a tool source record |
| No-tool request | PASS | No tool execution and no Planning metric claim |
| Unauthorized tool | PASS rejection | `run_shell` rejected as `TOOL_UNKNOWN` before execution |
| Missing / malformed arguments | PASS rejection | Closed schema and JSON parser reject both conditions |
| Unavailable Planning scenario | PASS rejection | No harness yields `SCENARIO_SOURCE_UNAVAILABLE` |

## Test execution and regression

- `.venv312/bin/python -B -m unittest tests.test_stage4_local_e2e -q` → **10 PASS**.
- `.venv312/bin/python -B -m unittest tests.test_local_tool_contracts tests.test_local_tool_gateway tests.test_stage4_local_e2e tests.test_decision_prep tests.test_decision_controls tests.test_local_validation_runner tests.test_real_token_count tests.test_real_basic_generation tests.test_real_structured_generation tests.test_response_validation_diagnostics tests.test_cloud_credential_provider tests.test_ai_copilot_provider tests.test_stage6_cloud_provider tests.test_cloud_ai_service tests.test_p5_wp4_1_offline_dispatch -q` → **106 PASS, 0 FAIL**. This includes Planner/Buyer preparation, Count/Generation, Cloud provider and P5 offline dispatch guards. Expected Mock Cloud error categories and Streamlit bare-mode/deprecation warnings occurred; no test failed.
- WP4.1 focused suite: 19 PASS. WP4.2 focused suite: 11 PASS. These executions overlap the 106-test regression count; they must not be added as distinct tests.

## Business and safety validation

`ValidatedBrief.verify()` revalidates published synthetic Planning evidence. The Gateway compares returned record values and source IDs against this Brief; the offline answer copies exact field/value pairs without KPI arithmetic. The controlled scenario tool selects a precomputed scenario from `SyntheticHarness`; it does not alter production data or invent new scenario parameters. No unrestricted filesystem, shell, network, purchase-order or write tool exists. Tool name, role, strict arguments, result shape, size, source identity, run identity and timeout are enforced. Production `tools=[]`, `tool_choice=none`, Fake default, `AI_REAL_PROVIDER_ENABLED=False` default and `REAL_PROVIDER_DISPATCH_LOCKED=True` remained unchanged.

Files created this stage: `tests/test_stage4_local_e2e.py` and this report. Stage 4.2's `LocalToolExecution.as_response_item()` and its focused test were added before the final regression run. Original tracked modifications stayed at 24; untracked entries rose from 72 to 78 solely because of six new Stage 4 source/test files. New `tmp/` reports are ignored by Git. No Stage 4 Commit, Push, real API call or deployment occurred.

## Limitations and acceptance boundary

The final explanation is an offline deterministic Mock summary with source-backed structured facts, not a real model's post-tool interpretation. The scenario case verifies analysis of an already published synthetic scenario, not an arbitrary new what-if simulation. These two capabilities remain NOT COVERED for real-model or production use; Stage 4 is accepted only as local integration infrastructure. Additional design and authorization are required before any production Tool Calling.

## Synchronized supplementary validation

Following safe synchronization of the original checkout, six new test methods were added to the existing Stage 4.3 suite (10 → 16). They cover proposed Mock explanation acceptance/rejection, empty/missing/invalid/conflicting tool results, and the parameterized Planning Engine's valid/invalid combinations plus consistency with published synthetic artifacts. `src/ai_copilot/local_tool_gateway.py` and `local_tool_orchestrator.py` were strengthened at the local result/explanation boundary. The six-file Stage 4 Batch remains the only source/test publication scope.

- `.venv312/bin/python -B -m unittest tests.test_stage4_local_e2e -q` → **16 PASS, 0 FAIL**.
- `.venv312/bin/python -B -m unittest tests.test_scenario_generator tests.test_sequential_upgrade -q` → **33 PASS, 0 FAIL**.
- WP4.1 focused re-run: 3 PASS. WP4.2 focused re-run: 8 PASS. These are separate executions; do not add them as distinct regression tests.
- Full relevant regression rerun: `.venv312/bin/python -B -m unittest tests.test_local_tool_contracts tests.test_local_tool_gateway tests.test_stage4_local_e2e tests.test_decision_prep tests.test_decision_controls tests.test_local_validation_runner tests.test_real_token_count tests.test_real_basic_generation tests.test_real_structured_generation tests.test_response_validation_diagnostics tests.test_cloud_credential_provider tests.test_ai_copilot_provider tests.test_stage6_cloud_provider tests.test_cloud_ai_service tests.test_p5_wp4_1_offline_dispatch -q` → **112 PASS, 0 FAIL**.
- Exact staged six-file batch focused rerun: 27 PASS, 0 FAIL.

Dynamic what-if through the Stage 4 AI tool remains **NOT COVERED**, although the underlying Planning Engine has parameterized generation. Real-model post-tool explanation remains **NOT VERIFIED**; all new explanation tests use a scripted offline Mock. See `tmp/STAGE4_VALIDATION_GAP_REPORT.md` for exact evidence and remaining design decisions.
