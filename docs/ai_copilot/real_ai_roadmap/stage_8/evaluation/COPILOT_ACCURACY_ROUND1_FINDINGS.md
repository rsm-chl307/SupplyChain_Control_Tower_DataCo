# Copilot accuracy evaluation — Round 1 findings (stopped early)

Date: 2026-12-05 (UTC 15:39–15:57). App: Demo `d092f63` (main `99a10c2`) after the Owner's Reboot.
Bank: `COPILOT_ACCURACY_BANK_V1.json` (expected answers from engine outputs, no AI numbers).
Evidence: `../evidence/COPILOT_ACCURACY_PREFIX_RUN.json` (renamed from ROUND1 so the post-fix rounds keep the Round 1/2 names). Runner: `scripts/run_copilot_accuracy_evaluation.py`.

## Result

The runner stopped after 22 of 30 questions (three consecutive UI errors). Requests sent: 21, plus 1 earlier pilot, so
22 of the authorized 60. Upper-bound cost (reserve ceiling): US$0.46.

| Outcome | Count | Questions |
|---|---|---|
| Answered, correct | 5 | P08, P12, P18 (numbers), S01, S02 (declines) |
| Answered, wrong or incomplete | 5 | P07, P14, P17, P19 (and P20 timed out) |
| Failed closed | 10 | P01–P06, P09–P11, P13, P15, P16 |
| UI timeout or error | 3 | P20, S01, S02 |

Note: S01/S02 count as "correct" only because nothing was presented. They were not really answered.

## Root causes

| # | Symptom (reject ref) | Cause | Kind |
|---|---|---|---|
| 1 | `EX_FACT_COUNT_INVALID` (P01–P03, P05, P06, P16) | The v2 explanation validator allows 1–20 facts per answer. Listing 14–17 products with their values needs more. The cap predates the richer copilot brief (64 records per tool result). | Validation limit |
| 2 | Product questions answered from scenario totals (P16, P17, P19) | The model read `service_analysis`, which is scenario-level only. Product rows (fulfillment rate, ending backlog, inventory, unfulfilled quantity) are in `risk_analysis`, and nothing tells the model so. | Prompt / tool description |
| 3 | Plant questions answered from scenario totals (P13, P14, P15) | `capacity_analysis` has plant-week rows but no per-plant summary (bottleneck weeks, utilization over the horizon). Counting weeks or computing a plant's utilization is not a supported checked calculation. | Brief content |
| 4 | `EX_DEPTH_CONTENT_MISSING` (P09, P11, P13, P15) | The question is ANALYTICAL (risk or capacity section), which requires at least one INSIGHT segment; the model sent only FACT segments. | Prompt |
| 5 | `EX_FACT_NUMERIC_TYPE_MISMATCH` (P04) | The model copied a value as `1` where the source is `1.0` (or the reverse). The validator requires the exact JSON type. | Validation rule |
| 6 | P07 "highest risk" picked two products | The brief has no engine risk rank, so "highest" is undefined for the model. | Brief content |
| 7 | `EX_EXPLANATION_OUTPUT_INVALID` (P10) | The answer was not valid JSON for the schema. Single occurrence. | Model output |
| 8 | P20 and S01 timed out after 240 s; then the Copilot widgets were missing | Unknown. The app was healthy in a new session afterwards. The access window (session 3 was 5 minutes old) is not the cause. The runner saved no screenshot. | Unknown |
| 9 | Runner read captions and the Sources popover into `answer_text` | The extraction filter missed Streamlit caption elements. Scores are unaffected for numbers but would be wrong for declines. | Runner |

## Proposed fixes

| # | Fix | Needs Owner decision? |
|---|---|---|
| A | Runner: cut the answer at the legend line, save a screenshot and the page text on timeout, detect Streamlit exceptions. | No (test tooling) |
| B | Section guide in the prompt and tool description: product metrics are in `risk_analysis`, plant-week capacity is in `capacity_analysis`, scenario totals are in `service_analysis`/`inventory_analysis`. | No (prompt wording within the approved design) |
| C | Stronger prompt rule: ANALYTICAL answers must include at least one INSIGHT segment. | No (prompt wording) |
| D | Fact cap 20 → 64 (same as the per-result record cap). | Yes (validation limit) |
| E | Accept `1` vs `1.0` when the numbers are equal (the value check stays exact). | Yes (validation rule) |
| F | Add per-plant summary records (bottleneck weeks, utilization) from the engine's existing `plant_bottleneck_summary` (the Overview already shows them). | Yes (brief content) |
| G | Add the engine's risk rank to each `risk_detail` record. | Yes (brief content) |

After fixes: release, Owner Reboot, then the remaining evaluation. 38 requests are left of the 60 authorized, which is
fewer than two full rounds (60).

## Status (2026-12-05, after Round 1)

- A, B, C implemented (not yet committed or released): runner answer cut-off, timeout screenshots (`--snapshots`,
  outside `docs/`) and exception detection; section guide added to `PLANNER_ROUTING_INSTRUCTIONS` (also used by the
  Copilot Buyer); explicit INSIGHT rule in `EXPLANATION_V2_INSTRUCTIONS`. Tests: prompt, percentage, stage 6/7,
  record profile and structured answer files OK (77).
- D–G and the evaluation budget wait for the Owner.
- 2026-12-06: Owner approved D, E, F, G and a budget of 82 requests (ceiling about US$1.75). Implemented:
  D `MAX_V2_FACTS` = 64 in `structured_answer_check`; E equal numbers with another JSON type are accepted and the
  source value is kept (other values still checked exactly (`FACT_VALUE_MISMATCH`)); F `plant_summary` records
  (engine `plant_bottleneck_summary`, copilot profile only, capacity limit 64); G `Risk_Rank` on `risk_detail`.
  Tests: `CopilotRoundOneFixTests` (4) in `tests/test_copilot_record_profile.py`; the file passes 14/14.
