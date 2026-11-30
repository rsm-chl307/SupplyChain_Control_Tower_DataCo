# Stage 3.3 — Real Structured Output Validation

## Conclusion

**FAIL — full local Structured Output validation did not pass.** The exact structured request was counted successfully, and the single real Generation call returned HTTP 200 with an accepted fixed model, completed response, nonempty assistant output, parseable JSON, and structurally valid usage. The existing `validate_response` rejected that JSON. No successful `REAL_API_STRUCTURED_GENERATION` Evidence was issued, and no retry was made.

## Baseline and preflight

- Repository `main`, HEAD `81ed8e24a4b0ff2a248f0858b9545bed54aa51f1`. Initial Git status: 24 tracked modifications, 69 untracked entries. Final status: 24 tracked modifications, 71 untracked entries. All pre-existing owner work was preserved.
- Inspected `decision_controls.py`, `real_basic_generation.py`, `real_token_count.py`, `credential_provider.py`, `decision_prep.py`, the Stage 3.2 runner/report and Evidence. Existing P5 dispatch and Cloud default behavior were also checked.
- The Stage 3.2 Count SHA-256 was `3407a374fca0c4be70f51cfb9f8b54d789e6363d70bf26c993615fbc208fe4d8`; the new structured Count projection SHA-256 is `85b3991057f776d42440c50aa6e62e8fdc95cb5bf409e744f3b9b0ce3b63b768`. Stage 3.2 Evidence was not reused.
- The existing API Schema derives from the complete local `RESPONSE_SCHEMA`: `const` is represented as one-value `enum`, and `uniqueItems` is omitted from the API copy. The complete local Schema still checks these rules, required fields, types, source references, Run/Scenario/Context IDs, and narrative constraints. No second independent Schema was introduced.
- Official references checked: [Structured Outputs guide](https://developers.openai.com/api/docs/guides/structured-outputs), [Responses Create API](https://developers.openai.com/api/reference/resources/responses/methods/create), and [Input Token Count API](https://developers.openai.com/api/reference/resources/responses/subresources/input_tokens/methods/count).

## Implementation changes

| File | Change |
|---|---|
| `src/ai_copilot/real_basic_generation.py` | Generalized the existing successful-response usage cap check to the exact envelope's output cap, preserving the Stage 3.2 basic-text cap. |
| `src/ai_copilot/real_structured_generation.py` | Added a one-shot structured validation layer using the existing HTTPS transport and Count gate. It classifies refusal, incomplete, empty and invalid JSON; invokes the complete local `validate_response`; and issues a distinct Evidence type only on full success. |
| `tests/test_real_structured_generation.py` | Added offline tests for API Schema transformation, intact local Schema validation, Count binding, Mock/Real separation, refusal, incomplete/empty/invalid JSON, local validation failure and sanitized HTTP errors. |
| `tmp/run_real_ai_stage3_3.py` | One-time runner for one exact structured Count and at most one structured Generation request. |

## Exact real request and result

- One Synthetic Baseline Planner Context, one concise evidence-based risk question.
- Count endpoint: `POST /v1/responses/input_tokens`. Generation endpoint: `POST /v1/responses`.
- Fixed model `gpt-6-luna`; `text.format.type=json_schema`; `strict=true`; `max_output_tokens=2500`; `tools=[]`; `tool_choice=none`; `background=false`; `stream=false`; `store=false`; `truncation=disabled`. No fallback or Tool Calling.
- Credential loaded only through `LocalValidationFileCredential`; Key not printed, logged, saved or changed.

| Check | Actual result |
|---|---|
| Fresh exact Count | HTTP 200; `REAL_API`; **4,865 input tokens**; Count Request ID `req_39e2e94f8c5c47fca675ed49e9437bad` |
| Complete Request SHA-256 | `a6d315a73cbdd9237d36fb77331e88bc551f6b5b52fb9ba2cd144534c720c36b` |
| Count projection SHA-256 | `85b3991057f776d42440c50aa6e62e8fdc95cb5bf409e744f3b9b0ce3b63b768` |
| Generation | Exactly one real POST; **HTTP 200**; Generation Request ID `req_c7ddd70a868146e89a4eef5d68844fa5` |
| Outer response | Existing parser accepted `status=completed`, exact model `gpt-6-luna`, Response ID presence, nonempty assistant output and internally consistent usage structure. The Response ID and usage values were not retained after the later local validation failure. |
| JSON parsing | **PASS**: assistant text was a JSON object. |
| Complete local `RESPONSE_SCHEMA` and provenance validation | **FAIL**: `validate_response` raised `PreparationRejected`; exported safe code `STRUCTURED_LOCAL_VALIDATION_FAILED`. The exact rejected field/rule is unavailable because raw response content and detailed validation errors were deliberately not persisted. |
| Successful Structured Evidence | **NOT ISSUED**. The requested structured Evidence path contains an explicit failure-attempt record, never a PASS record. |
| Actual token usage values / billed cost | **UNAVAILABLE** for this failed attempt; no values were invented. |

The Count Evidence is in `tmp/REAL_AI_STAGE3_3_COUNT_EVIDENCE.json`. `tmp/REAL_AI_STAGE3_3_STRUCTURED_EVIDENCE.json` is marked `FAILED_VALIDATION_ATTEMPT_ONLY`; it records safe request metadata and has null response fingerprint, Response ID and usage. It must not be accepted as Real Structured Generation Evidence. Neither raw response content nor API Key was saved.

## Tests and security

- Before the real requests: **40 offline tests PASS, 0 FAIL**.
- After the real requests: **60 relevant regression tests PASS, 0 FAIL**, including Stage 3.2, Count, Planner/Buyer contract, Cloud Fake-provider, P5 offline dispatch and Synthetic Context tests. Bare Streamlit warnings were observed, without test failure.
- Mock Count and stale Count Evidence are rejected before network; Mock or basic-text Generation Evidence cannot pass the structured Evidence type gate. No successful Structured Evidence exists from this run.
- P5 `REAL_PROVIDER_DISPATCH_LOCKED = True` remained unchanged; Fake Provider remains the application default and `AI_REAL_PROVIDER_ENABLED` defaults to `False`.
- No Production Dispatch, Cloud deployment, Tool Calling, model change, automatic retry, Commit, Push or destructive worktree operation occurred. Stage 3.4 and later stages were not started.

## Limitation and stop point

The real API accepted the strict request and returned JSON, but the application rejected the output. Because the detailed local validation failure was not captured in a safe category and the raw response was not retained, this attempt cannot establish which local constraint failed. A future separately authorized diagnostic can classify the local validator failure without exposing raw output, then decide on any correction and new Count/Generation authorization. This task stops here for Owner review.
