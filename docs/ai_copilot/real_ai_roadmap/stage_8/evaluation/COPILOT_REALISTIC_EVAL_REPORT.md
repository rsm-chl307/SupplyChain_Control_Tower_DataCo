# Copilot live evaluation on the realistic bank (coverage redesign Q10)

Date: 2026-12-10. App: Demo `49a5455` (main `c710765`; P1, P2 + Q12, option B, two decimals and P3) after the
Owner's Reboot. Owner-authorized: one run of the realistic bank. Bank: `COPILOT_REALISTIC_BANK_V1.json`, with 30
conversations of 3 turns each, so 90 questions (15 Planner and 15 Buyer conversations; 15 zh-TW and 15 en).
Runner: `scripts/run_copilot_realistic_evaluation.py`. It uses a fresh browser session per conversation, the
default scenario (Baseline) and the extended demo. Evidence, with a grade for every turn:
`../evidence/COPILOT_REALISTIC_EVAL_AFTER.json`.

**Grading.** The bank has no precomputed answers. Two grader agents reviewed every turn, one for the Planner half
and one for the Buyer half. They checked each answer against the Planning Engine outputs for the extended demo,
and re-ran the engine's what-if for the simulation questions. Follow-up turns were judged in the context of their
conversation. Claude spot-checked three of the WRONG verdicts (RP07.2, RB01.1, RP10.2) against the engine; all
three were confirmed.

## Result: the Q10 bar is not met

| Q10 criterion | Target | Result |
|---|---|---|
| Correct answers | ≥ 85 % | **53 %** (44 of the 83 scorable turns); 67 % counting partial answers |
| Wrong numbers shown | 0 | **7 turns** |
| Cost per question | ≤ 2× baseline | The app does not show cost. The baseline is the Owner's reading before the run: 293 requests and US$0.42 in total. Comparison: the Owner's provider reading after the run. |

| Verdict | Turns |
|---|---|
| CORRECT | 44 |
| PARTIAL | 12 |
| WRONG_DECLINE (refused, or said the data was missing, but the plan has it) | 16 |
| WRONG | 11 |
| UNSCORABLE (the runner did not capture the text; see below) | 7 |

Other figures:
- **Outcomes.** 84 turns were answered and 6 failed closed: 5 `EX_DERIVED_NUMBER_UNVERIFIED` and 1 `EX_REAL_DATA_CLAIM`.
- **Partial answers.** 7 answers had the tool-limit note and 4 had dropped segments.
- **Latency.** Mean 29.6 s, maximum 93.9 s, with no timeouts.
- **Requests.** 90, with an upper bound of US$3.60 at the per-question ceiling. Actual spend is in the provider dashboard.

**Handled well:**
- Supplier, lead time, cost and price questions were declined correctly (RB14.1, RB15.2).
- Plain status, KPI and ranking questions were accurate, as were product-level questions about values in the
  Brief.
- History-based references resolved correctly in most conversations, for example RP01.2/3 and RB02.2/3.

## Failure patterns

1. **Numbers attached to the wrong entity (7 turns with wrong numbers).** The segment check verifies that every
   number equals a fact cited in the same segment. It does not check that the sentence attaches the number to
   the right product, week or plant. Examples:
   - RP07.2 gives Hiking Boot's fulfillment as 34.35 %; that is Running Shorts' value, and the true value is 28.63 %.
   - RB01.1 calls the sum of 5 of P1's 7 backlog rows "P1's total": 397.48, against a true 449.48.
   - RP10.2 names the second-lowest week as the lowest. The truncated or ordered rows hid the lowest week.
   - RP11.2 uses backlog served as a stand-in for backlog level.
   - RB03.2 answers an opening-stock question with late weeks.
   - RP08.2 and RP08.3 present the scenario-wide bottleneck count as if it belonged to one plant-week.
2. **The data is said to be missing, but the plan has it (16 turns).** Examples:
   - Plant-week utilization: pool records have no utilization field (RP03.1).
   - Product-to-plant mapping (RP10.3).
   - Product-level allocation in a plant-week (RP04.3).
   - Weekly product inventory and backlog (RB07.2, RB08.1, RB09.x, RP11.1). Most product-week rows are not in
     the Brief: 24 of 385 inventory rows are kept, even with option B.

   Three answerable questions failed closed with `EX_DERIVED_NUMBER_UNVERIFIED`, because the answer needed more
   than one allowed calculation (RP06.1, RB05.2, RB06.3).
3. **What-if follow-ups.**
   - RP09.2 treats a follow-up to a +20 % demand what-if as a forecast and refuses it.
   - RP09.3 runs "P1 −10 % at the same time" with demand ×1.0 instead of ×1.2.
   - RP08.x does not see that P3 becomes the bottleneck when P3 capacity is cut (7 and 14 short weeks). The answer
     cites scenario totals instead.
4. **Declines that point to no nearby data** (RB06.1, RB13.1, RB12.x). RP13.1 ("can I trust this data")
   failed closed on the real-data rule although the data-quality status is READY.
5. **Runner gap (7 turns unscorable).** When the app shows a short answer without segments, such as a decline,
   it renders it with `st.text`. The runner read only markdown, so these answers were not captured. All 7 are
   out-of-scope questions (cost, forecast, lead time, dollar value), answered in 6–9 s without planning data.
   They were probably correct declines but are not counted. The runner now also reads `st.text`.

## Fixed during this evaluation (uncommitted; not deployed)

- **Product and plant names next to Chinese text.** `PLT-1有…` was shown untranslated because `\b` does not match
  between a digit and a CJK character. `_ALIAS_TOKEN` now uses ASCII boundaries. Test:
  `test_copilot_coverage_p3.AliasNextToChineseTests`.
- **Runner.** It now captures `st.text` answers and filters the fixed captions.

## Options for the Owner (not implemented)

| Pattern | Option | Effect | Cost / impact |
|---|---|---|---|
| 1 Wrong entity | Bind each number to its fact: in FACT segments, a number must sit next to the entity named by its cited record (product, plant, week), or the segment is dropped | Removes most wrong-number cases | Medium: validator change; more PARTIAL answers |
| 1 Wrong entity | Forbid numbers in INSIGHT segments (interpretation only restates facts) | Removes RP07.2-type cases | Small; answers lose some detail |
| 2 Missing data | Truncation option C: a verified backend query path over the full Planning results | Answers product-week, plant-week and mapping questions | Large; architecture change |
| 2 Missing data | Add the existing pool utilization (Allocated / Available) and the product-to-plant mapping to the Copilot Brief | Fixes RP03.1 and RP10.3 types | Small; Brief contract addition |
| 3 What-if | Put the last what-if parameters in the history summary; add the per-plant shortage summary to what-if results | Fixes RP09.3 and RP08.x types | Small–medium |
| 2 Fail-closed | Allow two chained calculations | Fixes some `EX_DERIVED_NUMBER_UNVERIFIED` cases | Medium; weaker check |
