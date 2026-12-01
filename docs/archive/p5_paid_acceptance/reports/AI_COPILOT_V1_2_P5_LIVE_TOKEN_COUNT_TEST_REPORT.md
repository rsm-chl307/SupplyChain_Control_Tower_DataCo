# P5 one-time live input-token count compatibility test

**Date:** 2026-11-23 UTC. **Status: BLOCKED BEFORE REQUEST.** The Owner authorized exactly one real OpenAI Input Token Count request, but no authorized API credential is available in this execution environment. **HTTP requests sent: 0 of 1 authorized.** No Responses generation request was attempted. The one-request authorization was not consumed.

## Preflight and selected synthetic case

The local `main` HEAD is `be425671b27918788dfcec0d39b2d221158cfef7`; existing dirty and untracked user work was preserved. The P5 `cases.v2.json` roster and original fixtures were not changed. An audit-hook-protected offline pass created trusted synthetic Contexts and `ValidatedBrief`s for all eight cases, built their P5 paid-profile requests with the actual `build_request()` and `OpenAIResponsesAdapter.call_arguments()` functions, and measured only serialized request **byte size** to choose a representative case. The audit hook rejected `USER_DATA`, production planning paths and socket connections during selection.

EV-05 and EV-06 tied for largest complete serialized Responses request at **34,071 bytes**. EV-05 was selected. This is a payload-size comparison, **not** an input-token count. For that transient trusted Run:

| Field | Prepared value |
|---|---|
| Case | EV-05, existing synthetic corpus version `p5-offline-evaluation-2` |
| Model alias | `gpt-6-luna` |
| Canonical Provider Request Digest | `1e3ab426034d6ec014e591980cc65f1de725b7edb5742b1638210e654cd0bcf7` |
| SHA-256 of complete serialized Responses create arguments | `12ab15affdd020ad447fd5d935082489dc3725fdf08c43c136d2587b5616be06` |
| Complete request byte size | 34,071 bytes |

The payload contains the P5 instructions, exact Brief digest and minimized synthetic Brief, existing P1 strict Structured Output JSON Schema, model alias, `reasoning.effort=medium`, 25,000 output-token limit, `tools=[]`, `tool_choice=none`, `store=false`, no streaming/background execution, and `truncation=disabled`. The in-memory temporary Run was closed after preflight. A future attempt must rebuild the current trusted Brief and Request Digest; these transient digests must not be reused if the Run or any request content changes. No full Brief or request body was logged in this report.

## Official endpoint and request-format review

The [official Input Token Count reference](https://developers.openai.com/api/reference/resources/responses/subresources/input_tokens/methods/count), checked 2026-11-23, specifies `POST https://api.openai.com/v1/responses/input_tokens` with Bearer authentication and a JSON body. It documents a `response.input_tokens` object containing integer `input_tokens`. The [official counting guide](https://developers.openai.com/api/docs/guides/token-counting) says the endpoint counts model-received input, including structural tokens omitted by local text tokenizers. The exact Luna alias and Structured Outputs are listed on the [model page](https://developers.openai.com/api/docs/models/gpt-6-luna), but account entitlement and acceptance of this particular schema have not been tested.

The count endpoint's documented body parameters include model, input, instructions, reasoning, text/JSON Schema, tools, tool choice and truncation. The reference does **not** document every create-only control in this repository's complete Responses create body, including `store`, `stream`, `background` and `max_output_tokens`. A future one-request test should send the endpoint's documented **input-relevant projection** of the exact current create arguments, preserve the full create-argument digest, and document the omitted create-only controls. Sending the entire create body verbatim without confirming endpoint support could waste the sole authorized request. The count response may not establish actual strict-schema generation compatibility; it would establish only that the count endpoint accepted the supplied schema-bearing request shape.

## Credential and execution result

`OPENAI_API_KEY` is absent. A check of environment variable **names only** found no OpenAI/API-key/secret variable; `.env`, `.env.local`, `.streamlit/secrets.toml` and a conventional local OpenAI key-file path were absent. No key value was read, printed or logged. No credential was obtained from unrelated account or application state. The Owner was asked to make an approved credential available through a secure mechanism, without pasting it into chat.

| Required result | Actual result |
|---|---|
| HTTP status | NOT AVAILABLE — request not sent |
| OpenAI request ID | NOT AVAILABLE — request not sent |
| Returned `input_tokens` | NOT AVAILABLE — request not sent |
| Below 25,000 input tokens | NOT VERIFIED |
| `gpt-6-luna` accepted by Owner's API project | NOT VERIFIED |
| Existing schema accepted by count endpoint | NOT VERIFIED |
| Count bound to current Request Digest | NOT VERIFIED; prepared digest recorded above only |
| Actual count-call cost or usage | No call occurred; no charge from this task. Endpoint billing terms were not verified by a transaction. |

**No retry was attempted.** There was no error response from OpenAI to classify because the request was never sent. Real Provider dispatch and the Ledger remain unchanged and locked. No paid campaign was activated.

## Remaining blocker and next step

The one-call test can proceed only after an approved credential is made available to this process. Before sending, rebuild EV-05 from a fresh trusted synthetic Context, verify the exact current Request Digest, use the documented count-endpoint projection of the same instructions/input/schema/model, and send **one** POST with no retry or redirect following. Record the actual HTTP status, request ID, `input_tokens`, any error code, and count-to-digest binding. Do not treat success for EV-05 as proof that the other seven cases fit the cap.

If the one call succeeds and returns a valid count below 25,000, the next proposed work still needs separate Owner approval to count all eight exact requests and implement a fail-closed Token Count Gate **before `reserve_paid()` and before dispatch**. The present `reserve_paid()` does not perform that check.

**Boundary confirmation:** real Input Token Count requests 0; Responses generation requests 0; USER_DATA access 0; API charges from this task 0; deployment none; Git commit/push none.

## Subsequent Owner-authorized EV-05 count — 2026-11-23 UTC

The preceding blocked result is historical. After the credential became available, one separately authorized `POST /v1/responses/input_tokens` returned HTTP **200**, request ID `req_dc236dcf5d604305a7e587eaae14e7a8`, and **7471** exact input tokens for the EV-05 count-endpoint projection. The model alias was `gpt-6-luna`. No usage or cost field was returned. Exactly one count request and zero Responses generation requests were made.

The complete Responses create-argument SHA-256 was `e163dbcfe524984ae23bc4084ea85007ec66b8b4f83ef7f12eefd45d1677a69c`; the documented count-endpoint projection SHA-256 was `e1ccdfb7e31f0a5331fe616e807f40fdc421dc02ee1f53731c4174358212b72f`. The projection retained `model`, `input`, `instructions`, `text`/strict schema, `reasoning`, `truncation`, `tools` and `tool_choice`; it excluded create-only controls. Count-endpoint acceptance establishes the count for those exact bytes, not Responses generation/schema compatibility.

The trusted synthetic Run and its complete payload were transient and were closed after the call. A new Run has different IDs and request bytes, so this count cannot authorize its reservation. The subsequent P5 integration records the evidence in trusted source and checks both digests before reservation and dispatch claim. EV-05 remains blocked for fresh Runs until an exact count for their bytes is separately authorized; the other seven cases have no measured count.
