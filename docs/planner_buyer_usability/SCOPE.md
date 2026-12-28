# Planner / Buyer Usability Phase — Development Scope

Status: **DECISIONS SETTLED, waiting for Owner final confirmation before coding** (2026-12-14).
Source: the Owner asked on 2026-12-14 for an evaluation of next improvements for planners and buyers, then approved the recommended order: "核准你的建議，照這個順序開始寫Scope文件". A grill session on 2026-12-14 confirmed every item (Q1–Q30, see §8). The Owner also added two items: root-cause overview (WP-9) and plain-language capacity terms (WP-10).

Purpose: fix what this phase builds, what it does not build, and how "done" is judged, so the phase does not grow beyond the request. Anything not listed in §3 or §4 is out of scope. A new idea found during development goes to §7 (future items) and is not built.

The phase has two parts:
- **Part 1** needs no new business rule. It only presents existing engine outputs.
- **Part 2** changes planning inputs. Its decisions (§4) are now answered.

Part 1 is built first. Part 2 starts after Part 1 is done.

---

## 1. Goal

Move the control tower from "finding problems" to "acting on them":

1. Real users can upload their own line and material data.
2. A weekly action list tells the planner and the buyer what to handle this week.
3. Users can see at a glance where the problem comes from: a material, a line, a changeover or plant capacity.
4. The pages use words that need no knowledge of project-specific terms, and are easier to read and learn.
5. (Part 2) The planner can test countermeasures. The buyer gets expedite suggestions and material coverage.

## 2. Frozen rules

The following stay unchanged:
- Net Demand definition, priority order, allocation, backlog / lost-sales %, line / changeover / material rules (enterprise realism SCOPE §4), KPI definitions and scenario definitions.
- Part 1 only presents existing engine outputs.
- Part 2 changes planning **inputs** (hours, plant capacity, PO arrival weeks, priorities). It never changes allocation rules.
- CSV and engine column names (`Workload_Factor`, `Workload_Unit` and the others) stay unchanged. WP-10 changes display names only.
- The Copilot gets no new tools or logic. Only its terms and wording are synced with WP-10 (Q19).

---

## 3. Part 1 — no new business rules

Build order (Q2, Q12): WP-1 → WP-3 → WP-9 → WP-10 → WP-5 → WP-6 → WP-7 → WP-8.

### WP-1 Upload of line and material data

**Problem:** the upload workflow on the Data page cannot take the 8 line and material files. They work only through a JSON configuration path, so only the demo can use the enterprise features.

**Build (Q3):**
- Add all 8 files at once: `lines`, `line_calendar`, `line_products`, `changeovers`, `materials`, `bom`, `material_inventory` and `open_purchase_orders`, to the upload registry (`CSV_INPUT_SCHEMAS`).
  - Their required and optional columns follow `docs/planning_csv_inputs.md`.
  - They get their own expander: "Production lines and materials (optional)".
- Column mapping and aliases work the same way as for the existing files.
- Templates for these files are added to the existing template download.
- When `lines` is uploaded:
  - the `weekly_capacity` and `workload_factors` uploaders and the capacity-calibration option are disabled, with a one-line reason, because the loader rejects them together with lines (`src/csv_planning_inputs.py:318`);
  - the uniform workload-factor option is disabled for the same reason.
- When material files are uploaded without `lines`, a validation error is shown.
- Validation errors from the loader are shown the same way as today.

**Done when:** an AppTest uploads the demo v2 files through the form, validates them, runs the plan, and sees the Materials page and Lines view. Uploading without line files still works as before.

### WP-3 Weekly action list (Planner and Buyer)

**Build (Q4–Q6):** a new page, "本週待辦 / This week", placed after Overview. It uses the selected scenario. "This week" means the first week of the planning horizon, because the data are planned from a fixed start week and are not tied to today's date. The page states it in one line: "This week = planning week 1 (YYYY-MM-DD)".

The list has four groups, built only from published outputs:

| Group | Source | Columns |
|---|---|---|
| Purchase orders to release this week | `planned_purchase_orders` where Release_Week ≤ week 1 | material, supplier, quantity, arrival week |
| Gaps that need expediting | `past_due_releases` | material, need week, shortfall, lead time |
| Products short in the next N weeks | allocation rows with Current_Unfulfilled_Qty > 0 in weeks 1…N | product, plant, first short week, quantity, main cause (same wording as WP-9) |
| Bottleneck lines in the next N weeks | `line_results` weeks where the line limited a product | line, week, hours used |

