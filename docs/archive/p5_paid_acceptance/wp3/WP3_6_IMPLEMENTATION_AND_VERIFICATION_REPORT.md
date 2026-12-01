# WP3.6 Implementation and Verification Checkpoint

**Status:** OFFLINE QUALIFICATION IN PROGRESS; formal security and Windows/production gates BLOCKED pending Owner decision/action. No production or live-dispatch qualification is claimed.

**WP3.6.2-A update (2026-11-25):** Owner authorized an external P5 issuer architecture. The Container-side formal issuer key loader and provisioner now fail closed. An isolated Host-owned Fake issuer verifies synthetic Claim/Intent rows, signed Owner proof and exact request binding, then makes a durable one-use signed Permit. See `WP3_6_2_A_EXTERNAL_P5_ISSUER_ARCHITECTURE.md` and `WP3_6_2_A_EXTERNAL_P5_ISSUER_IMPLEMENTATION_REPORT.md`. Final focused run: 9 issuer tests passed in 89.684 s; 19 Permit/Authorization/Deployment regressions passed with 10 subtests in 0.29 s; 19 existing Fake Host/Ledger regressions passed with 5 subtests in 245.85 s; one Host-only Fake file-exchange test passed in Container in 0.088 s; 26/26 source manifest hashes match. These suites overlap and are not summed. **Formal production issuer remains BLOCKED:** both paid Claim and Archive Intent authority are Container-owned, and the current Host Owner gate requires an already issuer-signed Proposal. The Fake issuer is not a production authority or a complete formal handoff. Owner's Windows read-only preflight showed installed/source mismatch and absent issuer public pin; no Windows deployment or Native Fake execution occurred. Prior paragraphs below describe the pre-authorization baseline and are retained as history.

## WP3.6.0 — Baseline and gap analysis

Source of truth: `WP3_6_PRODUCTION_READINESS_PLAN.md`, WP3.5-A/B reports, and repository source inspected on 2026-11-25. The worktree already contained extensive unrelated tracked and untracked changes; none may be reset or overwritten.

### Inventory and trust boundaries

```text
Container (trusted Run/Brief/ProviderRequest, exact count evidence)
  -> paid preflight + Archive Intent + Ledger claim + P5 issuer-signed Proposal/Permit
  -> exchange package (public identity and payload; no API credential)
Windows Host (pinned issuer public key, Owner verifier, Host signing private key)
  -> password-bound Host proof -> permit verification -> durable Host claim
  -> Windows Credential Manager -> fixed Responses endpoint
  -> Host-signed response -> Container Collect/P1/Archive Result/Ledger outcome
```

| Component | Verified repository implementation | Environment state |
|---|---|---|
| Generation Host CLI | `tools/windows_api_runner/generation_host.py`; separate from Count Worker; fixed Responses endpoint; credential lookup after Host claim. | WP3.5 Fake Windows acceptance supplied by Owner; formal credential and real transport unverified. |
| Credential | `api_runner.py:WindowsCredentialManager`, target `SupplyChainCopilot/OpenAI`; `generation_owner.py` uses a distinct verifier target; `generation_host.py` uses a distinct signing target. | No credential/Owner verifier read or configuration attempted here. Validity/revocation cannot be proven offline. |
| Public/private anchors | Host pins issuer public bytes; Container pins Host public bytes; private seeds live in separate proposed locations. | Formal key presence, ACL, backup and pin matching unverified. No private key accessed. |
| Host SQLite | `generation_permit.py:HostGenerationPermitState`; one-use claims, revocation and restart UNKNOWN recovery. | WP3.5 Fake state only; existing Runner SQLite not opened or modified. |
| Paid Ledger | `eight_call_campaign.py:EightCallCampaign`; `host_owner_claims` table only in newly provisioned paid draft; claim uses existing paid gates. | Production paid schema/path and historical rows unverified; legacy compatibility is a gap. |
| Archive | `evaluation_archive.py:GenerationEvaluationArchive`; separate SQLite, append-only Intent/Result, explicit legacy Event extension. | Production archive location/schema/event history unverified; no migration performed. |
| Exchange | Separate Generation proposal/authorization/request/response files, bound by UUID and digests. | WP3.5 isolated Fake paths verified; production ownership/ACL and active exchange path require Host inspection. |
| Deployment | `deploy_generation.ps1` verifies manifest and Generation dependency; stages seven files and preserves Count Task/SQLite. | Owner reported 25/25 Host manifest match; Count Task Ready; no production deployment performed here. |
| Policy/state | `REAL_PROVIDER_DISPATCH_LOCKED=True` remains the required Container lock; Auto-Run disabled in WP3.5 Host evidence. | Current Host policy and task state require a fresh read-only Host check before any formal operation. Historical real EV-01 UNKNOWN remains unresolved. |

