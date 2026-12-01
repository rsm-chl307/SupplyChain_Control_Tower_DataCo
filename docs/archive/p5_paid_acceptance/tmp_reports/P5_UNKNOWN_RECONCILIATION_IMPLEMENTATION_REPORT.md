# P5 UNKNOWN Reconciliation Implementation Report

> **Option B follow-up:** The Owner selected reuse of an existing Owner Approval mechanism. A read-only review found no currently configured, non-paid authorization object that can authorize this reconciliation without consuming or repurposing a Generation approval. The password-based implementation described below is therefore **superseded and not suitable for execution**. See `P5_RECONCILIATION_OPTION_B_IMPLEMENTATION_REPORT.md`. No production reconciliation was performed.

## Status

**IMPLEMENTED — offline verification passed.** The implementation provides an owner-authorized, evidence-bound close-out path for an UNKNOWN token-count workflow whose original request has a verified HTTP 400 failure. No real workflow was reconciled during this task.

## Implementation

Files changed:

- `src/ai_copilot/p5_token_count_orchestrator.py`
- `src/ai_copilot/local_token_count_e2e.py`
- `tests/test_p5_token_count_reconciliation.py` (new)

`P5TokenCountOrchestrator.reconcile_confirmed_failure()` accepts only an existing `UNKNOWN` UUID. Before changing state, it re-reads both original package files from the configured exchange, checks the operator-supplied SHA-256 values against their exact bytes, validates the Request Package using the production Runner validator, and binds its Case, Run, model, operation, Brief, ProviderRequest, manifest, payload and projection identities to the workflow row. It recomputes the count projection and requires the historical `background: false` request shape.

The Response Package must have the exact expected schema and matching identities, HTTP 400, `FAILED_AFTER_DISPATCH`, a Request ID, no returned model or usage, and the recorded `invalid_request_error / unknown_parameter / background` error. Any changed or missing evidence fails closed. Reconciliation also requires a configured `OwnerVerifier` password, the exact confirmation `CONFIRM_FAILED <UUID>`, and a 12–1000 character reason.

Within one `BEGIN IMMEDIATE` SQLite transaction, the implementation creates the append-only `token_count_reconciliation_events` extension if needed, appends a canonical JSON event with its SHA-256, then changes the workflow state to `CONFIRMED_FAILED`. UPDATE, DELETE, duplicate INSERT and `INSERT OR REPLACE` are rejected by database triggers/constraints. A failure rolls back the event and state change together. The existing workflow row and Request/Response files remain present; no historical record is deleted or rewritten by reconciliation.

The global Prepare gate now treats only `COLLECTED` and `CONFIRMED_FAILED` with a valid event and still-valid underlying request/response evidence as resolved. `FAILED`, malformed `CONFIRMED_FAILED`, invalid/missing event, and UNKNOWN remain blocking. A resolved Case ID remains permanently reserved by the existing primary key, while a different Case can proceed.

## Operator CLI

Inspect and validate evidence without changing state:

```bash
python -B -m src.ai_copilot.local_token_count_e2e --inspect-reconciliation <REQUEST_UUID>
```

The command prints identity, hashes, HTTP status and error metadata only. The Owner must compare both printed package hashes with the independently retained original evidence before any future reconciliation.

When separately authorized by the Owner, close out using the confirmed hashes and reason:

```bash
python -B -m src.ai_copilot.local_token_count_e2e \
  --reconcile-failed <REQUEST_UUID> \
  --request-sha256 <ORIGINAL_REQUEST_SHA256> \
  --response-sha256 <ORIGINAL_RESPONSE_SHA256> \
  --reason "Owner reviewed the original HTTP 400 evidence and confirms failure."
```

The CLI then requires the exact UUID confirmation interactively and prompts for the Owner verifier password with hidden input. The password is not an argument, event field, or log value. This operation does not call a Provider or Runner.

## Tests

Focused regression command:

```bash
python -B -m unittest tests.test_p5_token_count_reconciliation tests.test_p5_windows_token_count_orchestrator tests.test_local_token_count_e2e tests.test_p5_windows_runner_exchange tests.test_input_token_count_payload tests.test_windows_api_runner tests.test_p5_token_counting_gate
```

Result: **59 tests passed, 0 failures, 0 errors.** This run covered the reconciliation module before the final additional `INSERT OR REPLACE` guard and extra identity-mismatch assertions; those changes were followed by a dedicated reconciliation rerun (reported below).

Synthetic-only integration regression:

```bash
python -B -m tests.synthetic_only_suite integrated
```

Result: **202 tests passed, 0 failures, 0 errors, 0 skipped.** Existing Streamlit bare-run warnings appeared; no test failures resulted.

Final focused reconciliation test rerun after the last event-table and identity checks: **8 tests passed, 0 failures, 0 errors** (`python -B -m unittest tests.test_p5_token_count_reconciliation`).

Tests use synthetic Runs and isolated temporary SQLite/exchange directories. The success case preserves file bytes and workflow identity across restart, verifies one audit event, rejects duplicate close-out, confirms a different Case can prepare, and rejects re-use of the reconciled Case. Negative cases cover wrong UUID, package hashes, payload digest, Case/Run/model/digest identity, HTTP status/error/status metadata, missing/wrong Owner authentication, wrong confirmation, short reason, duplicate close-out, unresolved UNKNOWN, and ordinary FAILED. API transport and Runner execution are asserted unused in the close-out success case.

## Database and Global Lock

No production database migration or database write was performed. The new event table and append-only triggers are created lazily, inside the explicit reconciliation transaction. The paid Generation Ledger is not referenced or modified. On the workflow database, a future authorized close-out will append one event and update only that workflow row's state/timestamp atomically.

Until a valid reconciliation event exists, UNKNOWN continues to block every new Case. After a valid event, only a different Case may proceed; the old Case stays reserved. Plain FAILED never releases the global gate.

## EV-01 Safety Boundary and Owner Action

The known EV-01 workflow (`f9254423-7f9c-4136-81e3-af03ac0ca179`) was **not** reconciled, retried, prepared, collected, or otherwise operated on. No production workflow database, Request/Response artifact, Owner verifier, API credential, Windows Credential Manager, Runner, or Paid Generation Ledger was accessed or changed by the implementation tests. No API request, Runner dispatch, Generation, approval consumption, or paid activation occurred.

The original EV-01 must remain UNKNOWN until the Owner separately authorizes a reconciliation. When authorized, first inspect and compare the original package hashes to the retained diagnostic evidence, then execute the explicit CLI close-out. Afterward, use `--status` and a new different Case's Prepare preflight to verify the valid event releases the global gate; the original EV-01 Case must still be rejected.

## Limitations

- Reconciliation is intentionally specific to the documented historical HTTP 400 (`background`) evidence contract. Other failure types remain blocked and need an explicit reviewed policy before support is added.
- The event hash detects ordinary content changes and the SQLite triggers prevent routine updates/deletes/replacements; this is not a cryptographic signature against an administrator able to replace the database and its schema.
- Owner verifier configuration and the actual close-out remain Owner-operated and were not tested against production credentials or the live EV-01 store.
