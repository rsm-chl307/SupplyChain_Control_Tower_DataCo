# WP3.6 — Generation Qualification Operations Runbook

**Status: preparation only.** This runbook does not authorize formal credential access, production key provisioning, deployment, Ledger/Archive migration, API traffic or paid dispatch. `REAL_PROVIDER_DISPATCH_LOCKED=True` and Auto-Run disabled remain in force. Follow `WP3_6_IMPLEMENTATION_AND_VERIFICATION_REPORT.md` for actual checkpoint status.

## Read-only Windows inventory

Under the existing limited Windows Runner account, the Owner may copy the prepared inventory script from the Container into a fresh local temporary path and run it **only after reviewing the script**. It reads installed source hashes, Count Task metadata, Auto-Run status, public-pin presence and Container availability. It does not read Credential Manager, private keys or SQLite contents and does not start/stop a process. A source/installed version mismatch is `BLOCKED`, not a reason to bypass the hash check.

```powershell
$script = Join-Path $env:TEMP 'WP3_6_WINDOWS_READ_ONLY_PREFLIGHT.ps1'
docker cp 'codex-sandbox-lab-005:/workspace/SupplyChain_Control_Tower_DataCo/tmp/WP3_6_WINDOWS_READ_ONLY_PREFLIGHT.ps1' $script
if ($LASTEXITCODE -ne 0) { throw 'WP3.6 script copy failed' }
powershell.exe -NoProfile -ExecutionPolicy Bypass -File $script
if ($LASTEXITCODE -ne 0) { throw 'WP3.6 Host preflight BLOCKED; retain the output' }
```

Return only the printed status fields and sanitized error. Do not return a credential, password, private key or database contents. The current source manifest has changed since WP3.5; the installed version is expected to need a separately approved Generation-only upgrade before source and Host hashes can match. Do not deploy merely to clear the inventory warning.

## Credential and Owner verifier qualification

The existing OpenAI credential target is `SupplyChainCopilot/OpenAI`; the Generation Owner verifier target is separate. Fake injection tests establish that malformed, missing or unavailable values cannot reach Fake transport and no synthetic secret enters packages or logs. Formal Windows lookup and account ACL review require a separate Owner operation. `verify_credential.py` reads the credential in Host process memory and prints only `PRESENT`/`MISSING`; run it only under a separate Owner decision. Presence cannot prove that a provider will accept the credential or that it has not been revoked. Never send the value through Docker, environment variables, command arguments or a report. Rotation/revocation requires a documented previous-target inventory, affected process stop plan, new credential provision by hidden interactive input, controlled verification and rollback plan; do not perform it during Fake qualification.

## Signing key custody and rotation

Current Host key setup uses a dedicated Windows Credential Manager target and exports a public pin. The current P5 issuer setup, however, writes the issuer private seed into the Container's external configuration directory. This conflicts with the current WP3.6 prohibition on formal private keys in Container. **Formal key provisioning and rotation are blocked pending Owner architecture decision.** Do not run either key setup tool for formal keys. Public pins may be inspected by key ID without reading private seeds. Keep retired public keys and key IDs with old signed evidence for historical verification; a retired or revoked key must not authorize a new request. A future rotation procedure must cover separate role ownership, version transition, backup/restore, ACLs, active pin replacement, revocation, incident response and replay-safe restart. It must be tested with ephemeral keys before any formal change.

## Ledger, Archive and charge

Use `src/ai_copilot/wp36_qualification.py` only with explicitly identified paths. `inspect_paid_ledger_schema()` and `inspect_archive_schema()` read structural metadata. `backup_and_rehearse_paid_claim_extension()` opens the source read-only, uses SQLite's online backup to a **new** copy, and extends only that copy. It is not a production migration command. Retain WAL-safe backups and hashes before any later approved migration. Verify existing Archive `GENERATION_INTENT`/`GENERATION_RESULT` history and append-only triggers; do not overwrite historical records. Host SQLite, Container Ledger and Archive have separate transactions. A missing Result, charge, usage, signature or response file must preserve the original UUID and the HELD/UNKNOWN state until a formal evidence-based reconciliation. Usage tokens alone do not prove billed charge. No next case may proceed on an unverified charge.

## Deployment, monitoring and incident response

Generation-only source upgrades use `tools/windows_api_runner/deploy_generation.ps1`. Its preflight checks the Container and manifest, stages seven Generation files, compares old installed hashes against the old manifest, backs up replaced Generation files and manifest, then verifies installed hashes. It does not deploy automatically from this runbook. Any future Host upgrade is a separately approved production configuration operation and must record the backup path, before/after manifest hashes and rollback evidence. Count Worker files, Task definition, exchange, Auto-Run policy and existing Runner SQLite are outside that upgrade. An unexpected old hash stops before replacement.

Monitor Host claim state (`CLAIMED`, `IN_PROGRESS`, `UNKNOWN`, terminal), Container Ledger reservation, Archive event sequence and exchange response presence by the same UUID. Alert on a stale nonterminal state, missing response, digest/signature mismatch, or charge pending beyond the reviewed window. Logs must use sanitized status, UUID, hashes and timestamps only. A crash after claim or ambiguous transport is **not retryable**: preserve original files and state, stop the case, collect Host/Container evidence and obtain an Owner-reviewed reconciliation decision. Do not create a replacement UUID, clear UNKNOWN, or infer success from a file arriving. Because each system commits independently, neither this runbook nor the software provides distributed exactly-once execution.

## Qualification gate

The final WP3.6 review requires native Host tests, formal credential/key qualification, production store compatibility and rollback evidence, charge provenance, and a risk assessment with no unaccepted Critical or High item. `PRODUCTION-READY CANDIDATE` would only mean the system is eligible for a separately authorized WP3.7 controlled live-dispatch qualification. No local cost limit is a provider-side hard spending limit.
