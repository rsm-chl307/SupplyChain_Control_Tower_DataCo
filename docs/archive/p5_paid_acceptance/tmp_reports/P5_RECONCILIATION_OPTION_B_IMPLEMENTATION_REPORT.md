# P5 Reconciliation Option B — Implementation Assessment

## Decision

**BLOCKED — no safe existing authorization mechanism is currently available for reconciliation.** Per the instruction to stop if Option B cannot be implemented safely, no source code or tests were changed. The existing reconciliation code remains fail-closed and still requires `OwnerVerifier.from_environment()`; it has not been converted to an alternate authorization path.

## Existing authorization mechanisms reviewed

1. **`OwnerVerifier` and `ApprovalStore`** — `src/ai_copilot/approval.py:30-72,112-220`. `OwnerVerifier.from_environment()` requires `COPILOT_OWNER_SALT_HEX` and `COPILOT_OWNER_SCRYPT_HEX`. `ApprovalStore.approve()` authenticates a password and issues a short-lived approval bound to a verified `ProviderRequest.request_digest`. That approval represents a generation request, not an administrative reconciliation action.
2. **Local Execution Gate** — `src/ai_copilot/execution_gate.py:13-46`. It binds and approves a ProviderRequest and is constructed with the existing execution Ledger. Reusing it would authorize a generation request and couple reconciliation to that Ledger.
3. **Eight-call Campaign approvals** — `src/ai_copilot/eight_call_campaign.py:191-224,376-390,793-800`. These authorizations are for campaign or case acceptance/accounting. Slot approval is consumed by dispatch claim; the campaign's `reconcile()` changes paid accounting state. They are explicitly out of scope for token-count UNKNOWN reconciliation.
4. **Streamlit local Owner gate** — `dashboard/copilot_view.py:62,273-281`. It uses the same environment `OwnerVerifier` and configured Ledger through `LocalExecutionGate`; it is not an independent durable, operation-scoped authorization source.

The existing P3/P5 password verifier is a shared local Owner identity mechanism, not a separate approval record that can be safely applied to reconciliation without the verifier. Reconciliation is not a `ProviderRequest`; using `ApprovalStore.approve()` would create a misleading generation approval. Using campaign approval, dispatch claim, or paid-ledger reconciliation would consume or mutate authorization outside the requested scope.

## Current Container configuration

Only boolean environment presence was checked:

- `COPILOT_LEDGER_PATH`: **MISSING**
- `COPILOT_OWNER_SALT_HEX`: **MISSING**
- `COPILOT_OWNER_SCRYPT_HEX`: **MISSING**

No values were displayed. The prior WP4.7 report also documents the missing Owner verifier and Ledger path. No ApprovalStore or paid Ledger database was opened. With no configured store path, the existing durable Owner Approval store cannot be identified as an authorization source for this operation.

An API Key or Streamlit Secret is not Owner authorization. Neither was accessed, and neither can satisfy the gate.

## Why implementation stopped

Option B requires explicit, attributable Owner authorization that is independent of token possession and scoped specifically to closing one confirmed-failed token-count UUID. The repository currently provides:

- password authentication against a local Owner verifier, which is missing from this Container; and
- short-lived approvals bound to generation ProviderRequests or campaign/dispatch state, which must not be repurposed or consumed for this reconciliation.

There is no configured, non-consuming, operation-scoped Owner Approval object or API in the current implementation. Creating one, adapting the Owner Approval schema for a new operation, or introducing an independent identity would be an architectural/security change. The user explicitly directed stopping rather than inventing a weaker alternative.

## Reconciliation safeguards retained

The previously implemented evidence protections remain in code: exact UUID confirmation; original Request/Response SHA-256 revalidation; strict request/response identity and digest checks; strict HTTP 400 `unknown_parameter / background` evidence checks; atomic event/state transaction; append-only event protections; duplicate close-out rejection; and global gate behavior that only resolves `COLLECTED` or a valid event-bound `CONFIRMED_FAILED`. No gate was weakened. However, because the authorization dependency has not been safely replaced, reconciliation remains unavailable in this Container.

## Files and tests

- Updated `tmp/P5_UNKNOWN_RECONCILIATION_IMPLEMENTATION_REPORT.md` with a superseding Option B notice.
- Created this report.
- No source code, tests, environment variables, database, Request/Response artifacts, paid Ledger, Owner Approval, or production workflow state changed.
- No tests were run: implementation stopped at the authorization design boundary; the existing offline tests exercise the now-superseded password-based path and would not validate Option B.

## Owner actions required

The Owner must choose/provide an existing authorization source that is explicitly approved for a non-consuming, UUID-and-evidence-bound reconciliation, or separately authorize a narrowly scoped design for such an authorization record. Any resulting approval must identify the Owner, bind to this reconciliation action and evidence digests, be one-use/expiring or otherwise duplicate-safe, and remain separate from Generation approval, dispatch claims, and Paid Ledger operations.

Until that mechanism is identified and available, do not run `--reconcile-failed`. The EV-01 UUID remains UNKNOWN; it was not inspected or changed by this task.

## Safety confirmation

No API, Runner, Generation, Credential Manager, API Key, reconciliation command, production database, paid Ledger, Owner Approval consumption, or new workflow was accessed or executed. Existing worktree changes were preserved; no commit or push occurred.
