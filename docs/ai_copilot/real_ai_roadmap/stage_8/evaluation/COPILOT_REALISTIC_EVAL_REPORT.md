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

## Re-run after the live-evaluation fixes (2026-12-10)

App: Demo `28cca83` (main `5532434`: C1 full Brief and code-side sort, plant-week and product-plant data, what-if
plant impact and history, number-entity binding, CJK alias display), after the Owner's Reboot. Owner-authorized: one
full run of the same 90 questions. Evidence with a grade for every turn:
`../evidence/COPILOT_REALISTIC_EVAL_AFTER_FIXES.json`. Grading used the same method: two new grader agents, and
Claude checked the one wrong-number verdict (RB05.1) against the engine.

| Q10 criterion | Target | First run | Re-run |
|---|---|---|---|
| Correct answers (of scorable turns) | ≥ 85 % | 53 % (44 / 83) | **62.5 %** (55 / 88) |
| Correct or partial | — | 67 % | 81 % |
| Wrong numbers shown | 0 | 7 turns | **1 turn** (RB05.1) |
| Cost per question | ≤ 2× baseline | ~US$0.0019 / question | Owner reading pending |

| Verdict | First run | Re-run |
|---|---|---|
| CORRECT | 44 | 55 |
| PARTIAL | 12 | 16 |
| WRONG_DECLINE | 16 | 15 |
| WRONG | 11 | 2 |
| UNSCORABLE | 7 | 2 (RB10.2–.3: browser timeouts after a 135 s turn) |

Outcomes: 83 answered, 5 failed closed and 2 UI errors. Latency: mean 29.6 s, maximum 135.4 s.

**What the fixes changed.**
- Six of the seven earlier wrong-number turns are now correct (RP07.2, RP08.2, RP08.3, RP11.2, RB01.1) or partial
  (RB03.2). RP10.2 is now a wrong decline; see below.
- The what-if plant impact now shows P3 becoming a bottleneck (RP08.x).
- Fixes overall: 21 turns are newly correct. 10 turns that were correct before are not correct now.
  - 4 of these are fixable defects, described below: RB05.1, RB05.3, RB11.1 and the RP03 utilization declines.
  - RB10.2 lost its answer to a UI timeout.
  - The rest are near the PARTIAL boundary and differ between the two runs' graders (RP02.2, RP05.2, RP12.1).

**Defects found and fixed after the run (not yet released):**
- **RB05.1, wrong number.** A "respectively" list swapped two products' values. The entity check only tested that
  each number's product was named somewhere in the clause.
  - It now also checks the order: when a clause lists as many products as it has product-bound numbers, the i-th
    number must belong to the i-th product.
  - This applies when the list is in the previous sentence too ("Their ending inventory is respectively …").
  - Product names that contain digits ("Daypack 20L") are no longer read as numbers.
- **RP03.1–.3 and RP10.2, wrong declines.** The model sorted `capacity_analysis` by `Capacity_Utilization`. Only the
  three plant totals have that field, so it concluded there was no weekly data. The tool description now says
  weekly ranking uses `Plant_Week_Capacity_Utilization` or `Unmet_Workload`.
- **RB11.1, failed closed with `ARGUMENTS_SCHEMA_INVALID`.**
  - The C1 argument check rejected `sort_order` without `sort_by`, which strict function calling makes the model fill.
  - `sort_order` without `sort_by` is now ignored.
  - An out-of-range `limit` falls back to the default or to 64.
  - An unknown `sort_by` returns NOT_AVAILABLE `SORT_FIELD_UNAVAILABLE` instead of failing the question.
- **RB05.3, failed closed with `TOOL_TIMEOUT`.**
  - Comparing against another scenario builds that scenario's full Brief: about 7–9 s locally, more on Cloud,
    against the 20 s tool limit.
  - Validated Briefs of other scenarios are now cached per harness and Run, and are still re-verified on every read.
  - A build that outlives the timeout still fills the cache.
  - The first comparison in a session can still be slow on Cloud.

**Still open (not fixed):**
- Wrong declines where the data exists but the model did not read it:
  - product-week rows (RB08.1, RB08.3, RB09.1);
  - what-if for demand changes (RP09.1–.2, RB06.1: the what-if tool exists, but the model answered "no forecast");
  - in-week allocation order (RP04.3).
