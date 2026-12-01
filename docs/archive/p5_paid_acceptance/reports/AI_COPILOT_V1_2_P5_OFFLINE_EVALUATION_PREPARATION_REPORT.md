# AI Decision Copilot V1.2 — P5 Offline Model Evaluation Preparation Report

Date: 2026-11-21 UTC. **Status: PASS WITH LIMITATIONS.** This package prepares synthetic, offline evaluation for the Owner's first candidate, **GPT-6 Luna**. It does not evaluate that model's output, enable a production snapshot or authorize a paid call.

## Repository preflight and scope

Original development repository: `/workspace/SupplyChain_Control_Tower_DataCo`; branch `main`; HEAD `6e451b9660dd3be09e632e10ff8698b39a267b07`; index empty. Pre-existing tracked Dashboard/locales/docs and Python-cache edits, plus untracked P1–P4 modules, tests and reports, were present and preserved. HEAD does not contain all current implementation. Only the original development repository was used; no deployment repository was touched. No destructive Git command, commit, push, publication or deployment was performed.

Inspected the current V1.2 design/implementation records, `AI_COPILOT_V1_2_P5_READINESS_REMEDIATION_REPORT.md`, `AI_COPILOT_V1_2_OVERALL_TECHNICAL_SECURITY_REVIEW.md`, `src/ai_copilot/provider.py`, `response_contract.py`, V1.1 Brief workflow/adapter/contract/builder/validation, `src/synthetic_context.py`, the explicit synthetic-only test runner and relevant existing tests. No Provider Adapter, P1 validator, V1.1 trusted Context mechanism, deterministic Planning/KPI/risk logic or deployment code was changed.

## Deliverables and files

Created under `docs/ai_copilot/p5_offline_evaluation/`: `README.md`, `MODEL_COMPATIBILITY.md`, `SYNTHETIC_EVALUATION_CASES.md`, `EVALUATION_RUBRIC.md`, `PAID_ACCEPTANCE_TEST_PLAN.md`, `OWNER_DECISION.md` and versioned `cases.v1.json`. Created `tests/test_p5_offline_evaluation_cases.py` and this report. Modified only `tests/synthetic_only_suite.py` to add an explicit `p5_offline` group; existing groups and tests were preserved. No SDK or dependency was installed.

## GPT-6 Luna compatibility findings

**Verified in source:** `DecisionProvider.execute(ProviderRequest) -> ProviderResult`; explicit `model_snapshot`; canonical Request Digest binds local Brief digest, minimized provider projection/digest, instructions/schema/privacy versions, output/timeout limits and fixed no-store/no-tools/no-stream/no-background/no-retry options. Current builder caps output at 1–2500 tokens, timeout at >0–60 seconds and canonical request at 64 KiB. P1 uses a closed strict schema and independently validates JSON, Brief digest, source refs, exact numeric values, units/grain and free-text quantity flags. Fake Provider is local; `OpenAIResponsesAdapter.execute()` always raises `ProviderBlocked`.

**Not verified for GPT-6 Luna:** documented API model ID, dated snapshot, account entitlement, Responses API availability, strict Structured Outputs subset compatibility, context/output token limits, current price, retention, SDK/runtime response shapes and actual cost/latency. A previous plan describes a different provisional model; it is not evidence about Luna. No internet or live API was used. The Owner's display-name selection is recorded as the **first candidate**, not production activation.

## Synthetic case package and contract verification

`cases.v1.json` contains **8** reviewed selections using only the pinned `examples/planning/synthetic_demo` fixture and existing V1.1 Brief structure. They cover capacity bottleneck, demand surge, capacity disruption, inventory/backlog, explicit service comparison, priority/cohort trade-offs, insufficient root-cause evidence and avoiding a false lost-sales escalation. Each case records exact expected source refs/values, acceptable findings and forbidden conclusions. The comparison cases use the already implemented deterministic `compare_published_results` and an explicit Baseline→Demand_Surge scope; no KPI is recalculated in the package.

The new test constructs a live `ValidatedBrief` for each case, checks `validate_structure`, canonical bytes and digest stability on repeat selection within the same trusted harness, resolves every specified source ref/value through `resolve_source`, validates an exact numerical evidence slot with P1 and confirms an invented value is rejected. The same expected evidence was inspected across separate synthetic harness runs while preparing the manifest. A new harness creates a new temporary Run identity, so **full Brief digests can differ across runs**; future paired inputs must use the same live Brief and reapprove any changed digest. Static JSON files are case definitions, not trusted Brief tokens.

