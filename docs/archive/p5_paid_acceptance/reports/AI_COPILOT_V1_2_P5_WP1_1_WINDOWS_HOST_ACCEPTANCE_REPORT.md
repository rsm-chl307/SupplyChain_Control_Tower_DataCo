# WP1.1 — Windows Host Acceptance Preparation Report

## Status: BLOCKED — Host execution pending

The Windows-only acceptance procedure and executable boolean check are prepared. This workspace is Linux/Docker and cannot validate native Windows Credential Manager, Windows filesystem ACLs, Docker Desktop bind mounts, or the manual host execution. No Windows test or real API request is claimed as passed.

## Implemented checks

- `tools/windows_api_runner/verify_credential.py` retrieves only the fixed Windows Credential Manager Generic Credential and prints exactly `PRESENT` or `MISSING`; it never prints the value or Authorization Header.
- `tools/windows_api_runner/store_credential.py` accepts a new credential through hidden interactive input, writes a UTF-8 Generic Credential to the fixed target, and prints only the target name. It does not accept secrets in arguments or environment variables.
- Runner package validation checks strict fields, operation/model allowlist, payload SHA-256, optional P5 provenance hashes, size, duplicate JSON fields, and credential-like content.
- The P5 exchange adapter checks both payload digests and binds request/response package metadata to Case, Run, manifest, Brief, model and ProviderRequest identity.
- Runner execution tests verify confirmation before credential access, duplicate rejection, response sanitization, and UNKNOWN handling. These use injected fake credentials and fake transport; they are not Windows Host acceptance.

## Windows Host commands

Run from the repository root in a Windows PowerShell session. First revoke/rotate the previously exposed key through the OpenAI account owner process; do not reuse or inspect the prior value.

```powershell
py -3 -m tools.windows_api_runner.store_credential
py -3 -m tools.windows_api_runner.verify_credential
py -3 -m unittest tests.test_windows_api_runner tests.test_p5_windows_runner_exchange -v
```

The first command uses hidden input and must be run only after rotation. The second command should print only `PRESENT` or `MISSING`. The third runs local Fake Transport/package tests and must not be described as a real API test.

To manually execute an authorized count package after P5 prepares it in the exchange:

```powershell
py -3 -m tools.windows_api_runner.api_runner `
  C:\SupplyChainCopilot\api_exchange\requests\<request_id>.json `
  --exchange C:\SupplyChainCopilot\api_exchange
```

Review the displayed Case ID, Request ID, operation, model, digest and endpoint, then type `EXECUTE` only if they match the intended count request. This task's one-count allowance was not used from this Linux workspace. Any timeout or uncertain result is UNKNOWN and must not be re-run.

## Docker exchange inspection

No Compose, Dockerfile-based application configuration, or Dev Container mount definition was found at the repository's top three directory levels. No Docker startup configuration was changed. Create the host directories using the README instructions, then configure the deployment-owned bind mounts separately:

- `C:\SupplyChainCopilot\api_exchange\requests` mounted read/write at the container exchange `requests` path.
- `C:\SupplyChainCopilot\api_exchange\responses` mounted read-only in the container at the matching `responses` path.
- `%LOCALAPPDATA%\SupplyChainCopilot\runner_state.sqlite3` must not be mounted into Docker.

The container should write request files using a temporary filename followed by rename; the host runner writes response files. Verify Docker Desktop can access both host paths without changing container user identity or startup behavior. This manual bind-mount check remains pending.

## Result

- Native Windows Credential Manager check: **NOT RUN — Windows host unavailable**.
- Windows filesystem and Docker mount checks: **NOT RUN — deployment mount absent**.
- Real Input Token Count requests: **0** (maximum authorized here: one).
- Responses Generation requests: **0**.
- API key inspection or use: **none**.
- Host-side blocker: rotate the previously exposed key, provision the replacement in Windows Credential Manager, and run the commands above. No real request should be attempted until Windows credential presence and the mount are confirmed.
