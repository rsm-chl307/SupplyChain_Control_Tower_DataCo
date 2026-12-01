# EV-01 UNKNOWN Workflow Reconciliation Assessment

**Assessment date:** 2026-11-24  
**Mode:** Read-only. No Prepare, Dispatch, Collect, credential access, or state mutation was performed.

## Executive Finding

The stored EV-01 request has a matching Runner response showing **HTTP 400**, `unknown_parameter`, rejected parameter `background`, a returned OpenAI Request ID, and no `input_tokens`. Its Case, Run, UUID, model and digest identities match the workflow row and original request. This is evidence of a **failed count attempt**, not a successful count and not an attempt that should be retried.

The P5 workflow nevertheless remains `UNKNOWN` because the implementation maps every response with `runner_execution_status=FAILED_AFTER_DISPATCH` to UNKNOWN. There is no supported reconciliation operation to close that UNKNOWN. `mark_failed()` cannot transition a row already in UNKNOWN, and the new-Prepare gate blocks every row except COLLECTED. The current operator CLI can display status but cannot reconcile it. Therefore there is **no safe, formal close-out mechanism** in the inspected P5 token-count workflow.

## Read-only Evidence Check

The workflow database was opened with SQLite `mode=ro`. The original exchange files were read without changing them.

| Evidence | Observed |
|---|---|
| Case / Run / UUID | EV-01 / `sequential_20261124T120401_840ee64ffe77` / `f9254423-7f9c-4136-81e3-af03ac0ca179` |
| Persisted state | UNKNOWN |
| Workflow update time | `2026-11-24T12:10:02.684796+00:00` |
| Request package SHA-256 | `3168b19f6f5502ce3c816f2fcbc696f1f2b4bce70ca69eeb70f85fe39f427c5e` |
| Response package SHA-256 | `e0e506702837ecc2461e9b44766eb5c971f18622aaf8053ebb8f2b0499530385` |
| HTTP / Runner outcome | HTTP 400 / `FAILED_AFTER_DISPATCH` |
| OpenAI Request ID | `req_2ade876d8efe4387bd5c1d3a8d64cfe5` |
| Error classification | `invalid_request_error` / `unknown_parameter` / `background` |
| Exact input token count | Absent |
| Request/Response identity and digests | Match the persisted row and original diagnostic |

The two package hashes match those recorded in [`EV01_REAL_E2E_FAILURE_DIAGNOSTIC.md`](EV01_REAL_E2E_FAILURE_DIAGNOSTIC.md). The response package is evidence that an HTTP error response was captured. It is not a token count. The Windows Runner’s separate host-local SQLite state was not available for independent verification from this Container; the diagnostic report records that limitation.

## State Machine and Prepare Block

