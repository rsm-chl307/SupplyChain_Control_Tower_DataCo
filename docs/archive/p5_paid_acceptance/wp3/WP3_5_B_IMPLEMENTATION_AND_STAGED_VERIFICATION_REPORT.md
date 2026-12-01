# WP3.5-A Close-out and WP3.5-B Staged Verification

**Formal close-out (2026-11-25): WP3.5 PASS — Offline Fake and Windows Native Fake Validation.** WP3.5-A Generation-only deployment and Native Fake workflow passed; WP3.5-B corrected Windows Host Fake security acceptance passed. This status applies only to the authorized Fake scope and does **not** establish production paid dispatch readiness.

**WP3.5-B Windows history:** The first Host security script attempt returned exit code 1 with `NativeCommandError` before a verified unittest result; it remains **inconclusive/blocked**, not a PASS. After the PowerShell capture correction, the Owner ran the script on Windows PowerShell 5.1 and reported **PASS**. The original attempt and its evidence remain historical records.

### Corrected Windows Host acceptance evidence

The Owner supplied the completed Windows PowerShell 5.1 output: `TEST_EVIDENCE=C:\Users\kenop\AppData\Local\Temp\WP35BHostSecurity_87dffce36b6c468aafe06b1ddc781e79`; `PYTHON_EXIT_CODE=0`; stdout was empty; stderr contained the normal unittest separator, `Ran 13 tests in 0.512s` and `OK`; final status was `WP3.5-B HOST FAKE SECURITY PASS`, `TEST_COUNT=13`, `REAL_API_CALLS=0`, `CREDENTIAL_MANAGER_ACCESS=0`, `COUNT_WORKER_TASK_CHANGES=0`. The final PowerShell invocation completed successfully. This is Owner-supplied Host output, not a Container rerun or formal Credential Manager test. The evidence directory and its stdout/stderr logs should be retained.

### Failure investigation and correction

At `tmp/WP3_5_B_WINDOWS_SECURITY_ACCEPTANCE.ps1:49` (original version), `$ErrorActionPreference='Stop'` and a direct native `py.exe ... unittest ... 1>stdout 2>stderr` call interacted badly with Windows PowerShell 5.1. The reported `py.exe : ------` / `NativeCommandError` is the standard unittest separator from stderr being promoted to a terminating PowerShell error. The script stopped before assigning `$LASTEXITCODE`, reading full stdout/stderr or printing its staging path. The outer PowerShell session's later “ACCEPTANCE COMPLETED” text was unconditional and is not a test result.

Reproduction of the **Python side only** in the Container, using the exact three staged test modules and discovery pattern, produced `Ran 13 tests`, `OK`, and exit code 0 while writing the separator to stderr. This confirms that stderr output alone does not imply a test failure. It does **not** establish whether the original Windows Python process completed or whether an individual Windows test failed. The old Host stage path is not present in the supplied output; its known pattern is `%TEMP%\WP35BHostSecurity_<32-hex-job>`, with `test.stdout.log` and `test.stderr.log` if redirection created them. Those files were not accessed, changed, deleted or rerun from the Container. Passing the earlier dependency check and three SHA-256 checks shows that Python, `cryptography==46.0.7`, Docker fixture copying and staging succeeded up to the invocation; Python import/runtime failure remains unconfirmed until those old logs or the corrected run are reviewed.

The corrected script uses PowerShell 5.1 `Start-Process -Wait -PassThru` with separate stdout/stderr redirection, records the actual child exit code, prints both complete streams and the stage path, and explicitly distinguishes Python nonzero **FAIL** from infrastructure/discovery **BLOCKED**. It never treats stderr text alone as failure or hides a nonzero Python code. Zero/incomplete discovery remains BLOCKED. The script still uses only synthetic test modules and temporary files; no Runner deployment or Credential Manager access was added.

## WP3.5-A formal acceptance

