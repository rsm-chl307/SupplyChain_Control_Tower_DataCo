# Copilot evaluation: cost and improvement playbook

Companion to [COPILOT_EVALUATION_STANDARD.md](COPILOT_EVALUATION_STANDARD.md). Written 2026-12-26. No AI question was
asked for the fixes in §5.1; the first check with AI is in the [targeted check](COPILOT_TARGETED_CHECK_2026-12-26.md).

## 1. The rule

**No paid run without a list of what it will decide, and no failure without a cause.** No method can promise that every
change improves the score. This one ensures that every paid run ends with a ranked list of fixes, that a fix is kept
only if it is shown to work, and that a loss elsewhere is noticed.

## 2. What a run costs

| Run | Questions | Low, US$0.0019 each | High, four times that |
|---|---|---|---|
| One targeted check | up to 40 | 0.08 | 0.30 |
| Regression set | 120 | 0.23 | 0.91 |
| 200 official questions alone | 200 | 0.38 | 1.52 |
| **Complete official evaluation** (200 + 40 safety + 40 memory + 40 repeats) | 320 | **0.61** | **2.43** |
| Two targeted checks, one regression run, one official evaluation | 520 | 0.99 | 3.95 |

The rows are not three rival methods. "200 official questions alone" only shows the share of the largest part and is
never run by itself; the last row is the sum of one whole improvement cycle. When each run is used: standard §7.1.

- **Basis of the low figure:** the only measured cost, US$0.17 for 90 questions on 2026-12-10 (252 requests, provider
  dashboard). Since then answers read more data, so the high figure allows four times as much. The real cost of V2 was
  never read from the dashboard.
- **Ceiling:** the app reserves at most US$0.04 per question, so US$12.80 for 320. This is a limit, not an estimate.
- **Prices:** `gpt-6-luna` US$0.10 per million input tokens, US$0.50 output, US$0.01 cached input, from the project's
  price review of 2026-11-30. Check them before a run.
- The two graders and the author are Claude agents. They use the Claude subscription, not the OpenAI budget.
- **Measured 2026-12-26:** 40 questions through the API cost US$0.0908, plus one reply of unknown size
  ([report](COPILOT_TARGETED_CHECK_2026-12-26.md)). That is about US$0.0023 to 0.0026 per question, near the low figure.

## 3. Fewer questions, or the same questions for less

### 3.1 What fewer questions do to confidence

Chance to reach the L2 accuracy limit (lower end of the interval at least 80%), by true accuracy. Independent questions
are assumed; conversations make the values slightly worse.

| Questions | Correct needed | True 85% | True 90% | True 95% | Half-width at 86% | Chance to see no wrong answer when the true rate is 3% |
|---|---|---|---|---|---|---|
| 50 | 46 (92%) | 11% | 43% | 90% | ±9.6 | 22% |
| 100 | 88 (88%) | 25% | 80% | 99.9% | ±6.8 | 5% |
| 150 | 130 (87%) | 33% | 93% | 100% | ±5.6 | 1% |
| **200** | 172 (86%) | 39% | **97%** | 100% | ±4.8 | 0.2% |
| 300 | 254 (85%) | 60% | 99.9% | 100% | ±3.9 | 0.0% |

The confidence level stays 95% at any size, because the interval widens. What is lost is precision: with 100 questions
a good Copilot (90%) fails one time in five, and each type has only 10 questions. **Cutting 200 to 100 saves only about
US$0.19 to US$0.76, so 200 stays.** If the budget forces a cut, 150 is the smallest size worth using, and it would be a
major version of the standard.

### 3.2 The same 200 questions for less

