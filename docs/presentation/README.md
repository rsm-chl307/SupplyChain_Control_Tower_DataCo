# Presentation materials

| File | Purpose |
|---|---|
| [EXEC_DECK_PROMPT.md](EXEC_DECK_PROMPT.md) | Prompt for an AI agent to build the executive deck: .pptx, cover + 3 slides, Traditional Chinese |
| [TECH_DECK_PROMPT.md](TECH_DECK_PROMPT.md) | Prompt for the technical deck: .pptx, cover + 5 slides, Traditional Chinese |
| [TECH_WEAKNESSES_AND_NEXT_STEPS.md](TECH_WEAKNESSES_AND_NEXT_STEPS.md) | Internal fix list. **Not for the decks.** |
| `screenshots/` | Screenshots to attach to the prompts (web app, 2026-12-16) |
| `screenshots/streamlit_v1_2026-12-13/` | The earlier Streamlit screenshots on demo data v1. Kept for history; not used by the prompts |

## Decisions

The decisions come from the presentation interview, Q1–Q22, held on 2026-12-11 and settled on 2026-12-13.

**Format and language**
- Each prompt is self-contained: it holds every fact, so it works in any tool.
- Prompts are in English; slide text is in Traditional Chinese, with technical terms kept in English.
- The output is .pptx in 16:9. Every slide has an action title and speaker notes.
- The presenter's name is a placeholder.

**Product scope**
- The decks present the current product. Since 2026-12-16 that is the **web app** (React + FastAPI) on **demo data
  v2** (lines, changeovers, materials). The earlier decision named the Streamlit product, which was current on
  2026-12-13. The legacy Power BI version is left out.
- Deployment is stated exactly as it is: the back end runs on Google Cloud Run; the front end goes online in a
  later phase; the AI is off in the Cloud web app; the Streamlit app is still the public demo.
- No ROI is invented. Value is stated as the decisions the product supports, plus the demo measurements.

**What is left out of the decks**
- No URL and no password information. The closing slide says 「Live Demo 由講者現場展示」.
- Security is described in general terms. The only cost figure kept is the cost per question.
- Weaknesses stay in the internal document. The decks show only the roadmap.

**Copilot figures**
- Both decks use the **held-out overall evaluation** of 2026-12-13: 86/120 = 71.7% fully correct
  (95% CI 63.3–79.7%) and a 1.7% wrong-fact rate.
- Earlier development-bank estimates are not quoted.
- The evaluation used demo data v1, before lines and materials were added, and has not been re-run on v2. Both
  decks say so. The Copilot does not read line or material results, so the decks never show it doing so.
- Source: [COPILOT_OVERALL_EVAL_REPORT.md](../ai_copilot/real_ai_roadmap/stage_8/evaluation/COPILOT_OVERALL_EVAL_REPORT.md).

**Model**
- The executive deck names the model in one line (gpt-6-luna). The technical deck names the provider, API and
  model.

## Screenshots

**How they were captured:**
- Captured on 2026-12-16 from the local web app at main `22ba7b6`, the commit the Cloud Run back end serves.
- The extended demo plan (v2) was loaded, with the Traditional Chinese UI and a 1920×1080 viewport.
- No AI was called.
- Every number in the prompts was re-read from the engine output on the same day.

| File | Content | Used in |
|---|---|---|
| `01_overview.png` | Overview page: live adjustment, risk alert, "main causes of shortage" card, KPI cards, line and material KPIs | Exec slide 1; Tech slide 1 |
| `02_stress_test_strip.png` | The 4-scenario stress-test cards (Baseline selected) | Exec slide 2 |
| `03_shortage_causes.png` | Shortage causes: line 81.3%, changeover 11.0%, material 7.7%, with the top materials and lines | Tech slide 2 (optional) |
| `04_plant_bottlenecks.png` | Plant bottleneck cards (P1 short 16 of 16 weeks at 71.1%) and P1 weekly utilisation | Tech slide 2 |
| `05_root_cause.png` | Root cause, Combined_Stress: Trail Running Shoe, 6,710.0 units unmet, line P1-FW1 full, 2nd of 10 | Exec slide 2; Tech slide 2 |
| `06_scenario_comparison.png` | Scenarios page: fulfillment and backlog bars, and the 4-scenario comparison table (−10.1 pp for Combined_Stress) | Optional |
| `07_product_risk.png` | Product risk table with risk reasons | Optional |
| `08_materials.png` | Materials page: line and material KPIs, material shortages, supplier overview | Exec slide 2 |
| `09_this_week.png` | This week: purchase orders to release and shortages to chase | Exec slide 2 (alternative) |
| `10_countermeasures.png` | Countermeasure simulation: +40 h a week on P1-FW1 for weeks 1–8 on Combined_Stress; fulfillment 87.7% → 90.1% | Exec slide 3; Tech slide 2 (optional) |
| `11_data_page.png` | Data page: demo plans, published outputs and upload steps | Optional |

**Not captured:**
- **Copilot:** the AI is off in the Cloud web app, and no paid AI call was made for screenshots. Both prompts carry
  a placeholder. A screenshot needs one Owner-authorised AI session.

## History

- **2026-12-13:** first version of the prompts and screenshots (Streamlit, demo data v1).
- **2026-12-14:** the enterprise-realism phase added demo v2. EXEC_DECK_PROMPT.md listed the v2 numbers next to
  v1.
- **2026-12-16:** both prompts updated to the current product: the web app, demo v2 numbers only, the line and
  material capabilities, This week, countermeasures, refusal explanations and the Cloud Run back end. Screenshots
  re-captured from the web app; the old set moved to `screenshots/streamlit_v1_2026-12-13/`. Test counts
  re-measured.
