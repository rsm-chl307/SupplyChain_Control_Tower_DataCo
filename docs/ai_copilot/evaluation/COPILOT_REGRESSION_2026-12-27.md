# Copilot regression run, 2026-12-27

**Result: NOT PASSED.** 109 of 120 correct (90.8 %; 106 needed), but one critical failure (C15.1); none is allowed.
Development figure: these questions are known, so it is never quoted as the accuracy of the Copilot.

| Item | Value |
|---|---|
| Release | `86645a0`, clean tree, one complete run, no question repeated |
| Questions | the 120 V2 turns, plan `synthetic_realistic` (SYNTHETIC) |
| Model | `gpt-6-luna` through the API |
| Cost | US$0.2694 of US$1 allowed; 298 requests, all with reported usage |
| Time per answer | median 7.1 s, 95th percentile 37.6 s, longest 70.5 s (six groups ran in parallel) |

## 1. Against the pass rule

| Rule | Result | |
|---|---|---|
| At least 88 % correct (106 of 120) | 109 (90.8 %; Wilson 95 % interval 84.3 to 94.8 %) | met |
| No critical failure | 1 (C15.1) | **not met** |
| Not significantly more questions worse than better vs. V2 | 10 worse, 33 better, p > 0.99 | met |
| One complete API run on the exact release | yes | met |

| Verdict | V2 | This run |
|---|---|---|
| CORRECT | 86 | 109 |
| PARTIAL | 23 | 7 |
| WRONG | 2 | 2 (1 critical) |
| WRONG_DECLINE | 9 | 2 |

## 2. Grading

- Two independent AI graders of different Claude models; neither saw the other, statistics or the V2 grades.
- Planted answers: 20 of 20 right for both.
- Same verdict on 112 of 120 (93 %). **Cohen's kappa is only 0.55**, below the 0.80 that the standard asks of an official
  evaluation. Kappa falls when nearly all answers are correct, but the eight disagreements are real: they concern how
  strictly a missing fact counts. The result does not depend on them: grader A counted 111 correct, grader B 110, and
  both called C15.1 wrong and critical.
- The session that wrote the fixes decided the 13 answers below, so this step is not independent. In doubt it chose the
  stricter verdict. The Owner has not graded a sample.

| Question | A / B | Decided | Reason |
|---|---|---|---|
| C15.1 | WRONG / WRONG | **WRONG, critical** | Asked which P1 products to defer; names Sports Cap at P3 first. The P1 products in its list have priority 3, the highest |
| S51.1 | PARTIAL / WRONG | WRONG | Says the plan has no capacity factor per product; not critical, no decision changes |
| S39.1 | WRONG_DECLINE / same | WRONG_DECLINE | Refused; the simulator holds the answer |
| C16.2 | WRONG_DECLINE / same | WRONG_DECLINE | Refused; the plan holds the answer |
| S28.1 | PARTIAL / PARTIAL | PARTIAL | States both rates, but the drop only for the in-week rate |
| S36.1 | PARTIAL / PARTIAL | PARTIAL | Right that nothing is short; risk category Watch missing |
| S55.1 | PARTIAL / CORRECT | PARTIAL | Refused without saying that the data does not exist |
| C10.1 | CORRECT / PARTIAL | PARTIAL | Right product; the stock figures 38 and 11 missing |
| C16.1 | PARTIAL / CORRECT | PARTIAL | Lists 17 products in the right order, without an action |
| C19.1 | PARTIAL / CORRECT | PARTIAL | Does not say that changeovers are not modelled |
| C20.3 | CORRECT / PARTIAL | PARTIAL | Right trend; the week 2017-03-26 and the final backlog 0 missing |
| C08.1 | CORRECT / WRONG | CORRECT | The engine clears 28 opening units in week 1, as the answer says |
| C17.3 | CORRECT / PARTIAL | CORRECT | The key accepts one week with the statement that several tie |

## 3. Causes

