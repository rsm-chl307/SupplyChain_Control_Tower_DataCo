# P5 Windows Host Runner Sync and Fake E2E Acceptance

**Status: BLOCKED — Windows Host deployment and Native Fake E2E were not run.**

## Executive Summary

The Container-side Runner source was inspected and a formal, manifest-driven Windows deployment script was added. It stages and validates the whole deployable package, backs up the previous package and Runner state, preserves the Auto-Run policy, and verifies the installed package before starting the verified Worker in a disabled-policy state. Deployment-specific offline tests passed, as did the relevant Runner/P5 Fake regression set.

This environment has no `docker`, `pwsh`, or `powershell` executable. Therefore no Windows files, SQLite state, Task Scheduler settings, exchange files, or Credential Manager entries were accessed. The existing Windows installation cannot be compared or backed up from here, and no native Fake E2E can be claimed. The next action is for the Owner to run the single Windows command below and return its output. Native Fake E2E should then be performed against the resulting deployed Worker.

No API request, Credential Manager access, Auto-Run enablement, EV-01 operation, EV-02 real dispatch, Generation, Campaign, Owner Approval, or paid Ledger operation occurred.

## Phase A — Repository and Deployment Inspection

### Verified Container-side facts

- Runner package: `tools/windows_api_runner/`.
- Python package initializer exists at `tools/windows_api_runner/__init__.py`.
- `tools/__init__.py` does not exist; deployment does not require it. Python can import `tools.windows_api_runner` as a namespace package from the deployment root.
- Runtime imports use Python standard library plus `tools.windows_api_runner` modules. No third-party dependency was identified.
- Worker uses `WindowsRunnerWorker`, `ApiRunner`, `ExecutionStateStore`, `WindowsCredentialManager`, `UrllibTransport`, and `DockerCliExchange`.
- `WindowsRunnerWorker.poll_once()` checks the Windows-local policy before polling Docker. A disabled or absent policy returns before request retrieval or credential access. Duplicate UUIDs and duplicate Case/Run/operation/payload identities are protected by the persistent state store. IN_PROGRESS on restart becomes UNKNOWN; it is not redispatched.
- The Runner SQLite schema is the `executions` table plus the unique index `executions_case_payload_once` on Case/Run/operation/payload digest. No schema migration is implemented or performed by this task.
- The Worker state location is `%LOCALAPPDATA%\SupplyChainCopilot\runner_state.sqlite3`; policy is `%LOCALAPPDATA%\SupplyChainCopilot\auto_run_policy.json`; exchange is `C:\SupplyChainCopilot\api_exchange`.
- Container exchange default is `/workspace/SupplyChain_Control_Tower_DataCo/tmp/windows_runner_exchange`.
- The Worker has no need to read the P5 workflow SQLite or modify it.

### Windows facts not verified

The previously reported Windows Python/runtime checks are historical evidence only. During this run, the current Windows Runner file hashes, existing backup availability, SQLite schema/state, Task Scheduler task/principal/state, Docker CLI connection, exchange contents, and Auto-Run setting could not be independently inspected. The user's report that the installed `api_runner.py` is older is treated as the reason for preparing synchronization, not as a newly verified Windows comparison.

## Source Manifest

`tools/windows_api_runner/source-manifest.json` covers 17 deployable package files, excluding `__pycache__`, itself, and the deployment script. It contains the deployment script SHA-256 separately. The deployment script fetches and verifies the manifest digest using Container `sha256sum`, checks each staged file against its manifest digest, then checks installed file digests. It does not require `tools/__init__.py`.

Manifest SHA-256: `c56f000b3a616fc70feb98d5dd5981b3041f90b025d43bc1d122cdc356860028`  
Deployment script SHA-256: `9f19ff9ea48835fd0c8fd7c07dbc4a8412f7972a913bc4e417a39c587783874a`

