"""Generate the extended synthetic demo dataset (examples/planning/synthetic_realistic).

Owner-approved option B (2026-12-03): 3 plants, 24 products in 4 families, 16 weeks of
order lines. All values are synthetic and deterministic (fixed seed); the planning engine,
scenario definitions and allocation rules are unchanged. Patterns modelled:

* ABC demand mix: a few A items carry most volume; C items are intermittent.
* Seasonality: a promotion peak in weeks 9-11 and random weekly noise.
* Order statuses: a small share of CANCELED / SUSPECTED_FRAUD lines (excluded from demand).
* Plant load: P1 tight (frequent bottleneck), P2 moderate, P3 loose with one maintenance
  week at half capacity.
* Product workload factors from 0.5 to 3.0 EqWU, mixed priorities 1-3.
* Opening inventory, a few opening backlogs and scheduled external receipts (some late in the
  plan, so a few products end with stock).

Each product is made at exactly one plant (the engine's single-sourcing rule).

Usage: python -B scripts/generate_synthetic_realistic.py [output_dir]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 20261203
START_WEEK = pd.Timestamp("2017-01-08")  # week-ending Sunday, same calendar as the small demo
WEEKS = 16
PROMO_WEEKS = {9: 1.35, 10: 1.5, 11: 1.3}  # 1-based week number -> demand factor
MAINTENANCE = ("P3", 12, 0.5)  # plant, 1-based week, capacity factor
# Average order workload divided by weekly capacity, before inventory and receipts. Calibrated on
# 2026-12-03 to give Baseline fulfillment about 94% and realized utilization P1 92%, P2 82%, P3 61%.
TARGET_LOAD = {"P1": 1.25, "P2": 0.95, "P3": 0.75}
STATUS_MIX = (("COMPLETE", 0.95), ("CANCELED", 0.03), ("SUSPECTED_FRAUD", 0.02))
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "examples/planning/synthetic_realistic"

# Product_ID, name, family, plant, ABC class, mean weekly units, workload factor, priority
PRODUCTS = [
    (1001, "Trail Running Shoe", "Footwear", "P1", "A", 60, 1.5, 3),
    (1002, "Road Running Shoe", "Footwear", "P1", "A", 55, 1.5, 3),
    (1003, "Hiking Boot", "Footwear", "P1", "B", 22, 2.5, 2),
    (1004, "Casual Sneaker", "Footwear", "P1", "B", 18, 1.2, 2),
    (1005, "Kids Sandal", "Footwear", "P1", "C", 4, 0.8, 1),
    (1006, "Performance T-Shirt", "Apparel", "P1", "A", 70, 0.6, 2),
    (1007, "Running Shorts", "Apparel", "P1", "B", 25, 0.5, 2),
    (1008, "Rain Jacket", "Apparel", "P1", "B", 14, 2.0, 3),
    (1009, "Thermal Base Layer", "Apparel", "P1", "C", 5, 0.9, 1),
    (1010, "Compression Socks", "Apparel", "P1", "C", 6, 0.5, 1),
    (1011, "Camping Tent", "Outdoor Gear", "P2", "A", 30, 3.0, 3),
    (1012, "Sleeping Bag", "Outdoor Gear", "P2", "B", 16, 2.2, 2),
    (1013, "Trekking Poles", "Outdoor Gear", "P2", "B", 12, 1.0, 2),
    (1014, "Camp Stove", "Outdoor Gear", "P2", "B", 10, 1.8, 2),
    (1015, "Headlamp", "Outdoor Gear", "P2", "A", 40, 0.7, 3),
    (1016, "Water Filter", "Outdoor Gear", "P2", "C", 5, 1.2, 1),
    (1017, "Folding Chair", "Outdoor Gear", "P2", "C", 4, 1.5, 1),
    (1018, "Cooler Box", "Outdoor Gear", "P2", "C", 3, 2.8, 1),
    (1019, "Daypack 20L", "Accessories", "P3", "A", 35, 1.0, 3),
    (1020, "Insulated Bottle", "Accessories", "P3", "B", 20, 0.5, 2),
    (1021, "Sports Cap", "Accessories", "P3", "B", 15, 0.5, 2),
    (1022, "Fitness Tracker Strap", "Accessories", "P3", "C", 6, 0.6, 1),
    (1023, "Yoga Mat", "Accessories", "P3", "C", 5, 1.3, 1),
    (1024, "Duffel Bag", "Accessories", "P3", "C", 3, 1.6, 1),
]
PLANTS = [("P1", "North Plant"), ("P2", "Central Plant"), ("P3", "South Plant")]
# Opening backlog (units) for a few products; receipts: (product, 1-based week, qty)
OPENING_BACKLOG = {1001: 12, 1011: 6, 1006: 10}
RECEIPTS = [(1002, 3, 40), (1006, 5, 60), (1011, 9, 20), (1015, 10, 40), (1019, 10, 30),
            (1001, 10, 50), (1012, 7, 12), (1020, 4, 25), (1003, 11, 15), (1008, 9, 10),
            # Late receipts at the looser plants leave stock at the end of the plan, so some
            # products are Healthy (the engine produces only to net demand, without safety stock).
            (1013, 16, 22), (1015, 16, 70), (1019, 16, 60), (1020, 16, 35), (1021, 16, 26), (1014, 16, 18)]


def _weeks() -> list[pd.Timestamp]:
    return [START_WEEK + pd.Timedelta(weeks=n) for n in range(WEEKS)]


def _demand(rng: np.random.Generator) -> pd.DataFrame:
    """Order lines; each line's date is a day inside its week (Monday to Sunday)."""
    lines, line_id = [], 1
    statuses = [s for s, _ in STATUS_MIX]
    weights = [w for _, w in STATUS_MIX]
    for week_number, week_end in enumerate(_weeks(), 1):
        season = PROMO_WEEKS.get(week_number, 1.0)
        for product, _, _, _, abc, mean, _, _ in PRODUCTS:
            # Every product sells in the first and last week, so the engine treats the
            # weeks in between without orders as known zero demand (not unknown coverage).
            edge = week_number in (1, WEEKS)
            if abc == "C" and not edge and rng.random() < 0.35:
                continue  # intermittent demand: no orders this week
            noise = rng.normal(1.0, 0.25 if abc == "C" else 0.15)
            units = max(1 if edge else 0, int(round(mean * season * max(noise, 0.2))))
            if units == 0:
                continue
            # Typical order lines carry a few units each (average about 3 for A/B, 2 for C items).
            count = int(min(units, max(1, round(units / (2.0 if abc == "C" else 3.0) * rng.uniform(0.8, 1.2)))))
            split = rng.multinomial(units - count, [1 / count] * count) + 1
            for qty in split:
                day = week_end - pd.Timedelta(days=int(rng.integers(0, 7)))
                lines.append({"Order_Line_ID": line_id, "Product_ID": product,
                              "Status": "COMPLETE" if edge else rng.choice(statuses, p=weights),
                              "Date": day.strftime("%Y-%m-%d"), "Quantity": int(qty)})
                line_id += 1
    return pd.DataFrame(lines)


