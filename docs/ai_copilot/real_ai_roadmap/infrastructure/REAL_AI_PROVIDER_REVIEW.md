# A1 Provider Integration Review — 2026-11-30

**Scope:** local source and official public API documentation; no key, request, or deployment.

| Severity | Type | Evidence | Finding / disposition |
|---|---|---|---|
| BLOCKER | Confirmed defect | `src/ai_copilot/decision_prep.py:22` | Planner/Buyer preparation pins `gpt6-luna`, contrary to the newly confirmed fixed `gpt-6-luna`. Correct in Phase B. |
| INFORMATIONAL | Verified capability | [GPT-6 Luna model documentation](https://developers.openai.com/api/docs/models/gpt-6-luna) | The exact `gpt-6-luna` ID is documented for Responses, function calling, streaming and structured outputs. Account entitlement and actual runtime compatibility remain unverified without an API call. |
| INFORMATIONAL | Verified architecture | `src/ai_copilot/provider_base.py:37,62,137,146`; `src/ai_copilot/provider.py:11,14` | ProviderRequest/Result and Fake Provider share an interface. P5 real dispatch is locked; one-shot mock route exists. No model fallback in this local adapter. |
| HIGH | Confirmed limitation | `src/ai_copilot/decision_prep.py:126,168`; `src/ai_copilot/cloud_question.py:113,158` | Planner/Buyer prompt/response contract is offline only and not integrated with a Provider. Existing Cloud question route uses a different Brief/response contract and 500 output-token cap. Integration and independent review precede paid use. |
| MEDIUM | Confirmed limitation | `src/ai_copilot/cloud_question.py:74-91,168-250` | Cloud transport uses fixed HTTPS endpoint, ten-second timeout, no retry or redirect; no official SDK dependency. P5 adapter is separate and locked. Do not rewrite the published Cloud architecture as part of local preparation. |
| INFORMATIONAL | Verified control | `src/ai_copilot/provider_base.py:20-33,168-200` | Tool list is empty, `tool_choice=none`, streaming/background/storage disabled. No tool arguments are executed. This is the supported non-executing Decision Copilot design. |
| MEDIUM | Confirmed limitation | `src/ai_copilot/decision_prep.py:183`; `src/ai_copilot/response_contract.py:98` | New response schema binds IDs and source refs but does not verify free-text numerical claims; existing P1 validator is stricter. Retain offline status and document human review. |

**Conclusion:** model/endpoint feature compatibility is documented; account access is NOT VERIFIED. Fixed ID correction is in scope. Provider dispatch integration, SDK substitution and active Cloud route changes are excluded from Phase B.
