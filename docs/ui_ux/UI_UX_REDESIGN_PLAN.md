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

### Iteration limit change (2026-12-03)

The Owner waived the review round after U2 and asked for U2–U5 in one pass, with review points listed at the end. The polish round after U5 and the backlog rule are unchanged.

### U2 Overview, Scenarios and Risks (2026-12-03)

- **KPI tiles:** bordered `st.metric` tiles with a delta against Baseline and a weekly sparkline. The deltas are the KPI engine's `<KPI>_Change` columns (scenario − Baseline at the same grain); the UI computes no KPI. Ratios show the delta in percentage points. Production Coverage Rate has no engine change column, so it shows no delta.
- **Status:** badges for "products at risk" and "bottleneck plant-weeks" come from `planning_risk.product_risk_ranking` and the bottleneck table; the Overview badge links to the Risks page.
- **Charts:** Altair (bundled with Streamlit): a weekly line chart on Overview and two scenario bar charts on Scenarios, Baseline in grey. Titles and units are localized.
- **Scenarios:** a compact comparison table with the full KPI table in an expander.
- **Trade-off:** quick-compare buttons (Baseline vs each scenario) instead of an automatically pre-filled pair. The WP2 rule that the reference and candidate are chosen explicitly is a frozen decision, so it was kept. Owner review point.
- **Risks:** the merged page shows the status badges, the risk summary tabs (product risk, plant bottlenecks, root cause, scenario risk) and the allocation detail. The product risk table uses a compact column set unless technical columns are on.

### U3 Copilot (2026-12-03)

- **Layout:** role control and scenario side by side; suggested questions as pills (per role, EN and zh-TW); the question box with a primary "Ask" button; answers as chat messages with a "Sources (n)" popover holding the facts and derivations. Run ID, Brief code and the fake/tool-preview controls moved into a "Details" expander.
- **Auto-prepare (Owner decision Q3):** after unlock the Context and Brief are prepared automatically for the selected scenario and rebuilt when the scenario changes. "Close" pauses auto-prepare until the user starts again. No provider call happens until the user asks.
- **Tests:** two Copilot UI assertions changed because of auto-prepare (the ask control now exists right after unlock; the scenario-change test asserts the rebuilt Brief). The safety assertions (no provider call before auth, no password or verifier in session state, lockout, expiry, malformed and timeout results discarded) are unchanged. Owner review point.
- **Not done:** the demo-scope note and the "AI can make mistakes" notice are still two separate texts; Stage 8 tests assert both. Moved to the backlog.

### U4 Data (2026-12-03)

- Upload workflow as four numbered steps (format, upload, settings, run) with a required-files progress bar, required uploaders in two columns, optional files and the checklist in expanders, and one primary run button next to "Validate inputs".
- Validation behavior and the runner are unchanged; the existing upload tests pass.

### U5 QA and release (2026-12-03)

- **Screenshot set:** 48 screenshots (desktop 1440 px and mobile 390 px × EN/zh-TW × light/dark × empty state and five pages), measured by a browser script.
- **Fixes from QA:**
  - Enum codes shown in default views (`SYNTHETIC_DEMO`, `WEEKLY`, `ORDER_LINES`, `USER_PROVIDED_PLAN`, `RETROSPECTIVE`, `CARRY_FORWARD`, `LOST_SALES`, `USER_DATA`) now have readable EN and zh-TW labels through `ui_shell.code_label()`. Display only; stored values are unchanged.
  - Dark theme: primary buttons used white text on the light primary color (2.6:1). They now use dark text (7.2:1).
  - zh-TW: a bold "固定必填" label rendered with literal asterisks; "Download run manifest" had no translation.
  - The duplicated "Demand file format" label under step 1 was removed.
- **Acceptance (§7):**

| # | Criterion | Result |
|---|---|---|
| 1 | Headline KPIs in ≤ 1 click | Met ("Load demo plan" opens Overview with the KPI tiles) |
| 2 | Copilot question in ≤ 2 actions after unlock | Met (Context auto-prepared; pick a suggestion, then Ask) |
| 3 | ≤ 40 words of prose above the fold | Met on mobile except Copilot (57). On desktop not met for Risks (76–82), Data (75–96), Copilot (57) and Scenarios (41–44): the count includes risk reasons, step captions and the two required AI notices. Moved to the polish round |
| 4 | No snake_case or enum codes in default views | Met, except the Run ID in the run caption (kept for traceability) |
| 5 | New strings in EN and zh-TW | Met for new strings; engine `Risk_Reason` text stays English (backlog) |
| 6 | Contrast ≥ 4.5:1 | Met: lowest 5.55:1 (light) and 7.18:1 (dark) |
| 7 | No horizontal scroll at 390 px; navigation without sidebar | Met |
| 8 | Exactly one primary button per page | One on the empty state and the Data page; Copilot shows one after unlock. Overview, Scenarios and Risks have no primary action and show none. Owner review point |
| 9 | Full regression passes | See release line |
| 10 | Free assets only | Met: Google Fonts Inter, Noto Sans TC, JetBrains Mono (SIL OFL 1.1); Material Symbols (Apache 2.0) |
- **Tests:** full regression 115 unittest modules (1,066 tests) OK; the UI, i18n and Copilot modules were re-run after the last QA fixes, all OK; Windows function-style modules 6/7 (the known P5 failure, unchanged).
- **Release:** main `9ee01a4`, Demo `d6b2445` (83 files; fresh-clone manifest check: 0 mismatches). The Demo release also carries the Stage 8 `TOOL_MAX_INPUT_BYTES` = 32,000 change (main `e3b4a56`). Owner Reboot and review pending.

