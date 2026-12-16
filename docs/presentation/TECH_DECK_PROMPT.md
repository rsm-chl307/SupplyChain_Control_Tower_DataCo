# Prompt: technical deck (how the Control Tower and its AI Copilot are built and validated)

> **How to use:** Paste everything below the line into the AI agent that will build the deck. Attach the
> screenshots named in the slide plan from `docs/presentation/screenshots/`. Every fact the agent needs is in this
> prompt. It must not add numbers of its own.
>
> **Version:** updated 2026-12-16 to the current product. It covers the web app (React + FastAPI), the back end on
> Google Cloud Run, demo data v2 (production lines, changeovers, materials) and the screenshots captured on
> 2026-12-16.

---

## Role and output

You are a senior solution architect who also designs presentations. Build **one PowerPoint file (.pptx)** for a
technical audience: engineering leads, data and AI teams, and IT architects.

- **Slides:** a cover plus **5 content slides**, in 16:9.
- **Language:**
  - Write all slide text and speaker notes in **Traditional Chinese (Taiwan)**.
  - Keep technical terms in English: Net Demand, Planning_Priority, EqWU, BOM, MRP, changeover, tool calling,
    validator, fail closed, Wilson interval, Cohen's κ, RAG, CI, FastAPI, React, Cloud Run, Cloud Build, Secret
    Manager.
