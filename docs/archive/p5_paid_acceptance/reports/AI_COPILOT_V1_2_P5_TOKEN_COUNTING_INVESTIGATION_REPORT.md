# P5 trusted local input-token counting investigation

**Checked:** 2026-11-23 UTC. **Verdict: BLOCKED — no trustworthy exact local count has been established for `gpt-6-luna` and this complete Responses request.** This is an offline investigation, not P5 Paid Acceptance. No input-token API or model API request was made.

## Scope and repository baseline

The local `main` HEAD is `be425671b27918788dfcec0d39b2d221158cfef7`. The P5 Provider, eight-call Ledger, quality-policy work and reports are uncommitted in the working tree, alongside pre-existing Dashboard, User Guide, Planning and other user changes. Those changes were preserved. This investigation added only `tests/test_p5_token_counting_gate.py`, an explicit `p5_token_gate` selection in `tests/synthetic_only_suite.py`, and this report. No P1 schema or eight-case fixture was changed.

The existing [P5 request builder](../../../../src/ai_copilot/provider.py) creates a digest-bound canonical body containing the validated synthetic Brief projection, Brief digest, response schema, instructions and policy/limit versions. `OpenAIResponsesAdapter.call_arguments()` creates the actual Responses parameters: `model`, `instructions`, serialized `input`, strict `text.format.schema`, `max_output_tokens`, `reasoning`, `truncation`, and disabled tools/streaming/background/storage. The direct REST branch serializes this arguments dictionary as JSON. Counting only the Brief text, or tokenizing the outer JSON bytes as plain text, would not count the model's complete input.

## Official evidence and local availability