**Coverage limitation:** the pinned fixture's reachable risk summaries are At Risk. EV-08 tests restraint for a zero lost-sales signal inside an otherwise At Risk Brief; it is **not a genuinely low-risk scenario**. The package therefore cannot establish over-escalation performance for full low-risk scenarios. Adding a new trusted low-risk fixture would need separate Owner review rather than altering pinned hashes or fabricating a validated Brief.

## Rubric and future acceptance design

`EVALUATION_RUBRIC.md` proposes a 0–4 scale with evidence accuracy, numerical accuracy and output compliance carrying **60/100** combined points, critical automatic-fail conditions, per-case and eight-case quality gates, N/A handling and two human reviewers. These are evaluation-quality gates, not business KPI thresholds. `HUMAN_REVIEW_REQUIRED`, ambiguous causal/quantitative prose, material recommendations, high advisory severity and missing/conflicting evidence require human review. Structural P1 acceptance is never described as semantic truth proof.

`PAID_ACCEPTANCE_TEST_PLAN.md` specifies future exact Brief/Request Digest checks, separate Owner approval, explicit cost estimate/ceiling, one atomic allowance reservation, strict response/evidence validation, refusal/incomplete/timeout/UNKNOWN handling, no retry, latency/token/charge recording and manual reconciliation. **No part of that plan was executed.** The current P3 ledger grants one paid allowance; one call can only smoke-test one case, not satisfy the eight-case mean or justify model adoption. Any multi-case paid evaluation requires separate Owner authorization, budget and ledger-policy review. `OWNER_DECISION.md` lists these and the unverified model/privacy/price decisions.

## Validation performed

1. `PYTHONDONTWRITEBYTECODE=1 python3 -B -m tests.synthetic_only_suite p5_offline` — **26 passed, 0 failures, 0 errors, 0 skipped** (122.262 seconds). The group explicitly loads `tests.test_p5_offline_evaluation_cases`, `tests.test_ai_copilot_provider`, `tests.test_ai_copilot_response_contract` and `tests.test_ai_brief_workflow`; it does not discover mixed-data tests. Its audit guard rejects USER_DATA-like paths and socket connections and permits only synthetic fixture preparation.
2. `PYTHONDONTWRITEBYTECODE=1 python3 -B -c '...json.loads(cases.v1.json)...ast.parse(test and runner)...'` — **PASS**: version `p5-offline-evaluation-1`, eight unique cases, JSON parse and Python AST parse. The full Brief/schema/ref/slot validation is the 26-case suite above, not this static check.
3. `git diff --check` — **PASS**, exit 0. This covers tracked diffs; the new untracked package was separately parsed and read for consistency.

No real model response, token usage, latency or charge was produced. The test's P1 response object is a deterministic offline contract probe, not a GPT-6 Luna output. No real provider dispatch, API key, external network call or USER_DATA fixture access occurred.

## Remaining uncertainty and Owner decisions

The Owner must verify the official Luna API ID and exact snapshot, supported Responses/strict-schema behavior, account access, price and retention; select an explicit token cap, timeout, pricing basis and maximum cost; approve the exact minimized synthetic transfer and Request Digest; decide whether a single paid smoke test or a separately authorized multi-case study is needed; review the rubric and the missing full low-risk fixture. If Luna fails future accepted criteria, document case-level deficiencies and request Owner review. No automatic switch to a higher-tier model is permitted.

**P5 paid acceptance: NOT AUTHORIZED. P6 deployment: NOT AUTHORIZED.** Production model snapshot and budget remain unset; the adapter remains blocked. No USER_DATA was accessed, no paid API call or charge occurred, and no commit, push or deployment was performed.

## Resume validation — 2026-11-22 UTC

After the interrupted preparation turn, the existing package and report were inspected without recreating or replacing completed deliverables. The explicit `p5_offline` test group was rerun: `PYTHONDONTWRITEBYTECODE=1 python3 -B -m tests.synthetic_only_suite p5_offline` — **26 passed, 0 failures, 0 errors, 0 skipped** (118.320 seconds). The versioned case JSON and both Python test-entry files parsed successfully; the JSON contained eight unique case IDs. No additional application or provider code was changed. The limitations and Owner decisions above remain open.
