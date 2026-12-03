# UI/UX Redesign Plan — Scenario Planning Decision Support

**Status:** APPROVED by the Owner on 2026-12-03: style A (Graphite), with Q2–Q5 at their recommended defaults. Implementation proceeds phase by phase (U1–U5).
**Date:** 2026-12-03
**Scope owner:** Owner. **Implementer:** Claude Code.
**Style options (visual preview):** https://claude.ai/artifact/96FjAnzjgoUTzj58gt36M6 (private to the Owner). Section 5 summarizes it.

---

## 1. Goal

A person from the tech industry (an engineer, PM or analyst who has never seen the project) can open the public Demo and, without reading instructions:

1. see the plan's headline result within one click,
2. understand which scenario is at risk and why within one minute,
3. ask the Copilot a question within two actions after unlocking it.

The page should look like a modern product, with no visual leftovers from a prototype. It should be calm and sparse, and it must not use paid assets.

Non-goals: the Planning Engine, business rules, KPI definitions, Copilot validation and spend controls stay exactly as they are. This is a presentation-layer change.

## 2. Review of current defects (2026-12-02)

Method: local run on synthetic data (Fake path, no API), headless screenshots at 1440 px (desktop) and 390 px (mobile), and a code read of `dashboard/scenario_planning_app.py` (1,647 lines) and `dashboard/copilot_view.py` (751 lines). The unlocked Copilot screen was assessed from the code and the evaluation runner's interaction log, because unlocking needs the evaluation-only password.

### A. Onboarding and flow (highest impact)

| # | Defect | Evidence |
|---|---|---|
| A1 | The first screen has no clear next step: an info box, three explanation paragraphs and a grey note (about 120 words) come before any action. The fastest demo path (built-in synthetic data) is hidden behind the "Use existing JSON configuration" radio plus a sidebar button. The default path is a 10-file CSV upload. | Landing screenshot |
| A2 | Controls (config path, Run button, results folder path) live in the sidebar while results appear in the main area, so the eye moves back and forth. | Landing, after-run |
| A3 | Implementation concepts are exposed: planning model (Sequential/Legacy), a JSON config path, a hand-typed results folder, `run_manifest`, enum codes (`RETROSPECTIVE`, `CARRY_FORWARD`, `USER_PROVIDED_PLAN`), and notes such as "raw technical data … remain canonical". | Sidebar, scope line |
| A4 | The upload flow is heavy: 10 upload boxes are shown at once, followed by a 10-row status table that repeats them. The "Column mapping" heading has no content under it. "Validate inputs" and "Validate and run planning" overlap. | Tall landing |
| A5 | Navigation is deep: 5 tabs, and "Planning Risk Summary" contains 4 more sub-tabs. The tab bar sits mid-page below the KPIs. Trade-off Analysis is empty until two scenarios are chosen by hand. | Tab screenshots |
| A6 | The Copilot needs several steps before a question: password → role → create Context → prepare Brief → Ask. It offers no example questions. | Runner flow, code |

### B. Visual design and information display

| # | Defect |
|---|---|
| B1 | The page uses the default Streamlit look (red primary button, "Deploy" and menu visible) with no product identity. The 48 px title dominates, while the KPIs that matter have no hierarchy, unit, delta against Baseline or status color. |
| B2 | Number formats are inconsistent: quantities show two decimals (6.00, 0.00), some rates are fractions (0.875) and others percentages (53.8%), dates carry "00:00:00", cells show "None", and columns and legends use raw field names (`Ending_Backlog`, `Current_Demand_Unfilled_Qty`). |
| B3 | Charts have no title or unit. On the Overview chart two of three series lie on zero and are invisible, and the date axis mixes formats. |
| B4 | Tables are wide and technical (Capacity Version, Provenance Type, Factor Version) and need horizontal scrolling. |
| B5 | Many low-contrast grey captions. They are the main source of "too much text". |

### C. Copilot page

| # | Defect |
|---|---|
| C1 | The Copilot page repeats the Planning page title and the "Choose a planning model…" info box, which are unrelated to it. |
| C2 | The "AI can make mistakes" notice appears twice. The answer area stacks a header, captions, a legend and a raw-JSON fact list. |

### D. Mobile and consistency

| # | Defect |
|---|---|
| D1 | At 390 px the language selector and User Guide button take the top of the screen, and the title wraps to two lines. The Copilot switch is hidden in the collapsed sidebar. |
| D2 | Mixed-language labels ("Workspace / 工作區"). English enum codes inside the Chinese UI have not been checked on every page yet. |

**Root cause:** the layout follows the engineering workflow (configure → validate → publish → inspect) instead of the user's task (see the result → find the risk → compare scenarios → ask). Default widgets were used without a design system.

## 3. Design principles (acceptance-oriented)

1. **One primary action per screen.** Each page has exactly one visually primary button.
2. **Summary before detail.** KPI → status → one chart → detail on demand (expanders, popovers, "show technical columns").
3. **Words budget:** at most 40 words of visible prose above the fold per page. Explanations move to `help=` tooltips and `?` popovers.
4. **Product language, not system language.** No enum code, file path, field name or internal ID in the default view. These remain available under an "Advanced / technical details" toggle for auditability.
5. **State in form, not only in numbers:** status pills (On track / At risk / Critical) and deltas against Baseline, with semantic colors separate from the brand accent.
6. **Bilingual parity.** Every new string exists in EN and zh-TW. No mixed-language labels.

