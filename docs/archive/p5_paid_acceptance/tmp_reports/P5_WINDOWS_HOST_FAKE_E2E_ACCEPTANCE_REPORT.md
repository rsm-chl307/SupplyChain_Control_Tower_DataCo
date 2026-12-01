# P5 Windows Host Deployment & Fake Provider E2E Acceptance

## Verdict: BLOCKED — Windows Host execution is pending

This Container session cannot access the Windows filesystem, Windows Task Scheduler, or Windows Docker CLI. It has Python 3.10.20, but neither `docker` nor `pwsh` is available in the current shell. Therefore no native Windows deployment or bidirectional Docker CLI test was performed, and no native acceptance criterion is marked PASS.

To avoid asking for several separate Host actions, one consolidated script is ready:

- `tmp/P5_WINDOWS_HOST_FAKE_E2E_BOOTSTRAP.ps1` — preflights, compares and deploys the allowlisted Runner files, verifies/starts the existing Task Scheduler Worker with policy disabled, then runs isolated Fake E2E.
- `tmp/P5_WINDOWS_HOST_FAKE_WORKER_E2E.py` — uses the repository's existing `FakeCredentials` and `FakeTransport` fixture, the actual `WindowsRunnerWorker`, and actual `DockerCliExchange`. It never instantiates Windows Credential Manager or `UrllibTransport`.

The PowerShell script checks every existing Runner destination against the Container source SHA-256 before copying anything. If any destination differs, the existing Task Scheduler action differs, or the Windows policy is enabled, it stops without overwriting or changing that state. It uses a new GUID-scoped fake exchange beneath the supplied exchange paths and runs P5 with isolated workflow state, so EV-01 and the ordinary exchange files are not used.

## Pre-deployment inspection

| Item | Result in this session |
|---|---|
| Repository Git status | Already contained extensive staged/unstaged/untracked work. No reset, cleanup, staging, or unrelated edits were performed. |
| Container Python | 3.10.20 |
| Windows Python | Not reachable from this Container; bootstrap checks `py -3` and requires 3.10+. |
| Windows Docker CLI | Not reachable from this Container; bootstrap checks it on Host. |
| Container name/state | Name configured as `codex-sandbox-lab-005`; running state not verifiable here. Bootstrap checks `docker inspect`. |
| Windows Runner installation | Not readable here. Bootstrap compares source/destination SHA-256 and refuses mismatches. |
| Task Scheduler | Not readable here. Bootstrap verifies the existing task action and refuses a different action. |
| Windows Auto-Run policy | Not read or changed. Bootstrap refuses to continue if an existing policy is enabled; a missing policy is initialized from the disabled template. |
| Windows exchange | Not readable here. The script uses `C:\SupplyChainCopilot\api_exchange` and a unique isolated child directory. |
| Container exchange | Configured as `/workspace/SupplyChain_Control_Tower_DataCo/tmp/windows_runner_exchange`; actual access is checked by the Host script. |

The Runner package is standard-library Python. The deployment manifest copies only `tools/__init__.py` and the standalone `tools/windows_api_runner` runtime, schemas, README, and existing control scripts. It does not copy the repository, credentials, Runner state, or existing exchange contents. Existing Runner state remains under `%LOCALAPPDATA%\SupplyChainCopilot`.

## Native acceptance results

| Acceptance criterion | Result | Evidence |
|---|---|---|
| Windows Runner deployment and SHA verification | NOT RUN | Requires the Host bootstrap script. |
| Windows Python import / Worker CLI | NOT RUN | Host script runs import and `--help` checks after safe deployment. |
| Task Scheduler action/start/stop/restart | NOT RUN | Host script checks exact action; starts/stops/restarts using existing scripts. |
| Actual Windows Docker CLI | NOT RUN | No Docker CLI is available in this Container. Host script verifies it and uses it for all transfers. |
| Container-to-Windows request copy | NOT RUN | Included in Fake Worker via `DockerCliExchange.fetch_requests()`. |
| Existing Fake Provider/Transport | Prepared, not run on Windows | The host harness loads `FakeCredentials` and `FakeTransport` from `tests/test_windows_api_runner.py`; it asserts those exact instances are bound to `ApiRunner`. |
| Windows-to-Container response copy and byte verification | NOT RUN | Included in `DockerCliExchange.upload_response()` and returned SHA summary. |
| P5 automatic Collect and Evidence Gate | Container-side Fake tests PASS; native NOT RUN | Host script runs the original P5 CLI in the same Container against the isolated exchange and requires `Evidence gate: PASS`. |
| Invalid request / operation / UUID / digest rejection | Container-side tests PASS; native NOT RUN | Host harness checks tampered digest, unsupported operation, malformed UUID, unexpected field, and request filename/UUID mismatch before transport. |
| Duplicate UUID and restart protection | Container-side tests PASS; native NOT RUN | Host harness re-polls and creates a new Worker over the same isolated state; it requires one FakeTransport call total. |
| UNKNOWN preservation | Container-side tests PASS; native NOT RUN | Host harness injects a timeout into the existing FakeTransport and verifies restart does not dispatch again. |
| Auto-Run stays disabled | Not verifiable yet | Host script refuses an enabled policy, checks false before/after, and does not edit `auto_run_policy.json`. The fake test injects a temporary in-memory test policy only; it does not enable the persisted real policy. |
| Credential Manager access | None in this session | Fake harness uses only `FakeCredentials`; real Worker task remains policy-disabled. |
| Real HTTP / API request | 0 | No request was sent. |
| EV-01 change/reconciliation | None | Original EV-01 files and UNKNOWN state were not opened or changed by this deployment audit. |