### U5 follow-up: Overview Copilot card and Top risks (2026-12-03)

- **Gap found by the Owner:** the approved style preview and §4 place an "Ask Copilot" card and a "Top risks" list on the Overview page. U2 shipped without them and the release report did not flag the gap.
- **Ask Copilot card (`copilot_view.overview_card`):**
  - Locked: a "Locked" badge, three suggested questions and the question box shown disabled, and an "Unlock AI" button that opens the Copilot page. The password form stays only on the Copilot page.
  - Secrets are not read on the Overview page until a password was accepted in the session.
  - Unlocked: a suggestion or a typed question is copied into the Copilot question box and the Copilot page opens; the provider is called only when the user presses Ask there.
- **Top risks:** the first three At Risk or Watch products in the engine's `product_risk_ranking` order, with fulfillment and backlog; no new ranking or threshold.
- **Primary button:** the Overview page now has one ("Unlock AI", or "Ask in Copilot" after unlock).
- **Still different from the preview:** per-KPI status pills ("Critical", "At limit", …) need thresholds that are not an approved business rule (backlog); the chart shows inventory, backlog and lost sales instead of backlog only.
- **Tests:** new `tests/test_ui_overview_copilot.py` (locked card reads no Secrets and opens Copilot; unlocked suggestion handed over without a provider call). UI, i18n and Copilot modules re-run: 29 modules OK.
- **Release:** main `0cf0f22`, Demo `9c55e0a` (83 files; fresh-clone manifest check: 0 mismatches). Owner Reboot pending.

### 10.x Owner iteration round, 2026-12-03 to 2026-12-04 (preliminary checks only)

The Owner asked for quick iterations with preliminary checks and a single release at the end. Everything below is display, navigation or documentation, plus two Owner-approved changes to analysis inputs. The Planning Engine, allocation rules, KPI definitions and Copilot validation are unchanged.

- **Copilot merged into Overview:** the separate Copilot page and the Overview card were removed. The Copilot is rendered at the bottom of Overview, and its details expander sits below the answer. Labels were rewritten in plain language.
- **Language:** the default is Traditional Chinese. The top-right menu shows "語言選單/Select Language" and lists both languages, with a check mark on the current one.
- **Display names:** zh scenario names are 基準情境 / 需求變動 / 產能中斷 / 複合壓力; English "Demand Surge" became "Demand Change". Risk categories and engine risk explanations (`dashboard/risk_text.py`) are translated for display only; stored values and exports keep the original text.
- **Upload help:** a "?" on each upload lists the dataset's columns in template order (required/optional).
- **Extended demo:** `examples/planning/synthetic_realistic/` (generator `scripts/generate_synthetic_realistic.py`): 3 plants, 24 products and 16 weeks. Allowlisted for the Cloud app.
- **Risk criteria (Owner-approved input):** `RiskThresholds` in `src/planning_risk.py`. The defaults equal the original rules. They are editable on the Risks page and apply for the session only.
- **Demand change (Owner-approved input):** the CSV form accepts -100% and above. The engine already accepted demand multipliers ≥ 0. The independent-week mode is unchanged.
- **Overview control tower:**
  - risk alert sentence
  - plant × week utilization heat map from the engine's Scenario × Plant × Week rows, where clicking a cell opens that plant-week in Root Cause Investigation
  - top 5 risks
  - scenario stress strip with the engine's Baseline changes
  - the extended demo is loaded automatically once per session (`CONTROL_TOWER_AUTOLOAD_DEMO=0` turns this off; `tests/__init__.py` turns it off for the existing tests)
