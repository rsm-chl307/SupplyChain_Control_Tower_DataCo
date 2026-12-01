# P5 Windows Native Fake Provider E2E

**Current verdict: FAIL — the second native attempt completed P5 Collect and Evidence Gate, but the Fake Harness process was reported failed. Earlier snapshots below are retained as history; the latest incident is at the end.**

## Preflight

| Check | Result |
|---|---|
| Windows Task Running, Python child, 18/18 installed hashes | Previously verified by Owner in Phase A; not directly rechecked this turn |
| Container source and Fake Bootstrap compatibility | Reviewed statically; Phase B focused test was 1/1 PASS |
| Auto-Run policy absent / disabled on Host | Previously reported by Owner; must be rechecked by Bootstrap immediately before execution |
| Current Host Task/process/files/policy | NOT VERIFIED this turn: no Windows PowerShell, Task Scheduler or Docker CLI access here |

## Bootstrap side effects and isolation review

`tmp/P5_WINDOWS_HOST_FAKE_E2E_BOOTSTRAP.ps1` checks the running Container, current Task Action/Principal/Running state, 18 installed Runner file hashes, and disabled or absent policy. It stages copies of source files in a new Windows temporary directory for comparison. It does not install or overwrite Runner files, change Task Scheduler, stop/restart the existing Worker, or create the policy.

The script chooses new GUID-scoped Host and Container exchange subdirectories. It copies only the Fake harness and existing Fake fixture to its temporary staging area, launches a separate Fake-only Python process, and invokes the Container P5 CLI with `P5_WINDOWS_RUNNER_EXCHANGE_PATH` set to the isolated Container exchange. The harness constructs `ApiRunner` with `FakeCredentials`, `FakeTransport`, and temporary SQLite; it does not construct `WindowsCredentialManager` or `UrllibTransport`. The formal Worker remains on its default exchange with absent policy, which denies dispatch.

The Container CLI creates a fresh trusted synthetic Run/Brief/ProviderRequest in the isolated workflow, generates a new UUID, waits for the matching response, then calls Collect and Evidence Gate. The Fake harness tests UUID/digest/identity, duplicate and UNKNOWN protections with its isolated state. A failing condition stops the script; it does not automatically retry the P5 workflow or replace its UUID. Test artifacts should be preserved for diagnosis.

## Execution status

| Stage | Result |
|---|---|
| Bootstrap on Windows PowerShell 5.1 | NOT RUN |
| New trusted synthetic Run / Request UUID | NOT CREATED |
| Windows `docker cp` request transfer | NOT RUN |
| FakeTransport and FakeCredentials calls | NOT RUN |
| Response transfer / schema / correlation | NOT RUN |
| P5 Collect and Evidence Gate | NOT RUN |
| Request / Response UUID and SHA-256 | UNAVAILABLE |
| Formal SQLite, EV-01, policy, API and Credential Manager | No operation from this turn |

There is no native PASS evidence or Request/Response ID to report. The current shell has no `docker`, `pwsh`, or `powershell` executable. No deployment, Task operation, E2E, API request, credential access, SQLite mutation or EV-01 operation was made in this turn.

## Single Host action to complete this authorized test

On Windows PowerShell 5.1, run **once**. If it fails, preserve its output and the GUID-scoped Request/Response/log artifacts; do not rerun automatically.

```powershell
$FakeScript = Join-Path $env:TEMP ('P5_FAKE_E2E_' + [guid]::NewGuid().ToString('N') + '.ps1')
docker cp 'codex-sandbox-lab-005:/workspace/SupplyChain_Control_Tower_DataCo/tmp/P5_WINDOWS_HOST_FAKE_E2E_BOOTSTRAP.ps1' $FakeScript
if ($LASTEXITCODE -ne 0) { throw 'Could not copy the Fake E2E Bootstrap.' }
powershell.exe -NoProfile -ExecutionPolicy Bypass -File $FakeScript
```

Return the non-secret output, especially `FAKE_E2E=...`, `FAKE_CONTAINER_EXCHANGE=...`, `FAKE_HOST_EXCHANGE=...`, `P5_COLLECT=...`, `P5_EVIDENCE_GATE=...`, and any error. Native acceptance can then be judged from actual UUID, digests and transfer evidence. Do not proceed to a real API test.

## Incident update: Container module resolution

Windows reported that Bootstrap completed 18/18 Runner hash checks, found Task Running and Auto-Run Disabled, then failed at the Container command with `ModuleNotFoundError: No module named 'src'` (PowerShell exit 1). This occurred in `tmp/P5_WINDOWS_HOST_FAKE_E2E_BOOTSTRAP.ps1` at the `docker.exe exec ... python -m src.ai_copilot.local_token_count_e2e` call. That command did not set Container working directory. `src` is a namespace package under `/workspace/SupplyChain_Control_Tower_DataCo`; the import succeeds from that repository root and fails from `/` in local read-only smoke checks. The Container's configured Docker working directory was not independently available from this shell, but the reported import error and missing `-w` establish the invocation defect. No PYTHONPATH or Python package changes are needed.