| Method | Effect | Limits |
|---|---|---|
| **Free data check before any run** (§4, step 1) | Finds missing data and rules at US$0 | Does not show how the model uses the data |
| **Early stop** (standard §7.3) | In a simulation with blocks of 40, a Copilot at 72% stops after about 121 of 200 questions, at 80% after 158; at 90% almost never | Saves only when L2 is out of reach |
| **Record raw replies and replay them** | A change to the validator, the retry logic, the display or the grading is tested at US$0 | A change to a prompt, tool or model needs new replies |
| **Ask only affected questions** while fixing | At most 40 instead of 120 or 200 | Never reported as accuracy |
| **Provider cache:** keep the fixed part of the prompt first and identical | Cached input costs one tenth. Input was 61% of the cost in run 3 | The share already cached was not recorded, so the saving is unknown |
| Batch API | Listed at half price by third-party price pages | **Not used:** one question needs several dependent calls, and it would not test the real user path |
| A cheaper model | – | **Not used:** it would test another product |

## 4. The improvement loop

| Step | What happens | Paid? |
|---|---|---|
| 1. **Data check** | For every question with a key, code checks whether the tools return the key facts, and whether the rule asked about is in the instructions | No |
| 2. **Classify** | Every answer that is not `CORRECT` gets one main cause (§4.1), the evidence, and the place to fix | No |
| 3. **Rank** | By severity, then by number of questions per cause: critical, wrong, declined, partial | No |
| 4. **Offline test first** | A test that fails because of the cause is written before the fix | No |
| 5. **Fix one cause at a time** | Fix the cause, never the wording of one question | No |
| 6. **Replay** | Recorded replies pass through the new code | No |
| 7. **Targeted check** | At most 40 questions: the failed ones, 2 new questions per fixed cause, and 10 that were correct before | Yes |
| 8. **Decide** | Table below | No |
| 9. **Regression run** | All 120, once, when the planned fixes are done | Yes |
| 10. **Official evaluation** | Only if the conditions of standard §7.2 hold | Yes |

| Result of step 7 | Decision |
|---|---|
| At least half of the questions of a cause are now correct, the new questions agree, and no earlier correct answer became wrong | Keep the fix |
| Only the known questions improved, the new ones did not | Overfitted: undo it and look at the cause again |
| No improvement | Undo it; the cause was wrong. After two failed attempts, the Owner decides |
| A new wrong answer | Stop and repair first |

One answer can change by chance. A changed verdict among the 10 control questions is therefore asked twice more before
it counts.

### 4.1 Causes and where to fix them

| Code | Cause | How to recognise it | Fix in |
|---|---|---|---|
| A | The tools do not return the data | The data check fails | Tool or Brief |
| B | A project rule was not given to the model | The rule is not in the instructions | Rule glossary |
| C | The data was there, the answer is incomplete or wrong | The data check passes | Answer instructions, or a total computed by code |
| D | Our own check or a timeout blocked the answer | Reject code | Validator, tool speed |
| E | The read limit was reached | Repair code `TOOL_LIMIT_REACHED` | Smaller or combined tool results |
| F | Reference or memory error | Wrong entity in a follow-up | Conversation history |
| G | The key or the grading is wrong | Adjudication | Key; the correction is reported |

## 5. Applied to V2: what we already know, for free

The 34 answers of V2 that were not correct, by main cause:

| Cause | Turns | Questions | First fix |
|---|---|---|---|
| **C** Incomplete or wrong despite the data | **15** | S04.1, S06.1, S20.1, S21.1, S37.1, S44.1, S46.1, S49.1, S57.1, C01.2, C04.1, C09.1, C09.3, C10.1, C16.3 | Totals and counts by code; "answer every part of the question" |
| **A** Data missing | **7** | Rates per plant: S12.1, C05.1, C05.2, C09.2. What-if: C06.3 (product without shortfall), C13.2 (weeks), C14.1 (ending inventory) | Add plant rates; extend the what-if result |
| **B** Rule missing | **6** | S52.1, S53.1, C10.3, C12.3, C15.3, C18.3 | Glossary: risk categories, net requirement, priority and ties |
| **D** Blocked by our code | **4** | S02.1 (timeout), S32.1, S41.1, C08.3 | Replay the reject cases |
| **E** Read limit | **2** | S38.1, S45.1 | A ranked change per product between scenarios |