## 4. Proposed information architecture and flows

Stay in Streamlit 1.56. It supports `st.navigation` (top navigation), full theming (Google Fonts, radius, chart palettes, separate light/dark themes), `st.segmented_control`, `st.pills`, `st.chat_message`, `st.chat_input`, `st.popover`, `st.dialog` and Material icons. Altair ships with Streamlit, so no new dependency is needed.

```text
Top navigation:  Overview · Scenarios · Risks · Copilot · Data          [language] [theme]
```

| Page | Purpose | Main change |
|---|---|---|
| **Overview** (start page) | Headline result | If no run is loaded: a single "Load demo plan" button (synthetic data, one click). If loaded: 5 KPI cards with delta vs Baseline and status pill, scenario switch (segmented control), one titled chart, "Top 3 risks" list, "Ask Copilot" card with 3 suggested questions. |
| **Scenarios** | Compare and trade off | One comparison table with friendly labels and conditional color. The trade-off view is pre-filled with Baseline vs the worst scenario (editable), so it is never empty. |
| **Risks** | Find causes | The four sub-tabs become one page: risk list → selected product/plant detail → root-cause explanation. |
| **Copilot** | Ask questions | Chat layout. Role is a segmented control in the header. After unlock, the synthetic Baseline Context and Brief are prepared automatically, which removes two clicks (see decision Q3). Suggested-question pills, answers as chat bubbles, facts in a compact "Sources" popover, the AI notice shown once. |
| **Data** | Bring your own data (advanced) | A three-step stepper: Upload → Check → Run. Four required files are shown; six optional files sit behind an expander. One "Run planning" button, which validates first. The JSON config and results-folder options move to "Advanced". |

Display rules (one shared formatter in the dashboard layer, no engine change):

- Quantities are integers when whole and otherwise one decimal.
- Ratios are shown as percentages with one decimal.
- Dates use `YYYY-MM-DD`.
- `None` is shown as "—".
- Column labels come from `display_metadata`; technical columns are hidden by default.

## 5. Style options (choose one)

All three options are buildable with Streamlit theming plus a small, scoped CSS layer. All use only free assets: Google Fonts (SIL Open Font License) and Material Symbols, which are built into Streamlit (Apache 2.0). No images or paid icon packs. Each option includes a light theme. A and B also define a dark theme.

| | **A. Graphite** (recommended) | **B. Night Ops** | **C. Calm Enterprise** |
|---|---|---|---|
| Feel | Modern SaaS / developer tool: precise, neutral, dense but airy | Control-tower operations room: dark, high-contrast status colors | Friendly business app: spacious, soft, rounded |
| Base | Cool grey-white, hairline borders | Deep slate, cyan accent | White, teal-green accent |
| Type | Inter + Noto Sans TC, JetBrains Mono for numbers | IBM Plex Sans + IBM Plex Sans TC/Noto Sans TC, IBM Plex Mono | Manrope + Noto Sans TC |
| Radius / density | 6 px, compact | 4 px, compact | 12 px, roomy |
| Best for | Tech audience; reads as a real product; long sessions | Demo "wow", screenshots; status at a glance | Non-technical stakeholders |
| Risk | Can look plain if spacing is not precise | Long tables are harder to read on dark; status colors need care for color-blind users | Lower information density; less "tech" signal |

Recommendation: **A (Graphite)** with its dark theme available from the theme toggle. It matches the tech-industry audience and keeps long tables readable.

## 6. Scope

### In scope (phases, in order)

| Phase | Content | Exit check |
|---|---|---|
| U1 Foundation | `.streamlit/config.toml` theme (light/dark), fonts, toolbar minimal, top navigation, shared number/label formatter, copy reduction to the word budget, locale strings | Screens render in both languages and themes; no raw field names in default views |
| U2 Overview + Scenarios + Risks | Pages per §4, KPI cards with deltas and status, Altair charts with titles/units, pre-filled trade-off, merged risk page | Landing → headline in ≤ 1 click; no empty default views |
| U3 Copilot | Chat layout, role control, auto-prepared Context/Brief (if Q3 approved), suggested questions, sources popover, single AI notice | Ask in ≤ 2 actions after unlock; all existing Copilot safety tests pass unchanged |
| U4 Data | Upload stepper, required/optional split, single run button, advanced options | Same validation behavior; existing upload tests pass |
| U5 QA and release | Screenshot set (desktop/mobile × EN/zh × light/dark), AppTest updates, contrast check, Demo release | All acceptance criteria in §7 met |

### Out of scope

- A custom React/JS frontend or any new Python dependency.
- Changes to the Planning Engine, KPI or allocation logic, Copilot validation, prompts or spend limits.
- New analytics features, real (non-synthetic) data, Power BI.
- Custom illustrations, animation beyond Streamlit defaults, and a logo design.