### Gap register and dependency map

| Gap | Severity | Stage / dependent decision |
|---|---|---|
| Formal API credential access, ACL, rotation and provider-side revocation state unverified | Critical | .1; Host/Owner controlled. Presence alone cannot prove validity. |
| Formal Host and issuer keys/verifier, pin inventory, rotation and historical signature verification unverified | Critical | .2; Owner-controlled provisioning. |
| Production Ledger schema may lack `host_owner_claims`; production Archive event schema/path unknown | Critical | .3; read-only audit, isolated rehearsal, then separately approved migration if needed. |
| Host/Container transaction split and ambiguous dispatch recovery need native operational rehearsal | Critical | .4–.5; no distributed exactly-once claim. |
| Actual billed charge provenance unknown; usage is not settlement | High | .3/.6; must remain HELD without authoritative charge. |
| Real `gpt-6-luna` Responses behavior not verified | High | Future WP3.7; not a WP3.6 Fake test. |
| Historical real EV-01 UNKNOWN remains unresolved | High | Separate Owner close-out/namespace decision; do not alter here. |

**Evidence checklist:** source/Host manifest hashes; signed proposal/permit/response hashes and key IDs; read-only schema inventory; isolated backup/restore checksum; Fake fault-injection results; sanitized Windows account/ACL check; deployment/rollback evidence; Owner review of remaining Critical/High risks. No production path is inferred from a Fake directory. The dependency order is .1 credential boundary, .2 trust anchors, .3 data compatibility, .4 cross-boundary recovery, .5 operations, .6 final review; independent offline tests may proceed while Owner-controlled steps remain pending.

## Implementation and stage checkpoints

### WP3.6.1 — Credential boundary

`HostGenerationExecutor.dispatch()` now rejects a missing, non-string, empty or control/whitespace-bearing credential **after** the one-use Host Permit claim but **before** the transport transition. It records `FAILED_BEFORE_DISPATCH`, raises a sanitized error and cannot reuse the permit. The real Windows Credential Manager implementation and Count Worker remain unchanged. This local check cannot prove a credential is provider-valid, unexpired or unrevoked; those states require an Owner-controlled Host/real-provider qualification and cannot be inferred from a Boolean presence check. Existing Fake missing-credential, redaction and permit tests were retained; one focused invalid-value regression was added. No real credential was read.

### WP3.6.2 — Signing key separation and design conflict

Existing signature, expiry, nonce, wrong-key, revocation and restart behavior passed Fake regression. `inspect_public_key_pair()` checks that supplied **public-only** Host and issuer pins are distinct and records their SHA-256 IDs. Formal key provisioning/rotation is **BLOCKED**: `src/ai_copilot/generation_issuer_setup.py:provision_issuer_key()` writes a P5 issuer private seed to `ISSUER_PRIVATE_KEY_PATH`; `src/ai_copilot/windows_generation_dispatch.py:load_p5_issuer_signer()` loads it from the Container. The new Owner instruction explicitly forbids storing formal private keys in the Container. The Host key in Windows Credential Manager does not resolve this because the P5 issuer must independently attest the Ledger claim and Archive Intent. Moving issuer signing outside the Container would change the trust architecture; using the same Host key for both roles would weaken separation. Neither change was made. The Owner must choose whether to amend the Container-key constraint with a reviewed secure custody model or separately authorize an external issuer-signing architecture that independently verifies the P5 paid gates. No formal key was read, generated, imported or rotated.

### WP3.6.3 — Ledger and Archive qualification

New `src/ai_copilot/wp36_qualification.py` inspects structural schema through read-only SQLite connections, reports missing/partial `host_owner_claims`, checks required uniqueness and foreign-key structure, and inspects Archive version/digest and Event/append-only trigger presence. Its online-backup rehearsal creates a **new destination under the system temporary root**, captures uncheckpointed WAL data, extends only the copied legacy paid Ledger schema, and refuses an existing destination, symlink, corrupt/incomplete source or partial host table. Tests use temporary synthetic databases and the existing synthetic paid-draft fixture. The source Ledger and Archive are not migrated. The paid Ledger has no dedicated schema-version marker in this contract (`PRAGMA user_version` is reported); a complete production compatibility assessment still needs Owner-specified paths and manifest/history review. Actual charge source remains unverified. A trigger check alone is structural evidence, not proof that every historical event is authentic.

### WP3.6.4 — Host/Container boundary

The existing Fake Owner proof, Permit, Host durable claim, signed response, Container Collect, Archive and Ledger tests were rerun. The original UUID remains non-retryable after uncertain transport and Host restart. No production handoff, actual Host/Container restart or paid charge settlement occurred in this stage. The design still has separate Host, Ledger and Archive transactions and makes no distributed exactly-once claim.

### WP3.6.5 — Deployment and operations