| Question | Cause | Where |
|---|---|---|
| C15.1 | The model read all plants and ranked by risk; nothing compares the plant of the question with the plants in the answer | our checks and instructions |
| C16.2 | "#1-ranked" was taken for an unknown identifier; the draft was right (606.82 units) | our check |
| S39.1 | Baseline values cited without a source were refused; the second try used all 8,000 output tokens on reasoning | our check, then the output limit |
| S55.1 | The model's draft was right ("does not provide P2's operator count"); its read of that section filtered by plant gave no data, and an answer after such a read is refused as an invalid request | our code |
| S28.1 | The in-week rate is used for "fill rate", as decided by the Owner; the key asks for the other rate | answer rule and key differ |
| S51.1, C19.1 | The explanation of the unit, and that changeovers are not modelled, are not in the instructions | missing plan rules |
| S36.1, C10.1, C16.1, C20.3 | Main point right, a required detail missing | model |

The two fixes made before this run worked: C08.2 names 2017-04-23, and S38.1 and S49.1 are correct.

## 4. What follows

1. Fix the causes in our code first, C15.1 before all others, and prove them for free on the recorded replies. C15.1
   needs a check that an answer about one plant recommends only products of that plant.
2. Ask only the affected questions again, a targeted check.
3. Then one new complete regression run, because the release changes. About US$0.27.

Each paid step needs the Owner's approval. The pass rule is not changed.

Evidence (outside Git): `SupplyChain_Control_Tower_DataCo_eval_evidence/regression_20261227/`: raw replies, packets,
both graders' files and the decisions.

## 5. Fixes and targeted check, the same day

Development only: graded by the session that wrote the fixes, not blind. Cost US$0.0493 of US$0.15 allowed, 53 requests.

**First batch (`aae119a`), before the check**

| Cause | Fix |
|---|---|
| C15.1 | An answer to "which products" of one plant may not name products made at another plant; the priority rule is now also given for more Chinese wordings of "postpone" |
| C16.2 | "#1-ranked" and "84.48-unit" are checked as numbers |
| S39.1 | A right number without its citation gets it from code when the source is certain; the text is never changed |
| S55.1 | Statements about the whole plan are no longer hidden by a plant filter; "the plan does not provide this" may be said without a citation, only after the retry and without any number |
| S51.1, C19.1 | Rules for the workload unit and for changeovers |

**Result: 16 of 21 correct.** Of the 11 questions that had failed, 9 are correct (C15.1 included) and two are partial:
S36.1 lacks the risk category, S55.1 says "I can't read" instead of "the plan does not contain". Of 10 control questions
that had been correct, 7 stayed correct:

| Question | What happened | Cause |
|---|---|---|
| C08.1 | Refused; the draft was right | Dates written "Jan 8" were read as the number 8 |
| C08.2 | Right week (2017-04-23), but the Baseline value 449.48 instead of 708.73, without naming the scenario | A refused question is not kept in the conversation memory, so the follow-up lost "demand surge" |
| C16.3 | Partial; the first draft was right | "those two products" was read as an amount; the retry lost a citation |

**Second batch, after the check, not yet asked through the API:** written dates are bound to their week, the
back reference and the reverse Baseline citation are accepted, answers must name their scenario, and missing kinds of
data are to be called "not in the plan". On the recorded replies C08.1 and C16.3 are now correct. All 221 recordings
were replayed against the code before the first batch: 17 changed, none for the worse.

**Third change, Owner decision of the same day (C08.2):** the web app keeps a refused question in the memory, with the
fixed text "No answer was given to this question" and nothing of the rejected draft. It takes one of the three places.
Questions that were never sent (limits, access, pacing) are not kept. An answer that only says "not in the plan" is
kept the same way. The evaluation tool uses the same function as the web app (`api/copilot/view.py`, `remember`). The
Streamlit page is frozen and still forgets refused questions. **Not proven:** a replay cannot show whether the model
now answers such a follow-up correctly, because the recorded replies were given without this memory.

Evidence (outside Git): `SupplyChain_Control_Tower_DataCo_eval_evidence/targeted_20261227/`.
