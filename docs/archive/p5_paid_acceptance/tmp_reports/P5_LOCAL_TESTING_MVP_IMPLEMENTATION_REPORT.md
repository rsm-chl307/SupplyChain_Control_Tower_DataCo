# P5 Local Testing MVP — Implementation Report

**Status: IMPLEMENTED WITH LIMITATIONS**

The offline Local Testing MVP is implemented and the relevant synthetic regression tests pass. Native Windows setup has not been run, Auto-Run remains disabled, and no real API request was made. The original EV-01 workflow remains `UNKNOWN` and continues to block new P5 preparation until Owner-authorized close-out.

## Architecture and operation

The Container-side `local_token_count_e2e` command creates a trusted synthetic Run, validated Brief and exact ProviderRequest, persists one Request UUID and package, then waits for the matching response. A Windows Task Scheduler Worker polls the fixed Container exchange using `docker cp`, validates the package and Windows-local policy, executes only the Input Token Count operation, copies the response back, and verifies the copied bytes. The original Container process performs P5 Collect and the existing Evidence Gate with the same in-memory trusted objects.

The API Key remains in Windows Credential Manager. The Worker obtains it only after local policy acceptance; it exists only in Windows Worker process memory during the request. No secret is included in SQLite metadata, logs, or exchange packages. Docker does not receive a credential, Credential Manager interface, or shared mount.

The local Auto-Run policy is stored at `%LOCALAPPDATA%\SupplyChainCopilot\auto_run_policy.json` and defaults to disabled. It strictly allowlists `input_token_count`, `gpt-6-luna`, and configured P5 Case IDs. The current limits are at most 100 requests per UTC day (default 1 when explicitly enabled), a 1 MiB Request Package, and a 786,432-byte payload. SQLite uses an atomic dispatch claim so concurrent Worker processes cannot exceed the configured daily request count. This is a call-count and byte-size limit, not a dollar-spend guarantee or token estimate. P5's 25,000-token Evidence Gate remains in force after collection.

The Runner's manual CLI and `EXECUTE` prompt remain available. The background Worker bypasses that per-request prompt only after its Windows-local Auto-Run policy accepts the package. The policy itself cannot be configured by the Container.

## Files changed or added for this task

- `tools/windows_api_runner/api_runner.py` — durable dispatch lookup, atomic local daily quota/identity claim, preclaimed execution support, local failure/UNKNOWN response persistence.
- `tools/windows_api_runner/auto_run_policy.py` and `auto_run_policy.template.json` — strict Windows-local policy parser and disabled template.
- `tools/windows_api_runner/worker.py` — fixed-path Docker CLI exchange, policy-before-credential processing, automatic request/response transfer, duplicate and restart recovery, UNKNOWN preservation, no redispatch.
- `tools/windows_api_runner/bootstrap_worker.ps1`, `start_worker.ps1`, `stop_worker.ps1`, `status_worker.ps1`, `enable_auto_run.ps1`, `disable_auto_run.ps1` — one-time Task Scheduler setup and local policy controls.
- `tools/windows_api_runner/response-package.schema.json` — represents host-local pre-dispatch and UNKNOWN responses without inventing an HTTP status.
- `tools/windows_api_runner/README.md` — Worker, policy, host setup, automatic E2E and legacy manual operation instructions.
- `src/ai_copilot/windows_runner_exchange.py` — distinguishes Worker status, non-2xx responses, identity/digest errors and evidence failures during collection.
- `src/ai_copilot/p5_token_count_orchestrator.py` — distinguishes uncertain outcomes from explicit failures; only exact validated historical HTTP 400 evidence can become `CONFIRMED_FAILED`; ordinary `FAILED` does not unlock the global gate.
- `src/ai_copilot/local_token_count_e2e.py` — waits for automatic Worker response and collects without requiring manual file copies or a per-request `EXECUTE`; interrupted/timeout workflows preserve the original UUID as unresolved.
- `tests/test_windows_api_runner_policy.py`, `tests/test_windows_api_runner_worker.py` — policy, Worker, atomic quota, Fake Docker exchange, credential redaction, restart/UNKNOWN and complete Fake E2E tests.
- `tests/test_local_token_count_e2e.py`, `tests/test_p5_token_count_reconciliation.py`, `tests/test_input_token_count_payload.py` — operator workflow, explicit failure classification, and preserved P5 evidence/digest behavior.

