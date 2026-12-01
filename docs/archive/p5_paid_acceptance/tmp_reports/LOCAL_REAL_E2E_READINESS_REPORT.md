# Local P5 Input Token Count E2E Readiness

**Date:** 2026-11-24  
**Final status:** **READY FOR OWNER REAL E2E TEST**  
**Real E2E executed:** No

## Case Selection

Selected **EV-01**, the existing pinned evaluation case in `docs/ai_copilot/p5_offline_evaluation/cases.v2.json`: `v1_1` synthetic fixture, Baseline scenario, two Brief records, no comparison. This is simpler than EV-05 while remaining an authoritative P5 case with exact existing Case/Run/Brief validation. It does not use historical token-count evidence. The CLI creates a new trusted Run and exact ProviderRequest each time it is allowed to start.

EV-05 remains supported by the generic trusted case builder, but its comparison path adds complexity without helping validate the Windows handoff lifecycle. Its historical 7,471 and later 7,477 token counts are not imported or substituted. The existing digest-bound evidence gate remains unchanged.

## Implemented Operator Workflow

New entry point: `src/ai_copilot/local_token_count_e2e.py`.

Run from the repository root inside the existing Container:

```bash
python -m src.ai_copilot.local_token_count_e2e --case EV-01
```

The command performs the following in one process:

1. Checks SQLite workflow records and request-directory orphans **before** creating a Run. Any unresolved or previously used Case is blocked; no replacement UUID is created.
2. Uses the pinned `cases.v2.json` definition and `SyntheticHarness` to issue a trusted synthetic Run.
3. Validates the Brief through `prepare_brief()` and constructs the exact `ProviderRequest` with model `gpt-6-luna`, execution profile `P5_PAID_ACCEPTANCE`, 25,000 input/output-token settings and the approved timeout.
4. Calls the existing P5 `prepare()` and `create_windows_handoff()` methods, retaining the exact `ValidatedBrief` and ProviderRequest in the live process.
5. Prints the generated Case/Run/UUID/model/profile/digests and exact configured-path Windows commands. It never launches Docker or the Windows Runner.
6. Waits for the operator to run the displayed Windows commands and manually confirm `EXECUTE` in the Windows Runner. It polls for the matching response when the operator presses Enter.
7. Calls the existing P5 `collect_response()` with the same live Brief and ProviderRequest. The existing bridge and `require_exact_token_count()` verify the original UUID, Case, Run, Brief, ProviderRequest, model/profile, both digests, HTTP status and 25,000 cap.
8. Prints the collected `ExactTokenCount` receipt metadata and final `COLLECTED` state.

The operator status command does not create a Run or a workflow database when none exists:

```bash
python -m src.ai_copilot.local_token_count_e2e --status
```

The Windows exchange defaults to `C:\SupplyChainCopilot\api_exchange`; the actual configured Container exchange is obtained from `P5_WINDOWS_RUNNER_EXCHANGE_PATH` or the existing default `/workspace/SupplyChain_Control_Tower_DataCo/tmp/windows_runner_exchange`. If either location differs, set the Container override before starting and use the Windows path shown in the handoff.

## State, Restart and Fail-Closed Behavior

- The P5 workflow SQLite remains `<exchange>/.p5_token_count_workflow.sqlite3`, separate from the paid Ledger and the Windows Runner state database.
- The request UUID is generated once by P5 preparation and persisted with Run/Brief/ProviderRequest/payload identities. Existing `prepare()` still serializes concurrent callers and rejects duplicate Case, unresolved state and untracked request files.
- The CLI preflight checks persisted state before issuing a new Run. On restart, an unresolved UUID blocks a new Run and package. `--status` displays that original UUID and state.
- Ctrl-C or EOF after preparation marks the original request `UNKNOWN`; the CLI never retries it. Missing response remains in the same workflow and the process continues waiting. Malformed or mismatched response follows the existing FAILED/UNKNOWN handling.
- The original harness-issued context is intentionally process-local. If the process is interrupted, this CLI cannot reconstruct the original `ValidatedBrief` from SQLite digests, so it cannot safely resume Collect in a new process. It stops with the original UUID for manual reconciliation. This is a deliberate fail-closed limitation, not an automatic recovery path.
- The Windows Runner retains its mandatory manual `EXECUTE` confirmation and its own host-local duplicate/UNKNOWN protections.

## Changed Files

