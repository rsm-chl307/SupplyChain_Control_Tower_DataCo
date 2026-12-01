# WP3.5-B Generation Security Verification Plan

This plan covers the existing manual Windows Generation handoff. It authorizes no real request, formal credential access, paid Ledger/Archive operation or production key provisioning. `NATIVE_FAKE_PASS` in WP3.5-A establishes only the isolated Fake path. Each test retains a case/Run/UUID, digest, outcome and sanitized error; no password, API key or private key is retained.

**Formal WP3.5-B Fake checkpoint (2026-11-25): PASS.** The first Host security script attempt returned exit code 1 at the PowerShell native stderr boundary before a verified unittest result; its evidence remains inconclusive. The corrected `tmp/WP3_5_B_WINDOWS_SECURITY_ACCEPTANCE.ps1` uses `Start-Process` with separate stdout/stderr files and preserves the Python exit code. The Owner's actual Windows PowerShell 5.1 run reported `PYTHON_EXIT_CODE=0`, `Ran 13 tests in 0.512s`, `OK`, `TEST_COUNT=13` and `WP3.5-B HOST FAKE SECURITY PASS`. Evidence: `C:\Users\kenop\AppData\Local\Temp\WP35BHostSecurity_87dffce36b6c468aafe06b1ddc781e79`. Real API calls, Credential Manager access and Count Worker Task changes were each reported as zero. This is Fake Host acceptance only; B07 and B17–B20 remain unexecuted.

**Environment key:** LF = Linux/Container offline with temporary SQLite/Archive and ephemeral keys; WH = native Windows Host with isolated test state; HC = Windows Host ↔ Container Fake exchange; CS = Owner-controlled Windows credential security; RP = separately authorized real provider; PD = separately authorized production data. “Owner” in the authorization column means a separate explicit Owner action, never inferred from this plan.

## Offline/Fake security and Owner Gate

| ID | Objective | Preconditions | Procedure | Expected result | Failure behavior | Evidence to retain | Risk | Authorization | Environment |
|---|---|---|---|---|---|---|---|---|---|
| B01 | Password and request scope | Synthetic verifier; signed proposal | Try correct, wrong, empty password; alter UUID/Case/Run/payload/cost after display | One correct password authorizes exactly one unchanged proposal | Wrong/missing/changed input rejects before proof or transport | Test ID, proposal digest, redacted outcome | HIGH | Current Fake scope | LF |
| B02 | Expiry, nonce and signature | Ephemeral distinct Host/issuer keys | Generate two proofs; advance clock; corrupt proof; verify with wrong public key | Nonces differ; expired/tampered/wrong-key proof rejected | No Ledger claim | Proof digest, key IDs, failure class | HIGH | Current Fake scope | LF |
| B03 | Permit scope and revocation | Signed Fake permit; temp Host SQLite | Change UUID/namespace/Case/Run/model/payload/limits; expire; revoke before claim | Only exact, live, unrevoked permit can claim | No credential read or transport | Permit digest, SQLite state, sanitized error | CRITICAL | Current Fake scope | LF |
| B04 | Durable one-use claim | Temp Host SQLite | Claim once; duplicate same permit; new permit with same UUID/case-run; reopen DB | Subsequent claims rejected across restart | Original claim remains non-retryable | Claim state and row counts | CRITICAL | Current Fake scope | LF |

## Windows Host and credential security

| ID | Objective | Preconditions | Procedure | Expected result | Failure behavior | Evidence to retain | Risk | Authorization | Environment |
|---|---|---|---|---|---|---|---|---|---|
| B05 | Host Owner Gate native Fake | Deployed Generation CLI; synthetic test verifier only | Run corrected isolated Host test script; inspect `TEST_COUNT`, Python exit code and complete stdout/stderr | 13 or more tests, exit 0, PASS; no formal credential target | Nonzero Python exit is FAIL; infrastructure/discovery failure is BLOCKED; no real dispatch | Exact staging path, stdout/stderr logs, exit code and PASS/FAIL/BLOCKED | HIGH | Current Fake scope; Owner runs Host script | WH |
| B06 | Credential provider boundary | Inject FakeCredentials and inaccessible-provider stub | Verify malformed package, invalid permit and absent credential; inspect response/log artifacts for synthetic sentinel | Credential lookup occurs only after durable claim; no sentinel in outputs | Missing credential becomes terminal pre-dispatch state | Call counts, sanitized output, state | CRITICAL | Current Fake scope | LF/WH |
| B07 | Real Credential Manager access | Formal credential provisioned by Owner | Owner-controlled presence/lookup check without exposing value | Explicitly observed Host-only access | Stop on missing/inaccessible credential | Boolean status only | CRITICAL | Separate Owner approval | CS |
| B08 | Key separation and pinning | Ephemeral distinct keys | Verify proposal/permit with pinned issuer public key and Host proof/response with pinned Host public key; swap keys | Correct signatures accepted; swaps rejected | No claim or collect on wrong signer | Public-key IDs, digest, outcome | CRITICAL | Current Fake scope | LF/WH |

## Host/Container Fake integration

