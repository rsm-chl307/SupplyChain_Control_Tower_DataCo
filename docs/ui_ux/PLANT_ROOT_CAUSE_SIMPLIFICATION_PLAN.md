# Plant Bottlenecks and Root Cause Investigation simplification plan

Date: 2026-12-06. Owner request: the Plant Bottlenecks and Root Cause Investigation tabs (Risks page) are too
complex to give users the key information quickly. Root Cause Investigation should be entered from Plant
Bottlenecks, going from plant level to product level, and should show much less at once.

Scope: display only (Streamlit dashboard). No engine, KPI, allocation, priority or risk-rule change. Every value
shown comes from the published engine outputs (`allocation_result`, `capacity_pools`, `performance_result`).

## Problems found

| Tab | Today | Why it is hard to use |
|---|---|---|
| Plant Bottlenecks | Full plant summary table, a plant select box, an "Investigate plant" button, the full weekly pool table, a default bar chart and a full contributor table, all at once. | The answer to "which plant is short, when, and which products suffer" is spread over three tables with technical columns. The button opens the investigation on the plant's first week, usually not a problem week, and with no product chosen. |
| Root Cause Investigation | A path selector (Product → Plant → Week / Plant → Week → Product), three to four select boxes, four full tables (selected week, shared capacity, adjacent weeks, all products in the pool), a signal sentence, a lineage expander and one expander with download per evidence artifact (about ten). | No conclusion is stated. The user has to read raw rows to work out whether the week was short of capacity and where the product stood in the allocation order. Two paths with different select-box orders add choices that do not change the answer. |

## Design

### 1. Plant Bottlenecks: plant level first, then products

1. **Plant cards** (one per plant, in the engine summary order, most constrained first): utilization over the
   horizon, capacity-short weeks out of plan weeks, unmet workload. A plant with any short week is marked red.
2. **Plant picker** (segmented control); the most constrained plant is selected by default.
3. **Weekly utilization chart** for the chosen plant: one bar per week, short weeks highlighted, a 100 % line,
   and one sentence such as "13 of 16 weeks short; first short week 2017-01-29".
4. **Affected products** at that plant, ranked by unmet workload: product, priority, unmet workload, weeks with
   demand not met in its own week, first such week, ending backlog. Only the products with a problem are listed
   first; products without a problem follow.
5. **"View root cause"**: choose a product (the top-ranked product by default) and open Root Cause Investigation on
   that plant, that product and the product's first problem week at that plant.
6. The previous full tables (plant summary, weekly pool rows, all contributors) move into one collapsed
   "Detailed data" expander.

### 2. Root Cause Investigation: one answer, then evidence on demand

1. **One path: Plant → Product → Week**, three select boxes in one row. The product list is filtered to the plant;
   weeks where the product had demand not met in its own week are marked with "⚠". The path selector is removed.
2. **Entries keep working** and now always land on a meaningful record:
   - From Plant Bottlenecks: plant, product, first problem week.
   - From Product risk / Scenario comparison: product; the plant is the product's plant; the week is the first
     problem week.
   - From the Overview heat map: plant and week; the product is the one with the largest unmet workload in that
     plant-week (then the largest quantity not met in its week; otherwise the first product).
3. **Conclusion box** (one or two sentences, built from engine fields only, no new rule):
   - Demand not met this week and the plant-week pool has unmet workload: "X units were not met this week. Plant P
     was fully used this week (utilization U); this product was number k of n in the allocation order, and the k-1
     products before it used A workload."
   - Demand not met but the pool still had capacity left: states the remaining capacity and says the shortfall was
     not caused by this week's capacity running out.
   - Demand met: says so, and mentions open ending backlog if any.
4. **Three figures**: quantity not met this week, plant utilization this week, allocation position k / n with
   priority.
5. **Observed signals** as a short bullet list (the existing `Risk_Signals`, translated), with the existing
   "co-occurrence, not proven causation" caption.