The Owner supplied actual Windows PowerShell output showing `COUNT_WORKER_TASK_STATE=Ready`, `GENERATION_DEPLOYMENT_PASS files=7`, manifest 25/25, `cryptography==46.0.7`, Auto-Run disabled, no real API calls and no Credential Manager access. The Native Fake result was `NATIVE_FAKE_PASS`: synthetic Case EV-01, Run `sequential_20261125T075423_88099e3f7291`, UUID `a4b4fa7e-6a60-416f-9b97-bb908fe8ec02`, Proposal SHA-256 `f3ef19404ca3b6df6fd3798b10791ca11f3522b405c154a1682f1fbadb1ce713`, Response SHA-256 `9ad936de768a274c9d0f65eecc784328e0e950520ac7fe5611f92abffa53ef89`, one Fake Transport call, P1 `SUCCEEDED` and no Fake UNKNOWN retry. The matching Container-side summary was inspected at `tmp/wp3_generation_native_fake/f8a9340fbabf4458b9665cb4d52aa6f9/summary.json`. It also confirms Archive Intent + Result, `charge=null` and Ledger `UNKNOWN`/HELD.

The Windows Generation backup path was `C:\Users\kenop\AppData\Local\SupplyChainCopilot\backups\generation_6d1b43308e9c495cad2348374997bb4e`; stage path was `C:\Users\kenop\AppData\Local\Temp\WP3NativeFakeStage_a63f279f002e4039871d5cc2f72ab638`. Formal evidence and limits are recorded in `WP3_WINDOWS_NATIVE_ACCEPTANCE_REPORT.md`. The synthetic EV-01 test is unrelated to historical real EV-01, which remains unresolved. Count Worker health, actual Credential Manager lookup, charge settlement and paid dispatch were not tested.

## WP3.5-B scope and design decisions

The detailed test matrix is in `WP3_5_B_VERIFICATION_PLAN.md` (B01–B20). Inspection found that the necessary production seams already exist: `CredentialStore` is injectable, `HostGenerationExecutor` receives a credential store and transport, Host Owner Authorization is scoped/short-lived/nonce-bearing, P5 and Host signatures use different keys, the Host permit claim is durable and one-use, and Container collection verifies signed response identity and raw digest. No change to those security contracts was needed. This task added focused failure injection and a Host-only Fake test handoff, rather than changing Count Worker, P1/P2 contracts or production dispatch behavior.

| WP3.5-B stage | Completed locally | Boundary |
|---|---|---|
| B.1 Owner Gate/security | Existing scope, expiry, nonce, signature, revocation, replay and durable-claim tests verified; added IN_PROGRESS restart recovery test. | Formal Owner credential not read or configured. |
| B.2 Credential boundary | Reused production injectable credential-store seam; added tests for pre-claim rejection, revoked permit, credential-like response redaction and absent usage/charge. | Real Windows Credential Manager lookup unverified. |
| B.3 Fake handoff | Reused WP3.5-A native same-UUID result; added signed-response raw-digest and duplicate Collect checks. | No second native Fake E2E was run. |
| B.4 Recovery | Existing timeout/response-write failure and new claim failure/restart tests passed; UNKNOWN/HELD remains non-retryable. | Fault injection simulates crashes; no OS process-kill proof. |
| B.5 Windows preparation and acceptance | The corrected PowerShell 5.1 script copied three Host-only Fake test modules into isolated staging and executed 13 tests on the Windows Host. | Formal credentials, keys, real transport and production data were not tested. |

### Verification coverage against the plan

| IDs | Result | Evidence |
|---|---|---|
| B01–B04, B08 | Offline Fake PASS | Owner, authorization and permit suite; distinct ephemeral keys and temporary SQLite. |
| B05 | **Windows Host Fake PASS: 13 tests, Python exit 0**; first focused attempt remains inconclusive | Corrected Owner-supplied Windows PowerShell output and `TEST_EVIDENCE` path above; original attempt's Python completion remains unverified. |
| B06 | Offline Fake PASS | Fake credential injection, missing-credential rejection, no credential-like response persistence. |
| B07 | NOT EXECUTED | Formal Credential Manager access requires a separate Owner action. |
| B09 | WP3.5-A Native Fake PASS; offline Host/Container tests PASS | One UUID, signed handoff, P1 and Archive; charge remains null. |
| B10–B12 | Offline Fake PASS | Signature/raw digest, duplicate Result, Archive failure, null usage/charge. |
| B13–B16 | Offline fault-injection PASS | Claim failure, CLAIMED and IN_PROGRESS restart recovery, transport timeout, response-write failure, missing response. |
| B17–B20 | NOT AUTHORIZED / NOT EXECUTED | Real provider, formal keys, production Ledger/Archive and paid evaluation require separate Owner decisions. |

## Files created or modified

