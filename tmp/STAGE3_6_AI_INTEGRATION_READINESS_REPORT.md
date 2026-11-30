# Stage 3.6 — AI Integration Readiness Assessment

## Recommendation

**READY WITH LIMITATIONS for further design only.** Local Real API observations support fixed-model Count, basic text Generation, strict Structured Output (Stage 3.3-E R2), and six harmless Dummy Function probes. They do not authorize production Tool Calling, P5 dispatch, or Cloud Real AI activation.

## Evidence classification

| Capability | Status | Basis |
|---|---|---|
| Planner and Buyer real input Count | Verified by Real API | Stage 3.1 Planner/Buyer evidence and reports; this stage added six exact tool-envelope Counts |
| Basic real text Generation | Verified by Real API | Stage 3.2 evidence/report |
| Full local strict Structured Output | Verified by Real API plus local validation | Stage 3.3-E R2 evidence/report; one Synthetic Planner response |
| Function-call output, names, parsed arguments, selection | Verified by Real API | Stage 3.4–3.5 six Count/Generation pairs, all observed PASS |
| No tool execution or side effects | Verified locally | Isolated probe imports no executor and only parses output; no function-result message was sent |
| Mock/Real Count separation, parser rejection, production guards | Verified by offline tests and source inspection | Pre-request 23 PASS; post-request 47 PASS plus five focused probe tests; separate Cloud/P5 guard suite result below |
| Statistical reliability, rich Planning-context reasoning, production tool integration | NOT TESTED | Six narrow dummy prompts, two repeats of one behavior, no actual function execution |

The official [Responses Create API reference](https://developers.openai.com/api/reference/resources/responses/methods/create) and [Input Token Count reference](https://developers.openai.com/api/reference/resources/responses/subresources/input_tokens/methods/count) support the tool and Count fields used here. The project fixed model `gpt-6-luna` was returned by all six live Generations; no model substitution occurred.

## Architecture fit and future design

The existing production Planner/Buyer request gate deliberately enforces `tools=[]` and `tool_choice=none`. Future Tool Calling would need a separately approved contract for allowed read-only functions, role-scoped argument validation, provenance, function-result handling, usage accounting across turns, and an explicit authorization gate. These are recommendations, not implemented capabilities. Preserve Planning Engine results as authoritative; model output must not recalculate KPIs or trigger purchase orders, allocation or other business writes. Prompt injection and cross-role data isolation need dedicated tests before any live integration.

## Request accounting and safety

Stage 3.4 made 2 Count + 2 Generation requests; Stage 3.5 made 4 Count + 4 Generation requests; Stage 3.6 made **zero** API requests. Total 6 Count and 6 Generation; no retry. All six Count values were under 8,000; all six actual output values were under 2,500. Combined actual usage: **1,248 input / 222 output / 1,470 total tokens**. Actual USD cost is unavailable and not estimated.

Files created: `tmp/run_stage3_4_5_tool_probe.py`, `tmp/test_stage3_4_5_tool_probe.py`, 12 sanitized per-case Evidence files, and these three reports. No production source or existing report was modified. Commands: `.venv312/bin/python -B -m py_compile tmp/run_stage3_4_5_tool_probe.py`; pre-request 23-test unittest command in Stage 3.4 report; local Credential Loader and request-shape preflight; `.venv312/bin/python -B -m tmp.run_stage3_4_5_tool_probe`; post-request `.venv312/bin/python -B -m unittest tests.test_real_token_count tests.test_real_basic_generation tests.test_real_structured_generation tests.test_response_validation_diagnostics tests.test_decision_controls tests.test_decision_prep tests.test_cloud_credential_provider -q` (47 PASS); `.venv312/bin/python -B -m unittest tmp.test_stage3_4_5_tool_probe -q` (5 PASS); `.venv312/bin/python -B -m unittest tests.test_ai_copilot_provider tests.test_stage6_cloud_provider tests.test_cloud_ai_service tests.test_p5_wp4_1_offline_dispatch -q` (30 PASS). Total observed offline executions: 23 pre-request + 47 post-request + 5 new focused + 30 Cloud/P5 guard tests, all PASS.

Repository baseline and final tracked state: `main`, HEAD `81ed8e24a4b0ff2a248f0858b9545bed54aa51f1`, 24 pre-existing tracked modifications. Original 72 untracked entries remained; the new files are in ignored `tmp/`. Production Fake Provider remains default; `AI_REAL_PROVIDER_ENABLED` default is False; `REAL_PROVIDER_DISPATCH_LOCKED=True`. No key was printed or persisted, no secret was changed, no function executed, no production dispatch, Commit, Push or deployment occurred.
