# WP3 Windows Host Generation Dispatch — local implementation

**Status:** WP3.2–WP3.4 implemented and Fake-tested locally. Windows deployment, native acceptance, credential/key provisioning, real model compatibility and real API Generation remain unverified and require separate Owner authorization. No WP4 coordinator was built.

## Scope and architecture

The existing count-only `api_runner.py`, `worker.py`, count package schemas and Auto-Run policy remain unchanged. The Generation path is a separate manual Host CLI with a fixed `POST https://api.openai.com/v1/responses` destination. The full P5 Generation payload is built from the live `ValidatedBrief` and `ProviderRequest` using the existing `OpenAIResponsesAdapter.call_arguments()`. The official [Responses create contract](https://developers.openai.com/api/reference/resources/responses/methods/create) lists the request fields used by that builder, including `background`, `max_output_tokens`, `store`, structured `text`, `reasoning`, tools and `truncation`. The local strict profile requires `store=false`, `background=false`, `stream=false`, no tools and the existing P1 schema. **The `gpt-6-luna` alias and profile have not been verified by a real Generation call.**

1. **Container prepare:** `prepare_generation_proposal()` requires the approved versioned namespace, resolved legacy gate, live trusted Case/Run/Brief/ProviderRequest, exact Token Evidence, paid authorization, a reserved IN_PROGRESS attempt and budget. It appends a Generation Intent before writing a signed Proposal with one UUID and exact full/count projection digests. The P5 issuer signing key is outside the repository; no key was provisioned in this task.
2. **Host Owner proof:** `HostGenerationExecutor.authorize()` verifies the Proposal against a pinned P5 issuer public key, displays the exact request, authenticates one hidden Owner password from a dedicated Host-only verifier, and signs a short-lived nonce-bearing Owner Authorization with a **different Host-held private key**. It does not read the OpenAI credential or call HTTP. There is no second `EXECUTE` or `YES` prompt.
3. **Container claim:** `finalize_generation_dispatch()` verifies the Host proof against a pinned Host public key and the unchanged live context. `claim_paid_dispatch_host_authorized()` rechecks paid authorization, Approval binding, token cap/evidence, budget, Archive Intent and IN_PROGRESS reservation inside the existing atomic claim path. A unique Host nonce and the one-use dispatch claim commit in one SQLite transaction. The original password-based `claim_paid_dispatch()` remains available and uses the same claim checks. The final P5-signed Permit binds the Proposal and Host proof hashes.
4. **Host dispatch:** `HostGenerationExecutor.dispatch()` verifies all three signatures/identities, fixed operation/model/profile, limits and digest equality. It durably burns the Permit in Host-local SQLite before reading the OpenAI credential. It then permits one fixed-endpoint transport call and writes a Host-signed response package with the raw response bytes/digest, HTTP status, provider request ID, returned model, usage, timestamp and latency. Charge remains null. The Host state rejects replay across restart; revocation is supported before claim.
5. **Container collect:** `collect_generation_response()` verifies the signed response, UUID, namespace, Case/Run, model, full payload, count digests/evidence and the original trusted Brief/ProviderRequest. It uses existing P1 `classify_response()` and Evidence Validation, appends the existing Archive Result, then records the observed Ledger result. Missing/ambiguous charge leaves Ledger UNKNOWN/HELD; there is no invented charge or automatic next-case progression. Missing/mismatched response and Archive failure hold the claimed attempt without redispatch.

The two SQLite systems and Archive are separate transactions. The implementation makes no external exactly-once claim. A crash after the Host claim but before response persistence remains non-retryable; `recover_unfinished()` marks unfinished Host claims UNKNOWN on CLI restart. A signed Permit attests the P5 claim after Container validation; the Host cannot independently replay Container SQLite transactions.

| Work package | Local status | Native/real status |
|---|---|---|
| WP3.2 Host proof, Ledger entrypoint, issuer Permit | Implemented; isolated Fake tests passed | Trust anchors and production paid state not provisioned |
| WP3.3 separate Windows Generation CLI/transport | Implemented; Fake Credentials/Transport tests passed | Not deployed or tested on Windows |
| WP3.4 Proposal → proof → permit → Fake response → Collect | Implemented; same-UUID P1/Archive/UNKNOWN tests passed | Real API and model compatibility unverified |

## Files changed in this WP

- `src/ai_copilot/eight_call_campaign.py`: narrowly scoped Host-authorized paid claim, unique nonce table for newly provisioned isolated paid drafts, shared atomic claim checks and read-only candidate preflight. Historical paid databases without the new nonce table fail closed; no production migration was run.
- `src/ai_copilot/windows_generation_dispatch.py` (new): signed Proposal, final Permit, response collection and archive/ledger hold behavior.
- `src/ai_copilot/generation_issuer_setup.py` (new): explicit future P5 issuer key setup utility; never executed.
- `tools/windows_api_runner/generation_owner.py`, `generation_authorization.py`, `generation_permit.py`, `generation_host.py`, `generation_key_setup.py` (new): Host Owner verifier, Host-signed proof, separate issuer permit, manual Generation CLI, one-use Host state, fixed transport and future Host key setup. Windows Credential Manager methods were not invoked.
- `tools/windows_api_runner/requirements-generation.txt` (new): approved pinned `cryptography==46.0.7` dependency. It was present locally; no Host installation was performed.
- `tools/windows_api_runner/README.md`, `source-manifest.json`: Generation handoff and complete deployable file inventory; deployment script itself was not run or changed.
- `tests/test_windows_generation_owner.py`, `test_windows_generation_authorization.py`, `test_windows_generation_permit.py`, `test_windows_generation_ledger.py`, `test_windows_generation_host.py`: isolated Fake/temporary SQLite tests.

Other pre-existing worktree changes were preserved. No source files in P1/P2 contracts, deterministic planning or the count-only Runner were changed. No existing production Ledger was migrated or written. New `host_owner_claims` is present only when a **new** paid draft is provisioned; a legacy paid Ledger requires separately reviewed handling and cannot use this new entrypoint as-is.

## Focused test evidence

All tests used synthetic Runs, Fake Credentials/Transport, ephemeral signing keys and temporary SQLite/Archive/exchange directories. No real Windows credential method, OpenAI transport or paid production database was invoked.

| Stage | Command | Result |
|---|---|---|
| WP3.1 Owner gate | `python -B -m unittest -q tests.test_windows_generation_owner` | 4 passed, 0 failed |
| WP3.2 proof/permit/Ledger | `python -B -m unittest -q tests.test_windows_generation_ledger tests.test_windows_generation_authorization tests.test_windows_generation_permit tests.test_windows_generation_owner` | 16 passed, 0 failed (before final recovery test) |
| WP3.2 original Ledger compatibility | `python -B -m unittest -q tests.test_ai_copilot_eight_call_campaign` | 15 passed, 0 failed |
| WP3.3–WP3.4 Fake Host, P1 and Archive | `python -B -m unittest -q tests.test_windows_generation_host tests.test_windows_generation_permit` | 11 passed, 0 failed (before additional failure tests) |
| Existing count and paid integration | `python -B -m unittest -q tests.test_windows_api_runner tests.test_windows_api_runner_worker tests.test_input_token_count_payload tests.test_p5_paid_readiness_adapter tests.test_p5_wp4_6_2_archive_lifecycle` | 42 passed, 0 failed |
| Deployment manifest | `python -B -m unittest -q tests.test_windows_runner_deployment` | 6 passed, 0 failed |
| Final Owner/Host Fake tests | `python -B -m unittest -q tests.test_windows_generation_owner tests.test_windows_generation_host` | 13 passed, 0 failed |
| Final real-shaped usage detail | `python -B -m unittest -q tests.test_windows_generation_host.HostGenerationTests.test_fake_response_collects_with_ledger_held_for_charge` | 1 passed, 0 failed |
| Final response-write failure | `python -B -m unittest -q tests.test_windows_generation_host.HostGenerationTests.test_host_response_write_failure_is_unknown_and_not_retried` | 1 passed, 0 failed |
| Final Host claim boundary | `python -B -m unittest -q tests.test_windows_generation_ledger.HostClaimTests.test_missing_invalid_or_cross_request_proof_never_claims tests.test_windows_generation_ledger.HostClaimTests.test_trusted_proposal_to_final_permit_uses_same_identity` | 2 passed, 0 failed |

The Fake chain exercised one UUID from trusted Proposal through Host proof, final Ledger claim, Host response, Container Collect, P1 validation and Archive Result. Negative checks covered wrong password, changed signed payload, wrong/cross-case Host proof, duplicate/restart, uncertain transport, missing response, missing credential, signed-response tampering, Archive failure, response-write failure and absent charge. The last targeted P1 test also used a Responses-shaped `usage` object with nested token details; the Host preserved the full raw response and passed only the checked three-token accounting projection to existing interfaces.

## Security and failure handling

- Owner password and Host private signing key are never inputs to the Container package; the OpenAI API key is read only inside the Host dispatch method after all signed checks and the durable one-use claim. Test credentials were synthetic in-memory values only.
- Host Owner proof has a unique nonce, 300-second maximum lifetime and exact request scope. The Container pins only the Host public key; the Host pins only the **different** P5 issuer public key. Host nonce consumption and Ledger claim are atomic. A missing, expired, mismatched or reused proof cannot claim.
- A lost proposal/proof/permit, failed Archive Intent, already claimed Ledger attempt, Host UNKNOWN, missing response or failed Result Archive never creates a replacement UUID or automatic retry. The original UUID and append-only Intent remain for reconciliation.
- Host response packages are signed by the Host signing key and retain raw response bytes as base64 plus SHA-256. Response usage is not proof of billed charge. No authoritative charge source was available in Fake tests, so the paid case remained UNKNOWN/HELD as required.
- The original real EV-01 UNKNOWN workflow and all historical Request/Response/evidence were untouched; the new namespace still checks the legacy global gate. `REAL_PROVIDER_DISPATCH_LOCKED` remains `True`.

## Deployment boundary and remaining limitations

No Windows deployment or native Python 3.15 acceptance occurred. Before any real operation, the Owner must separately authorize and review: installation of the approved dependency on Windows, provisioning the dedicated Host Owner verifier and Host signing key in Windows Credential Manager, provisioning the P5 issuer key outside the Container repository, secure exchange of **public** keys into pinned Host/Container trust-anchor paths, strict file ACLs, native CLI/state/restart tests, a fresh trusted count on the live Run, paid Approval/Archive/Ledger preparation, and an explicit real Generation authorization. Private keys, passwords and API credentials must never be copied through Docker or the exchange. The Host public key is destined for `/root/.config/supplychain_copilot/generation_owner_public.bin`; the P5 issuer public key for `%LOCALAPPDATA%\SupplyChainCopilot\p5_issuer_public.bin`. No such key or credential was created or read here.

The Windows Host package now has 24 manifest entries, including the new Generation modules and pinned dependency manifest. This is source readiness, not deployment proof. The current WP3 CLI is a manual two-stage handoff; automated sequential eight-case coordination and billing reconciliation are WP4 and remain out of scope. The $0.02 signed cost limit is a local authorization ceiling, **not** a provider-side hard spend control. Model alias/profile compatibility remains unverified without a separate real request.

**Safety confirmation:** Real API requests 0; Responses Generation 0; Windows Credential Manager accesses 0; Windows deployments 0; production Ledger/Archive operations 0; EV-01 close-outs 0; Auto-Run changes 0; WP4 operations 0.