- Updated `docs/ai_copilot/p5_offline_evaluation/WP3_WINDOWS_NATIVE_ACCEPTANCE_REPORT.md` and `WP3_5_A_COUNT_WORKER_DECOUPLING_IMPLEMENTATION_REPORT.md` with the supplied native result.
- Created `docs/ai_copilot/p5_offline_evaluation/WP3_5_B_VERIFICATION_PLAN.md` and this report.
- Modified `tests/test_windows_generation_host.py` for claim/revocation, signed raw-digest mismatch, null usage/charge, duplicate Collect and credential-like response behavior.
- Modified `tests/test_windows_generation_permit.py` for IN_PROGRESS restart recovery.
- Created `tmp/WP3_5_B_WINDOWS_SECURITY_ACCEPTANCE.ps1` and `tests/test_wp35b_windows_acceptance_script.py` for the staged native Fake security check.
- Corrected those two files after the first Host attempt: robust native process capture, explicit PASS/FAIL/BLOCKED and regression tests for stderr-only success and nonzero Python failure.

No Count Worker, Token Count worker/schema, Generation production source, P1/P2 contract, Real Provider lock, production Ledger/Archive, Windows Task Scheduler, existing Runner SQLite or historical EV-01 evidence was changed.

## Test commands and exact results

| Command | Result |
|---|---|
| `python -B -m pytest -q -p no:cacheprovider tests/test_windows_generation_host.py -k 'claim_failure_and_revocation or wrong_raw_digest or missing_usage_and_charge or credential_like_provider_body'` | **4 passed, 9 deselected** (53.45 s) |
| `python -B -m pytest -q -p no:cacheprovider tests/test_wp35b_windows_acceptance_script.py tests/test_windows_generation_owner.py tests/test_windows_generation_authorization.py tests/test_windows_generation_permit.py` | **14 passed, 17 subtests passed** (0.74 s) after final recovery test |
| `python -B -m pytest -q -p no:cacheprovider tests/test_windows_generation_host.py tests/test_windows_generation_ledger.py` | **18 passed, 5 subtests passed** (245.77 s) |
| `python -B -m pytest -q -p no:cacheprovider tests/test_ai_copilot_response_contract.py tests/test_p5_evaluation_archive.py tests/test_wp3_generation_deployment.py tests/test_windows_runner_deployment.py` | **22 passed, 3 subtests passed** (108.23 s) |
| `python -B -m pytest -q -p no:cacheprovider tests/test_wp35b_windows_acceptance_script.py` after the test-discovery guard was added | **1 passed** (0.01 s) |
| `python -B -m pytest -q -p no:cacheprovider tests/test_wp35b_windows_acceptance_script.py tests/test_windows_generation_owner.py tests/test_windows_generation_authorization.py tests/test_windows_generation_permit.py` after the PowerShell correction | **15 passed, 17 subtests passed** (0.79 s) |
| Staged exact unittest discovery in a fresh Container temp directory: `python -B -m unittest discover -s <stage> -p 'test_windows_generation_*.py' -q` | **Exit 0; Ran 13 tests; OK.** The separator was written to stderr. |
| Full relevant corrected-scope regression: `python -B -m pytest -q -p no:cacheprovider tests/test_windows_generation_host.py tests/test_windows_generation_ledger.py tests/test_ai_copilot_response_contract.py tests/test_p5_evaluation_archive.py tests/test_wp3_generation_deployment.py tests/test_windows_runner_deployment.py tests/test_windows_generation_owner.py tests/test_windows_generation_authorization.py tests/test_windows_generation_permit.py tests/test_wp35b_windows_acceptance_script.py` | **55 passed, 25 subtests passed** (328.95 s) |

The previous WP3.5-A complete Count/Token Count/Generation offline regression and 25/25 manifest verification remain valid; no affected production source changed here. The final targeted suite includes the new permit restart test. The separate corrected Windows PowerShell 5.1 run has now passed with 13 tests; it was not inferred from Linux execution. These overlapping Container suites are reported separately and are not summed into a single count.

The correction tests also simulated a passing unittest that writes to stderr and a failing unittest that returns a nonzero process code. The former returned 0; the latter returned nonzero with `FAIL` in stderr. Static script checks require `Start-Process`, separate streams, retained `ExitCode`, and explicit FAIL/BLOCKED branches. These Container checks do not replace Windows PowerShell 5.1 execution.

## Security and reliability findings

