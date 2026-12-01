# WP3.5-A — Windows Generation Deployment & Native Fake Acceptance

## Formal close-out — 2026-11-25

**PASS — Windows Native Fake Acceptance.** This PASS applies only to the isolated Generation deployment and Native Fake acceptance scope. It does not establish production paid dispatch readiness. The Owner supplied the successful Windows PowerShell execution output; the matching Container-side `tmp/wp3_generation_native_fake/f8a9340fbabf4458b9665cb4d52aa6f9/summary.json` was inspected locally. The preparation notes below are retained as historical records and their earlier “pending Windows execution” status is superseded by this close-out.

| Evidence | Actual result |
|---|---|
| Count Worker Task | `Ready`; Generation Fake proceeded without Count Worker liveness. Its health was not assessed. |
| Generation deployment | `GENERATION_DEPLOYMENT_PASS files=7`; backup `C:\Users\kenop\AppData\Local\SupplyChainCopilot\backups\generation_6d1b43308e9c495cad2348374997bb4e` |
| Deployment stage | `C:\Users\kenop\AppData\Local\Temp\WP3NativeFakeStage_a63f279f002e4039871d5cc2f72ab638` |
| Manifest/dependency | 25/25 deployed files matched; `cryptography==46.0.7` |
| Fake request | Case `EV-01` (synthetic test fixture), Run `sequential_20261125T075423_88099e3f7291`, UUID `a4b4fa7e-6a60-416f-9b97-bb908fe8ec02` |
| Host test locations | Exchange `C:\Users\kenop\AppData\Local\Temp\SupplyChainCopilotWP3NativeFake\f8a9340fbabf4458b9665cb4d52aa6f9`; state `C:\Users\kenop\AppData\Local\SupplyChainCopilot\wp3_native_fake\f8a9340fbabf4458b9665cb4d52aa6f9` |
| Proposal/response SHA-256 | `f3ef19404ca3b6df6fd3798b10791ca11f3522b405c154a1682f1fbadb1ce713` / `9ad936de768a274c9d0f65eecc784328e0e950520ac7fe5611f92abffa53ef89` |
| Generation Fake result | `NATIVE_FAKE_PASS`; Fake Transport calls 1; P1 `SUCCEEDED`; Archive `GENERATION_INTENT` + `GENERATION_RESULT` |
| Accounting | Charge `null`; Ledger `UNKNOWN`/HELD. This is neither charge reconciliation nor settlement. |
| Safety | Auto-Run disabled; real API calls 0; Credential Manager accesses 0; `unknown_fake_retried=false`. |

The Fake EV-01 UUID above is unrelated to the historical real-provider EV-01 UNKNOWN request, which remains unresolved and untouched. The Windows output reports that Count Worker files/Task, Auto-Run and Runner SQLite were not changed; this was not independently inspected on the Host from the Container. Actual Credential Manager operation, formal Owner/password/key provisioning, real provider compatibility, charge reconciliation and paid dispatch remain unverified.

**WP3.5 consolidated close-out:** WP3.5 is **PASS — Offline Fake and Windows Native Fake Validation** within its authorized scope. The separate WP3.5-B corrected Windows Host Fake security run passed 13 tests with Python exit code 0; its evidence and the inconclusive first attempt are recorded in `WP3_5_B_IMPLEMENTATION_AND_STAGED_VERIFICATION_REPORT.md`. Neither result qualifies production paid dispatch. WP3.6 is planning only; WP3.7 live qualification requires separate authorization.

**Current deployment update:** The Count Worker lifecycle requirement described below was removed from the Generation Native Fake acceptance path. The current manifest contains 25 files, including `deploy_generation.ps1`; Generation deployment now uses that script and leaves the Count Worker Task and its files untouched. See `WP3_5_A_COUNT_WORKER_DECOUPLING_IMPLEMENTATION_REPORT.md` for the change and offline validation. The earlier 24-file and Worker-restart statements below describe the prior preparation state.

**Historical preparation checkpoint (superseded):** The Container cannot directly invoke Windows PowerShell 5.1, Task Scheduler or Docker Desktop CLI. At this earlier checkpoint the Owner had not yet run the prepared Host bootstrap. The subsequent successful Windows output above establishes Native Fake acceptance.

## Preflight and environment