- `src/ai_copilot/local_token_count_e2e.py` — trusted case construction, single-process operator CLI, response wait/collect, status output, interruption handling.
- `src/ai_copilot/p5_token_count_orchestrator.py` — persistent record listing and a pre-Run gate for unresolved, duplicate and orphan workflows.
- `tests/test_local_token_count_e2e.py` — Fake Runner command round-trip, response wait, status behavior, and interrupt/restart UUID preservation.
- `tests/test_p5_wp4_1_offline_dispatch.py` — corrected stale test-only token-evidence patch targets; no production gate changes.
- `tools/windows_api_runner/README.md` — single-command operation, manual Windows handoff and recovery notes.
- `tmp/LOCAL_REAL_E2E_READINESS_REPORT.md` — this report.

Pre-existing staged/unstaged/untracked work was present before implementation and was preserved. No unrelated files were intentionally edited.

## Tests and Results

Focused/complete P5 integration command:

```text
python -B -m unittest tests.test_local_token_count_e2e tests.test_p5_windows_token_count_orchestrator tests.test_p5_windows_runner_orchestrator_e2e tests.test_p5_windows_runner_exchange tests.test_windows_api_runner tests.test_p5_token_counting_gate tests.test_p5_paid_readiness_adapter tests.test_p5_paid_readiness_ledger tests.test_p5_wp4_1_offline_dispatch tests.test_p5_wp4_6_2_archive_lifecycle tests.test_p5_wp4_6_3_legacy_archive_compat tests.test_p5_evaluation_archive -v
```

Result: **76 tests passed, 0 failures, 0 errors**.

Repository curated synthetic integration regression:

```text
python -B -m tests.synthetic_only_suite integrated
```

Result: **202 tests passed, 0 failures, 0 errors, 0 skipped**. The suite's audit guard rejects network access and non-synthetic planning. Existing Streamlit bare-mode warnings were emitted; they did not fail tests.

CLI checks:

- `python -B -m src.ai_copilot.local_token_count_e2e --help` — passed.
- `python -B -m src.ai_copilot.local_token_count_e2e --status` — passed; reported no recorded requests and did not create the workflow database.
- New operator tests: **3 passed**, including Fake Runner handoff/collect, repeated response wait, and interrupt/restart lockout.
- Initial full P5 test run exposed a stale test patch referencing `evaluation_archive.NEW_COUNTS`, which no longer exists. The test was corrected to patch the active token-evidence gate and its archive-imported alias within the isolated fake workflow; the focused test passed and the full 76-test rerun passed. No production evidence validation was relaxed.

## Security and Authorization Review

- Real Input Token Count requests: **0**.
- Responses Generation requests: **0**.
- Windows Runner dispatches or `EXECUTE` inputs: **0**.
- Credential Manager access or credential reads: **0**.
- Production Ledger/Owner Approval/paid campaign operations: **0**.
- Real Provider lock: unchanged.
- Tests use SyntheticHarness, temporary directories/SQLite, Fake Credentials and Fake Transport. The operator CLI does not instantiate Credential Manager or a transport and cannot dispatch a request.

## Owner Start Procedure

1. Review this report and confirm the Container exchange path and Windows exchange path printed by the handoff.
2. From the repository root in the Container, start the single workflow command:

   ```bash
   python -m src.ai_copilot.local_token_count_e2e --case EV-01
   ```

3. Review the generated Case, Run, UUID, model, profile, full payload digest and projection digest in the Container output.
4. In Windows PowerShell, execute the exact directory setup and `docker cp` commands printed by the handoff. Run the displayed `py -3 -m tools.windows_api_runner.api_runner ...` command. The Runner will show request metadata and wait for the Owner's manual `EXECUTE` confirmation. Do not confirm if any identity/digest is unexpected.
5. Copy the matching response back using the displayed command. Return to the still-running Container process and press Enter to check/collect.
6. Accept completion only when the command reports HTTP 200, exact count at or below 25,000, matching identities/digests and `Evidence gate: PASS` with final state `COLLECTED`.

If a workflow is already unresolved, first run `--status`; do not rerun the prepare command. On timeout, process interruption, UNKNOWN, duplicate rejection or any mismatch, stop and reconcile the same UUID. Never generate a replacement request to get around the state gate.

## Limits and Final Acceptance

This work proves **Fake E2E readiness only**. Native Windows/PowerShell/Docker transfer acceptance is reused from the prior Owner-reported evidence and was not rerun here. A real Input Token Count result can only be established after the Owner starts the workflow and manually confirms the Runner. No historical count has been promoted as fresh evidence.

**Final status: READY FOR OWNER REAL E2E TEST.** This means the local workflow is callable and the Fake E2E/regression checks pass. It does not claim that a real request, Windows Runner dispatch, or token count has occurred.
