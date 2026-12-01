# WP3.5-A Count Worker Lifecycle Decoupling — Implementation and Validation

**Formal status (2026-11-25): PASS — Windows Native Fake Acceptance.** The Generation Native Fake acceptance path no longer requires the Count Worker Task to be `Running` and no longer invokes the full Count Worker deployer. The earlier offline-only checkpoint and pending Host instructions below are retained as historical implementation notes; actual Windows acceptance is recorded in `WP3_WINDOWS_NATIVE_ACCEPTANCE_REPORT.md`. This does not establish production paid dispatch readiness.

**Subsequent close-out:** The Owner later supplied a successful Windows PowerShell run: Count Task `Ready`, Generation deployment 7 files, manifest 25/25, and `NATIVE_FAKE_PASS` for synthetic UUID `a4b4fa7e-6a60-416f-9b97-bb908fe8ec02`. The formal result and limits are recorded in `WP3_WINDOWS_NATIVE_ACCEPTANCE_REPORT.md`. The “pending” statement above describes this implementation report's original checkpoint.

## Executive summary and adopted findings

The prior [read-only investigation](../../../tmp/WP3_5_A_COUNT_WORKER_PREFLIGHT_INVESTIGATION.md) was checked against the current scripts. The Count Worker loops by default (`tools/windows_api_runner/worker.py:252-259`), but WP3.5-A launches a separate Generation Fake process (`tmp/WP3_WINDOWS_NATIVE_FAKE_ACCEPTANCE.ps1`). The old acceptance script had two `Running` gates and called `deploy_runner.ps1`, which starts/restarts the Count Worker. Those were the dependencies removed from the Generation path. The existing Count deployment behavior remains unchanged.

## Minimal change plan

1. Replace exact-`Running` checks in the WP3.5-A bootstrap with read-only checks of Task presence, enabled state, expected action/working directory, current-user SID, limited interactive principal, and unchanged Task definition after deployment. Retain Docker, exchange, policy and manifest checks.
2. Add a Generation-only deployer that stages and verifies the seven Generation files, refuses changes to Count Worker code, preserves existing Generation files that already match, updates only the shared source manifest, and rolls back new files/manifest on failure. It must never call Task lifecycle commands or touch Runner SQLite, exchange, policy, or credentials.
3. Keep the Generation Fake driver and Container half unchanged. Test the stopped/`Ready` Task scenario by checking that neither acceptance nor deployment scripts contain a `Running` gate or Count Task lifecycle command; run existing Fake/Generation/Count/P1/P2 regression tests offline. Windows-native execution remains a separate acceptance step.

Regression risks considered: PowerShell 5.1 parsing cannot be checked inside this Linux Container; an existing Generation file with an unexpected hash must stop deployment; the Count Runner README can differ and is preserved; modifying the shared source manifest requires a backup and rollback.

## Files changed

| File | Change |
|---|---|
| `tmp/WP3_WINDOWS_NATIVE_FAKE_ACCEPTANCE.ps1` | Removed `Running` prerequisites; added Task definition/principal checks; selects Generation-only deployer; verifies Generation artifacts and unchanged Task definition. |
| `tools/windows_api_runner/deploy_generation.ps1` | New Generation-only staged, hash-verified deployer with manifest backup and rollback. |
| `tools/windows_api_runner/source-manifest.json` | Added Generation deployer; refreshed 25 file hashes. Existing Count deployer hash remains valid. |
| `tools/windows_api_runner/README.md` | Distinguished Count deployment from Generation Fake deployment. |
| `tests/test_wp3_generation_deployment.py` | New offline guards for `Ready` compatibility, lifecycle isolation and Fake resource isolation. |
| `tests/test_windows_fake_bootstrap_compat.py` | Scoped the legacy Count Fake Bootstrap manifest assertion to Count files; the original bootstrap itself was not changed. |
| `docs/ai_copilot/p5_offline_evaluation/WP3_WINDOWS_NATIVE_ACCEPTANCE_REPORT.md` | Added a notice that its former 24-file / Worker-restart instructions are historical. |
| This report | New implementation record. |

No Count Worker implementation, `worker_task.ps1`, Token Count schema, P1/P2 contracts, production Ledger/Archive, Fake Host driver or Container Fake half was modified.

## Before and after lifecycle

| Stage | Before | After |
|---|---|---|
| WP3.5-A preflight | `Ready` Task rejected | `Ready` accepted when enabled, correctly configured and limited to the current interactive user. `Disabled`, missing or mismatched Task rejected. |
| Generation deployment | Full package deployer stopped/started Count Worker and required `Running` | Generation-only deployer installs only missing Generation files. It never invokes Task commands, changes Count code, or opens Runner SQLite. |
| Post-deployment | Required Count Task to remain `Running` | Confirms Task definition unchanged and Auto-Run remains disabled. |
| Generation Fake process | Separate Fake driver and isolated state | Unchanged; no Count Worker process dependency. |

