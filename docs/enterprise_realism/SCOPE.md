# Enterprise Realism Phase — Development Scope

Status: **confirmed by the Owner 2026-12-14** ("寫完文件開始實作"). Implementation follows the WP order in §3.
Progress 2026-12-14: WP-A, C, D, E, F committed (f3aa8c2, cee8f6e); WP-B, G, H committed (df265c0) and released to the Cloud Demo `cb7c450` (Owner "發布", 2026-12-14) — see §9 Implementation notes.
Source: Owner request 2026-12-14 and grill decisions Q1–Q22 (all accepted as recommended).

Purpose of this document: fix what this phase builds, what it explicitly does not build, and how "done" is judged, so the phase does not grow beyond the request. Anything not listed in §3 is out of scope; a new idea found during development is added to §8 (future items), not built.

---

## 1. Goal

Make the control tower closer to a real planner/buyer setting:

1. raw-material (BOM) level with suppliers, lead times and purchase suggestions;
2. production lines with product eligibility and changeover time, instead of one capacity pool per plant;
3. user-defined lost-sales % for unfilled orders;
4. demand %, capacity % and lost-sales % adjustable after a run without re-uploading;
5. a synthetic demo whose assumptions follow manufacturing logic (e.g. footwear and apparel lines never interchange).

The product remains a **scenario-based planning decision-support prototype** (AGENTS.md). The core engine stays rule-based, deterministic and explainable; no AI is added to it.

## 2. Decisions this scope rests on

| # | Decision |
|---|---|
| Q1 | New data (lines, BOM, materials) is an **optional data layer**. Without those files the engine runs exactly as today (one EqWU pool per plant). |
| Q2 | **Single-level BOM** (finished good → raw materials); some materials are deliberately shared. Two-level BOM is future. |
| Q3 | Materials are a **hard constraint** on production, allocated with the existing priority order; MRP results (requirements, shortages, planned POs) are also produced. |
| Q4 | Per material: opening stock, open POs with arrival week, one supplier, lead time (weeks), MOQ and lot size, safety stock. Planned POs beyond lead time are assumed to arrive on time. |
| Q5 | Capacity in **hours per line**; each line has eligible products and a run rate (units/hour); a product has a primary line and optional alternate line(s), all in its one plant. |
| Q6 | Changeover: hours deducted per product change on a line within a week, from a family-based matrix; incompatible products cannot use the line. |
| Q7 | Lost-sales %: at the end of each week X% of **all** outstanding unfilled quantity (including older and opening backlog) is lost, the rest carries forward. One % for all products. Replaces Backlog_Policy (0% = carry forward, 100% = lost sales). |
| Q8 | Live adjustment panel (demand %, capacity %, lost-sales %) with a **Recalculate** button, in-memory, no re-upload; also enabled for the demos. |
| Q9 | **Copilot is not extended** this phase; it must keep working on finished-good results. |
| Q10 | Added realism: material scrap rate (in BOM) and material safety stock. Everything else in §8. |
| Q11 | Demo demand quantities **×100** (order count, dates and pattern unchanged). |
| Q12 | Keep 3 plants; P1 has a footwear workshop and a sewing workshop that never share lines. |
| Q13–Q15 | Line table, changeover table and material table as approved (§5). |
| Q16 | Material stock is **per plant**; no cross-plant material allocation. |
| Q17 | Lead-time/MOQ logic by material class; generic supplier names only. |
| Q18 | Four designed demo storylines (§5.4). |
| Q19 | Every unfilled quantity gets a **binding-constraint reason**. |
| Q20 | New Materials page; Plant bottleneck view extended to lines; live panel in the page header. |
| Q21 | Five new KPIs (§4.6). |
| Q22 | No new "supplier delay" scenario; the four scenarios stay. |

## 3. In scope — work packages

Order of delivery: WP-A → WP-C → WP-D → WP-E → WP-F → WP-B → WP-G → WP-H.

