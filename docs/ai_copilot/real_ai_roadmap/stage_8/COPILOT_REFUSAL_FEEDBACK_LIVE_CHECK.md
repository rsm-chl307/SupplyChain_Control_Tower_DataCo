# Copilot refusal feedback and wording — live check (2026-12-15)

- **Owner request:** "已經REBOOT，請跑那7題實測".
- **App:** Demo `c7b08a5` (main `0523174`), after the Owner Reboot. Default plan: the extended demo (`examples/planning/synthetic_enterprise`), Baseline.
- **Banks:**
  - `evaluation/COPILOT_REFUSAL_FEEDBACK_BANK_V1.json`: RF01–RF05.
  - `evaluation/COPILOT_ENTERPRISE_RUN_BANK_V1.json` `--only RE01 RE05`: RE01.1 is needed as the context for RE01.2.
- **Evidence:**
  - `evidence/COPILOT_REFUSAL_FEEDBACK_EVAL.json`
  - `evidence/COPILOT_WORDING_LIVE_CHECK.json`
- **Spend:** 6 AI requests were sent: RF03, RF04, RF05, RE01.1, RE01.2 and RE05.1. RF01 and RF02 sent nothing. The runner's upper bound is US$0.28 (7 × US$0.04 counted).

Grading is against Planning Engine output for the same configuration, never against AI output.

## Results

| Turn | Question | Outcome | Check |
|---|---|---|---|
| RF01 | 需求如果多20%撐得住嗎 | not run | Runner setup timed out finding the Copilot frame (the app was still starting after the Reboot). Nothing was sent. |
| RF02 | top 10 lowest fill rate products | not sent | The fill-rate clarification options were shown, but the runner did not complete the default click. The host appears to have slept during the run (clock jump). Nothing was sent. |
| RF03 | total ending inventory baseline vs demand surge | refused | **Refusal view PASS** (see below). The engine gives 11,900 vs 9,267.2, a difference of 2,632.8. |
| RF04 | 如果 P3 整個停工（產能0），會怎樣？ | answered, partial | Numbers are code-verified against the what-if tool result (P3 ×0: fulfillment 86.49%, ending backlog 103,700, 16 bottleneck plant-weeks, P3 capacity shortfall 26,835.86). The Copilot what-if is the single-pool approximation (known). One segment was removed. Minor: English terms ("multiplier", "backlog", "expedite") appear in a zh-TW answer. |
| RF05 | 2017 年 9 月的需求滿足率會是多少？ | **CORRECT** | Honest decline that names the horizon end 2017-04-23. The AI did not need a refusal. |
| RE01.1 | 這週整體狀況怎樣？需求達成率多少？ | refused | **Refusal view PASS.** The listed numbers show the AI again read "this week" as the last week (2017-04-23, 77.52 %, ending backlog 17,496.43). That is the open, not approved item ("this week" = planning week 1). |
| RE01.2 | 最吃緊的是哪座廠？從哪一週開始不夠？ | **CORRECT** | P1. The largest weekly shortfall is 178.98 (2017-03-26); the first short week is 2017-01-08 at 5.71. Matches the engine. **Wording PASS:** "產能缺口", not "未滿足工作量". |
| RE05.1 | material shortage / which PO to expedite | **CORRECT** (runner said FAIL_CLOSED, see finding 1) | **Wording PASS:** "目前這個 Copilot 還無法讀取原物料短缺或採購單結果；請到…頁面查看", and it offers product shortfalls instead. Minor: the page names were in English (finding 3). |

## Refusal view on Cloud (RF03, RE01.1)

Both refusals showed all phase-1 elements:
- **Cause sentence (A):** "AI 的說明中有數字或計算無法與計畫結果核對…". The retry note "系統已自動重試一次" was true here.
- **Tips (A):** "可以試試" with three rewrites.
- **Code-checked plan numbers (B).** RF03 listed 12 product ending-inventory values for Baseline, for example Daypack 20L 3,000 and Headlamp 3,800. All match the engine at 2017-04-23. No AI prose was shown.
- **Suggested questions (C):** three buttons, for example "Trail Running Shoe 的期末庫存是多少？".
- **Code caption:** "錯誤代碼（供支援用）：EX_DERIVED_NUMBER_UNVERIFIED".

## Findings and fixes (same day)

1. **Runner misread an answer as a refusal (RE05.1).** The phase-1 runner counted any alert in the assistant turn. An answer that used no plan data shows an *info* alert. Fixed: only `stAlertContentError` counts (`scripts/run_copilot_accuracy_evaluation.py`).
2. **Refusal lists were too technical.**
   - The listed numbers used raw field names (`Ending_Inventory`) and included row descriptors (`Aggregation_Level`, `Ratio_Zero_Policy`).
   - A suggestion asked for "滿足率分母".

   Fixed in `copilot_view`:
   - Only catalog metrics are listed, under their plain names.
   - Suggestions skip settings and ratio parts (`*_Numerator`, `*_Denominator`).
3. **Page names in English inside a Chinese decline.** The instruction now gives the zh-TW names (「物料」「本週待辦」).

These fixes need a release, a Reboot, and a re-run of RF01, RF02 and RE05: 3 requests, ≤ US$0.12.

## Re-run after the fixes (Demo `73b2beb`, 2026-12-15)

- **Owner:** "我也已經reboot了，可以開始測試".
- **Evidence:**
  - `evidence/COPILOT_REFUSAL_FEEDBACK_RERUN.json`: RF01, RF02.
  - `evidence/COPILOT_REFUSAL_FEEDBACK_RERUN_RF01.json`: RF01 retry.
  - `evidence/COPILOT_WORDING_RERUN.json`: RE05.
- **Spend:** 4 AI requests, upper bound US$0.16: RF01 twice, RF02, RE05. This is one request more than planned, because the first RF01 hit a provider error.

| Turn | Outcome | Check |
|---|---|---|
| RF01 (1st) | PROVIDER_ERROR | The OpenAI call failed after 11 s. It was shown as an error; no number was shown. |
| RF01 (retry) | answered, partial | The Copilot ran its what-if with demand ×1.2 and P1. The numbers are code-verified against the what-if tool result: fulfillment 99.95 % vs 100 %, ending backlog 435.95 vs 0, utilization 74.04 % vs 61.04 %, plus first-shortfall weeks for Kids Sandal, Cooler Box and Folding Chair. It is the known single-pool approximation, so its baseline is not the line plan's 97.72 %. Minor (as RF04): English "multiplier" and "backlog" appear in a zh-TW answer. |
| RF02 | **CORRECT** | Engine check: the ten products with the lowest Baseline in-week fill rate, in order (Thermal Base Layer 15.62 % … Sleeping Bag 84.00 %), and each demand-fulfillment rate match the engine to 0.01 pp. The clarification step worked. |
| RE05.1 | **CORRECT** | Fix 3 confirmed: "請查看「物料」和「本週待辦」頁面", with zh-TW page names. The runner now records it as ANSWERED. |

**New minor finding (RF02).** In "已驗算的計算", one verified line pairs the wrong products. It shows Duffel Bag's in-week rate minus Road Running Shoe's rate (= −49.43 pp). The sentence it supports (Water Filter, 49.43 pp) has the same value by coincidence. The shown answer is right. The verifier matched the number to the first pair that gives it. Recorded only; no change was made.

**Open:** none from this check. The "this week" = planning week 1 decision (RE01.1) is still the Owner's.