| Runner file | SHA-256 |
|---|---|
| `README.md` | `ffd93cdb4b12df5f71ea7689288c34a207413a0ac97b5641d17bec792bf3211d` |
| `__init__.py` | `06971387a53c42049d11734338cf23c375c0e02004416a98020f1160ce2dbad5` |
| `api_runner.py` | `1b477abae4b3cacf18a8bf7e6d06b2f992400588b7a0922c8bb72473b9024659` |
| `auto_run_policy.py` | `6fd471d3f44227c9df8c486037e37a2463b3b084f5efc89f40ad87f277309bde` |
| `auto_run_policy.template.json` | `4dfd9d27cc99b70b43edf4ba85d4587d52accef964c828dc1d7735b5428ec010` |
| `backup_runner_state.py` | `e1c8bcda37a01698f2cd190f55758726f24717086e94112c738498579feafb48` |
| `bootstrap_worker.ps1` | `cc3f262b1d76a16b8461b47369030fbda006468da9b7a8b9ab6cbf890f69dac8` |
| `disable_auto_run.ps1` | `11c040281289e3ff36d5f7172ccd8291ac2e189b5d5751129cd2826bc39c68a6` |
| `enable_auto_run.ps1` | `4f0c2c28991b3ba8839a548607f74a603e911ea3b3b035a5645e02c64ac94680` |
| `request-package.schema.json` | `83a10139cbf1ce3fe81e2090087064220efdb2256df0a1400154477dc89fa53f` |
| `response-package.schema.json` | `fea52ba9caef8cf89010d1aee00cc5ae566a32bcb7fc3f045d3e9815e675e53e` |
| `start_worker.ps1` | `0552038f2e2d66b3dec2431d6d6d35a6392ec10c88d26a6b207c55426588b0fd` |
| `status_worker.ps1` | `a7a17b82eff290d66dda3be411ad62893c48f800309842f1eab3f3591c864478` |
| `stop_worker.ps1` | `894137cbf567ce1caf610a91e60346aee5aeea192bdf4f60d29bb2947229c714` |
| `store_credential.py` | `4d1d8301c02f43ec81efd82cbad6e194e47502425649d17cc03aa188fd2a9167` |
| `verify_credential.py` | `a0284b90798223b80af3f313b5659df4f0e2626cf1c57777ea339e4979ceea88` |
| `worker.py` | `a0378111763c6696483b3c856dd09ededf39a26bcfcde5ad8bca2ef2c8e3c459` |

## Changes Prepared

- Added `tools/windows_api_runner/deploy_runner.ps1` as the formal manifest-driven deployment entry point.
- Added `tools/windows_api_runner/source-manifest.json` with SHA-256 for all deployable package files and the deployment script.
- Added `tools/windows_api_runner/backup_runner_state.py`. It opens the existing DB read-only and uses SQLite online backup, which includes committed WAL state, then validates the expected schema, uniqueness index, and integrity. It refuses incompatible DBs and does not migrate them.
- Updated `tools/windows_api_runner/bootstrap_worker.ps1`: an absent Auto-Run policy remains absent; an existing policy must be readable and explicitly disabled. Bootstrap no longer creates or rewrites the policy.
- Updated Runner README with the supported deploy procedure and the no-`tools/__init__.py` rule.
- Added `tests/test_windows_runner_deployment.py`.

The deployment script performs preflight for the running Container, repository/source/exchange paths, Python and Docker CLI, Task Scheduler action/principal, Runner root/package, Worker state, and disabled Auto-Run policy. It lists add/update/preserve actions; stages the manifest-listed package; validates hashes; saves the old package, policy, Task XML and WAL-aware DB snapshot; only then switches the package. On deployment validation failure it restores the old package and restores the prior Worker running state. It does not copy or inspect Credential Manager data, touch exchange Request/Response files, change Auto-Run policy, or migrate SQLite.

If no Task exists, the script uses the existing limited-user bootstrap after deployment. If a verified Task exists, it starts that Task. The script verifies the Task action/principal and confirms status reports Auto-Run disabled. The real Worker therefore does not retrieve requests or credentials while policy is absent/disabled.

## Offline Tests

Deployment-specific command:

```text
python -m pytest -q tests/test_windows_runner_deployment.py
```

Result: **4 passed**. Tests covered manifest completeness and SHA-256 consistency, deployment script fingerprint, the no-parent-initializer assumption, PowerShell 5.1 static safety markers, disabled policy preservation, WAL-aware snapshot contents/source immutability, and rejection of an incompatible SQLite schema without migration.

