# Stage 6 Local Real AI Validation — stopped on first case (2026-12-01)

## Authorization and scope

The Owner authorized at most six Responses Input Token Count calls and six Responses Generation calls, fixed `gpt-6-luna`, 8,000 counted input tokens and 2,500 configured output tokens per Generation, no retries/fallback, and USD 0.25 total. The three ordered cases were Planner source-backed read, Buyer inventory read, and Planner bounded synthetic what-if. Only the isolated local Stage 6 path was used. This report records an actual partial live run, not Mock evidence.

## Pricing and budget gate

- On 2026-12-01, [OpenAI Support](https://help-lb.openai.com/en/articles/4936856-understanding-and-counting-tokens) states that `POST /v1/responses/input_tokens` is free. Count reservation and charge basis: USD 0.
- The [official `gpt-6-luna` model page](https://developers.openai.com/api/docs/models/gpt-6-luna) lists Standard text input USD 0.10/million, cached input USD 0.01/million, cache writes USD 0.125/million (30m) or USD 0.25/million (12h), and output USD 0.50/million. [Responses API reference](https://developers.openai.com/api/reference/resources/responses/methods/create) states `service_tier=default` selects Standard pricing. The Stage 6 request explicitly set `service_tier=default`; the returned tier was `default`.
- No built-in OpenAI tool was configured. The tools in the first request were local custom function definitions; [OpenAI function-calling guidance](https://developers.openai.com/api/docs/guides/function-calling) says their definitions are billed as input tokens. The second-turn request, if reached, would use `tools=[]` and `tool_choice=none`.
- The local serial ledger reserved USD 0.01 before the Generation request. This exceeds the calculated maximum token charge for one request under the authorized 8k/2.5k limits even with conservative cache-write and tier contingencies; it also protects against uncertainty before response reconciliation. No cache retention or breakpoint was requested. The actual response reported 4,811 input tokens, 0 cached input tokens and 326 output tokens. Standard token-rate estimate: **USD 0.00064410**. This is calculated from observed usage, not an invoice or independently verified account charge.
- Count requests: **1 of 6**; Generation requests: **1 of 6**. Reserved total: **USD 0.01**. Estimated token charge from observed usage: **USD 0.00064410**. Remaining budget after holding the full reservation: **USD 0.24**. Unused allowance: five Count and five Generation requests; it was **not** used for a retry.

## Real request and evidence

| Case / turn | Count | Generation | Local result |
|---|---|---|---|
| Planner source-backed read, selection | HTTP 200; 4,811 exact input tokens; Count request `req_dfcc34ccb5b246a7b80384e9c9db9688` | HTTP 200, completed, model `gpt-6-luna`, tier `default`; 4,811 input + 326 output = 5,137 total; Generation request `req_0064b1b98c174467affdeecc9d42bc4b`, response `resp_0a28860d5007c8f2016b0e58138f2c87d0997141832387d865` | **STOPPED:** response contained no function call for the required tool-backed case. No local tool was executed and no second turn was sent. |
| Buyer inventory read | NOT SENT | NOT SENT | NOT TESTED |
| Planner bounded what-if | NOT SENT | NOT SENT | NOT TESTED |

The full Generation request SHA-256 is `5a8bcf4ab394a38bbec7e70a3b1a111c5334908d9cb876886235ae62564b80db`; its Count projection SHA-256 is `551d25855d5ba981e2881c3745149081fd7eb6018a391a2d95ddc70bdf42e978`. Count and Generation usage matched at 4,811 input tokens. The response-body SHA-256 is `fa56fe8f921e1c9ea54420cb92f68efaeee6b7a7f9b5dea1cfdc5d4d2d4a101b`. The sanitized metadata record is `docs/ai_copilot/real_ai_roadmap/stage_6/history/STAGE6_LIVE_EXECUTION_METADATA.json`. It contains hashes, IDs, token usage, request status and cost estimates only; no key, prompt, raw response or tool-result body is persisted.

## Stop reason and interpretation

The local response parser accepted a completed, properly identified response and valid usage. It did **not** find a model-generated function call. The first request used `tool_choice=auto`, which permits no tool call; therefore this is a confirmed **case acceptance failure**, not evidence that the model cannot call tools. The exact model wording was intentionally not retained as sensitive response content, so its explanation for avoiding a tool is unavailable. The runner's `UNEXPECTED_OR_MISSING_TOOL_CALL` gate stopped the trial immediately, as required. No attempt was made to change the prompt or tool choice and resend. Real tool execution, post-tool model explanation and dynamic what-if remain unverified.

## Tests and safety

Before the live request, `.venv312/bin/python -B -m unittest tests.test_stage6_live_budget tests.test_stage6_live_runner tests.test_stage6_local_validation -q` passed **15 tests, 0 failures**, using fake credentials and fake transports. An earlier rehearsal found a tuple/list error in evidence hashing; it was corrected and the full 15-test rehearsal passed before any live call. Post-request regression results are recorded in the final acceptance report.

The credential was read only by `LocalValidationFileCredential`; its value was never printed, logged, copied into source, or placed in reports. No key file or Secret was modified. `AI_REAL_PROVIDER_ENABLED=False`, Fake Provider default, `REAL_PROVIDER_DISPATCH_LOCKED=True`, and production `tools=[]` / `tool_choice=none` were not changed. The local request had no production dispatch or Cloud path. No business-data write, Git commit, Git push, deployment or retry occurred. Stage 8 remains the final roadmap boundary.
