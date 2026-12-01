# Stage 3.3-E — Real Structured Output Revalidation

**Latest targeted continuation (R2): PASS.** Owner changed the output ceiling to 2,500 tokens. Credential Preflight, one fresh real Count, one conditional real Structured Generation, and complete local validation passed. See the final R2 section. Earlier HTTP 401 and 10,000-token blocker sections are historical.

## Conclusion

**FAIL / BLOCKED AT COUNT.** The one authorized fresh real Count request returned **HTTP 401** with safe provider `error.code=token_invalidated`. OpenAI Request ID: `req_0811b9bacf2e495da098df10d9885978`. `error.type` and `error.param` were unavailable. No valid `REAL_API` Count Evidence was issued. The Generation gate stayed closed: **zero Structured Generation requests**, no JSON output, no local schema validation result, and no actual Generation usage. No retry or additional diagnostic API call occurred.

## Preflight

- Repository: `main`, HEAD `81ed8e24a4b0ff2a248f0858b9545bed54aa51f1`. Initial Git status: 24 tracked modifications, 72 untracked entries. Final status remained 24 / 72; existing work was preserved.
- Inspected the Stage 3.3-D report and implementation, `decision_prep.py`, `decision_controls.py`, `real_structured_generation.py`, `real_token_count.py`, `credential_provider.py`, Stage 3.3 Count/failed-attempt Evidence, and Stage 3.2 implementation and tests.
- The Stage 3.3-D revised `SYSTEM_PROMPT` is active. The complete local `RESPONSE_SCHEMA` retains required fields, fixed response version, `uniqueItems`, types, source-reference and identity checks, Buyer limitations, and numeric narrative review. The API envelope derives a compatible copy without `const` and `uniqueItems`; full local validation was not weakened.
- The fixed model remains exactly `gpt-6-luna`. Cloud `AI_REAL_PROVIDER_ENABLED` still defaults to `False`, Fake Provider remains the application default, and P5 `REAL_PROVIDER_DISPATCH_LOCKED = True` remains unchanged.
- The temporary credential was accessed only inside `LocalValidationFileCredential` during the authorized Count attempt. It was not printed, copied into the repository, logged, or modified. No direct credential inspection was performed.
- Official request references reviewed: [Responses Count API](https://developers.openai.com/api/reference/resources/responses/subresources/input_tokens/methods/count), [Responses Create API](https://developers.openai.com/api/reference/resources/responses/methods/create), and [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs).

## Exact request preparation and API result

- Prepared one Synthetic Baseline Planner Context and one strict Structured Output envelope using the corrected prompt and existing `prepare_envelope` path. Fixed model `gpt-6-luna`; `text.format.type=json_schema`; `strict=true`; output cap 2,500; `tools=[]`; `tool_choice=none`; `background=false`; `stream=false`; `store=false`; `truncation=disabled`.
- `validated_count_wire` passed locally before the API attempt. The prepared envelope was checked to differ from both Stage 3.2 and Stage 3.3 historical Count request SHA-256 values. No historical Count Evidence was reused.
- **Exactly one** `POST /v1/responses/input_tokens` was attempted. Response: HTTP **401**, Request ID `req_0811b9bacf2e495da098df10d9885978`, `error.code=token_invalidated`, `error.type=unavailable`, `error.param=unavailable`. This is an authentication rejection. The API returned no valid input-token count.
- Because Count failed, **no** `POST /v1/responses` request was made. Structured response status, Response ID, JSON parsing, full local `validate_response`, actual input/output/total usage, and Structured Output compatibility are **NOT TESTED** in this run.
- The one-time runner did not persist the exact Request or Count projection SHA-256 when the API rejected Count. Their values for this failed attempt are **unavailable**; they were not reconstructed from a new Synthetic Run or invented. This limits retrospective request binding for the failed attempt, while no successful Evidence exists to bind.

## Evidence files

| Path | Status |
|---|---|
| `tmp/REAL_AI_STAGE3_3E_COUNT_EVIDENCE.json` | `FAILED_COUNT_ATTEMPT_ONLY`; safe HTTP/error metadata; `successful_count_evidence=false`. **Not** valid `REAL_API` Count Evidence. |
| `tmp/REAL_AI_STAGE3_3E_STRUCTURED_EVIDENCE.json` | `GENERATION_NOT_EXECUTED`; `successful_structured_evidence=false`; no Response ID or usage. **Not** successful Structured Evidence. |

No Mock or historical Evidence was substituted. The successful Structured Evidence verifier was never reached in this live attempt because the Count gate rejected it.

## Tests and validation

- Before Count: focused offline suites for diagnostics, structured generation, Count, basic generation and Planner/Buyer contracts → **31 PASS, 0 FAIL**.
- After the stopped live attempt: relevant regression suite covering Stage 3.1 Count, Stage 3.2 basic Generation, Stage 3.3 structured adapter, diagnostics, Planner/Buyer contracts, Credential handling, Cloud Fake-provider behavior, P5 offline dispatch and Synthetic Context lifecycle → **75 PASS, 0 FAIL**. Streamlit emitted bare-mode/deprecation warnings without failures.
- Offline tests prove local guards and parser behavior only. They do **not** convert this HTTP 401 attempt into a real Structured Output PASS.

## Blocker and stop point

The temporary token was reported invalidated by the Count API. The Owner must resolve the credential through the established local credential-file process; no Key should be pasted into chat. Any further Count or Generation attempt needs separate authorization because the one Count authorized for Stage 3.3-E has been consumed. A fresh exact Count is necessary before any later Generation.

No source code, tests, P5 lock, fixed model, credential file, Cloud configuration or Demo Repository was modified. Only the one-time `tmp/run_real_ai_stage3_3e.py` and this stage's metadata-only failure artifacts/report were created. No Commit, Push, deployment, reset, clean or worktree overwrite occurred. Work stops here for Owner review.

---

## Targeted continuation after replacement Credential — latest result

**Current conclusion: BLOCKED BEFORE API.** This section records the renewed, targeted Stage 3.3-E authorization. The earlier HTTP 401 and its two failed-attempt JSON records above are historical; they are **not** results from this continuation.

### Credential Preflight

- Executed the existing `LocalValidationFileCredential` against `/root/.config/pc-validation/openai_api_key` in a local Python 3.12 process. Result: **PASS**. The loader accepted the replacement file.
- The Key value was neither printed nor copied to a file, log, prompt or report, and the Credential file was not modified. Local acceptance does **not** prove that the OpenAI API will accept the replacement Key; no API request was made.

### Exact-request blocker

- The renewed authorization requires `max_output_tokens=10000` for the single structured request, while retaining the 8,000 input cap.
- Current `src/ai_copilot/decision_prep.py` defines `MAX_OUTPUT_TOKENS = 2500`.
- `src/ai_copilot/decision_controls.py::prepare_envelope` sets the full request to that 2,500 value, and `validated_count_wire` accepts only that structured profile (or the 512-token basic-text profile).
- `src/ai_copilot/real_structured_generation.py::_verify_structured_request` requires `envelope.max_output_tokens == MAX_OUTPUT_TOKENS`.
- Existing `tmp/run_real_ai_stage3_3e.py` also stops if the configured or prepared output cap exceeds 2,500. A 10,000-token envelope would therefore fail local preflight and could not produce valid exact Count Evidence through the approved path.
- Reaching 10,000 would require changes to multiple source safety gates and the runner. The renewed instruction explicitly says to **stop and report** when a blocker requires source modification. No runtime monkeypatch, manual payload substitution or bypass was used.

### Current request, validation and Evidence status

| Item | This continuation |
|---|---|
| Replacement Credential Loader Preflight | **PASS** (local only) |
| Revised prompt, full local Schema, fixed model, Fake default, P5 Lock | Inspected; unchanged |
| Exact 10,000-output Structured envelope | **BLOCKED** by existing 2,500-token gates |
| New real Count request / result | **NOT EXECUTED**; 0 requests, no token result |
| Real Structured Generation | **NOT EXECUTED**; 0 requests |
| Full local validation / actual usage | **NOT EXECUTED / UNAVAILABLE** |
| New successful Count or Structured Evidence | **NONE** |

`tmp/REAL_AI_STAGE3_3E_COUNT_EVIDENCE.json` and `tmp/REAL_AI_STAGE3_3E_STRUCTURED_EVIDENCE.json` were **not changed**; they still contain the previous HTTP 401 failed Count and Generation-not-executed markers. They must not be interpreted as Evidence for the replacement Credential or current requested envelope.

### Testing and safety

- No focused or regression suite was repeated: the accepted Stage 3.3-D code and tests were not changed, and the blocker is directly established by the checked constants and gates. The only executed check was the Credential Loader Preflight. Historical 19 focused and 75 regression PASS results remain historical evidence, not tests rerun here.
- Model remains `gpt-6-luna`; `REAL_PROVIDER_DISPATCH_LOCKED = True` and the Fake Provider default remain unchanged.
- Repository `main` and HEAD remained `81ed8e24a4b0ff2a248f0858b9545bed54aa51f1`; tracked/untracked status remained 24/72. All existing work was preserved.
- No real Count, Generation, retry, authentication probe, Commit, Push, deployment, credential change, source-code change, reset or cleanup occurred.

**Next required decision:** authorize a narrowly scoped source and runner change to represent and validate a 10,000-token structured output ceiling, followed by fresh exact Count and conditional single Generation under a new execution authorization. The present run stops before the API boundary.

## Stage 3.3-E R2 — 2,500-token targeted revalidation (latest)

**Conclusion: PASS for this single local Synthetic Planner structured request.** The Owner's latest instruction set the output ceiling to 2,500 tokens. This section supersedes the historical conclusions above; their evidence files remain unchanged.

### Preflight and request

- `LocalValidationFileCredential` accepted the replacement credential in local preflight. The key was never printed, copied, or persisted.
- Reused the revised Stage 3.3-D prompt, Synthetic Baseline Planner context, existing strict schema transformation, complete local `RESPONSE_SCHEMA`, Count and Generation gates, and fixed model `gpt-6-luna`.
- Request configuration: `max_output_tokens=2500`, input cap 8,000, `text.format.type=json_schema`, `strict=true`, `tools=[]`, `tool_choice=none`, `background=false`, `stream=false`, `store=false`, `truncation=disabled`. The Count and Generation used the same prepared request envelope. No fallback or retry.
- Only the temporary runner's output filenames were changed to R2 paths to preserve historical evidence. No source or test file was changed.

### Real Count and Generation

| Check | Observed result |
|---|---|
| Count | One `POST /v1/responses/input_tokens`; HTTP 200; 4,905 input tokens; below 8,000 cap |
| Count Request ID | `req_85f589a1fcdd4e018805ea568e35480d` |
| Generation | One conditional `POST /v1/responses`; HTTP 200; `completed`; returned model `gpt-6-luna` |
| Generation Request ID | `req_97cb80a64e8a44f595be2556d07c8038` |
| Response ID | `resp_011d78ae325b810e016b0d7bf7e04c87d083094b37043339d1` |
| Output | Nonempty; JSON parse PASS; complete local `validate_response` PASS; structured evidence verification PASS |
| Actual usage | 4,905 input, 872 output, 5,777 total; arithmetic PASS; output below 2,500 ceiling |
| Available usage details | 0 cached input; 4,902 cache-write input; 459 reasoning output tokens |

### Evidence and validation

- Count Evidence: `tmp/REAL_AI_STAGE3_3E_R2_COUNT_EVIDENCE.json`, source `REAL_API`, model `gpt-6-luna`, HTTP 200. Structured Evidence: `tmp/REAL_AI_STAGE3_3E_R2_STRUCTURED_EVIDENCE.json`, source `REAL_API_STRUCTURED_GENERATION`, `schema_validation=PASS`.
- Both evidence records bind to full request SHA-256 `9650e9d6900a77cb8fbc8a61bb6d9cad8f1297c6ba005e6bbc07cd278c696034` and Count projection SHA-256 `0e98b9a8412a0703bfdda7aae715219c70933e889f02886b77334acbf31e5f2e`. Structured Evidence embeds the current Count Request ID. The runner verified both evidence gates; historical or `OFFLINE_MOCK` evidence was not used.
- Structured JSON SHA-256: `810fcec2cc4f70eeefdaf32d685982daca124ab6b62c6a94ddb13f9e92c69351`. Local validation passed the complete existing contract, including fields and types, identifiers, narrative rules, source references, provenance, and cross-field consistency. No raw model output or key was persisted in these evidence files.

### Testing, safety, and limits

- Before the API calls, 12 focused offline tests passed (0 failed): `tests.test_real_structured_generation` and `tests.test_response_validation_diagnostics`. No post-request tests were needed because source and test files were unchanged.
- Fake Provider default and P5 Production Real Dispatch Lock remain unchanged. Original repository tracked and untracked work was preserved (24 tracked changes, 72 untracked entries before and after). No commit, push, Cloud deployment, credential change, additional API call, or retry occurred.
- This establishes compatibility for one local Synthetic Planner structured response. It does not establish Stage 3.4, Planner/Buyer real trials, usage reconciliation, production dispatch, or Cloud validation. The task stops here for Owner review.
