# P5 WP3 — Automated Input Token Count Readiness Assessment

**Assessment date:** 2026-11-23  
**Scope:** Read-only review of the existing WP1.1 Windows API Runner and WP2 P5 Input Token Count bridge. No API requests, credentials, approval, or Ledger operations were used.

## Executive Summary

**Recommendation: NO-GO for unattended WP3 automation in the current state.** The code has a narrow count-only host Runner, a strict P5 package/reconciliation bridge, digest-bound count evidence, and offline Fake Transport test evidence. The actual Windows Host acceptance, Windows Credential Manager, Docker exchange mount/ACLs, and real count acceptance remain unverified. The current Runner is explicitly manual-triggered and requires typing `EXECUTE`; it is not an automated trigger service.

Two code-level issues must be addressed before relying on automation: `WindowsHostTokenCountExchange.load_prepared()` is defined twice, so the later, weaker definition shadows the stricter one; and the host Runner has no supported startup reconciliation interface for stranded `IN_PROGRESS` requests. Existing unique state constraints prevent redispatch of the same Case/Run/operation/payload tuple, which fails closed, but also leave interrupted work requiring manual database-level reconciliation.

WP3 is feasible as a narrowly scoped **count-only host-trigger workflow** without changing the P2 provider contract or enabling Generation. Preserve per-request human confirmation for the first automated-trigger MVP. If human confirmation is to be replaced, introduce a separate, one-use authorization explicitly bound to the exact count package digest and operation; existing paid Generation authorization is not currently a count permit and must not be repurposed implicitly.

## 1. Current Architecture and Verified Capabilities

### Docker/P5 side

- `src/ai_copilot/windows_runner_exchange.py` prepares a count-only package from a validated P5 Brief and `P5_PAID_ACCEPTANCE` ProviderRequest. It binds Case ID, Run ID, manifest digest, Brief digest, provider request digest, approved model, full payload digest, and count projection digest.
- `collect()` validates the response package identity and strict field set, HTTP 200, Runner success state, OpenAI request ID, count cap (25,000), returned model family when supplied, and recomputed payload/projection digests before creating `ExactTokenCount` evidence.
- `src/ai_copilot/token_count_evidence.py` rechecks the exact current wire payload, model, cap, Case, Brief, Run, manifest, request IDs, and response package digest. Runner-origin evidence is registered in a process-local verification set; after a P5 process restart, the exchange must be reloaded and the response recollected before gates accept that evidence.
- `EightCallCampaign.reserve_paid()`, attempt start, paid preflight, and atomic dispatch claim independently require exact token evidence for paid mode. Reservation also checks paid authorization and the matching owner slot approval. This is Generation-side gating; the count bridge itself does not reserve or dispatch a paid Generation attempt.
- `src/ai_copilot/provider.py` keeps `REAL_PROVIDER_DISPATCH_LOCKED = True`. The Windows Runner supports only `input_token_count`; no Responses Generation operation is available through it.

### Windows Host Runner

- `tools/windows_api_runner/api_runner.py` fixes the destination to `/v1/responses/input_tokens`, allows only operation `input_token_count` and model `gpt-6-luna`, validates strict package fields and canonical payload SHA-256, rejects credential-shaped content, disables redirects and proxies, and performs no retry.
- `WindowsCredentialManager` reads one fixed Generic Credential target only on Windows. The Runner retrieves the credential only after the operator confirms. The CLI prints request metadata and requires the literal `EXECUTE`.
- Host-local SQLite state is kept under `%LOCALAPPDATA%`, outside the exchange. It records `RECEIVED`, `IN_PROGRESS`, `SUCCEEDED`, `FAILED_BEFORE_DISPATCH`, `FAILED_AFTER_DISPATCH`, and `UNKNOWN`. Unique request ID and Case/Run/operation/payload constraints block duplicates. Transport uncertainty and response persistence failure become `UNKNOWN`.
- The response package is reconciled by the P5 bridge against the original request identity. The protocol is a file exchange, not an authenticated host-to-container service.

### Existing verification evidence

The consolidated WP1.1 + WP2 report records 79/79 focused offline integration tests passing, Runner 11/11 after the final security guard, and 11/11 affected bridge/archive lifecycle tests after pinned-corpus binding. These tests used Fake Transport/synthetic fixtures and did not exercise Windows Credential Manager, Windows ACLs, Docker Desktop mounts, or a real API request. This assessment did not rerun tests.

## 2. Remaining Windows Host Acceptance Requirements

The WP1.1 report explicitly marks host acceptance as blocked/pending. Outstanding items are:

1. Owner-managed revocation/rotation of the previously exposed credential, followed by provisioning a replacement into the fixed Windows Credential Manager target. This audit did not inspect credential status.
2. Run the boolean credential availability check on Windows; it must reveal only `PRESENT`/`MISSING`.
3. Verify the host OS/Python requirements and native Credential Manager read path.
4. Create and validate the deployment-owned exchange directories and bind mounts. The container should write requests and read responses only; the Runner state database must remain host-only. Verify Windows ACLs and the actual Docker Desktop path mapping.
5. Execute documented Windows host package/schema/security tests. Do not count Linux Fake Transport tests as host acceptance.
6. If a separately authorized acceptance count is later performed, manually confirm the exact Case/Request/model/digest and record the actual HTTP result. A timeout or uncertain result remains UNKNOWN and must not be resent.

No Docker Compose, Dockerfile application configuration, or Dev Container mount definition was found by the prior WP1.1 repository inspection; the mount remains deployment-owner configuration. No real Input Token Count request was made under the WP1.1 + WP2 task.

## 3. WP3 Automation Feasibility

The P5 package and validation path is a viable foundation for automation, but the current lifecycle is not automated:

- `prepare()` writes a request package; there is no watcher, queue consumer, IPC endpoint, or host-side trigger integration.
- The host CLI accepts a specific request file and always prompts for `EXECUTE`; this is intentional manual execution, not an unattended runner.
- P5 `collect()` is a separate reconciliation step. The Docker/P5 process must retain or reconstruct the exact trusted Run/Brief/ProviderRequest, reload the package, and recollect the response.
- Request and response exchange directories cross a trust boundary. The host checks package digests, but the response package is not digitally signed. Host-only Runner state is not exposed as an authenticated status API to P5.
- The Runner state store blocks duplicate attempts but exposes no supported list/status/reconcile command. A crash after `IN_PROGRESS` leaves a durable state that blocks resubmission; the operator currently needs a separately designed safe reconciliation path.

Accordingly, WP3 can automate **package detection, validation, one-shot launch orchestration, and response collection** while retaining an explicit confirmation boundary. It should not begin as a background daemon or treat file arrival as authorization.

## 4. Confirmed Issues and Minimum Changes

### Required before WP3 automation

1. **Remove the duplicate `load_prepared()` definition** in `src/ai_copilot/windows_runner_exchange.py`. The first definition (currently around lines 157–194) checks exact types, profile/model, `review.verify()`, Brief binding, and pinned Case/Run identity. A second definition (around lines 196–225) replaces it at import time and omits those checks. Keep one implementation with all required checks and add a focused shadowing/regression test.
2. **Add a narrow host trigger interface.** Prefer a manually started host command that processes one exact request ID/package, or a foreground polling command that requires explicit operator confirmation for each package. Do not add a general-purpose HTTP listener, arbitrary URL/operation support, or a background auto-executor.
3. **Add a supported state inspection/reconciliation command** for the host-local state store. It must show only safe metadata, distinguish pre-dispatch failure from `IN_PROGRESS`/`UNKNOWN`, and never automatically resend those states. A stranded `IN_PROGRESS` must be treated as potentially dispatched unless positive evidence proves otherwise.
4. **Make the exchange boundary explicit and verified.** Add startup checks for configured canonical request/response paths and expected access mode, and document/test that the container cannot write response packages or read host state. If mount permissions cannot be reliably inspected from the Runner, require an owner-run Windows acceptance check and make its result a prerequisite rather than claiming programmatic proof.
5. **Persist/reconcile the P5 package state safely.** Ensure the trigger selects only complete, validated packages; maintain the one-time Runner tuple; atomically avoid two host processes accepting the same package. Add a host process lock or equivalent single-runner guard if tests show concurrent Runner invocations can race across different request IDs for the same logical count operation.

### Authorization boundary

For the smallest safe WP3, retain manual `EXECUTE` confirmation in the host process. Automation may prepare and surface the request but must not infer authorization from a Docker-written file. If an approved policy later replaces the prompt, implement a count-only one-use permit bound to request ID, Case ID, Run ID, operation, model, payload digest, expiry, and intended host; consume it atomically in host-local state before transport. Existing Owner Approval/paid authorization binds Generation reservation/request semantics and is not currently specified as a token-count authorization. Reusing it would require an explicit design decision and tests; never weaken the paid gate or consume Production Owner Approval for counting.

## 5. Security and Reliability Risks

