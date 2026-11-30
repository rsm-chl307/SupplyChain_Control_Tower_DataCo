# Phase B Infrastructure Hardening — 2026-11-30

## Scope and implementation

All changes are in the **inactive** Planner/Buyer preparation path. No existing Planning, WP1/WP2, P5, Cloud or Demo source was changed.

| Work package | Changes | Validation |
|---|---|---|
| B1 Provider | `src/ai_copilot/decision_prep.py`: corrected fixed model from obsolete `gpt6-luna` to Owner-confirmed `gpt-6-luna`. `src/ai_copilot/decision_controls.py`: canonical Responses-style request envelope, fixed model, no tool calls, no streaming/background/store, no fallback, fixed 2,500 output cap. | Unit tests assert fixed model and reject tool/history additions and tampered wire. No provider execution method exists. |
| B2 Token | Complete offline prompt, role instructions, question, Planning Context, evidence list and response schema are serialized into a hash-bound request. Count projection includes all supported model input components and explicitly empty tools. Mock count evidence must match exact projection digest and 8,000 cap. Missing/stale/untrusted evidence is rejected. | Unit tests cover over-cap, stale digest, mutated wire, unsupported tool/history and count/generation mismatch. Real exact count remains externally blocked until a trusted count endpoint call is separately authorized. |
| B3 Cost | Verified 2026-11-30 Standard Luna text rates from [official model page](https://developers.openai.com/api/docs/models/gpt-6-luna): USD 0.10/1M input and USD 0.50/1M output. Decimal policy rejects unknown model/tier/rates. SQLite `BEGIN IMMEDIATE` mock reservations enforce explicitly supplied per-request/task/session/aggregate caps, with aggregate no greater than the future US$1 ceiling. Successful usage reconciles actual cost; missing usage keeps reservation; output overrun or input count mismatch freezes new reservations. | Unit tests cover available/exhausted budget, concurrency, duplicate request, missing usage, overrun, invalid pricing and exact Decimal arithmetic. No dollar amount was spent. |
| B4 Security | Response validation now requires an issued Brief and re-derives the Context, rejects changed role/Context, missing Buyer data limitations and unstructured numerical prose. Accounting DB stores only request/context identities, digests, counts and USD figures, not prompt/credential text. | Unit tests cover role isolation, malformed response, unknown evidence, omitted limitations, numeric prose, locked provider, Fake default, sanitized store. Existing Cloud/P5 mock tests cover missing key, timeout and provider errors. |

## Architecture and limits

`prepare_envelope` and `OfflineBudgetGate` are **simulation and preparation interfaces only**. They never construct a client, load a Secret or return a real-dispatch permit. `TokenCountEvidence.source` must be `OFFLINE_MOCK`; a real endpoint result is deliberately rejected. Therefore the tests demonstrate request binding and budget arithmetic, not model-specific exact counting or paid-provider compatibility. The existing P5 count evidence and 25k profile remain separate; no P5 lock or ledger was modified.

The cost policy covers Standard text tokens with tools disabled and no special service tier. Cached input is conservatively charged at the full input rate; cache writes, regional premiums and tool charges are not supported by this profile. Any future non-Standard policy requires separate review. The offline response schema's compatibility with OpenAI strict Structured Outputs has not been verified by an API call. Account entitlement, exact Count endpoint behavior and actual billing remain NOT VERIFIED.

The prior `tmp/REAL_AI_INFRASTRUCTURE_IMPLEMENTATION_REPORT.md` is a historical baseline; its earlier `gpt6-luna` statement is superseded by this report and the current source.

## Files changed and created

- Modified prior untracked preparation file: `src/ai_copilot/decision_prep.py`.
- Modified prior untracked test: `tests/test_decision_prep.py`.
- Created: `src/ai_copilot/decision_controls.py`, `tests/test_decision_controls.py`.
- Created seven Phase A/B reports under `tmp/`.

The final test totals and Git status are recorded in `REAL_AI_PHASE_A_B_ACCEPTANCE_REPORT.md`.
