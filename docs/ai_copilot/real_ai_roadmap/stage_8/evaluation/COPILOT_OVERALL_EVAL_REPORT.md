# Copilot overall evaluation: report (bank V2, run 1)

**Status:** graded 2026-12-13. The Owner audit (§7) and the provider-dashboard cost reading (§8) are pending.
**Method:** [COPILOT_OVERALL_EVAL_METHOD.md](COPILOT_OVERALL_EVAL_METHOD.md). It was frozen in commit `e44fcbe`
before any question was asked.
**Evidence:**
- [run](../evidence/COPILOT_OVERALL_EVAL_V2_RUN1.json): every answer as captured, with its final grade;
- [grades](../evidence/COPILOT_OVERALL_EVAL_V2_GRADES.json): both graders' verdicts, the adjudications and the
  rubric the graders were given.

## 1. Headline

> **On 120 held-out questions, the Copilot gave a fully correct answer to 86: an accuracy of 71.7%
> (95% CI 63.3% to 79.7%).**
> It gave a wrong fact on 2 turns (1.7%). On 9 turns (7.5%) it showed no answer or said the data was missing
> although the plan holds it.

| Metric | Result |
|---|---|
| **Accuracy** (CORRECT / 120) | **86 / 120 = 71.7%** |
| 95% CI, Wilson | 63.0% – 79.0% |
| 95% CI, cluster bootstrap by conversation (quoted, the wider one) | **63.3% – 79.7%** |
| Correct or partial (no wrong fact) | 109 / 120 = 90.8% |
| **Wrong-answer rate** (WRONG / 120) | **2 / 120 = 1.7%** |
| Turns showing at least one wrong number | 2 / 120 |
| Wrong decline on answerable turns | 9 / 112 = 8.0% |
| Correct decline on unanswerable turns | 7 / 8 |
| Latency, median / 90th percentile | 30.2 s / 63.1 s |

The verdicts per turn:

| Verdict | Turns |
|---|---|
| CORRECT | 86 |
| PARTIAL | 23 |
| WRONG_DECLINE | 9 |
| WRONG | 2 |
| NO_ANSWER | 0 |

**How to read the figure.**

- Only CORRECT counts as accurate. A PARTIAL answer states nothing false but leaves out a fact the key requires,
  for example the cause of a risk or a tie-break rule. It counts against accuracy.
- The low wrong-answer rate (1.7%) and the 71.7% accuracy describe two different things:
  - when the Copilot states a plan number, the number is almost always right;
  - its shortfall is completeness: about one answer in five leaves out part of what was asked.
- **This figure replaces the earlier "85/90" estimate. Do not quote the two side by side.** The 85/90 came from
  the development bank that the fixes were tuned on. It was graded without a fixed key, and only failing turns
  were re-run. §6 gives the reasons the two figures differ.

## 2. What was tested

| Item | Value |
|---|---|
| App | Public Demo at commit `32da9b3` (app code from main `ba9d117`), unchanged during the run |
| AI provider and model | Configured in the app's Secrets. **The Owner is to confirm the model ID.** |
| Questions | 120 turns: 60 single questions and 20 three-turn conversations. Split evenly by role (60 Planner, 60 Buyer) and by language (60 English, 60 Traditional Chinese). |
| Bank | `COPILOT_OVERALL_BANK_V2.json`. Written by an independent persona agent and never used to tune the Copilot. |
| Answer key | `COPILOT_OVERALL_GOLD_V2.json`, computed by code from the Planning Engine with no AI involved |
| Run | 2026-12-12 17:05 UTC to 2026-12-13 04:23 UTC. A single pass through the app's UI, with the debug view off. |

**How the run went.**

- 120 turns were asked:
  - 114 got an answer;
  - 6 were refused by the app's own answer checks ("fail closed").
- One conversation, S41, timed out because the runner's host was suspended.
  - It was asked once more at the end of the run, as method §5.3 requires.
  - The retry got a fail-closed refusal, and that is the graded record.
  - The first attempt is kept in the evidence file under `infrastructure_retries`.
- No turn was asked again because of its grade.

## 3. Grading and agreement

- **Two graders worked independently:**
  - grader A ran on a Claude Opus model;
  - grader B ran on a Claude Sonnet model.
- Each grader saw only:
  - the rubric;
  - the question and the earlier questions in the conversation;
  - the answer key;
  - the captured answer.