- Combined what-if follow-ups ("+20 % demand and P1 −10 % at the same time", RP09.3) are run with only one of the two
  changes.
- RP05.1: an interpretation sentence ("week-to-week mismatch rather than capacity") was misleading. Interpretation
  sentences are labelled as AI opinion and are not checked against the data.
- RB13.1: the Brief does not expose which order statuses are excluded (CANCELED, SUSPECTED_FRAUD). Exposing them is a
  data-scope decision for the Owner.

## Re-run of the 18 conversations below the bar (2026-12-10)

App: Demo `7c720ad` (main `0619972`): the open wrong-decline fixes plus the follow-up fixes after the 90-question
re-run, after the Owner's Reboot. Owner-authorized: re-run of the 18 conversations that had a turn below the bar
(54 questions; Owner preference: re-run failing items first). Evidence with grades:
`../evidence/COPILOT_REALISTIC_EVAL_RERUN18.json`. Grading: two new grader agents checked every number against the
engine and re-ran the what-ifs. Claude checked the one wrong-number turn (RP09.3).

| Same 54 turns | Previous run | This run |
|---|---|---|
| CORRECT | 19 | **38** |
| PARTIAL | 16 | 10 |
| WRONG_DECLINE | 15 | 4 |
| WRONG | 2 | 2 |
| UNSCORABLE | 2 | 0 |

Outcomes: 51 answered and 3 failed closed (RP02.2 and RP05.3 `EX_DERIVED_NUMBER_UNVERIFIED`, RP10.2
`EX_UNVERIFIED_IDENTIFIER`). There were no UI errors. 21 turns became correct and 2 that were correct are not now
(RP05.3, RB09.2).

**Estimate for the whole bank.** Here the 36 turns not re-run keep their CORRECT grade from the previous run. The
result is 74 / 90 correct (**82 %**), 93 % correct or partial, and **1 wrong-number turn** (RP09.3). This is an
estimate: those 36 turns were not run again on the new version. The Q10 bar (≥ 85 % correct, 0 wrong numbers) is
close but not met.

**Fixed by the release (verified in this run):**
- product-week data: RB08.1–.3, RP04.3;
- weekly trends: RB09.1, RP11.1;
- hypothetical demand as a what-if: RP09.1–.2, RB06.1;
- weekly utilization ranking: RP03.1–.3;
- respectively order: RB03.x, with no swapped values;
- scenario comparison: RB05.3, with no timeout.

**Remaining issues:**
- **RP09.3, wrong number.** The what-if `PLANT_WEEK_CONSTRAINT` record carries the scenario-wide
  `Bottleneck_Plant_Weeks` (27) next to `Plant_ID` PLT-1, and the answer presented 27 as P1's count (P1 has 15).
  Proposed fix: move the scenario-wide count to the scenario KPI record, so a plant record carries only that
  plant's values. P1's own count is in its `PLANT_IMPACT` record.
- **RB05.1, misleading.** It says that no Baseline-healthy item runs out in Demand_Surge, judging by stock at the
  end of the horizon. Two items have in-week shortfalls. This is an interpretation sentence, which is not checked
  against the data.
- **Withheld by the number check:** RP02.2, RP05.3, RP10.2. The rejected drafts are not captured, so the cause is
  unknown.
- **Partial:**
  - recommendation questions answered without a recommendation (RP12.1);
  - lists cut short (RB09.2);
  - "this week" read as the first plan week (RB11.1);
  - RB06.2 shows only the partial-answer caption, with no text.

## Re-run of the 11 conversations still below the bar (2026-12-10)

App: Demo `fc32018` (main `26ab54e`), which adds the RP09.3 fix (scenario-wide bottleneck count moved to the
scenario KPI records) and the Secrets fix, after the Owner's Reboot. Owner-authorized re-run of the 11 conversations
that had a turn below the bar (33 questions). Evidence with grades:
`../evidence/COPILOT_REALISTIC_EVAL_RERUN11.json`. Grading: two new grader agents checked every number and re-ran
the what-ifs.

| Same 33 turns | Previous run | This run |
|---|---|---|
| CORRECT | 17 | 19 |
| PARTIAL | 10 | 8 |
| WRONG_DECLINE | 4 | 5 |
| WRONG | 2 | 1 |
| Wrong-number turns | 1 (RP09.3) | **0** |

