# P5 WP4.6 — Owner Decision Implementation Report

**Final status: BLOCKED.** The approved decisions were reviewed against the current implementation. The required live sequence cannot be safely completed under this task because Token Count API and Responses Generation are explicitly prohibited. No source or test changes were made; no real dispatch lock was changed.

## Decision status

| Decision | Status | Evidence and blocker |
|---|---|---|
| OD-01 — same trusted Run from fresh creation through exact count and generation | **PARTIALLY IMPLEMENTED / BLOCKED** | `SyntheticHarness` creates temporary Runs and its Context expires after 300 seconds; closing the harness removes the Run (`src/synthetic_context.py`). Payload and evidence gates bind exact full and projection digests (`token_count_evidence.py`, `evaluation_archive.py`). Historical WP2 counts are rejected for a different payload. But a fresh exact count requires a prohibited API request, and generation is also prohibited. No new Runs were created because they would expire before a separately authorized next stage. |
| OD-02 — archive before dispatch, then append response/accounting/evaluation | **PARTIALLY IMPLEMENTED / BLOCKED** | `GenerationEvaluationArchive` provides append-only pre-generation and evaluation records with digest checks and separate transactions. Current provider dispatch does not call it before claiming/sending or append its result afterward. Adding this would require a dispatch orchestration change. No offline-only production seam currently supports the complete exact-count-bound preflight and ordered archive-before-dispatch protocol without moving/weakening existing paid authorization boundaries. |
| OD-03 — EV-01 first real schema compatibility test; stop on invalid P1/evidence | **LOCAL VALIDATION IMPLEMENTED; REAL TEST NOT RUN** | P1 closed schema and evidence validation remain strict in `response_contract.py` and `evaluation_archive.py`; existing synthetic validation tests cover local acceptance/rejection. The first real compatibility test necessarily requires Responses Generation, which this task explicitly prohibits. It cannot be claimed or simulated as a real compatibility result. |

## Scope review

Inspected trusted Context/Brief creation, `require_exact_token_count`, Eight-call Ledger reservation/attempt/claim/UNKNOWN/reconciliation, Owner Approval, provider hard lock, archive write phases, P1 response validation, and WP3, WP4, WP4.1, WP4.2 and WP4 Final reports. Current core protections remain in place:

- `REAL_PROVIDER_DISPATCH_LOCKED` remains `True`; `execute_authorized()` also has a second guard when no transport is supplied.
- Existing per-slot and aggregate local reservation caps are USD 0.02 and USD 0.16. These are not provider-side hard charge guarantees.
- Durable one-use attempt/claim and UNKNOWN/HELD behavior remain implemented; no automatic retry was added.
- Archive supports separate immutable generation/evaluation entries, with missing usage/charge represented as null and evaluation gated on reconciled accounting.
- P1 schema and provider contract were not changed.

## Files and tests

**Files changed or created:** only this report. No implementation or test files were changed.

**Focused tests:** reused prior unaffected evidence rather than rerunning tests: WP4.1 offline safety 11/11, WP4.2 archive integration 6/6, and the follow-up archive lineage test 1/1. No tests were run in this turn. There were zero new test failures.

## Remaining blockers

1. **Fresh counting authorization:** no Input Token Count request is authorized here. Fresh Run payload digests and trusted token evidence for the intended later generation do not exist. WP2 counts belong to closed Runs and cannot be reused.
2. **Generation authorization and OD-03:** no Responses Generation is authorized. EV-01 cannot provide live schema compatibility evidence without it.
3. **OD-02 dispatch integration:** archive-before-dispatch and append-after-dispatch are not enforced by the provider/campaign orchestration. A minimal integration must preserve the archive-first condition, durable one-use claim, immediate UNKNOWN stop, no retry, and fail-closed archive errors. It needs focused offline tests before any separately authorized live use.
4. **Run lifetime across separate authorizations:** present Context expiry is 300 seconds and the Run is temporary. Owner must approve an execution procedure that can perform count then proceed immediately using the same live Run and bytes. The counting approval must cover that immediate sequence; otherwise the Run expires and the count is stale for a new Run.

## WP4.7 readiness

**Not ready to execute fresh counting yet.** Prepare a sequential plan for EV-01 through EV-08-LR, keeping each live Run and exact payload available through its separately authorized count and subsequent decision. Before dispatching any count request, the Owner must explicitly authorize the count endpoint requests and settle the live Run handling window. Per request, revalidate case/Run/Brief/model, full and projection digests; send at most one request, zero retries, stop on any abnormal result, and record returned count/status/request ID. Historical counts must not be reused.

After fresh evidence exists, a separate Owner authorization is still required for Responses Generation. EV-01 will be first; failed P1/evidence validation or UNKNOWN must stop the sequence. This report does not grant either API authorization.

## Git status and safety

Git status was captured before review. After the review, the only new status entry is this report as an untracked file; prior staged, unstaged and untracked work is preserved. No API/network request, USER_DATA, API-key inspection, Responses Generation, campaign activation, Owner Approval consumption, Ledger/database mutation, migration, real-provider unlock, commit, push or deployment occurred.