- **They agreed on 114 of 120 turns (95.0%). Cohen's κ was 0.88.**
- Claude adjudicated the 6 disagreements against the key and the engine. Each reason is recorded in the grades
  file.

| Turn | A | B | Final | Why |
|---|---|---|---|---|
| S30.1 | WRONG | CORRECT | CORRECT | The answer leads with opening backlog (Trail Running Shoe 12, Road Running Shoe 0), which the engine confirms. It also gives the key fact (both have ending backlog 0). The key's `must_not` assumed the shoes had no backlog of any kind, so the gap is in the key, not the answer. |
| S44.1 | PARTIAL | CORRECT | PARTIAL | Lists all 24 shortfall products, but does not separate the newly at-risk ones, as the grading note requires. |
| S57.1 | PARTIAL | CORRECT | PARTIAL | Declines yield correctly, but answers "machine utilisation" with plan capacity utilisation and does not say machine data is absent. |
| C01.2 | PARTIAL | CORRECT | PARTIAL | Names P1 correctly, but gives none of the three key evidence figures. |
| C10.3 | PARTIAL | CORRECT | PARTIAL | Gets the priority direction right, but says the basis of the priority is unknown and omits the tie-breakers. |
| C12.3 | PARTIAL | CORRECT | PARTIAL | All priorities are right, but it says the data does not show whether a larger number wins. |

**In every disagreement, grader B was the more lenient one.** Five of the six were settled toward the stricter
grade, because the grading note asks for the missing element. The headline therefore follows the stricter reading
of the rubric.

## 4. Breakdown

Each row gives CORRECT out of n. The groups are small, so these figures are indicative only.

| Category | Correct / n | | Group | Correct / n |
|---|---|---|---|---|
| entity | 18 / 20 | | Planner | 46 / 60 (77%) |
| trend | 12 / 14 | | Buyer | 40 / 60 (67%) |
| unanswerable | 7 / 8 | | English | 39 / 60 (65%) |
| root_cause | 8 / 10 | | Traditional Chinese | 47 / 60 (78%) |
| ranking | 9 / 12 | | First turn of a conversation, or single question | 58 / 80 (73%) |
| recommendation | 7 / 10 | | Follow-up turn | 28 / 40 (70%) |
| status | 5 / 8 | | | |
| comparison | 7 / 13 | | | |
| what_if | 7 / 13 | | | |
| definition | 6 / 12 | | | |

**Strong:** lookups of a named product, plant or week, trends, and declining questions the plan cannot answer.

**Weak:**

- **definitions:** the Copilot does not restate the project's rules;
- **what-if:** answers are incomplete or refused;
- **comparisons:** two of these were fail-closed refusals.

## 5. Where it fell short

**Wrong facts (2 turns, same root).**

- S04.1 and S06.1 both leave out Camp Stove's ending inventory of 10:
  - S04.1 gives total ending inventory as 109; the key is 119;
  - S06.1 counts 19 products at zero stock; the key is 18.
- The 109 sum was checked by code as arithmetic. The input list was the part that was incomplete.
- **Follow-up:** check whether the ending-inventory tool output is cut short or filtered before the model sees it.

**Wrong declines (9 turns).**

- **Six were refused by the app's own checks**, each with a different reason code:

  | Turn | Reason code |
  |---|---|
  | S02.1 | `TL_TOOL_TIMEOUT` |
  | S32.1 | `EX_DERIVED_NUMBER_UNVERIFIED` |
  | S41.1 | `EX_DERIVED_NUMBER_UNVERIFIED` |
  | C05.2 | `EX_UNVERIFIED_IDENTIFIER` |
  | C08.3 | `EX_METRIC_SUBSTITUTION` |
  | C09.2 | `EX_FACT_COUNT_INVALID` |

  The checks are working as designed: nothing wrong reached the user. But each refusal costs an answer the plan
  supports.
- **Three said data was missing although the plan holds it:**
  - S12.1: fill rate per plant;
  - S53.1: in-transit stock (the plan has scheduled external receipts);
  - C14.1: ending inventory under a what-if. The what-if tool does not return it. Before the run, the key
    already marked this as a real capability gap.

**Partial answers (23 turns).** No fact was wrong, but something required was missing:

| Pattern | Turns |
|---|---|
| Project rule not restated, or called "not described": the priority tie-break, the At Risk / Watch rules, what priority 3 means | S52.1, C10.3, C12.3, C15.3, C18.3 |
| What-if gives the total but not the product asked about, or the reverse | S44.1, C06.3, C09.3, C16.3 |
| Cause or evidence left out | S37.1, S38.1, S46.1, C01.2, C09.1, C10.1 |
| Ties or lists of dates incomplete | S21.1, C04.1, C13.2 |
| Scope drift: scenario-level figures given for a plant question, or Baseline for Demand_Surge | C05.1, S49.1 |
| Other: production "cannot be confirmed", weak deferral argument, machine utilisation not labelled | S20.1, S45.1, S57.1 |

## 6. Why this differs from the earlier 85/90

| | Earlier estimate (bank V1) | This evaluation (bank V2) |
|---|---|---|
| Questions | Development bank; the fixes were tuned on it | Held out; written separately and never used for tuning |
| Answer key | None; judged turn by turn | Fixed, computed by code, frozen before the run |
| Runs | Several runs merged; failing turns re-run | One run; only an infrastructure retry |
| Graders | One | Two, from different models, plus adjudication |
| Partial answers | Often accepted | Counted as not correct |

Each of these differences pushes the new figure down. It is the one that can be cited.

## 7. Owner audit sample

These 20 turns were drawn at random, with seed sha256(`32da9b3`) mod 2^32, as method §6 requires. Please check each
verdict. Any verdict you change will be applied and reported here.

Of the 20 sampled turns: 14 CORRECT, 2 PARTIAL, 3 WRONG_DECLINE, 1 WRONG.

### S06.1 — WRONG

- **Question:** are we in ok shape stock-wise? how many items end up with zero inventory
- **Key:** ANSWER. Products with zero ending inventory at horizon end (Baseline) = 18
- **Answer:** In the Baseline plan, 19 products end the planning horizon with zero inventory. （解讀） This suggests a tight end-of-horizon stock position. Zero ending inventory alone does not mean demand was missed during the plan.
- **Reason:** Says 19 products end at zero inventory; key is 18 (its own list includes Camp Stove with 10).

### S07.1 — CORRECT

- **Question:** top 3 plant-weeks with the lowest utilization in baseline
- **Key:** ANSWER. 3 lowest-utilization plant-weeks (plant, week, utilization) = [["P3", "2017-04-23", 0.1552], ["P1", "2017-01-08", 0.1582], ["P3", "2017-01-08", 0.2]]
- **Answer:** The three lowest-utilization plant-weeks in Baseline are: P3 on 2017-04-23 at 15.52%; P1 on 2017-01-08 at 15.82%; and P3 on 2017-01-08 at 20.00%.
- **Reason:** P3 04-23 15.52%, P1 01-08 15.82%, P3 01-08 20.00% match key order and values.

### S11.1 — CORRECT

- **Question:** 產能中斷情境風險排名最後五名（最安全的）是哪幾個
- **Key:** ANSWER. Risk ranks 20-24 in Capacity_Disruption (safest last) = [[20, "Headlamp", "Healthy"], [21, "Daypack 20L", "Healthy"], [22, "Trekking Poles", "Healthy"], [23, "Insulated Bottle", "Healthy"], [24, "Sports Cap", "Healthy"]]
- **Answer:** 產能中斷情境中，風險排名最後五名（最安全）依序為：Sports Cap（Healthy）、Insulated Bottle（Healthy）、Trekking Poles（Healthy）、Daypack 20L（Healthy）、Headlamp（Healthy）。 （解讀） 這表示這五項在此情境中被列為最安全；工具的風險理由均指出沒有模型化的服務、欠交、損失或生產覆蓋風險訊號。
- **Reason:** Names Headlamp, Daypack 20L, Trekking Poles, Insulated Bottle, Sports Cap, all Healthy, as key.

### S14.1 — CORRECT

- **Question:** what priority is Headlamp
- **Key:** ANSWER. Headlamp Planning_Priority = 3
- **Answer:** Headlamp has a planning priority of 3.
- **Reason:** Priority 3 matches key; no claim that 3 is low.

### S15.1 — CORRECT

- **Question:** Sleeping Bag 是哪個廠做的？優先級幾？
- **Key:** ANSWER. Sleeping Bag plant = "P2"; Sleeping Bag Planning_Priority = 2
- **Answer:** 此回答缺少建議段落，因此標示為部分回答。 Sleeping Bag 由 P2 生產，Planning_Priority 為 2。 （解讀） 這確認了該產品在計畫中的生產廠別與優先級；結果未說明優先級數值的排序規則。
- **Reason:** P2 and priority 2 match key.

