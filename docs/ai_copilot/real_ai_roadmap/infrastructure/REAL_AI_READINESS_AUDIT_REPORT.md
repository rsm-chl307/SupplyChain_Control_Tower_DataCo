# Real AI Readiness Audit — 2026-11-30

## Baseline and preservation

- Repository: `/workspace/SupplyChain_Control_Tower_DataCo`; branch `main`; HEAD `81ed8e24a4b0ff2a248f0858b9545bed54aa51f1`.
- Before this task: 22 modified tracked paths and 59 untracked paths. They were left intact. This task only added `src/ai_copilot/decision_prep.py`, `tests/test_decision_prep.py`, and four new `tmp/` reports.
- No Git commit, push, deployment, cloud setting change, credential access, or real API request.

## Execution chain and inventory

| Status | Evidence | Finding |
|---|---|---|
| Implemented | `dashboard/copilot_view.py:344`, `src/ai_brief/workflow.py:24` | UI obtains an issued synthetic Run and calls `prepare_brief`; no Planning run is started by the Brief workflow. |
| Implemented | `src/ai_brief/adapter.py:111`, `src/ai_brief/builder.py:36`, `src/ai_brief/validation.py:36` | Source adapter validates published Run; deterministic builder projects bounded Planning, risk, investigation and comparison views; validator rechecks source hashes and provenance. |
| Implemented | `src/ai_brief/contract.py:1` | Closed Brief schema v1.0, 32 KiB limit, source refs, null value states and versioned definitions. |
| Implemented | `src/ai_copilot/provider_base.py:37`, `src/ai_copilot/response_contract.py:98` | ProviderRequest/Result, Fake Provider, offline adapter and strict response/evidence validation. |
| Implemented | `src/ai_copilot/cloud_question.py:158`, `src/ai_copilot/cloud_ai_service.py:108` | Existing separate Cloud HTTP transport, backend gate, timeout, no-retry behavior, sanitized errors and local usage reservation. These are not modified or activated. |
| Implemented | `src/ai_copilot/provider.py:11`, `dashboard/copilot_view.py:108` | P5 real dispatch lock is `True`; Cloud flag defaults to `False`, selecting Fake Provider. |
| Partially implemented | `src/ai_copilot/decision_prep.py` | Inactive role-specific Context, prompt, response and usage contracts prepared here; no UI or Provider dispatch integration. |
| Documentation only / external | [Official GPT-6 Luna model page](https://developers.openai.com/api/docs/models/gpt-6-luna) | Official model ID shown is `gpt-6-luna`; Owner's exact `gpt6-luna` was not verified as an API ID. No substitution was made. |
| Missing | Existing Planning output contracts | No contracted material/BOM, supplier, purchase order, MOQ, purchase price or procurement lead-time data. Buyer advice must stay at product/inventory risk level. |
| Unable to verify | OpenAI account and Cloud settings | Model entitlement, account access, actual Cloud secrets/flags, actual runtime version and paid token count require separately authorized access; none was attempted. |

## Data contracts and risks

`src/ai_brief/contract.py` and `src/ai_brief/builder.py` bind Run ID, Scenario, horizon, quantity/workload units, demand, inventory, capacity, service, backlog, risk, root-cause view and optional comparison to published artifacts. `src/planning_snapshot.py` has `ABC_Class`, but the validated Brief exposes `Planning_Priority` and not ABC class; the new Context does not fabricate ABC. Planning date is represented by the published horizon and `Finished_At`; no independent forecast timestamp is asserted. Attempt ID and source data version beyond definition/Brief versions are not contracted in the validated Brief. Optional WP1/WP2 sections remain conditional when no explicit selection or comparison exists. Missing metrics remain null with value states.

The major blocker for real activation is the mismatch between the fixed Owner identifier `gpt6-luna` and the official `gpt-6-luna` model ID. The existing P5 provider also pins `gpt-6-luna` with a different 25k/25k profile. These contracts were not changed. The new 8k/2.5k preparation profile is isolated from P5 and the live Cloud path. Offline context size is a byte bound; it does not certify exact input token usage. An authorized future integration needs exact provider-compatible token evidence, a durable spend policy and independent security review before paid use.
