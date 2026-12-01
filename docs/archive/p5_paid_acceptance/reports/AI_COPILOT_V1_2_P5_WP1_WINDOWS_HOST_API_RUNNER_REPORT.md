# WP1 — Windows Host-side API Runner Foundation Report

## Status

**IMPLEMENTED WITH LIMITATIONS.** The offline host-runner foundation and focused tests are implemented. WP1 acceptance is not complete: Windows Credential Manager behavior has not been exercised on a Windows host, the exchange mount is not configured because this repository has no Docker Compose/host mount configuration, and no manually confirmed live Input Token Count request was made. There was no live API authorization for this implementation task, and no key was inspected or used.

## Architecture

- Added a standard-library Python runner under `tools/windows_api_runner/`.
- It accepts only strict `input_token_count` packages for `gpt-6-luna`, verifies canonical payload SHA-256, and sends the payload to the single fixed `/v1/responses/input_tokens` endpoint.
- The Windows Credential Manager adapter reads the Generic Credential target `SupplyChainCopilot/OpenAI` only after explicit console confirmation. No API key environment variable, command-line argument, Docker interface, or credential proxy is used.
- Request and response packages use the dedicated exchange directory. Execution state is kept separately in `%LOCALAPPDATA%\SupplyChainCopilot\runner_state.sqlite3`, outside the Docker mount.
- State uses a unique request ID and unique case/run/operation/payload digest binding. Duplicate requests are rejected; transport ambiguity and post-dispatch response persistence failure become `UNKNOWN` and cannot be automatically resubmitted.
- Redirects and environment proxies are disabled. The runner does not implement Responses Generation, arbitrary URLs, arbitrary commands, or background execution.

## Files changed / created

- `tools/windows_api_runner/__init__.py`
- `tools/windows_api_runner/api_runner.py`
- `tools/windows_api_runner/store_credential.py`
- `tools/windows_api_runner/request-package.schema.json`
- `tools/windows_api_runner/response-package.schema.json`
- `tools/windows_api_runner/README.md`
- `tests/test_windows_api_runner.py`
- `docs/ai_copilot/AI_COPILOT_V1_2_P5_WP1_WINDOWS_HOST_API_RUNNER_REPORT.md`

No existing P5 source, P1 validation, Ledger, Archive, business logic, or Docker configuration was modified.

## Security and state controls

- Strict package fields reject unexpected top-level values, unsupported operations/models, invalid timestamp/UUID, invalid digest, oversize content, credential fields, and key-shaped payload content.
- The operator sees case ID, request ID, operation, model, payload digest, and destination before typing `EXECUTE`.
- Credential retrieval occurs after this confirmation. The Authorization header is created only in the fixed transport call and is never written to output or package files.
- Response text and object fields are sanitized against the in-memory credential and common key/bearer patterns. Exceptions are reduced to safe messages.
- State is committed before transport. A process crash leaves the request in `IN_PROGRESS`; subsequent use of the same case/run/payload tuple is rejected. No exactly-once claim is made.
- HTTP errors are recorded as `FAILED_AFTER_DISPATCH`; ambiguous transport and response persistence failures are `UNKNOWN`.
- No automatic retry or background execution is implemented.

## Request / Response package and setup

The package schemas, synthetic request example, hidden-prompt Credential Manager provisioning, exchange directory instructions, invocation command, and recovery guidance are documented in `tools/windows_api_runner/README.md`.

The suggested host exchange path is `C:\SupplyChainCopilot\api_exchange`. No Docker/Compose configuration was found, so host/container bind mounts and the actual container paths remain deployment setup. The container should have write access only to requests and read access to responses; it must not mount the host state database.

## Focused verification

Command: `python -m unittest tests.test_windows_api_runner -v`

Result: **9/9 PASS**. Covered valid package/digest, unsupported operation/model and extra fields, key-shaped content rejection, manual confirmation before credential retrieval, fake credential plus fake transport success and sanitized response, duplicate request/package binding rejection, UNKNOWN transport behavior, and response persistence failure fail-closed behavior.

Also passed `python -m py_compile tools/windows_api_runner/api_runner.py tests/test_windows_api_runner.py` and `git diff --check`.

All transport tests used a Fake Transport. No Windows Credential Manager call, API request, network request, P5 dispatch, Owner Approval consumption, Ledger or Archive mutation occurred.

## Known limitations and remaining acceptance steps

1. **Windows-only validation pending:** this Linux workspace cannot execute the native `CredReadW` integration or validate Credential Manager account behavior. The owner must provision a newly rotated credential in Windows Credential Manager and perform a local availability check without printing it.
2. **Prior credential incident:** the preceding WP4.7 inspection reported accidental exposure of the prior credential value. The owner must revoke/rotate it. This runner implementation did not inspect, load, or reuse that credential.
3. **Docker exchange setup pending:** no repository Docker/Compose mount was present. The host path and container mounts need environment-specific setup and ACL verification; no user/permission restructuring was made.
4. **No live Input Token Count execution:** acceptance criterion 3 requires a manually confirmed successful count. It was intentionally not attempted; separate explicit authorization and the rotated credential are required.
5. **P5 integration out of scope:** no P5 Token Evidence, Ledger/Owner Approval, Archive Intent/Result, Provider, or Generation integration is implemented. Responses Generation remains unsupported.

## WP2 integration prerequisites

- Owner rotates and provisions the credential in Windows Credential Manager under the documented target.
- Owner confirms the host exchange path and narrowly scoped Docker request/response mounts; keep the state DB host-only.
- A separately reviewed WP2 adapter must bind package identity to the P5 Run, Brief, payload digest, projection digest, and Token Evidence, then reconcile Runner results with existing authorization and Archive/Ledger controls. WP1 alone cannot authorize those actions.
- Any live token-count test requires separate explicit authorization. No Generation operation may be added without separate scope and authorization.

## Safety confirmation

No API key was read, printed, or used during WP1. No API/network request, Responses Generation, Docker configuration change, P5 source change, Ledger/Archive operation, Owner Approval consumption, commit, push, or deployment occurred. All pre-existing Git changes were preserved.