The Generation-only deployer now supports a reviewed source upgrade: an installed Generation file may change only if its current bytes match the **previous installed manifest**. It stages and hashes the new file, backs up the old file and manifest, updates only Generation files, verifies the installed digest, and restores replacements on failure. An unexplained installed hash still stops before overwrite. Count Worker implementation/Task/SQLite and Auto-Run behavior are unchanged. The source manifest was refreshed for `generation_host.py` and `deploy_generation.ps1`; all 25 source hashes and the Count deployer hash match. The Host is still running the earlier WP3.5 source, so a Windows source/installed manifest mismatch is expected until a separately approved upgrade. `tmp/WP3_6_WINDOWS_READ_ONLY_PREFLIGHT.ps1` and `WP3_6_OPERATIONS_RUNBOOK.md` provide a Host inventory and recovery procedure; neither was executed on Windows. PowerShell 5.1 syntax and rollback behavior cannot be proven in this Container.

### WP3.6.6 — Readiness decision

**BLOCKED — not a Production-Ready Candidate.** Critical open items: the formal issuer-private-key location conflicts with the new security constraint; actual credential/Owner verifier and formal key qualification are absent; production Ledger/Archive compatibility and safe migration have not been established. High open items: actual charge provenance, historical real EV-01 UNKNOWN, real model/endpoint behavior and provider-side financial exposure. No High-risk exception has been accepted. The mandatory Host, production-store and Owner-review gates are incomplete. WP3.7 remains unauthorized.

| Threat / boundary | Existing control | Qualification gap / severity |
|---|---|---|
| Forged Container package or changed payload | P5 issuer signature, exact payload/count digests, Host pinned public key, Owner proof and one-use Permit | Formal issuer key custody conflicts with current constraint; **Critical**. |
| Host credential exposure | Credential Manager lookup only after durable claim; sanitized Host errors; no key in package | Real account ACL, lookup and credential lifecycle unverified; **Critical**. |
| Replay, interrupted write or lost response | Unique Host claim, restart UNKNOWN, Ledger HELD, append-only Archive | Native production failure recovery and independent transaction reconciliation unverified; **Critical**. |
| Fabricated charge or uncontrolled spending | Charge remains null/HELD without evidence; local token and cost limits | Authoritative bill source and provider hard limit absent; **High**. |
| Replaced public pin or compromised signing key | Exact key ID and signature validation; separate Host/issuer roles | Formal pin ACL, rotation, historical verification and compromise drill absent; **Critical**. |

**Financial exposure assessment:** the signed 20,000-micro-USD per-slot ceiling is a local authorization policy, not a provider-enforced spend cap. No real billing evidence or actual charge reconciliation was obtained in WP3.6. A successful Fake P1 response with null charge still leaves the Ledger UNKNOWN/HELD. No paid sequence can be released by the current evidence.

| Stage | Status | Files, tests, evidence and next step |
|---|---|---|
| WP3.6.0 | Repository baseline COMPLETE; Host/production inventory unverified | This report and prior WP3.5 evidence. Await read-only Host inventory. |
| WP3.6.1 | Offline Fake check COMPLETE; formal credential qualification BLOCKED | Generation Host check and Fake tests; Owner-controlled native credential review later. |
| WP3.6.2 | Ephemeral/public-pin checks COMPLETE; formal key design BLOCKED | Existing signature tests + public pair test; Owner architecture decision required. |
| WP3.6.3 | Isolated schema/backup rehearsal COMPLETE; production data qualification BLOCKED | New qualification module/tests; production paths and migration approval absent. |
| WP3.6.4 | Offline Fake regression COMPLETE; native production boundary NOT VERIFIED | Existing Host/Container tests; native qualification remains. |
| WP3.6.5 | Source upgrade and read-only inventory PREPARED; Windows execution NOT VERIFIED | Deployer, manifest, PowerShell script and runbook; separate Owner deployment approval. |
| WP3.6.6 | BLOCKED | Candidate gates above are unmet; no live dispatch authorization. |

### Test and validation evidence

