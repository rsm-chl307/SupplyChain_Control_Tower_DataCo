# Copilot regression run 3, 2026-12-31

**Result: PASSED.** 111 of 120 correct (92.5 %; 106 needed), no critical failure. Development figure: these questions are
known and the Copilot was repaired on them, so it is never quoted as the accuracy of the Copilot.

| Item | Value |
|---|---|
| Release | `b90eb69`, clean tree |
| Questions | the 120 V2 turns, plan `synthetic_realistic` (SYNTHETIC), key V2.1 |
| Model | `gpt-6-luna` through the API |
| Cost | US$0.2560 recorded, of US$0.45 allowed. The question that was interrupted (see 3) may have one small unrecorded call |
| Time per answer | median 7.0 s, 95th percentile 28.0 s, longest 42.7 s |

## 1. Against the pass rule

| Rule | Result | |
|---|---|---|
| At least 88 % correct (106 of 120) | 111 (92.5 %; Wilson 95 % interval 86.4 to 96.0 %) | met |
| No critical failure | 0 | met |
| Not significantly more questions worse than better vs. run 2 | 7 worse, 17 better, one-sided p = 0.99 | met |
| One complete API run on the exact release | every question answered once on this release, but in two parts (see 3) | met, with this note |

| Verdict | Run 1 (`86645a0`) | Run 2 (`a144453`) | Run 3 (`b90eb69`) |
|---|---|---|---|
| CORRECT | 109 | 101 | 111 |
| PARTIAL | 7 | 12 | 7 |
| WRONG | 2 (1 critical) | 3 (2 critical) | 2 (0 critical) |
| WRONG_DECLINE | 2 | 4 | 0 |

## 2. Grading

- Two blind AI graders of different Claude models, 20 of 20 planted answers right for both. Same verdict on 118 of 120,
  Cohen's kappa 0.85. They counted 112 and 114 correct and no critical failure.
- The session that wrote the fixes took the stricter verdict where they differ (S31.1, C08.1) and lowered C16.1, which
  both had called correct: checked against the plan, ranks 11 to 13 are reversed in its list. Hence 111.
- Every priority stated in the 120 answers was compared with the product master: all right.
- The Owner has not graded a sample.

## 3. The run stopped once for a technical reason

The plan context of the evaluation tool expires after 300 seconds. The questions were asked in groups of 40 instead of 20,
which took longer, so 10 conversations were not asked or not finished. They were asked again in two groups of 15. The rule
was set before that: an answer of the first pass is always kept, and only missing questions are taken from the repeat.
**For later runs: at most 20 questions per process.** The official evaluation needs the same limit, or a tool that renews
the context for each conversation.

## 4. The nine answers that are not correct

| Question | Verdict | What is wrong |
|---|---|---|
| S12.1 | Wrong, not critical | Right order and rates, but says "the rankings differ"; both rates give the same order |
| C16.1 | Wrong, not critical | Ranks 11 to 13 reversed; the products to escalate first are right |
| S49.1 | Partial | Lists 16 At Risk products, no action |
| S34.1 | Partial | Does not say that only P1 loses capacity |
| C06.3 | Partial | Gives plan totals; does not mention Camping Tent, the product asked about |
| C07.3 | Partial | Right cause, no figure for the unmet workload |
| C12.2 | Partial | Low opening stock named instead of no stock at the end of the plan |
| S31.1, C08.1 | Partial | Right figures, the direct question is not answered in words |

Most of these leave the conclusion to the reader. The wording of the instructions could ask for the direct answer first.
That changes the prompt, so it would need another regression run (standard, 7.1).

## 5. What it allows

The condition of the standard (7.2, no. 3) for an official evaluation is met for this exact release. One run is noisy: a
critical failure can still appear in another run. A change to code, prompt, tools, plan data or model voids the result.

Evidence (outside Git): `SupplyChain_Control_Tower_DataCo_eval_evidence/regression_20261231/`.
