# WP4.6.2 — Archive Lifecycle Design & Implementation

## Status

**PASS WITH LIMITATIONS** — archive-first dispatch is enforced for the authorized paid workflow seam and all six required offline lifecycle tests pass. Real provider dispatch remains locked. Existing archives without the additive event table remain readable through their legacy API, but the new dispatch seam fails closed on those files until an event-capable archive is provisioned.

## Minimal Design

The WP4.6.1 review confirmed two gaps: `execute_authorized()` claimed the Ledger slot before transport without consulting the archive, and `GenerationEvaluationArchive` stored only complete `GENERATION` and `EVALUATION` entries.

The implementation adds `archive_dispatch_events` beside the existing `archive_entries` table in newly provisioned archive files. It does not change the old table, archive metadata/version, record schema, or history API. Event rows are append-only, SHA-256 chained, and contain only `GENERATION_INTENT` and `GENERATION_RESULT` types. Unique dispatch/type and one-Intent-per-record indexes, plus a partial unique terminal-result index, prevent duplicate event stages. A pending Intent for the same stable record identity blocks another Intent.

Intent and Result share a generated Dispatch ID and a stable record ID calculated with the existing generation record identity formula. The Intent also binds the case, campaign and Ledger attempt, trusted Run, Brief digest, full payload and count-projection digests, exact token evidence reference and digest, provider request digest, model alias, and exact count. Result copies those bindings and appends the response output bytes and digest, provider request ID, returned model ID, usage and provenance. Charge and charge source remain `null` until billing evidence exists; no zero charge is inferred.

## Provider Dispatch Lifecycle

`OpenAIResponsesAdapter.execute_authorized()` now requires the archive, pinned case, and typed exact token evidence. Before writing an Intent it performs read-only checks for the paid authorization, open campaign, exact in-progress reservation and request binding, trusted count, case fixture, Run/Brief identity, and payload digests. The atomic Ledger claim then repeats its authorization and reservation checks after Intent persistence and immediately before transport.

The order is:

1. Validate the paid preflight and exact token evidence.
2. Append `GENERATION_INTENT`.
3. Atomically claim the Ledger dispatch.
4. Call the one-shot transport.
5. Append `GENERATION_RESULT`.
6. Run the existing P1 response validation, record the provider observation/UNKNOWN hold, and append the legacy full `GENERATION` snapshot.

The ordinary real-provider lock remains enabled. Offline verification accepts only the exact `OfflineMockTransport` type. Existing P1 schema validation is unchanged. Technical/human Evaluation remains in the existing later archive flow; this dispatch path does not invent reviewer scores or billing evidence.

### Failure and Restart Behavior

- Intent write failure prevents Ledger claim and transport.
- Claim failure prevents transport. Its unresolved Intent blocks another dispatch for that same Run/payload identity.
- Any transport exception after claim is treated as ambiguous, archived as `UNKNOWN_OUTCOME` when possible, and recorded as `UNKNOWN`/`HELD` in the Ledger.
- Result write failure records the response digest in the Ledger observation where possible, marks the slot `UNKNOWN`/`HELD`, and raises without returning a dispatchable result.
- A crash with an unresolved Intent or consumed Ledger claim cannot automatically send again. The existing reservation/claim gates block a repeat; Owner reconciliation remains necessary.
- Archive and Ledger writes are separate transactions. No cross-database atomicity or exactly-once external delivery is claimed.

## Files Changed

- `src/ai_copilot/evaluation_archive.py` — additive event table, append-only Intent/Result APIs, hash-chain verification and event reads; legacy entries remain unchanged.
- `src/ai_copilot/provider.py` — archive-first paid dispatch seam, result persistence, P1 validation and full generation snapshot sequencing.
- `src/ai_copilot/eight_call_campaign.py` — read-only paid dispatch preflight; atomic claim remains the final authorization check.
- `tests/test_p5_wp4_6_2_archive_lifecycle.py` — six isolated lifecycle and approval-isolation tests.
- `tests/test_p5_wp4_1_offline_dispatch.py` — adapted existing concurrent/UNKNOWN test to the required archive and token evidence inputs.
- This report.