Outcomes: 29 answered and 4 failed closed:
- RP02.2, RB05.2 and RB11.1 with `EX_DERIVED_NUMBER_UNVERIFIED`;
- RB03.1 with `EX_METRIC_SUBSTITUTION`.

**Estimate for the whole bank** (each turn takes its grade from the latest run that included it): **76 / 90 correct
(84.4 %)**, 93 % correct or partial, and **0 wrong-number turns**. This is still an estimate: the turns were graded
in different runs.

**Fixed (verified):** RP09.3 now gives 27 as the scenario-wide count, and P1's own count is 15. Also RP05.1, RP05.3,
RP10.2 and RB12.1.

**Run-to-run variation.**
- Several turns changed grade between runs with no relevant code change:
  - RP12.3 and RB09.3 went from correct to partial;
  - RB03.1, RB05.2, RB09.2 and RB11.1 went from partial to failed closed or limit-only.
- The ~85 % level is therefore within run-to-run noise. A single run does not show reliably whether the bar is met.

**Remaining issues:**
- **Withheld by the checks.** 4 of the 5 wrong declines were withheld, not missing data:
  - `EX_DERIVED_NUMBER_UNVERIFIED` (3 turns): the rejected drafts are not captured, so the cause cannot be seen.
  - RB03.1 `EX_METRIC_SUBSTITUTION`: "fill rate" is defined as RELATED to `Demand_Fulfillment_Rate` (Owner
    decision 2026-12-02), so an answer that states it without disclosure is rejected.
- **RB05.1, misleading interpretation.** "No Baseline-healthy item runs out in Demand_Surge" is judged by end stock;
  two items have in-week shortfalls. Interpretation sentences are not checked.
- **Partial:**
  - recommendation questions answered without a recommendation (RP12.1, RP12.3);
  - answers that widen the scope after an earlier turn failed (RB03.2);
  - RB09.2 returned only the tool-limit notice.

## Re-run of the 9 conversations below the bar, debug mode (2026-12-11)

**Setup.** Demo `5e88e72`: fill rate option C, plus rejected-draft diagnostics. Runner flag `--debug-drafts`.
Conversations RP02, RP05, RP12, RB03, RB05, RB06, RB09, RB11 and RB12: 27 turns, upper bound US$1.08.
Evidence: `../evidence/COPILOT_REALISTIC_EVAL_RERUN9_DEBUG.json`, with grades. Two graders checked the answers
against engine truth and local what-if runs.

**Outcome.**

- Outcomes: 25 ANSWERED, 1 FAIL_CLOSED (previously 4), 1 OUTPUT_LIMIT.
- Grades: 15 CORRECT (previously 13 of these 27), 8 PARTIAL, 1 WRONG, 3 WRONG_DECLINE.
- Wrong-number turns: 0.
- **Estimated bank total: 78/90 correct (86.7%)**, previously 76/90. Run-to-run noise is about ±5 turns.

| Turn | Before → now | Note |
|---|---|---|
| RB03.1 fill rate | WRONG_DECLINE → CORRECT | Uses In_Week_Fill_Rate; all 10 products and both rates are right. |
| RP12.1 / RP12.2 | PARTIAL → CORRECT | They now recommend, and the numbers are right. |
| RP02.2 | WRONG_DECLINE → PARTIAL | Answers with in-week fill (87.11%) and backlog, but says the on-time shortfall is unavailable. The plan has it: 989.65. |
| RB11.1 | WRONG_DECLINE → PARTIAL | No longer fail-closed. The advice ignores the At Risk ranking. |
| RB05.2 | WRONG_DECLINE (same) | See the debug finding below. |
| RB09.2 | PARTIAL → WRONG_DECLINE | OUTPUT_LIMIT_EXCEEDED: the provider response body was over 128 KB. The cause cannot be seen without server logs. |
| RB05.1 | WRONG (same) | "None of the Healthy items runs out." This is misleading: in Demand_Surge, Trekking Poles and Sports Cap become At Risk with 20.9 and 9.6 units short in-week. Interpretation sentences are not checked. |

**Debug-view finding (RB05.2), fixed on main.**

- **Attempt 1** cited the wrong records for Sports Cap (Yoga Mat and Cooler Box), so the refusal was correct.
- **Attempt 2** wrote "20.9 + 9.6 = 30.5", citing both values correctly, and was still refused. The cause was
  that `Current_Demand_Unfulfilled_Qty`, the product horizon total on `risk_detail`, was missing from the metric
  catalog, so it was left out of the arithmetic checks.
