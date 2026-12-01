# Stage 6 offline implementation and validation — 2026-12-01

## Baseline and authorization

Owner authorized Stage 6 planning and all safe offline work after formal Stage 5 acceptance and GitHub publication. Stage 5 publication is `64ca69a7f20903dfcfbff5ce8918054e2f8f08a0` on remote `main`, independently verified. The original dirty checkout remains on Stage 4 `f6e0bf70910540f318ad20ec89337d48e209c5b7`; it was not reset, cleaned or fast-forwarded. Stage 6 changes are uncommitted. The detailed plan is `STAGE6_IMPLEMENTATION_PLAN.md`.

## WP6.1 — local Responses selection contract

Added `src/ai_copilot/stage6_local_validation.py` with a fixed `gpt-6-luna` selection request, role-filtered local tool definitions, 8,000 input and 2,500 output caps, `parallel_tool_calls=false`, no store/background/stream, canonical full-request and Count-projection hashes, isolated `OFFLINE_MOCK` Count evidence, strict response/usage checks and sanitized error codes. At most one tool call or one no-tool assistant message is accepted. The module contains no credential loader invocation or network transport. Initial focused run: 5 PASS, 0 FAIL.

## WP6.2 — bounded two-turn local loop

Extracted Stage 4's existing exact source-fact explanation validator into `validate_tool_explanation` without relaxing its contract. The local loop parses the first Responses output, executes one approved call via `LocalPlanningToolGateway`, preserves model output items including reasoning, appends a `call_id`-matched `function_call_output`, constructs a separately fingerprinted and counted second request with `tools=[]` and `tool_choice=none`, then validates a strict JSON explanation against actual source-backed facts. Fabricated metrics, mismatched call IDs, stale/mock-as-real Count evidence, malformed/extra output and missing second Count fail closed. Offline turn evidence records hashes, IDs, usage, tool result hashes and zero retries; it is explicitly `OFFLINE_MOCK` and cannot be presented as real evidence. One earlier WP6.1+Stage 4 check ran 21 PASS. Further targeted/regression tests were initiated and their final results are recorded below.

## WP6.3 — bounded synthetic what-if

Added a Planner-only `simulate_synthetic_what_if` contract and `src/ai_copilot/local_whatif.py`. Local argument bounds are P1, demand multiplier 1.0–1.2, capacity multiplier 0.8–1.0. The API-facing tool schema omits unsupported numeric bound keywords while local JSON Schema validation enforces the bounds before Gateway execution. The Gateway requires Baseline synthetic context and rechecks the result against a second in-memory computation. The simulator reads only verified `SyntheticHarness.snapshot` bytes, runs existing `generate_sequential_scenarios`, `simulate_sequential`, `validate_sequential_results` and `calculate_sequential_kpis`, returns four authoritative scenario-level KPI fields, source SHA-256 aggregate, input parameters and `SIMULATED_NOT_PUBLISHED`. It does not write or publish a Run. An initial manual P1/1.1/0.9 execution returned a validated simulated result; this is not real-model evidence.

During development, the first simulation attempt failed source validation because a published capacity result table included post-execution columns. The input projection was corrected to the five original capacity baseline columns. No Planning Engine formula or business rule was modified. Existing Stage 4 registry expectation test was updated to include the newly authorized Planner-only tool, without deleting or relaxing role/argument tests.

## WP6.4 — offline regression and live boundary

The local Stage 6 path composes the same validated Brief, Context, Stage 4 Gateway, role policy and exact result presentation contract used by Stage 5. It does not enable a Streamlit real-model route. Full real-model selection, execution feedback, post-tool interpretation and App/Browser behavior remain **NOT PERFORMED**. A later local live test requires a separate Owner authorization; its exact proposed ceiling and cost assumptions are in `STAGE6_OWNER_ACTION_REQUIRED.md`. Stage 7/8 work was not started.

## Exact Stage 6 file scope

| Path | Change |
|---|---|
| `src/ai_copilot/stage6_local_validation.py` | New isolated local request/Count/response/loop and mock evidence code. |
| `src/ai_copilot/local_whatif.py` | New in-memory synthetic scenario adapter over existing Planning functions. |
| `src/ai_copilot/local_tool_contracts.py` | Add one bounded Planner-only tool; local numeric bounds remain enforced. |
| `src/ai_copilot/local_tool_gateway.py` | Route the one new tool and independently recompute its source-backed result. |
| `src/ai_copilot/local_tool_orchestrator.py` | Extract existing Stage 4 exact-fact explanation validation for reuse. |
| `tests/test_stage6_local_validation.py` | New offline selection/loop/what-if/negative tests. |
| `tests/test_local_tool_contracts.py` | Update the exact Planner registry expectation for the new tool. |
| `docs/scenario_planning/project_journal.md` | Append Stage 6 authorization and offline progress only. |
| `docs/ai_copilot/real_ai_roadmap/stage_6/history/*.md` | Plan, execution and Owner-action records; ignored temporary reports, not published. |

