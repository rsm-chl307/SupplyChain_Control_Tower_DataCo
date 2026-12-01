# Stage 6 — Planner Live Tranche 2 and WP6-R6

Date: 2026-12-01. Executor: Claude. Real AI roadmap Stage 6. Follows [tranche 1](STAGE6_PLANNER_TRANCHE_1_LIVE_REPORT.md).

## 1. Authorization and pre-checks

The Owner authorized tranche 2 on 2026-12-01: `planner_tool_calling`, at most 4 Count and 4 Generation requests, USD 0.10, no retry, stop at the first failure. The official price was rechecked immediately before the run ([model page](https://developers.openai.com/api/docs/models/gpt-6-luna)): Standard input $0.10, cached input $0.01, cache write $0.125 and output $0.50 per 1M tokens. These are unchanged from tranche 1. The Count endpoint is still documented as free.

## 2. Results

Evidence: [`evidence/STAGE6_PLANNER_TRANCHE_2.json`](evidence/STAGE6_PLANNER_TRANCHE_2.json). It contains no `sk-` marker, prompt, tool-result body or model text.

| Case / turn | Count | Generation | Local result |
|---|---|---|---|
| `planner_read_forced` / SELECTION | 4,746 tokens, `req_617caf3bfe5248b2a0cb01bb2ee0cee7` | 4,746 in / 21 out, `req_dc19df1a93604eae8b16e90169e459e2`, `resp_09c00af7c8a2c4fd016b0e6e6b0f5087d0b59313a62f9feb18`; output `[function_call]` | **PASS**: `read_planning_section` / `service_analysis`; Gateway executed |
| `planner_read_forced` / EXPLANATION | 4,955 tokens, `req_a13b24d5e05a4fa18e4c566c1ca6d3fc` | 4,955 in / 608 out, `req_5c53c230f3054c58a3abbf365a2685b4`, `resp_09c00af7c8a2c4fd016b0e6e6fabf487d0b2d91655140752fe`; output `[reasoning, message]` | **PASS (VALIDATED)**: the strict JSON explanation contained 12 facts. Every fact matched the verified tool result exactly, and the summary contained no numbers. |
| `planner_read_auto` / SELECTION | 522 tokens, `req_029e842fc7ac4f6d8b852dbd3fcaf7fa` | 522 in / 82 out, `req_fd4b5fccf0a74dfca91432bdb01911e2`, `resp_0b191028ee3fbfc2016b0e6e767bd487d0b11c479cc2bdae9c`; output `[reasoning, function_call]` | **STOPPED: `UNEXPECTED_TOOL_NAME`**. The model autonomously made a function call that passed registry, schema and role validation, but the tool was not `read_planning_section`. No Gateway execution and no second turn. |

All responses had HTTP 200 and tier `default`. Usage: 3 of 4 Count and 3 of 4 Generation requests. Reserved USD 0.03. Estimated token charge **USD 0.00137780** (not an invoice). The unused slot was not used for a retry.

The auto selection input is 522 tokens, compared with roughly 4,750 for the forced case, because the routing context carries only identity and source references. This confirms that no KPI values reached the autonomous selection prompt.

## 3. Analysis of the auto stop

- The runner did not record **which** registered tool was selected, because it stopped before writing tool metadata. Only two other Planner tools exist: `inspect_synthetic_scenario` and `simulate_synthetic_what_if`.
- `inspect_synthetic_scenario(scenario="Baseline", section="service_analysis")` returns the same source-verified Baseline service section as `read_planning_section`. The previous descriptions ("Read a bounded section of an issued synthetic Planning Brief" and "Inspect an already published scenario in the same … Run") did not say which tool covers the active scenario. The diagnosis had listed this overlap as a conditional fix.
- Which tool was chosen, and whether the choice was functionally equivalent, is **not known**. No inference is made beyond this.

## 4. WP6-R6 offline fix

| Change | File |
|---|---|
| The selected registered tool name (`selected_tool_name`) is recorded right after parsing, before the expected-tool gate. Argument values are still never persisted. | `scripts/run_stage6_live_validation.py` |
| New tranche `planner_autonomous` (the auto case only; 2 Count / 2 Generation) so that the passed forced case is not rerun | `scripts/run_stage6_live_validation.py` |
| Tool descriptions disambiguated: `read_planning_section` = authoritative facts of the **active** scenario; `inspect_synthetic_scenario` = a **different** published scenario for comparison, pointing to `read_planning_section` for the active one; `simulate_synthetic_what_if` = only when a what-if is requested. Schemas, roles, bounds and Gateway behaviour are unchanged. | `src/ai_copilot/local_tool_contracts.py` |
| Tests: description contract; selected-tool name recorded on wrong-tool stop; autonomous-only tranche | `tests/test_local_tool_contracts.py`, `tests/test_stage6_live_runner.py` |

The acceptance criterion was **not** broadened: the auto case still requires `read_planning_section` / `service_analysis`.

The forced PASS evidence was produced with the previous descriptions. Forced `tool_choice` selects the function directly, so the description change does not affect the validity of that evidence. The tool definitions are part of every request, however, so all future request fingerprints differ and need a fresh Count.

Tests: the targeted 10-module set passed **74 PASS, 0 FAIL**; `tests.test_stage5_copilot_product_ui` passed **5 PASS, 0 FAIL**; `git diff --check` PASS.

## 5. Acceptance status (cumulative)

| Item | Status | Evidence |
|---|---|---|
| A. Forced Planner tool call | **PASS** | tranche 1 and tranche 2 |
| C. Gateway execution from a real model call | **PASS** | tranche 1 and tranche 2 |
| D. Tool-result feedback and second turn | **PASS** | tranche 2 |
| E. Source-verified post-tool explanation | **PASS** | tranche 2: 12 exact facts, no numbers in the summary |
| B. Autonomous Planner selection | **FAIL (attempt 1)**: a non-expected registered tool | tranche 2 |
| Buyer and what-if live | NOT TESTED | — |

Cumulative Stage 6 estimated token charge: USD 0.00064410 + 0.00118090 + 0.00137780 = **USD 0.00320280**.

Stage 6 remains **BLOCKED** on autonomous selection, Buyer and what-if.

## 6. Next Owner decision

Authorize tranche 3: `planner_autonomous`, at most 2 Count and 2 Generation requests, USD 0.05, output `evidence/STAGE6_PLANNER_TRANCHE_3.json`. If the model again selects a different tool, `selected_tool_name` will identify it. The Owner can then decide whether a functionally equivalent source-backed tool should count as a pass. That would be an acceptance-rule change, and it is not made here.