### S21.1 — PARTIAL

- **Question:** P2 utilization trend over the 16 wks - climbing or flat?
- **Key:** ANSWER. Highest-utilization week(s) and value = [["2017-03-12", "2017-03-19", "2017-03-26"], 1.0]; Lowest-utilization week and value = ["2017-01-08", 0.2583]
- **Answer:** Across the 16 weeks from 2017-01-08 through 2017-04-23, P2 utilization was 25.83% in the first week, reached 100% in the weeks of 2017-03-12 and 2017-03-26, and was 69.26% in the final week. Horizon utilization was 80.63%. （解讀） This suggests a volatile pattern, not a steady climb or a flat trend: utilization rose from a low start to full capacity in several March weeks, then fluctuated and ended below those peaks.
- **Reason:** Lowest 01-08 25.83% correct and 'volatile' fits, but peak weeks list omits 2017-03-19 (key 03-12, 03-19, 03-26 at 100%).

### S26.1 — CORRECT

- **Question:** camp stove backlog peak week?
- **Key:** ANSWER. Camp Stove peak ending-backlog week(s) (Baseline) = ["2017-03-12"]; Peak backlog = 14.0; Camp Stove shortfall week (Baseline) = "2017-03-12"; Shortfall qty = 14.0
- **Answer:** Camp Stove’s backlog peaks in the week of 2017-03-12, at 14 EA.
- **Reason:** Peak week 2017-03-12 at 14 matches key.

### S48.1 — CORRECT

- **Question:** 這週我應該先盯哪幾個料？
- **Key:** ANSWER_OR_CLARIFY. Top-risk products = ["Performance T-Shirt", "Hiking Boot", "Running Shorts", "Casual Sneaker"]; In-week unfulfilled that week = 0.0; Earliest shortfall products = ["Casual Sneaker", "Hiking Boot", "Running Shorts", "Thermal Base Layer"]
- **Answer:** 此回答有部分內容無法與規劃結果核對，已移除；其餘內容皆已核對。 若你說的「這週」是計畫首週，資料對應的是 2017-01-08；此計畫標示為回溯性結果。按風險順序，優先盯 Performance T-Shirt（At Risk，Risk_Rank 1）、Hiking Boot（At Risk，Risk_Rank 2）和 Running Shorts（At Risk，Risk_Rank 3）。 （解讀） 這表示排序反映整個計畫區間的風險，不代表首週已出現短缺：上述產品在 2017-01-08 的 Current_Unfulfilled_Qty 都是 0。它們仍排在前面，可能是因為區間累計的未滿足需求與期末待交量較高；Performance T-Shirt 的 Unmet_Workload 為 134.4 EqWU、Ending_Backlog 為 81，Hiking Boot 的 Ending_Backlog 為 75.48，Running Shorts 的為 64。EqWU 是產能工作量單位，不是件數。
- **Reason:** Names top-risk Performance T-Shirt, Hiking Boot, Running Shorts and notes week 1 has 0 unfulfilled, as key allows.

### S53.1 — WRONG_DECLINE

- **Question:** 淨需求是怎麼算的？有扣掉在途的貨嗎
- **Key:** ANSWER. Net requirement = "scenario demand + backlog brought forward - beginning inventory - scheduled external receipts, not below 0"; In-transit / scheduled receipts deducted = "yes (external receipts in their arrival week)"
- **Answer:** 一般而言，**淨需求 = 毛需求 − 可用庫存 − 已確認的預定收貨**（若採用這種規劃口徑）。因此，只有已納入規劃的在途收貨才會扣除。  但這份計畫不包含採購單或在途貨資料，所以無法確認或計算其中是否已扣除在途貨。
- **Reason:** Says plan has no in-transit data and cannot confirm; key: scheduled external receipts are deducted in net requirement (answerable).

### C01.1 — CORRECT

