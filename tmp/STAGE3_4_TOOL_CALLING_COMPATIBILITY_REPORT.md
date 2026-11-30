# Stage 3.4 — Local Tool Calling Compatibility Probe

## Scope and baseline

Owner authorized at most six fresh Count/Generation pairs across Stages 3.4–3.5, with `gpt-6-luna`, 8,000 input and 2,500 output token ceilings. This report covers the first two pairs. Repository baseline: `main` at `81ed8e24a4b0ff2a248f0858b9545bed54aa51f1`, 24 pre-existing tracked modifications and 72 untracked entries. No production source file was changed.

The existing `decision_controls.validated_count_wire` rejects nonempty tools and non-`none` tool choice. Therefore the isolated `tmp/run_stage3_4_5_tool_probe.py` prepared local-only Responses envelopes and reused `LocalValidationFileCredential`, `HTTPSCountTransport`, `HTTPSGenerationTransport`, canonical serialization, SHA-256 fingerprints, and the existing caps. It imports no function executor. Both dummy function definitions are descriptions and JSON Schemas only. `tmp/test_stage3_4_5_tool_probe.py` tests the isolated parser. The production Planner/Buyer `tools=[]`, `tool_choice=none` path was untouched.

Official OpenAI [Responses Create reference](https://developers.openai.com/api/reference/resources/responses/methods/create) defines function tools, `function_call` output and `tool_choice`; the [Input Token Count reference](https://developers.openai.com/api/reference/resources/responses/subresources/input_tokens/methods/count) supports tool definitions and selection in the Count projection. This is a local compatibility probe, not production integration.

## Execution and evidence

Credential Loader local preflight passed without printing or persisting the key. Each Generation immediately followed its own successful Count for the exact current request. Full request and Count projection SHA-256 values match across the two evidence records per case. Both calls returned HTTP 200, `completed`, exact `gpt-6-luna`, response IDs, valid usage, and JSON Schema-valid function arguments. Function output was inspected only; no function was executed.

| Case | Expected / actual | Function and parsed arguments | Count → Generation IDs | Response ID | Count / actual input / output / total | Result |
|---|---|---|---|---|---|---|
| 1 single forced | One available function; called correctly | `dummy_product_risk` `{product_id: DEMO-PRODUCT}` | `req_9b831d4263c74f4a8ccc12ee5b0698dc` → `req_41832f3a150546cfb9254ab4e521a62c` | `resp_0553ca5998f1ac25016b0d8043c1e487d098f4faa63546e7a6` | 178 / 178 / 41 / 219 | PASS |
| 2 multiple selection | Select plant tool among two; selected correctly | `dummy_plant_capacity` `{plant_id: DEMO-PLANT}` | `req_505f8edac5db48fa8ee889381d49e64d` → `req_2a7e4004cb7a49dbac698119d90bad1e` | `resp_002bf0c1f57d3c56016b0d804629e487d092fb3524035ac1e5` | 214 / 214 / 46 / 260 | PASS |

Evidence paths: `tmp/STAGE3_4_5_CASE{1,2}_COUNT_EVIDENCE.json` and `tmp/STAGE3_4_5_CASE{1,2}_GENERATION_EVIDENCE.json`. Evidence contains sanitized IDs, fingerprints, dummy argument values and usage; no key, authorization header, planning payload or raw response body. The arguments match both their declared strict schemas and the expected dummy identifiers. A model-generated call is not a tool execution.

## Tests, limits, and safety

Before real requests: `.venv312/bin/python -B -m unittest tests.test_real_token_count tests.test_real_basic_generation tests.test_real_structured_generation tests.test_response_validation_diagnostics -q` → 23 PASS. Local preflight: `.venv312/bin/python -B -c` using `LocalValidationFileCredential`; request shape and model/caps checked locally. After requests, 5 isolated parser tests and 47 related Count/Generation/credential/contract tests passed. Additional Cloud/P5 guard regression result is recorded in the Stage 3.6 report.

Two Count and two Generation requests were made here; no retry. Actual usage for Stage 3.4: 392 input and 87 output tokens. USD cost is unavailable; no price was invented. Model capability was observed for these two dummy prompts only. Production Fake Provider default, `AI_REAL_PROVIDER_ENABLED=False` default and `REAL_PROVIDER_DISPATCH_LOCKED=True` were not changed. No production dispatch, Commit, Push or deployment occurred.
