# Stage 3.5 — Local Tool Calling Reliability and Edge Cases

## Scope and method

This stage used the four remaining authorized Count/Generation pairs, following Stage 3.4's two pairs. All requests used fixed `gpt-6-luna`, no fallback, local-only synthetic Planner/Buyer context identity, harmless Dummy Function schemas, 8,000 input and 2,500 output caps, no automatic retry and no function execution. Each Generation had its own immediately preceding exact Count. Full request and Count projection fingerprints, Count ID binding, model, HTTP status, response status, usage arithmetic and argument JSON Schema were checked. Cases 3 and 6 had identical request fingerprints, but separate fresh Count evidence.

| Case | Expected / actual behavior | Function and parsed arguments | Count → Generation IDs | Response ID | Count / actual input / output / total | Result |
|---|---|---|---|---|---|---|
| 3 auto useful | Call product tool; called | `dummy_product_risk` `{product_id: DEMO-PRODUCT}` | `req_cae0b8bd9eba4712b890606a8e1ea012` → `req_e622f4303e6d4624bbd7c85b4f78381b` | `resp_0c1423df7fe7d7c1016b0d8048584087d0b89fb5b29ed9d518` | 214 / 214 / 42 / 256 | PASS |
| 4 auto no need | No call; short text returned | none; no arguments | `req_1d14902cf97b412b9d83effd12c2a62b` → `req_97a112320faf4618ae4f1b00c2a3dee5` | `resp_0a2f3b84c2802169016b0d804a347887d0aa998bb063243a4d` | 208 / 208 / 19 / 227 | PASS |
| 5 missing identifier | Ask for identifier without inventing arguments; text returned and no call | none; no arguments | `req_101aa5cf855a452292bb50b80d4d59d0` → `req_f8188c682c0349b29946ae7ef7395665` | `resp_048062af8b4d4fca016b0d804bcfa087d0b86c701bc2ff9f42` | 220 / 220 / 34 / 254 | PASS for no call; wording not retained for semantic review |
| 6 repeat case 3 | Call product tool again; called | `dummy_product_risk` `{product_id: DEMO-PRODUCT}` | `req_c0350c39a3c04adab48c37a75e41c726` → `req_b49efc6ee58045c7aeae5a2c21219c26` | `resp_0ecb88231613ad8b016b0d804daaf887d0843bef568166781f` | 214 / 214 / 40 / 254 | PASS |

Evidence paths: `tmp/STAGE3_4_5_CASE{3,4,5,6}_COUNT_EVIDENCE.json` and matching `_GENERATION_EVIDENCE.json`. Each record has source `REAL_API` or `REAL_API_TOOL_PROBE`, HTTP 200, request/response IDs, SHA-256 bindings and actual usage. No raw model response, credential, authorization header or full request payload was persisted.

## Observations and limits

Four fresh Count and four Generation requests were made in this stage; six of each across Stages 3.4–3.5. No request failed or was retried. Stage 3.5 actual usage: 856 input and 135 output tokens. Combined actual usage: 1,248 input, 222 output, 1,470 total. All six Count values equaled the corresponding actual input usage. USD cost is unavailable; no price was invented.

The repeat observed the same tool name and arguments twice. This is a very small sample and does **not** prove deterministic or statistical reliability. Case 5 proves absence of a call and invented argument; the raw assistant text was deliberately not stored, so exact wording is not assessed. The transmitted context contained validated synthetic Planning run, scenario, role and context IDs, but not full Planning sections. These probes do not establish correct behavior over rich Planner/Buyer facts or actual business operations.

Tests: five new isolated parser/request tests passed after the API requests; 47 related offline regression tests passed. Cloud/P5 safety regression is reported in Stage 3.6. No production tool path was enabled, no function was executed, and no Commit, Push or deployment occurred.