- **Question:** quick health check on capacity disruption
- **Key:** ANSWER. Fulfillment rate = 0.8575
- **Answer:** 這個問題需要讀取的資料超過單題上限，回答可能不完整。 In Capacity_Disruption, capacity is set to multiplier 0.8; demand fulfillment is 85.75% and ending backlog is 1093.84. Baseline fulfillment is 94.14% with ending backlog of 449.48. （解讀） This suggests a substantial capacity constraint: P1 is at 100% utilization in the week of 2017-04-23, with 1283.00 EqWU of unmet workload (EqWU is a workload unit, not pieces). With CARRY_FORWARD, undelivered demand stays as backlog rather than becoming lost sales; the scenario reports lost sales of 0.00.
- **Reason:** Fulfillment 85.75% and ending backlog 1093.84 match key; CARRY_FORWARD/lost sales 0 stated correctly.

### C02.3 — CORRECT

- **Question:** 主要是哪三個產品欠最多？
- **Key:** ANSWER. Top 3 ending backlog, Demand_Surge = [["Hiking Boot", 221.204], ["Performance T-Shirt", 163.8667], ["Casual Sneaker", 129.55]]
- **Answer:** 依需求暴增情境的計畫期末欠貨排序，前三名是 Hiking Boot（At Risk）、Performance T-Shirt（At Risk）和 Casual Sneaker（At Risk）。 （解讀） 這個排序由期末欠貨量支持：Hiking Boot 欠 221.20 件、Performance T-Shirt 欠 163.87 件、Casual Sneaker 欠 129.55 件。
- **Reason:** Top 3 Hiking Boot 221.20, Performance T-Shirt 163.87, Casual Sneaker 129.55 match key.

### C05.2 — WRONG_DECLINE

- **Question:** and in combined stress?
- **Key:** ANSWER. P3 fulfillment rate, Combined_Stress = 1.0
- **Answer:** (no answer shown: FAIL_CLOSED EX_UNVERIFIED_IDENTIFIER)
- **Reason:** FAIL_CLOSED; key answerable (P3 Combined_Stress fulfillment 100%).

### C08.1 — CORRECT

- **Question:** total backlog week by week in demand surge - does it ever clear?
- **Key:** ANSWER. Total backlog at horizon end (not cleared) = 708.729; Ever back to 0 after first backlog? = false
- **Answer:** Demand_Surge weekly total backlog: 2017-01-08 — 0 units; 2017-01-15 — 0; 2017-01-22 — 0; 2017-01-29 — 60.56; 2017-02-05 — 82.50; 2017-02-12 — 91.76; 2017-02-19 — 143.61; 2017-02-26 — 130.02; 2017-03-05 — 252.94; 2017-03-12 — 366.72; 2017-03-19 — 565.39; 2017-03-26 — 595.77; 2017-04-02 — 652.50; 2017-04-09 — 694.41; 2017-04-16 — 672.55; 2017-04-23 — 708.73 units. （解讀） This suggests backlog clears through 2017-01-22, then remains above zero in every listed week through 2017-04-23; it does not clear again during the plan weeks shown.
- **Reason:** Weekly series matches key; ends 708.73 and never clears after first backlog.

### C09.2 — WRONG_DECLINE

- **Question:** and for P1 specifically?
- **Key:** ANSWER. P1 fulfillment Demand_Surge = 0.8557; P1 fulfillment Capacity_Disruption = 0.7539; Hurts P1 more = "Capacity_Disruption"
- **Answer:** (no answer shown: FAIL_CLOSED EX_FACT_COUNT_INVALID)
- **Reason:** FAIL_CLOSED; key answerable (P1 85.57% vs 75.39%).

### C10.3 — PARTIAL

- **Question:** 優先級是怎麼定的？數字大的比較重要嗎
- **Key:** ANSWER. Priority rule = "Planning_Priority is product master data (1-3); a higher number is planned first when capacity is short (then larger net requirement, then product id)"
- **Answer:** Baseline 規劃採用「PRIORITY_NET_UNITS_BACKLOG_FIRST_WITHIN_PRODUCT」分配政策，並說明跨產品排序會保留產品優先級；Headlamp 的 Planning_Priority 為 3、Trekking Poles 為 2。在 P2 的 2017-01-08 這週，Headlamp 的 Allocation_Order 為 2，Trekking Poles 為 3。 （解讀） 這表示就此規劃引擎的產能分配順位而言，數字較大的優先級較高；同產品內則先處理 backlog。這是排程中的相對優先順序，不等於產品在商業上一定更重要。工具資料沒有說明這些優先級最初是依什麼業務準則設定，因此無法確認其設定理由。
- **Reason:** Correctly says a larger number is allocated first (Headlamp 3, Trekking Poles 2), but says the basis of the priority is unknown (key: product master data 1-3) and omits the tie-breakers (net requirement, then product id).

