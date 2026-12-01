# Real AI Infrastructure Implementation — 2026-11-30

## Scope and changes

| File | Change | Purpose |
|---|---|---|
| `src/ai_copilot/decision_prep.py` | Created | Inactive, deterministic Planner/Buyer Context profile over issued `ValidatedBrief`; versioned prompt and response contract; offline access and token caps; sanitized usage/cost estimate interface. No network, SDK client, secret lookup or dispatch. |
| `tests/test_decision_prep.py` | Created | Synthetic-only Context, traceability, stale/missing input, role boundary, response evidence, lock, Fake Provider, token/cost tests. |
| `tmp/REAL_AI_READINESS_AUDIT_REPORT.md` | Created | Architecture and data evidence inventory. |
| `tmp/PLANNING_CONTEXT_SCHEMA_DESIGN.md` | Created | Schema mapping, lineage, validation and profiles. |
| `tmp/REAL_AI_NEXT_PHASE_PLAN.md` | Created | Model compatibility, approval and later acceptance gates. |
| This file | Created | Implementation and test record. |

No existing source, test or configuration file was modified. The original 22 modified tracked files and 59 untracked entries were preserved. Existing P5 modules, Planning/WP1/WP2 logic, Demo release and Cloud settings were untouched.

## Decisions and limitations

- Reuse the existing Brief as the canonical Planning output contract. No new Planning data source, KPI formula, allocation rule or Planning execution path was introduced.
- The Context is synthetic-only and is revalidated against the issued Brief before prompt preparation. Records retain value states and evidence refs. It does not infer missing values or claim material/supplier facts.
- `gpt6-luna` is pinned as the Owner-selected preparation value. The official model page documents `gpt-6-luna`; compatibility of the exact Owner string remains unresolved. The new module cannot dispatch and makes no API call.
- The preexisting `DecisionProvider`, `FakeProvider`, P5 lock, Cloud question/provider and response validator remain the provider infrastructure. No new SDK dependency or active provider route was added; that would require separate integration/security review given the model mismatch and approved Cloud/P5 boundaries.
- The 8,000/2,500 token caps are contract checks for supplied counts. Exact preflight token counting and durable budget enforcement are **not implemented** here. The Context has a 32 KiB byte bound, which is not an 8,000-token proof. Cost estimates require caller-supplied nonnegative prices; no budget or prices were guessed.
- The new closed response schema validates structure, context identity and evidence reference IDs. It cannot alone prove natural-language factual accuracy or verify numerical prose; future integration must combine it with existing stricter response validation and human review.
- The preparation module does not read a key. Existing `StreamlitSecretsCredential` and Cloud provider are server-side interfaces, covered by existing mock tests. Missing key, timeout, error and no-retry behavior were tested without real access.

## Offline verification

| Command | Result |
|---|---|
| `.venv312/bin/python -B -m unittest tests.test_decision_prep -q` | 7 tests, PASS. |
| `.venv312/bin/python -B -m unittest tests.test_ai_brief_contract tests.test_ai_brief_validation tests.test_ai_copilot_response_contract tests.test_ai_copilot_execution_gate tests.test_cloud_ai_service tests.test_stage6_cloud_provider -q` | 63 tests, PASS. |

The existing suite emitted expected mock provider failure categories and Streamlit deprecation/runtime warnings. There were no test failures. No paid or real API call was made. Cloud and Demo Repository were not accessed or modified.

## Remaining blockers

1. Resolve exact fixed model ID/entitlement and review whether the new role contract should use a distinct provider profile.
2. Define exact input-token evidence and Owner cost policy before any paid dispatch.
3. Independent integration/security review and later explicit authorization are required before local or Cloud activation.
