# Stage 3.3-D — Local Validation Failure Diagnostic & Remediation

## Status

**Local remediation: PASS WITH LIMITATIONS. Real Structured Output acceptance: still FAIL / NOT REVALIDATED.** The exact field or rule that rejected the original live response cannot be recovered because the response body and field-level validator error were not retained. This task made no API request. It corrected the confirmed diagnostic information loss and aligned prompt instructions with existing local constraints, then passed offline tests. A new, separately authorized real Count and Generation would be required to prove live compatibility for the changed request.

## A. Root-cause investigation

### Evidence and execution trace

- Repository `main`, HEAD `81ed8e24a4b0ff2a248f0858b9545bed54aa51f1`. Initial status: 24 tracked modifications, 71 untracked entries. Existing work was preserved.
- Inspected `src/ai_copilot/decision_controls.py`, `decision_prep.py`, `real_structured_generation.py`, `real_basic_generation.py`, `real_token_count.py`, `credential_provider.py`, `tmp/run_real_ai_stage3_3.py`, the Stage 3.3 report, Count Evidence and failed-attempt record.
- Searched project `tmp/` and `docs/` for the Generation Request ID and local rejection. Only the report and failure record contain it. Neither includes raw assistant output, a Response ID, response hash, actual usage values or the underlying `PreparationRejected` detail. The original process ended, so its in-memory response is unavailable. No response was retrieved from the API because this authorization forbids further API calls.
- Confirmed path: `generate_structured` received HTTP 200 → `_extract_structured_text` found one nonempty text part → `_parse_response` accepted completed status, exact model, Response ID and usage structure → `json.loads(text)` returned a JSON object → `validate_response(text.encode(), context, review)` raised `PreparationRejected` → the adapter replaced its detail with `STRUCTURED_LOCAL_VALIDATION_FAILED`.
- The **exact failing function** is `validate_response` in `decision_prep.py`. The **exact internal validation stage and JSON path for the original live output are NOT RECOVERABLE** from retained evidence. It could have been schema, identity, provenance, Buyer boundary (though this was a Planner request), narrative, or context integrity. The original output was not reconstructed or fabricated.

### Confirmed defects and candidate causes

1. **Confirmed observability defect:** `validate_response` collapsed all JSON Schema failures into `Response schema invalid`, and the structured adapter caught all `PreparationRejected` instances and discarded even that category. This is why the original field-level root cause is unavailable.
2. **Confirmed contract guidance gap:** the existing API Schema copy intentionally omits local `uniqueItems`, and other local-only rules require exact Run/Scenario/Context IDs, known source references and digit-free narrative text. The prior system prompt did not explicitly tell the model where to place references, to avoid duplicate references, to copy all three identities exactly, or to avoid digits in narrative fields. This gap increases the chance of output that the local validator rejects. **It is not proof that any one of those rules rejected the original response.**
3. **Not a confirmed API Schema error:** the live Count and Generation returned HTTP 200 and JSON. The Stage 3.1 transformation remains intact; no unsupported keyword was reintroduced. No local validation rule was weakened.

Synthetic fixtures reproduced candidate failures for required fields, type, fixed response version, duplicate references, unknown references, identity mismatch, numeric narrative, unexpected fields, missing finding evidence and Buyer data limitation. They are controlled reproductions, **not the lost live response**.

## B. Code changes and justification

| File | Before → after |
|---|---|
| `src/ai_copilot/decision_prep.py` | Added `ResponseValidationRejected`, a subclass of the existing `PreparationRejected`, carrying only safe stage/path/code/constraint/type metadata. `validate_response` now classifies JSON parse, schema, identity, provenance, Buyer boundary and narrative failures while preserving the same rejection behavior. Strengthened `SYSTEM_PROMPT` to request exact IDs, references only in reference arrays, unique references and digit-free narrative fields. |
| `src/ai_copilot/real_basic_generation.py` | Extended the existing safe `RealGenerationRejected` with optional structured validation metadata. Its external error code and sanitized message remain unchanged. |
| `src/ai_copilot/real_structured_generation.py` | Preserves the external `STRUCTURED_LOCAL_VALIDATION_FAILED` code, but now attaches `ResponseValidationRejected.safe_metadata()` when available. No response body or source value is retained. |
| `tmp/run_real_ai_stage3_3.py` | Controlled error output can include the five allowlisted local diagnostic fields if a future separately authorized run produces them. Existing one-time output files prevent an accidental rerun. |
| `tests/test_response_validation_diagnostics.py` | New synthetic reproduction and safety tests. |
| `tests/test_real_structured_generation.py` | Added adapter-level test confirming local diagnostic propagation without raw text exposure. |