**Container artifact check:** The existing `tmp/windows_runner_exchange` was inspected only for `native_fake_acceptance_*` children. None existed. Thus no Container-side Fake E2E UUID, Request Package, Response Package, or isolated workflow SQLite was found. The Python module failed before its entry point could Prepare. The separate Windows Fake Harness is started just before the Docker command; its temporary Host SQLite or staging files cannot be verified here, and no claim is made about their presence. EV-01 and the default workflow SQLite were not opened.

**Minimal fix:** Add `-w $RepositoryPath` immediately after `docker.exe exec` in the Fake Bootstrap. This puts the repository root on Python's normal import path while keeping the isolated `P5_WINDOWS_RUNNER_EXCHANGE_PATH` override and all Fake-only controls. Files changed: `tmp/P5_WINDOWS_HOST_FAKE_E2E_BOOTSTRAP.ps1`, `tests/test_windows_fake_bootstrap_compat.py`, and this report. No Runner package, manifest, Task, policy or Python business code was changed.

**Focused verification:** `python -B -c 'import src.ai_copilot.local_token_count_e2e as m; print(m.__file__)'` succeeded from the repository root; `importlib.util.find_spec('src')` returned MISSING from `/`. Bootstrap compatibility test: **1 passed**. `git diff --check` passed. The native `docker exec -w` command was not run because this task forbids Fake E2E rerun.

**Next Host action after separate authorization:** Copy the updated Bootstrap to a new Windows temporary path, then run it once with `powershell.exe -NoProfile -ExecutionPolicy Bypass -File <path>`. Preserve the original failed attempt's temporary files and output. Do not reuse any original test UUID or automatically retry the same isolated workflow. No real API or Credential Manager operation is authorized by this fix.

## Second native attempt: expected wrong-filename rejection in Fake Harness

Reported successful stages: Windows Runner 18/18 files verified; Task Running; Auto-Run Disabled; EV-02 trusted workflow prepared; FakeTransport returned HTTP 200; Container received the response; P5 state became COLLECTED; Evidence Gate PASS. Correlation ID `120197ce-b13e-4a15-b5c9-e0d6175f6ac8`, Run `sequential_20261124T184446_3d8d2ea5cf99`, synthetic request ID `req_fake_windows_e2e`.

Read-only inspection found the exact Request and Response under `tmp/windows_runner_exchange/native_fake_acceptance_7ada3c2210974868826e28678e4fd1eb/`: both filenames are `120197ce-b13e-4a15-b5c9-e0d6175f6ac8.json`, both package UUIDs match, and both report EV-02 with the same Run. Request package SHA-256 `f2d4a54939486f6e3d642bb8318f6b54e97f30beef7a29ce85e54e35af99f720`; Response package SHA-256 `bf38ad0b8b48c29a6bd1e835d4d4aaa3badb2f0f572e8e5632992e21e8adee23`. Response has `http_status=200` and `runner_execution_status=SUCCEEDED`. The isolated workflow SQLite exists. No other JSON Request/Response file was found in that isolated exchange. These original files were not changed.

The message `Rejected request whose filename does not match its UUID` originates from the **Fake Harness's intentional negative test**: it temporarily copies the valid package to a file named `00000000-0000-4000-8000-000000000099.json`, then calls the real Worker's `_process_path()` to verify rejection. `worker.py` correctly returns without dispatch and logs this expected rejection. The canonical P5 Request/Response naming contract was not violated. The intentionally wrong-named Host test file is removed by the harness; the Host's temporary files are not accessible from here.

The provided excerpt alone does **not** establish why the Fake Harness process had a nonzero exit code. Logging the expected negative test rejection should not itself make Python exit. The Bootstrap previously reported `Fake Windows Worker failed` followed only by the stderr contents, which could conflate an expected log with the actual failure. Any later exception or exit condition requires the complete Host stdout/stderr and process exit code. P5 Collect and Evidence Gate succeeded independently; final Harness assertions and Native acceptance remain unverified.

Test-only changes: `tmp/P5_WINDOWS_HOST_FAKE_WORKER_E2E.py` now captures and asserts the expected filename-rejection log locally instead of writing it to stderr; it still requires return value 0 and no FakeTransport call. `tmp/P5_WINDOWS_HOST_FAKE_E2E_BOOTSTRAP.ps1` now reports the Fake process exit code and preserved stdout/stderr paths when it fails. `tests/test_windows_api_runner_worker.py` adds a focused wrong-filename test proving no credential, transport or SQLite claim occurs. The formal Worker, Request/Response schemas, P5 builder and evidence gate were not modified.

Focused tests: wrong-filename Worker test and Bootstrap compatibility test **2 passed**; Fake Harness syntax compilation and `git diff --check` passed. No Native E2E rerun occurred. Before any separately authorized next Host attempt, retain this attempt's Request/Response and Host logs, confirm the complete previous Fake process stderr/stdout, use a fresh isolated exchange, and do not reuse or retry the UUID above. Auto-Run, Credential Manager, EV-01 and production SQLite remain outside this test.