### WP-A Lost-sales %
- Scenario/run parameter `Lost_Sales_Pct` (0–100).
- End-of-week rule: fulfil old backlog first, then current demand (unchanged); then `Lost = Pct × remaining unfilled`, the rest becomes next week's backlog.
- Old configs: `Backlog_Policy` still accepted as alias (CARRY_FORWARD → 0, LOST_SALES → 100). The rule that rejects LOST_SALES when opening backlog exists is removed.
- **Done when:** 0% and 100% reproduce today's CARRY_FORWARD and LOST_SALES outputs exactly on the existing test fixtures; unit tests for 0, 30, 100%, opening backlog, zero demand.

### WP-C Production lines and changeover
- New optional inputs: `lines` (Plant, Line, weekly hours or shifts × hours × days), `line_products` (Line, Product, Run_Rate units/hour, Preference 1 = primary), `changeover_matrix` (Line, From family/product, To family/product, Hours), product family per product.
- Allocation per Scenario × Plant × Week, products in the **unchanged priority order**. For each product: try lines in preference order; before producing on a line, deduct the changeover from the previous product on that line (first product of a week: from the last product run on that line the week before; none if the same). If the remaining hours do not cover the changeover, the product is not placed on that line this week.
- Capacity scenario multiplier applies to every line's hours in the affected plant(s)/weeks.
- **Done when:** with no line files, all existing tests pass unchanged; with line files, tests for normal, constrained, zero-hours, incompatible product, alternate-line spill-over, changeover larger than remaining hours, deterministic output.

### WP-D Materials, BOM and MRP
- New optional inputs: `materials` (Material, Unit, Supplier, Lead_Time_Weeks, MOQ, Lot_Size, Safety_Stock), `bom` (Product, Material, Qty_Per_Unit, Scrap_Pct), `material_inventory` (Plant, Material, On_Hand), `open_purchase_orders` (Plant, Material, Arrival_Week, Qty).
- Production of a product is limited by `min over its materials of available / (Qty_Per_Unit × (1 + Scrap_Pct))`; materials are consumed in priority order within the plant-week (per-plant stock, Q16).
- Planned POs: generated from the unconstrained net requirement for weeks ≥ week 1 + lead time, to keep projected stock ≥ safety stock, rounded up to MOQ / lot size. Inside the lead time only on-hand + open POs are available. A requirement whose release week would be before week 1 is reported as **past-due release**, not created. Safety stock is a replenishment target, not a reservation (production may consume it).
- **Frozen-rule change (approved by Q3):** `Allocated = min(Net Demand, line capacity after changeover, material-feasible quantity)`. Net Demand definition and priority order unchanged.
- **Done when:** tests for material-binding, shared material across products in priority order, scrap, open-PO arrival, lead-time window, MOQ/lot rounding, past-due release, zero stock, deterministic output.

### WP-E Shortage reason attribution
- Each product-week unfilled quantity gets `Binding_Constraint` ∈ {LINE_CAPACITY (line id), MATERIAL (material id), CHANGEOVER, DEMAND_EXCEEDS_AVAILABLE} and the quantity attributed.
- Root-cause tab uses this field.
- **Done when:** each demo storyline (§5.4) is attributed to the expected reason by an automated test.

### WP-F Demo dataset v2
- Regenerated by `scripts/generate_synthetic_realistic.py` (fixed seed) with ×100 demand, lines, changeover matrix, BOM, materials, suppliers, stock and open POs per §5.
- Every assumption carries a short rationale column or comment (process, why shared / not shared).
- Calibration targets, checked by test: Baseline shared-line utilisation 85–95% on average; FW1 and KN are bottlenecks in promotion weeks 9–11; P3 BG maintenance in week 12; the four storylines appear.
- The small demo stays as is (legacy path coverage).

