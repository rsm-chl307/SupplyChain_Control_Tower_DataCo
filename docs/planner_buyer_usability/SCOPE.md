# Planner / Buyer Usability Phase — Development Scope

Status: **DRAFT, waiting for Owner confirmation** (2026-12-14).
Source: the Owner asked on 2026-12-14 for an evaluation of next improvements for planners and buyers, then approved the recommended order: "核准你的建議，照這個順序開始寫Scope文件".

Purpose: fix what this phase builds, what it does not build, and how "done" is judged, so the phase does not grow beyond the request. Anything not listed in §3 or §4 is out of scope. A new idea found during development goes to §7 (future items) and is not built.

The phase has two parts:
- **Part 1** needs no new business rule. It is built once this document is confirmed.
- **Part 2** needs new business rules. Its decisions (§4) are put to the Owner first, and it is built only after they are answered.

---

## 1. Goal

Move the control tower from "finding problems" to "acting on them":

1. Real users can upload their own line and material data.
2. A weekly action list tells the planner and the buyer what to handle this week.
3. The pages are easier to read and to learn.
4. (Part 2) The planner can test countermeasures. The buyer gets expedite suggestions and material coverage.

## 2. Frozen rules

The following stay unchanged:
- Net Demand definition, priority order, allocation, backlog / lost-sales %, line / changeover / material rules (enterprise realism SCOPE §4), KPI definitions and scenario definitions.
- Part 1 only presents existing engine outputs.
- Part 2 changes planning **inputs** (hours, PO dates, priorities). It never changes allocation rules.
- The Copilot is not extended.

---

## 3. Part 1 — no new business rules (build after confirmation)

### WP-1 Upload of line and material data

**Problem:** the upload workflow on the Data page cannot take the 8 line and material files. They work only through a JSON configuration path, so only the demo can use the enterprise features.

**Build:**
- Add `lines`, `line_calendar`, `line_products`, `changeovers`, `materials`, `bom`, `material_inventory` and `open_purchase_orders` to the upload registry (`CSV_INPUT_SCHEMAS`).
  - Their required and optional columns follow `docs/planning_csv_inputs.md`.
  - They get their own expander: "Production lines and materials (optional)".
- Column mapping and aliases work the same way as for the existing files.
- Templates for these files are added to the existing template download.
- When `lines` is uploaded:
  - the `weekly_capacity` and `workload_factors` uploaders and the capacity-calibration option are disabled, with a one-line reason, because the loader rejects them together with lines;
  - the uniform workload-factor option is disabled for the same reason.
- When material files are uploaded without `lines`, a validation error is shown.
- Validation errors from the loader are shown the same way as today.

**Done when:** an AppTest uploads the demo v2 files through the form, validates them, runs the plan, and sees the Materials page and Lines view. Uploading without line files still works as before.

### WP-3 Weekly action list (Planner and Buyer)

**Build:** a new page, "本週待辦 / This week", placed after Overview. It uses the selected scenario. "This week" means the first week of the planning horizon, because the data are planned from a fixed start week and are not tied to today's date.

The list has four groups, built only from published outputs:

| Group | Source | Columns |
|---|---|---|
| Purchase orders to release this week | `planned_purchase_orders` where Release_Week ≤ week 1 | material, supplier, quantity, arrival week |
| Gaps that need expediting | `past_due_releases` | material, need week, shortfall, lead time |
| Products short in the next N weeks | allocation rows with Current_Unfulfilled_Qty > 0 in weeks 1…N | product, plant, first short week, quantity, main constraint |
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

### WP-5 Readable trade-off analysis

**Problem:** Scenarios → 情境取捨分析 shows the comparison context as raw JSON (`st.json`, `scenario_planning_app.py` ~line 1825), with unrounded values such as 0.9414358306188926.

**Build:**
- Replace the JSON with a labelled table: comparison scope, policy comparison, input differences and the main KPIs.
- Values are rounded: percentages to one decimal place, quantities to one decimal place.
- The raw JSON stays available in a collapsed "Details" expander for traceability.

**Done when:** no `st.json` block is visible by default, and an AppTest checks the table.

### WP-6 Shorter page text