def _capacity() -> pd.DataFrame:
    """Constant weekly workload capacity per plant set from its average planned load."""
    season_mean = np.mean([PROMO_WEEKS.get(n, 1.0) for n in range(1, WEEKS + 1)])
    rows = []
    for plant, _ in PLANTS:
        load = sum(mean * factor for _, _, _, p, _, mean, factor, _ in PRODUCTS if p == plant) * season_mean
        base = round(load / TARGET_LOAD[plant])
        for week_number, week_end in enumerate(_weeks(), 1):
            factor = MAINTENANCE[2] if (plant, week_number) == MAINTENANCE[:2] else 1.0
            rows.append({"Plant_ID": plant, "Capacity": float(round(base * factor)), "Capacity_Version": "realistic-v1",
                         "Provenance_Type": "SYNTHETIC_TEST", "Factor_Version": "realistic-v1",
                         "Workload_Unit": "EqWU", "Week": week_end.strftime("%Y-%m-%d")})
    return pd.DataFrame(rows)


def _initial_inventory(rng: np.random.Generator) -> pd.DataFrame:
    """A items hold 1-2 weeks of cover, B items 0-1 week, C items mostly none."""
    rows = []
    for product, _, _, plant, abc, mean, _, _ in PRODUCTS:
        cover = {"A": rng.uniform(1.0, 2.0), "B": rng.uniform(0.0, 1.0),
                 "C": rng.choice([0.0, 0.0, 1.0])}[abc]
        rows.append({"Plant_ID": plant, "Product_ID": product, "Beginning_Inventory": float(round(mean * cover)),
                     "Beginning_Backlog": float(OPENING_BACKLOG.get(product, 0)),
                     "Provenance_Type": "SYNTHETIC_TEST", "Initial_State_Version": "realistic-v1"})
    return pd.DataFrame(rows)