- **Fix:** added it to the catalog, with a regression test.
- **Scan:** a check of every numeric field in the Copilot tool results found no other quantity field missing.
  Rank, row counts and configuration steps are excluded on purpose.
- **Status:** not yet released.

**Still open.**

- Answers say a value is "not available" when the plan has it (RP02.2 on-time shortfall; RB03.2
  Opening_Inventory_Qty).
- Interpretation sentences are not checked (RB05.1).
- A unit was mislabelled: EqWU workload written as "件" (RB06.1).
- Product-level detail is missing (RB06.2, RB09.3).
- The PARTIAL banner shows "missing interpretation" even when an interpretation is present (RB06.2, RB06.3).
- RB09.2 output limit.

## Re-run of RP02, RB03, RB06 after the class 1 and class 3 fixes (2026-12-11)

**Setup.** Demo `0a2cddf`, debug mode, 9 turns, upper bound US$0.36.
Evidence: `../evidence/COPILOT_REALISTIC_EVAL_RERUN3_C13.json`, with grades and a cause for every turn below
CORRECT. Numbers were checked against the engine and against the earlier gateway what-if checks.

**Outcome.**

- Outcomes: 8 ANSWERED, 1 FAIL_CLOSED.
- Grades: 7 CORRECT (previously 5 of these 9), 1 PARTIAL, 1 WRONG_DECLINE.
- Wrong-number turns: 0.
- **Estimated bank total: 80/90 (88.9%)**, previously 78/90.

| Turn | Before → now | Cause |
|---|---|---|
| RP02.2 | PARTIAL → CORRECT | Class 1 field: on-time shortfall 989.65. |
| RB03.2 | WRONG_DECLINE → CORRECT | Class 1 field: opening inventory 0 for 4 products. |
| RB06.1 | PARTIAL → CORRECT | Class 3 check: workload now written as EqWU, not 件. |
| RB03.3 | CORRECT → WRONG_DECLINE | See below. |
| RB06.2 | PARTIAL (same) | The what-if result has no per-week product shortfalls, so "which run short first" cannot be answered from it. The PARTIAL banner wrongly says the interpretation is missing. |

**RB03.3, cause from the rejected drafts.**

- **Attempt 1** wrote "the four products" while citing 8 records: an inventory row and a product-plant row for
  each product. Only counts of records could be verified, so 4 failed. This was a validator gap.
  - **Fixed after the run on main:** counts of distinct products, plants and weeks among the cited records are
    now allowed, with a test. Not yet released.
- **Attempt 2** wrote "zero-opening-inventory" without citing the opening inventory. Refusing it was correct.
- The content of both drafts was right: 2 products in P1 and 2 in P2.

**Error causes still open.**

- What-if results lack per-week product shortfalls (RB06.2).
- The PARTIAL banner text is wrong when an interpretation is present.

## Re-run of RB03 and RB05 on the chat-room release (2026-12-11)

**Setup.** Demo `84685d2`: chat room, item A term options, distinct counts. Debug mode, 6 turns, upper bound
US$0.24. Evidence: `../evidence/COPILOT_REALISTIC_EVAL_RERUN2_CHAT.json`, with grades and causes.

**Outcome.**

- 6 ANSWERED, 0 FAIL_CLOSED.
- 5 CORRECT (previously 3 of these 6), 1 WRONG. Wrong-number turns: 0.
- **Estimated bank total: 82/90 (91.1%)**, previously 80/90.
- The runner worked on the chat-room UI. The term options appeared for RB03.1 (fill rate) and RB05.1 (out of
  stock), and the runner took the default, "both".

| Turn | Before → now | Cause |
|---|---|---|
| RB03.3 | WRONG_DECLINE → CORRECT | The distinct-count fix: 7 from P1 and 3 from P2. |
| RB05.2 | WRONG_DECLINE → CORRECT | The catalog fix: 20.9 + 9.6 = 30.5. |
| RB05.1 | WRONG (same) | See below. |

**RB05.1, cause.**

- The answer says that, under both meanings of out of stock, no Baseline-healthy item runs out in Demand_Surge.
- It cites Sports Cap's Demand_Surge in-week shortfall of **9.6** (source [20]), yet writes that these items have no
  undelivered in-week demand.
