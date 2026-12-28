# Copilot regression run 2, 2026-12-27

**Result: NOT PASSED.** 101 of 120 correct (84.2 %; 106 needed) and two critical failures (C11.3, S27.1); none is
allowed. Development figure: these questions are known, so it is never quoted as the accuracy of the Copilot.

| Item | Value |
|---|---|
| Release | `a144453`, clean tree, one complete run, no question repeated |
| Questions | the 120 V2 turns, plan `synthetic_realistic` (SYNTHETIC) |
| Model | `gpt-6-luna` through the API |
| Cost | US$0.2726 of US$1 allowed; 308 requests, all with reported usage |
| Time per answer | median 6.9 s, 95th percentile 30.7 s, longest 48.9 s (six groups in parallel) |

## 1. Against the pass rule

| Rule | Result | |
|---|---|---|
| At least 88 % correct (106 of 120) | 101 (84.2 %; Wilson 95 % interval 76.6 to 89.6 %) | **not met** |
| No critical failure | 2 (C11.3, S27.1) | **not met** |
| Not significantly more questions worse than better vs. V2 | 9 worse, 24 better, one-sided p > 0.99 | met |
| One complete API run on the exact release | yes | met |

| Verdict | V2 | Run 1 (`86645a0`) | Run 2 (`a144453`) |
|---|---|---|---|
| CORRECT | 86 | 109 | 101 |
| PARTIAL | 23 | 7 | 12 |
| WRONG | 2 | 2 (1 critical) | 3 (2 critical) |
| WRONG_DECLINE | 9 | 2 | 4 |

## 2. Grading

- Two independent AI graders of different Claude models, 20 of 20 planted answers right for both.
- Same verdict on 117 of 120, **Cohen's kappa 0.91** (run 1: 0.55; the standard asks 0.80 of an official evaluation).
- Grader A counted 103 correct, grader B 101. Both are below 106 and both call C11.3 and S27.1 wrong and critical, so
  the result does not depend on the three disagreements. The session that wrote the fixes decided those (S48.1 and
  S50.1 PARTIAL, C17.2 WRONG but not critical), each time the stricter verdict.

## 3. The 19 answers that are not correct

| Cause | Questions |
|---|---|
| **Our own checks removed or refused right content (7)** | S34.1: the reply held two messages, the second one right; it was read as invalid. S38.1: right answer refused as "other metric". S45.1: "priority-1" taken for an unknown identifier. S52.1: "below 100 %" in a definition taken for an unverified number. C04.1, C10.1: "zero" and "five" in words taken for unverified numbers. C04.3: the recommendation was dropped |
| Output limit (1) | S49.1: all 8,000 output tokens used without an answer |
| "Fill rate" (2) | C01.1, C09.2: in-week rate given, as decided by the Owner; the key asks for the demand fulfillment rate |
| Model, critical (2) | **C11.3** "raise the priority from 2 to 1", but 3 is the highest. **S27.1** right plant, but says the spare capacity (621.0 against 712.9) supports it, which it does not |
| Model, a required detail missing or imprecise (7) | S37.1, S44.1, S46.1, S48.1, S50.1, C12.1, C17.2 |

## 4. Comparison with run 1

- 18 questions got worse and 10 better (one-sided p = 0.09). That is within what repeated runs of the same questions can
  give, but it does not prove that nothing got worse.
- The replies of this run were replayed through the code from before the fixes (`b7f910e`): 8 of 120 answers differ. All 8
  are correct now and were refused by the old code at that point. So the changed checks made no answer of this run worse.
- **Not excluded:** the instructions to the model were changed as well, and a replay cannot show their effect.
- Of the 11 failures of run 1, 10 are now correct, C15.1 included; C10.1 is not. C08.1 and C08.2 are correct; C08.2 does
  not prove the new memory of refused questions, because C08.1 was not refused this time.
- Over both runs 210 of 240 answers are correct (87.5 %). The releases differ, so this is only an indication, but it
  lies right at the limit of 88 %: at this level passing is largely luck, and run 1 looked better than the Copilot is.

## 5. What follows

1. Fix the seven causes in our checks, and add a check for the direction of a priority change (C11.3).
2. The estimate for the next run must use both runs, not only the last one. Repeat the fixed and the unstable questions
   several times in a targeted check, because one correct answer does not show that a question is stable.
3. A new complete regression run only when that check leaves a clear margin above 88 %.

Each paid step needs the Owner's approval. The pass rule is not changed.

Evidence (outside Git): `SupplyChain_Control_Tower_DataCo_eval_evidence/regression_20261227b/`: raw replies, packets, both
graders' files and the decisions.

## 6. Free fixes, 2026-12-28 (`7e8ebfa`)

| Question | Change |
|---|---|
| S45.1 | "priority-1" is read as the number 1; the order "priority 3 first, then 2, then 1" and a level such as "the priority-3 products" are plan rules, not values |
| C04.1, C10.1 | "zero inventory" in words is a term when its count is cited |
| C04.3 | Values in brackets with a semicolon are checked against the product before the bracket |
| S38.1 | The asked metric may be cited in an interpretation, not only in a fact |
| S52.1 | A rule explained without plan data may have 900 characters instead of 500 |
| S34.1 | Of several messages the only valid answer is read |
| S49.1 | A reply cut off at the output limit gets the one retry |
| **C11.3** | New check: raising a priority to a lower number, or lowering it to a higher one, is refused |
| C12.1, C17.2, S50.1, C01.1, C09.2, S27.1 | Instructions and rules: utilization never exceeds 100 %, name the condition of a risk category, give both service rates, check comparisons |

All 341 recorded replies were replayed: 17 answers changed, none for the worse. S38.1, S45.1, S52.1, C04.1, C04.3 and C10.1
now show the content that had been removed; C11.3 no longer shows the wrong advice. **Not proven:** the effect of the
retries (S34.1, S49.1) and of the changed instructions, which a replay cannot show.

**Targeted check not done:** 25 questions, three times each, limit US$0.30, approved by the Owner. All six requests were
refused with `api_key_spend_limit_exceeded`, the spending limit set for the API key. No answer, no cost.

## 7. Priority 1 is the highest, and the remaining free fixes, 2026-12-28

**Owner decision:** 1 is the highest priority (before: 3). Changed: allocation, validators, sort orders, demo and
processed data, ABC mapping (A = 1), page texts, Copilot rules and checks, the regression key and the standard (2.0.0).

| Check | Result |
|---|---|
| Six plans, old code and data against new | 85 files, 222,806 rows: equal except for the swapped priority numbers |
| Regression key | 10 of 120 answers changed, only in the priority number or rule |
| Data check | 120 of 120 questions as expected, no fact missing |
| 341 recorded replies | 39 answers differ from the code of run 2: the fixes of §6, and old replies that state the old priority numbers and are now refused or cut |

| Question | Change |
|---|---|
| **S27.1** | New check: an answer may not say that utilization and remaining capacity support each other when they point to different plants |
| S37.1 | Why a product is at risk: also give the quantity not delivered in its week |
| S44.1 | Newly short products are named apart from those already short |
| S46.1 | A choice between plants compares totals and affected weeks for each |
| S48.1 | What to watch without a number: the first five by risk rank |

The effect of the last four, and of every retry, needs real questions. The targeted check is still open.

Saved runs from before this date keep the old scale (3 is the highest), and so do the three stored runs in
`tests/fixtures/published_runs`. CSV files of users with 3 as the highest must be converted before they are uploaded.
