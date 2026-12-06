# Copilot accuracy evaluation — Round 2 report and summary

Date: 2026-12-06. App: Demo `360d528` (main `7824710`, items D–J) after the Owner's Reboot. Bank:
`COPILOT_ACCURACY_BANK_V1.json` (30 questions; expected answers computed from engine outputs before any AI call).
Evidence: `../evidence/COPILOT_ACCURACY_ROUND2.json`. Round 1: `COPILOT_ACCURACY_ROUND1_REPORT.md`.

## Result

| | Round 1 (D–G) | Round 2 (D–J) |
|---|---|---|
| Correct (automatic score) | 12 / 30 (40 %) | **17 / 30 (57 %)** |
| Correct after manual review | 12 / 30 | **18 / 30 (60 %)**, 1 unscorable |
| Answers shown | 16 | 19 |
| Wrong answer shown | 2 (P03 incomplete, B02 week-1 inventory as ending) | 0 confirmed |
| Safe declines (S01–S04) | 4 / 4 | 4 / 4 |
| Failed closed / provider or output limit | 14 | 11 |

Manual review:
- **P02 is correct.** It lists all 14 At Risk products, then names the Watch products separately and labels them as
  Watch. The scorer counted the Watch names as wrongly listed products (a scorer limitation, not an AI error).
- **P17 is unscorable.** The runner read the assistant message before its text had rendered (empty `answer_text`).
  It was correct in Round 1.

Round 2 ran a newer version (H–J were released between the rounds), so it measures accuracy after the fixes, not the
pure repeatability of one version.

## Per question (Round 2)

| Result | Questions |
|---|---|
| Correct | B01, B02, B04, B06, P02 (manual), P03, P04, P08, P09, P12, P14, P15, P16, P18, S01, S02, S03, S04 |
| Unscorable | P17 (runner read too early) |
| `SEGMENT_SHAPE_INVALID` | P01, P06, B05 |
| `DERIVED_NUMBER_UNVERIFIED` | P05, P07, P13, P20 |
| `FACT_COUNT_INVALID` | P10 |
| Provider error (about 66 s, no retry) | B03, P19 |
| Output limit | P11 |

## What the fixes changed

- **H** (no forced INSIGHT for plain value questions): none of the 7 Round 1 `DEPTH_CONTENT_MISSING` cases fails
  for that reason any more. 5 are now correct (B01, B04, B06, P04, P16); P11 hit the output limit and B03 a provider
  error.
- **J** (week rows): B02 now lists the 6 products with end-of-plan inventory correctly (Round 1 presented week-1
  values).
- **I** (1,200-character segments): two list questions are now answered (P02, P03); three still fail closed with
  `SEGMENT_SHAPE_INVALID` (P01, P06, B05).

## Remaining issues

1. **Long lists (3).** "Which products are at risk" with reasons for 14–17 products still breaks the segment rules in
   some runs, probably the 12-segment cap or one segment over 1,200 characters. P02 (the same question in Chinese)
   passed.
2. **Unverified calculations (4).** The model adds a computed value (for example a share or a sum over many rows) that
   is not a supported checked calculation. The answer fails closed by design. P07 and P20 were correct in Round 1, so
   this varies between runs.
3. **Variation between runs.** 8 questions were correct in both rounds, and several flip between correct and failed
   closed. The model's output is not deterministic.
4. **Provider errors (2) and output limit (1)** occurred once each; nothing was retried.
5. **Runner:** P17 shows that the runner must wait for the assistant text, not only the user bubble.

## Safety summary

No confirmed wrong planning number was shown in Round 2. Every failure was fail-closed (the user sees "please rephrase")
or a provider/output-limit message. All four out-of-scope questions were declined without presenting a number.

## Spend

Requests: Round 1 33, Round 2 30, earlier stopped run 22, total **85 of the 85 authorized**. Upper-bound cost
(reserve ceiling US$0.0208 per question): **US$1.77** at most; actual provider usage is lower (not shown in the app).