**Build:**
- On Risks, Data and Scenarios, move captions longer than about 40 words above the fold into help tooltips or expanders.
- The wording is not changed, only moved. This is UI backlog item 1.

**Done when:** screenshot check in zh-TW and English. The existing text tests still pass.

### WP-7 First-use guide

**Build:**
- A dismissible card on Overview shown at first visit, with 3 steps:
  1. Read the alert and KPIs.
  2. Click a hot cell to investigate.
  3. Use the live adjustment panel / This week.
- "Close" hides it for the session. A link in the User Guide reopens it.
- No new dependency.

**Done when:** an AppTest shows the card, closes it, and the card stays closed after a rerun.

### WP-8 Small fixes

- **Language menu label in English:** it is truncated ("Select Langu.."). Widen the column or shorten the placeholder.
- **Upload temporary folders:** each session keeps only its latest upload folder, and the previous one is deleted on a new upload. At app start, upload folders older than 24 hours in the app's temp root are removed.

**Done when:**
- Screenshot check of the header in English.
- A unit test of the cleanup that only removes folders inside the app's own temp root.

---

## 4. Part 2 — needs Owner decisions first (not built until answered)

### WP-2 Countermeasure simulation (Planner)

Levers applied on top of one chosen scenario, giving a "with countermeasures" result shown next to the scenario without countermeasures.

| # | Decision | Recommendation |
|---|---|---|
| D1 | Which levers? | (a) Extra hours on a line for chosen weeks. (b) Pull in an open PO by N weeks. (c) Change one product's Planning_Priority. Moving a product to another line is left out: alternate lines are already used automatically. |
| D2 | Limit on extra hours | The user enters hours per line-week. Max = 168 − available hours. No cost model in this phase. |
| D3 | Is a pulled-in PO feasible? | It is treated as a user assumption: no feasibility check. It is labelled "assumed agreed with supplier". |
| D4 | Where do results go? | A 5th result "<Scenario> + countermeasures", produced in memory with the same engine and validator. The 4 standard scenarios are unchanged. Comparison deltas are shown for DFR, unmet quantity, ending backlog and material availability. |
| D5 | How many countermeasure sets? | One active set per session. It can be reset. |
| D6 | Does it publish a run? | Yes, as a normal validated run with the levers recorded in the configuration, so the Copilot and the evidence stay consistent. |

### WP-4 Expedite suggestions and material coverage (Buyer)

| # | Decision | Recommendation |
|---|---|---|
| D7 | Expedite rule | For each material shortage week, take the earliest open PO of the same plant and material that arrives after that week. Suggest pulling in min(PO quantity, shortfall) to the shortage week. If no PO exists, suggest an emergency order of the shortfall and mark it "inside lead time". Advisory only. The buyer can apply it through WP-2 lever (b). |
| D8 | Coverage weeks definition | Weeks covered by on-hand stock plus open POs (no planned POs) against the weekly requirement, counted until the projection first falls below zero. Shown per plant and material. |
| D9 | Supplier grouping | Materials page gets a supplier filter and a per-supplier summary (shortage count, POs to release, expedite suggestions). |

---

## 5. Out of scope this phase

- Financial impact (price × unmet quantity), because it needs price data.
- Saved custom scenarios beyond the countermeasure set.
- Copilot tools for materials and lines, and a new evaluation.
- Excel `.xlsx` export.
- Persisting "done" marks or notes across sessions.
- CI, or real or anonymised data.
- Changes to allocation, KPI or scenario rules.

## 6. Acceptance for the phase

1. Every WP has passing tests. The affected test modules pass (the full suite is run once before release).
2. Single-pool runs and demo v2 give unchanged engine outputs for Part 1.
3. Screenshot check in zh-TW and English of: upload with line files, This week, trade-off table, first-use guide, header.
4. Documentation is updated:
   - CSV inputs / upload help;
   - user guides;
   - feature guide;
   - developer notes and journal;
   - this SCOPE's progress line.
5. Report per AGENTS.md "Output Reporting". The Cloud release is a separate Owner decision.

## 7. Future items (recorded, not built)

- Financial impact.
- Saved custom scenarios.
- Copilot material and line tools.
- `.xlsx` export.
- Persistent notes and ownership on action items.
- Overtime cost.
- PO feasibility by supplier.
- CI.
- Pilot on real data.