The prompt correction is preventive contract alignment, not a claim that the original live output would now pass. The changed prompt changes the request fingerprint; existing Stage 3.3 Count Evidence **cannot** authorize a future Generation from the revised envelope. Full local `RESPONSE_SCHEMA`, required fields, fixed response version, `uniqueItems`, source-reference allowlist, evidence requirement, ID equality, Buyer limitations and numeric narrative review remain enforced.

## C. Safe diagnostics

`ResponseValidationRejected.safe_metadata()` returns only:

| Field | Example meaning |
|---|---|
| `validation_stage` | `schema`, `identity`, `provenance`, `narrative`, `json_parse`, `context`, `buyer_boundary` |
| `field_path` | Schema-controlled path such as `response.summary` or `response.findings[0].evidence_refs` |
| `reason_code` | Stable code such as `REQUIRED_FIELD_MISSING`, `ARRAY_DUPLICATE`, `UNKNOWN_SOURCE_REFERENCE`, `RUN_ID_MISMATCH`, `NUMERIC_NARRATIVE_REQUIRES_REVIEW` |
| `expected_constraint` | Short generic constraint label, never an expected source value |
| `actual_value_type` | Python type name or `missing`, never the value |

`RealGenerationRejected` still stringifies to a generic safe code. HTTP errors remain limited to status, Request ID, `error.type`, `error.code` and `error.param`. No API Key, raw model output, Planning source value or complete error body is included. Tests check that sensitive fixture text does not appear in exception strings.

## D. Testing

- **Before implementation:** `.venv312/bin/python -B -m unittest tests.test_real_structured_generation tests.test_decision_prep -q` → **13 PASS, 0 FAIL**.
- **Focused after implementation:** synthetic diagnostic, structured generation and contract tests → **19 PASS, 0 FAIL**.
- **Final relevant regression:** diagnostic, Stage 3.1 Count, Stage 3.2 basic Generation, Stage 3.3 structured adapter, Planner/Buyer contract, local runner, Credential, Cloud AI, P5 offline dispatch, P5 readiness adapter and Synthetic Context lifecycle → **75 PASS, 0 FAIL**. Streamlit emitted bare-mode/deprecation warnings without test failure.
- Tests specifically observed valid output acceptance, invalid output rejection, required/type/fixed-value/uniqueness/provenance/identity checks, safe diagnostic classification, local error propagation, and rejection of Mock or stale Count and Mock Structured Evidence.
- **Not executed:** any live Count or Generation request, Cloud Browser UAT, Stage 3.4–3.6 work. Offline PASS does not establish live Structured Output acceptance.

## E. Remaining limitations and next authorized scope

- Original raw response: **UNAVAILABLE**. Original field-level root cause: **NOT VERIFIED**. The confirmed root cause of the *diagnostic information loss* is the broad error collapse/catch described above.
- Local correction: **offline verified only**. The original Stage 3.3 result remains FAIL; the failed-attempt JSON was not modified and is not successful Evidence.
- A further real request is required only to prove the changed prompt and diagnostics against `gpt-6-luna`. Because the prompt changes the exact request, the minimum future authorized scope is one fresh `POST /v1/responses/input_tokens` for the new structured envelope, followed by at most one `POST /v1/responses` if Count is valid and within the existing 8,000 input / 2,500 output token caps. No prior Count Evidence can be reused. A failed result must again stop without retry. This is a proposal for separate Owner authorization, **not an action taken here**.

## F. Safety and repository confirmation

- P5 `REAL_PROVIDER_DISPATCH_LOCKED = True` unchanged; Fake Provider remains the application default; fixed model `gpt-6-luna` unchanged.
- No real API Count, Generation, retry or other paid request occurred. The Owner Credential file was neither read nor changed. Tests used synthetic fixtures and fake credentials.
- No Production Dispatch, Cloud activation, Commit, Push, Deployment, reset, clean or worktree overwrite occurred.
- Final Git state: HEAD remains `81ed8e24a4b0ff2a248f0858b9545bed54aa51f1`, 24 tracked modifications, 72 untracked entries. The one added untracked entry is the new test file; `tmp/` report is Git-ignored. All original changes remain present.