These files were in a worktree that already contained extensive staged/unstaged/untracked work before this task. No unrelated work was reset, restored, staged, or removed.

## Windows startup and policy configuration

The Windows package must be deployed beneath `C:\SupplyChainCopilot\runner` with the Python package layout intact. The existing Container is retained; deployment uses Docker CLI file copy only:

```powershell
$ContainerName = 'codex-sandbox-lab-005'
$Repo = '/workspace/SupplyChain_Control_Tower_DataCo'
$RunnerRoot = 'C:\SupplyChainCopilot\runner'
New-Item -ItemType Directory -Force "$RunnerRoot\tools" | Out-Null
docker cp "${ContainerName}:${Repo}/tools/__init__.py" "$RunnerRoot\tools\__init__.py"
docker cp "${ContainerName}:${Repo}/tools/windows_api_runner" "$RunnerRoot\tools\"
```

One-time Windows bootstrap (not run from this Container):

```powershell
Set-Location C:\SupplyChainCopilot\runner
.\tools\windows_api_runner\bootstrap_worker.ps1
```

This installs and starts a limited-privilege, interactive-user Task Scheduler task at logon. The default Container exchange is `/workspace/SupplyChain_Control_Tower_DataCo/tmp/windows_runner_exchange`; the Windows exchange is the requested `C:\SupplyChainCopilot\api_exchange`. Request and response folders are created there. Runner SQLite state, policy, and logs stay under `%LOCALAPPDATA%\SupplyChainCopilot`.

Bootstrap leaves policy disabled. Enabling automatic dispatch is a separate explicit Windows-owner action, limited to selected Case IDs and daily request count:

```powershell
.\tools\windows_api_runner\enable_auto_run.ps1 -AllowedCaseIds EV-02 -MaxRequestsPerUtcDay 1
```

The script requires the operator to type `ENABLE LOCAL INPUT TOKEN COUNT AUTO-RUN`. The Worker will then run as that Windows user and read only that user's Credential Manager entry after policy approval. Use `status_worker.ps1`, `start_worker.ps1`, and `stop_worker.ps1` for task state/control. Policy can be disabled with `disable_auto_run.ps1`.

The bootstrap and scripts were not run because this environment has no Windows PowerShell/Task Scheduler or Windows Docker CLI. `pwsh` was not available here. No native Windows behavior is claimed as verified.

## P5 operation after Owner review

After the original UNKNOWN is explicitly closed by the Owner, the next unused pinned Case can be run in the Container:

```bash
python -m src.ai_copilot.local_token_count_e2e --case EV-02
```

The command prints the UUID, model and digests, then waits. A running Windows Worker with enabled matching policy transfers the request, runs the fixed count-only endpoint once, returns the response, and P5 collects it. It does not invoke Generation, paid campaign logic, Owner Approval, or the paid Ledger.

If the process is interrupted, a response is missing, or transport/persistence is uncertain, the existing UUID remains unresolved/UNKNOWN. The Worker never resends a recorded UUID. A confirmed HTTP 400 can be closed only from exact original Request/Response evidence, matching SHA-256 values, exact UUID confirmation and a reason; closure appends an audit event. No reconciliation was run by this task.

## EV-01 historical workflow

The original artifacts were inspected read-only. The Request and Response files remain unchanged; their SHA-256 digests are:

- Request package: `3168b19f6f5502ce3c816f2fcbc696f1f2b4bce70ca69eeb70f85fe39f427c5e`
- Response package: `e0e506702837ecc2461e9b44766eb5c971f18622aaf8053ebb8f2b0499530385`
- Full payload digest: `bbe6008ee08070e02c5de4ee53e702709d6e93ff420820afb0f64b2a91e5514c`
- Count Projection digest: `ac39e0c90a29873f933687cb0b745a945ee525573f23251260df945f812d8444`

The read-only checks confirmed matching Request/Response UUID, Case `EV-01`, Run `sequential_20261124T120401_840ee64ffe77`, model `gpt-6-luna`, full payload and projection digests, exact response-package field set, HTTP 400, `FAILED_AFTER_DISPATCH`, and the `unknown_parameter / background` error. The workflow SQLite row still says `UNKNOWN`. These artifacts satisfy the implemented exact-evidence predicate for a confirmed failure; the original Case remains reserved. This report does **not** close it. The Owner must separately authorize and perform the exact-UUID close-out before a different Case can pass the global Prepare Gate.

## Test results

All transport and credential behavior in these tests is Fake/Synthetic. No real Docker CLI or Windows host command was run.

| Command / check | Result |
|---|---:|
| `python -B -m py_compile` on changed Python modules/tests | PASS |
| `python -B -m unittest tests.test_windows_api_runner_policy tests.test_windows_api_runner_worker` | PASS, 16 tests |
| `python -B -m unittest tests.test_p5_token_count_reconciliation tests.test_p5_windows_token_count_orchestrator` | PASS, 20 tests |
| `python -B -m unittest tests.test_local_token_count_e2e` | PASS, 3 tests |
| `python -B -m unittest tests.test_input_token_count_payload tests.test_p5_token_count_reconciliation` | PASS, 16 tests |
| `python -B -m unittest tests.test_windows_api_runner tests.test_p5_windows_runner_exchange tests.test_input_token_count_payload tests.test_p5_token_counting_gate tests.test_p5_windows_runner_orchestrator_e2e` | PASS, 42 tests |
| `python -B -m tests.synthetic_only_suite integrated` | PASS, 202 tests; 0 failures/errors/skips |
| Isolated Streamlit UI case after an initial resource-contention timeout | PASS, 1 test |

The integrated suite's first run had one Streamlit AppTest timeout while another test process was running; the case passed alone and the final standalone integrated run passed all 202 tests. Existing Streamlit deprecation/session-context warnings were emitted, unrelated to this change.

## Safety review and limits

- Real Input Token Count API requests: **0**.
- Responses Generation requests: **0**.
- Windows Runner dispatches: **0**.
- Credential Manager/API Key access or changes: **0**.
- Paid Ledger, Owner Approval, Campaign or Production Archive operations: **0**.
- Real EV-01 reconciliation: **not performed**; state remains `UNKNOWN`.
- Real Provider lock and Generation paths: unchanged and not enabled by this Worker.
- Native Windows import, Credential Manager, Task Scheduler, and Docker transfer acceptance: **not run**; Windows-side bootstrap remains pending.

The Windows-local policy limits operation, model, case labels, request size and daily call count. It is not a cryptographic signature proving that a request payload originated from the P5 trusted Run; a Container able to write requests could alter a payload and recompute its digest while staying within the allowed operation/model/case/size limits. Do not enable Auto-Run when the Container is not trusted. No new signing/authorization system was added, consistent with the MVP scope.

The Worker bounds payload bytes, not token count; byte length is not a token estimate. The existing 25,000-token gate runs after the count response. This implementation makes no provider-side spend guarantee.

## Final status

**IMPLEMENTED WITH LIMITATIONS** — offline Local Testing MVP and Fake end-to-end flow pass. Windows bootstrap, local policy opt-in, real credential availability, and any real E2E remain unverified and were not performed. EV-01 remains `UNKNOWN` pending separate Owner close-out authorization. Stop here for Owner review.
