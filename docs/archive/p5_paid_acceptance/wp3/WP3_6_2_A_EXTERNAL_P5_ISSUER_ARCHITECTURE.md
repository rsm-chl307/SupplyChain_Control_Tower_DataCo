# WP3.6.2-A — External P5 Issuer architecture and qualification contract

## Trust boundary and decision

The Container owns the live Run/Brief/ProviderRequest and current paid Ledger and Archive SQLite databases. The Windows Host owns the API credential and Host Owner signing key. The proposed external issuer must own a **separate** P5 issuer private key and must check paid Claim and Archive Intent against an authority the Container cannot forge. A JSON status, Boolean, or copied Container SQLite row is not that authority.

The present implementation provides a **Fake-only Host-owned evidence store** (`tools/windows_api_runner/external_issuer.py`). It has no production evidence registration route, formal key loader, or production service endpoint. The formal Container key loader and provisioning CLI fail closed. This is a qualification seam, not an approved live-dispatch protocol.

```text
Container trusted context -> paid preflight / Archive Intent / Ledger Claim
       |          [production authenticity gap: both stores are Container-owned]
       v
Versioned issuer request -- docker cp or Host-managed exchange --> External Issuer
       |                                                    |
       |                                         independent Claim + Intent source
       |                                         separate P5 issuer private key
       v                                                    v
Container verifies pinned issuer public key <-- signed Permit + request binding
       |
       v
Windows Generation Host checks pinned Permit, Owner proof, one-use Host state
```

## Current Fake request and response contract

`p5-external-issuer-request-1` is strict canonical UTF-8 JSON (`sort_keys=True`, compact separators as `canonical_json_bytes`), at most 1,100,000 bytes. It contains exactly `version`, `request_id` (canonical UUID), `nonce` (48 lowercase hex characters), `issued_at`, `expires_at` (Unix seconds, at most five minutes), `proposal` (existing issuer-signed P5 proposal envelope), and `host_authorization` (existing Host-signed Owner proof). The issuer independently verifies both signatures, their common scope, and the current time. It checks Host-owned Fake Claim and Intent rows in one immediate SQLite transaction, then records one use of request UUID and nonce. SHA-256 identifies canonical bytes; Ed25519 signs existing Proposal and Permit bodies. Issuer and Host public keys must differ.

`p5-external-issuer-response-1` contains exactly `version`, `request_id`, `request_sha256`, `issuer_key_id` (SHA-256 of raw Ed25519 public key), and the existing signed Permit envelope. The verifier checks canonical encoding, exact request hash, UUID, pinned public key ID, Proposal hash, Owner proof hash, Permit signature and expiry. The existing Permit limits remain `gpt-6-luna`, 25,000 input tokens and 20,000 micro-USD per request. The issuer does not issue a second Permit for the same request or nonce, including after restart. Duplicate submission is a deterministic rejection, not an automatic retry.

The Fake Python boundary raises sanitized `RunnerError` for invalid request, signature, evidence, replay and persistence ambiguity. It does not yet define a signed wire error envelope, service timeout, production idempotent-response lookup, or formal protocol-version negotiation. Those are required before a production issuer service can be claimed; unknown versions are rejected now.

The Fake API is an in-process issuer callable with a single-file exchange adapter (`process_fake_exchange_once`): it reads `requests/<UUID>.json` and writes `responses/<UUID>.json` once in an isolated Host test directory. It has no production polling service, network listener or formal key loader. There is therefore no implemented production timeout or transport authentication claim. An interrupted issue after the one-use transaction and before response persistence remains ambiguous and must be held for human reconciliation; reissue is denied. Neither this design nor the separate Host/Container databases provides distributed exactly-once execution.

## Independent Ledger Claim and Archive Intent

The current paid Claim is produced by `src/ai_copilot/eight_call_campaign.py` and the Archive Intent by `src/ai_copilot/evaluation_archive.py`; both authoritative files are Container-side. The Fake Host store registers synthetic Claim and Intent separately from the issuer request and verifies request UUID, signed Proposal digest, Claim attempt ID, Intent digest, required states (`CLAIMED`, `GENERATION_INTENT`) and each evidence validity window. The one-use row is committed atomically with those checks. This proves Fake verifier behavior only. A compromised Container could fabricate both source rows and their copied bytes; a Host `docker cp` of these files would not establish authenticity or durable state ownership.

Production requires a separately reviewed authoritative source. Two viable directions are (a) move paid Claim and Intent commitment to a Host-controlled store with authenticated, transactional P5 inputs, or (b) use an independent trusted Claim/Intent attestor whose signing key and state are inaccessible to the Container. A signature generated with a Container-held key would recreate the same trust problem. A Host-side service querying Container SQLite, or a Host-managed filesystem inbox without independently authenticated evidence, cannot close this gap. **Recommended direction:** a Host-controlled paid commitment store, with the Container Ledger/Archive retaining its existing append-only records as auditable mirrors. That store would have to re-evaluate signed Owner approval, exact counted payload, budget/cost limits, Case/Run/UUID and Archive intent eligibility before issuing a one-use commitment. Its migration and consistency/recovery rules need separate design approval; merely copying old rows is insufficient. The final choice changes paid state authority and needs explicit architecture/production migration review. No production bridge is enabled meanwhile.

## Transport and threat model

For Fake qualification, an isolated Host-managed directory and `docker cp` match the existing deployment model and avoid an exposed listener. Before production use, the exchange needs fixed ACLs, write-once UUID paths, size limits, atomic publish, exact byte hashing, deadline handling, symlink/reparse rejection, and retained request/response evidence. A local HTTP service adds network and authentication surface; a Windows named pipe is not directly available to the existing Debian Container and has no verified path. Neither transport cures the source-authenticity gap.

Threats: fabricated Container Claim/Intent; swapped Proposal or Owner proof; wrong pinned key; expired/replayed nonce; concurrent duplicate; crash after durable claim; lost response; compromised Host account or private key; stale installed manifest. Current Fake tests cover binding, signature, replay, concurrency and restart. Formal key custody, production authority, native transport recovery, public-pin installation and Windows deployment remain unverified. The installed Windows manifest is internally consistent but differs from Container source, and the issuer public pin is absent per the Owner's read-only preflight. No deployment is authorized by this document.

## Migration and operation boundary

`src/ai_copilot/windows_generation_dispatch.py:load_p5_issuer_signer` and `src/ai_copilot/generation_issuer_setup.py:provision_issuer_key` now reject Container-side formal signing/provisioning. Explicit ephemeral `signer` injection remains in existing Fake tests to preserve their isolated fixture contract; it cannot load a formal key by default. The live Prepare/Finalize API still expects a signed Proposal before Host Owner proof and therefore is not yet wired to an external unsigned-Proposal handshake. Formal operation must remain blocked until the evidence authority and that handshake are defined and implemented. Do not copy a previous private seed from Container, change a production pin, retry an UNKNOWN request, or treat a Fake Permit as paid dispatch authorization.