def _receipts() -> pd.DataFrame:
    plant_of = {p[0]: p[3] for p in PRODUCTS}
    weeks = _weeks()
    return pd.DataFrame([{"Receipt_ID": f"R{n:03d}", "Plant_ID": plant_of[product], "Product_ID": product,
                          "Week": weeks[week - 1].strftime("%Y-%m-%d"), "External_Receipts_Qty": float(qty),
                          "Provenance_Type": "SYNTHETIC_TEST", "Receipt_Schedule_Version": "realistic-v1"}
                         for n, (product, week, qty) in enumerate(RECEIPTS, 1)])


def _config() -> dict:
    """Same scenario definitions as the small demo (frozen business decision)."""
    small = json.loads((ROOT / "examples/planning/synthetic_demo/config.json").read_text(encoding="utf-8"))
    config = dict(small)
    config.update({
        "planning_start_week": START_WEEK.strftime("%Y-%m-%d"),
        "planning_end_week": _weeks()[-1].strftime("%Y-%m-%d"),
        "assumption_version": "synthetic-realistic-v1",
        "eligibility_version": "synthetic-realistic-v1",
    })
    return config


def generate(out_dir: Path) -> dict[str, int]:
    rng = np.random.default_rng(SEED)
    out_dir.mkdir(parents=True, exist_ok=True)
    frames = {
        "products": pd.DataFrame([{"Product_ID": p, "Product_Name": n, "Quantity_Unit": "EA", "Planning_Priority": pr}
                                  for p, n, _, _, _, _, _, pr in PRODUCTS]),
        "plants": pd.DataFrame([{"Plant_ID": p} for p, _ in PLANTS]),
        "product_plant_mapping": pd.DataFrame([{"Product_ID": p, "Plant_ID": pl} for p, _, _, pl, *_ in PRODUCTS]),
        "workload_factors": pd.DataFrame([{"Product_ID": p, "Workload_Factor": f, "Factor_Version": "realistic-v1",
                                           "Workload_Unit": "EqWU", "Provenance_Type": "SYNTHETIC_TEST"}
                                          for p, _, _, _, _, _, f, _ in PRODUCTS]),
        "demand": _demand(rng),
        "initial_inventory": _initial_inventory(rng),
        "external_receipts": _receipts(),
        "weekly_capacity": _capacity(),
    }
    for name, frame in frames.items():
        frame.to_csv(out_dir / f"{name}.csv", index=False, lineterminator="\n")
    (out_dir / "config.json").write_text(json.dumps(_config(), indent=2) + "\n", encoding="utf-8")
    return {name: len(frame) for name, frame in frames.items()}


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    print(generate(target))
