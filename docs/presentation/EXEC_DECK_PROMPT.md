# Prompt: executive deck (Supply Chain Scenario Planning Control Tower)

> **How to use:** Paste everything below the line into the AI agent that will build the deck. Attach the
> screenshots named in the slide plan from `docs/presentation/screenshots/`. Every fact the agent needs is in this
> prompt. It must not add numbers of its own.

---

## Role and output

You are a senior presentation designer for supply-chain and operations leaders. Build **one PowerPoint file
(.pptx)** for an executive audience.

- **Slides:** a cover plus **3 content slides**, in 16:9.
- **Language:**
  - Write all slide text and speaker notes in **Traditional Chinese (Taiwan)**.
  - Keep these technical terms in English: Copilot, Fill Rate, What-if, KPI, S&OP, Baseline, Combined_Stress.
- **Style:** corporate. A deep navy base (#1F2A44) with one accent colour (#2F6BFF). White backgrounds, generous
  spacing, and no clip-art.
- **Action titles:** every content-slide title is a one-sentence conclusion, not a topic label. For example,
  write 「產能吃緊時，服務水準掉 14 個百分點，系統讓主管事前看見」, not 「功能介紹」.
- **Speaker notes:** 80–150 Chinese characters per slide, saying what the presenter says aloud.
- **Cover:**
  - title 「供應鏈情境規劃 Control Tower」;
  - subtitle 「情境模擬 × 產能取捨 × 可驗證的 AI Copilot」;
  - presenter `[Presenter Name]`;
  - date `[Date]`;
  - a small footer 「作品集原型 · 示範資料為合成資料」.
- **Audience:** senior managers. Show **what decisions this enables and the business value**. Avoid
  implementation detail.

## Honesty rules (must follow)

- This is a **scenario-based decision-support prototype**. Never call it an APS, an ERP replacement, a real-time
  scheduling system or an optimisation platform.
- The system **analyses and suggests**. It does not decide for people and does not place orders.
- All demo data is **synthetic**: 24 products, 3 plants, 16 weeks (2017-01-08 to 2017-04-23).
- **Invent no ROI, money amounts or time savings.** No price data exists yet. Value is stated as the decisions it
  supports and the demo measurements below.
- Use only the numbers in this prompt, with the rounding shown.
- Do not mention passwords, access control details, URLs or costs.

## Facts you may use

**Pain points the product addresses:**
- Planners assemble data in Excel.
- Shortages are found late.
- "What if demand rises 10% and a plant loses 20% capacity?" cannot be answered in the meeting.
- No one can explain why an item was not produced.
- Managers fear that AI invents numbers.

**What the product does:**

| Capability | What a manager can decide with it |
|---|---|
| **Control Tower overview.** One-line risk alert, 5 KPI cards with weekly trend, plant × week capacity heat map, Top-5 at-risk products | Understand the plan within seconds at the weekly meeting; decide which items to chase this week |
| **4-scenario stress test**: Baseline, Demand_Surge (demand +10%), Capacity_Disruption (plant P1 capacity −20%), Combined_Stress (both), side by side | Answer "what if" on the spot; see which plan breaks first |
| **Capacity trade-off by fixed priority rules**, with **root-cause view** ("this plant was full this week; this product ranked 5 of 10; the 4 ahead used the capacity") | Tell "not enough capacity" apart from "pushed out by higher-priority products"; decide where to add capacity or change priority |
| **Product and plant risk pages**: each product rated At Risk / Watch / Healthy with a reason; plant bottleneck weeks | Find fragile items before customers feel the shortage |
| **AI Copilot.** Plain-language questions in Chinese or English; what-if simulation; every number checked by code against the plan results; a source panel on each answer | Get answers without building a report; trust the numbers because each one is checked |

**AI model, one line only:** an OpenAI GPT model (gpt-6-luna). Through tool calling it reads only validated
planning results.

**Demo measurements (synthetic data, Baseline vs Combined_Stress).** These are the v1 extended demo numbers, which the published Cloud Demo shows today. After the enterprise-realism release (demo v2), use the v2 table that follows this section.

**Demo measurements (synthetic data, Baseline vs Combined_Stress):**

| Metric | Baseline | Combined_Stress |
|---|---|---|
| Demand fulfillment rate | 94.1% | 79.8% (−14.4 pp) |
| Products at risk (of 24) | 14 | 17 |
| Ending backlog (units) | 449.5 | 1,708.7 |
| Plant P1 weeks short of capacity (of 16) | 13 | 15 |

Other Baseline facts:
- 989.6 units of demand were not met in the week they were due.
- P3 runs at only 58.3% utilisation while P1 is the bottleneck. This is an example insight: capacity is
  unbalanced across plants.

**Demo v2 numbers (enterprise-realism release, 2026-12-14). Use them only once v2 is live on the Cloud Demo:**

| Metric | Baseline | Combined_Stress |
|---|---|---|
| Demand fulfillment rate | 97.7% | 87.7% (−10.0 pp) |
| Products at risk (of 24) | 15 | 19 |
| Ending backlog (units, demand ×100) | 17,496.4 | 104,206.1 |
| Plant P1 weeks short of capacity (of 16) | 16 | 16 |

v2 also has a Baseline material availability of 98.5% and a changeover loss of 6.0% of line hours. 12,671 units are unmet because of materials (the membrane shortage in weeks 4–7). There are 239 planned purchase orders, plus 17 past-due releases. In v2, a plant-week counts as short when any one of its lines limited a product. The Copilot evaluation (71.7%) was run on the pre-v2 demo, and the Copilot does not read the line or material results.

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
- Footnote: 「單次凍結評估，示範資料；方法：事先鎖定題目與標準答案、兩位獨立評分者。」

## Slide plan

**Slide 1: problem → solution.**
- Suggested title: 「從事後救火到事前預警：一頁看懂產能、風險與服務水準」.
- Left column: the 4–5 pain points as short phrases.
- Right column: the Control Tower answer.
- Visual: screenshot `01_overview.png` (the Overview page: risk alert, KPI cards, heat map, Top-5).
- Callout on the alert bar: 「14 項產品有風險、P1 16 週中 13 週產能不足」.

**Slide 2: core capabilities, mapped to decisions.**
- Suggested title: 「四種情境並排比較，產能不足時誰先誰後、為什麼，一清二楚」.
- A 4-row "capability → decision" layout from the table above: stress test, priority trade-off with root cause,
  risk pages, AI Copilot.
- Visuals:
  - `02_stress_test_strip.png` (the 4-scenario cards);
  - `05_root_cause.png` (the root-cause conclusion);
  - for the Copilot, a box labelled `[Screenshot placeholder: AI Copilot answer with sources]`. The Copilot
    screenshot will be added after the UI update.
- Put the model line (gpt-6-luna, tool calling, numbers checked) in the Copilot row.

**Slide 3: business value, evidence and next steps.**
- Suggested title: 「壓力情境下服務水準少 14 個百分點，系統讓主管提前取捨」.
- **Top half, evidence:**
  - the Baseline vs Combined_Stress table as a simple bar or KPI comparison;
  - next to it, a Copilot reliability block with the figures above. Lead with "wrong-fact rate 1.7%", then
    "71.7% fully correct", with the footnote.
- **Bottom half, roadmap:** 4 next steps as a horizontal timeline, with no dates:
  1. RAG: the Copilot cites the planning rules and definitions;
  2. connect SQL and ERP data in place of CSV upload;
  3. add price data to state impact in money;
  4. automated testing and scheduled AI evaluation.
- Closing line: 「建議下一步：以真實（或匿名化）資料進行試點」.
- Final strip: 「Live Demo 由講者現場展示」.

## Final checks before you deliver

- 1 cover + 3 content slides. Every content slide has an action title and speaker notes.
- Every number matches this prompt exactly. No ROI, no money amounts, no URL, no password.
- The words "prototype" and "synthetic data" appear on the cover footer and in the slide 3 notes.
- Screenshot boxes are labelled with the file name they expect.
