# WP3.6.2-A — External P5 Issuer implementation checkpoint

**Overall status: BLOCKED for formal issuer acceptance.** The isolated Host-owned Fake issuer and fail-closed Container key retirement are implemented and tested. Production-independent Claim/Intent authority, an unsigned-Proposal handshake, and Windows Native Fake acceptance remain incomplete. No live dispatch is enabled.

## Baseline and Owner Host evidence

Existing Container code signed both Proposal and Permit in `src/ai_copilot/windows_generation_dispatch.py`, loading the P5 private seed through `load_p5_issuer_signer()`. `src/ai_copilot/generation_issuer_setup.py` could provision that seed inside Container configuration. Paid Claim and Archive Intent source databases are both Container-side (`eight_call_campaign.py`, `evaluation_archive.py`). Windows `generation_host.py` verifies the P5 signature against a pinned public key and preserves Host Owner proof and one-use dispatch. These relationships were inspected before edits.

Owner's read-only Windows preflight: installed manifest 25 entries, zero internal hash mismatches; Count Worker Task `Ready`, enabled, last result `3221225786`; Auto-Run absent and deny by default; Runner SQLite present; issuer public pin absent; Container running and repository present; installed/source manifest mismatch. This is a **BLOCKED** deployment preflight. No Windows files or Task were changed here.

## Design and files

The architecture, threat model, protocol, Ledger/Archive evidence-source assessment, transport comparison and migration boundary are in [WP3_6_2_A_EXTERNAL_P5_ISSUER_ARCHITECTURE.md](WP3_6_2_A_EXTERNAL_P5_ISSUER_ARCHITECTURE.md). The chosen Fake mechanism is a Host-owned temporary SQLite Claim/Intent store. It rejects request-supplied status assertions, verifies signed Proposal and Host Owner proof, binds the existing Permit to the exact request, and atomically records UUID/nonce consumption. Its single-file exchange adapter processes one isolated `requests/<UUID>.json` and persists one `responses/<UUID>.json`; a persistence failure cannot trigger reissue. It is deliberately **not** a production evidence source or polling service.

Files created: `tools/windows_api_runner/external_issuer.py`, `tests/test_windows_external_issuer.py`, `tmp/WP3_6_2_A_WINDOWS_FAKE_HOST.py`, `tmp/WP3_6_2_A_WINDOWS_FAKE_ACCEPTANCE.ps1`, this report and the architecture document. Files modified: `src/ai_copilot/windows_generation_dispatch.py`, `src/ai_copilot/generation_issuer_setup.py`, `tools/windows_api_runner/deploy_generation.ps1`, `tools/windows_api_runner/source-manifest.json`, and the main WP3.6 checkpoint report. All other pre-existing staged, unstaged and untracked work is retained.

`load_p5_issuer_signer()` and `provision_issuer_key()` now reject Container-side formal signing and provisioning. Default Prepare/Finalize therefore fail before any formal signature. An explicit ephemeral signer argument remains for pre-existing isolated Fake fixtures; the Host's pinned formal issuer public key would reject a different Fake key. The Generation-only deployer stages the new module and does not change Count Worker resources. Manifest now has 26 matching source hashes and a matching Count deployer hash. The installed Windows version remains older; no deployment was attempted.

## Qualification and test evidence

| Check | Result |
|---|---|
| `python -B -m pytest -q -p no:cacheprovider tests/test_windows_external_issuer.py` | 11 passed, 8 subtests passed in 116.11 s; started before the final strict-JSON/nonce hardening and Container-key retirement edits. |
| `python -B -m unittest discover -s tmp -p WP3_6_2_A_WINDOWS_FAKE_HOST.py -v` | Final run after Fake evidence expiry change: 1 passed in 0.088 s, Container-side simulation of the Host-only file-exchange test, including wrong filename/UUID rejection. |
| `python -B -m pytest -q -p no:cacheprovider tests/test_windows_generation_permit.py tests/test_windows_generation_authorization.py tests/test_wp3_generation_deployment.py tests/test_windows_runner_deployment.py tests/test_wp36_host_preflight_script.py` | 19 passed, 10 subtests passed in 0.29 s. |
| `python -B -m unittest tests.test_windows_external_issuer.ExternalIssuerFakeTests tests.test_windows_external_issuer.LegacyFormalSignerDisabledTests -v` after final Fake evidence expiry and exchange checks | 9 passed in 89.684 s. |
| `python -B -m pytest -q -p no:cacheprovider tests/test_windows_generation_host.py tests/test_windows_generation_ledger.py` | 19 passed, 5 subtests passed in 245.85 s. Existing Fake Host/Ledger regression. |
| `python -B -m unittest tests.test_windows_external_issuer.ExternalIssuerFakeTests.test_response_persistence_failure_keeps_one_use_claim -v` | 1 passed in 11.207 s; issuance remained consumed after response persistence failed. |
| `python -B -m unittest tests.test_windows_external_issuer.ExternalIssuerFakeTests.test_issued_permit_is_accepted_by_existing_fake_generation_host -v` | 1 passed in 10.639 s; existing Host accepted the new Fake issuer Permit, dispatched through Fake Transport once, and rejected replay. Included in the final 9-test run. |
| Manifest SHA-256 verification | 26/26 source entries match; Count deployer hash matches. |