1. [`_failed_or_unknown_response_state()`](../../../../src/ai_copilot/p5_token_count_orchestrator.py#L461) maps `UNKNOWN`, `IN_PROGRESS`, and `FAILED_AFTER_DISPATCH` Runner results to the P5 `UNKNOWN` state. The HTTP 400 response has the latter status.
2. [`collect_response()`](../../../../src/ai_copilot/p5_token_count_orchestrator.py#L386) catches the HTTP status validation error, selects that state, and calls `_transition()`.
3. The state-transition map at [`_TRANSITIONS`](../../../../src/ai_copilot/p5_token_count_orchestrator.py#L130) has outgoing transitions only for PREPARED, AWAITING_HOST_EXECUTION, and RESPONSE_PENDING. UNKNOWN has no outgoing transition.
4. [`mark_failed()`](../../../../src/ai_copilot/p5_token_count_orchestrator.py#L478) merely requests the normal UNKNOWN-to-FAILED transition; it is rejected because that transition is absent. It has no evidence validation, owner authorization, reason, or audit-event parameter.
5. [`assert_new_workflow_allowed()`](../../../../src/ai_copilot/p5_token_count_orchestrator.py#L216) and [`prepare()`](../../../../src/ai_copilot/p5_token_count_orchestrator.py#L240) each reject if *any* recorded workflow is not COLLECTED. Thus even a row changed to FAILED by an ad hoc update would still block all new Cases.
6. Both methods also reject a previously used Case ID, so the same EV-01 Case cannot receive a replacement workflow UUID under the present design, even after a future resolution. A later distinct Case such as EV-02 could be considered only after the global unresolved-workflow gate recognizes an authorized close-out.

The CLI [`--status` path](../../../../src/ai_copilot/local_token_count_e2e.py#L89) lists persisted rows and returns blocked status while any row is not COLLECTED. The CLI instructs operators to reconcile the original UUID, but provides no reconciliation command or callback.

## Existing Reconciliation / Close-out Mechanisms

No P5 token-count reconciliation, administrative resolution, or failure close-out API was found in `p5_token_count_orchestrator.py`, `windows_runner_exchange.py`, or `local_token_count_e2e.py`.

`mark_failed()` and `mark_unknown()` are state-transition helpers, not administrative resolution mechanisms. They do not validate the saved package, retain a reconciliation reason, authenticate an owner, append a resolution event, or permit the Prepare gate to advance.

Other P5 paid-campaign Ledger reconciliation functions are not applicable: they operate on separate paid-generation Ledger state and must not be used to modify this token-count workflow. The Windows Runner’s persisted state is likewise separate and unavailable here.

## Is the HTTP 400 Evidence Sufficient?

For the **outcome of this count attempt**, the available evidence is sufficient to conclude:

- The saved response reports HTTP 400 and the OpenAI request ID.
- The response identifies `background` as an unsupported parameter.
- The request/response identities and digests match the saved workflow row.
- No `input_tokens` value exists, so no successful exact count was obtained.
- The original payload contract is defective; the attempt must not be retried with the same package.

Therefore the outcome is appropriately classified as **confirmed failed count attempt** for operator decision-making, not success and not retryable. This assessment does **not** independently establish the Windows Runner database row, nor does the plain JSON response carry a cryptographic signature. A production close-out implementation should validate the preserved package against its recorded SHA-256 and all persisted identities, and require an explicit authorized reconciliation decision. It must not infer failure solely from a caller-supplied status value.

## Audit Preservation Requirements

The existing workflow row retains the original Case, UUID, Run, manifest, Brief, ProviderRequest and both digests. The original request and response files are still present with their prior hashes. No file or row was changed during this assessment.

If a later owner-authorized close-out is implemented, it should:

- Keep the original UUID, Run, row identity, request package, response package and digests intact.
- Append a separate immutable resolution event containing the prior state, final disposition, validated response-package digest, HTTP status, OpenAI Request ID, resolution timestamp, actor/authorization reference, and reason.
- Record a terminal disposition such as `CONFIRMED_FAILED`; never relabel this request as successful or make it retryable.
- Commit the resolution event and workflow disposition atomically in the dedicated workflow database. Do not modify the paid Ledger or overwrite request/response evidence.
- Let the global Prepare gate ignore a workflow only when a validated authorized close-out event exists. A bare FAILED state must continue to block, because other validation failures may not prove that the remote request failed.
- Preserve the existing duplicate-Case prohibition. The resolution should unblock a later distinct Case; it should not make EV-01 reusable with a new UUID.

This requires a small workflow-database extension plus a reconciliation API/CLI and explicit authorization rules. There is no need to alter the P1/P2/P3 contracts or production paid Ledger.

## Existing Test Coverage and Gaps

Existing relevant tests:

- `tests/test_p5_windows_token_count_orchestrator.py::test_duplicate_preparation_and_unresolved_workflow_block_new_uuid` verifies unresolved state blocks another Case.
- `tests/test_p5_windows_token_count_orchestrator.py::test_unknown_host_response_remains_unknown_across_reopen` verifies UNKNOWN survives restart and continues blocking.
- `tests/test_p5_windows_token_count_orchestrator.py::test_collection_failure_and_explicit_unknown_fail_closed` verifies invalid identity becomes FAILED and continues blocking.
- `tests/test_input_token_count_payload.py::test_orchestrator_http_400_fails_closed_and_preserves_request_uuid` verifies HTTP 400 keeps the same UUID and sets UNKNOWN.

Missing tests for a future close-out implementation:

1. Exact HTTP 400 evidence with matching request/response hashes can be reconciled once to `CONFIRMED_FAILED`; original artifacts and identity remain byte-for-byte unchanged.
2. Wrong UUID, Case, Run, Brief, ProviderRequest, model, payload/projection digest, OpenAI Request ID, status, error code, or missing response proof rejects reconciliation and leaves UNKNOWN.
3. HTTP 200 with an `input_tokens` value cannot be closed as failure; it must follow normal Collect/evidence validation.
4. A forged/local-edited response package cannot be treated as authoritative failure.
5. Reconciliation requires the configured Owner authorization and reason; unauthenticated calls and duplicate resolution events fail closed.
6. Resolution event and terminal disposition are atomic, append-only, and survive restart.
7. A resolved failed EV-01 permits preparation of a different Case, while a second EV-01 preparation remains blocked.
8. Unresolved UNKNOWN and unresolved FAILED rows continue blocking all later Cases.
9. Resolution never calls the Runner, transport, Prepare, Collect, or any API and never creates another UUID.

## Recommendation

Do not change this workflow by hand or update the SQLite row directly. Keep the original request permanently non-retryable. The evidence supports an owner-reviewed **confirmed failure close-out**, but the current code has no safe way to record that decision and release the global gate while retaining audit history. A minimal append-only, authorized reconciliation facility is required before a later distinct Case can be prepared.

## Safety Confirmation

No API request, Runner execution, Prepare, Dispatch, Collect, key access, or state transition occurred. The SQLite database was opened read-only. No source, database, request, response, or existing diagnostic file was modified. This assessment adds only this Markdown report.
