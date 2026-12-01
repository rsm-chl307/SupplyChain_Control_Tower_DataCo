# Stage 3.2 — Basic Real Generation + Authentication

## Conclusion

**PASS for the authorized local basic Generation validation.** One real `POST /v1/responses` request returned HTTP 200, `status=completed`, exact model `gpt-6-luna`, a nonempty assistant text response, and internally consistent actual token usage. This is a local validation result only; Production Dispatch, Cloud activation, Structured Output and Tool Calling remain unvalidated.

## Repository and preflight

- Branch `main`; HEAD `81ed8e24a4b0ff2a248f0858b9545bed54aa51f1`. Initial Git status: 24 tracked modifications and 67 untracked entries. Existing owner work was preserved. Final status: 24 tracked modifications and 69 untracked entries; the additional entries are the two new source/test files. `tmp/` outputs are ignored by Git.
- Inspected `src/ai_copilot/credential_provider.py`, `decision_controls.py`, `decision_prep.py`, `local_validation_runner.py`, `real_token_count.py`, `provider.py`, `provider_base.py`, `cloud_ai_service.py`, both Stage 3.1 Count Evidence files, and the Stage 1/2 local validation reports.
- Existing Planner Count Evidence: 4,791 tokens, full request SHA-256 `422d8e3dadb410b03fdf53c186743abe36074de550dd6fde18db44e69e9a7422`. Existing Buyer Count Evidence: 4,321 tokens, full request SHA-256 `ebba9591674c98da1bf0c58ff84dea32a9b9f4c1acedac560eba5279b262e953`.
- Stage 3.2 requires ordinary text and a smaller output cap, changing the request. Neither historical Count Evidence was reused. A fresh real Count was obtained for the exact new envelope before Generation.
- The temporary credential was loaded only through `LocalValidationFileCredential`. It was not printed, copied into source, logged, persisted in reports or modified. Authentication was evidenced by the actual successful Generation request; no separate auth-only call was made.
- Existing P5 `REAL_PROVIDER_DISPATCH_LOCKED = True` remained unchanged. The local validation adapter is not wired into P5 Production Dispatch or Cloud UI. Cloud `AI_REAL_PROVIDER_ENABLED` defaults to `False`; Fake Provider remains the default application behavior.

## Implementation changes

| File | Purpose |
|---|---|
| `src/ai_copilot/decision_controls.py` | Added `prepare_basic_text_envelope`, derived from the validated Planner envelope. It fixes `text.format.type=text`, `max_output_tokens=512`, no tools/background/stream/store, and computes new complete-request and Count-projection hashes. The existing strict structured profile remains supported. |
| `src/ai_copilot/real_basic_generation.py` | Added a local one-shot HTTPS adapter for the fixed `/v1/responses` endpoint; exact Count Evidence gating; sanitized HTTP errors; response, text and usage parsing; and dedicated `REAL_API_GENERATION` Evidence with request/response hashes. No retry or P5 dispatch path. |
| `tests/test_real_basic_generation.py` | Added offline Mock Transport tests for basic-text wire, valid response/usage, Mock or stale Count rejection before network, sanitized HTTP errors, incomplete/empty/invalid responses and missing credentials. |
| `tmp/run_real_ai_stage3_2.py` | One-time local runner: prepare one Synthetic Planner envelope, Count it once, then send at most one Generation request. Saves metadata-only Count and Generation Evidence. |

The Generation request used one concise Synthetic Planning risk question. Exact operation: `POST /v1/responses`, model `gpt-6-luna`, `text.format.type=text`, `max_output_tokens=512`, `tools=[]`, `tool_choice=none`, `background=false`, `stream=false`, `store=false`, `truncation=disabled`. The matching Count used `POST /v1/responses/input_tokens` with the same input-bearing fields. These fields and response structure were checked against the [OpenAI Responses API reference](https://developers.openai.com/api/reference/resources/responses/methods/create) and [Input Token Count reference](https://developers.openai.com/api/reference/resources/responses/subresources/input_tokens/methods/count).

## Real API results

| Item | Result |
|---|---|
| Fresh exact Count | HTTP 200; `REAL_API`; **4,504 input tokens**; Request ID `req_fd7f49af0f2e40fda7ae66529766152e` |
| Generation | Exactly **one** real request; HTTP **200**; `status=completed`; returned model exactly `gpt-6-luna` |
| Authentication | **PASS**: the actual authenticated Generation request succeeded; no auth-only request |
| Generation Request ID | `req_2a23926e69aa41dd8bc48574bbe1c1c9` |
| Response ID | `resp_03371d87f851c3c3016b0d3fe9b96c87d08149b5ff85dc38b8` |
| Assistant output | Nonempty ordinary text; 126 characters. Text not copied into this report; SHA-256 `21de85531093cb0bd4e14b3c6e3fd7ccb38b5641d1eee08b90aeb328ff688a9b` |
| Actual usage | **4,504 input; 72 output; 4,576 total**; arithmetic check PASS |
| Available token details | 0 cached input; 4,501 cache-write input; 37 reasoning output tokens. All were reported by the API and within their parent counts. |
| Count vs actual input | Both report 4,504. This is an observation, not Stage 3.6 Usage Reconciliation. |
| Actual billed cost | **UNAVAILABLE**; no billing record or formal cost reconciliation was obtained. No cost value was invented. |

The exact full Request SHA-256 is `327234e6fb3a55d384c9ef17edbeaa7e057517f37cae0108f1ebc2a3f4b1397a`; the Count projection SHA-256 is `3407a374fca0c4be70f51cfb9f8b54d789e6363d70bf26c993615fbc208fe4d8`. Both Evidence files carry matching values. The Generation response body SHA-256 is `ed82ed5b4f157dbb543b19091af9e80e4e55b1371311a9a614ba0126bfef10e3`. Only hashes, IDs, status and usage metadata were saved; the response body and Key were not saved.

## Evidence validation

- Count Evidence: `tmp/REAL_AI_STAGE3_2_COUNT_EVIDENCE.json` (`REAL_API`).
- Generation Evidence: `tmp/REAL_AI_STAGE3_2_GENERATION_EVIDENCE.json` (`REAL_API_GENERATION`).
- `verify_real_count_evidence` validated model, Context ID, both request hashes, Count Request ID, HTTP 200 and positive Count before Generation.
- `verify_real_generation_evidence` validated the exact Request and Count bindings, Generation Request ID, Response ID, HTTP 200, completed status, nonempty output metadata and actual usage arithmetic.
- An `OFFLINE_MOCK` Count cannot pass the Real Count gate; a Mock Generation record cannot pass the dedicated Real Generation Evidence type check. Focused tests observed both boundaries.
- Post-run read-only comparison of saved Evidence: request hashes, Count Request ID and counted input all matched; `total_tokens = input_tokens + output_tokens` passed.

## Tests and limits

- **Before the real request:** 35 relevant offline tests passed, 0 failed.
- **After the real request:** 55 relevant regression tests passed, 0 failed, covering the new adapter, existing Count and Planner/Buyer contracts, Cloud Fake-provider behavior, P5 offline dispatch guards and Synthetic Context lifecycle. Streamlit printed bare-mode/deprecation warnings; tests still passed.
- No Structured Output validation, Tool Calling, Planner/Buyer quality trial, Production Dispatch or Stage 3.6 usage/cost reconciliation was performed. The generated text was checked for presence and structure, not business quality or sentence count.
- No Git Commit, Push, deployment, Cloud or Demo Repository modification, P5 lock change, model fallback, automatic retry or destructive cleanup occurred. The original tracked and untracked work remains intact.
