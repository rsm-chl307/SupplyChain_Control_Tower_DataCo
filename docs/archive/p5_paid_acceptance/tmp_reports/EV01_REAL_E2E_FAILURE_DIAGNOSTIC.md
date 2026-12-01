# EV-01 Real Input Token Count E2E Failure Diagnostic

**Date:** 2026-11-24
**Mode:** Read-only inspection
**Workflow:** EV-01 / `sequential_20261124T120401_840ee64ffe77` / `f9254423-7f9c-4136-81e3-af03ac0ca179`

## Conclusion

The failure was **not a Case, Run, UUID, model, or digest mismatch**. The Windows Runner received an HTTP **400** error response. Its error identifies the rejected request field:

```text
type: invalid_request_error
code: unknown_parameter
param: background
message: Unknown parameter: 'background'.
```

The exact P5 Responses payload includes `background: false` (the value was inspected but no payload contents were included in this report). The API error response contains no `input_tokens`. The first failing check is in the **Response Exchange result/status validation**: it requires HTTP 200 and `runner_execution_status == SUCCEEDED`. P5 never constructed token evidence, and the Exact Token Evidence Gate was not reached.

The local response package, including its OpenAI request ID, is evidence that the Runner captured an HTTP error response. It is **not evidence of a successful token count**. The reported workflow state `UNKNOWN` is consistent with the current orchestrator's conservative mapping of `FAILED_AFTER_DISPATCH` to UNKNOWN. No retry or state change was attempted.

## Artifacts Inspected

Container exchange: `/workspace/SupplyChain_Control_Tower_DataCo/tmp/windows_runner_exchange` (default path; no override was set in this diagnostic).

| Artifact | Result |
|---|---|
| `requests/f9254423-7f9c-4136-81e3-af03ac0ca179.json` | Present, regular file, 20,524 bytes; SHA-256 `3168b19f6f5502ce3c816f2fcbc696f1f2b4bce70ca69eeb70f85fe39f427c5e` |
| `responses/f9254423-7f9c-4136-81e3-af03ac0ca179.json` | Present, regular file, 983 bytes; SHA-256 `e0e506702837ecc2461e9b44766eb5c971f18622aaf8053ebb8f2b0499530385` |
| `.p5_token_count_workflow.sqlite3` | Present; opened with SQLite `mode=ro`; one matching workflow row, state `UNKNOWN` |

The Runner package passed the existing pure `validate_request_package()` validation. No package or database was written. The unrelated `connectivity_probe.txt` in the exchange was not read or changed.

## Identity and Digest Comparison

| Field | Request / persisted expected value | Response value | Result |
|---|---|---|---|
| Case | `EV-01` | `EV-01` | Match |
| Run | `sequential_20261124T120401_840ee64ffe77` | Same | Match |
| Runner UUID | `f9254423-7f9c-4136-81e3-af03ac0ca179` | Same | Match |
| Operation | `input_token_count` | Same | Match |
| Model alias | `gpt-6-luna` | `gpt-6-luna` | Match |
| Brief SHA-256 | `eb17477df932a5f8c40915e9e91183712d59a6057077a013b2fbfc5c86c24720` | Same | Match |
| ProviderRequest SHA-256 | `9c9959ff37429cb64d21cd4042ef3e8ee393bd87a899e0e03fe9adebf932b5bd` | Same | Match |
| Run manifest SHA-256 | `6453f0560224ced30871984c0416d24c9f35387be9c30fbe7289e73f850911d9` | Same | Match |
| Full payload SHA-256 | `bbe6008ee08070e02c5de4ee53e702709d6e93ff420820afb0f64b2a91e5514c` | Same | Match |
| Count projection SHA-256 | `ac39e0c90a29873f933687cb0b745a945ee525573f23251260df945f812d8444` | Same | Match |

The full payload digest was independently recalculated from the request package's canonical payload and matches both its declared digest and the SQLite workflow row. The projection digest was independently recalculated using the existing `COUNT_FIELDS` definition and matches the request package and workflow row. The response repeats and matches both digests.

**Execution profile:** The P5 `ProviderRequest` object and profile are not serialized as standalone response fields. The persisted row contains the ProviderRequest digest, not a profile column. The original preparation path requires `request.execution_profile == "P5_PAID_ACCEPTANCE"` before writing the package (`windows_runner_exchange.py`, lines 107–132), and the response's ProviderRequest digest matches that row. The operator CLI builds requests with this profile. No evidence indicates a profile mismatch, but the closed in-memory ProviderRequest itself is not recoverable from the artifacts for direct post-run inspection.