No UUID or request/response digest can be reported yet because the native Fake E2E has not run. The Host script prints those values after a successful test, together with `fake_transport_calls`, `docker_response_bytes_verified`, and P5 Collect/Evidence Gate output. It leaves artifacts only in the new GUID-specific fake exchange paths for review.

## Planned native execution timeline (not yet executed)

1. PowerShell verifies Python, Docker CLI, Container state, source paths, Task Scheduler action, and that persisted Auto-Run is disabled.
2. It stages the allowlisted Container files, compares all existing install hashes, then copies only missing/matching Runner package files. Any mismatch stops before file copying.
3. It verifies Python module import and Worker CLI help, then installs the Task Scheduler task only if absent; otherwise it reuses the exact matching task. It checks stop/start/status while the real policy remains disabled.
4. It launches a temporary Fake-only Worker process using the existing test `FakeTransport`, not the production Worker CLI's credential-backed composition.
5. The existing Container P5 CLI creates an EV-02 trusted synthetic Run/Brief/ProviderRequest under a new isolated exchange path. No real EV-02 workflow or default EV-01 state is read or changed.
6. The Fake-only Worker uses the actual Docker CLI to copy the Request, exercises validator rejects and wrong filename/UUID handling, executes the existing FakeTransport once, writes the Response and copies it back. It reads the response back through Docker CLI and checks byte equality.
7. The harness re-polls and restarts its Worker against the same isolated SQLite state, then runs a Fake timeout/UNKNOWN recovery check. No repeated dispatch is accepted.
8. The Container P5 process detects the matching Response, performs Collect and the 25,000-token Evidence Gate, and must exit with `COLLECTED` / `Evidence gate: PASS`.
9. PowerShell confirms the persisted Auto-Run policy is still false and prints the request UUID, Case/Run/model/operation, Request/Response hashes, Fake call counts, and transfer verification result.

This timeline is the script's intended behavior, not evidence of Host execution. All results remain pending until the Owner runs the consolidated command.

## One consolidated Host command

Run once in an interactive Windows PowerShell session. It copies the script itself from the existing Container to a unique temporary filename, then executes it:

```powershell
$hostScript = Join-Path $env:TEMP ("P5_WINDOWS_HOST_FAKE_E2E_" + [guid]::NewGuid().ToString('N') + '.ps1')
docker cp 'codex-sandbox-lab-005:/workspace/SupplyChain_Control_Tower_DataCo/tmp/P5_WINDOWS_HOST_FAKE_E2E_BOOTSTRAP.ps1' $hostScript
if ($LASTEXITCODE -ne 0) { throw 'Could not copy the acceptance script from the Container.' }
& $hostScript
```

The script then handles deployment, exact-hash checks, disabled-policy verification, Task Scheduler checks, and the isolated Fake E2E. It never enables Auto-Run. The temporary fake exchange is under `C:\SupplyChainCopilot\api_exchange\fake_acceptance_<GUID>` and `/workspace/SupplyChain_Control_Tower_DataCo/tmp/windows_runner_exchange/native_fake_acceptance_<GUID>`; original request/response evidence is not reused or overwritten.

## Scope and remaining action

The only remaining action is for the Owner to execute the single command above on the Windows Host and provide its complete non-secret output. If the script reports a differing installed file, Task Scheduler action, or enabled policy, it stops without overwriting that item. After successful output is available, the native acceptance report can be updated with the actual UUID/digests and verified PASS/FAIL results.

Auto-Run remains disabled by design. This acceptance path uses Fake Transport only; it does not run EV-02 against OpenAI, enable the real Worker policy, inspect Credential Manager, or perform Generation/Paid operations.
