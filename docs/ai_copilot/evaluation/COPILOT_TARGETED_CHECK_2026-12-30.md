# Copilot targeted check, 2026-12-30

**58 of 67 answers correct; 5 of the 6 wrong ones are critical. The Copilot is not ready for a regression run.**
Development check on known, selected questions: never quoted as the accuracy of the Copilot.

| Item | Value |
|---|---|
| Release | `2ce6c02`, clean tree |
| Questions | 25 of the 120 V2 turns: the 19 failures of regression run 2 and 6 related turns; plan `synthetic_realistic` (SYNTHETIC) |
| Repeats | Planned three each. The spending limit allowed three for 17 questions and two for 8 (S44, S45, S46, S48, C04.2, C04.3, C09.1, C09.2) |
| Cost | US$0.2660 of US$0.30; all usage reported |
| Grading | Two AI graders, separate and blind to each other, against key V2.1: same verdict on 67 of 67. They differ on whether C15.1 is critical; the stricter view is used. No planted answers were used this time, and the Owner has not graded a sample |

## Result

| Verdict | Answers |
|---|---|
| Correct | 58 (87 %) |
| Wrong, critical | 5 |
| Wrong, not critical | 1 |
| Refused by our checks although answerable | 3 |

18 of 25 questions were right every time. Of the 19 that failed in run 2, 13 are now right every time, among them the two
critical ones, C11.3 and S27.1.

## The seven unstable questions

| Question | Right | What happened | Cause |
|---|---|---|---|
| **S38.1** | 2 of 3 | Says Running Shorts and Casual Sneaker have priority 3; the cited values say 2 | **Gap in our check:** one value for a list of products is not compared with the value of each product |
| **S44.1** | 0 of 2 | (a) "Baseline's 15" bottleneck weeks; Baseline has 13. (b) "Seven" newly short products, eleven listed, ten are right | **Gap:** (a) the value of the simulation was accepted for Baseline; (b) that sentence cites none of the listed products |
| **S45.1** | 1 of 2 | Right products, but defers the larger net requirement first, against the plan rule | **Gap:** the direction of the tie-break rule is not checked |
| **C15.1** | 2 of 3 | Right products, but "low priority is scheduled first" | **Gap:** the direction of the allocation rule in words is not checked |
| **C10.1** | 2 of 3 | Names Headlamp by risk rank although both are Healthy; Trekking Poles has less stock | Model: a rank among products without a shortage says little |
| S34.1 | 1 of 3 | Refused | Right week counts (13; 15 and 9) had no citation of their own, or could not be derived from the cited weeks |
| S49.1 | 2 of 3 | Refused | Too many citations; the retry returned an empty answer |

## What it means for a regression run

- **Accuracy would probably be enough.** These 25 questions give about 21.5 right per run. If 95 to 98 % of the other
  95 are right (an assumption), the total is about 112 to 115; 106 are needed.
- **A critical failure is likely.** None is allowed. From the rates above, the chance of none in these questions is about
  7 %. Two or three repeats per question make this a rough figure, but it is far from enough.

## Next, free

1. Close the four gaps in the checks, S38.1 first: a wrong number passed as checked.
2. Accept right week counts (S34.1); ask for fewer citations in the retry (S49.1).
3. Add a rule for comparing products that are both Healthy (C10.1).
4. Replay all recorded replies, then repeat only the seven questions, with approval.

Evidence (outside Git): `SupplyChain_Control_Tower_DataCo_eval_evidence/targeted_20261230/`.