No other source or test path was intentionally modified in Stage 6. Original worktree items outside this list are pre-existing user changes.

## Test status

| Command | Observed result |
|---|---|
| `.venv312/bin/python -B -m unittest tests.test_stage6_local_validation -q` (WP6.1 gate) | 5 PASS, 0 FAIL |
| `.venv312/bin/python -B -m unittest tests.test_stage6_local_validation tests.test_stage4_local_e2e -q` (WP6.2 initial gate) | 21 PASS, 0 FAIL |
| `.venv312/bin/python -B -m unittest tests.test_stage6_local_validation tests.test_local_tool_contracts tests.test_local_tool_gateway tests.test_stage4_local_e2e -q` (WP6.3 and Stage 4 regression) | 37 PASS, 0 FAIL, after updating the registry expectation for the authorized new tool |
| `.venv312/bin/python -B -m unittest tests.test_stage6_local_validation -q` (final focused) | 11 PASS, 0 FAIL |
| `.venv312/bin/python -B -m unittest tests.test_stage6_local_validation.Stage6LocalRequestTests.test_bounded_whatif_uses_engine_and_is_planner_only -q` (published Combined Stress KPI oracle added after final focused run) | 1 PASS, 0 FAIL |
| `.venv312/bin/python -B -m unittest tests.test_phase1_risks tests.test_planning_risk tests.test_scenario_generator tests.test_scenario_comparison tests.test_comparison_acceptance tests.test_ai_copilot_response_contract tests.test_decision_prep -q` | 117 PASS, 0 FAIL |
| `.venv312/bin/python -B -m unittest tests.test_stage5_copilot_product_ui tests.test_stage5_offline_tool_bridge tests.test_stage4_cloud_ai_ui -q` | 14 PASS, 0 FAIL |
| `.venv312/bin/python -B -m unittest tests.test_ai_copilot_provider tests.test_decision_controls tests.test_local_validation_runner tests.test_stage6_cloud_provider tests.test_p5_paid_readiness_adapter -q` | 39 PASS, 0 FAIL |

These commands total 245 test executions with overlap; they do not represent 245 distinct tests. One initial 37-test attempt failed a Stage 4 registry list expectation after the new tool was added. The expectation was updated to include the authorized Planner-only tool; the same command then passed 37/37. The final what-if oracle compares the new simulation's four KPIs with the published `Combined_Stress` scenario for the equivalent 1.1 demand/0.8 capacity inputs, within numeric tolerance. The unmodified Planning/Provider/Stage5 suites passed as shown. Browser, Cloud and real-model tests were NOT PERFORMED.

## Safety and preservation

No Owner credential file or live key was read, modified or printed; credential-related tests used existing offline mocks/fixtures only. No real API call, production dispatch, Cloud operation, Git commit or Git push occurred during Stage 6. `src/ai_copilot/provider.py` retains `REAL_PROVIDER_DISPATCH_LOCKED=True`; the production request builder retains `tools=[]` and `tool_choice=none`, and the Cloud/App configuration retains Fake default with `AI_REAL_PROVIDER_ENABLED=False`. No Planning Core, WP1 or WP2 business logic was modified. Of the 85 paths in the pre-publication preservation manifest, 83 remained byte/mode-identical; the two excluded paths are this task's authorized edits to the project journal and local tool orchestrator. Existing unrelated dirty and untracked user work remains in place. Stage 8 is the final roadmap boundary.

Final local Git status: `main` HEAD `f6e0bf70910540f318ad20ec89337d48e209c5b7`, `origin/main` at the verified Stage 5 publication `64ca69a7f20903dfcfbff5ce8918054e2f8f08a0`; 27 modified tracked and 64 untracked status entries, zero staged. This is the initial 24/61 status plus three newly modified tracked and three newly untracked Stage 6 code/test paths. `git diff --check` passed. The original dirty checkout was intentionally not synchronized after publication because preserving unrelated work took precedence; a later Git publication requires deliberate isolated staging/synchronization.