| Severity | Finding | Risk / current control |
|---|---|---|
| HIGH | Duplicate `load_prepared()` implementation shadows stricter checks | Restart reload can bypass validation of exact `ValidatedBrief`/`ProviderRequest` types, approved profile/model, Brief verification, and pinned case-to-Run identity. Although other checks remain, the reload gate is weaker than intended. |
| HIGH | Windows Host and exchange mount are unverified | The security boundary depends on Credential Manager isolation, host-only SQLite, narrow ACLs, and response read-only access from Docker; none has native acceptance evidence. |
| HIGH | No state reconciliation interface for `IN_PROGRESS`/`UNKNOWN` | No automatic redispatch is good fail-closed behavior, but interruption can strand a count request without an operator-facing safe recovery path. A new request ID does not prove the old request was not dispatched. |
| MEDIUM | No automated trigger exists | File creation cannot itself authorize an API call; a naive watcher would weaken the explicit confirmation boundary. |
| MEDIUM | In-memory trust registration for Runner evidence | After restart, evidence must be re-collected. This fails closed but requires durable package availability and reproducible trusted Run context. |
| MEDIUM | Exchange response is not cryptographically authenticated | Identity hashes detect mismatch with the expected payload, but do not authenticate who wrote the response. Trust currently relies on host Runner state, filesystem ACLs, and controlled response directory ownership. |
| MEDIUM | Existing same-tuple uniqueness is intentionally conservative | Even `FAILED_BEFORE_DISPATCH` cannot be rerun for the same Case/Run/operation/payload tuple. Safe but may require a fresh Run/payload or explicit audited recovery policy. |
| LOW | Real count acceptance remains unperformed | API contract/model compatibility in this configured Windows environment has not been demonstrated; do not infer it from Fake Transport tests. |

## 6. Dependencies and Blockers

- A Windows 10/11 host with supported Python and the repository code.
- Owner-rotated credential provisioned in Windows Credential Manager; no key inspection by this assessment.
- Deployment-owned exchange directory and bind mounts with verified narrow ACLs; host state excluded from Docker.
- Resolution of duplicate `load_prepared()` and focused regression coverage.
- Safe foreground trigger and operator-readable UNKNOWN/IN_PROGRESS reconciliation workflow.
- A documented authorization rule for each count request. Current manual confirmation is the clear, implemented boundary.
- If real API acceptance is part of WP3 acceptance, separate explicit authorization and exactly one manually confirmed count request; no such call is included in this readiness assessment.

## 7. Recommended WP3 Scope and Acceptance Criteria

Keep WP3 limited to Input Token Count; do not add Responses Generation or modify the P1 response schema, P2 `DecisionProvider` contract, P3 Ledger schema, Owner Approval semantics, or Real Provider lock.

Recommended sequence:

1. Fix the duplicate reload method and add the focused regression test.
2. Implement a foreground, single-request host trigger over the existing strict exchange package. Retain manual confirmation for each request. Validate the complete package and exact digests immediately before loading the credential and again before transport.
3. Add a safe status/reconciliation view. Never retry `IN_PROGRESS`, `UNKNOWN`, `FAILED_AFTER_DISPATCH`, or completed states. Require explicit operator reconciliation of ambiguous outcomes; preserve original request identity.
4. Verify dual-directory mount/ACL behavior on Windows, with response directory read-only from Docker and state DB inaccessible to Docker.
5. Exercise concurrent host invocation tests, duplicate package tests, crash-before/after transport tests, response-write failure, and restart recollection using isolated state DB and Fake Transport.
6. Perform Windows Credential Manager and package tests on the actual host. Keep any live count acceptance a separately authorized, one-request operation; report it independently from offline tests.

WP3 acceptance should require: no key in Docker or exchange; strict count-only allowlist; exact payload and projection digest matching; a single host execution per approved request; per-request human confirmation (or separately approved one-use count permit); durable host state; no automatic retry; safe UNKNOWN reconciliation; response identity verification; focused offline tests passing; native Windows credential/mount checks passing. A real API request is not necessary to claim offline automation correctness, but remains required if acceptance specifically claims real endpoint compatibility.

## 8. GO / NO-GO

**NO-GO for automated or unattended Input Token Count execution now.** Do not build/run a watcher that dispatches on package arrival and do not bypass the manual confirmation prompt.

**Conditional GO to implement WP3 locally** after the duplicate `load_prepared()` is corrected, a bounded foreground trigger and safe reconciliation behavior are specified, and the confirmation/authorization model remains explicit. **GO for host acceptance only** after owner-managed credential rotation/provisioning and Windows exchange/ACL verification. Real Provider Generation remains locked and is outside this assessment.

## Safety and Repository Confirmation

- No source code, tests, configuration, Docker settings, Ledger, Archive, or credentials were modified or accessed for secret contents.
- No API/network request, Token Count call, Responses Generation, Owner Approval operation, or Ledger reservation was performed.
- Existing staged, unstaged, and untracked changes were preserved. Git status was inspected before work; the only permitted new artifact from this assessment is this report.
- No commit, push, deployment, or destructive Git operation occurred.