- N can be 2, 4 or 8 weeks. The default is 4.
- Each row has a "done" checkbox.
  - **The checkbox is kept only for the browser session.** Cloud has no permanent storage, and nothing is saved.
- Export: one CSV file with a UTF-8 BOM, so that Excel opens Chinese text correctly.
  - Excel `.xlsx` export is not built, because it needs the new dependency `openpyxl`.
- Without line or material data, only the product group is shown, with a note.

**Done when:**
- An AppTest opens the page on demo v2 and finds all four groups.
- The counts match the artifacts.
- The checkbox and the export work.
- The page works on a single-pool run.

### WP-9 Root-cause overview (added by the Owner)

**Problem:** the engine already gives every short product-week a `Binding_Constraint` (MATERIAL, LINE_CAPACITY, CHANGEOVER, DEMAND_EXCEEDS_AVAILABLE). But the cause is shown only for one product and one week, after drilling into the investigation page. No view answers "where does the shortage mainly come from".

**Build (Q13–Q15):** a "Main causes of shortage" card at the top of Overview, for the selected scenario:
1. A bar chart of unmet quantity split by cause: material shortage, line capacity, changeover time, demand above available supply.
2. The top 3 materials and the top 3 lines, each with the unmet quantity it causes.
3. A one-sentence conclusion, e.g. "72% of the shortfall comes from material shortage, mainly Waterproof breathable membrane".
4. Clicking a material opens the Materials page. Clicking a line opens the Lines view.

- The unit is **product quantity** (unmet quantity), not workload or hours (Q14).
- **Single-pool runs** (no line data) show two groups only: "Plant capacity short" and "Other" (the plant still had capacity left). The rule is the investigation page's existing verdict logic. A note says that uploading line and material data gives the material and line detail (Q15).
- The product group in WP-3 uses the same cause wording.

**Done when:**
- An AppTest on demo v2 finds the card, and the split by cause matches `line_material_kpis` (Unmet_*_Qty).
- An AppTest on a single-pool run shows the two-group card and the note.
- The links open the right page.

### WP-10 Plain-language capacity terms (added by the Owner)

**Problem:** "工作負荷係數 / workload factor" and the unit `EqWU` need knowledge of project-specific terms. The UI also uses three names for the same thing (工作負荷係數, 產品工作量係數, 每單位產品需要的工作量).

**Build (Q16–Q19):** change display names only, in the UI, template help, user guides, feature guide and Copilot wording:

| Old | New (zh-TW) | New (English) |
|---|---|---|
| 工作負荷係數 / 產品工作量係數 / workload factor | 每件耗用產能 | Capacity used per unit |
| 工作負荷 / workload | 產能需求 | Capacity required |
| 已分配工作負荷 / allocated workload | 已使用產能 | Capacity used |
| 未滿足工作負荷 / unmet workload | 產能缺口 | Capacity shortfall |
| EqWU | 產能單位 | capacity units |
| HOURS (line model) | 工時 (unchanged) | hours (unchanged) |

- Where "每件耗用產能" first appears (upload, Risks, investigation), a tooltip gives a plain example: "1.5 means one unit uses 1.5 capacity units; with 1,000 units this week the plant can make about 667."
- CSV and engine column names do not change.
- Copilot: wording and term mapping only, no new tool or logic. Offline tests are run. A live check within US$1 is optional.

**Done when:**
- No visible zh-TW or English UI text uses the old terms (a test scans the locale files).
- The existing text tests and the Copilot offline tests pass.
- The tooltip appears in the three places.

### WP-5 Readable trade-off analysis

**Problem:** Scenarios → 情境取捨分析 shows the comparison context as raw JSON (`st.json`, `scenario_planning_app.py` ~line 1825), with unrounded values such as 0.9414358306188926.

**Build (Q7):**
- Replace the JSON at line ~1825 only with a labelled table: comparison scope, policy comparison, input differences and the main KPIs.
- Values are rounded: percentages to one decimal place, quantities to one decimal place.
- The raw JSON stays available in a collapsed "Details" expander for traceability.
- The other `st.json` blocks (Data page, evidence, downloads) are not changed (§7).