- Fake Credentials, Fake Transport, ephemeral signing keys, synthetic Runs and temporary SQLite/Archive/exchange were used. The new tests did not call the real API, retrieve any formal password/key or touch Credential Manager.
- Claim failure and revoked permit cause zero Fake credential or transport calls. A credential-like provider body becomes UNKNOWN and is not persisted as a Host response. A wrong raw-response SHA-256 is rejected by Container collection and holds the Ledger. Duplicate collection does not append another Archive Result or redispatch.
- A Host claim committed before a simulated crash recovers as UNKNOWN; an IN_PROGRESS claim likewise recovers as UNKNOWN. A response-write failure after Fake transport leaves UNKNOWN and one Fake call. Missing usage and charge remain null. These local transactions do not guarantee distributed exactly-once external generation.
- The Host-only script runs three selected test modules against the installed Runner package, with test SQLite under `tempfile.TemporaryDirectory()` and synthetic credentials only. It does not dispatch the Runner or alter Count Task, Auto-Run, production SQLite or exchange packages.
- No actual API credential entered Container memory, files, logs or this report because none was accessed. This is a scoped observation, not a claim that every future Windows credential operation has been verified.

## Git and remaining boundaries

Baseline Git status contained extensive unrelated modified and untracked user work, including the previously untracked Runner package and WP3 reports. Those changes were preserved; this task touched only the files listed above. The targeted final Git status shows the three updated/new WP3.5 reports, the verification plan, the two existing test modules and new script test as untracked; `tmp/` artifacts are ignored by Git. No reset, clean, checkout, commit or push occurred. Final `git diff --check`: **PASS**. Runner source manifest remains **25/25** matching and was not changed by this WP.

Remaining Owner-controlled stages: separately review real Credential Manager qualification, formal Owner verifier and signing-key provisioning, production Ledger/Archive readiness, and any real provider or paid evaluation request. These belong to the proposed WP3.6 qualification and later separately authorized live-dispatch phase. None is implied by Fake PASS. The real `gpt-6-luna` Responses compatibility and actual charge source remain unverified.

### Historical corrected Windows command (already completed)

Run the following corrected command in Windows PowerShell 5.1 under the existing limited Windows Runner user. It copies one script, runs only Host-local Fake tests and checks the returned exit code. It does not ask for a formal password or read Credential Manager:

```powershell
$script = Join-Path $env:TEMP 'WP3_5_B_WINDOWS_SECURITY_ACCEPTANCE.ps1'
docker cp 'codex-sandbox-lab-005:/workspace/SupplyChain_Control_Tower_DataCo/tmp/WP3_5_B_WINDOWS_SECURITY_ACCEPTANCE.ps1' $script
if ($LASTEXITCODE -ne 0) { throw 'Could not retrieve corrected WP3.5-B script' }
powershell.exe -NoProfile -ExecutionPolicy Bypass -File $script
if ($LASTEXITCODE -ne 0) { throw 'WP3.5-B Host Fake acceptance failed or was blocked; inspect TEST_EVIDENCE logs' }
'WP3.5-B CORRECTED HOST FAKE ACCEPTANCE COMPLETED'
```

Expected success: `WP3.5-B HOST FAKE SECURITY PASS`, `PYTHON_EXIT_CODE=0`, `TEST_COUNT=13` (or more), `TEST_EVIDENCE=<fresh temp path>`, `REAL_API_CALLS=0; CREDENTIAL_MANAGER_ACCESS=0; COUNT_WORKER_TASK_CHANGES=0`. The script rejects zero or incomplete test discovery. Return only the final PASS/FAIL/BLOCKED lines and sanitized test count or safe error, never a password, API key or private key. The action creates only isolated temporary test files and databases and is reversible by a later Owner cleanup; this task does not remove them. A failure requires inspection of that test stage. There is no real dispatch to retry, and no UNKNOWN real request should be resent.

The original Windows stage, if needed for diagnosis, can be located **read-only** under `%TEMP%\WP35BHostSecurity_*`; the exact GUID was never printed by the first script. Its `test.stdout.log` and `test.stderr.log` should be retained. The corrected run's exact evidence directory is recorded above. The corrected script prints `TEST_EVIDENCE` before launching Python, preserves complete logs, prints `PYTHON_EXIT_CODE`, and never converts a nonzero Python result into PASS. Its Windows-native Fake result is **PASS**; no repeat execution is requested by this close-out.
