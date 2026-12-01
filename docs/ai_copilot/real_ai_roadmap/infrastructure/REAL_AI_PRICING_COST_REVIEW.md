# A3 Pricing and Cost Cap Review — 2026-11-30

| Severity | Type | Evidence | Finding / disposition |
|---|---|---|---|
| INFORMATIONAL | Official source | [GPT-6 Luna model pricing](https://developers.openai.com/api/docs/models/gpt-6-luna), checked 2026-11-30 | Standard text rates shown: USD 0.10 / 1M input tokens, USD 0.50 / 1M output; cached input USD 0.01 and cache-write USD 0.125. Other service tiers, regional processing and tool calls have distinct costs. No tool use or special tier is authorized for this preparation profile. Verify again before paid use. |
| HIGH | Confirmed limitation | `src/ai_copilot/decision_prep.py:231-249` | Current cost estimate takes arbitrary supplied prices; no source/tier metadata, reservation, concurrency guard, aggregate cap or reconciliation. Add a disabled offline Standard-text-only policy and reservation ledger. |
| HIGH | Confirmed limitation | `src/ai_copilot/cloud_ai_service.py:51-80,170-190` | Cloud process-local session reservation uses input **bytes** as if tokens; it is not a verified dollar cap. Existing Cloud path is outside this local paid-validation profile. |
| INFORMATIONAL | Separate policy | `src/ai_copilot/eight_call_campaign.py:31-105` | Existing P5 eight-case policy uses a different profile and ceiling; do not merge it with this phase's future US$1 ceiling or modify its ledger. |
| BLOCKER | Future gate | Owner instruction | The US$1 ceiling is a future initial-validation limit, not authority to spend. A durable aggregate gate, exact count, current pricing verification, and later Owner paid authorization are required. This phase can implement offline reservation logic but must leave real dispatch disabled. |

**Method:** Decimal USD accounting; reserve at the full 2,500 output-token cap and exact 8,000-or-less input count. Reject unknown model, tier, price, tool cost, invalid usage and missing usage. Never refund an uncertain outcome. An actual reported overrun must be recorded explicitly and freeze further admissions. The offline implementation will not infer a billed amount from unavailable usage.
