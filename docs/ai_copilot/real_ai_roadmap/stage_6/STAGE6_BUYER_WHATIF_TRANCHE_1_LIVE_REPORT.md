# Stage 6 — Buyer / What-if Live Tranche 1 and WP6-R7

Date: 2026-12-01. Executor: Claude. Real AI roadmap Stage 6. Follows [Planner tranche 3](STAGE6_PLANNER_TRANCHE_3_LIVE_REPORT.md).

## 1. Authorization and pre-checks

The Owner authorized the `buyer_and_whatif` tranche on 2026-12-01: at most 4 Count and 4 Generation requests, USD 0.10, no retry, stop at the first failure. The official price was rechecked immediately before the run and was unchanged: Standard input $0.10, cached input $0.01, cache write $0.125 and output $0.50 per 1M tokens. The Count endpoint is still documented as free.

## 2. Results

Evidence: [`evidence/STAGE6_BUYER_WHATIF_TRANCHE_1.json`](evidence/STAGE6_BUYER_WHATIF_TRANCHE_1.json). It contains no `sk-` marker, prompt, tool-result body or model text.

| Case / turn | Count | Generation | Local result |
|---|---|---|---|
| `buyer_inventory` / SELECTION (`auto`, full Buyer context) | 4,060 tokens, `req_215d82865859469380bef9d6417e9901` | 4,060 in / 48 out, `req_7605ea37997c4421b901a3cc1e3f02f6`, `resp_0c3969ecb858835d016b0e703c788087d0aca282cead825898`; output `[reasoning, function_call]` | **PASS**: the model autonomously selected `read_planning_section` / `inventory_analysis`. The Buyer role gate passed and the Gateway executed the call. |
| `buyer_inventory` / EXPLANATION | 4,278 tokens, `req_b0b16c2f0f1b450491f40eec264ac845` | 4,278 in / 560 out, `req_049bff6143cf45d798e7c3a7409ffa02`, `resp_0c3969ecb858835d016b0e703fccc487d08560241ca54ac870`; output `[reasoning, message]` | **STOPPED: `EXPLANATION_VALIDATION_FAILED`**. The JSON explanation was rejected by the exact-fact validator. |
| `planner_whatif` | NOT SENT | NOT SENT | NOT TESTED |

All responses had HTTP 200 and tier `default`. Usage: 2 of 4 Count and 2 of 4 Generation requests. Reserved USD 0.02. Estimated token charge **USD 0.00113780**. The unused slots were not used for a retry.

## 3. Analysis

`EXPLANATION_VALIDATION_FAILED` covers several rules: invalid JSON, summary length, any digit in the summary, more than 20 or zero facts, fact shape, duplicate facts, and facts not byte-identical to the source. The raw response was not retained, so the rule that fired is **unknown**. Offline inspection of the Baseline synthetic data found two plausible structural causes. Neither is proven.

1. **Digits in identifiers.** `inventory_analysis` contains string identifiers with digits (`Product Card Id` "P-1", `Plant_ID` "P-3", `Order_Date` "2017-01-08"). A Buyer answer to "what needs attention" naturally names the product or plant. The summary rule `re.search(r"\d", summary)` rejects any digit, including identifiers. The Planner service answers did not need identifiers.
2. **Numeric type.** Source values are floats (e.g., `Ending_Backlog` 6.0). `canonical_bytes` encodes `6` and `6.0` differently, so a fact quoting `6` for `6.0` is rejected as a mismatch even though the value is numerically identical.

A genuine misquotation by the model is also possible.

Offline fact counts: `inventory_analysis` has 20 facts (exactly the limit); `service_analysis` has 26.

## 4. WP6-R7 offline diagnostics (no rule change)

- `explanation_rejection_reasons()` in `src/ai_copilot/stage6_local_validation.py` classifies a rejected explanation into allowlisted rule identifiers: `JSON_INVALID`, `SHAPE_INVALID`, `SUMMARY_LENGTH_INVALID`, `SUMMARY_CONTAINS_DIGIT`, `FACT_COUNT_INVALID`, `FACT_SHAPE_INVALID`, `FACT_DUPLICATE`, `FACT_NUMERIC_TYPE_MISMATCH`, `FACT_VALUE_MISMATCH`, `FACT_SOURCE_NOT_FOUND`. It is diagnostic only. Acceptance is still decided solely by `validate_tool_explanation`, which is unchanged.
- `Stage6Rejected` carries `reasons`. The runner stores them as `safe_error_metadata.rejection_reasons`, filtered against the allowlist, and never stores text or values.
- Tests: a summary naming an identifier with digits → `SUMMARY_CONTAINS_DIGIT`; a float quoted as an integer → `FACT_NUMERIC_TYPE_MISMATCH`; a wrong value → `FACT_VALUE_MISMATCH`; none of the injected content appears in the metadata.
- Regression (11 modules, including `tests.test_stage4_local_e2e`): **91 PASS, 0 FAIL**. `git diff --check` PASS.

## 5. Owner decision required (explanation rule)

Both plausible causes come from the explanation validation rules, which are approved safety rules. Two options:

- **Option 1: diagnose first.** Rerun the same tranche with the WP6-R7 diagnostics (≤4/4, USD 0.10). If it fails again, the metadata shows which rule fired, and a rule decision follows from that evidence.
- **Option 2: refine the rules now, then rerun.** Both refinements keep the "no invented numbers" principle:
  - (a) numeric facts match when the values are numerically equal (`6` equals `6.0`). Type differences between int and float carry no business meaning here.
  - (b) the summary may contain digits only inside string identifiers that appear verbatim in the verified tool result (e.g., "P-1", "P-3"). Every other digit stays forbidden.

Recommendation: **Option 1.** It costs about USD 0.002 and avoids changing a safety rule without evidence. The refinements in Option 2 remain ready if the diagnostics point to them.

## 6. Cumulative status

| Item | Status |
|---|---|
| Planner forced / autonomous / Gateway / feedback / explanation | PASS |
| Buyer autonomous selection and role-gated Gateway execution | **PASS** |
| Buyer source-verified explanation | **FAIL (attempt 1)**: cause not yet identified |
| Bounded what-if live | NOT TESTED |

Stage 6 live spend so far (estimated): USD 0.00360590 + 0.00113780 = **USD 0.00474370**.

Production defaults are unchanged; there was no retry, no Cloud action and no business-data write.
