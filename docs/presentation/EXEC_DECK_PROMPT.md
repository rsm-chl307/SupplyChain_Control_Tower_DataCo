# Prompt: executive deck (Supply Chain Scenario Planning Control Tower)

> **How to use:** Paste everything below the line into the AI agent that will build the deck. Attach the
> screenshots named in the slide plan from `docs/presentation/screenshots/`. Every fact the agent needs is in this
> prompt. It must not add numbers of its own.
>
> **Version:** updated 2026-12-16 to the current product. It covers the web app (the new user interface), demo
> data v2 (production lines, changeovers, materials) and the screenshots captured on 2026-12-16. Every number was
> re-read from the engine output on that day.

---

## Role and output

You are a senior presentation designer for supply-chain and operations leaders. Build **one PowerPoint file
(.pptx)** for an executive audience.

- **Slides:** a cover plus **3 content slides**, in 16:9.
- **Language:**
  - Write all slide text and speaker notes in **Traditional Chinese (Taiwan)**.
  - Keep these technical terms in English: Copilot, KPI, What-if, MRP, S&OP, Baseline, Combined_Stress.
- **Style:** corporate. A deep navy base (#1F2A44) with one accent colour (#2F6BFF). White backgrounds, generous
  spacing, and no clip-art.
- **Action titles:** every content-slide title is a one-sentence conclusion, not a topic label. For example,
  write 「需求增加、產能下降時，需求滿足率掉 10 個百分點，系統讓主管事前看見」, not 「功能介紹」.
- **Speaker notes:** 80–150 Chinese characters per slide, saying what the presenter says aloud.
- **Cover:**
  - title 「供應鏈情境規劃 Control Tower」;
  - subtitle 「情境模擬 × 產線與物料限制 × 可驗證的 AI Copilot」;
  - presenter `[Presenter Name]`;
  - date `[Date]`;
  - a small footer 「作品集原型 · 示範資料為合成資料」.
- **Audience:** senior managers. Show **what decisions this enables and the business value**. Avoid
  implementation detail.

## Honesty rules (must follow)

- This is a **scenario-based decision-support prototype**. Never call it an APS, an ERP replacement, a real-time
  scheduling system or an optimisation platform.
- The system **analyses and suggests**. It does not decide for people and does not place orders. Suggested
  purchase orders and countermeasures are proposals for a planner or buyer to review.
- All demo data is **synthetic**: 24 products, 3 plants, 15 production lines, 21 raw materials and 16 weeks
  (2017-01-08 to 2017-04-23).
- **Invent no ROI, money amounts or time savings.** No price data exists yet. Value is stated as the decisions it
  supports and the demo measurements below.
- Use only the numbers in this prompt, with the rounding shown.
- Do not mention passwords, access control details, URLs or costs.

## Facts you may use

**Pain points the product addresses:**
- Planners assemble data in Excel.
- Shortages are found late, after the customer feels them.
- "What if demand rises 10% and a plant loses 20% capacity?" cannot be answered in the meeting.
- No one can explain why an item was not produced: was it the line, a missing material, or time lost to
  changeovers?
- Buyers do not know which purchase orders to release or chase this week.
- Managers fear that AI invents numbers.

**What the product does:**

| Capability | What a manager can decide with it |
|---|---|
| **Control Tower overview.** One-line risk alert, a "main causes of shortage" card, 5 KPI cards with weekly trend, line and material KPIs, plant × week capacity heat map, top at-risk products | Understand the plan within seconds at the weekly meeting; decide which items to chase this week |
| **4-scenario stress test**: Baseline, Demand_Surge (demand +10%), Capacity_Disruption (plant P1 capacity −20%), Combined_Stress (both), side by side. A **live adjustment** panel re-runs all 4 with new percentages in a few seconds | Answer "what if" on the spot; see which plan breaks first |
| **Production lines, changeovers and materials.** Each line's hours, the time lost to product changeovers, and whether the raw materials are in stock are all limits on production | See the real constraint, not just "the plant is full" |
| **Root cause per product and week.** The system names the main limit, for example 「產線 P1-FW1（含備線）已滿」, the product's place in the allocation order, and the products ahead of it | Decide whether to add line hours, chase a material, or change priority |
| **Materials page and "This week" to-do list (MRP).** Material shortages, suggested purchase orders with release and arrival weeks, past-due releases, expedite suggestions, and a supplier overview | Tell the buyer what to order, chase or expedite this week |
| **Countermeasure simulation.** Add line hours, pull in a purchase order, or change a product's priority. The result appears as a fifth scenario next to the original four | Test a fix before committing to it |
| **AI Copilot.** Plain-language questions in Chinese or English; what-if simulation; every number checked by code against the plan results; a source panel on each answer; when it cannot verify an answer, it says why and suggests how to rephrase | Get answers without building a report; trust the numbers because each one is checked |

**AI model, one line only:** an OpenAI GPT model (gpt-6-luna). Through tool calling it reads only validated
planning results.

**Demo measurements (synthetic data v2, Baseline vs Combined_Stress):**

| Metric | Baseline | Combined_Stress |
|---|---|---|
| Demand fulfillment rate | 97.7% | 87.7% (−10.1 pp) |
| Products at risk (of 24) | 15 | 19 |
| Ending backlog (units) | 17,496.4 | 104,206.1 |
| Plant P1 weeks short of capacity (of 16) | 16 | 16 |

The −10.1 pp is computed before rounding, so it is the figure the product shows. Do not change it to 10.0.

The other two scenarios:
- Demand_Surge: fulfillment 95.1%, 19 products at risk, ending backlog 41,784.9.
- Capacity_Disruption: fulfillment 91.0%, 17 products at risk, ending backlog 69,142.9.

**Other Baseline facts:**
- 114,995.7 units of demand were not met in the week they were due.
- **Main causes of shortage** (share of the quantity that could not be produced):
  - line capacity 81.3%, mainly the running-shoe assembly line P1-FW1;
  - changeover time 11.0%;
  - materials 7.7%, mainly the waterproof membrane at P1 (11,429 units) and the LED module at P2 (1,242 units).
- Material availability 98.5%; 6.0% of line hours lost to changeovers; 2 products affected by material
  shortages.
- MRP: 239 suggested purchase orders, plus 17 past-due releases. A past-due release is a need whose order date
  is already before the first week.
- The "This week" list for Baseline shows 20 purchase orders to release in week 1 and 17 shortages to chase with
  suppliers.
- **Plant utilisation:** P1 71.1% and short of capacity in 16 of 16 weeks; P2 74.3% (12 of 16); P3 53.3% (10 of
  16).
  - Insight: average utilisation hides the bottleneck. P1 is short every week because one line is full, while
    the plant as a whole runs at 71%.
  - In v2, a plant-week counts as short when any one of its lines limited a product.

**Countermeasure example (hypothetical, synthetic data):**
- Base: Combined_Stress.
- Countermeasure: add 40 hours a week to line P1-FW1 for weeks 1–8.
- Result:
  - fulfillment 87.7% → 90.1% (+2.4 pp);
  - ending backlog 104,206.1 → 83,918.8 (−20,287.3 units).
- The same run shows that more output on that line means more product changes: units lost to changeovers rose by
  1,430. The simulation exposes side effects like this before anyone commits.

**Copilot reliability.** Use exactly these figures and this wording:

- Independent evaluation on **120 previously unseen questions**:
  - written by a separate agent playing planners and buyers;
  - half in Chinese, half in English;
  - graded against answers computed by code from the planning engine.
- **Only 1.7% of answers contained a wrong fact** (2 of 120).
- **71.7% of answers were fully correct and complete** (86 of 120; 95% confidence interval 63–80%).
- **90.8% contained no false statement.** The rest of those answers were correct but left out part of what was
  asked.
- When the Copilot cannot verify an answer, it shows no answer rather than a wrong one.
- Footnote: 「單次凍結評估，示範資料（加入產線與物料前的版本）；方法：事先鎖定題目與標準答案、兩位獨立評分者。」
- The Copilot answers about products, plants, scenarios and what-ifs. It **does not yet read** the line, changeover
  or material results. Do not show it answering those.

## Slide plan

**Slide 1: problem → solution.**
- Suggested title: 「從事後救火到事前預警：一頁看懂風險、缺貨原因與服務水準」.
- Left column: the pain points as short phrases.
- Right column: the Control Tower answer.
- Visual: screenshot `01_overview.png`. It shows the Overview page: live adjustment panel, risk alert, "main causes
  of shortage" card, KPI cards, and line and material KPIs.
- Callout on the alert bar: 「15 項產品有風險；P1 工廠 16 週全部產能不足」.
- Callout on the causes card: 「81.3% 的缺口來自產線產能」.

**Slide 2: core capabilities, mapped to decisions.**
- Suggested title: 「四種情境並排比較，缺貨卡在產線、換線還是物料，一清二楚」.
- A "capability → decision" layout from the table above, with 5 rows:
  1. stress test with live adjustment;
  2. root cause (line, changeover or material);
  3. Materials and "This week" (MRP);
  4. countermeasure simulation;
  5. AI Copilot.
- Visuals:
  - `02_stress_test_strip.png` (the 4-scenario cards);
  - `05_root_cause.png` (root cause: Trail Running Shoe, 6,710.0 units unmet, main limit line P1-FW1 full);
  - `08_materials.png` (Materials page) or `09_this_week.png` (the buyer's to-do list);
  - for the Copilot, a box labelled `[Screenshot placeholder: AI Copilot answer with sources]`.
- Put the model line (gpt-6-luna, tool calling, numbers checked) in the Copilot row.

**Slide 3: business value, evidence and next steps.**
- Suggested title: 「壓力情境下需求滿足率少 10 個百分點，系統讓主管提前取捨、先試對策」.
- **Top half, evidence:**
  - the Baseline vs Combined_Stress table as a simple bar or KPI comparison;
  - the countermeasure example as a small before/after block (87.7% → 90.1%), with screenshot
    `10_countermeasures.png` as an option;
  - a Copilot reliability block with the figures above. Lead with "wrong-fact rate 1.7%", then "71.7% fully
    correct", with the footnote.
- **Bottom half, roadmap:** 4 next steps as a horizontal timeline, with no dates:
  1. the Copilot also reads line and material results, with a new evaluation on the current data;
  2. RAG: the Copilot cites the planning rules and definitions;
  3. connect SQL and ERP data in place of CSV upload;
  4. add price data to state impact in money.
- Closing line: 「建議下一步：以真實（或匿名化）資料進行試點」.
- Final strip: 「Live Demo 由講者現場展示」.

## Final checks before you deliver

- 1 cover + 3 content slides. Every content slide has an action title and speaker notes.
- Every number matches this prompt exactly. No ROI, no money amounts, no URL, no password.
- The words "prototype" and "synthetic data" appear on the cover footer and in the slide 3 notes.
- The Copilot is never shown answering about lines, changeovers or materials.
- Screenshot boxes are labelled with the file name they expect.