- The claim is a negation without a number, so the number check cannot see it. The model also never read Trekking
  Poles for Demand_Surge.
- Defining the term (item A) does not prevent a sentence that contradicts its own cited data.
- **Proposed (needs Owner approval):** reject a segment that makes a "none / no / 沒有" claim while it cites a
  value above 0 of a shortfall field (undelivered, backlog, unmet, lost sales), unless that value is written in
  the segment.


## Re-run of RP12, RB05, RB06, RB09 and RB11 after items 1–5 (2026-12-12)

**Setup.**

- Demo `32da9b3`: negation check, what-if product shortfalls, product timeline, decisive recommendations,
  partial-note fix.
- Debug mode, 15 turns, upper bound US$0.60. Run authorized by the Owner after the Reboot.
- Evidence: `../evidence/COPILOT_REALISTIC_EVAL_RERUN3_ITEMS15.json`, with grades.
- Numbers were checked against the engine and against a local gateway what-if (P1, demand ×1.15, capacity ×1).

**Outcome.**

- Outcomes: 14 ANSWERED, 1 FAIL_CLOSED.
- Grades: 12 CORRECT (previously 9 of these 15), 2 PARTIAL, 1 WRONG_DECLINE, 0 WRONG.
- Wrong-number turns: 0.
- **Estimated bank total: 85/90 (94.4%)**, previously 82/90. Run-to-run noise is about ±5 turns.

| Turn | Before → now | Cause |
|---|---|---|
| RB06.2 | PARTIAL → CORRECT | Item B. First what-if shortfalls on 2017-01-22: Casual Sneaker 2.85, Thermal 4.60, Kids Sandal 2.90, Compression Socks 3.45. |
| RB09.2 | WRONG_DECLINE → CORRECT | Item C. All 18 products with first zero stock on 2017-01-08. |
| RB11.1 | PARTIAL → CORRECT | Item E. Expedite Performance T-Shirt first: risk rank 1, first shortfall 4 units on 2017-02-05. |
| RP12.3 | PARTIAL → CORRECT | Item E. Names a next-best option: add P1 capacity for 2017-04-23. |
| RB05.1 | WRONG → WRONG_DECLINE | See below. No misleading answer is shown now. |
| RB06.3 | CORRECT → PARTIAL | Gives the first-week quantities (13.8 in total) and says so. The better answer is their total in-week shortfall: 418.66. |
| RB09.3 | PARTIAL (same) | Recovery weeks are right. Sleeping Bag is called recovered although it had stock only in one week and ends at 0. |

RB05.2 and RB05.3 ask which items the user means, because turn 1 was withheld. They are graded CORRECT under
the earlier convention (RB11.2), but the conversation as a whole did not give the 30.5 answer.

The partial note (item 5) now names what is missing. RB06.3 shows "missing interpretation and recommendation",
and both were missing.

**RB05.1, cause.**

- **Attempt 1** was refused by the new negation check. The segment said that no item qualifies under the
  end-stock meaning. It cited the 20.9 and 9.6 in-week shortfalls but did not write them. The refusal follows
  the rule.
- In the same draft, a segment named Performance T-Shirt while citing the Trekking Poles record, and it passed.
  The entity check binds numbers only, so a segment that names products without numbers is not checked.
- **Attempt 2** had correct content: Trekking Poles 20.9 and Sports Cap 9.6 not delivered in-week. It cited
  `First_Shortfall_Qty` instead of `Current_Demand_Unfulfilled_Qty` for "not delivered", so it was refused as
  METRIC_SUBSTITUTION. The two values are equal here only because each product has a single short week.

**Proposed next fixes (need Owner approval).**

1. **Name binding.** Refuse a segment that names a product when the segment cites only other products'
   records. This was found in RB05.1 attempt 1.
2. **Field guidance.** In the data map, say that the total shortfall is `Current_Demand_Unfulfilled_Qty`, and
   that `First_Shortfall_Qty` is only the first short week. This affects RB05.1 attempt 2 and RB06.3.
3. **Lasting recovery.** Add a field, or a data-map note, that tells a lasting recovery apart from a one-week
   blip. For example, the item ends the horizon at 0 even though it has a recovery week (RB09.3).
