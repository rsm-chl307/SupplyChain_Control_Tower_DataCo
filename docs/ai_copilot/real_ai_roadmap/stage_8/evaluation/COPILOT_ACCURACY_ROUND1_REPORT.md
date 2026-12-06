# Copilot accuracy evaluation — Round 1 report (after fixes D–G)

Date: 2026-12-06. App: Demo `7be3677` (main `f83d7c0`) after the Owner's Reboot. Bank: `COPILOT_ACCURACY_BANK_V1.json`
(30 questions, expected answers computed from engine outputs before any AI call). Evidence:
`../evidence/COPILOT_ACCURACY_ROUND1.json`. Earlier stopped run before fixes: `COPILOT_ACCURACY_ROUND1_FINDINGS.md`.

## Result

| | Count | Share |
|---|---|---|
| Correct | **12 / 30** | 40 % |
| Answered (shown to the user) | 16 | 53 % |
| — of which correct | 12 | 75 % of answers |
| — of which wrong or incomplete | 2 (P03, B02) | |
| — safe declines counted as answered | 4 (S01–S04, all correct) | |
| Failed closed (nothing shown) | 14 | 47 % |

Change against the stopped pre-fix run (5 / 22 correct): plant questions (P13 aside), "highest risk" (P07), product
values (P17, P19) and the "why at risk" question (P20) are now correct.

Requests: 33 in this round (30 recorded plus 2 re-asked after stale reads and P16, which may have been in flight when
the run was stopped). Total used: 55 of 82. Upper-bound cost so far: US$1.14.

**Runner incident:** two results (P08, P11) were first read from the previous question's screen. The run was stopped,
the runner fixed (a result counts only when the user bubble shows the current question, or when a failure message that
was not on screen before the click appears), and both questions were asked again. The invalid reads are kept under
`invalid_stale_reads` in the evidence file.

## Per question

| Result | Questions |
|---|---|
| Correct | P07, P08, P12, P14, P15, P17, P19, P20, S01, S02, S03, S04 |
| Wrong / incomplete | P03 (4 of 5 Watch products listed), B02 (week-1 inventory presented as ending inventory; 2 of 6 right, 4 wrong) |
| `DEPTH_CONTENT_MISSING` | P04, P11, P16, B01, B03, B04, B06 (7) |
| `SEGMENT_SHAPE_INVALID` | P01, P05, P06, B05 (4) |
| `DERIVED_NUMBER_UNVERIFIED` | P09, P13, P18 (3) |
| `FACT_COUNT_INVALID` | P10 |
| `FACT_SOURCE_NOT_FOUND` | P02 |

## Causes

1. **`DEPTH_CONTENT_MISSING` (7, the largest group).** The depth rule raises every `risk_analysis` or
   `capacity_analysis` answer to ANALYTICAL, which requires an INSIGHT segment. Simple value questions ("What is the
   ending inventory of Daypack 20L?") are now routed to `risk_analysis` (fix B), so they inherit this requirement, and
   the model answers with a FACT only. The prompt rule added in fix C did not change this.
2. **`SEGMENT_SHAPE_INVALID` (4): long lists.** Listing 14–17 products with reasons needs more text than the segment
   limits allow (at most 12 segments of 600 characters each). All four are "which products are at risk" questions.
3. **`DERIVED_NUMBER_UNVERIFIED` (3).** The model computed a value (for example a total over many rows or a plant
   rate) that is not one of the supported checked calculations.
4. **B02 is a wrong answer that passed the checks.** The Buyer read `inventory_analysis`, which holds only the first
   24 product-plant-week rows (week 1). The model presented week-1 inventory as "ending inventory". Every number matched
   a source value, so the numeric checks passed; the meaning did not. The horizon-end value is in `risk_analysis`
   (`Ending_Inventory` on `risk_detail`).
5. P03 omitted one of five Watch products; P02 cited a field that is not in the result; P10 had no or too many facts.

## Options for the next step (Owner decision)

| # | Change | Effect | Kind |
|---|---|---|---|
| H | Raise to ANALYTICAL only when the question asks why/how/impact; a plain value question on a risk or capacity section stays DIRECT (no INSIGHT needed). | Addresses 7 of 14 fail-closed answers. | Validation rule |
| I | For list questions allow longer segments (for example 1,200 characters) within the unchanged total caps (1,400 / 3,600 / 6,000). | Addresses the 4 list questions. | Validation limit |
| J | Label `inventory_analysis` rows as week rows in the tool result and route horizon-end inventory questions to `risk_analysis`; mark truncated sections. | Prevents the B02 type of wrong answer. | Prompt + result label |
| K | Leave the computation rule unchanged (the 3 `DERIVED_NUMBER_UNVERIFIED` cases are fail-closed by design). | No change. | — |

Round 2 (repeat for stability) has not been run. 27 requests remain of 82.

## Owner decision and implementation (2026-12-06)

Owner approved H, I and J and 3 more requests (85 in total, ceiling about US$1.77) so Round 2 runs all 30 questions.

- **H:** `structured_answer_check` takes `content_depth`. The length allowance still uses the raised depth (risk and
  capacity sections are ANALYTICAL), but the INSIGHT/RECOMMENDATION requirement uses the question's own depth, raised
  only for a what-if (DECISION). `parse_explanation` passes both. Prompt wording updated to match.
- **I:** `MAX_SEGMENT_CHARS` 600 → 1,200. Total caps per depth unchanged (1,400 / 3,600 / 6,000).
- **J:** prompt only (no tool-result schema change): the routing guide says `inventory_analysis` product rows are single
  weeks covering only the first weeks and sends end-of-plan product inventory/backlog questions to `risk_analysis`;
  the explanation rule says a record with an `Order_Date` is a single-week value and must never be presented as an
  ending value. A truncation field in the tool result was not added, because that would change the closed result schema.
- Tests: new list-segment and content-depth cases in `tests/test_stage8_structured_answer.py`; related files OK (82).
  Offline end-to-end probe: a FACT-only answer to "What is the ending inventory of Daypack 20L?" is accepted; the same
  answer to "Why is Daypack 20L at risk?" is rejected with `DEPTH_CONTENT_MISSING`.
