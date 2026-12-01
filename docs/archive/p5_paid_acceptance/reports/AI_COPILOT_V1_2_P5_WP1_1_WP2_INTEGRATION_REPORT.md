# WP1.1 + WP2 — Windows Host Acceptance and P5 Integration

## Executive status

**PASS WITH LIMITATIONS.** Docker-side code, the Windows host-runner package flow, P5 count-evidence binding, and focused offline integration tests are implemented. Windows Host acceptance and the optional real Input Token Count acceptance remain incomplete because this execution environment has no Windows Credential Manager or configured Docker exchange mount. No credentials were inspected or used. The one allowed live count was not sent.

Responses Generation remains disabled and locked. This report does not authorize EV-01 Generation or any paid acceptance execution.

## Files changed

- `tools/windows_api_runner/api_runner.py`
- `tools/windows_api_runner/store_credential.py`
- `tools/windows_api_runner/verify_credential.py`
- `tools/windows_api_runner/request-package.schema.json`
- `tools/windows_api_runner/response-package.schema.json`
- `tools/windows_api_runner/README.md`
- `src/ai_copilot/windows_runner_exchange.py`
- `src/ai_copilot/token_count_evidence.py`
- `src/ai_copilot/eight_call_campaign.py`
- `src/ai_copilot/evaluation_archive.py`
- `src/ai_copilot/provider.py`
- `tests/test_windows_api_runner.py`
- `tests/test_p5_windows_runner_exchange.py`
- `tests/test_p5_wp4_6_2_archive_lifecycle.py`
- `docs/ai_copilot/AI_COPILOT_V1_2_P5_WP1_1_WINDOWS_HOST_ACCEPTANCE_REPORT.md`
- `docs/ai_copilot/AI_COPILOT_V1_2_P5_WP2_RUNNER_INTEGRATION_REPORT.md`
- `docs/ai_copilot/AI_COPILOT_V1_2_P5_WP1_1_WP2_INTEGRATION_REPORT.md`

No Docker startup/configuration, P1 schema, P2 provider-neutral DTO, business logic, production Ledger schema, or production Archive schema was changed.

## WP1.1 Windows Host Acceptance

- Added a hidden-prompt Credential Manager provisioner using fixed target `SupplyChainCopilot/OpenAI`; secret is not accepted on command line or environment and success output contains only the target name.
- Added a boolean verification command that prints only `PRESENT` or `MISSING`.
- Runner remains fixed to Input Token Count and `gpt-6-luna`, with strict package/digest validation, explicit manual confirmation, duplicate rejection, bounded response handling, no redirects/proxies/retries, and sanitized response/error handling.
- Windows setup, verification, and host execution commands are documented in `tools/windows_api_runner/README.md` and the WP1.1 report.
- Repository inspection found no Docker/Compose/Dev Container mount configuration. Manual two-directory bind mount instructions were added; no Docker startup configuration or user identity was changed.
- Native Windows credential, ACL and Docker mount verification: **NOT RUN**. This Linux execution environment cannot perform them.
- Real Input Token Count acceptance: **NOT RUN**. Request count for this task: **0**. Blockers are the missing Windows host/mount confirmation and owner-managed rotation/provisioning of a new key. The key status was not checked.

## WP2 P5 Integration

- Added `WindowsHostTokenCountExchange` to prepare and reload one exact P5 count package and collect its matching host response. Full payload and count projection use the same byte serialization as the current P5 wire builder.
- Response reconciliation checks internal Runner request UUID, OpenAI Request ID, Case ID, Run ID, manifest, Brief, ProviderRequest, both payload digests, model, HTTP result and the 25,000 input-token cap.
- Validated Runner evidence is created as `ExactTokenCount` with response-package digest and current Run bindings. The exact evidence is rechecked at paid reservation, attempt start, preflight, atomic claim and Archive linkage. Recollection is required after a process restart; no evidence is accepted by setting a caller-supplied marker alone.
- Existing append-only Archive Intent/Result flow, Ledger claims, Owner verifier, budget gates, Fake Provider, and P1 validation are retained. No Ledger schema migration or production state mutation occurred.
- Offline P5 lifecycle uses a temporary Ledger/Archive and synthetic approval. No formal Owner Approval was consumed.
- The host Runner has no Responses Generation operation. Accordingly, the live P5 Generation route remains locked; no generation request or provider operation was added or called.

## Test results

Final focused P5 integration command covered the Windows Runner, P5 exchange bridge, token evidence gate, paid readiness adapter/Ledger, WP4.6.2 Archive lifecycle, evaluation Archive, WP4.6.3 Legacy compatibility, Provider, response contract, and campaign safety tests:

- **79/79 passed** (`Ran 79 tests in 464.142s`).
- After adding a final exact-secret echo guard before dispatch, the Runner security suite was rerun: **11/11 passed**.
- After binding count preparation to the pinned case corpus and fresh Run fixture, the affected exchange and archive/ledger lifecycle suites were rerun: **11/11 passed** (5 bridge + 6 lifecycle tests).
- A prior run exposed an incorrect exception import in the new bridge; it was corrected, then the affected bridge and Archive/Ledger lifecycle tests passed **11/11** before the final suite.
- The first corpus-binding test run used the wrong corpus metadata field; the implementation now checks `dataset_version` and the final affected suites pass as listed above.
- Python compilation passed for all modified Python modules and tests.
- Both JSON schemas parsed successfully; `git diff --check` passed.

All count responses in these integration tests were synthetic package fixtures; all Generation-side transports were Fake Transport. No test performed a network request.

## Execution and credential accounting

- Real Input Token Count API requests: **0** (allowance was up to one).
- Responses Generation API requests: **0**.
- Real Provider dispatches: **0**; `REAL_PROVIDER_DISPATCH_LOCKED` remains enabled.
- API Key reads, prints, copies, or uses during this task: **0**.
- Production Ledger/Archive changes or production Owner Approval consumption: **0**.
- USER_DATA: **not used**.

The earlier WP4.7 report documents an accidental exposure of the prior key during inspection. This task did not inspect its current status. The owner must revoke/rotate that credential before using the documented hidden-prompt setup utility.

## Remaining blockers and WP3 prerequisites

1. On a Windows host, revoke/rotate the exposed prior credential, provision its replacement through the hidden prompt, and run the boolean Credential Manager check.
2. Configure and verify the deployment-owned, narrowly scoped request/write and response/read-only bind mounts. Keep the Runner state database host-only.
3. If the owner chooses to use the live count allowance, execute one specific prepared package with visible manual confirmation. Record its HTTP status, OpenAI request ID, returned model when supplied, count and digests. A timeout remains UNKNOWN and must not be resent.
4. For any later Generation stage, a separately authorized host operation and an explicitly approved P5 dispatch integration are still needed. The current Runner does not support Generation, and its lock must remain in place until that future review.
5. Ensure the real deployment has explicitly provisioned Ledger, Owner Verifier, Archive, and paid authorization. The current task made no production configuration changes.

## Repository protection and safety

All pre-existing staged, unstaged and untracked work was preserved. Changes are limited to the Runner, count-evidence integration hooks, the focused P5 lifecycle test, and the three task reports. No `git add`, commit, push, deployment, destructive Git operation, production database operation, or Docker startup change occurred.