### Iteration limit

The Owner chooses one style, then one review round after U2 and one polish round after U5. Requests beyond that go into a backlog file (`docs/ui_ux/UI_BACKLOG.md`) for a later decision instead of extending this work.

## 7. Acceptance criteria

1. From the landing page, the headline KPIs are visible after at most one click.
2. A Copilot question can be asked in at most two actions after unlocking (role preset, suggested question).
3. At most 40 words of visible prose above the fold on every page (counted by script on the screenshot set's text).
4. No snake_case field name, enum code or file path in default views in either language (automated check over rendered text).
5. All new strings in EN and zh-TW; no mixed-language labels.
6. Body text contrast ≥ 4.5:1 (WCAG AA) in light and dark themes.
7. At 390 px the page has no horizontal scroll (tables scroll inside their own container) and navigation is reachable without opening the sidebar.
8. Exactly one primary button per page.
9. The full regression passes. Business-rule and Copilot safety tests stay unchanged; UI tests are updated only for new labels and layout.
10. Only free assets are used: Google Fonts (OFL) and Material Symbols (Apache 2.0), with licenses recorded in the release notes.

## 8. Risks

- **Streamlit limits:** some layouts (for example a true sticky header) need CSS that may break on a future Streamlit version. Mitigation: keep the CSS small and pin the existing version.
- **Font loading on Streamlit Cloud:** fall back to system fonts if Google Fonts fails.
- **Test churn:** many AppTest assertions use current labels. Mitigation: update only label or selector assertions and keep behavior assertions.
- **Bilingual text length:** Chinese and English differ in width. Mitigation: screenshots in both languages in U5.

## 9. Decisions needed from the Owner

| ID | Decision | Default if not changed |
|---|---|---|
| Q1 | Style: A Graphite / B Night Ops / C Calm Enterprise | **Decided 2026-12-03: A Graphite** |
| Q2 | Approve the information architecture in §4 (top navigation, 5 pages, merged risk page) | **Approved 2026-12-03** |
| Q3 | Copilot: prepare the synthetic Baseline Context and Brief automatically after unlock (UI flow change only; validation and spend controls unchanged) | **Approved 2026-12-03** |
| Q4 | Default planning model in the UI: Sequential only, with Legacy moved under "Advanced" | **Approved 2026-12-03** |
| Q5 | Scope and iteration limit in §6 | **Approved 2026-12-03** |

## 10. Implementation record

### U1 Foundation (2026-12-03)

- **Theme:** `.streamlit/config.toml` defines style A (Graphite) for light and dark, with Inter + Noto Sans TC (body) and JetBrains Mono (code) from Google Fonts. Streamlit accepts one font URL per option and drops the whole theme if a URL lists several families, so `font` is a plain font stack and `dashboard/ui_shell.py` loads the two body fonts through its style layer. The toolbar shows viewer options only.
- **Shell:** new `dashboard/ui_shell.py` (presentation only): brand, top navigation (segmented control, stable page IDs `overview`, `scenarios`, `risks`, `copilot`, `data`), page header, and display formatters (percent, whole or one-decimal quantities, YYYY-MM-DD dates, technical provenance columns hidden unless "Show technical columns" is on).
- **Navigation state:** the canonical page is `ui_page`. The segmented control stores its translated label, so a language change would otherwise reset the page; the control is re-synchronized from `ui_page` on every run.
- **Pages:** an empty state with one primary action (load the synthetic demo plan) or a link to the Data page; Overview (scenario switch, five KPI tiles, weekly chart, capacity table in an expander); Scenarios (comparison table without all-empty columns, trade-off analysis); Risks (scenario switch, risk summary tabs, allocation detail); Copilot (unchanged content; U3); Data (Advanced: planning model incl. Legacy, packaged configuration, saved-results path, technical columns; published outputs; upload workflow).
- **Behavior kept:** Planning Engine, KPIs, comparison logic, Copilot validation and spend controls are unchanged. The "Investigate" handoff from the trade-off view now opens the Risks page, where Root Cause Investigation lives. An uploaded-data run now confirms after a rerun, so the Data page shows the new active run immediately.
- **Fixes found during U1:** the language change on the empty state crashed (button keys were restored from the locale snapshot), and an uploaded-data run wrote the run path after its widget had rendered. Both are fixed and covered by tests.
- **Tests:** AppTest suites now navigate with `tests/ui_nav.py` (`go`, `load_run`, `scenario`). Only navigation, selectors and label assertions changed; behavior assertions are kept.
- **Deployment:** `dashboard/ui_shell.py` added to the reviewed Cloud allowlist (`ALLOWLIST_SHA256` updated).
- **Deferred to later phases (as planned):** KPI deltas and status pills, Altair charts and a pre-filled trade-off (U2); Copilot chat layout (U3); upload stepper (U4); mobile polish and the screenshot/contrast checks (U5).
- **Release:** main `c78b414`, Demo `72c762e` (83 files; fresh-clone manifest check: 0 mismatches). The Demo release also carries the Stage 8 `simulation_inputs` instruction from main `d38fe72`. Owner Reboot and U1 review pending.