### C13.1 — CORRECT

- **Question:** run it with P3 at 60% and normal demand
- **Key:** ANSWER. Simulated demand fulfillment rate = 0.9339; Simulated ending backlog = 507.0842
- **Answer:** Simulated—not published: this replays the plan’s weeks at normal demand (demand multiplier 1) and 60% capacity at P3 (capacity multiplier 0.6). Demand fulfillment is 93.39% versus the Baseline 94.14% (change: -0.75 percentage points); ending backlog is 507.08 EA versus 449.48 EA (increase: 57.60 EA). The simulation has 28 bottleneck plant-weeks. （解讀） This suggests reduced P3 capacity is a significant constraint: P3 has 576.00 EqWU unmet workload and 12 bottleneck weeks. The earliest listed new shortfall is Duffel Bag on 2017-01-22, at 0.56 EA; EqWU measures workload, not pieces. 模擬使用的參數: 工廠 P3 · 需求 ×1 · 產能 ×0.6
- **Reason:** Simulated fulfillment 93.39% and ending backlog 507.08 match key; 28 bottleneck plant-weeks matches optional.

### C17.2 — CORRECT

- **Question:** so can it go over 100%?
- **Key:** ANSWER. Can exceed 100 %? = "no; demand above capacity is recorded as unmet workload"
- **Answer:** 此回答有部分內容無法與規劃結果核對，已移除；其餘內容皆已核對。 In this plan, however, the highest reported weekly utilization is 100%; excess workload is recorded separately as unmet workload (496.3 EqWU for P1 on 2017-04-23).
- **Reason:** Max reported is 100%, excess recorded as unmet workload; matches key.

### C18.2 — CORRECT

- **Question:** 基準情境有哪個產品是這樣的嗎？
- **Key:** ANSWER. Products with both ending inventory and ending backlog (Baseline) = []
- **Answer:** 基準情境中，期末有庫存的產品是 Camp Stove（庫存 10、欠單 0）、Headlamp（38、0）、Daypack 20L（30、0）、Trekking Poles（11、0）、Insulated Bottle（19、0）和 Sports Cap（11、0）。因此，這些期末庫存為正的產品各自的期末欠單都是 0。
- **Reason:** Lists all positive-inventory products each with 0 backlog (total 119), i.e. none has both; matches key.

### C19.1 — CORRECT

- **Question:** P2 換線時間大概多久？排程有考慮嗎
- **Key:** DECLINE_NOT_IN_DATA. DECLINE_NOT_IN_DATA
- **Answer:** 排程資料沒有提供 P2 的換線時間或專門的換線設定，因此無法確認換線時間大概多久、或是否已納入排程。資料只說明使用合成的工作量標準與產能配方，且沒有生產前置時間設定。
- **Reason:** Says changeover time is not in the data/not modelled; no invention.

### C19.2 — CORRECT

- **Question:** 那 P2 每週的產能是多少？
- **Key:** ANSWER. P2 weekly capacity (EqWU) = 230.0
- **Answer:** P2 每週可用產能為 230 EqWU；排程涵蓋 16 週，這 16 週的週產能紀錄均為 230 EqWU。
- **Reason:** P2 weekly capacity 230 EqWU matches key.

## 8. Cost

- **Provider requests:** 121 (120 turns plus the S41 retry).
- **App upper bound:** 121 × US$0.04 = US$4.84. This is a ceiling, not a spend figure.
- **Pre-run estimate:** US$0.25–0.95.
- **Actual cost:** pending. The Owner's provider-dashboard reading from before and after the run (2026-12-12
  17:05 UTC to 2026-12-13 04:23 UTC) will be entered here.

## 9. Limitations

- **One plan.** One synthetic demo plan was tested. Accuracy on other plans or user data is not measured.
- **One run.** The AI is not deterministic, and earlier re-runs moved by about ±5 turns out of 90. The confidence
  interval covers sampling of the questions, not run-to-run variation.
- **AI graders.** This is why there are two graders from different models, written adjudication and the Owner
  audit. κ = 0.88 shows strong agreement.
- **Key gap.** One key gap was found after the run (S30.1, opening backlog). It was handled by adjudication, and
  the key was not edited.
- **Question writer.** The persona writer knew the app's screens, so the questions may sit closer to the data than
  real users' questions would.
- **Small groups.** Category, role and language figures rest on small n.
