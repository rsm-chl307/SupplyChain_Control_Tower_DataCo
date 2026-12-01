# A4 Real AI Security Boundary Review — 2026-11-30

| Severity | Type | Evidence | Finding / disposition |
|---|---|---|---|
| INFORMATIONAL | Verified control | `dashboard/copilot_view.py:106-114`; `src/ai_copilot/provider.py:11,29` | Fake Provider is default for Cloud UI; P5 local real dispatch lock is `True`. These are separate execution paths and remain untouched. |
| HIGH | Confirmed limitation | `src/ai_copilot/decision_prep.py:126-249` | Inactive preparation functions can accept caller-supplied Context/usage without a complete tamper-evident admission contract. Bind request, exact count, role and response to an issued Brief and fail closed. |
| INFORMATIONAL | Verified controls | `src/ai_brief/validation.py:10-79`; `src/ai_copilot/decision_prep.py:47-163` | Brief revalidates published source hashes. Planner/Buyer section allowlists differ; Buyer lacks scenario comparison and explicitly discloses missing procurement data. |
| INFORMATIONAL | Verified controls | `src/ai_copilot/provider_base.py:20-33`; `src/ai_copilot/cloud_question.py:79-91` | Provider tools are disabled and no executable business action interface exists. HTTPS transport is fixed, one shot, non-redirecting. |
| MEDIUM | Confirmed limitation | `src/ai_copilot/decision_prep.py:183-213` | Response validation checks structure and evidence IDs but not narrative truth; human review remains required. Malformed/duplicate JSON and unknown refs are rejected. |
| INFORMATIONAL | Verified controls | `src/ai_copilot/credential_provider.py:13-43`; `src/ai_copilot/cloud_ai_service.py:191-205` | Cloud key is requested only at dispatch, with sanitized failure categories; logs emit codes rather than key values. No key value was accessed in this review. |
| HIGH | Potential risk | `dashboard/copilot_view.py:108`; `src/ai_copilot/cloud_question.py:168` | Existing Cloud route can use real transport when separately configured with `AI_REAL_PROVIDER_ENABLED=True` and access/price settings. It does **not** pass through the P5 lock; this is a distinct previously implemented Cloud route. It remains disabled by default, but configuration alone is a separate activation surface requiring owner/governance review before any Cloud release. No Cloud code or settings are changed here. |

**Conclusion:** the local preparation module cannot dispatch. Cloud/P5 security scopes must remain distinct and explicitly reviewed before future activation. This phase will add only offline fail-closed admission and sanitized accounting; it will not alter passwords, credentials, published Demo or Cloud settings.