- **Style:** corporate. A deep navy base (#1F2A44) with one accent colour (#2F6BFF). Use clean diagrams drawn as
  native shapes (boxes and arrows), not images. Use a monospace font only for identifiers.
- **Action titles:** every content-slide title is a one-sentence conclusion.
- **Speaker notes:** 120–200 Chinese characters per slide.
- **Cover:**
  - title 「供應鏈情境規劃 Control Tower：系統架構與 AI 可靠度驗證」;
  - presenter `[Presenter Name]`;
  - date `[Date]`;
  - footer 「作品集原型 · 示範資料為合成資料」.

## Honesty rules (must follow)

- This is a **scenario-based decision-support prototype**. It is not an APS, an ERP replacement, a real-time
  scheduler or an optimisation platform.
- The AI is advisory and sits **outside** the planning engine. The engine has no AI in it.
- All demo data is **synthetic**.
- The Copilot does **not** read the line, changeover or material results yet. Do not show it doing so.
- Deployment status must stay exact: the web app's **back end** runs on Google Cloud Run; putting its **front end**
  online is a next step; the Copilot's AI is **switched off** in the Cloud web app until the Owner enables it.
- Use only the numbers in this prompt, with the rounding shown.
- **Security** is described in general terms only. Do not mention passwords, hashing schemes, budget amounts,
  URLs or secrets.
- Do not present a list of weaknesses. The deck shows only the forward roadmap (slide 5). The evaluation method's
  scope notes on slide 4 must stay.

## Facts you may use

### A. Architecture and stack

**Pipeline.** Data (CSV upload or the built-in demo) flows through these stages:
1. Scenario Generator;
2. Allocation Engine, mode `sequential_v1`, which carries inventory and backlog from week to week. An **optional
   line and material layer** adds production lines, changeovers, a single-level BOM and MRP. Without those files
   the engine runs exactly as before, with one capacity pool per plant;
3. Validators: the allocation checks, plus independent line and material checks;
4. KPI Engine and Performance Evaluator, plus line and material KPIs;
5. a validated **Planning Brief** and the published result tables.

The results feed the **web app** and the **AI Copilot**. The Copilot reads the Brief only through tools.

**Web app (the current user interface):**
- Back end: **FastAPI** (Python 3.12). It wraps the same engine and adds no business logic of its own. Plan runs
  happen as background jobs.
- Front end: **React 19** with **MUI**, ECharts, TanStack Query and i18next (Traditional Chinese and English).
- Pages: Overview, This week, Scenarios, Risks, Materials, Data.
- The earlier **Streamlit** app still runs as the public demo while the web app goes through acceptance.

**Stack:**
- Python 3.12, pandas, NumPy, jsonschema;
- FastAPI back end, React + MUI front end;
- OpenAI Responses API with model **gpt-6-luna**, pinned in code;
- **Cloud deployment (back end):**
  - Google **Cloud Build** builds the container from GitHub `main`;
  - the image is stored in **Artifact Registry**;
  - it runs on **Cloud Run** in Taiwan (asia-east1);
  - secrets are injected by reference from **Secret Manager** and never baked into the image.
- The Streamlit demo runs on Streamlit Community Cloud from a separate, allow-listed Demo repository.

**Demo data (v2):**
- 24 products in 4 families, 3 plants, 15 production lines and 21 raw materials, with a single-level BOM;
- 16 weeks (2017-01-08 to 2017-04-23);
- about 2,700 synthetic order lines;
- quantities are ×100 compared with v1.

**Scenarios:**

| Scenario | Demand | Capacity |
|---|---|---|
| Baseline | ×1.0 | ×1.0 |
| Demand_Surge | ×1.1 | ×1.0 |
| Capacity_Disruption | ×1.0 | ×0.8 on plant P1 |
| Combined_Stress | ×1.1 | ×0.8 on P1 |

Shortage policy: unmet demand is carried forward as backlog by default; a lost-sales percentage (0–100%) can
be set.

**Live adjustment:** the user changes demand (−50% to +100%), capacity (−100% to 0%) or lost sales (0–100%), and
all 4 scenarios are recalculated from the same data. A full 4-scenario run on v2 takes about 3–4 seconds.

**Countermeasures:** the user adds line hours (at most 168 hours per line-week in total), pulls a purchase order
forward, or changes a product's priority. The engine runs a **fifth scenario** with the same rules and validators,
and the result is shown next to the original four.

### B. Deterministic planning engine

**Frozen business rules.** Changes need explicit Owner approval.
- Required production = max(beginning backlog + scenario demand − beginning inventory − scheduled receipts, 0).
  This is the sequential form of Net Demand = max(demand − inventory, 0).
- Priority order: `Planning_Priority` DESC (3 is highest), then Net Demand DESC, then Product ID ASC. Within a
  product, old backlog is served before current demand.
- Allocated = min(requirement, remaining capacity); backlog = requirement − allocated.
- Capacity is a shared pool per **Scenario × Plant × Week**, in workload units (EqWU).
- **With line and material data (an Owner-approved change):**
  - Allocated = min(Net Demand, line capacity after changeover, material-feasible quantity). The Net Demand
    definition and the priority order are unchanged.
  - Lines: capacity in hours; each product has a primary line and optional alternate lines in its plant.
  - Changeover: hours are deducted when the product on a line changes within a week. If the remaining hours do not
    cover the changeover, the product is not placed on that line that week.
  - Materials: production ≤ available stock ÷ (quantity per unit × (1 + scrap)). Stock is consumed in priority
    order within each plant.
  - MRP: suggested purchase orders keep projected stock at or above safety stock, and respect lead time, MOQ and
    lot size. A need whose order date falls before week 1 is reported as a **past-due release**; it is not
    created.
  - Every unmet quantity is attributed to its binding constraint: line capacity, changeover, material, or demand
    above what is available.

**Validators:**
- allocated ≤ requirement;
- allocated + backlog = requirement;
- no over-allocation of a capacity pool;
- allocation order matches the frozen sort;
- an **independent greedy re-computation** matches;
- inventory and backlog conservation week to week;
- the policy checks for lost sales;
- **independent line and material checks**, which never import the planner: line hours, product eligibility,
  material balances, purchase-order rules and shortage reasons.

**Reproducible:** every run has a unique Run ID and a manifest, and the same input gives the same output.

**Product status:**
- **At Risk** = unmet demand in the week, ending backlog, lost sales, or fulfillment below 100%.
- **Watch** = production coverage below 100%, or zero ending stock with demand.
- Otherwise **Healthy**.

A plant is a **bottleneck** in a week when it has unmet workload. With lines, a plant-week counts as short when
any one of its lines limited a product.

**Demo v2 results (Baseline):**
- 97.7% demand fulfillment; 15 of 24 products at risk;
- shortage causes: line capacity 81.3%, changeover 11.0%, material 7.7%;
- 239 suggested purchase orders and 17 past-due releases;
- plant P1 is short in 16 of 16 weeks while running at 71.1% average utilisation, because one line (P1-FW1) is
  full.

**Combined_Stress:** 87.7% fulfillment (−10.1 pp), 19 products at risk.

**Root-cause example (Combined_Stress, plant P1, week ending 2017-02-05):**
- Trail Running Shoe: 6,710.0 units unmet;
- main limit: line P1-FW1, including its backup line, is full;
- the product was 2nd of 10 in the allocation order.

### C. Copilot architecture and anti-hallucination design

- **Tool calling.** The model never sees raw tables. It calls three tools:
  - read a section of the validated Brief, with product, plant and week filters and at most 64 rows per read;
  - inspect another published scenario;
  - run a what-if: an in-memory re-run of the same deterministic engine, with demand ×0–1.5 and capacity ×0–1.0
    on any plant.
- **Limits per question:**
  - at most 4 tool rounds and 8 tool calls;
  - a capped input size;
  - the last 3 questions carried as context;
  - a conversation holds 10 questions.
- **Grounded facts.**
  - The model cites each fact as `{id, source_ref, field}`.
  - **Code, not the model, fills in every value** from the tool result.
  - Every number must equal a cited fact or a calculation that code can re-check: sum, share, difference, count.
- **Verification outcome:**
  - A failing draft gets one automatic retry with code-built feedback.
  - Segments that still cannot be verified are dropped, and the answer is marked partial.
  - A safety violation makes the **whole answer fail closed**, so nothing is shown. Examples: wrong period, wrong
    scenario, a metric substituted for another, a quantity for an unavailable metric.
- **In the UI:**
  - each answer shows a "✓ all numbers checked" note and a source panel;
  - sentences of interpretation are labelled as AI opinion;
  - the debug view of rejected drafts is off for users.
- **Refusal explanations (web app):** when no answer can be shown, the page explains why in plain words. It says
  what the question was read as, what the Copilot looked at, and how the question could be rephrased. The
  explanation is built by code from the verification result, not written by the model.
- **Scope:** the Copilot reads the built-in demo or an uploaded plan, and can run a what-if on any plant. It does
  not yet read the line, changeover or material results; this is the first roadmap item.

### D. Copilot reliability: the evaluation method (the key slide)

Pre-registered, held-out evaluation on the released app (2026-12-12/13):

1. **Held-out question bank.**
   - 120 turns: 60 single questions and 20 three-turn conversations.
   - Written by an independent agent playing planners and buyers.
   - Split 60/60 Planner/Buyer and 60/60 Chinese/English.
   - 10 categories: status, ranking, entity, trend, comparison, root cause, definition, recommendation, what-if,
     and 8 unanswerable questions.
   - **Never used to tune the Copilot.**
2. **Answer key computed by code.**
   - A script computes each expected answer from the planning engine's outputs. For what-ifs it runs the same
     simulator. No AI is involved.
   - The key lists the required facts, acceptable readings and forbidden statements.
3. **Frozen before the run.**
   - The method, bank and key were committed with SHA-256 hashes before the first question.
   - The key is reproducible byte for byte.
4. **One run.**
   - The questions were asked through the public UI, with a fresh session per conversation.
   - No turn was re-asked because of its grade.
   - One infrastructure timeout was retried once, as the rules allow.
5. **Two independent graders.**
   - Two AI grader agents on **different models** saw only the rubric, the question, the key and the answer.
   - Disagreements were adjudicated against the engine.
   - A random 20-turn sample is listed for human audit.
6. **Statistics.**
   - Accuracy = fully CORRECT / 120. PARTIAL counts as not correct.
   - 95% intervals: Wilson, and a cluster bootstrap by conversation. The wider one is quoted.

**Results:**

| Metric | Result |
|---|---|
| **Accuracy (fully correct)** | **86 / 120 = 71.7%** (95% CI 63.3–79.7%) |
| No false statement (correct + partial) | 109 / 120 = 90.8% |
| **Wrong-fact rate** | **2 / 120 = 1.7%** |
| Wrong refusal on answerable questions | 9 / 112 = 8.0% (6 of them were the app's own checks failing closed) |
| Correct refusal on unanswerable questions | 7 / 8 |
| Grader agreement | 114 / 120 = 95%, Cohen's κ = 0.88 |
| Latency, median / 90th percentile | 30 s / 63 s |

**What the results say:**
- When the Copilot states a number, it is almost always right.
- The main gap is **completeness**: 23 answers left out part of what was asked, such as a rule explanation, the
  cause, or the product named in a what-if.
- Strongest categories: entity lookups (18/20), trends (12/14) and unanswerable questions (7/8).
- Weakest categories: definitions (6/12) and what-if (7/13).

**Scope note (keep on the slide):** one synthetic plan and one run. Run-to-run variation was not measured. The
evaluation used the demo data from before lines and materials were added (v1). It has not been re-run on v2.

**Earlier development work (one line, no numbers):** the Copilot was improved over several development rounds on
a separate question bank. Those development figures are not used as the accuracy claim, because the questions were
used for tuning.

### E. Security, cost, deployment and engineering practice

- **Security, in general terms:**
  - access control in front of the AI;
  - a kill switch;
  - per-session, per-day and per-month usage caps;
  - a provider-side monthly budget hard limit;
  - prompt-injection test cases;
  - logs hold codes only, never answer text.
- **Cloud deployment safeguards (back end):**
  - the API key and other secrets live in a secret manager and reach the service by reference only;
  - the service runs under its own identity, which can read only its secrets and holds no project roles;
  - the build identity holds only the three project roles it needs;
  - a read-only audit script checked identities, permissions, secrets and the image-repository cleanup rules
    before the first deployment, and checked the running service after it. Both runs passed with no failures;
  - the AI stays off in the Cloud web app until the Owner enables it.
- **Cost:** about **US$0.002 per question**, measured on the provider dashboard over a 90-question run. The
  per-question budget ceiling is enforced in code.
- **Tests (full suites, 2026-12-16): 1,468 automated tests, 0 failures**: 1,357 for the engine, Copilot and Streamlit app, 69 for the web API and 42 for the web front end. Tests block real network calls.
- **AI-assisted engineering governance:**
  - an AGENTS.md contract with frozen rules, approval only per stage, and "never claim success without running
    the code";
  - every paid AI run authorised by the Owner;
  - an 8-stage real-AI roadmap, from credentials to Cloud acceptance;
  - recorded Owner decisions for each design choice.

## Slide plan

**Slide 1: architecture and data flow.**
- Suggested title: 「規則式引擎產出可驗證的計畫，AI 只透過工具讀取結果」.
- A left-to-right flow diagram of the pipeline in A, with the optional line and material layer drawn as a dashed
  box on the engine. Draw the Copilot as a separate layer above the Brief, connected by a "tools" arrow. On the
  right: FastAPI back end → React front end.
- A small deployment strip: GitHub → Cloud Build → Artifact Registry → Cloud Run, with Secret Manager feeding Cloud
  Run.
- Stack badges along the bottom.
- Small inset: screenshot `01_overview.png`.

**Slide 2: deterministic planning engine.**
- Suggested title: 「凍結的優先順序規則加上產線、換線與物料限制，每個缺口都找得到原因」.
- Left: the frozen rules as 4 short lines, plus one line for the line and material extension.
- Right: a validator checklist with ticks.
- Bottom: the scenario table, and a small bar of the Baseline shortage causes (line 81.3%, changeover 11.0%,
  material 7.7%).
- Visuals:
  - screenshot `05_root_cause.png` (Trail Running Shoe: 6,710.0 units unmet, line P1-FW1 full, 2nd of 10), or
    `04_plant_bottlenecks.png` (P1 short 16 of 16 weeks at 71.1% utilisation);
  - inset `03_shortage_causes.png` or `10_countermeasures.png`.

**Slide 3: Copilot architecture and anti-hallucination design.**
- Suggested title: 「數字由程式填入並核對，驗證不過就不顯示」.
- A sequence diagram: question → model plans tool calls → tools read the Brief → model writes cited facts → code
  fills in values and verifies → retry, partial or fail closed → answer with sources.
- Add one branch from "fail closed" to "refusal explanation built by code".
- Visual: a box labelled `[Screenshot placeholder: Copilot answer with "✓ all numbers checked" and Sources
  panel]`.

**Slide 4: Copilot reliability validation (key slide).**
- Suggested title: 「120 題獨立評估：答錯事實僅 1.7%，完整正確率 71.7%」.
- Left half: the 6 method steps as a numbered vertical process: held-out bank → code-computed key → frozen
  (SHA-256) → single run → two graders on different models → Wilson and bootstrap CI.
- Right half:
  - the results table;
  - a small stacked bar of verdicts: CORRECT 86, PARTIAL 23, WRONG_DECLINE 9, WRONG 2.
- Footer: the scope note.

**Slide 5: security, cost, engineering practice, and roadmap.**
- Suggested title: 「多層防護、每題約 0.002 美元，下一步讓 Copilot 讀懂產線與物料」.
- Top-left: the security items, including the cloud safeguards, as icons with labels.
- Top-right: the cost and test-count tiles.
- Middle: one line on AGENTS.md governance.
- Bottom, roadmap timeline with no dates:
  1. put the web app's front end online and finish its acceptance;
  2. Copilot tools for line and material results, then a new frozen evaluation on the v2 data;
  3. RAG over the planning rules and definitions, so answers can explain rules;
  4. SQL and ERP connectors in place of CSV, and price data for money impact.
- Closing strip: 「Live Demo 由講者現場展示」.

## Final checks before you deliver

- 1 cover + 5 content slides. Every content slide has an action title, speaker notes and at least one diagram or
  table.
- Every number matches this prompt exactly.
- Nothing about passwords, budget amounts, URLs or secrets.
- Slide 4 shows the method before the result, and keeps the scope note (including "not re-run on v2").
- The deployment status is stated exactly: back end on Cloud Run, front end next, AI off in the Cloud web app.