- **Risks page:** "Investigate product/plant" now switches to the Root Cause Investigation tab (keyed tabs). For a product, the investigation opens at the product's first week with demand not met in its week.
- **Typography:** larger headings and brand.
- **User guide:** new AI Copilot section, risk criteria section, updated navigation/language text.
- **Docs:** `docs/ui_ux/FEATURES_AND_DEMO_GUIDE_zh-TW.md` (feature inventory, role use cases, 3–5 minute demo script; Chinese at the Owner's request).
- **Tests added:** `test_risk_thresholds`, `test_risk_text`, `test_ui_overview_control_tower`.
- **Known test updates pending full acceptance:**
  - tests that assume English as the default language or a persistent language selector
  - Copilot tests that navigate to the removed Copilot page
  - `test_ui_overview_copilot` (removed card)
  - `test_dashboard_app`, which compares displayed tables with raw scenario codes
- **Release:** main `875150a`, Demo `2394668` (93 files; fresh-clone manifest check: 0 mismatches). Owner Reboot pending.

### 10.y Product dashboard, 2026-12-05 (Owner choice A)

On Risks → Product risk, choosing a product now opens a single-product dashboard below the table: KPI cards with the engine's Baseline change (`scenario_product_deterioration`), a weekly demand / production / ending inventory / ending backlog chart, a weekly table with the product's plant utilization and capacity-short flag (engine Scenario × Plant × Week rows), the product in each scenario, and the existing Investigate product button. Display only; no business rule or KPI definition changed. Test: `test_product_dashboard_shows_weekly_trend_and_scenarios`.
- **Release:** main `063baaa`, Demo `eaecc17` (93 files; fresh-clone manifest check: 0 mismatches). Owner Reboot pending.
- **Release (Copilot items 7-10):** main `6a9f738`, Demo `602e436` (93 files; fresh-clone manifest check: 0 mismatches). Owner Reboot pending.
- **Release (input-token ceiling fix):** main `99a10c2`, Demo `d092f63` (93 files; fresh-clone manifest check: 0 mismatches). Owner Reboot pending.
- **Release (Copilot Round 1 fixes D-G):** main `f83d7c0`, Demo `7be3677` (93 files; fresh-clone manifest check: 0 mismatches). Owner Reboot pending.
- **Release (Copilot Round 1 items H-J):** main `7824710`, Demo `360d528` (93 files; fresh-clone manifest check: 0 mismatches). Owner Reboot pending.
- **Release (Copilot list format and group calculations):** main `018d7d5`, Demo `6546394` (93 files; fresh-clone manifest check: 0 mismatches). Owner Reboot pending.
- **Release (Copilot coverage redesign P1):** main `6b62ed3`, Demo `dd0fabb` (93 files; fresh-clone manifest check: 0 mismatches). Owner Reboot pending.
- **Release (Copilot coverage redesign P2 + Q12 option A):** main `9ae440a`, Demo `da0f4f9` (93 files; fresh-clone manifest check: 0 mismatches). Owner rebooted 2026-12-10.
- **Release (Copilot problem rows first, option B; two-decimal numbers):** main `0626f06`, Demo `95f8a8e` (93 files; fresh-clone manifest check: 0 mismatches). Owner Reboot pending.
- **Release (Copilot coverage redesign P3: Sources panel, what-if range message):** main `c710765`, Demo `49a5455` (93 files; fresh-clone manifest check: 0 mismatches). Owner rebooted 2026-12-10.
- **Release (Copilot live-evaluation fixes: C1 full Brief and sort, plant-week and product-plant data, what-if plant impact, number-entity binding, CJK alias display):** main `5532434`, Demo `28cca83` (93 files; fresh-clone manifest check: 0 mismatches). Owner rebooted 2026-12-10.
- **Release (Copilot re-run follow-up fixes: ordered respectively check, weekly utilization hint, lenient sort arguments, cached scenario Briefs):** main `dc8c6a0`, Demo `deca706` (93 files; fresh-clone manifest check: 0 mismatches). Owner Reboot pending.
- **Release (Copilot wrong-decline fixes: product-week and weekly-trend data, data map, what-if for hypothetical demand, list markers):** main `0619972`, Demo `7c720ad` (93 files; fresh-clone manifest check: 0 mismatches). Owner rebooted 2026-12-10.
- **Test suite brought up to the redesigned UI (2026-12-10):**
  - 52 outdated UI tests were updated, with no test deleted. The causes:
    - The Copilot page was merged into the Overview (2026-12-03).
    - zh-TW is the default locale, and the language menu shows a placeholder.
    - Labels were rewritten in plain language (`875150a`).
    - Copilot what-if takes plant codes `PLT-n` (`6a9f738`).
    - The Buyer has the same tool access as the Planner (Q12 option A, `9ae440a`).
    - Facts cite only source and field (Coverage Q5).
  - **Bug fixed:** the Overview read AI Secrets on every page load while Copilot was still locked. The cause: since
    the Copilot panel moved onto the Overview, `_ai_access` resolved `ai_settings()` before any password was
    submitted. This broke the rule that Secrets are not read until a password is accepted. `_ai_access` now reads
    Secrets only when the session holds an unlock grant. Without a grant the result was already "not authorized",
    so behavior is unchanged.
  - Covered by `test_stage8_local_runtime` and `test_ui_overview_copilot`. Both fail without the fix.
  - Full suite 1,202 tests: 0 failures when each module runs alone. Under 8-way parallel load, one cold scenario
    Brief build can hit the 20 s tool timeout.
- **Release (Secrets not read on the Overview before unlock; what-if scenario-wide bottleneck count moved to the scenario KPI records, RP09.3):** main `26ab54e`, Demo `fc32018` (93 files; fresh-clone manifest check: 0 mismatches). Owner Reboot pending.
- **Release (fill rate option C: in-week fill rate shown alongside the demand fulfillment rate; rejected-draft diagnostics in a debug-only view, copilot_debug=1):** main `66c234b`, Demo `5e88e72` (93 files; fresh-clone manifest check: 0 mismatches). Owner Reboot pending.
- **Release (Current_Demand_Unfulfilled_Qty catalog fix; on-time shortfall on service rows; opening inventory/backlog on product risk rows; NUMBER_UNIT_MISMATCH for EqWU written as units):** main `0a30a3a` (with `357d688`), Demo `0a2cddf` (93 files; fresh-clone manifest check: 0 mismatches). Owner Reboot pending.
- **Release (Copilot chat room with a 10-question Demo limit; fixed options for ambiguous terms (out of stock, fill rate); plain-language plan rules; distinct product/plant/week counts; Owner doc updates):** main `662a1fc`, Demo `84685d2` (94 files; fresh-clone manifest check: 0 mismatches). Owner Reboot pending.
- **Release (Copilot items 1–5: negation-vs-shortfall check, what-if product shortfalls, product shortfall/zero-stock timeline, decisive recommendations, precise partial-answer note):** main `ba9d117`, Demo `32da9b3` (94 files; fresh-clone manifest check: 0 mismatches). Owner Reboot pending.
- **Release (enterprise realism phase: production lines, changeover, materials/MRP, lost-sales %, live adjustment panel, Materials page, Lines view, demo v2 as the extended demo; scope docs/enterprise_realism/SCOPE.md):** main `df265c0`, Demo `cb7c450` (113 files; fresh-clone manifest check: 0 mismatches; standalone package smoke test: demo v2 autoloads with no exception). Owner Reboot pending.
- **Release (planner/buyer usability: line/material upload, This week page, main causes card, plain capacity terms, trade-off tables, tooltips, first-use guide, upload cleanup, expedite suggestions with each PO once, coverage weeks, supplier filter; scope docs/planner_buyer_usability/SCOPE.md):** main `0bcdbd7`, Demo `d17d395` (124 files; fresh-clone manifest check: 0 mismatches; standalone package smoke test: all six pages load with no exception). Superseded by the next release.
- **Release (WP-2 countermeasure simulation, Copilot brief fix for line/material and Lost_Sales_Pct plans, one-row English header):** main `db384e7`, Demo `bc563d0` (126 files; fresh-clone manifest check: 0 mismatches; standalone package smoke test: all six pages load with no exception; Copilot brief VALIDATED for the default extended demo). Superseded by the next release.
- **Release (Copilot capacity shortfall wording and line/material decline, Owner decisions 2026-12-15):** main `a102083`, Demo `d6ad09c` (126 files; fresh-clone manifest check: 0 mismatches). Owner Reboot pending.
- **Release (Copilot refusal feedback phase 1, Owner decision 2026-12-15):** main `0523174`, Demo `c7b08a5` (126 files; fresh-clone manifest check: 0 mismatches). It includes the `d6ad09c` wording. Rebooted and live-checked.
- **Release (Copilot refusal list and wording fixes from the live check, 2026-12-15):** main `da9d59c`, Demo `73b2beb` (126 files; fresh-clone manifest check: 0 mismatches). Owner Reboot pending.

### 10.z Plant Bottlenecks and Root Cause Investigation simplification, 2026-12-06 (Owner request)

Plant Bottlenecks now goes plant level → product level: plant cards, a weekly utilization chart, an affected-products ranking and a **View root cause** button that opens Root Cause Investigation on that plant, product and the product's first problem week. Root Cause Investigation has one path (Plant → Product → Week), states a conclusion first, shows three figures, the observed signals and two compact tables, and keeps the full evidence and downloads behind a toggle. Display only; no business rule or KPI definition changed. Plan, review and tests: `docs/ui_ux/PLANT_ROOT_CAUSE_SIMPLIFICATION_PLAN.md`.

- **Release:** main `b9bb67f`, Demo `e38187c` (93 files; fresh-clone manifest check: 0 mismatches). Owner Reboot pending.
