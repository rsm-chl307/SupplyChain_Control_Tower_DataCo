# Targeted check and Codex calibration, 2026-12-26 / 27

Development result, **not an accuracy figure**: the questions are known, 31 of 40 were chosen because V2 failed them,
and one grader (Claude) graded them knowing the key and the engine. Owner approval: 40 questions through Codex and the
API, API limit US$1, record the real cost.

## Setup

- Code `af0e644`, model `gpt-6-luna`, bank and key V2. Both engines got the same questions and the same Copilot code.
- 31 questions that were not correct in V2, and 9 that were (C01.1, C06.1, C06.2, C08.1, C08.2, C10.2, C13.1, C18.1,
  C18.2). Not included for lack of room: C12.3, C15.3, C16.3, and RB06.3, RB09.3, RE06.1, RB05.1 from an older bank.
  The two new questions per cause (playbook §4, step 7) were not written, so overfitting is not tested.
- S12.1 was asked twice through Codex: in the first attempt Codex still had its own tools. Both records are kept.
- Raw replies and grades: `/workspace/SupplyChain_Control_Tower_DataCo_eval_evidence/targeted_20261226/` (outside Git).

## Result

| | API | Codex |
|---|---|---|
| Correct | **35 of 40** | 30 of 40 |
| Of the 31 that failed in V2 | 26 | 24 |
| Of the 9 that were correct in V2 | 9 | 6 |
| Partial / declined although the data exists / wrong | 2 / 3 / 0 | 6 / 2 / 2 |

**Calibration failed: the same verdict for 28 of 40, 34 needed.** By the rule of playbook §8, Codex may only be used
to find causes A, B and D. It does not replace the API. S37.1 through the API was a close call; graded partial, the
agreement would be 29.

## Cost of the API part

US$0.0908 by the token counts OpenAI reported and the prices read on the model page on 2026-12-26 (input 0.10, cached
0.01, cache write 0.125, output 0.50 per million). 95 requests: 791,850 input tokens, of which 369,774 cached and
421,794 cache writes, and 68,738 output tokens. The last reply of S49.1 was too large for our reader, so its token count is
unknown and **not included**; it adds at most about US$0.012 by the output limit and the size of its input. The
provider's dashboard was not read.

About US$0.0023 to 0.0026 per question. That gives about US$0.27 to 0.31 for the 120 regression questions and US$0.73 to
0.83 for the 320 of an official evaluation. The chosen questions are harder than average, so this is not a forecast.

## What was not correct through the API, and what was done

In all five the model's draft or the data was usable; our own code stopped it.

| Question | Cause | Fix | Free replay of the same replies |
|---|---|---|---|
| S53.1 | "Never below 0" in the net requirement rule counted as an unverified number | This phrase is allowed in an answer without plan data about the net requirement | Correct |
| C09.1 | "The two measures" counted as an unverified quantity, so the verdict was dropped | Phrases that point back are not quantities | Correct |
| S57.1 | The same, with 「這兩項數值」 | The same | Correct |
| S38.1 | The question names a rate; the answer ranks products by undelivered units | Allowed when the question asks which items lower a rate | Partial: does not say that only P1's capacity is cut |
| S49.1 | The reply was larger than the 128,000 bytes our reader accepts | The limit is now 400,000 bytes (Owner 2026-12-27). The reply holds the encrypted reasoning, about 21 to 23 bytes per token; tokens and cost keep their limits | Not possible: the recorded reply is cut off, so it is unproven |

Also fixed: "P3" is read as plant PLT-3 (C05.2; this also lets the check notice a value of the wrong plant), and sorting no
longer drops the rows per plant (S12.1; the API recovered with a second read, Codex did not).

All 80 recorded answers were replayed through the old and the new code: 7 changed, all for the better, and no refused
wrong draft was let through. With the fixes the API answers would be 38 of 40 correct. This is a replay of known answers,
not a new measurement.

Open findings of the Codex run: C08.2 (wrong peak week), C18.2 (contradicts itself) and C06.3 (ignored the product of the
earlier question) were correct through the API; the difference may be Codex or chance.

Two free changes before the regression run (Owner 2026-12-27): `service_total` now states the highest weekly backlog and
its week (C08.2 named a wrong week through Codex), and the plant and product rows state the capacity change of the
plant against Baseline (the cause that S38.1 lacked).

Known limit: the reasoning of a turn that calls tools is sent back in the next request, which may hold 192,000 bytes.
Very long reasoning there would still end in `INPUT_LIMIT_EXCEEDED`. It did not happen in this run.

## Next

Regression run, 120 questions, through the API, after the Owner agrees to count and cost. It also asks S49.1 again.