| Question | Evidence | Result |
|---|---|---|
| Is `gpt-6-luna` a documented Responses model? | [Official model page](https://developers.openai.com/api/docs/models/gpt-6-luna), checked 2026-11-23, lists `gpt-6-luna`, Responses and Structured Outputs. | **YES** for the model/API capability; account entitlement is unverified. |
| Is an exact local tokenizer documented for Luna's full Responses request? | [Official token-counting guide](https://developers.openai.com/api/docs/guides/token-counting), checked 2026-11-23, says local tokenizers such as `tiktoken` work for plain text but cannot reliably include structural formatting, tools/schemas and model-specific behavior. It points to the input-token endpoint for the exact count. The model page does not identify a Luna tokenizer or promise local parity. | **NOT VERIFIED.** No official model-specific local mapping or full-request counting rule was found. |
| Is the official exact counter local? | The [guide](https://developers.openai.com/api/docs/guides/token-counting) and [API reference](https://developers.openai.com/api/reference/resources/responses/subresources/input_tokens/methods/count) define `POST /v1/responses/input_tokens` with `input_tokens` in its response. | **NO.** It requires an API request, prohibited in this task. |
| Is a local candidate installed? | `python3 -B -c 'import importlib.util; print({n:bool(importlib.util.find_spec(n)) for n in ("tiktoken","openai","tokenizers","transformers","sentencepiece")})'` returned `False` for every name. Repository search found no implemented exact counter. | **NO** in this environment. No dependency was installed. |

The endpoint is documented as counting the model's received input, including structural tokens absent from the visible strings. Its examples do not establish that the local `tiktoken` API can exactly reproduce the count for Luna plus this strict JSON Schema. A byte count, character count, another model's encoding, or an unverified token library would be an estimate. None is accepted as evidence for the approved 25,000-token gate.

## Eight-case examination

The focused test built a live `ValidatedBrief` for each existing `cases.v2.json` entry using the pinned synthetic issuers, then built the **P5 paid-profile** request and inspected `call_arguments()` for the exact Brief digest, instructions, strict schema, reasoning policy and request digest. It did not invoke a provider or a token-count API. Run identifiers are harness-issued, so exact request digests vary across fresh temporary Runs; any future count must be bound to the just-in-time request bytes and rechecked after any payload change.

| Case | Full provider request shape checked | Exact input tokens | Capacity remaining to 25,000 |
|---|---|---|---|
| EV-01 | YES | NOT VERIFIED | NOT VERIFIED |
| EV-02 | YES | NOT VERIFIED | NOT VERIFIED |
| EV-03 | YES | NOT VERIFIED | NOT VERIFIED |
| EV-04 | YES | NOT VERIFIED | NOT VERIFIED |
| EV-05 | YES | NOT VERIFIED | NOT VERIFIED |
| EV-06 | YES | NOT VERIFIED | NOT VERIFIED |
| EV-07 | YES | NOT VERIFIED | NOT VERIFIED |
| EV-08-LR | YES | NOT VERIFIED | NOT VERIFIED |

No numeric token count or remaining-capacity value can be responsibly reported. Previously measured serialized byte lengths are **not** token counts and were not substituted into this table. The assertion that all eight stay within the cap remains unproven.

## Gate order and fail-closed behavior

Current [adapter `execute_authorized()`](../../../../src/ai_copilot/provider.py) blocks real dispatch first through `REAL_PROVIDER_DISPATCH_LOCKED`, then unconditionally raises `ProviderBlocked("Trusted exact input-token count is not implemented")` if real transport is requested. This is before the one-use dispatch claim or HTTP call. The new negative tests temporarily disable only the outer hard-lock flag and confirm all eight still stop at the missing-counter gate, before any campaign claim. Tests also confirm that the 25,000 **configuration field** rejects 24,999, 25,001 and missing values, and that changed canonical bytes or request digests are rejected. These are configuration/provenance tests, **not** tests of actual token counts at 24,999/25,000/25,001.

The stronger requirement—**exact counting before budget reservation**—is **not met**. [Ledger `reserve_paid()`](../../../../src/ai_copilot/eight_call_campaign.py) delegates directly to `_reserve()`, which validates the Brief/request binding and approval and atomically increments `reserved_micro`, but contains no measured token count. Existing temporary synthetic paid-draft tests exercise that reservation. There is no live campaign, and real dispatch is blocked, so this investigation did not alter the Ledger or provision an allowance. A future implementation must make a trusted count against the current `call_arguments()` a mandatory precondition **inside the reservation transaction**, bind the count to the exact request digest/model/payload, reject missing/stale/failing counts, and reverify the same payload immediately before the one-use dispatch claim. A caller-supplied integer or verifier object must not satisfy this gate. Snapshot/alias changes must invalidate a prior count.

## Focused tests and limitations

| Command | Result |
|---|---|
| `PYTHONDONTWRITEBYTECODE=1 python3 -B -m tests.synthetic_only_suite p5_token_gate` | **4 passed, 0 failed, 0 errors, 0 skipped**; all eight cases exercised within the request-shape and fail-closed tests. |
| `git diff --check` | Passed, 0 whitespace errors. |

The synthetic-only runner uses an audit hook to reject `USER_DATA`, production planning paths and socket connections. The four tests cover request construction for eight cases, digest/payload mutation, configuration-cap boundaries, and unavailable-counter dispatch failure. No test demonstrates exact Luna count, actual 25,000-token boundary behavior, or parity with provider accounting. Full regression was intentionally not run at this investigation stage.

## Options requiring Owner decision

1. **Trusted local counter:** Authorize a specific pinned tokenizer dependency only after OpenAI publishes or supplies authoritative Luna encoding and complete Responses framing/schema rules. Validate local results against authoritative counts for these exact eight payloads and boundary fixtures. A plain-text `tiktoken` result alone is insufficient. Installation would require separate dependency authorization under repository instructions.
2. **Official exact preflight:** Separately authorize `POST /v1/responses/input_tokens` for the exact minimized synthetic payload, with explicit API credential, data-retention, possible cost/accounting and entitlement decisions. The count must be matched to a frozen request digest and reobtained if any bound content or model alias resolution changes. This task made **zero** such requests. The endpoint's future availability for the Owner's account remains unverified.

Either route needs new code and tests enforcing count-before-reservation, boundary values, stale-payload invalidation, counter outage/error fail-closed behavior, concurrent reservations, and just-in-time revalidation. Until then, keep real dispatch locked and do not authorize Paid Acceptance.

**Safety confirmation:** USER_DATA access 0; provider/token-count API calls 0; charges 0; deployment none; Git commit/push none. P1 schema and all eight fixtures unchanged.
