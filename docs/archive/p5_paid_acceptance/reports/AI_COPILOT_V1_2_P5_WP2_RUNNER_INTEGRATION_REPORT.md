# WP2 — P5 Windows Runner Integration Report

## Status: PASS WITH LIMITATIONS

Implemented the P5-to-host exchange for exact Input Token Count requests while preserving the existing generation authorization and dispatch controls. Generation remains disabled for the host Runner and was not executed.

## Integration

1. `WindowsHostTokenCountExchange.prepare()` accepts a validated P5 Brief and `P5_PAID_ACCEPTANCE` ProviderRequest, reconstructs the exact Responses input payload, computes the full payload and count projection SHA-256 digests, and writes a strict host-runner package. The package binds Case ID, Run ID, manifest digest, Brief digest, ProviderRequest digest and model.
2. Windows Runner copies these identity fields to its response package. `load_prepared()` permits a restart to reload and verify the original request package without sending it again.
3. `collect()` validates response schema, Runner request ID, Case/Run/Brief/manifest identity, both payload digests, operation/model, HTTP 200, returned model when present, OpenAI request ID, timestamp and the 25,000-token cap. It creates an `ExactTokenCount` with the response package digest and registers it for use in the current process. If Docker/P5 restarts, it must reload and revalidate the persisted exchange response before dispatch gates can accept the count.
4. The paid campaign methods accept an optional exact evidence object and revalidate it at reservation, attempt start, dispatch preflight and atomic claim. Existing static digest-bound evidence remains supported. The Ledger schema is unchanged.
5. Archive Intent/Result validation accepts validated Runner evidence, preserving Case/Run/Payload/Projection/Token Evidence linkage. Provider preflight and claim receive the same evidence object. Existing Fake Provider and P1 validation remain unchanged.

The Runner adapter is separate from the provider-neutral `DecisionProvider` protocol because input token counting is a preparation operation, not a generated `ProviderResult`. No API key reaches the Docker process. The host runner supports only Input Token Count; `REAL_PROVIDER_DISPATCH_LOCKED` remains true.

## Failure and safety behavior

- Missing host response: `RunnerResponsePending`; the original package remains and is not resent.
- Mismatched Request/Case/Run/Brief/manifest/digest/model: collection fails closed.
- Missing/invalid count, HTTP failure, missing API Request ID, or cap breach: evidence is rejected.
- Host `IN_PROGRESS`, `UNKNOWN`, completed request and same Case/Run/payload tuple cannot be automatically dispatched again.
- The existing paid path still requires trusted exact token evidence, paid authorization, Owner verifier, matching reservation, Archive Intent, then atomic Ledger dispatch claim. No test called a production Ledger or Owner Approval.
- Fake full lifecycle tests use isolated temporary SQLite Ledger/Archive and synthetic test approval only.

## Limit of this integration

The WP1 allowlist intentionally exposes only `/v1/responses/input_tokens`. This task does not authorize Responses Generation, and the Windows Runner has no Generation operation. Therefore the P5 Generation transport is not routed through the host exchange; the existing live Generation route remains locked. No paid budget reservation, production approval, or production Ledger/Archive mutation occurred.

## Verification

The consolidated final suite and targeted rerun results are recorded in `AI_COPILOT_V1_2_P5_WP1_1_WP2_INTEGRATION_REPORT.md`. The P5 lifecycle test now obtains its exact count evidence by preparing and collecting a synthetic Runner exchange package, rather than patching the token gate. The final Runner suite also verifies that the exact credential value is rejected if echoed in a request package before transport. Case preparation is checked against the pinned corpus fixture, scenario, record limit and comparison values.