| Command / source | Exact result |
|---|---|
| `python -B -m pytest -q -p no:cacheprovider tests/test_windows_generation_owner.py tests/test_windows_generation_authorization.py tests/test_windows_generation_permit.py tests/test_windows_generation_host.py tests/test_windows_generation_ledger.py tests/test_wp36_qualification.py` (started before the final Host and qualification edits) | 34 passed, 22 subtests passed in 236.91 s. Valid evidence for unchanged Owner/Authorization/Permit/Ledger behavior only; affected tests were rerun. |
| `python -B -m pytest -q -p no:cacheprovider tests/test_windows_generation_host.py -k invalid_credential_fails_before_transport` | 1 passed, 13 deselected in 13.53 s. |
| `python -B -m pytest -q -p no:cacheprovider tests/test_windows_generation_host.py` after Host change | 14 passed in 187.50 s. |
| `python -B -m pytest -q -p no:cacheprovider tests/test_wp36_qualification.py tests/test_wp36_host_preflight_script.py tests/test_wp3_generation_deployment.py tests/test_windows_runner_deployment.py` | Final run: 16 passed in 10.32 s. Static PowerShell checks do not establish Windows-native behavior. |
| `python -B -m pytest -q -p no:cacheprovider tests/test_p5_evaluation_archive.py tests/test_ai_copilot_eight_call_campaign.py tests/test_wp36_qualification.py` | 27 passed, 2 subtests passed in 160.66 s. The qualification module was subsequently adjusted to limit rehearsal output to the temporary root; its affected tests were rerun in the 16-test group above. |
| Source manifest SHA-256 verification | 25/25 entries match; Count deployer hash matches. |
| `python -B -m pytest -q -p no:cacheprovider tests/test_wp3_generation_deployment.py tests/test_windows_runner_deployment.py tests/test_wp36_host_preflight_script.py` after the final PowerShell rollback-record adjustment | 10 passed in 0.10 s. Native PowerShell behavior remains unverified. |

An intermediate run of the 16-test qualification/deployment group failed 3 tests because `user_version` was initially read in the Archive inspector rather than the Ledger inspector. The variable was moved to the correct read-only connection, and the exact group was rerun: **16 passed**. A subsequent temporary-root guard change was also covered by the final 16-pass run above. No security assertion was relaxed.

The test sets above overlap and are not added into a fabricated total. Additional Archive/campaign regression is recorded when complete.

### Owner checkpoint and safe next action

1. **Architecture decision required:** approve either a reviewed exception allowing the P5 issuer private key in a secure Container-external configuration file (contrary to the new WP3.6 instruction), or a separately designed external issuer-signing service/operation with independent Ledger/Archive attestation. No formal key setup may proceed before this decision.
2. **Read-only Host inventory:** after reviewing the script, the Owner may run the command in `WP3_6_OPERATIONS_RUNBOOK.md` from Windows PowerShell 5.1. Expected output is either `WP3.6 READ-ONLY HOST PREFLIGHT PASS` or `BLOCKED` with a sanitized reason. Since the repository manifest changed, version skew is expected and is not a reason to modify the installed Runner without separate production configuration approval. Return only sanitized status lines.
3. Formal Credential Manager access, production signing key provisioning, Generation deployment and production Ledger/Archive operations each remain separate Owner-action boundaries. Do not send secrets or private key material in chat. An ambiguous real dispatch must never be retried; no real dispatch is part of this checkpoint.

The read-only inventory creates only a copy of the script in the Windows temporary directory; it does not change Runner state and is reversible by later Owner cleanup. A blocked result should be retained, not automatically retried with a changed configuration.

### Files and final validation

Files changed within this WP: `tools/windows_api_runner/generation_host.py` (invalid credential gate), `deploy_generation.ps1` (manifest-bound Generation-only upgrade/rollback), `source-manifest.json` (two refreshed hashes), `tests/test_windows_generation_host.py`, `tests/test_wp3_generation_deployment.py`, and the approved WP3.6 planning document's status line. Files created: `src/ai_copilot/wp36_qualification.py`, `tests/test_wp36_qualification.py`, `tests/test_wp36_host_preflight_script.py`, `tmp/WP3_6_WINDOWS_READ_ONLY_PREFLIGHT.ps1`, this report and `WP3_6_OPERATIONS_RUNBOOK.md`. Earlier unrelated Git changes were preserved. Existing Count Worker files, Task definition, Token Count contracts, production Runner SQLite, Ledger, Archive and historical evidence were not changed.

Final local checks: `git diff --check` **PASS**; six affected Python files parsed successfully; all 25 deployment-manifest file hashes and the Count deployer hash matched; 11 touched source/test/script/document files had no trailing whitespace. The worktree still contains 139 modified/untracked status entries, mostly pre-existing unrelated work. Because the WP3.6 files and much of the earlier WP3 work are untracked, `git diff --check` alone does not cover them; the direct whitespace and manifest checks above were also run. No commit or push occurred.

**Not executed:** Windows PowerShell 5.1 parsing or native preflight, formal credential lookup, formal Owner password, formal keys, production schema inspection/migration, actual Windows deployment, real provider transport, charge settlement or paid campaign. No test result above is presented as proof of those operations. The installed Windows Generation version must be requalified after any later Owner-approved upgrade.

**Current safety ledger:** real API calls 0; Credential Manager accesses 0; formal keys accessed 0; production Ledger/Archive writes 0; historical EV-01 modifications 0; Auto-Run/Provider Lock changes 0; commits/pushes 0.
