# Stage 6 — Planner Live Tranche 1 (forced → auto)

Date: 2026-12-01. Executor: Claude. Real AI roadmap Stage 6.

## 1. Authorization and scope

The Owner authorized (2026-12-01) one run of the `planner_tool_calling` tranche: credential access through `LocalValidationFileCredential`, at most 4 Count and 4 Generation requests, a USD 0.10 ceiling, fixed `gpt-6-luna`, Standard tier, no retry, no fallback and a stop at the first failure. Buyer and what-if cases were out of scope.

## 2. Pre-execution checks

| Check | Result |
|---|---|
| Official price ([gpt-6-luna model page](https://developers.openai.com/api/docs/models/gpt-6-luna), rechecked immediately before the run) | Standard per 1M tokens: input $0.10, cached input $0.01, cache write $0.125, output $0.50. These match the ledger constants. Batch and Flex are priced at 50% of Standard and Fast at 2x; none was requested. |
| Count billing ([OpenAI token-counting article](https://help-lb.openai.com/en/articles/4936856-understanding-and-counting-tokens)) | "Counting input tokens with the Responses input-token counting API (POST /v1/responses/input_tokens) is free". |
| Per-Generation upper bound | At 8,000 input / 2,500 output the token charge is ≤ $0.00205, which stays below the $0.01 reservation even with cache-write pricing. |
| Credential | Only the loader's file metadata was checked (regular file, mode 600). The key was read only inside the runner and was never printed or persisted. |

Command:

```
.venv312/bin/python -B -m scripts.run_stage6_live_validation --tranche planner_tool_calling \
  --max-count 4 --max-generation 4 --usd-limit 0.10 \
  --out docs/ai_copilot/real_ai_roadmap/stage_6/evidence/STAGE6_PLANNER_TRANCHE_1.json
```

## 3. Results

Sanitized evidence: [`evidence/STAGE6_PLANNER_TRANCHE_1.json`](evidence/STAGE6_PLANNER_TRANCHE_1.json). The file contains no `sk-` marker, prompt, tool-result body or model text.

| Case / turn | Count | Generation | Local result |
|---|---|---|---|
| `planner_read_forced` / SELECTION | HTTP 200, 4,756 tokens, `req_d1421d0670ce4d5c80d6b6aa9e31fed9` | HTTP 200, tier `default`, 4,756 in / 21 out, `req_762bfb3e61c34ff19b88c5f33a7c6e06`, `resp_0d1fe5c4f166e8e2016b0e6ce13eac87d0812e72eb21d66381`; output `[function_call]` | **PASS.** The real model called `read_planning_section`. The arguments passed strict local contract and role validation and matched the expected `service_analysis` section. The Gateway executed the call against the verified synthetic Brief (result SHA-256 `8df1c511…1493`). |
| `planner_read_forced` / EXPLANATION | HTTP 200, 4,963 tokens, `req_17d3fbc183d348e28f4455bf4fcaa78d` | HTTP 200, tier `default`, 4,963 in / 397 out, `req_74c735e32b264133a2960d8eb2b293ad`, `resp_0d1fe5c4f166e8e2016b0e6ce5264887d0850767baef11dc26`; output `[reasoning, message]` | **STOPPED: `EXPLANATION_OUTPUT_INVALID`.** |
| `planner_read_auto` | NOT SENT | NOT SENT | NOT TESTED |

Usage: 2 of 4 Count and 2 of 4 Generation requests. Reserved: USD 0.02. Estimated token charge: **USD 0.00118090** (observed usage at Standard rates; the invoice is not verified). Under the stop rule, the 2 unused Count and 2 unused Generation slots are **not** used for a retry.

## 4. Root cause (confirmed from code)

`parse_explanation` in `src/ai_copilot/stage6_local_validation.py` required the response `output` to contain **exactly one** item (`len(output) != 1` → `EXPLANATION_OUTPUT_INVALID`). The model returned a `reasoning` item followed by one `message`. This is valid Responses API output, and `parse_selection` already skipped reasoning items. The Mock transports never emitted reasoning items, so the inconsistency was not caught offline.

Consequence: the model's explanation text **never reached** JSON parsing or `validate_tool_explanation`. Whether the explanation would have passed the source-fact check is therefore **unknown**. The raw response was not retained, by design.

## 5. Fix (offline)

- `parse_explanation` now ignores `reasoning` items. All remaining items must still be exactly one completed assistant message with one `output_text` part. All other rules are unchanged: an extra function call, two messages or an unknown item type are still rejected.
- New runner tests: reasoning items on both turns → full forced→auto PASS with item types recorded; an explanation with an extra function call, or with two messages, → `EXPLANATION_OUTPUT_INVALID` after 2+2 requests.
- Regression: `tests.test_stage6_live_budget tests.test_stage6_live_runner tests.test_stage6_local_validation tests.test_local_tool_contracts tests.test_local_tool_gateway tests.test_stage5_offline_tool_bridge tests.test_ai_copilot_provider tests.test_decision_controls tests.test_stage7_cloud_release tests.test_cloud_paths` → **72 PASS, 0 FAIL**. `git diff --check` PASS.

## 6. Acceptance status

| Item | Status |
|---|---|
| A. Forced Planner tool call (real model) | **PASS**: first real model-generated function call with valid arguments |
| C. Local Gateway execution from a real model call | **PASS** |
| D. Tool-result feedback, second-turn Count + Generation | **PASS** at the HTTP/Count level: `call_id`-linked `function_call_output` was accepted and the second turn completed |
| E. Source-verified post-tool explanation | **NOT VERIFIED**: blocked by the parser defect before content validation |
| B. Autonomous Planner selection | NOT TESTED |
| Buyer, what-if live | NOT TESTED (separate authorization) |

Stage 6 remains **BLOCKED**, but it has moved past the original failure: real-model tool calling, Gateway execution and result feedback now have live evidence.

## 7. Security and Git

Production defaults are unchanged (Fake provider, `AI_REAL_PROVIDER_ENABLED=False`, `REAL_PROVIDER_DISPATCH_LOCKED=True`, production `tools=[]` / `tool_choice=none`). There was no retry, no Cloud action and no business-data write. The evidence, the fix and this report were committed and pushed under the Owner's standing Git authorization.

## 8. Next Owner decision

Authorize Planner live tranche 2. It is the same tranche and limits (≤4 Count / ≤4 Generation, USD 0.10) with a new output file `evidence/STAGE6_PLANNER_TRANCHE_2.json`. This is a new test under a new authorization, not a retry from tranche 1's unused slots.