**Done when:** no `st.json` block is visible by default on the trade-off view, and an AppTest checks the table.

### WP-6 Shorter page text

**Build (Q8):**
- On Risks, Data and Scenarios, move captions longer than about 40 words above the fold into help tooltips or expanders.
- The wording is not changed, only moved (apart from the WP-10 term change). This is UI backlog item 1.

**Done when:** screenshot check in zh-TW and English. The existing text tests still pass.

### WP-7 First-use guide

**Build (Q9):**
- A dismissible card on Overview shown at first visit, with 3 steps:
  1. Read the alert, the main causes and the KPIs.
  2. Click a hot cell to investigate.
  3. Use the live adjustment panel / This week.
- "Close" hides it for the session. A link in the User Guide reopens it. Nothing is remembered across sessions.
- No new dependency.

**Done when:** an AppTest shows the card, closes it, and the card stays closed after a rerun.

### WP-8 Small fixes

**Build (Q10):**
- **Language menu label in English:** it is truncated ("Select Langu.."). Widen the column or shorten the placeholder.
- **Upload temporary folders:** each session keeps only its latest upload folder, and the previous one is deleted on a new upload. At app start, upload folders older than 24 hours in the app's own temp root are removed.

**Done when:**
- Screenshot check of the header in English.
- A unit test of the cleanup that only removes folders inside the app's own temp root.

---

## 4. Part 2 — decisions answered, built after Part 1

### WP-2 Countermeasure simulation (Planner)

Levers applied on top of one chosen scenario, giving a "with countermeasures" result shown next to the scenario without countermeasures.

| # | Decision | Answer |
|---|---|---|
| D1 (Q20) | Levers | (a) Extra hours on a line for chosen weeks. (b) Pull in an open PO by N weeks. (c) Change one product's Planning_Priority. Moving a product to another line is left out: alternate lines are already used automatically. |
| D2 (Q26) | Limit on extra hours | The user enters hours per line-week. Max = 168 − the week's available hours; above that the input is refused with the reason. No cost model in this phase. |
| D2b (Q27) | Single-pool runs | Lever (a) becomes "extra plant capacity (capacity units) for chosen plant-weeks", max = 100% of that week's capacity (at most double). Labelled "assumed obtainable". |
| D3 (Q28) | Is a pulled-in PO feasible? | A user assumption, no feasibility check, labelled "assumed agreed with supplier". Earliest new arrival is planning week 1. Quantity is unchanged; only the arrival week moves. |
| D1c (Q29) | Priority change | The new value must be 1, 2 or 3 (1 = highest, served first; changed 2026-12-28). Tie-breakers are unchanged (Net Demand DESC, Product Card Id ASC). It affects only the "+ countermeasures" result. |
| D4 (Q21) | Where do results go? | A 5th result "<Scenario> + countermeasures", produced with the same engine and validator. The 4 standard scenarios are unchanged. Comparison deltas: DFR, unmet quantity, ending backlog, material availability, and the change in shortage causes (WP-9 split). |
| D5 (Q22) | How many countermeasure sets? | One active set per session. It can be reset. |
| D6 (Q23) | Does it publish a run? | Yes, as a normal validated run with the levers recorded in the configuration, so the Copilot and the evidence stay consistent. |

### WP-4 Expedite suggestions and material coverage (Buyer)

| # | Decision | Answer |
|---|---|---|
| D7 (Q30) | Expedite rule | For each material shortage week, take the earliest open PO of the same plant and material that arrives after that week. Suggest pulling in min(PO quantity, shortfall) to the shortage week. If no PO exists, suggest an emergency order of the shortfall, marked "inside lead time, needs supplier help". Advisory only. Each pull-in suggestion has an "Add to countermeasures" button that adds it to WP-2 lever (b). Emergency orders have no button, because there is no PO to pull in. |
| D8 (Q24) | Coverage weeks definition | Weeks covered by on-hand stock plus open POs (no planned POs) against the weekly requirement, counted until the projection first falls below zero. Shown per plant and material. |
| D9 (Q25) | Supplier grouping | Materials page gets a supplier filter and a per-supplier summary (shortage count, POs to release, expedite suggestions). |