6. **Two compact tables**: this plant-week's allocation order (order, product, priority, required, produced,
   allocated and unmet workload, quantity not met, with the selected product marked) and the product's previous /
   selected / next week (demand, production, not met, ending backlog).
7. **"Show full evidence and downloads"** toggle (off by default) shows the four full investigation tables, source
   lineage and the per-artifact evidence expanders with CSV downloads, unchanged.

## What does not change

- `investigation_views`, `filter_investigation_evidence`, `investigation_evidence_csv` and the evidence exports.
- Engine outputs, KPI definitions, risk thresholds, Copilot.
- The Product risk and Scenario risk tabs.

## Tests

- Regression: AI group (293 tests) and UI group (193 tests) show the same pre-existing failures as their baselines and no new ones.

- Existing investigation tests are updated to the single path; the data-equality checks against
  `investigation_views` stay and run with the evidence toggle on.
- New tests: plant cards and affected-product ranking; "View root cause" opens the right plant, product and first
  problem week; heat-map entry picks the most affected product; conclusion text for a short week.

## Status

- [x] Plan recorded (this file).
- [x] Implementation (`dashboard/scenario_planning_app.py`, `dashboard/ui_shell.py`, locale catalogs, in-app user guide).
- [x] Review and fixes (see below).
- [x] Release: main `b9bb67f`, Demo `e38187c` (93 files, fresh-clone manifest check 0 mismatches). Owner Reboot pending.

## Implementation notes

- Plant Bottlenecks: `_plant_bottlenecks`, `_plant_products`, `ui_shell.plant_utilization_chart`.
- Root Cause Investigation: `_root_cause_investigation` (single path), `_resolve_investigation_entry` (pure hand-off
  resolution), `_investigation_conclusion`, `_investigation_evidence` (the previous evidence block, behind the
  `investigation_show_evidence` toggle). Hand-offs: `_open_investigation(plant, product, week)` and
  `_seed_investigation` for cross-page entries.
- On first visit the investigation opens on the most constrained plant's most affected product.

## Review (2026-12-06) and fixes

| # | Finding | Action |
|---|---|---|
| 1 | Product hand-off could pair the first problem week (any plant) with a different plant. | Fixed: the plant is taken from the row of the earliest problem week. Unit test. |
| 2 | Phase 1 browser acceptance scripts use the removed path selector. | Not changed: those historical scripts already target the pre-redesign tabs ("Planning Risk Summary", "Scenario Trade-off Analysis") removed in UI/UX U1. Known issue. |
| 3 | A stale week could survive a hand-off for a product with no problem week. | Fixed: every hand-off clears the previous plant, product and week. Unit test. |
| 4 | The "capacity ran out" verdict used only the plant pool's shortage. | Fixed: it also requires the product's own unmet workload; otherwise a neutral "plant short, but this product was fully allocated" text. |
| 5 | Clicking the selected plant again cleared the segmented control. | Fixed: the last plant is restored. |
| 6 | Numeric IDs were sorted as text. | Fixed: numeric order when every ID is a number. Unit test. |
| 7 | Zero-capacity weeks had no bar in the weekly chart. | Fixed: drawn as a red triangle on the axis. |
| 8 | Plant tab filtered by scenario only (a pre-existing pattern). | Fixed for the new tab: also filtered by the run's `Run_ID`. |
| 9 | Plan status not updated. | Fixed (this section). |
| 10 | Browser check: weekly bars rendered as thin lines (time axis). | Fixed: one band per week. Re-checked in a headless browser and with the related tests. |

## Tests

- New: `tests/test_root_cause_navigation.py` (7), two tests in `tests/test_ui_overview_control_tower.py`
  (plant → product → root cause; switching plants).
- Updated to the single path: `test_dashboard_app`, `test_comparison_dashboard`, `test_dashboard_upload_workflow`,
  `test_ui_overview_control_tower`. `test_dashboard_app`, the comparison render test and the upload test already
  failed on the unchanged `HEAD` for unrelated, known reasons (translated scenario labels in displayed tables,
  English-default assumptions); the failure set is identical before and after this change.