**What was checked in the code of 2026-12-26, without AI:**

- The validated Brief has no fulfillment rate per plant, so four V2 questions cannot be answered from it.
- The what-if result has no ending inventory, lists one constrained plant-week instead of all, and lists only products
  with a shortfall.
- Both wrong answers of V2 (S04.1, S06.1) left out Camp Stove, although the tool returns its inventory of 10. The
  total is also available as a finished value. **The model skipped a row, so the tool is not cut short**; this answers
  the open question in the V2 report.
- For totals such as S04.1, the app's number check confirms the arithmetic, but not that every row was included.

The other causes in the table are inferred from the recorded answer, its sources and its reject code. Some fixes were
made after V2 (2026-12-15), so step 1 must confirm which causes remain.

**What this is worth.** Causes A, B and D cover 17 turns and can be worked on without paid calls. If all were solved
and nothing else changed, V2 would have been 103 of 120 (86%). This is an upper bound for those fixes, not a forecast.
It also shows that cause C must improve for L2.

### 5.1 What was changed on 2026-12-26

All changes were made and tested without AI. "Offline proof" means that a program test or the data check shows that the
cause is gone. **It does not show that the model now answers correctly**; only the targeted check can.

| Cause | Questions | Change | Offline proof |
|---|---|---|---|
| A Data | S12.1, C05.1, C05.2, C09.2 | One service row per plant | Yes |
| A Data | C06.3, C13.2, C14.1 | What-if: products without shortfall, every bottleneck week, ending inventory | Yes |
| B Rule | S52.1, S53.1, C10.3, C12.3, C15.3, C18.3 | The plan's rules (risk categories, net requirement, priority, backlog) are given with the question that touches them | Yes |
| D Blocked | S41.1 | The number check read "1,486.48" as two numbers and refused right answers above 999. Most likely cause; the draft of V2 was not recorded | Yes |
| D Blocked | S32.1 | Total ending inventory exists as one value per scenario, and its difference passes the check | Yes |
| D Blocked | C08.3 | A question about a definition no longer needs a current value | Yes |
| D Blocked | S02.1 | Files with identical content were parsed 29 times per read; now once. First read of another scenario 36.8 s to 7.9 s, later reads 7.2 s to 0.2 s (same machine, with profiling). One more waiting period before a timeout | Yes |
| E Limit | S38.1, S45.1 | Change from Baseline and plant per product; rule for what to postpone | Data yes, answer no |
| C Incomplete | S04.1, S06.1, C04.1 | Counts and totals over all products computed by code | Data yes, answer no |
| C Incomplete | S20.1, S21.1, S44.1, S49.1 | Production per week, all peak weeks, newly short products, category in Baseline | Data yes, answer no |
| C Incomplete | S37.1, S46.1, S57.1, C01.2, C09.1, C09.3, C10.1, C16.3 | A checklist in the instructions: every part, clear verdict, cause, ties, the named product; S57.1 also a rule on machine data | **No** |

Open findings of earlier rounds: RF03.1 is the same question as S32.1. RB06.3 (a total confused with one week), RB09.3 (a
product called recovered) and RE06.1 and RB05.1 (refused, draft not recorded) are covered only by the checklist or not
proven; they belong in the targeted check.

**Data check, 120 questions:** facts found by code 82, text or judgement that a person must read 30, no data expected 8,
**missing 0**. The same check on the tools of before the change reports 12 missing, including all 7 questions of cause A;
so it does find such gaps.

**Side effects to watch:** the risk section grew to 37 KB of the 41 KB allowed for one tool result, and every question
carries longer instructions. The targeted check measures the cost. For larger plans, the last rows are cut and the
result says so; the counts and totals still cover all products.

## 6. Order of work before the first official evaluation

