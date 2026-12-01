# Input Token Count API Payload Contract Fix

**Date:** 2026-11-24  
**Status:** READY FOR OWNER REVIEW OF A NEW REAL E2E ATTEMPT

## Root Cause

The failed EV-01 request was constructed with `OpenAIResponsesAdapter.call_arguments()` and sent unchanged to `POST /v1/responses/input_tokens`. The shared Generation arguments include `background: false` (from `_safe_transport()`), along with Generation-only parameters such as `max_output_tokens`, `store`, and `stream`. The count endpoint rejected `background` with HTTP 400 `unknown_parameter`.

The original EV-01 request UUID `f9254423-7f9c-4136-81e3-af03ac0ca179` remains UNKNOWN. This implementation did not prepare, dispatch, collect, or alter that workflow, its request/response packages, or its persisted state.

## Implementation

Added [input_token_count_payload.py](../../../../src/ai_copilot/input_token_count_payload.py), an endpoint-specific serializer. It first calls the existing `OpenAIResponsesAdapter.call_arguments()` to retain the established ProviderRequest provenance checks, then selects only fields in the Input Token Count endpoint allowlist. The shared ProviderRequest and Generation serializer were not changed.

The allowlist was checked against the current official [Input Tokens API reference](https://developers.openai.com/api/reference/resources/responses/subresources/input_tokens) and OpenAI Python SDK’s generated [`InputTokenCountParams`](https://github.com/openai/openai-python/blob/main/src/openai/types/responses/input_token_count_params.py):

`conversation`, `input`, `instructions`, `model`, `parallel_tool_calls`, `personality`, `previous_response_id`, `reasoning`, `text`, `tool_choice`, `tools`, `truncation`.

The supported `text` object retains the endpoint’s `format` and `verbosity` configuration. The serializer omits unsupported Generation-only parameters, including `background`, `max_output_tokens`, `store`, `stream`, `temperature`, and `top_p`. The project’s Windows Runner uses a fixed direct HTTP transport rather than the OpenAI SDK at runtime; the generated SDK type was used as an additional contract check.

`P5_PAID_ACCEPTANCE`, approved model, trusted Run/Brief, ProviderRequest digest, and the 25,000-token gate remain enforced. Existing Generation arguments still include their prior Generation fields and were verified unchanged.

## Digest and Evidence Binding

- Full count-payload SHA-256 is calculated over the exact canonical JSON bytes of the endpoint-specific payload using the Runner’s existing `canonical_json_bytes()` implementation.
- Count Projection SHA-256 uses the existing `COUNT_FIELDS` tuple unchanged: `model`, `input`, `instructions`, `text`, `reasoning`, `truncation`, `tools`, `tool_choice`.
- The same canonical count payload and both digests flow through Request Package validation, Runner response metadata, P5 Collect, and `ExactTokenCount` validation.
- P5 Collect reconstructs the count payload from the same trusted ProviderRequest and rejects payload or projection digest changes.
- The evidence gate now compares evidence to count-endpoint digests while retaining its Run, Brief, ProviderRequest, model/profile, HTTP 200, and 25,000-token checks. Historical counts with different full payload digests remain stale and fail closed.
- Evaluation Archive continues to record the unchanged full Generation payload digest. Its token-evidence validation now independently checks the count-endpoint digest and byte length; no P1 response schema or P2/P3 contract was changed.

## Error Diagnostics

P5 Collect now reports safe, distinct categories for identity/schema mismatch, digest mismatch, non-2xx HTTP status, Runner failure/UNKNOWN, missing or invalid `input_tokens`, and Evidence Gate rejection. HTTP diagnostics include only the numeric status. Response error text and sensitive payload contents are not copied into these diagnostics.

An HTTP 400 remains fail-closed. A Runner result marked `FAILED_AFTER_DISPATCH` or UNKNOWN still transitions the workflow to UNKNOWN; no retry or replacement UUID is created.

## Files Changed

- Added `src/ai_copilot/input_token_count_payload.py`.
- Updated `src/ai_copilot/windows_runner_exchange.py` to prepare, revalidate, and collect using the count-specific payload, with typed validation errors.
- Updated `src/ai_copilot/token_count_evidence.py` to bind the gate to count-payload digests.
- Updated `src/ai_copilot/p5_token_count_orchestrator.py` to surface categorized diagnostics without changing fail-closed workflow transitions.
- Updated `src/ai_copilot/evaluation_archive.py` so token evidence is checked against count-payload digests while Generation payload records retain their original digest semantics.
- Added `tests/test_input_token_count_payload.py`.
- Updated `tests/test_p5_windows_runner_exchange.py`, `tests/test_p5_token_counting_gate.py`, `tests/test_p5_evaluation_archive.py`, `tests/test_p5_wp4_1_offline_dispatch.py`, and `tests/test_p5_wp4_6_2_archive_lifecycle.py` for the distinct payload digest contract.

No change was made to `src/ai_copilot/provider.py`, P1 schema, shared Generation request construction, the Windows Runner implementation, or production workflow data.

## Test Results

All tests below were offline and used synthetic contexts, temporary exchange/state/archive/ledger files, or Fake Transport. No real request or Runner dispatch was performed.

| Command / scope | Result |
|---|---:|
| Initial serializer, exchange, orchestrator, E2E, token-gate focused batch | 41 passed |
| Archive lifecycle and paid-readiness focused batch | 22 passed |
| Broad provider, P1, Windows Runner, P5, Archive and readiness regression batch | 115 passed; one test loader error due to a misspelled module in the command |
| Corrected `python -B -m unittest tests.test_p5_wp4_6_3_legacy_archive_compat -v` | 6 passed |
| Final serializer and exchange batch after adding explicit diagnostic-category tests: `python -B -m unittest tests.test_input_token_count_payload tests.test_p5_windows_runner_exchange -v` | 19 passed |
| `python -B -m tests.synthetic_only_suite integrated` | 202 passed, 0 failures, 0 errors, 0 skipped |

The broad regression command’s loader error was only the nonexistent module name `tests.test_p5_6_3_legacy_archive_compat`; the actual existing module was run separately and passed 6/6. The synthetic-only integration suite completed cleanly.

## Safety and Original Workflow

- Real API calls: **0**.
- Windows Runner dispatches: **0**.
- Responses Generation calls: **0**.
- Credential Manager or API key access: **0**.
- Production Ledger, Owner Approval, or paid campaign operations: **0**.
- Original EV-01 UUID: unchanged; its UNKNOWN state was not modified.
- No replacement UUID was created for the original workflow.

The original diagnostic report and original request/response evidence were not edited. All generated test state was isolated in temporary test directories.

## Before a New Real E2E Attempt

1. Owner reviews this fix and authorizes a **new** real Input Token Count attempt separately.
2. Create a fresh trusted EV-01 Run/Brief/ProviderRequest through the existing operator workflow; do not reuse the original UNKNOWN UUID or its digest.
3. Prepare once and review the newly generated request UUID, approved model/profile, full count-payload digest, and projection digest.
4. Revalidate the new request package on the Windows Host Runner. Retain the mandatory human `EXECUTE` confirmation and existing zero-retry behavior.
5. Collect only the response matching that new UUID and all trusted identities. Any HTTP error, timeout, identity/digest mismatch, or ambiguous outcome remains fail-closed/UNKNOWN and must not be resent.

This report establishes offline implementation readiness only. It does not claim that the new serializer has been validated by a real API response.