### WP-B Live adjustment panel
- Header panel after a demo load or upload: demand %, capacity %, lost-sales %, **Recalculate** button; recomputes the four scenarios in memory; values kept in the session; all pages refresh.
- Measured today: a full 4-scenario run of the extended demo takes ~2.5 s; target after WP-C/D: ≤ 5 s on the v2 demo.
- **Done when:** UI test (Playwright) changes each value, recalculates, and sees KPI tiles change; no re-upload needed.

### WP-G UI views and KPIs
- **Materials page (Buyer):** shortage list (material, plant, weeks, quantity, affected products); weekly supply/demand chart per material (requirement, stock, open POs, planned POs); planned PO table (material, supplier, release week, arrival week, quantity after MOQ/lot).
- **Lines view (Planner)** in Risk › Plant bottlenecks: hours per line per week split into production / changeover / idle; bottleneck weeks marked.
- **KPIs** (§4.6) shown as tiles where relevant.
- Existing pages change only where a field they show is affected. Labels in zh-TW and English as today.

### WP-H Documentation and downstream compatibility
- Update `docs/planning_csv_inputs.md`, templates in `examples/planning/templates/`, user guides, `docs/ui_ux/FEATURES_AND_DEMO_GUIDE_zh-TW.md`, KPI definition doc, developer notes / project journal per AGENTS.md.
- Copilot: existing tool tests pass; it still answers finished-good questions on the v2 demo; it does not claim material or line facts it has no tool for.
- Deck prompts (`docs/presentation/`): demo numbers refreshed to v2; a note that the 71.7% evaluation applies to the pre-v2 version.
- The Copilot evaluation report and its frozen bank/answer key are **historical evidence and are not edited**.

## 4. Definitions added or changed

### 4.1 Unchanged frozen rules
Net Demand definition; priority order (Planning_Priority ASC (1 highest, since 2026-12-28), Net Demand DESC, Product ID ASC); capacity shared at Scenario × Plant × Week (now subdivided into lines when line data exists); scenario definitions (Baseline, Demand_Surge, Capacity_Disruption, Combined_Stress).

### 4.2 Changed (Owner-approved by this grill)
- Allocation adds line-capacity-after-changeover and material-feasible limits (Q3, Q6).
- Backlog_Policy replaced by Lost_Sales_Pct; Lost Sales KPI follows it (Q7).

### 4.3–4.5 Line, changeover, material rules
As in WP-C and WP-D above.

### 4.6 New KPIs
| KPI | Definition |
|---|---|
| Material_Availability_Rate | planned quantity whose materials are fully available ÷ planned quantity |
| Line_Utilization (production / changeover) | hours used for production and for changeover ÷ available hours, per line |
| Changeover_Loss_Pct | changeover hours ÷ available hours |
| Unfilled_By_Reason | unfilled quantity split by Binding_Constraint |
| Planned_PO_Count / Past_Due_Release_Count | planned POs in the horizon / requirements whose release week is before week 1 |

## 5. Demo v2 design (approved)

### 5.1 Lines (Q13)
| Plant | Line | Process | Primary products | Alternate |
|---|---|---|---|---|
| P1 | FW1 running-shoe assembly | cementing | Trail Running Shoe, Road Running Shoe | Casual Sneaker |
| P1 | FW2 heavy footwear | lasting + waterproof bonding | Hiking Boot, Casual Sneaker | — |
| P1 | INJ EVA injection | one-piece injection | Kids Sandal | — |
| P1 | KN knit sewing | knit cut & sew | Performance T-Shirt, Running Shorts, Thermal Base Layer | — |
| P1 | WV waterproof outerwear | woven + seam taping | Rain Jacket | Running Shorts |
| P1 | SK circular knitting | circular knit | Compression Socks | — |
| P2 | SW heavy sewing | heavy-duty sewing | Camping Tent, Sleeping Bag | — |
| P2 | MT tube processing | cut, bend, rivet | Trekking Poles, Folding Chair | — |
| P2 | AS assembly & test | assembly + functional test | Camp Stove, Headlamp, Water Filter | — |
| P2 | RM rotomolding | rotomolding | Cooler Box | — |
| P3 | BG bag sewing | sewing | Daypack 20L, Duffel Bag | Sports Cap |
| P3 | CP cap sewing | small-part sewing | Sports Cap | — |
| P3 | BT vacuum bottle | draw, weld, vacuum | Insulated Bottle | — |
| P3 | MD silicone molding | compression molding | Fitness Tracker Strap | — |
| P3 | EX extrusion | TPE extrusion | Yoga Mat | — |

