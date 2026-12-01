# P5 Final Generation Readiness Review — MVP Scope

## Recommendation

**BLOCKED for EV-01 Generation at this time.** The local archive-first workflow and its offline safety gates are in place, but this review found no current EV-01 Run/payload with usable exact token evidence, and Real Provider Dispatch remains locked with no separate Generation authorization in scope. No Generation or Token Count request was attempted.

This is an MVP-specific decision. It does not require the other seven cases, production archive migration, or full regression to be completed before an independently authorized first EV-01 attempt. The required EV-01 payload must first have exact count evidence for the same live Run and bytes, and the Owner must separately authorize Generation and any necessary provider unlock.

## Nine Readiness Checks

| # | MVP requirement | Status | Evidence and relevance to EV-01 |
|---|---|---|---|
| 1 | Fresh Trusted Run and exact Payload Identity | **NOT VERIFIED** | WP4.6.2 Fake lifecycle tests demonstrate a fresh synthetic Run, Brief, and payload identity carried through Intent/Result. No current EV-01 Run/payload is prepared for a real attempt. WP4 Final records the previous fresh-Run/count sequence as not started and the temporary Run lifecycle as expiring. |
| 2 | Input Token Count Evidence binding and validity | **BLOCKED** | `require_exact_token_count()` checks case, model, full payload digest, count projection digest, HTTP 200, request ID, cap, and applicable Brief/request bindings. The evidence in `token_count_evidence.py` belongs to earlier counted Runs. WP3 and WP4 Final state those Runs are closed/stale for the next generation payload. A matching EV-01 exact count is required before dispatch. |
| 3 | Budget and Authorization Preflight | **PASS** | `reserve_paid()` enforces the local USD 0.02 slot and USD 0.16 campaign ceilings; the read-only dispatch preflight and atomic one-use claim recheck paid authorization and exact reservation binding. Owner paid authorization is not granted by this review and must be separately supplied before Generation. These local limits are not a provider-side hard-charge guarantee. |
| 4 | Archive Intent/Result lifecycle | **PASS** | WP4.6.2 added append-only, digest-linked Intent/Result events and Provider archive-first dispatch. WP4.6.3 adds explicit legacy extension; its six focused tests pass, including preserving old Generation/Evaluation history and completing a Fake Dispatch Lifecycle after extension. Production archive migration is not performed here. |
| 5 | Ledger claim, UNKNOWN/HELD, and no redispatch | **PASS** | Existing unique one-use claim and reservation gates remain. WP4.6.2 Fake Transport tests cover Result archive failure, UNKNOWN, restart, and zero resubmission; `record_paid_result()` holds UNKNOWN pending Owner reconciliation. Archive and Ledger remain separate transactions; no exactly-once external delivery is claimed. |
| 6 | Real Provider Lock remains effective | **PASS** | `REAL_PROVIDER_DISPATCH_LOCKED` remains `True`; the no-transport path is denied. This is the intended safety state and also means live EV-01 Generation cannot run until separately reviewed and authorized. |
| 7 | P1 Strict Schema and Evidence Validation | **PASS** | Existing closed response schema and evidence checks remain unchanged. Prior focused synthetic tests exercise acceptance/rejection; the Provider runs P1 validation after Result archival. **Live model compatibility is NOT VERIFIED**, but Owner Decision OD-03 defines EV-01 as the first real compatibility test, so prior live compatibility evidence is not an MVP prerequisite. |
| 8 | Response, Usage, and Charge traceability | **PASS** | Result events and legacy Generation records retain response bytes/digest, provider request ID, returned model, and usage provenance. Missing charge remains null and does not become zero; Owner billing reconciliation supplies later charge provenance. Actual live response/usage/charge is not yet available and subsequent cases remain held until accounting is reconciled. |
| 9 | Synthetic Test Approval vs Production Approval isolation | **PASS** | WP4.6.2 tests use temporary SQLite stores and distinct synthetic verifier material; a test approval is rejected by a separate verifier-bound Ledger, and the real provider lock remains asserted. No production approval or store was used. |

## MVP Blockers and Later Limitations

### Blocks an EV-01 attempt now

1. **No usable EV-01 count for the intended Run/payload.** The archived WP2 counts are digest-bound to closed Runs and cannot authorize a new Run. Obtain separately authorized exact token evidence for the exact EV-01 payload intended for Generation, keeping the same Run and bytes alive through both steps.
2. **No separate Generation authorization; Real Provider remains locked.** This work authorizes only local compatibility work and Fake Transport tests. Do not infer Generation authorization from this readiness review.

### Does not block the first EV-01 attempt once authorized

- **Live P1/model compatibility is unverified.** Per OD-03, EV-01 is the compatibility test; keep the strict schema and stop the sequence if validation fails.
- **Actual charge is not known before dispatch.** The workflow records absent charge as null and holds UNKNOWN until Owner billing reconciliation. This can block the next case and final evaluation, but it is expected for the first EV-01 attempt and is not evidence of zero cost.
- **Legacy archive migration is not performed automatically.** A target legacy archive must be explicitly extended before use. This is a target-environment preparation step, not a requirement to migrate production data during this review.
- **No full regression was run.** Existing evidence was reused where unaffected; only the six new Legacy Archive compatibility checks were run in this stage.

## Evidence and Test Scope

Inspected/referenced: WP3 Generation Readiness Review; WP4 remediation, WP4 Final Paid Readiness, WP4.6 Owner Decision, WP4.6.1 Dispatch Archive, WP4.6.2 Archive Lifecycle reports; `provider.py`, `eight_call_campaign.py`, `evaluation_archive.py`, `token_count_evidence.py`, response contract, and existing focused test reports.

Newly run for WP4.6.3: `tests.test_p5_wp4_6_3_legacy_archive_compat` — **6/6 PASS**. On the initial run, unittest also collected imported WP4.6.2 lifecycle and archive test classes (both 6/6 passed); one new test helper queried the wrong temporary archive path. The helper was corrected and the dedicated WP4.6.3 module passed cleanly. Existing token gate, strict schema, and Ledger evidence was otherwise reused from the cited reports; no full regression was run.

## Authorization and Safety Boundary

No API, Input Token Count, Responses Generation, or Real Provider Dispatch occurred. No production Ledger/Archive or database was modified, no production Owner Approval was consumed, no USER_DATA was used, and P1/P2/P3 contracts were not changed. The final status is a readiness assessment only and grants no permission to execute EV-01.