**Done when (Part 2):** tests for each lever (normal, limit refused, single-pool), the 5th result passes the validator, the 4 standard scenarios are unchanged, the expedite rule and coverage weeks match hand-computed fixtures, and the "Add to countermeasures" button changes the countermeasure set.

---

## 5. Out of scope this phase

- Financial impact (price × unmet quantity), because it needs price data.
- Saved custom scenarios beyond the countermeasure set.
- Copilot tools for materials and lines, and a new full evaluation.
- Excel `.xlsx` export.
- Persisting "done" marks or notes across sessions.
- Renaming CSV or engine columns.
- CI, or real or anonymised data.
- Changes to allocation, KPI or scenario rules.

## 6. Acceptance for the phase

1. Every WP has passing tests. The affected test modules pass (the full suite is run once before release).
2. Single-pool runs and demo v2 give unchanged engine outputs for Part 1.
3. Screenshot check in zh-TW and English of: upload with line files, This week, main causes card, new capacity terms, trade-off table, first-use guide, header.
4. Documentation is updated:
   - CSV inputs / upload help;
   - user guides;
   - feature guide (`docs/ui_ux/FEATURES_AND_DEMO_GUIDE_zh-TW.md`);
   - developer notes and journal;
   - this SCOPE's progress line.
5. Report per AGENTS.md "Output Reporting". Commit and push follow the standing authorization. The Cloud release is a separate Owner decision.

## 7. Future items (recorded, not built)

- Financial impact.
- Saved custom scenarios.
- Copilot material and line tools.
- `.xlsx` export.
- Persistent notes and ownership on action items.
- Overtime cost.
- PO feasibility by supplier.
- Readable tables for the other `st.json` blocks (Data page, evidence, downloads).
- CI.
- Pilot on real data.

## 8. Decision log (grill 2026-12-14)

All answers: "全部照建議" (accept the recommendation).

- Q1–Q11: Part 1 / Part 2 split, build order, WP-1, WP-3, WP-5, WP-6, WP-7, WP-8, release handling.
- Q12–Q19: add WP-9 and WP-10, new order, root-cause card content, quantity as unit, single-pool two groups, display names only, new term table, example tooltip, Copilot wording sync.
- Q20–Q25: D1, D4 (+ cause change), D5, D6, D8, D9.
- Q26–Q30: D2, single-pool capacity lever, D3, priority values, D7 with "Add to countermeasures".
- 2026-12-14 (after the build report): the Owner approved
  - the WP-2 engine change: per-scenario input overrides in the scenario generator and planners;
  - D7: each open PO is suggested once, shortage weeks in date order;
  - the Cloud release of this version.

## Progress

- 2026-12-14: scope decisions settled; the Owner confirmed and asked to implement everything that needs no further approval.
- 2026-12-14: built WP-1, WP-3, WP-9, WP-10, WP-5, WP-6, WP-7, WP-8 and WP-4 (display only; engine unchanged). Tests: `test_upload_lines_materials`, `test_action_views`, `test_capacity_terms`, `test_tradeoff_table`, `test_first_use_and_cleanup`, `test_buyer_views`.
- Not built, waiting for the Owner:
  - ~~WP-2 countermeasure simulation~~ built 2026-12-14 after Owner approval of the engine change: `src/countermeasures.py`, generator and line planner overrides, `dashboard/countermeasure_views.py`, and the "Add to countermeasures" button on the Materials page. Tests: `test_countermeasures`, `test_countermeasure_ui`. Released to Demo `bc563d0`.
  - ~~D7 detail~~ decided 2026-12-14: each open PO is suggested once, shortage weeks in date order (built).
- 2026-12-14: the Owner approved the WP-2 Cloud release and the Copilot brief contract extension (live check at most 10 questions). The Copilot brief fix is in `src/ai_brief` (see developer notes).
- Released (Owner approval 2026-12-14): main `0bcdbd7`, Demo `d17d395` (124 files; fresh-clone manifest check: 0 mismatches; standalone package smoke test: all six pages load with no exception).
- Released (Owner approval 2026-12-14): WP-2 and the Copilot brief fix, main `db384e7`, Demo `bc563d0` (126 files; fresh-clone manifest check: 0 mismatches; standalone package smoke test: all six pages load with no exception; Copilot brief VALIDATED for the default extended demo). Owner Reboot pending. The live Copilot check (9 questions) follows on the deployed app.