- Repository: `/workspace/SupplyChain_Control_Tower_DataCo`; target Container `codex-sandbox-lab-005`; target Windows Runner `C:\SupplyChainCopilot\runner`.
- Container-side `tmp/windows_runner_exchange` exists. The Windows Runner currently installed on Host, current Task Scheduler state, Python version, Docker CLI, and Auto-Run state are **not directly observable from this Container**. Prior Windows evidence is historical and is rechecked by the bootstrap before it changes anything.
- Current `tools/windows_api_runner/source-manifest.json`: **24 files**, all 24 local SHA-256 entries match; its recorded formal deployer SHA-256 also matches. `tests.test_windows_runner_deployment` passed 6/6 locally. The manifest/deployer do not copy exchange contents or Credential Manager entries.
- The formal `deploy_runner.ps1` performs preflight, full package backup, WAL-aware SQLite backup, manifest-verified staging, post-install verification, Worker restart check and rollback on failure. The WP3.5-A bootstrap refuses to overwrite an installed Runner file whose hash differs from the Container source, except the expected README update; it only allows missing Generation files. If the installed Host differs unexpectedly, it stops for review.

## Deployment files

The formal manifest lists: `README.md`, `__init__.py`, `api_runner.py`, `auto_run_policy.py`, `auto_run_policy.template.json`, `backup_runner_state.py`, `bootstrap_worker.ps1`, `disable_auto_run.ps1`, `enable_auto_run.ps1`, `generation_authorization.py`, `generation_host.py`, `generation_key_setup.py`, `generation_owner.py`, `generation_permit.py`, `request-package.schema.json`, `requirements-generation.txt`, `response-package.schema.json`, `start_worker.ps1`, `status_worker.ps1`, `stop_worker.ps1`, `store_credential.py`, `verify_credential.py`, `worker.py`, `worker_task.ps1`. Only the Generation dependency `cryptography==46.0.7` is approved for installation. The bootstrap checks its exact import version and installs it with `py -3 -m pip install --user cryptography==46.0.7` only if needed.

The Host bootstrap is [`tmp/WP3_WINDOWS_NATIVE_FAKE_ACCEPTANCE.ps1`](../../../../tmp/WP3_WINDOWS_NATIVE_FAKE_ACCEPTANCE.ps1). It verifies the running Container, current limited Worker Task, disabled/absent Auto-Run policy, manifest and installed files. If deployment is needed, it calls the existing formal deployer after dependency verification, preserving its backup and rollback. It then verifies all 24 installed hashes and `generation_host --help` before running the Fake harness. The bootstrap does **not** provision or inspect any Owner password, Host private key, P5 issuer private key or OpenAI API key.

## Native Fake acceptance design

The prepared Host driver is `tmp/WP3_WINDOWS_NATIVE_FAKE_HOST.py`; the Container half is `tmp/WP3_WINDOWS_NATIVE_FAKE_CONTAINER.py`. Both create a new test job ID. The Container half uses the approved synthetic Harness and existing P5 test fixture to create an isolated trusted Run, Brief, ProviderRequest, exact Fake count evidence, test-only paid Ledger/Archive and signed Proposal. The Windows half uses an ephemeral in-memory Host signing key, an in-memory synthetic Owner verifier, the existing `FakeCredentials`/`FakeTransport` fixture and a separate Host SQLite file under `%LOCALAPPDATA%\SupplyChainCopilot\wp3_native_fake\<job-id>`. Its exchange is under a new `%TEMP%\SupplyChainCopilotWP3NativeFake\<job-id>` directory. No production `runner_state.sqlite3`, Windows exchange directory or Credential Manager target is used.

The Host driver launches the Container half through **actual Windows `docker.exe exec`**, transfers the Proposal/public keys, signed Host authorization, final Permit and signed response through **actual Windows `docker.exe cp`**, then checks the same UUID in P5 Collect, P1 validation, Archive Intent/Result and Ledger UNKNOWN/HELD. A null charge is expected and does not release another case. Native negative assertions include a wrong synthetic Owner password, tampered signed Permit, duplicate Host dispatch, restart persistence, synthetic transport timeout and UNKNOWN no-retry. The existing WP3 local tests cover changed payload/permit, archive failure, missing response, tampered signed response and response-write failure.

The test uses an isolated synthetic EV-01 fixture because that fixture is already compatible with the existing paid case registry. It does not read or mutate the historical real EV-01 UNKNOWN workflow or its UUID. The test UUID is generated afresh.

## Local preparation checks completed