The Generation deployer checks every installed Count source file against the approved manifest before installing anything, excluding only the existing README. Existing Generation files with mismatched hashes cause a stop, never overwrite. Source files are staged and checked against Container manifest hashes; installed Generation hashes and CLI import are checked. A pre-existing shared source manifest is backed up and restored on failure. The script does not start, stop, register, or reconfigure the Count Task. It does not modify Count exchange files, Runner SQLite or Auto-Run policy. The older full `deploy_runner.ps1` remains available for Count Worker maintenance and is not called by WP3.5-A.

The Fake driver still uses per-job `%TEMP%\SupplyChainCopilotWP3NativeFake\<job>\exchange` and `%LOCALAPPDATA%\SupplyChainCopilot\wp3_native_fake\<job>\host-state.sqlite3`, plus Fake Credentials/Transport (`tmp/WP3_WINDOWS_NATIVE_FAKE_HOST.py:95-139`). Its Container half uses per-job `tmp/wp3_generation_native_fake/<job>`, a test Ledger/Archive, and the existing response collector (`tmp/WP3_WINDOWS_NATIVE_FAKE_CONTAINER.py:39-103`). Missing charge remains `null` and leaves the Fake Ledger state `UNKNOWN`/HELD rather than releasing the next case.

## Tests and validation

| Command / check | Result |
|---|---|
| `python -B -m pytest -q -p no:cacheprovider tests/test_wp3_generation_deployment.py tests/test_windows_runner_deployment.py` | **9 passed** after correcting a new test assertion that looked for `charge: None` in the Host file instead of the Container file. |
| Relevant Generation Host, Owner Authorization, Permit, Ledger, Archive, Count Worker, Runner, Exchange, Token Count payload and Evidence Gate suite (15 listed modules) | **109 passed, 82 subtests passed** in 651.21 seconds; no failures. |
| P1/P2 provider/Brief/response contract tests plus deployment/bootstrap tests | **33 passed, 3 subtests passed** in 25.93 seconds. An initial run exposed an old bootstrap test assumption that the full manifest contained only Count files; the assertion was scoped to Count files and the affected tests were rerun. |
| Source manifest and deployment hashes | **25/25 file hashes match; complete Count deployer hash matches**. |
| `git diff --check` | **PASS**, no whitespace errors. |
| Search of revised Generation deployment and acceptance scripts for Count Task lifecycle commands, Runner SQLite, Credential Manager and real transport references | **No matches**. |

After final review, the manifest rollback flag was moved ahead of the manifest copy so a partial copy failure also restores the prior manifest. The Generation-only deployer also received a direct `cryptography==46.0.7` prerequisite check. Its hash was refreshed, and the directly affected deployment/bootstrap tests were rerun: **10 passed** in 0.08 seconds. The broader suites above were not repeated because their Python behavior did not change.

The `Ready` scenario is verified by offline script assertions and source inspection only. This Container has no Windows PowerShell 5.1, Task Scheduler or Windows Docker CLI; no native parser, actual deployment, native stopped-Task acceptance or Windows Fake E2E was executed. The earlier Fake one-UUID behavior is covered by unchanged Fake harness logic and existing offline Generation integration regression; it has not been newly proven on Windows.

## Security and authorization verification

- Auto-Run still must be disabled or absent. Neither script enables it.
- No real API, Credential Manager, Owner password/private key, Real Provider, EV-01 close-out, production Ledger/Archive, Count Worker Task, Container lifecycle, commit or push operation occurred.
- No Count Worker was started or stopped. Count Worker code, runtime contract and Scheduled Task definition remain untouched by this repository change.
- Existing unrelated staged, unstaged and untracked work was preserved. This task did not clear or reset the worktree.

## Remaining risks and Windows action

Windows PowerShell 5.1 parsing, Windows-native file deployment, Task definition comparison and one-UUID Fake acceptance require Host execution. A source/installed file hash mismatch stops before deployment. The Count Task's `Ready` state no longer blocks Generation Fake acceptance, but its underlying Count Worker health remains a separate unresolved diagnostic. Production Count and Generation may use the same Host Runner SQLite path; this Native Fake test uses isolated SQLite and does not validate concurrent production behavior.

**Historical Host command (already completed):** The Owner ran the Windows Native Fake acceptance successfully under the limited interactive user. The command used was:

```powershell
$script = Join-Path $env:TEMP 'WP3_WINDOWS_NATIVE_FAKE_ACCEPTANCE.ps1'
docker cp 'codex-sandbox-lab-005:/workspace/SupplyChain_Control_Tower_DataCo/tmp/WP3_WINDOWS_NATIVE_FAKE_ACCEPTANCE.ps1' $script
if ($LASTEXITCODE -ne 0) { throw 'Could not retrieve WP3 acceptance script' }
powershell.exe -NoProfile -ExecutionPolicy Bypass -File $script
```

The script verifies the installed Task and Auto-Run policy, obtains the manifest, installs `cryptography==46.0.7` only if needed, stages missing Generation files through the new Generation-only deployer, then runs the isolated Fake harness. It does not run the Count Worker or a real API request. If it fails, preserve the staging and backup output and do not retry an ambiguous Fake job without inspecting its evidence.