1. ~~Build the data check and the recorder for raw replies.~~ Done.
2. ~~Fix causes A, B and D with offline tests.~~ Done.
3. ~~Improve cause C: totals by code and the completeness instruction.~~ Done; the effect is unproven.
4. ~~One targeted check of at most 40 questions with the real cost, also the Codex calibration.~~ Done 2026-12-26: 35 of 40
   correct through the API; the causes on our side are fixed (S49.1 not yet proven).
5. Regression run. Below 88%, return to step 2.
6. Only now write and freeze official form 1 and run it with early stop.

## 7. How the Copilot remembers (checked in the web app code)

| Situation | What is kept |
|---|---|
| Within one question (up to 4 rounds of tools) | All tool results of that question |
| Next question in the same conversation | The last **3** answered questions: the question (up to 500 characters) and a summary (up to 400) |
| Questions 4 to 10 back | Still visible on the screen, but **not sent to the model** |
| Numbers from earlier answers | Must be read again; the instructions forbid using them as facts |
| A refused question | Shown on the screen, but not remembered |
| A chosen meaning of an ambiguous term | Kept for the whole conversation |
| Recalculation of the plan | New plan run, so an empty conversation and no memory |
| Another scenario or role | A separate conversation; returning shows the earlier one |
| "New conversation" | Everything cleared, including chosen meanings |
| After 10 questions | A new conversation is needed |
| 4 hours without use, server restart, or the AI password expiring | Everything cleared |

Two effects need attention: a user sees 10 questions but the model knows 3, and "and that one?" after a refused
question has lost its reference. The memory suite (standard §4.4) measures the first; the second is a design decision.

## 8. Using Codex instead of the API during development

Status: **calibrated 2026-12-26 and not accepted as a replacement.** Codex and the API got the same verdict for 28 of 40
questions; 34 were needed ([report](COPILOT_TARGETED_CHECK_2026-12-26.md)). Codex is used only to find causes A, B and D.

`scripts/copilot_eval_lab.py` has three commands. `ask` does not start unless the exact number of questions is confirmed.

```bash
python scripts/copilot_eval_lab.py data-check                          # free, about 30 seconds
python scripts/copilot_eval_lab.py ask --engine codex --only S01 S02 --confirm-questions 2 --out run.json
python scripts/copilot_eval_lab.py replay run.json                     # free: recorded replies, current code
```

`replay` reports when the instructions, tools or data differ from the recording, and when a new reply would be needed.

**Feasible, because:** the local Codex CLI (0.178.0) is signed in with ChatGPT and lists `gpt-6-luna`; `codex exec` runs
without a dialog and can return JSON in a given schema; and `ask_with_tools` accepts another `transport`. An adapter can
pass each model request to Codex and return the reply in the API's format. The Copilot's tools, number checks, retry
and memory then run unchanged. OpenAI bills use with a ChatGPT sign-in to the plan's allowance, not to the API; its
[pricing page](https://developers.openai.com/codex/pricing) estimates 350 to 3,000 GPT-6 Luna messages per five hours on
Plus. At 2.8 requests per question, 120 questions need about 340 messages and 320 about 900.

**Not the same as the product, because:**

| Difference | Effect |
|---|---|
| Codex adds its own instructions and tools | Answers can be better or worse |
| Function calls must be imitated as JSON text | Tool choice can differ |
| Reasoning effort is set by Codex, output limit cannot be set | Length and quality can differ |
| Time and token cost belong to Codex | Neither may be reported for the Copilot |

**Rules:**

1. Codex results are for development only. They are never an official result and never quoted as accuracy.
2. Calibrate first: the same 40 regression questions once through Codex and once through the API (about US$0.08 to
   US$0.30). At least 34 must have the same verdict, and the causes of the differences are read. Otherwise Codex is used
   only to find causes A, B and D, which do not depend much on the model.
3. Codex may replace the API in targeted checks and repeated regression runs. The last regression run before an
   official evaluation, and the official evaluation itself, use the API.
4. Run it in an empty folder with a read-only sandbox, without user configuration, and with synthetic data only.