Hours: footwear lines 2 shifts × 8 h × 6 days = 96 h/week; other lines 2 × 8 × 5 = 80 h/week. P3 week-12 maintenance applies to BG only. Footwear lines never run apparel and vice versa.

### 5.2 Changeover (Q14)
| Line | Change | Hours | Reason |
|---|---|---|---|
| FW1 | Trail ↔ Road | 2 | last size set and outsole mold |
| FW1 | running shoe ↔ Casual Sneaker | 6 | lasts, adhesive and oven settings |
| FW2 | Hiking Boot ↔ Casual Sneaker | 8 | bonding equipment shutdown and cleaning |
| KN | T-Shirt ↔ Base Layer | 4 | switch to flatlock machines |
| KN | T-Shirt/Base Layer ↔ Shorts | 3 | patterns and elastic equipment |
| WV | Rain Jacket ↔ Shorts | 32 (2 days) | seam-taping off, woven setup, re-qualification |
| SW | Tent ↔ Sleeping Bag | 16 (1 day) | fill-injection rig vs wide-width feed table |
| MT | Poles ↔ Chair | 6 | cutting and bending jigs |
| AS | among Stove / Headlamp / Filter | 4–8 | test station change (gas-leak / electrical / filtration) |
| BG | Daypack ↔ Duffel | 3 | patterns |
| BG | bags ↔ Sports Cap | 8 | small-part sewing setup |

### 5.3 Materials (Q15, Q17)
Single-level BOM with scrap: fabric cutting 8–12%, injection/extrusion 3–5%, assembly components 1%.

| Material | Used by | Lead-time class |
|---|---|---|
| Engineered mesh | Trail, Road, Casual Sneaker | regional fabric 3–4 wk |
| EVA compound | Trail, Road, Casual Sneaker, Kids Sandal | regional 3–4 wk |
| Rubber outsole compound | 4 shoes | regional 3–4 wk |
| Full-grain leather | Hiking Boot | regional 3–4 wk |
| **Waterproof breathable membrane** | **Hiking Boot, Rain Jacket** | imported 8 wk |
| Laces | 4 shoes | local 1 wk |
| Polyester knit | T-Shirt, Shorts | regional 3–4 wk |
| Merino blend | Base Layer | regional 3–4 wk |
| **Nylon DWR fabric** | **Rain Jacket, Tent, Daypack, Duffel** (3 plants, separate stock) | regional 3–4 wk |
| Nylon/spandex yarn | Compression Socks | regional 3–4 wk |
| Synthetic fill | Sleeping Bag | regional 3–4 wk |
| **Aluminium tube** | **Trekking Poles, Folding Chair** | regional 3–4 wk |
| Stainless steel sheet | Camp Stove, Insulated Bottle (2 plants) | regional 3–4 wk |
| **LED electronic module** | **Headlamp** | electronics 12 wk |
| Lithium battery | Headlamp | electronics 12 wk |
| Hollow-fibre cartridge | Water Filter | imported 8 wk |
| PE rotomolding powder | Cooler Box | regional 3–4 wk |
| **Zipper** | **Rain Jacket, Tent, Sleeping Bag, Daypack, Duffel** | trims 4 wk |
| Cotton twill | Sports Cap | regional 3–4 wk |
| Silicone | Fitness Tracker Strap | regional 3–4 wk |
| TPE pellets | Yoga Mat | regional 3–4 wk |

