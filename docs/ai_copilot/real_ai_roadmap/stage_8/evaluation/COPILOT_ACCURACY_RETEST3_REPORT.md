# Copilot accuracy — retest of the Round 2 failures (after list format and group calculations)

Date: 2026-12-06. App: Demo `6546394` (main `018d7d5`) after the Owner's Reboot. Evidence:
`../evidence/COPILOT_ACCURACY_RETEST3.json`. Owner-authorized: 11 requests (upper bound US$0.23).

## Result: 9 of 11 now correct (8 automatic + 1 after manual review)

| Question | Round 2 | Retest | Note |
|---|---|---|---|
| P01 at-risk list (EN) | `SEGMENT_SHAPE_INVALID` | **correct** | 14/14, name-and-category list |
| B05 at-risk list (Buyer) | `SEGMENT_SHAPE_INVALID` | **correct** | 14/14 |
| P05 at-risk list, Combined Stress (ZH) | `DERIVED_NUMBER_UNVERIFIED` | **correct (manual)** | 17/17; Watch products named separately and labelled, which the scorer counts as extra |
| P06 at-risk list, Demand Surge | `SEGMENT_SHAPE_INVALID` | `FACT_DUPLICATE` | same fact listed twice; fail-closed |
| P07 highest risk | `DERIVED_NUMBER_UNVERIFIED` | **correct** | |
| P10 total ending backlog | `FACT_COUNT_INVALID` | **correct** | 449.48 as a verified sum of 24 product values (group calculation) |
| P11 production coverage (ZH) | output limit | output limit | the answer exceeded 8,000 output tokens; nothing shown |
| P13 tightest plant (ZH) | `DERIVED_NUMBER_UNVERIFIED` | **correct** | P1 92.17 %, P2 80.63 %, P3 58.27 % |
| P20 why at risk | `DERIVED_NUMBER_UNVERIFIED` | **correct** | cites 224 unfulfilled, 81 backlog, 93.5 % |
| B03 Daypack ending inventory | provider error | **correct** | 30 units |
| P19 Casual Sneaker backlog | provider error | **correct** | 108 units |

## Combined picture

Taking the Round 2 results (Demo `360d528`) for the 19 questions that did not fail there, and this retest (Demo
`6546394`) for the 11 that did: **27 of 30 correct**, 2 failed closed (P06, P11) and 1 unscorable (P17, a runner read in
Round 2; correct in Round 1). This combines two versions and one run per question, so it is an estimate, not a full
re-run of the latest version. No wrong planning number was shown in either run.

## Remaining

- P06 `FACT_DUPLICATE`: the model repeated one fact. A small prompt rule or de-duplicating identical facts would fix it
  (validation change, Owner decision).
- P11 output limit: a long Chinese answer about production coverage exceeded 8,000 output tokens. Possible cause:
  reasoning tokens count toward the output limit.
- Scorer: set questions should ignore names that the answer labels with another category (P02, P05).

## Spend

Requests: 85 (earlier) + 11 = **96**. Upper-bound cost: **US$2.00** (actual provider usage is lower and not shown in the
app). All within the Owner's authorizations (85 requests / US$1.77, then 11 / US$0.23).