| ID | Objective | Preconditions | Procedure | Expected result | Failure behavior | Evidence to retain | Risk | Authorization | Environment |
|---|---|---|---|---|---|---|---|---|---|
| B09 | Same-UUID handoff | Trusted synthetic Run, Brief, exact ProviderRequest and count evidence; temp Ledger/Archive | Proposal → Host proof → P5 claim/permit → Fake transport → signed response → collect | UUID, summary/proposal/payload/count digests and scope match at every boundary | Any mismatch halts before next stage | Proposal, proof, permit, response digests; Archive event IDs | CRITICAL | Current Fake scope | LF/HC |
| B10 | Response signature/digest and duplicate | Fake Host response | Corrupt signature, raw bytes, SHA-256, UUID; copy same response twice | Corruption rejected; duplicate collect cannot create a second completed evaluation | Ledger HELD/UNKNOWN; no redispatch | Original and corrupted hashes, archive count | CRITICAL | Current Fake scope | LF |
| B11 | Archive and Ledger integrity | Temp Ledger/Archive | Fail Intent append; fail Result append; inspect accounting and immutable events | No dispatch after Intent failure; Result failure holds attempt; no double financial entry | Stop case | Event count, attempt state, error | CRITICAL | Current Fake scope | LF |
| B12 | Null usage/charge | Fake response with absent usage and charge | Dispatch/collect; inspect Host response and Ledger | Null remains null; charge pending/UNKNOWN/HELD blocks next case | No zero default or fabricated charge | Signed response metadata, Ledger state | HIGH | Current Fake scope | LF/HC |

## Crash, restart and failure injection

| ID | Objective | Preconditions | Procedure | Expected result | Failure behavior | Evidence to retain | Risk | Authorization | Environment |
|---|---|---|---|---|---|---|---|---|---|
| B13 | Crash before claim | Valid Fake package; temp Host DB | Inject failure before `claim()` | No transport and no claim; original UUID remains inspectable | No automatic substitute UUID | State row count and exception type | HIGH | Current Fake scope | LF |
| B14 | Crash after claim, before transport | Claimed Fake permit; no transport call | Simulate process loss and call `recover_unfinished()` on reopen | CLAIMED → UNKNOWN; duplicate claim rejected | No retry | Permit digest, state before/after | CRITICAL | Current Fake scope | LF |
| B15 | Crash after transport, before response write | Fake transport returns; inject persistence failure | Reopen Host state; attempt duplicate dispatch | UNKNOWN persists; exactly one Fake transport call | No retry or replacement UUID | State, Fake call count, retained raw response if any | CRITICAL | Current Fake scope | LF |
| B16 | Ambiguous transport / lost response | Fake timeout or missing Container response | Restart and collect | UNKNOWN/HELD; sequence stops | Operator reconciliation only | Original UUID, missing-file evidence, state | CRITICAL | Current Fake scope | LF/HC |

## Real provider and production data boundaries

| ID | Objective | Preconditions | Procedure | Expected result | Failure behavior | Evidence to retain | Risk | Authorization | Environment |
|---|---|---|---|---|---|---|---|---|---|---|
| B17 | Model and Responses endpoint compatibility | Fresh trusted payload; charged-request approval and cost gate | One separately authorized controlled Generation call | Actual returned model, HTTP, usage and request ID verified | Stop on error or UNKNOWN; no retry | Redacted provider request/response metadata and digests | CRITICAL | **Separate real API authorization** | RP |
| B18 | Formal key and Owner credential provisioning | Owner-defined key custody and ACLs | Owner provisions formal verifier, separate Host signing key and pinned issuer/Host public keys | Explicit trusted-key inventory; no private key enters Container | Block dispatch if any anchor missing | Public key IDs and custody attestations only | CRITICAL | **Separate Owner action** | CS |
| B19 | Production Ledger/Archive/approval | Owner-approved production stores and migration review | Inspect paid preflight, Intent, one-use claim, Result and charge provenance | No dispatch without all gates; charge verified before next case | UNKNOWN/HELD stops campaign | Immutable event IDs, accounting references | CRITICAL | **Separate Owner authorization** | PD |
| B20 | Eight-case paid evaluation readiness | B17–B19 complete; fresh count evidence per case | Review case-by-case budget, token cap, real transport and human scoring | Independent Go decision; WP4 remains separate | No paid sequence without authorization | Signed checklist and case register | CRITICAL | **Separate Owner authorization** | RP/PD |

## Execution and evidence rules

B01–B04, B06 and B08–B16 were exercised offline with Fake Credentials, Fake Transport and isolated temporary databases; the exact overlapping suites are recorded in `WP3_5_B_IMPLEMENTATION_AND_STAGED_VERIFICATION_REPORT.md`. WP3.5-A supplies one Native Fake B09 path. B05 was executed on Windows with 13 passing Host Fake security tests. These results do not substitute for credential/key or production tests. B07 and B17–B20 remain **not authorized/not executed** within WP3.5. Preserve original UUIDs and evidence; never retry UNKNOWN or treat missing usage/charge as zero. Independent Host SQLite, Container Ledger and Archive transactions do not provide distributed exactly-once delivery.
