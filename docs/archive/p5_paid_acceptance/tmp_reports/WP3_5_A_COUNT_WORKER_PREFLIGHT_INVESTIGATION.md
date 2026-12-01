# WP3.5-A Count Worker Lifecycle and Generation Isolation — Read-only Investigation

## Executive conclusion

**The Count Worker Scheduled Task being `Running` is not a functional prerequisite for WP3.5-A Generation Host Native Fake Acceptance.** The acceptance driver launches a separate Generation Fake process and exchanges files with its own isolated Container test job. The present preflight nevertheless rejects a `Ready` Count Worker Task, and the formal deployer also starts the Count Worker and insists that it become `Running`. Those are two separate gates. Removing only the acceptance-script check would not make the deployment path independent of Count Worker liveness.

The supplied Windows observations establish that the Task exists, is enabled, and is currently `Ready`; they do not establish a currently running Python Count Worker. This repository inspection did not execute Windows commands, inspect live processes, or determine the cause of the two `0xC000013A` results.

## Python Count Worker lifecycle

- `tools/windows_api_runner/worker_task.ps1:20-25` invokes `py.exe -3 -m tools.windows_api_runner.worker` without `--once`, waits synchronously for it, and captures its exit code. The wrapper writes `START` and `EXIT` to its lifecycle log and exits with the Python code (`worker_task.ps1:11-14, 33-38`). It has no supervisor loop.
- `tools/windows_api_runner/worker.py:252-259` has a continuous polling loop, defaulting to three seconds (`worker.py:20-24`). `main()` selects a single poll only with `--once`; otherwise it calls `run_forever()` (`worker.py:283-309`). There is no internal time limit in this path. The optional `stop_event` can end the loop, but `main()` does not pass one. No explicit Ctrl+C or signal handler appears in this module. Normal `RunnerError` is reported and returns exit code 2 (`worker.py:310-312`).
- A missing Auto-Run policy loads as disabled (`tools/windows_api_runner/auto_run_policy.py:38-43`). With policy disabled, `poll_once()` returns before fetching Docker requests or accessing credentials (`worker.py:113-126`). Its loop still continues. Thus an absent policy is a deny-by-default dispatch condition, not an intended worker shutdown condition.
- The Scheduled Task is registered with an at-logon trigger, interactive limited principal, and `IgnoreNew` instance policy, then started by the bootstrap (`tools/windows_api_runner/bootstrap_worker.ps1:32-45`). `Ready` means this Task is not presently in its `Running` state; it does not explain why. Event 330 and `0xC000013A` are consistent with interruption, but neither proves the cause of all exits or a Python defect. The reported `START`/`EXIT` evidence and a live process check would be needed to diagnose that separately.

## WP3.5-A preflight and deployment gates

- The acceptance script rejects any Task state other than `Running` at `tmp/WP3_WINDOWS_NATIVE_FAKE_ACCEPTANCE.ps1:32-33`; it repeats the same condition after deployment at lines 101-102. This directly blocks the reported `Ready` state.
- The script checks Docker, the installed Runner package, disabled Auto-Run, source manifest hashes, and the Generation CLI (`tmp/WP3_WINDOWS_NATIVE_FAKE_ACCEPTANCE.ps1:15-31, 35-100`). Its Fake driver is invoked separately at lines 108-113. It does not call the Count Worker.
- If deployment is needed, the script invokes `deploy_runner.ps1` (`tmp/WP3_WINDOWS_NATIVE_FAKE_ACCEPTANCE.ps1:81-87`). That deployer starts or bootstraps the Count Worker, then requires `Running` both immediately and two seconds later (`tools/windows_api_runner/deploy_runner.ps1:185-207`). A `Ready` Task can therefore still cause deployment rollback even if the acceptance script's two checks are relaxed. The deployer records whether it was initially Running at line 83, but the shown deployment path starts it regardless.

## Count Worker / Generation Host isolation