MOQ/lot: fabric in 500 m roll multiples, zippers in 1,000 multiples, imported/electronics large MOQ, local small. Suppliers named generically (e.g. "Membrane Supplier A").

### 5.4 Storylines (Q18)
1. **Membrane:** short in weeks 4–7; Hiking Boot (priority 2) yields to Rain Jacket (priority 1); recovers when an open PO lands in week 8.
2. **LED module:** 12-week lead time ⇒ whole horizon depends on stock + open POs; Headlamp short in promotion weeks and planned POs cannot fix it in time.
3. **Zipper:** ample buffer (control case); tight only under Demand_Surge / Combined_Stress.
4. **Capacity:** FW1 and KN bottlenecks in promotion weeks, made tighter by changeover.

## 6. Out of scope this phase (will not be built)

- Copilot tools, prompts or verification for materials, lines or changeover; a new Copilot evaluation.
- Two-level BOM / semi-finished goods.
- Cross-plant production, alternate plants, central material pool, multi-sourcing.
- Overtime / extra shifts; finished-good safety stock; frozen planning time fence.
- Cost, price, revenue-at-risk, ROI.
- Daily or sequence-level scheduling inside a week.
- Supplier-delay scenario or any new scenario type.
- Per-product or per-family lost-sales %.
- Changes to the small packaged demo or to the DataCo legacy dashboard.
- Release to the Cloud Demo (separate Owner decision after review).

## 7. Acceptance for the phase

1. Full unit-test suite passes (currently 1,245 tests), plus the new tests listed per WP.
2. Legacy equivalence: existing fixtures without new files give byte-identical engine outputs, except the intended removal of the LOST_SALES-with-opening-backlog rejection.
3. Demo v2 calibration and storyline tests pass (WP-E, WP-F).
4. Live panel recalculation ≤ 5 s on demo v2 (measured and reported).
5. Screenshot check of the Materials page, Lines view and live panel (zh-TW).
6. Documentation in WP-H updated; report per AGENTS.md "Output Reporting".

## 8. Future items (recorded, not built)

Supplier-delay scenario; overtime; finished-good safety stock; two-level BOM; alternate plants / multi-sourcing; cost and revenue at risk; frozen time fence; per-family lost-sales %; Copilot material/line tools and re-evaluation.

## 9. Implementation notes (deviations and clarifications, 2026-12-14)

- **Demo v2 location (WP-F):** generated by a new script `scripts/generate_synthetic_enterprise.py` into `examples/planning/synthetic_enterprise/` (version `synthetic-enterprise-v2`). It reuses the v1 generator with the same seed. The v1 folder `examples/planning/synthetic_realistic/` is kept unchanged so the frozen Copilot evaluation (71.7%, V2 bank) stays reproducible. The app's extended demo now points to v2.
- **Live panel (WP-B):** available on Overview, Scenarios, Risks and Materials. Ranges: demand −50…+100%, capacity −100…0%, lost sales 0…100%; Baseline stays at 1.0/1.0. Upload inputs are kept in a temporary folder for the session so recalculation needs no re-upload. Measured full 4-scenario run on v2: ~3.1–3.4 s.
- **Upload form:** the shortage-policy selectbox is replaced by a Lost_Sales_Pct number input (0 = carry forward).
- **Root-cause view:** when the engine names a Binding_Constraint, the verdict uses it ("Main constraint: material short: …") instead of the plant-pool reading, which cannot see materials or changeovers. With lines, a plant-week counts as short when any line limited a product; a caption explains this.
- **Copilot (WP-H):** the published-run admission accepts the extra line/material artifacts by name but never reads them; any other unknown artifact is still rejected (test in `tests/test_enterprise_views.py`). Runs with lines use the uploaded-run (published_run) dataset mode.