## Runner Response and API Result

| Field | Observed value |
|---|---|
| HTTP status | `400` |
| Runner execution status | `FAILED_AFTER_DISPATCH` |
| OpenAI Request ID | `req_2ade876d8efe4387bd5c1d3a8d64cfe5` |
| Executed at | `2026-11-24T12:09:18.110022+00:00` |
| Error type / code / parameter | `invalid_request_error` / `unknown_parameter` / `background` |
| Error message | `Unknown parameter: 'background'.` |
| `input_tokens` | Absent |
| Returned model ID | `null` |
| Usage | `null` |

The request payload's top-level field names include `background`; its value is `false`. The count projection is defined by `COUNT_FIELDS` in `token_count_evidence.py` lines 147–148 and does not include `background`. This explains why the full payload digest can bind a payload that the count endpoint rejects, while the projection digest itself still matches.

## Exact Failure Layer and Validation Order

1. **Runner package validation: passed.** `api_runner.validate_request_package()` validates strict fields, operation/model, canonical payload and SHA-256 (`tools/windows_api_runner/api_runner.py`, lines 120–163).
2. **Runner transport: HTTP error received.** `ApiRunner.execute()` records the HTTP result, sets any non-2xx response to `FAILED_AFTER_DISPATCH`, and persists the response package (`api_runner.py`, lines 360–412). The local package has HTTP 400 and a Request ID.
3. **Response Exchange identity checks: passed.** `WindowsHostTokenCountExchange.collect()` compares the response schema and identity fields first (`src/ai_copilot/windows_runner_exchange.py`, lines 213–229); all compared fields listed above match.
4. **Response Exchange result/status check: failed.** The next condition requires HTTP 200, Runner status `SUCCEEDED`, a Request ID and timestamp (`windows_runner_exchange.py`, lines 230–235). Actual status is 400 and actual Runner status is `FAILED_AFTER_DISPATCH`; this is the first failing validation. If processing continued, `input_tokens` would also fail the required integer check because it is absent (lines 236–239).
5. **P5 Orchestrator: wraps the lower-level error and preserves UNKNOWN.** `collect_response()` catches the Exchange exception and reports the generic `Runner response failed P5 identity or evidence validation` (`p5_token_count_orchestrator.py`, lines 406–435). Its state mapper treats `FAILED_AFTER_DISPATCH` as UNKNOWN (`lines 439–454`), matching the SQLite state.
6. **Exact Token Evidence Gate: not reached.** The bridge raises before creating `ExactTokenCount` or registering trusted Runner evidence. The gate would require a successful response, matching digests/model/profile, HTTP 200, an integer count within 25,000 and registered Runner response identity (`token_count_evidence.py`, lines 165–233). No count exists to test against the cap.

Therefore the wrapper text is imprecise: “identity or evidence validation” was the outer generic message, but the concrete failing condition was the HTTP/Runner success status check, triggered by the API's `background` unknown-parameter error—not an identity mismatch.

## Windows Runner Persistent State Availability

The Container has no `LOCALAPPDATA` environment variable and no Windows host mount. The Runner state database is host-local at `%LOCALAPPDATA%\SupplyChainCopilot\runner_state.sqlite3` (`tools/windows_api_runner/api_runner.py`, lines 415–419), so it was **not available for read-only inspection**. The response package itself records `FAILED_AFTER_DISPATCH`, HTTP 400, the API request ID and execution time. According to Runner code, a non-2xx response is persisted under that final state (lines 368–411); the Windows SQLite row was not independently verified here.

## Diagnostic Outcome

- **Runner layer:** package accepted; transport returned HTTP 400; Runner response package reports `FAILED_AFTER_DISPATCH`.
- **Response Exchange layer:** all response identity comparisons pass; HTTP/result success check fails.
- **P5 Identity validation:** no identity mismatch found in the available package, response or workflow row.
- **Evidence Gate:** not reached; no `input_tokens` or exact token evidence exists.
- **OpenAI result:** an error response is locally recorded with Request ID; there is no successful token-count result.
- **State:** remains `UNKNOWN`; no recovery or state transition was attempted.
- **Required next step:** Owner review of the count-endpoint payload contract and the rejected `background` field. This report makes no code change or retry recommendation executable.

## Safety Confirmation

This was read-only. No source, SQLite, request or response file was modified. Runner, Prepare and Collect were not invoked. No UUID was created, no API call was made, no credential was accessed, and UNKNOWN was not changed.