| Resource | Count Worker | WP3.5-A Generation Fake acceptance |
|---|---|---|
| Process | Task wrapper launches `tools.windows_api_runner.worker` (`worker_task.ps1:20-21`) | Acceptance script launches a separate Python Fake driver (`tmp/WP3_WINDOWS_NATIVE_FAKE_ACCEPTANCE.ps1:108-113`) |
| Package files | Installed under `C:\SupplyChainCopilot\runner\tools\windows_api_runner` | Imports Generation modules from that same installed Runner root (`tmp/WP3_WINDOWS_NATIVE_FAKE_HOST.py:82-93`) |
| Host exchange | `C:\SupplyChainCopilot\api_exchange` by default (`tools/windows_api_runner/worker.py:20-24, 269-280`) | Fresh per-job `%TEMP%\SupplyChainCopilotWP3NativeFake\<job>\exchange` (`tmp/WP3_WINDOWS_NATIVE_FAKE_HOST.py:95-103`) |
| Container exchange | Default `.../tmp/windows_runner_exchange` (`worker.py:20-24`) | Per-job `.../tmp/wp3_generation_native_fake/<job>` (`tmp/WP3_WINDOWS_NATIVE_FAKE_HOST.py:19-21, 103`) |
| Host SQLite | `%LOCALAPPDATA%\SupplyChainCopilot\runner_state.sqlite3` (`worker.py:269-276`) | Per-job `%LOCALAPPDATA%\SupplyChainCopilot\wp3_native_fake\<job>\host-state.sqlite3`; separate UNKNOWN test database (`tmp/WP3_WINDOWS_NATIVE_FAKE_HOST.py:95-99, 132-139, 192-199`) |
| Transport / credentials | Production Count Worker constructs `WindowsCredentialManager` and `UrllibTransport`, but disabled policy stops before dispatch (`worker.py:301-304, 113-126`) | Fake driver injects `FakeCredentials` and `FakeTransport` (`tmp/WP3_WINDOWS_NATIVE_FAKE_HOST.py:121-139`) |

The Generation Host CLI is a separate manual entry point, described as never invoked by the Count Worker (`tools/windows_api_runner/generation_host.py:1-4`). Its real entry point uses Host-local credentials and the shared Runner SQLite path (`generation_host.py:280-292`), so **production** Generation would have a shared package and SQLite file with Count operations. That does not apply to this Fake acceptance, whose state and exchanges are isolated. Package deployment can still affect a running Count Worker because both import files from the same Runner root; manifest verification and the deployer's backup/rollback rules remain relevant.

The Fake driver runs the Container half with `docker.exe exec` and transfers files with `docker.exe cp` (`tmp/WP3_WINDOWS_NATIVE_FAKE_HOST.py:25-49, 106-120, 152-175`). The Container half creates a fresh job and performs Generation collect through the existing integration (`tmp/WP3_WINDOWS_NATIVE_FAKE_CONTAINER.py:39-85`). Neither code path requires the Count Worker process or its scheduled task to poll.

## Proposed minimal change — not implemented

1. In `tmp/WP3_WINDOWS_NATIVE_FAKE_ACCEPTANCE.ps1`, replace both exact-`Running` gates with read-only checks that the existing Task is present, enabled, and still points to the expected limited interactive Count Worker action. Preserve the current Auto-Run-disabled and manifest checks. Report `Ready` as a separate Count Worker health observation, without claiming Count Worker runtime acceptance.
2. For a run requiring package deployment, adjust the **Generation acceptance deployment path** so it preserves the Task's pre-deployment state: a previously `Ready` Count Worker should remain `Ready`, and the acceptance should verify package hashes, Generation CLI import, and backup/rollback outcome without starting it solely for Generation Fake acceptance. The formal deployer currently requires `Running` and starts an existing Task, so this part needs an explicit, separately tested implementation before the acceptance script can be rerun safely with a `Ready` Task. Do not simply skip the deployer's checks while retaining its side effects.
3. Keep Count Worker liveness testing as a separate diagnostic if Count service health is an acceptance objective. It is not evidence that the Generation Fake path works.

## Risks and unresolved questions

- The actual Windows Python process state, exact reason for `0xC000013A`, and whether the Count Worker remains healthy when restarted are not verified by repository inspection.
- The installed Windows package contents and whether `needsDeployment` would be true cannot be determined without current Host hashes. If no deployment is needed, only the acceptance script's two `Running` gates block this specific preflight.
- Existing deployment behavior starts the Count Worker and may roll back when it remains `Ready`; changing that behavior must retain prior backups, manifest verification, and safety checks.
- The production Generation CLI and Count Worker use the same Runner package and Host state SQLite file. Their concurrent production behavior was not tested here; the Native Fake acceptance uses isolated state.

## Read-only confirmation

Only repository source and scripts were inspected. No Worker, Task Scheduler action, deployment, test, API dispatch, credential or key access, database, exchange file, policy, or runtime state was touched. No existing file was modified. This report is the sole new file.
