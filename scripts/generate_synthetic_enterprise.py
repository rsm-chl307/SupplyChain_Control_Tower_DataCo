"""Generate demo v2 with production lines, changeovers and materials (examples/planning/synthetic_enterprise).

Enterprise realism phase, docs/enterprise_realism/SCOPE.md §5 (Owner decisions Q11-Q18, 2026-12-14).
All values are synthetic and deterministic.

* Demand, opening stock, opening backlog and finished-good receipts come from the v1 generator
  (same seed, same order lines and dates) with every quantity x100 (Q11): an order line is a
  distributor batch order, so lines can carry realistic run rates.
* 3 plants, 15 lines (Q12/Q13). Footwear and apparel are separate workshops in P1 and never share
  a line. Run rates follow each product's relative work content and are scaled per line to a target
  Baseline load (shared lines tight, dedicated lines loose).
* Changeover hours per product pair follow the process reason in SCOPE §5.2 (Q14).
* Single-level BOM with scrap (Q15), per-plant material stock (Q16), lead time / MOQ / lot by
  material class and generic supplier names (Q17).
* Opening material stock covers each material's lead-time window with a buffer, so planned POs can
  take over afterwards; four storylines are built in on purpose (Q18):
    1. Waterproof membrane: weeks 4-7 only partial supplier shipments; Hiking Boot (priority 2) yields
       to Rain Jacket (priority 3); a large open PO lands in week 8.
    2. LED module: 12-week lead time, so the whole horizon depends on stock + open POs, which follow
       average demand; the promotion weeks 9-11 run short.
    3. Zipper: small buffer; fine at Baseline, tight under Demand_Surge / Combined_Stress.
    4. FW1 and KN are the capacity bottlenecks in promotion weeks, made tighter by changeovers.

Usage: python -B scripts/generate_synthetic_enterprise.py [output_dir]
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import generate_synthetic_realistic as v1  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "examples/planning/synthetic_enterprise"
SCALE = 100
VERSION = "synthetic-enterprise-v2"
WEEKS = v1._weeks()
PROMO = {n - 1: f for n, f in v1.PROMO_WEEKS.items()}  # 0-based week index -> factor

# Line, plant, name, process, workshop, shifts/day, hours/shift, days/week, Baseline load target, rationale
LINES = [
    ("P1-FW1", "P1", "Running-shoe assembly", "Cementing", "Footwear", 2, 8, 6, 1.0,
     "Trail and road shoes share the same cemented construction; only lasts and outsole molds change."),
    ("P1-FW2", "P1", "Heavy footwear assembly", "Lasting + waterproof bonding", "Footwear", 2, 8, 6, 0.92,
     "Hiking boots need heavy lasting and membrane bonding; casual sneakers can also be built here."),
    ("P1-INJ", "P1", "EVA injection", "One-piece injection", "Footwear", 2, 8, 6, 0.4,
     "One-piece injected sandals need no assembly; the injection machine makes nothing else."),
    ("P1-KN", "P1", "Knit sewing", "Knit cut & sew", "Sewing", 2, 8, 5, 0.97,
     "T-shirts, shorts and base layers are all knit garments; only needle setups and patterns change."),
    ("P1-WV", "P1", "Waterproof outerwear", "Woven + seam taping", "Sewing", 2, 8, 5, 0.85,
     "Seam-taping equipment is specific to waterproof jackets; woven shorts can borrow the line after re-qualification."),
    ("P1-SK", "P1", "Circular knitting", "Circular knit", "Sewing", 2, 8, 5, 0.4,
     "Circular sock-knitting machines cannot make any other product."),
    ("P2-SW", "P2", "Heavy sewing", "Heavy-duty sewing", "Soft goods", 2, 8, 5, 0.92,
     "Tents and sleeping bags are both large-panel sewing."),
    ("P2-MT", "P2", "Tube processing", "Cut, bend, rivet", "Hard goods", 2, 8, 5, 0.88,
     "Trekking poles and folding chairs share aluminium tube cutting and bending."),
    ("P2-AS", "P2", "Assembly & test", "Assembly + functional test", "Hard goods", 2, 8, 5, 0.9,
     "Small assembly line shared by stoves, headlamps and filters; each needs its own test station."),
    ("P2-RM", "P2", "Rotomolding", "Rotomolding", "Hard goods", 2, 8, 5, 0.4,
     "The rotomolding oven makes only cooler boxes."),
    ("P3-BG", "P3", "Bag sewing", "Sewing", "Accessories", 2, 8, 5, 0.92,
     "Daypacks and duffel bags share bag sewing; caps can be made here less efficiently."),
    ("P3-CP", "P3", "Cap sewing", "Small-part sewing", "Accessories", 2, 8, 5, 0.5, "Dedicated cap line."),
    ("P3-BT", "P3", "Vacuum bottle", "Draw, weld, vacuum", "Accessories", 2, 8, 5, 0.55, "Dedicated vacuum-bottle line."),
    ("P3-MD", "P3", "Silicone molding", "Compression molding", "Accessories", 2, 8, 5, 0.4, "Dedicated silicone molding press."),
    ("P3-EX", "P3", "TPE extrusion", "Extrusion", "Accessories", 2, 8, 5, 0.4, "Dedicated TPE extrusion line."),
]
LINE_MAINTENANCE = ("P3-BG", 11, 0.5)  # line, 0-based week (week 12), share of hours available

# Product -> [(line, relative work content, preference)]; work content is minutes-per-unit on a common scale.
ROUTING = {
    1001: [("P1-FW1", 1.00, 1)], 1002: [("P1-FW1", 0.90, 1)],
    1003: [("P1-FW2", 1.60, 1)], 1004: [("P1-FW2", 0.80, 1), ("P1-FW1", 0.92, 2)],
    1005: [("P1-INJ", 0.30, 1)],
    1006: [("P1-KN", 0.50, 1)], 1007: [("P1-KN", 0.45, 1), ("P1-WV", 0.60, 2)], 1009: [("P1-KN", 0.60, 1)],
    1008: [("P1-WV", 1.80, 1)], 1010: [("P1-SK", 0.10, 1)],
    1011: [("P2-SW", 2.50, 1)], 1012: [("P2-SW", 1.50, 1)],
    1013: [("P2-MT", 0.60, 1)], 1017: [("P2-MT", 0.90, 1)],
    1014: [("P2-AS", 1.20, 1)], 1015: [("P2-AS", 0.40, 1)], 1016: [("P2-AS", 0.80, 1)],
    1018: [("P2-RM", 2.00, 1)],
    1019: [("P3-BG", 1.00, 1)], 1024: [("P3-BG", 1.30, 1)], 1021: [("P3-CP", 0.30, 1), ("P3-BG", 0.45, 2)],
    1020: [("P3-BT", 0.50, 1)], 1022: [("P3-MD", 0.15, 1)], 1023: [("P3-EX", 0.60, 1)],
}
# (line, product a, product b, hours, reason): symmetric
CHANGEOVERS = [
    ("P1-FW1", 1001, 1002, 2, "Swap last size set and outsole mold"),
    ("P1-FW1", 1001, 1004, 6, "Change lasts, adhesive system and oven temperature"),
    ("P1-FW1", 1002, 1004, 6, "Change lasts, adhesive system and oven temperature"),
    ("P1-FW2", 1003, 1004, 8, "Shut down and clean the waterproof bonding equipment"),
    ("P1-KN", 1006, 1009, 4, "Switch to flatlock machines for the base layer"),
    ("P1-KN", 1006, 1007, 3, "Change patterns and waistband elastic equipment"),
    ("P1-KN", 1009, 1007, 3, "Change patterns and waistband elastic equipment"),
    ("P1-WV", 1008, 1007, 32, "Seam taping off, woven setup and equipment re-qualification (2 days)"),
    ("P2-SW", 1011, 1012, 16, "Fill-injection rig vs wide-width feed table (1 day)"),
    ("P2-MT", 1013, 1017, 6, "Change tube cutting and bending jigs"),
    ("P2-AS", 1014, 1015, 6, "Gas-leak test station to electrical test station"),
    ("P2-AS", 1014, 1016, 8, "Gas-leak test station to filtration test rig"),
    ("P2-AS", 1015, 1016, 4, "Electrical test station to filtration test rig"),
    ("P3-BG", 1019, 1024, 3, "Change patterns"),
    ("P3-BG", 1019, 1021, 8, "Small-part sewing setup for caps"),
    ("P3-BG", 1024, 1021, 8, "Small-part sewing setup for caps"),
]
# Material, name, unit, class, supplier, lead weeks, MOQ, lot, safety-stock weeks
MATERIALS = [
    ("MESH", "Engineered mesh", "m2", "Regional fabric", "Textile Supplier A", 3, 1000, 500, 1.0),
    ("EVA", "EVA foam compound", "kg", "Regional compound", "Polymer Supplier A", 3, 1000, 500, 1.0),
    ("RUBBER", "Rubber outsole compound", "kg", "Regional compound", "Polymer Supplier B", 3, 1000, 500, 1.0),
    ("LEATHER", "Full-grain leather", "sqft", "Regional fabric", "Leather Supplier A", 4, 2000, 1000, 1.0),
    ("MEMBRANE", "Waterproof breathable membrane", "m2", "Imported", "Membrane Supplier A", 8, 2000, 500, 1.0),
    ("LACES", "Shoe laces", "pair", "Local", "Trims Supplier Local", 1, 1000, 1000, 0.5),
    ("POLY_KNIT", "Polyester knit fabric", "m", "Regional fabric", "Textile Supplier B", 3, 1000, 500, 1.0),
    ("MERINO", "Merino blend fabric", "m", "Regional fabric", "Textile Supplier C", 4, 1000, 500, 1.0),
    ("NYLON_DWR", "Nylon DWR fabric", "m", "Regional fabric", "Textile Supplier D", 4, 1000, 500, 1.0),
    ("NYLON_YARN", "Nylon/spandex yarn", "kg", "Regional compound", "Yarn Supplier A", 3, 200, 100, 1.0),
    ("FILL", "Synthetic fill", "kg", "Regional compound", "Fill Supplier A", 3, 1000, 500, 1.0),
    ("ALU_TUBE", "Aluminium tube", "m", "Regional metal", "Metal Supplier A", 3, 2000, 1000, 1.0),
    ("STEEL", "Stainless steel sheet", "kg", "Regional metal", "Metal Supplier B", 3, 1000, 500, 1.0),
    ("LED_MODULE", "LED electronic module", "pc", "Electronics", "Electronics Supplier A", 12, 5000, 1000, 2.0),
    ("LI_BATTERY", "Lithium battery", "pc", "Electronics", "Electronics Supplier B", 12, 5000, 1000, 2.0),
    ("FILTER", "Hollow-fibre filter cartridge", "pc", "Imported", "Filtration Supplier A", 8, 2000, 500, 2.0),
    ("PE_POWDER", "PE rotomolding powder", "kg", "Regional compound", "Polymer Supplier C", 2, 1000, 500, 1.0),
    ("ZIPPER", "Zipper", "pc", "Trims", "Zipper Supplier A", 4, 5000, 1000, 1.0),
    ("COTTON_TWILL", "Cotton twill", "m", "Regional fabric", "Textile Supplier E", 3, 500, 250, 1.0),
    ("SILICONE", "Silicone compound", "kg", "Regional compound", "Polymer Supplier D", 3, 100, 50, 1.0),
    ("TPE", "TPE pellets", "kg", "Regional compound", "Polymer Supplier E", 3, 1000, 500, 1.0),
]
# Product, material, quantity per unit, scrap % (cutting 8-12, injection/extrusion 3-5, components 1)
BOM = [
    (1001, "MESH", 0.12, 10), (1001, "EVA", 0.25, 4), (1001, "RUBBER", 0.30, 4), (1001, "LACES", 1, 1),
    (1002, "MESH", 0.12, 10), (1002, "EVA", 0.22, 4), (1002, "RUBBER", 0.20, 4), (1002, "LACES", 1, 1),
    (1003, "LEATHER", 2.5, 12), (1003, "MEMBRANE", 0.20, 10), (1003, "RUBBER", 0.45, 4), (1003, "LACES", 1, 1),
    (1004, "MESH", 0.10, 10), (1004, "EVA", 0.20, 4), (1004, "RUBBER", 0.25, 4), (1004, "LACES", 1, 1),
    (1005, "EVA", 0.30, 4),
    (1006, "POLY_KNIT", 1.2, 10), (1007, "POLY_KNIT", 0.8, 10), (1009, "MERINO", 1.4, 10),
    (1008, "MEMBRANE", 1.6, 10), (1008, "NYLON_DWR", 2.2, 10), (1008, "ZIPPER", 1, 1),
    (1010, "NYLON_YARN", 0.04, 3),
    (1011, "NYLON_DWR", 9.0, 10), (1011, "ZIPPER", 2, 1), (1012, "FILL", 1.1, 3), (1012, "ZIPPER", 1, 1),
    (1013, "ALU_TUBE", 2.6, 5), (1017, "ALU_TUBE", 4.0, 5),
    (1014, "STEEL", 0.6, 5), (1015, "LED_MODULE", 1, 1), (1015, "LI_BATTERY", 1, 1), (1016, "FILTER", 1, 1),
    (1018, "PE_POWDER", 3.5, 3),
    (1019, "NYLON_DWR", 0.9, 10), (1019, "ZIPPER", 3, 1), (1024, "NYLON_DWR", 1.6, 10), (1024, "ZIPPER", 2, 1),
    (1020, "STEEL", 0.35, 5), (1021, "COTTON_TWILL", 0.35, 10), (1022, "SILICONE", 0.03, 4), (1023, "TPE", 1.1, 4),
]
# Opening-stock cover beyond the lead-time window (share of that window's need); storyline overrides below.
DEFAULT_BUFFER = 0.20
ZIPPER_BUFFER = 0.04  # storyline 3: enough at Baseline, short when demand is +10%


def _family() -> dict[int, str]:
    return {p: fam for p, _, fam, *_ in v1.PRODUCTS}


def _plant() -> dict[int, str]:
    return {p: plant for p, _, _, plant, *_ in v1.PRODUCTS}


def _scaled_v1(rng: np.random.Generator) -> dict[str, pd.DataFrame]:
    demand = v1._demand(rng)
    initial = v1._initial_inventory(rng)
    receipts = v1._receipts()
    demand["Quantity"] = demand.Quantity * SCALE
    initial["Beginning_Inventory"] *= SCALE
    initial["Beginning_Backlog"] *= SCALE
    initial["Initial_State_Version"] = VERSION
    receipts["External_Receipts_Qty"] *= SCALE
    receipts["Receipt_Schedule_Version"] = VERSION
    return {"demand": demand, "initial_inventory": initial, "external_receipts": receipts}


def _weekly_gross(demand: pd.DataFrame) -> dict[int, list[float]]:
    """Qualified units per product-week before netting."""
    qualified = demand[demand.Status.eq("COMPLETE")].copy()
    dates = pd.to_datetime(qualified.Date)
    qualified["Week"] = dates + pd.to_timedelta((6 - dates.dt.dayofweek) % 7, unit="D")
    gross = qualified.groupby(["Product_ID", "Week"]).Quantity.sum()
    return {p: [float(gross.get((p, w), 0.0)) for w in WEEKS] for p, *_ in v1.PRODUCTS}


def _weekly_need(demand: pd.DataFrame, initial: pd.DataFrame, receipts: pd.DataFrame) -> dict[int, list[float]]:
    """Qualified units per product-week, net of opening stock/backlog and receipts (unconstrained)."""
    qualified = demand[demand.Status.eq("COMPLETE")].copy()
    dates = pd.to_datetime(qualified.Date)
    qualified["Week"] = dates + pd.to_timedelta((6 - dates.dt.dayofweek) % 7, unit="D")
    gross = qualified.groupby(["Product_ID", "Week"]).Quantity.sum()
    arrivals = receipts.assign(Week=pd.to_datetime(receipts.Week)).groupby(["Product_ID", "Week"]).External_Receipts_Qty.sum()
    need = {}
    for row in initial.itertuples(index=False):
        projected = row.Beginning_Inventory - row.Beginning_Backlog
        weekly = []
        for week in WEEKS:
            projected += float(arrivals.get((row.Product_ID, week), 0.0)) - float(gross.get((row.Product_ID, week), 0.0))
            weekly.append(max(-projected, 0.0))
            projected = max(projected, 0.0)
        need[row.Product_ID] = weekly
    return need


def _lines(need: dict[int, list[float]]) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    line_rows, eligibility, calendar = [], [], []
    by_line: dict[str, list[tuple[int, float, int]]] = {}
    for product, routes in ROUTING.items():
        for line, content, preference in routes:
            by_line.setdefault(line, []).append((product, content, preference))
    changeover_mean = {}
    for line, a, b, hours, _ in CHANGEOVERS:
        changeover_mean.setdefault(line, []).append(hours)
    for line, plant, name, process, workshop, shifts, hours, days, target, rationale in LINES:
        weekly_hours = shifts * hours * days
        primary = [(p, c) for p, c, pref in by_line[line] if pref == 1]
        load = sum(np.mean(need[p]) * c for p, c in primary)  # content-minutes per week
        setups = len(primary) * float(np.mean(changeover_mean[line])) if len(primary) > 1 else 0.0
        scale = (target * weekly_hours - setups) / load  # hours per content-minute
        for product, content, preference in by_line[line]:
            rate = 1.0 / (content * scale)
            if preference > 1:
                rate *= 0.8  # alternate line: slower, less suited equipment
            eligibility.append({"Line_ID": line, "Product_ID": product, "Run_Rate": round(rate, 1), "Preference": preference,
                                "Rationale": "Primary line" if preference == 1 else "Alternate line at 80% of primary efficiency"})
        line_rows.append({"Plant_ID": plant, "Line_ID": line, "Line_Name": name, "Process": process, "Workshop": workshop,
                          "Shifts_Per_Day": shifts, "Hours_Per_Shift": hours, "Days_Per_Week": days, "Rationale": rationale})
    line, week, share = LINE_MAINTENANCE
    days = next(l[7] for l in LINES if l[0] == line)
    calendar.append({"Line_ID": line, "Week": WEEKS[week].strftime("%Y-%m-%d"), "Available_Hours": 2 * 8 * days * share,
                     "Reason": "Planned maintenance: half the week"})
    changeovers = []
    for line_id, a, b, hours, reason in CHANGEOVERS:
        for x, y in ((a, b), (b, a)):
            changeovers.append({"Line_ID": line_id, "From_Product_ID": x, "To_Product_ID": y, "Changeover_Hours": float(hours), "Reason": reason})
    return pd.DataFrame(line_rows), pd.DataFrame(eligibility), pd.DataFrame(changeovers), pd.DataFrame(calendar)


def _materials(need: dict[int, list[float]], gross: dict[int, list[float]]) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    plant = _plant()
    master = pd.DataFrame([{"Material_ID": m, "Material_Name": n, "Unit": u, "Material_Class": c, "Supplier": s,
                            "Lead_Time_Weeks": lt, "MOQ": float(moq), "Lot_Size": float(lot)}
                           for m, n, u, c, s, lt, moq, lot, _ in MATERIALS])
    lead = {x[0]: x[5] for x in MATERIALS}
    safety_weeks = {x[0]: x[8] for x in MATERIALS}
    bom = pd.DataFrame([{"Product_ID": p, "Material_ID": m, "Qty_Per_Unit": q, "Scrap_Pct": float(s)} for p, m, q, s in BOM])
    usage: dict[tuple[str, str], list[float]] = {}
    for p, m, q, s in BOM:
        per_unit = q * (1 + s / 100)
        key = (plant[p], m)
        usage[key] = [a + b * per_unit for a, b in zip(usage.get(key, [0.0] * len(WEEKS)), need[p])]
    gross_usage: dict[tuple[str, str], list[float]] = {}
    for p, m, q, s in BOM:
        key = (plant[p], m)
        gross_usage[key] = [a + b * q * (1 + s / 100) for a, b in zip(gross_usage.get(key, [0.0] * len(WEEKS)), gross[p])]
    stock_rows, open_rows = [], []
    po = 0
    for (plant_id, material), weekly in sorted(usage.items()):
        lt = lead[material]
        average = float(np.mean(weekly))
        safety = round(average * safety_weeks[material], -1)
        window = sum(weekly[:lt])
        on_hand = window * (1 + DEFAULT_BUFFER) + safety
        if material == "ZIPPER":
            on_hand = window * (1 + ZIPPER_BUFFER)
        if material == "MEMBRANE":
            # Storyline 1: stock covers weeks 1-3; weeks 4-7 get partial shipments that cover the
            # Rain Jacket but not the Hiking Boot; a large PO lands in week 8.
            jacket = [n * 1.6 * 1.1 for n in need[1008]]
            on_hand = sum(weekly[:3]) * 1.02
            for week in range(3, 7):
                po += 1
                open_rows.append({"PO_ID": f"PO-{po:04d}", "Plant_ID": plant_id, "Material_ID": material, "Week": WEEKS[week].strftime("%Y-%m-%d"),
                                  "PO_Qty": float(round(jacket[week] * 1.05, -1)), "Note": "Partial supplier shipment (capacity allocation at supplier)"})
            po += 1
            open_rows.append({"PO_ID": f"PO-{po:04d}", "Plant_ID": plant_id, "Material_ID": material, "Week": WEEKS[7].strftime("%Y-%m-%d"),
                              "PO_Qty": float(round(sum(weekly[3:8]) * 1.1 + safety, -2)), "Note": "Delayed bulk shipment arrives"})
        if material in {"LED_MODULE", "LI_BATTERY"}:
            # Storyline 2: no planned PO can land within the 12-week horizon window; open POs follow
            # average (not promotion) demand. Batteries get extra so the LED module is the binding part.
            on_hand = sum(weekly[:3]) * 1.05
            usual = float(np.mean(gross_usage[(plant_id, material)][3:8]))  # pre-promotion weekly usage
            extra = 1.35 if material == "LI_BATTERY" else 1.0
            for week in range(3, 12):
                po += 1
                open_rows.append({"PO_ID": f"PO-{po:04d}", "Plant_ID": plant_id, "Material_ID": material, "Week": WEEKS[week].strftime("%Y-%m-%d"),
                                  "PO_Qty": float(round(usual * extra, -2)), "Note": "Scheduled supplier delivery (allocation at normal, pre-promotion demand)"})
        stock_rows.append({"Plant_ID": plant_id, "Material_ID": material, "On_Hand": float(round(on_hand, -1)), "Safety_Stock": float(safety)})
    return master, bom, pd.DataFrame(stock_rows), pd.DataFrame(open_rows)


def _config() -> dict:
    config = v1._config()
    for definition in config["scenarios"]:
        definition.pop("Backlog_Policy", None)
        definition["Lost_Sales_Pct"] = 0
    files = {name: {"path": f"{name}.csv"} for name in [
        "products", "plants", "product_plant_mapping", "demand", "initial_inventory", "external_receipts",
        "lines", "line_calendar", "line_products", "changeovers", "materials", "bom", "material_inventory", "open_purchase_orders"]}
    config.update({"assumption_version": VERSION, "eligibility_version": VERSION, "files": files})
    return config


def generate(out_dir: Path) -> dict[str, int]:
    rng = np.random.default_rng(v1.SEED)
    out_dir.mkdir(parents=True, exist_ok=True)
    frames = _scaled_v1(rng)
    need = _weekly_need(frames["demand"], frames["initial_inventory"], frames["external_receipts"])
    lines, eligibility, changeovers, calendar = _lines(need)
    materials, bom, stock, open_pos = _materials(need, _weekly_gross(frames["demand"]))
    family = _family()
    frames.update({
        "products": pd.DataFrame([{"Product_ID": p, "Product_Name": n, "Product_Family": family[p], "Quantity_Unit": "EA", "Planning_Priority": pr}
                                  for p, n, _, _, _, _, _, pr in v1.PRODUCTS]),
        "plants": pd.DataFrame([{"Plant_ID": p, "Plant_Name": n} for p, n in v1.PLANTS]),
        "product_plant_mapping": pd.DataFrame([{"Product_ID": p, "Plant_ID": pl} for p, _, _, pl, *_ in v1.PRODUCTS]),
        "lines": lines, "line_calendar": calendar, "line_products": eligibility, "changeovers": changeovers,
        "materials": materials, "bom": bom, "material_inventory": stock, "open_purchase_orders": open_pos,
    })
    for name, frame in frames.items():
        frame.to_csv(out_dir / f"{name}.csv", index=False, lineterminator="\n")
    (out_dir / "config.json").write_text(json.dumps(_config(), indent=2) + "\n", encoding="utf-8")
    return {name: len(frame) for name, frame in frames.items()}


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    print(generate(target))