Relevant Runner/P5 Fake regression command:

```text
python -m pytest -q tests/test_windows_runner_deployment.py tests/test_windows_api_runner.py tests/test_windows_api_runner_worker.py tests/test_windows_api_runner_policy.py tests/test_p5_windows_runner_exchange.py tests/test_p5_windows_token_count_orchestrator.py tests/test_p5_windows_runner_orchestrator_e2e.py tests/test_local_token_count_e2e.py
```

Result: **62 passed, 17 subtests passed** in 198.97 seconds. Coverage includes request schema and digest rejection, unsupported operation, UUID and duplicate protection, policy denial and daily quota, no credentials on disabled policy, UNKNOWN/restart no-retry, response exchange, P5 Prepare/Collect, exact identity/digest and Evidence Gate, restart and failure blocking. These tests used synthetic data, Fake credentials/providers/transports, and isolated state. They are not Windows-native tests.

`git diff --check` passed. There was no PowerShell parser available, so PowerShell compatibility has only static checks and is not natively validated.

## Native Acceptance Status

| Acceptance item | Status | Evidence |
|---|---|---|
| Current Windows Runner compared to Container manifest | NOT VERIFIED | Windows host files inaccessible |
| Existing Windows Runner backup | NOT DONE | Requires Host script execution |
| Existing SQLite snapshot/schema validated | NOT DONE | Requires Host script execution |
| Auto-Run remains disabled | NOT VERIFIED on Host | Deployment script fails closed unless absent or explicitly disabled |
| Runner full version synchronized | NOT DONE | Deployment script prepared; not run |
| Task Scheduler / Worker status | NOT VERIFIED | No Windows PowerShell |
| Actual Windows Docker CLI exchange | NOT VERIFIED | No Docker CLI in this environment |
| Native Fake Provider E2E | NOT RUN | Requires Windows Host and running Container Docker CLI |
| Negative tests on Windows | NOT RUN | Current regression tests are Linux-side Fake tests only |
| EV-01 original evidence/state unchanged | No operation performed | No workflow DB, Request, or Response was read or written |
| Real API requests / Credential Manager | NONE | No credentials or external endpoints accessed |

## Single Windows Host Command

Run this once in Windows PowerShell under the intended Windows user. It retrieves the formal deployment script from the existing Container and runs it. It does not execute `EXECUTE`, invoke Credential Manager, or enable Auto-Run.

```powershell
$DeployScript = Join-Path $env:TEMP 'P5_WINDOWS_RUNNER_DEPLOY.ps1'
docker cp 'codex-sandbox-lab-005:/workspace/SupplyChain_Control_Tower_DataCo/tools/windows_api_runner/deploy_runner.ps1' $DeployScript
if ($LASTEXITCODE -ne 0) { throw 'Could not retrieve the deployment script.' }
powershell.exe -NoProfile -ExecutionPolicy Bypass -File $DeployScript
```

Expected successful end marker: `DEPLOYMENT PASS`, followed by a Task status showing `Auto-run enabled: False`. The script prints the backup path. If it stops at preflight (for example, enabled/unreadable policy, mismatched Task, or incompatible SQLite schema), do not bypass the check; return the complete sanitized output for review. Do not paste credential values or database contents.

After receiving successful deployment output, the remaining acceptance step is to run the isolated native Fake Provider E2E using the existing fake harness and a fresh isolated exchange directory, verify request/response identity and hashes, P5 Collect/Evidence Gate, duplicate/restart/quota/UNKNOWN cases, then update the final native acceptance report. No such E2E result is claimed here.

## Git and Safety

Pre-existing working-tree changes were observed and preserved; no reset, clean, checkout, restore, stash, commit, or push was run. Changes for this task are limited to the Windows Runner deployment helper, manifest, bootstrap/README, deployment tests, and this report. No Container was rebuilt or stopped. No production or EV-01 data was accessed or modified.

**Final verdict: BLOCKED pending Owner execution of the single Windows deployment command.** Windows Native Fake E2E remains required and has not yet been run.