The focused issuer tests exercise missing/mismatched Claim and Intent, tampered protocol/Owner proof/response, duplicate concurrency, durable replay across restart, and the disabled Container formal signer/provisioner. The Host-only Fake test exercises missing evidence, valid issuance, replay, restart, wrong filename/UUID and wrong public pin. A focused integration test confirms the existing Generation Host accepts the new Fake issuer Permit without relaxing its one-use gate. No test uses a formal key, real credential, real API transport or production data. Native PowerShell 5.1 parsing/execution and installed Host issuer behavior are **NOT RUN**.

## Blocking gaps and risk

1. **Critical — independent production evidence authority:** Current paid Claim and Archive Intent are in Container-owned SQLite. A copy delivered by Container is not an independent attestation. The Fake Host store proves verifier behavior but cannot be populated from production data without a reviewed trusted authority and transaction design. A Host-held attestor or Host-owned authoritative commitment is needed; this changes paid state authority and requires Owner architecture review and later separately approved migration.
2. **Critical — formal signing handshake:** The existing Host Owner gate requires a P5-signed Proposal before Owner authorization; the existing Container Prepare signs the Proposal before the Host sees it. The Fake External Issuer currently consumes a signed Proposal. With formal Container signing disabled, no complete formal Prepare → Owner proof → external Permit path exists. It must be redesigned to let the External Issuer validate and sign an unsigned Proposal from independently verified evidence, then return it for Host Owner review. This change is not hidden behind a fallback.
3. **High — Windows deployment and trust pin:** The Owner's source/installed mismatch and absent issuer public pin block Native Fake acceptance. `tmp/WP3_6_2_A_WINDOWS_FAKE_ACCEPTANCE.ps1` first compares manifests and reports BLOCKED without installing or changing the Runner. A later reviewed Generation-only deployment and Fake pin setup require separate Owner action; formal key provisioning is not authorized here.
4. **High — interrupted issuance:** one-use record is durable, but a crash after commit before response delivery makes issuance ambiguous. No automatic retry or second signature is permitted. Human reconciliation is required. No distributed exactly-once guarantee is claimed.

## Native Fake handoff and operational boundary

The prepared PowerShell script is a read-only installed-version preflight followed, **only if source and installed manifests match**, by an isolated Host-only Fake test. It retains stdout/stderr in a unique Windows temporary evidence directory. It does not deploy, inspect Credential Manager, run a real provider, alter Count Task or touch Runner SQLite. It prints PASS, FAIL or BLOCKED. Given the reported mismatch, the expected current result is BLOCKED; do not run it as a workaround for deployment review. The script and Fake test were not executed on Windows.

Next Owner decision: choose an independently authoritative paid Claim/Intent source and authorize the corresponding paid-state architecture/migration design. Separately review the Generation-only source upgrade and Host Fake public-pin/test environment before Native Fake acceptance. Do not supply a private key or credential in chat. No formal key creation, EV-01 close-out, Auto-Run, real API, Ledger/Archive production write, Count Worker change, commit or push occurred.

Final local validation: `git diff --check` passed; Python AST parsing passed for five affected modules/tests; direct trailing-whitespace review passed for eight new/affected untracked files; all 26 manifest hashes and the Count deployment-script hash matched. The worktree remains heavily modified and untracked from prior work; no unrelated file was discarded. PowerShell 5.1 execution was unavailable in the Container. The Native Fake script and Host Fake fixture remain prepared only, with Windows result **NOT RUN**.

**WP3.6 status remains BLOCKED**, and WP3.7 remains unauthorized.