| Check | Result |
|---|---|
| Python syntax for both new Fake harness scripts | PASS (`python -B -m py_compile`) |
| Standalone 24-file Runner copy in a temporary Linux directory; `generation_host --help` | PASS; proves package-relative imports locally, not Windows compatibility |
| Container manifest and formal deployer hashes | PASS (24/24 and deployer match) |
| Deployment regression | PASS (6/6) |
| Existing WP3 Host/Permit and deployment focused regression | PASS (20/20): `python -B -m unittest -q tests.test_windows_generation_host tests.test_windows_generation_permit tests.test_windows_runner_deployment` |
| Local simulated Host/Container Fake handoff, one UUID | PASS; P1 `SUCCEEDED`, Archive `GENERATION_INTENT` + `GENERATION_RESULT`, Ledger `UNKNOWN` because charge is null, one FakeTransport call |
| Windows PowerShell 5.1 parser/runtime | NOT VERIFIED; unavailable in this Container |
| Windows dependency installation/deployment/Task Scheduler | NOT VERIFIED; requires Host execution |
| Actual Windows Docker CLI transfer and native Fake E2E | NOT VERIFIED; requires Host execution |

The first local simulation attempted direct script invocation and failed to import `src` because Python placed `tmp/` rather than the repository root on `sys.path`; it created no P5 request. The Host driver was corrected to launch the Container half as `python -B -m tmp.WP3_WINDOWS_NATIVE_FAKE_CONTAINER`. The following local simulation passed with test UUID `44c4cb61-b44c-49e6-8066-ecbb5ce09384`, Run `sequential_20261125T064632_2907f5a4bdfc`, Proposal SHA-256 `798df17516c1d15491d6de38f503b90967ffbd89795a57e363456a9708807888`, final package SHA-256 `ae1cdbd2fc88a938740325f27af1892854ca1d6610ca1f8fa2359409e8ab89fb`, and signed response SHA-256 `5786fe8973e71a5832585f8123c84ab08d765bde89c403722a018fbfb86aa520`. This was a Linux-side simulation, **not** Windows-native acceptance.

## One Host action required

Run this entire block once in Windows PowerShell 5.1 under the intended limited interactive user, then return the final output or the first error. It will not enable Auto-Run or invoke a real API:

```powershell
$script = Join-Path $env:TEMP 'WP3_WINDOWS_NATIVE_FAKE_ACCEPTANCE.ps1'
docker cp 'codex-sandbox-lab-005:/workspace/SupplyChain_Control_Tower_DataCo/tmp/WP3_WINDOWS_NATIVE_FAKE_ACCEPTANCE.ps1' $script
if ($LASTEXITCODE -ne 0) { throw 'Could not retrieve WP3 acceptance script' }
powershell.exe -NoProfile -ExecutionPolicy Bypass -File $script
```

Expected successful output includes `NATIVE_FAKE_PASS`, one test UUID, `p1_status=SUCCEEDED`, `ledger_state=UNKNOWN`, `fake_transport_calls=1`, `DEPLOYMENT_MANIFEST_MATCH=24`, `GENERATION_DEPENDENCY=cryptography==46.0.7`, `AUTO_RUN=DISABLED`, `REAL_API_REQUESTS=0` and `CREDENTIAL_MANAGER_ACCESS=0`. A failure stops without a retry; the formal deployer retains its backup/rollback evidence and the Fake harness retains its isolated logs and packages. Do not rerun after an ambiguous Host failure until its original job evidence is inspected.

## Security and remaining risks

No OpenAI API request, real Generation, Credential Manager access, formal Owner password/key setup, production Ledger/Archive operation, EV-01 close-out, Auto-Run change, Real Provider unlock, WP4 step, Docker Container stop/rebuild, Git commit or push occurred in the Container phase. The Linux Fake simulation used only ephemeral test keys, Fake Credentials/Transport and temporary test SQLite/Archive.

Native Windows results, Python 3.15 compatibility of the pinned dependency, Task Scheduler behavior after deployment and actual Windows `docker cp` have not yet been verified in this turn. The formal deployment may temporarily stop/restart the existing **Windows Worker Task**, with backup and rollback; it does not stop the Docker Container. No real API or production signing material is needed for the Fake acceptance. Actual billed charge remains unavailable in Fake tests, so Ledger UNKNOWN/HELD is the correct result.

**Historical verdict (superseded): PENDING WINDOWS NATIVE EXECUTION.** The formal close-out and actual Host output at the start of this report now establish WP3.5-A PASS for the isolated Fake scope.