The repository already contained unrelated staged/unstaged and untracked work, including modifications to `provider.py` and `eight_call_campaign.py`, and untracked archive/token-evidence modules. Those changes were preserved; only the WP4.6.2 sections and focused tests described here were edited.

## Required Test Results

| Required test | Result | Evidence |
|---|---|---|
| Intent successfully created and bound to Run/payload/evidence | PASS | Event identity and chained Result assertions |
| Intent write failure prevents dispatch | PASS | Zero claims and zero Fake Transport calls |
| Claim failure prevents dispatch | PASS | Zero Fake Transport calls; unresolved Intent retained |
| Fake Transport success appends linked Result | PASS | Same Dispatch ID, response ID, model, usage source and legacy Generation entry |
| Result archive failure prevents redispatch | PASS | One transport call, UNKNOWN/HELD Ledger, response digest retained, restart blocked |
| UNKNOWN/restart preserves identity and does not resend | PASS | Event chain unchanged after restart; retry transport called zero times |
| Synthetic approval isolation | PASS | Approval rejected by a separate temporary Ledger with a different verifier; real-provider lock asserted enabled |

The six requested test cases passed; claim-failure ordering is also asserted within the Intent failure test.

## Additional Focused Verification

- `python -m py_compile` on the modified source and test modules — **PASS**.
- `tests.test_p5_wp4_6_2_archive_lifecycle` — **6/6 PASS** on the completed lifecycle implementation.
- `tests.test_p5_wp4_1_offline_dispatch` — **1/1 PASS**; concurrency, UNKNOWN hold and restart do not resubmit.
- `tests.test_p5_evaluation_archive` — **6/6 PASS**; existing GENERATION/EVALUATION history, append-only behavior, and restart reads remain compatible.
- `tests.test_p5_paid_readiness_adapter` — **5/5 PASS**; default real-provider lock and response interpretation remain intact.
- `tests.test_p5_token_counting_gate` — **8/8 PASS**; exact digest and cap gates remain intact.
- No full regression was run.

All dispatch tests used Fake Transport, synthetic fixtures, temporary SQLite Ledger/archive files, and test-only owner verifiers. No production Ledger, archive, or approval store was opened for mutation.

## Compatibility, Limitations, and Risks

1. **Existing archive files:** old files without `archive_dispatch_events` continue to support legacy reads and appends. The new lifecycle APIs fail closed on those files. No production/archive migration was performed; an event-capable archive must be provisioned before this seam can run against a target environment.
2. **Accounting:** provider usage is recorded with provider-response provenance. Actual charge is not supplied by the response contract and stays null until separate Owner billing reconciliation; the Ledger continues to hold UNKNOWN meanwhile.
3. **Evaluation:** P1 runs after the Result event. The legacy `GENERATION` snapshot is then appended. Final technical/human Evaluation remains subject to the existing evidence, billing, and reviewer gates; no Evaluation scores are fabricated or auto-completed here.
4. **Failure boundary:** a local database transaction cannot make the remote transport exactly once. The one-use Ledger claim, unresolved Intent, and fail-closed UNKNOWN state prevent automatic redispatch, but ambiguous outcomes still require Owner reconciliation.
5. **Scope:** `REAL_PROVIDER_DISPATCH_LOCKED` remains true. This work authorizes no Token Count API request, Responses Generation, production approval use, or paid campaign execution.

## Git and Safety Confirmation

The initial working tree had numerous pre-existing modified and untracked files. No reset, clean, checkout, restore, stash, stage, commit, push, or deployment was used. This task added one report and one focused test file, and modified only the archive/provider/preflight implementation plus the affected WP4.1 test. Existing unrelated work was preserved.

No API, Token Count, Responses Generation, or real Provider Dispatch occurred. No API key was read or logged. No production Owner Approval, Ledger, Archive, or database was changed; no USER_DATA was used; P1 schema and P2/P3 contracts were not weakened or changed.
