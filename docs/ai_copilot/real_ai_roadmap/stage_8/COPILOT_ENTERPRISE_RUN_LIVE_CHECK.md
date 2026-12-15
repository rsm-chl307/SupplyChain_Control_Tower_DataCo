# Copilot live check on the enterprise default plan — 2026-12-14

- **Owner request:** "修正 Copilot 簡報被擋的問題，授權擴充並測試；ai 測試請規劃在 10 題以下". The Owner gave a temporary password and rebooted the app.
- **App:** the deployed Demo `bc563d0` (source main `db384e7`). The default plan is the extended demo, a line/material run with `Lost_Sales_Pct` 0.
- **Bank:** `evaluation/COPILOT_ENTERPRISE_RUN_BANK_V1.json`, 9 turns in 8 conversations.
- **Evidence:** `evidence/COPILOT_ENTERPRISE_RUN_EVAL.json`.
- **Spend:** 9 requests, then 2 re-run requests (11 in total). The upper bound is US$0.44 (11 × the US$0.04 ceiling); actual spend is lower.
- **Re-run evidence:** `evidence/COPILOT_ENTERPRISE_RUN_EVAL_RERUN.json` (RE05 and RE06 with `--debug-drafts`, 2026-12-15).

Scoring is against Planning Engine output for the same configuration (`examples/planning/synthetic_enterprise`, Baseline), never against AI output.

## Result

**Main result:** the Copilot brief prepares and answers on the default plan. Before the fix it was BLOCKED.

| Outcome | Count |
|---|---|
| CORRECT | 6 |
| PARTIAL | 1 |
| No answer (fail-closed) | 1 |
| Not scorable (UI timeout) | 1 |

No answer contained a wrong number.

| Turn | Question (short) | Outcome | Engine check |
|---|---|---|---|
| RE01.1 | This week's status, fulfillment rate | PARTIAL | See note 1. |
| RE01.2 | Tightest plant, from which week | CORRECT | P1, horizon Unmet_Workload 1,484.31; P2 359.35; P3 119.57; P1 first short 2017-01-08. |
| RE02.1 | Top three risk products and shortfall | CORRECT | See note 2. |
| RE03.1 | Top product's first shortfall and recovery | CORRECT | Trail Running Shoe: first in-week shortfall 2017-02-05, first zero stock 2017-01-15, no recovery in the horizon. |
| RE04.1 | What happens to unfilled demand, what share | CORRECT | Baseline uses CARRY_FORWARD with Lost_Sales_Pct 0. This is the new brief field. The status badge said "partial answer" although the answer was complete. |
| RE05.1 | Which material is shortest, which PO to expedite | NOT SCORABLE | See note 3. |
| RE06.1 | Limitations and assumptions of the plan | FAIL_CLOSED | See note 4. |
| RE07.1 | Fulfillment-rate difference vs Combined Stress | CORRECT | 97.72% vs 87.66%, −10.06 pp. |
| RE08.1 (en) | Largest plant-week capacity shortfall | CORRECT | P1, 2017-03-26, 178.98 hours. |

**Note 1 (RE01.1):** the Copilot read "this week" as the last plan week. It gave 2017-04-23 with a weekly rate of 77.52% and ending backlog 17,496.43, and both numbers are correct for that week. In the app, "This week" means planning week 1 (2017-01-08, weekly rate 99.91%).

**Note 2 (RE02.1):**
- The top three are Trail Running Shoe, Road Running Shoe and Hiking Boot.
- Their Current_Demand_Unfulfilled_Qty values are 28,153.20, 24,215.56 and 18,077.69.
- The answer said that these values are not ending backlog.

**Note 3 (RE05.1):**
- The snapshot shows the password form again, so the browser session was lost, probably by an app restart or a sleep of the test machine; the turn took 4.2 h.
- The Copilot has no material data this phase, so an honest partial answer was expected.

**Note 4 (RE06.1):**
- The number check rejected the draft with EX_DERIVED_NUMBER_UNVERIFIED, so no answer was shown. This is safe, but the user gets nothing.
- The cause was not visible without the debug view.

## Re-run of RE05 and RE06 (2026-12-15)

**RE05.1 — CORRECT (honest decline).**
- The answer says no material or PO data is available, so it cannot name a material or a PO. It suggests asking about product shortfalls instead. No number was invented.
- Wording issue: it says "此計畫不包含原物料或採購單資料". The plan does contain them; the Copilot only cannot read them.

**RE06.1 — CORRECT, shortened.**
- The answer lists these limitations:
  - priority ranking, with backlog served first;
  - Order_Date as the week receipts are usable;
  - weekly buckets with changeover not sequenced within the week;
  - planned POs assumed on time, with needs inside the supplier lead time reported as past-due releases. This is one of the two new reviewed limitations.
- The code removed one segment it could not verify, and the app showed the "part removed" note.
- In the first run the whole answer failed closed. The failure depends on what the model writes, not on the brief.

**RE04.1 badge:** "partial answer" is the answer status the model chose. It is not a code rule, so no code change.

**Final tally (9 turns):** 8 CORRECT and 1 PARTIAL (RE01.1). There were no wrong numbers and no unanswered turns.

## Findings

1. **Fixed:** the brief contract extension works on the deployed plan. Lost_Sales_Pct and the derived policy are used in answers (RE04.1).
2. **"This week" meaning (RE01.1):** the Copilot does not know that the app's "This week" is planning week 1. A fix would need a Copilot instruction or a brief field. That is new Copilot logic, so it needs an Owner decision.
3. **Limitations question (RE06.1):** it answered on the re-run, with one unverifiable segment removed. No code change.
4. **RE05.1:** it was re-run and declined honestly. Its wording could say "the Copilot cannot read" instead of "the plan has no". That is a Copilot instruction change, so it needs an Owner decision.
5. **Wording:** RE01.2 still says 未滿足工作量 instead of the WP-10 display term 產能缺口. This is minor and comes from the field name.
