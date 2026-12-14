# Presentation materials

| File | Purpose |
|---|---|
| [EXEC_DECK_PROMPT.md](EXEC_DECK_PROMPT.md) | Prompt for an AI agent to build the executive deck: .pptx, cover + 3 slides, Traditional Chinese |
| [TECH_DECK_PROMPT.md](TECH_DECK_PROMPT.md) | Prompt for the technical deck: .pptx, cover + 5 slides, Traditional Chinese |
| [TECH_WEAKNESSES_AND_NEXT_STEPS.md](TECH_WEAKNESSES_AND_NEXT_STEPS.md) | Internal fix list. **Not for the decks.** |
| `screenshots/` | Screenshots to attach to the prompts |

## Decisions

The decisions come from the presentation interview, Q1–Q22, held on 2026-12-11 and settled on 2026-12-13.

**Format and language**
- Each prompt is self-contained: it holds every fact, so it works in any tool.
- Prompts are in English; slide text is in Traditional Chinese, with technical terms kept in English.
- The output is .pptx in 16:9. Every slide has an action title and speaker notes.
- The presenter's name is a placeholder.

**Product scope**
- Only the current Streamlit product is presented. The legacy Power BI version is left out.
- No ROI is invented. Value is stated as the decisions the product supports, plus the demo measurements.

**What is left out of the decks**
- No URL and no password information. The closing slide says 「Live Demo 由講者現場展示」.
- Security is described in general terms. The only cost figure kept is the cost per question.
- Weaknesses stay in the internal document. The decks show only the roadmap.

**Copilot figures**
- Both decks use the **held-out overall evaluation** of 2026-12-13: 86/120 = 71.7% fully correct
  (95% CI 63.3–79.7%) and a 1.7% wrong-fact rate.
- Earlier development-bank estimates are not quoted.
- Source: [COPILOT_OVERALL_EVAL_REPORT.md](../ai_copilot/real_ai_roadmap/stage_8/evaluation/COPILOT_OVERALL_EVAL_REPORT.md).

**Model**
- The executive deck names the model in one line (gpt-6-luna). The technical deck names the provider, API and
  model.

## Screenshots

**How they were captured:**
- Captured on 2026-12-13 from the local app at main `2ca9526`, which has the same app code as Demo `32da9b3`.
- The extended demo plan was loaded, with the Traditional Chinese UI and a 1920×1080 viewport.
- No AI was called.

| File | Content | Used in |
|---|---|---|
| `01_overview.png` | Overview page: risk alert, 5 KPI cards, capacity heat map, Top-5 risks | Exec slide 1; Tech slide 1 |
| `02_stress_test_strip.png` | The 4-scenario stress-test cards, with Combined_Stress selected | Exec slide 2 |
| `03_data_page.png` | Data page: demo plans, published outputs and upload steps | Optional |
| `04_plant_bottlenecks.png` | Plant bottleneck cards and P1 weekly utilisation | Tech slide 2 |
| `05_root_cause.png` | Root-cause view: "ranked 5/10; the 4 ahead used 259.9 EqWU" | Exec slide 2; Tech slide 2 |
| `06_scenario_comparison.png` | Scenarios page: fulfillment and backlog bars, and the 4-scenario KPI table | Tech slide 2 |
| `07_product_risk.png` | Product risk table with risk reasons | Optional |

**Not captured:**
- **Copilot:** waiting for the UI/UX update. Both prompts carry a placeholder for it.
- **Scenario-parameter form:** it appears only after a data upload (weakness E6).
- **Trade-off analysis detail:** it shows raw JSON and unrounded values (weakness E4).

- **2026-12-14:** The enterprise-realism phase adds demo v2 (lines, materials, live panel). The deck prompts keep the v1 numbers that the Cloud Demo shows today. EXEC_DECK_PROMPT.md also lists the v2 numbers. **Released to the Demo `cb7c450` on 2026-12-14 (Reboot pending): after the Reboot, decks should use the v2 numbers and fresh screenshots.** The 71.7% evaluation applies to the pre-v2 version.
