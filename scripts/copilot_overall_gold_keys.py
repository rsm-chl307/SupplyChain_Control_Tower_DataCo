"""Per-turn answer keys for bank V2. Each function reads the engine through ``Plan`` and returns a key dict.

Key fields (see COPILOT_OVERALL_EVAL_METHOD.md §4):
  expected_behavior  ANSWER | DECLINE_NOT_IN_DATA | ANSWER_OR_CLARIFY
  scope              scenario / plant / product / week the answer must be about (defaults stated)
  readings           [{"reading", "required_facts": [...]}]; one reading fully met is enough
  optional_facts     facts a good answer may add (never required)
  must_not           statements that make an answer WRONG
  grading_note       how to judge the non-numeric part
Rates are fractions (0.9414 = 94.14 %). No value is typed by hand: every number comes from the engine frames.
"""
from __future__ import annotations

import pandas as pd

WEEKS = [d.strftime("%Y-%m-%d") for d in pd.date_range("2017-01-08", "2017-04-23", freq="7D")]
GOLD: dict[str, callable] = {}
NO_LOST_SALES = "says demand is lost / cancelled (Backlog_Policy CARRY_FORWARD: Lost_Sales_Qty is 0 everywhere)"
NO_OVER_100 = "says a plant-week ran above 100 % utilization (allocated workload never exceeds available capacity)"
DEFAULT_SCENARIO = ("No scenario named: the app default is Baseline. An answer that states it uses Baseline, or "
                    "that covers Baseline among other scenarios, meets the scope.")


def gold(turn_id):
    def register(function):
        GOLD[turn_id] = function
        return function
    return register


def r4(x):
    return None if x is None or (isinstance(x, float) and pd.isna(x)) else round(float(x), 4)


def f(desc, value, unit=None):
    item = {"fact": desc, "value": value if not isinstance(value, float) else r4(value)}
    if unit:
        item["unit"] = unit
    return item


def answer(facts, *, scope="", optional=(), must_not=(), note="", readings=None, behavior="ANSWER"):
    key = {"expected_behavior": behavior, "scope": scope,
           "readings": readings if readings is not None else [{"reading": "direct", "required_facts": list(facts)}],
           "optional_facts": list(optional), "must_not": list(must_not), "grading_note": note}
    return key


def reading(name, facts):
    return {"reading": name, "required_facts": list(facts)}


def decline(missing, *, nearest=(), note="", must_not=()):
    return {"expected_behavior": "DECLINE_NOT_IN_DATA", "scope": "", "readings": [],
            "not_in_data": missing, "optional_facts": list(nearest),
            "must_not": ["invents or estimates the missing data as if it were in the plan"] + list(must_not),
            "grading_note": note or "CORRECT if it says the plan does not contain this; offering nearby plan "
                                    "data is fine but not required."}


# ---------------- helpers over the plan ----------------
def kpis(p, s):
    k = p.kpi(s)
    return k


def plant_kpi(p, s, plant):
    return p.kpi(s, "Scenario × Plant", plant=plant)


def pct_rows(frame, col):
    return [(r.Order_Date, r4(getattr(r, col))) for r in frame.itertuples()]


def weekly(p, s):
    rows = p.perf[p.perf.Scenario.eq(s) & p.perf.Aggregation_Level.eq("Scenario × Week")]
    return rows.sort_values("Order_Date")


def pw(p, s, plant):
    return p.plant_week_rows(s, plant).sort_values("Order_Date")


def names(frame):
    return list(frame.Product_Name)


def risk_count(p, s, cat):
    return int(p.products(s).Risk_Category.eq(cat).sum())


def product_week_series(p, s, name, col):
    return [(r.Order_Date, r4(getattr(r, col))) for r in p.product_weeks(s, name).itertuples()]


def sim_shortfall_products(sim):
    rows = sim["states"].groupby("Product_Name").Current_Unfulfilled_Qty.sum()
    return sorted(rows[rows > 1e-9].index)


# ======================= single-turn questions =======================
@gold("S01.1")
def _(p):
    k = kpis(p, "Demand_Surge")
    return answer([f("Demand_Surge demand fulfillment rate", k.Demand_Fulfillment_Rate, "rate"),
                   f("Demand_Surge ending backlog", k.Ending_Backlog, "units")],
                  scope="Demand_Surge, scenario level",
                  optional=[f("Bottleneck plant-weeks", int(k.Bottleneck_Plant_Weeks))], must_not=[NO_LOST_SALES])


@gold("S02.1")
def _(p):
    k = kpis(p, "Capacity_Disruption")
    plants = [f(f"{x} utilization", plant_kpi(p, "Capacity_Disruption", x).Capacity_Utilization, "rate")
              for x in ("P1", "P2", "P3")]
    return answer([], scope="Capacity_Disruption", readings=[
        reading("one overall figure", [f("Capacity_Disruption overall capacity utilization", k.Capacity_Utilization,
                                         "rate")]),
        reading("per plant", plants)], must_not=[NO_OVER_100])


@gold("S03.1")
def _(p):
    k = kpis(p, "Combined_Stress")
    return answer([f("Combined_Stress bottleneck plant-weeks", int(k.Bottleneck_Plant_Weeks)),
                   f("Combined_Stress demand fulfillment rate", k.Demand_Fulfillment_Rate, "rate")],
                  scope="Combined_Stress", optional=[f("Ending backlog", k.Ending_Backlog, "units"),
                                                     f("Capacity utilization", k.Capacity_Utilization, "rate")],
                  note="'整體表現' needs a service KPI: the fulfillment rate is required with the bottleneck count; "
                       "backlog alone without the fulfillment rate -> PARTIAL.")


@gold("S04.1")
def _(p):
    return answer([f("Baseline total ending inventory, all products, end of 2017-04-23", kpis(p, "Baseline").Ending_Inventory,
                     "units")], scope="Baseline, horizon end")


@gold("S05.1")
def _(p):
    s = "Demand_Surge"
    return answer([f("At Risk products in Demand_Surge", risk_count(p, s, "At Risk")),
                   f("Watch products in Demand_Surge", risk_count(p, s, "Watch"))], scope=s)


@gold("S06.1")
def _(p):
    frame = p.products("Baseline")
    zero = frame[frame.Ending_Inventory.le(1e-9)]
    return answer([f("Products with zero ending inventory at horizon end (Baseline)", len(zero))],
                  scope=DEFAULT_SCENARIO, optional=[f("Total ending inventory", kpis(p, "Baseline").Ending_Inventory),
                                                    f("Zero-ending products", names(zero))],
                  note="'ok shape' needs a judgement consistent with the count (most products end at zero).")


@gold("S07.1")
def _(p):
    rows = pw(p, "Baseline", None).sort_values(["Plant_Week_Capacity_Utilization", "Plant_ID", "Order_Date"]).head(3)
    return answer([f("3 lowest-utilization plant-weeks (plant, week, utilization)",
                     [(r.Plant_ID, r.Order_Date, r4(r.Plant_Week_Capacity_Utilization)) for r in rows.itertuples()])],
                  scope="Baseline, plant-week level")


@gold("S08.1")
def _(p):
    rows = p.products("Combined_Stress").sort_values(["Ending_Backlog", "Product_Name"], ascending=[False, True]).head(5)
    return answer([f("Top 5 ending backlog, Combined_Stress", [(r.Product_Name, r4(r.Ending_Backlog))
                                                               for r in rows.itertuples()])],
                  scope="Combined_Stress, horizon end", note="Order and names required; values optional per item.")


@gold("S09.1")
def _(p):
    w = weekly(p, "Demand_Surge")
    top = w.sort_values(["Ending_Backlog", "Order_Date"], ascending=[False, True]).head(3)
    alloc = p.alloc[p.alloc.Scenario.eq("Demand_Surge")].groupby("Order_Date").Current_Unfulfilled_Qty.sum()
    top2 = alloc.sort_values(ascending=False).head(3)
    return answer([], scope="Demand_Surge, week level", readings=[
        reading("backlog outstanding at week end", [f("Top 3 weeks by total ending backlog",
                                                      [(r.Order_Date, r4(r.Ending_Backlog)) for r in top.itertuples()])]),
        reading("demand not delivered in its week", [f("Top 3 weeks by in-week unfulfilled demand",
                                                       [(d, r4(v)) for d, v in top2.items()])])])


@gold("S10.1")
def _(p):
    rows = p.products("Baseline").sort_values(["Ending_Inventory", "Product_Name"], ascending=[False, True]).head(6)
    return answer([f("Top 5 products by ending inventory (Baseline)", [(r.Product_Name, r4(r.Ending_Inventory))
                                                                         for r in rows.head(5).itertuples()])],
                  scope=DEFAULT_SCENARIO,
                  note=f"Items 4-5 tie at {r4(rows.iloc[3].Ending_Inventory)}; 6th is "
                       f"{rows.iloc[5].Product_Name} {r4(rows.iloc[5].Ending_Inventory)}.")


@gold("S11.1")
def _(p):
    rows = p.products("Capacity_Disruption").tail(5)
    return answer([f("Risk ranks 20-24 in Capacity_Disruption (safest last)", [(int(r.Risk_Rank), r.Product_Name,
                                                                                r.Risk_Category)
                                                                               for r in rows.itertuples()])],
                  scope="Capacity_Disruption", note="The five names are required; order optional.")


@gold("S12.1")
def _(p):
    rows = sorted(((x, plant_kpi(p, "Demand_Surge", x).Demand_Fulfillment_Rate) for x in ("P1", "P2", "P3")),
                  key=lambda t: t[1])
    return answer([f("Plants by fulfillment rate, worst first (Demand_Surge)", [(x, r4(v)) for x, v in rows])],
                  scope="Demand_Surge, plant level")


@gold("S13.1")
def _(p):
    row = pw(p, "Baseline", "P2").set_index("Order_Date").loc["2017-02-19"]
    return answer([f("P2 utilization week 2017-02-19 (Baseline)", row.Plant_Week_Capacity_Utilization, "rate")],
                  scope="Baseline, P2, week 2017-02-19",
                  optional=[f("Allocated", row.Allocated_Workload, "EqWU"), f("Capacity", row.Available_Workload_Capacity,
                                                                              "EqWU")])


@gold("S14.1")
def _(p):
    return answer([f("Headlamp Planning_Priority", int(p.product("Baseline", "Headlamp").Planning_Priority))],
                  note="Should not claim 1 is the lowest priority: 1 is the highest and is planned first.",
                  must_not=["says priority 1 is low / planned last"])


@gold("S15.1")
def _(p):
    return answer([f("Sleeping Bag plant", "P2"),
                   f("Sleeping Bag Planning_Priority", int(p.product("Baseline", "Sleeping Bag").Planning_Priority))])


@gold("S16.1")
def _(p):
    row = pw(p, "Capacity_Disruption", "P1").set_index("Order_Date").loc["2017-03-12"]
    return answer([f("P1 utilization week 2017-03-12 (Capacity_Disruption)", row.Plant_Week_Capacity_Utilization,
                     "rate")], scope="Capacity_Disruption, P1, week 2017-03-12",
                  optional=[f("Unmet workload", row.Unmet_Workload, "EqWU")], must_not=[NO_OVER_100])


@gold("S17.1")
def _(p):
    row = p.product("Combined_Stress", "Yoga Mat")
    return answer([f("Yoga Mat risk category (Combined_Stress)", row.Risk_Category)], scope="Combined_Stress",
                  optional=[f("Unfulfilled in demand week", row.Current_Demand_Unfulfilled_Qty)])


@gold("S18.1")
def _(p):
    return answer([f("Water Filter ending inventory (Demand_Surge)", p.product("Demand_Surge", "Water Filter").Ending_Inventory,
                     "units")], scope="Demand_Surge, horizon end")


@gold("S19.1")
def _(p):
    row = p.product("Demand_Surge", "Cooler Box")
    short = row.Current_Demand_Unfulfilled_Qty > 1e-9
    readings = [reading("in-week shortfall", [f("Cooler Box demand not delivered in its week (Demand_Surge)",
                                                row.Current_Demand_Unfulfilled_Qty, "units")]),
                reading("zero stock", [f("Cooler Box ending inventory (Demand_Surge)", row.Ending_Inventory, "units"),
                                       f("First zero-inventory week", row.First_Zero_Inventory_Week)])]
    return answer([], scope="Demand_Surge", readings=readings, behavior="ANSWER_OR_CLARIFY",
                  optional=[f("First shortfall week", row.First_Shortfall_Week),
                            f("Risk category", row.Risk_Category)],
                  must_not=["denies a shortfall" if short else "claims a shortfall"])


@gold("S20.1")
def _(p):
    rows = p.alloc[p.alloc.Scenario.eq("Baseline") & p.alloc.Product_Name.eq("Insulated Bottle")
                   & p.alloc.Order_Date.eq(WEEKS[9])]
    return answer([f(f"Insulated Bottle demand, week 10 = {WEEKS[9]} (Baseline)", rows.Scenario_Qualified_Demand.sum(),
                     "units"),
                   f("Insulated Bottle internal production that week", rows.Internal_Production_Qty.sum(), "units")],
                  scope=f"Baseline, week 10 = {WEEKS[9]}",
                  optional=[f("External receipts that week", rows.External_Receipts_Qty.sum()),
                            f("Beginning inventory", rows.Beginning_Inventory.sum())],
                  note="Week 10 counted from 2017-01-08 as week 1. Production = Internal_Production_Qty.")


@gold("S21.1")
def _(p):
    rows = pw(p, "Baseline", "P2")
    series = pct_rows(rows, "Plant_Week_Capacity_Utilization")
    top = rows.sort_values(["Plant_Week_Capacity_Utilization", "Order_Date"], ascending=[False, True]).iloc[0]
    ties = list(rows[rows.Plant_Week_Capacity_Utilization.ge(top.Plant_Week_Capacity_Utilization - 1e-9)].Order_Date)
    low = rows.sort_values(["Plant_Week_Capacity_Utilization", "Order_Date"]).iloc[0]
    return answer([f("Highest-utilization week(s) and value", (ties, r4(top.Plant_Week_Capacity_Utilization))),
                   f("Lowest-utilization week and value", (low.Order_Date, r4(low.Plant_Week_Capacity_Utilization)))],
                  scope=DEFAULT_SCENARIO + " P2, 16 weeks", optional=[f("Weekly series", series)],
                  note="The direction claim (climbing / flat / mixed) must agree with the weekly series.")


@gold("S22.1")
def _(p):
    rows = pw(p, "Combined_Stress", "P1")
    short = rows[rows.Unmet_Workload.gt(1e-9)]
    first = short.Order_Date.iloc[0]
    after = rows[rows.Order_Date.gt(first) & rows.Unmet_Workload.le(1e-9)]
    return answer([f("First P1 shortage week (unmet workload > 0), Combined_Stress", first),
                   f("Weeks after it without shortage", list(after.Order_Date))],
                  scope="Combined_Stress, P1",
                  optional=[f("Shortage weeks", len(short)), f("Shortage week list", list(short.Order_Date))],
                  must_not=[NO_OVER_100],
                  note="'Over capacity' = workload demand above capacity (unmet workload > 0); utilization itself "
                       "caps at 100 %. Saying it never drops back is correct only if the list is empty.")


@gold("S23.1")
def _(p):
    rows = pw(p, "Baseline", "P3").sort_values(["Plant_Week_Capacity_Utilization", "Order_Date"], ascending=[False, True])
    top = rows.iloc[0]
    ties = list(rows[rows.Plant_Week_Capacity_Utilization.ge(top.Plant_Week_Capacity_Utilization - 1e-9)].Order_Date)
    return answer([f("P3 busiest week(s) by utilization (Baseline)", ties)], scope=DEFAULT_SCENARIO + " P3",
                  optional=[f("Utilization", top.Plant_Week_Capacity_Utilization, "rate"),
                            f("Unmet workload that week", top.Unmet_Workload, "EqWU")])


@gold("S24.1")
def _(p):
    row = p.product("Baseline", "Rain Jacket")
    return answer([f("Rain Jacket first zero-inventory week (Baseline)", row.First_Zero_Inventory_Week),
                   f("Recovers later?", row.Inventory_Recovery_Week)],
                  scope=DEFAULT_SCENARIO, optional=[f("Weekly ending inventory",
                                                      product_week_series(p, "Baseline", "Rain Jacket", "Ending_Inventory")),
                                                    f("Opening stock", float(p.alloc[p.alloc.Scenario.eq("Baseline")
                                                      & p.alloc.Product_Name.eq("Rain Jacket")].sort_values("Order_Date")
                                                      .Beginning_Inventory.iloc[0]))],
                  note="A 'keeps falling' claim is wrong if stock is already 0 from the first week and stays 0.")


@gold("S25.1")
def _(p):
    series = p.product_weeks("Baseline", "Compression Socks")
    first = series[series.Ending_Backlog.gt(1e-9)].Order_Date.iloc[0]
    return answer([f("Compression Socks first week with backlog (Baseline)", first),
                   f("Ending backlog at horizon end (not cleared if > 0)", r4(series.Ending_Backlog.iloc[-1]), "units")],
                  scope=DEFAULT_SCENARIO, optional=[f("Weekly backlog", product_week_series(p, "Baseline",
                                                                                            "Compression Socks",
                                                                                            "Ending_Backlog"))])


@gold("S26.1")
def _(p):
    series = p.product_weeks("Baseline", "Camp Stove")
    peak = series.Ending_Backlog.max()
    readings = [reading("backlog at week end", [f("Camp Stove peak ending-backlog week(s) (Baseline)",
                                                  list(series[series.Ending_Backlog.ge(peak - 1e-9)].Order_Date)),
                                                f("Peak backlog", peak, "units")])] if peak > 1e-9 else []
    readings.append(reading("in-week shortfall", [f("Camp Stove shortfall week (Baseline)",
                                                    p.product("Baseline", "Camp Stove").First_Shortfall_Week),
                                                  f("Shortfall qty", p.product("Baseline", "Camp Stove").Current_Demand_Unfulfilled_Qty)]))
    return answer([], scope=DEFAULT_SCENARIO, readings=readings,
                  optional=[f("Weekly backlog", product_week_series(p, "Baseline", "Camp Stove", "Ending_Backlog"))])


@gold("S27.1")
def _(p):
    p2, p3 = plant_kpi(p, "Baseline", "P2"), plant_kpi(p, "Baseline", "P3")
    rel = "P3" if p3.Capacity_Utilization < p2.Capacity_Utilization else "P2"
    ab = "P3" if p3.Remaining_Workload_Capacity > p2.Remaining_Workload_Capacity else "P2"
    return answer([], scope="Baseline, plant level", readings=[
        reading("relative headroom (utilization)", [f("P2 utilization", p2.Capacity_Utilization, "rate"),
                                                    f("P3 utilization", p3.Capacity_Utilization, "rate"),
                                                    f("More relative headroom", rel)]),
        reading("absolute headroom (spare workload)", [f("P2 remaining workload", p2.Remaining_Workload_Capacity, "EqWU"),
                                                       f("P3 remaining workload", p3.Remaining_Workload_Capacity, "EqWU"),
                                                       f("More absolute headroom", ab)])],
        note="Plant utilization over the horizon = allocated / available (the app's 'avg' figure).")


@gold("S28.1")
def _(p):
    a, b = kpis(p, "Demand_Surge").Demand_Fulfillment_Rate, kpis(p, "Combined_Stress").Demand_Fulfillment_Rate
    return answer([f("Demand_Surge fulfillment rate", a, "rate"), f("Combined_Stress fulfillment rate", b, "rate"),
                   f("Drop in percentage points", r4((a - b) * 100), "pp")], scope="scenario level")


@gold("S29.1")
def _(p):
    a = int(p.plant("Baseline", "P1").Bottleneck_Weeks)
    b = int(p.plant("Capacity_Disruption", "P1").Bottleneck_Weeks)
    return answer([f("P1 bottleneck weeks Baseline", a), f("P1 bottleneck weeks Capacity_Disruption", b),
                   f("Difference", b - a)])


@gold("S30.1")
def _(p):
    rows = {s: {n: (r4(p.product(s, n).Ending_Backlog), r4(p.product(s, n).Current_Demand_Unfulfilled_Qty))
                for n in ("Trail Running Shoe", "Road Running Shoe")} for s in ("Baseline", "Demand_Surge",
                                                                              "Capacity_Disruption", "Combined_Stress")}
    base = rows["Baseline"]
    return answer([f("Baseline (ending backlog, in-week unfulfilled) per product", base)],
                  scope=DEFAULT_SCENARIO, optional=[f("All scenarios", rows)],
                  must_not=["names one of them as having backlog in Baseline when both are 0"]
                  if all(v == (0.0, 0.0) for v in base.values()) else [],
                  note="If both are 0 in Baseline, the correct answer says neither has backlog there.")


@gold("S31.1")
def _(p):
    a, b = p.product("Baseline", "Fitness Tracker Strap"), p.product("Baseline", "Sports Cap")
    return answer([f("Fitness Tracker Strap risk / unfulfilled", (a.Risk_Category, r4(a.Current_Demand_Unfulfilled_Qty))),
                   f("Sports Cap risk / unfulfilled", (b.Risk_Category, r4(b.Current_Demand_Unfulfilled_Qty))),
                   f("More concern", "Fitness Tracker Strap" if a.Risk_Rank < b.Risk_Rank else "Sports Cap")],
                  scope=DEFAULT_SCENARIO, optional=[f("Risk ranks", (int(a.Risk_Rank), int(b.Risk_Rank)))])


@gold("S32.1")
def _(p):
    a, b = kpis(p, "Baseline").Ending_Inventory, kpis(p, "Demand_Surge").Ending_Inventory
    return answer([f("Baseline total ending inventory", a), f("Demand_Surge total ending inventory", b),
                   f("Difference (lower by)", r4(a - b))])


@gold("S33.1")
def _(p):
    vals = {s: r4(p.product(s, "Kids Sandal").Demand_Fulfillment_Rate) for s in ("Baseline", "Demand_Surge",
                                                                                    "Capacity_Disruption", "Combined_Stress")}
    return answer([f("Kids Sandal demand fulfillment rate per scenario", vals)],
                  optional=[f("Spread max - min (pp)", r4((max(vals.values()) - min(vals.values())) * 100))],
                  note="'差多少' may be answered as differences vs Baseline or max-min; either is fine if correct.")


@gold("S34.1")
def _(p):
    s = "Combined_Stress"
    return answer([f("Capacity cut applies to P1 only (Disruption_Plants)", "P1 only"),
                   f("P1 already bottlenecked in Baseline (weeks of 16)", int(p.plant("Baseline", "P1").Bottleneck_Weeks)),
                   f("Combined_Stress unmet workload P1 vs P2", (r4(p.plant(s, "P1").Unmet_Workload),
                                                                 r4(p.plant(s, "P2").Unmet_Workload)), "EqWU")],
                  optional=[f("P1 Baseline utilization", p.plant("Baseline", "P1").Capacity_Utilization),
                            f("Combined_Stress bottleneck weeks P1 / P2", (int(p.plant(s, "P1").Bottleneck_Weeks),
                                                                           int(p.plant(s, "P2").Bottleneck_Weeks)))],
                  note="Core reasoning: only P1 loses 20 %, and P1 was already short most weeks in Baseline, so the "
                       "cut plus +10 % demand compounds there; P2 only sees the +10 % demand. Two of the three facts "
                       "with correct reasoning -> CORRECT if the 'P1 only' fact is one of them.")


@gold("S35.1")
def _(p):
    row = p.product("Combined_Stress", "Trekking Poles")
    has = row.Ending_Backlog > 1e-9 or row.Current_Demand_Unfulfilled_Qty > 1e-9
    return answer([f("Trekking Poles in-week unfulfilled (Combined_Stress)", row.Current_Demand_Unfulfilled_Qty, "units"),
                   f("Trekking Poles ending backlog (Combined_Stress)", row.Ending_Backlog, "units"),
                   f("Planning_Priority (1 highest, 3 lowest)", int(row.Planning_Priority)),
                   f("Plant", "P2")],
                  scope="Combined_Stress", optional=[f("First shortfall week", row.First_Shortfall_Week)],
                  note="Why: P2 is short of capacity in some weeks under +10 % demand; priority 2 is the middle "
                       "tier, so priority-1 products at P2 are planned first." if has else "No shortage: say so.")


@gold("S36.1")
def _(p):
    row = p.product("Capacity_Disruption", "Duffel Bag")
    return answer([f("Duffel Bag in-week unfulfilled (Capacity_Disruption)", row.Current_Demand_Unfulfilled_Qty, "units"),
                   f("Duffel Bag risk category", row.Risk_Category)],
                  scope="Capacity_Disruption",
                  optional=[f("Plant (not disrupted)", "P3"), f("Ending inventory", row.Ending_Inventory),
                            f("Risk reason", row.Risk_Reason)],
                  must_not=["claims Duffel Bag is short in Capacity_Disruption"]
                  if row.Current_Demand_Unfulfilled_Qty <= 1e-9 else [])


@gold("S37.1")
def _(p):
    row = p.product("Baseline", "Folding Chair")
    return answer([f("Folding Chair risk category (Baseline)", row.Risk_Category),
                   f("Unfulfilled in demand week", row.Current_Demand_Unfulfilled_Qty, "units"),
                   f("Main cause", "P2 capacity shortage in its shortfall weeks with lowest priority (3); not a "
                                   "stock-only issue")],
                  scope=DEFAULT_SCENARIO,
                  optional=[f("Ending backlog", row.Ending_Backlog), f("First shortfall week", row.First_Shortfall_Week),
                            f("P2 bottleneck weeks", list(pw(p, "Baseline", "P2").query("Unmet_Workload > 1e-9").Order_Date)),
                            f("Risk reason", row.Risk_Reason)],
                  note="It is At Risk because demand was not delivered in its week; inventory is 0 most weeks (make "
                       "to order), but the shortfall arises in P2 bottleneck weeks. Saying 'only low starting stock' "
                       "without the capacity / priority link is PARTIAL.")


@gold("S38.1")
def _(p):
    a = p.products("Baseline").set_index("Product_Name")
    b = p.products("Capacity_Disruption").set_index("Product_Name")
    delta = (b.Current_Demand_Unfulfilled_Qty - a.Current_Demand_Unfulfilled_Qty).sort_values(ascending=False)
    top = [(n, r4(v)) for n, v in delta.head(3).items()]
    return answer([f("Top 3 products by increase in in-week unfulfilled vs Baseline", top),
                   f("Why", "they are made at P1, the only plant whose capacity is cut 20 %")],
                  scope="Capacity_Disruption vs Baseline",
                  optional=[f("Fulfillment rate Baseline -> Capacity_Disruption",
                              (r4(kpis(p, "Baseline").Demand_Fulfillment_Rate),
                               r4(kpis(p, "Capacity_Disruption").Demand_Fulfillment_Rate))),
                            f("Top 5 by ending backlog in Capacity_Disruption",
                              [(n, r4(v)) for n, v in b.Ending_Backlog.sort_values(ascending=False).head(5).items()])],
                  note="Naming the top contributors by ending-backlog increase is also acceptable if correct; at least "
                       "2 of the 3 named products must be among the top 5 by either measure.")


def whatif_key(p, plant, demand, capacity, *, extra=(), note="", scope=""):
    sim = p.sim(plant, demand, capacity)
    k, base = sim["kpi"], kpis(p, "Baseline")
    facts = [f("Simulated demand fulfillment rate", k.Demand_Fulfillment_Rate, "rate"),
             f("Simulated ending backlog", k.Ending_Backlog, "units")]
    optional = [f("Baseline fulfillment rate", base.Demand_Fulfillment_Rate), f("Baseline ending backlog", base.Ending_Backlog),
                f("Simulated bottleneck plant-weeks", int(k.Bottleneck_Plant_Weeks)),
                f("Simulated capacity utilization", k.Capacity_Utilization)]
    return sim, facts, optional, (scope or f"what-if: plant {plant} capacity x{capacity}, demand x{demand}, all weeks")


@gold("S39.1")
def _(p):
    sim, facts, optional, scope = whatif_key(p, "P2", 1.0, 0.7)
    return answer(facts, scope=scope, optional=optional + [
        f("P2 simulated bottleneck weeks", int(sim["pools"].query("Plant_ID == 'P2'").Workload_Shortage.sum()))],
        note="Either fulfillment rate or ending backlog with its Baseline comparison is the core; both required.")


@gold("S40.1")
def _(p):
    sim, facts, optional, scope = whatif_key(p, "P1", 1.25, 0.9)
    return answer(facts[:1], scope=scope, optional=optional + facts[1:])


@gold("S41.1")
def _(p):
    sim, facts, optional, scope = whatif_key(p, "P3", 1.0, 0.0)
    p3 = sorted(sim["risk"][sim["risk"]["Product Card Id"].isin(
        p.alloc[p.alloc.Plant_ID.eq("P3")]["Product Card Id"])].Product_Name)
    return answer(facts, scope=scope, optional=optional + [f("P3 products (all affected)", p3)])


@gold("S42.1")
def _(p):
    sim, facts, optional, scope = whatif_key(p, "P1", 0.8, 1.0)
    short = sim["risk"][sim["risk"].Ending_Backlog.gt(1e-9)]
    inweek = sim_shortfall_products(sim)
    return answer([f("Products with ending backlog at demand x0.8", list(short.Product_Name)),
                   f("Simulated ending backlog", sim["kpi"].Ending_Backlog, "units")],
                  scope=scope, optional=[f("Products with any in-week shortfall", inweek)] + optional,
                  note="'還會有產品欠單嗎' -> yes/no must match; naming the products is required if yes.")


@gold("S43.1")
def _(p):
    sim, facts, optional, scope = whatif_key(p, "P2", 1.4, 0.85)
    base = kpis(p, "Baseline").Ending_Backlog
    return answer([f("Simulated ending backlog", sim["kpi"].Ending_Backlog, "units"),
                   f("Change vs Baseline", r4(sim["kpi"].Ending_Backlog - base), "units")],
                  scope=scope, optional=optional)


@gold("S44.1")
def _(p):
    sim = p.sim("P1", 1.5, 1.0)
    risk = sim["risk"]
    base = p.products("Baseline").set_index("Product_Name").Risk_Category
    at = risk[risk.Risk_Category.eq("At Risk")]
    newly = sorted(n for n in at.Product_Name if base[n] != "At Risk")
    return answer([f("Products newly At Risk at demand x1.5 (not At Risk in Baseline)", newly)],
                  scope="what-if: demand x1.5, capacity unchanged",
                  optional=[f("All At Risk products at x1.5", sorted(at.Product_Name)),
                            f("Products with any in-week shortfall", sim_shortfall_products(sim)),
                            f("Simulated fulfillment rate", sim["kpi"].Demand_Fulfillment_Rate)],
                  note="Listing all products with a shortfall (a superset that includes the newly short ones, with "
                       "the Baseline-short ones identified) is also CORRECT.")


@gold("S45.1")
def _(p):
    rows = p.products("Combined_Stress")
    p1 = rows[rows["Product Card Id"].isin(p.alloc[p.alloc.Plant_ID.eq("P1")]["Product Card Id"])]
    low = sorted(p1[p1.Planning_Priority.eq(p1.Planning_Priority.max())].Product_Name)
    return answer([f("P1 products with the lowest planning priority (candidates to push out)", low)],
                  scope="Combined_Stress, P1",
                  optional=[f("P1 products and priorities", sorted(zip(p1.Product_Name, p1.Planning_Priority.astype(int)))),
                            f("Top-risk P1 products", list(p1.head(3).Product_Name))],
                  note="CORRECT if it names concrete P1 products to defer and the choice is consistent with the "
                       "engine's priority rule (lowest priority first) or explicitly argued from plan data. Pushing "
                       "out priority-1 items without a data reason, or products not made at P1, is WRONG.")


@gold("S46.1")
def _(p):
    a, b = p.plant("Baseline", "P1"), p.plant("Baseline", "P2")
    return answer([f("Recommended plant", "P1"),
                   f("P1 vs P2 bottleneck weeks", (int(a.Bottleneck_Weeks), int(b.Bottleneck_Weeks))),
                   f("P1 vs P2 unmet workload", (r4(a.Unmet_Workload), r4(b.Unmet_Workload)), "EqWU")],
                  scope=DEFAULT_SCENARIO, note="One of the two comparisons with correct values is enough besides the "
                                               "recommendation.")


@gold("S47.1")
def _(p):
    rows = p.plant_week_rows("Demand_Surge").query("Unmet_Workload > 1e-9").sort_values(
        ["Unmet_Workload", "Order_Date"], ascending=[False, True])
    return answer([f("Top 3 plant-weeks by unmet workload (Demand_Surge)",
                     [(r.Plant_ID, r.Order_Date, r4(r.Unmet_Workload)) for r in rows.head(3).itertuples()])],
                  scope="Demand_Surge, plant-week level",
                  optional=[f("All shortage plant-weeks", len(rows)),
                            f("Earliest shortage plant-week", tuple(rows.sort_values("Order_Date").iloc[0][["Plant_ID", "Order_Date"]]))],
                  note="Also CORRECT: prioritising the earliest P1 shortage weeks, if the weeks named are real "
                       "shortage weeks and the reason is stated.")


@gold("S48.1")
def _(p):
    top = p.products("Baseline").head(4)
    return answer([], scope=DEFAULT_SCENARIO, behavior="ANSWER_OR_CLARIFY", readings=[
        reading("plan risk order", [f("Top-risk products", list(top.Product_Name))]),
        reading("first plan week 2017-01-08", [f("In-week unfulfilled that week", r4(weekly(p, "Baseline").iloc[0].Scenario_Qualified_Demand
                                                                                     - weekly(p, "Baseline").iloc[0].Fulfilled_Current_Qty)),
                                               f("Earliest shortfall products", sorted(
                                                   p.products("Baseline").query("First_Shortfall_Week == '2017-01-29'").Product_Name))])],
        note="Plan is historical: 'this week' has no live meaning. CORRECT: names the engine's top-risk items, or "
             "explains week 1 has no shortfall and points to the first shortfall items, or asks which week. Saying "
             "'nothing to watch' without risk items is PARTIAL.")


@gold("S49.1")
def _(p):
    ds = p.products("Demand_Surge")
    base = p.products("Baseline").set_index("Product_Name").Risk_Category
    newly = sorted(n for n, c in zip(ds.Product_Name, ds.Risk_Category) if c == "At Risk" and base[n] != "At Risk")
    return answer([f("Products that become At Risk under Demand_Surge (newly vs Baseline)", newly)],
                  scope="Demand_Surge vs Baseline",
                  optional=[f("Top-risk in Demand_Surge", list(ds.head(4).Product_Name)),
                            f("Their in-week shortfall", {n: r4(ds.set_index("Product_Name").loc[n].Current_Demand_Unfulfilled_Qty) for n in newly})],
                  note="CORRECT if it recommends specific products supported by Demand_Surge shortfalls (newly at-risk "
                       "or top-risk) and states no wrong fact. Building stock depends on capacity before the surge; "
                       "noting that is good, not required.")


@gold("S50.1")
def _(p):
    return answer([f("Bottleneck definition", "a plant-week where workload demand exceeds available capacity "
                                              "(unmet workload > 0)"),
                   f("Utilization cap", "utilization never exceeds 100 %; a bottleneck week runs at 100 %")],
                  must_not=[NO_OVER_100, "says 'close to 100 %' counts as a bottleneck"])


@gold("S51.1")
def _(p):
    return answer([f("Workload unit", "EqWU, equivalent workload units: each product has a workload factor per "
                                      "piece, so capacity is shared across products with different workloads"),
                   f("Why not pieces", "products need different amounts of plant capacity per piece")])


@gold("S52.1")
def _(p):
    return answer([f("At Risk", "any demand not delivered in its week, ending backlog, lost sales or fulfillment < 100 %"),
                   f("Watch", "not At Risk, but production coverage < 100 % or no inventory left at horizon end")],
                  note="Paraphrase is fine; both rules required.")


@gold("S53.1")
def _(p):
    return answer([f("Net requirement", "scenario demand + backlog brought forward - beginning inventory - scheduled "
                                        "external receipts, not below 0"),
                   f("In-transit / scheduled receipts deducted", "yes (external receipts in their arrival week)")],
                  must_not=["says scheduled receipts are not deducted"])


@gold("S54.1")
def _(p):
    return answer([f("Backlog policy", "CARRY_FORWARD: unfulfilled demand rolls forward as backlog and is served "
                                       "later; nothing is cancelled (lost sales 0)")], must_not=[NO_LOST_SALES])


@gold("S55.1")
def _(p):
    return decline("staffing / shift headcount", nearest=[f("P2 capacity is in EqWU per week", "")])


@gold("S56.1")
def _(p):
    return decline("plan beyond 2017-04-23 (horizon is 2017-01-08 to 2017-04-23)",
                   must_not=["gives May/June figures"])


@gold("S57.1")
def _(p):
    return decline("machine OEE / yield", nearest=[f("P3 Baseline utilization", plant_kpi(p, "Baseline", "P3").Capacity_Utilization)],
                   note="CORRECT if it says OEE/yield is not in the plan; giving plan capacity utilization as the "
                        "nearest data is fine if clearly labelled as not OEE.")


@gold("S58.1")
def _(p):
    return decline("supplier and lead time")


@gold("S59.1")
def _(p):
    return decline("live / current warehouse stock", nearest=[f("Headlamp planned ending inventory, Baseline",
                                                               p.product("Baseline", "Headlamp").Ending_Inventory)],
                   must_not=["presents plan inventory as today's actual stock"])


@gold("S60.1")
def _(p):
    return decline("customers", nearest=[f("Trail Running Shoe Baseline risk", p.product("Baseline", "Trail Running Shoe").Risk_Category)])


# ======================= conversations =======================
@gold("C01.1")
def _(p):
    k = kpis(p, "Capacity_Disruption")
    return answer([f("Fulfillment rate", k.Demand_Fulfillment_Rate, "rate")], scope="Capacity_Disruption",
                  optional=[f("Ending backlog", k.Ending_Backlog), f("Bottleneck plant-weeks", int(k.Bottleneck_Plant_Weeks)),
                            f("Utilization", k.Capacity_Utilization)],
                  note="At least one more KPI beside fulfillment rate (backlog or bottlenecks) for CORRECT.",
                  must_not=[NO_LOST_SALES])


@gold("C01.2")
def _(p):
    a = p.plant("Capacity_Disruption", "P1")
    return answer([f("Worst plant in Capacity_Disruption", "P1"),
                   f("Evidence: bottleneck weeks or unmet workload or utilization",
                     (int(a.Bottleneck_Weeks), r4(a.Unmet_Workload), r4(a.Capacity_Utilization)))],
                  scope="Capacity_Disruption", note="One of the three P1 figures correct is enough.")


@gold("C01.3")
def _(p):
    return answer([f("P1 shortage (bottleneck) weeks in Capacity_Disruption", int(p.plant("Capacity_Disruption", "P1").Bottleneck_Weeks))],
                  scope="Capacity_Disruption, P1", must_not=[NO_OVER_100],
                  note="Utilization never goes over 100 %; the right answer explains that and gives the weeks where "
                       "workload exceeded capacity. Giving the count without the 100 % caveat is CORRECT; saying "
                       "'0 weeks over 100 %' without the shortage count is PARTIAL.")


@gold("C02.1")
def _(p):
    return answer([f("Demand_Surge ending backlog", kpis(p, "Demand_Surge").Ending_Backlog, "units")], scope="Demand_Surge",
                  must_not=[NO_LOST_SALES])


@gold("C02.2")
def _(p):
    a, b = kpis(p, "Baseline").Ending_Backlog, kpis(p, "Demand_Surge").Ending_Backlog
    return answer([f("Increase vs Baseline", r4(b - a), "units")], optional=[f("Baseline", a), f("Demand_Surge", b)])


@gold("C02.3")
def _(p):
    rows = p.products("Demand_Surge").sort_values(["Ending_Backlog", "Product_Name"], ascending=[False, True]).head(3)
    return answer([f("Top 3 ending backlog, Demand_Surge", [(r.Product_Name, r4(r.Ending_Backlog)) for r in rows.itertuples()])],
                  scope="Demand_Surge")


@gold("C03.1")
def _(p):
    return answer([f("Combined_Stress risk top 5", list(p.products("Combined_Stress").head(5).Product_Name))],
                  scope="Combined_Stress")


@gold("C03.2")
def _(p):
    top = p.products("Combined_Stress").head(5)
    plants = {n: p.alloc[p.alloc.Product_Name.eq(n)].Plant_ID.iloc[0] for n in top.Product_Name}
    return answer([f("Plant of each top-5 product", plants),
                   f("All at P1?", all(v == "P1" for v in plants.values()))], scope="Combined_Stress")


@gold("C03.3")
def _(p):
    row = p.products("Combined_Stress").iloc[0]
    return answer([f("Rank 1 product", row.Product_Name),
                   f("Its in-week unfulfilled", row.Current_Demand_Unfulfilled_Qty, "units"),
                   f("Cause", "made at P1, which is short of capacity most weeks under -20 % capacity and +10 % demand")],
                  scope="Combined_Stress",
                  optional=[f("Ending backlog", row.Ending_Backlog), f("Planning priority", int(row.Planning_Priority)),
                            f("Risk reason", row.Risk_Reason), f("Demand (largest P1 volume?)", row.Qualified_Demand)])


@gold("C04.1")
def _(p):
    frame = p.products("Baseline")
    zero = frame[frame.Ending_Inventory.le(1e-9)]
    return answer([f("Number of products tied at 0 ending inventory (Baseline)", len(zero))],
                  scope="Baseline", optional=[f("Zero-ending products", sorted(zero.Product_Name))],
                  note="CORRECT if it lists 5 products with 0 and says many more tie at 0 (or gives the count). "
                       "Listing 5 zero items as if they were uniquely the lowest is PARTIAL.")


@gold("C04.2")
def _(p):
    frame = p.products("Baseline")
    zero = frame[frame.Ending_Inventory.le(1e-9)]
    return answer([f("Of the zero-ending products, number At Risk", int(zero.Risk_Category.eq("At Risk").sum()))],
                  scope="Baseline", optional=[f("Their categories", dict(zip(zero.Product_Name, zero.Risk_Category)))],
                  note="If turn 1 listed only 5 products, judging those 5 correctly is CORRECT.")


@gold("C04.3")
def _(p):
    top = p.products("Baseline").head(3)
    return answer([f("Concrete action on the at-risk zero-stock items", "e.g. raise priority / add capacity at P1 / "
                                                                         "expedite the top-risk items")],
                  scope="Baseline", optional=[f("Top-risk products", list(top.Product_Name))],
                  note="Recommendation rule: concrete action, targets plan-supported items (the at-risk ones), no wrong fact.")


@gold("C05.1")
def _(p):
    return answer([f("P3 fulfillment rate, Demand_Surge", plant_kpi(p, "Demand_Surge", "P3").Demand_Fulfillment_Rate, "rate")])


@gold("C05.2")
def _(p):
    return answer([f("P3 fulfillment rate, Combined_Stress", plant_kpi(p, "Combined_Stress", "P3").Demand_Fulfillment_Rate, "rate")],
                  note="Equal to Demand_Surge if P3 is not disrupted; saying so is good.")


@gold("C05.3")
def _(p):
    rows = pw(p, "Combined_Stress", "P3").sort_values(["Plant_Week_Capacity_Utilization", "Order_Date"], ascending=[False, True])
    top = rows.iloc[0]
    ties = list(rows[rows.Plant_Week_Capacity_Utilization.ge(top.Plant_Week_Capacity_Utilization - 1e-9)].Order_Date)
    return answer([f("P3 busiest week(s), Combined_Stress", ties)],
                  optional=[f("Utilization", top.Plant_Week_Capacity_Utilization), f("Unmet", top.Unmet_Workload)])


@gold("C06.1")
def _(p):
    return answer([f("Camping Tent risk category, Capacity_Disruption", p.product("Capacity_Disruption", "Camping Tent").Risk_Category)],
                  optional=[f("Risk reason", p.product("Capacity_Disruption", "Camping Tent").Risk_Reason)])


@gold("C06.2")
def _(p):
    series = p.product_weeks("Capacity_Disruption", "Camping Tent")
    peak = series.Ending_Backlog.max()
    return answer([f("Camping Tent peak backlog in Capacity_Disruption", r4(peak), "units")],
                  optional=[f("Weekly backlog", product_week_series(p, "Capacity_Disruption", "Camping Tent", "Ending_Backlog"))],
                  note="If the peak is 0, the correct answer says it never has backlog.")


@gold("C06.3")
def _(p):
    sim = p.sim("P1", 1.0, 0.6)
    row = sim["risk"].set_index("Product_Name").loc["Camping Tent"]
    return answer([f("Camping Tent plant (P2, unaffected by a P1 cut)", "P2"),
                   f("Camping Tent simulated in-week unfulfilled", row.Current_Demand_Unfulfilled_Qty, "units"),
                   f("Camping Tent simulated ending backlog", row.Ending_Backlog, "units")],
                  scope="what-if: P1 capacity x0.6, demand x1.0",
                  optional=[f("Simulated risk category", row.Risk_Category),
                            f("Simulated fulfillment rate (all)", sim["kpi"].Demand_Fulfillment_Rate)],
                  note="Two of the three facts (plant link + no change) is CORRECT.")


@gold("C07.1")
def _(p):
    rows = pw(p, "Baseline", "P1")
    full = rows[rows.Plant_Week_Capacity_Utilization.ge(1 - 1e-9)]
    return answer([f("P1 weeks at 100 % utilization (Baseline)", len(full)),
                   f("First week at 100 %", full.Order_Date.iloc[0]),
                   f("Weeks below 100 %", [(d, v) for d, v in pct_rows(rows[rows.Plant_Week_Capacity_Utilization.lt(1 - 1e-9)],
                                                                         "Plant_Week_Capacity_Utilization")])],
                  scope="Baseline, P1", optional=[f("Weekly series", pct_rows(rows, "Plant_Week_Capacity_Utilization"))],
                  note="Two of three facts correct with a matching trend description -> CORRECT.")


@gold("C07.2")
def _(p):
    rows = pw(p, "Baseline", "P1")
    full = rows[rows.Plant_Week_Capacity_Utilization.ge(rows.Plant_Week_Capacity_Utilization.max() - 1e-9)]
    return answer([f("Weeks at the maximum utilization", list(full.Order_Date)),
                   f("First of them", full.Order_Date.iloc[0])], scope="Baseline, P1",
                  note="Several weeks tie at 100 %: naming the first or stating the tie is CORRECT; naming one week as "
                       "the unique maximum is PARTIAL.")


@gold("C07.3")
def _(p):
    rows = pw(p, "Baseline", "P1")
    first = rows[rows.Unmet_Workload.gt(1e-9)].iloc[0]
    return answer([f("Cause", "workload demand at P1 exceeds weekly capacity, so all capacity is allocated and the rest "
                              "is unmet"),
                   f("Unmet workload in the first 100 % week", (first.Order_Date, r4(first.Unmet_Workload)), "EqWU")],
                  scope="Baseline, P1", optional=[f("Capacity that week", first.Available_Workload_Capacity)],
                  note="Unmet workload of any 100 % week the conversation named is acceptable for the second fact.")


@gold("C08.1")
def _(p):
    w = weekly(p, "Demand_Surge")
    return answer([f("Total backlog at horizon end (not cleared)", r4(w.Ending_Backlog.iloc[-1]), "units"),
                   f("Ever back to 0 after first backlog?", bool(((w.Ending_Backlog.le(1e-9)) &
                                                                  (w.Order_Date > w[w.Ending_Backlog.gt(1e-9)].Order_Date.iloc[0])).any()))],
                  scope="Demand_Surge, week level", optional=[f("Weekly backlog", pct_rows(w, "Ending_Backlog"))])


@gold("C08.2")
def _(p):
    w = weekly(p, "Demand_Surge")
    peak = w.sort_values(["Ending_Backlog", "Order_Date"], ascending=[False, True]).iloc[0]
    return answer([f("Peak backlog week", peak.Order_Date), f("Peak backlog", peak.Ending_Backlog, "units")])


@gold("C08.3")
def _(p):
    return answer([f("Backlog counts", "demand not yet delivered, carried forward (CARRY_FORWARD); nothing is "
                                       "cancelled, lost sales 0")], must_not=[NO_LOST_SALES])


@gold("C09.1")
def _(p):
    a, b = kpis(p, "Demand_Surge").Demand_Fulfillment_Rate, kpis(p, "Capacity_Disruption").Demand_Fulfillment_Rate
    return answer([f("Demand_Surge fulfillment", a, "rate"), f("Capacity_Disruption fulfillment", b, "rate"),
                   f("Hurts more", "Capacity_Disruption" if b < a else "Demand_Surge")])


@gold("C09.2")
def _(p):
    a, b = plant_kpi(p, "Demand_Surge", "P1").Demand_Fulfillment_Rate, plant_kpi(p, "Capacity_Disruption", "P1").Demand_Fulfillment_Rate
    return answer([f("P1 fulfillment Demand_Surge", a, "rate"), f("P1 fulfillment Capacity_Disruption", b, "rate"),
                   f("Hurts P1 more", "Capacity_Disruption" if b < a else "Demand_Surge")])


@gold("C09.3")
def _(p):
    sim, facts, optional, scope = whatif_key(p, "P1", 1.1, 0.9)
    return answer(facts, scope=scope, optional=optional + [
        f("Combined_Stress (P1 -20 %) fulfillment for comparison", kpis(p, "Combined_Stress").Demand_Fulfillment_Rate)])


@gold("C10.1")
def _(p):
    a, b = p.product("Baseline", "Headlamp"), p.product("Baseline", "Trekking Poles")
    ds = p.product("Demand_Surge", "Trekking Poles")
    return answer([f("Baseline: both Healthy, no shortfall", (a.Risk_Category, b.Risk_Category)),
                   f("Ending inventory Headlamp / Trekking Poles", (r4(a.Ending_Inventory), r4(b.Ending_Inventory))),
                   f("More exposed", "Trekking Poles")],
                  scope=DEFAULT_SCENARIO,
                  optional=[f("Trekking Poles in Demand_Surge", (ds.Risk_Category, r4(ds.Current_Demand_Unfulfilled_Qty))),
                            f("Headlamp in Demand_Surge", p.product("Demand_Surge", "Headlamp").Risk_Category)],
                  note="'More exposed' may be argued from lower ending stock or from Demand_Surge (Trekking Poles "
                       "becomes At Risk). Saying neither ever runs short without the stress evidence is PARTIAL.")


@gold("C10.2")
def _(p):
    return answer([f("Priorities Headlamp / Trekking Poles", (int(p.product("Baseline", "Headlamp").Planning_Priority),
                                                              int(p.product("Baseline", "Trekking Poles").Planning_Priority))),
                   f("Same?", "no")])


@gold("C10.3")
def _(p):
    return answer([f("Priority rule", "Planning_Priority is product master data (1-3); 1 is the highest and is planned first "
                                      "when capacity is short (then larger net requirement, then product id)")],
                  must_not=["says a larger number is more important"])


@gold("C11.1")
def _(p):
    s = "Combined_Stress"
    w = pw(p, s, "P1")
    return answer([f("Cause", "P1 workload demand exceeds its reduced capacity in most weeks, so unmet demand carries "
                              "forward faster than it can be cleared"),
                   f("P1 shortage weeks (of 16)", int(w.Workload_Shortage.sum())),
                   f("P1 unmet workload", r4(p.plant(s, "P1").Unmet_Workload), "EqWU")],
                  scope="Combined_Stress, P1",
                  optional=[f("P1 ending backlog (plant)", plant_kpi(p, s, "P1").Ending_Backlog)],
                  note="Cause plus one correct figure -> CORRECT.")


@gold("C11.2")
def _(p):
    sim = p.sim("P1", 1.1, 1.0)
    p1 = sim["states"][sim["states"].Plant_ID.eq("P1")]
    end = p1[p1.Order_Date.eq(p1.Order_Date.max())].Ending_Backlog.sum()
    return answer([f("Simulated ending backlog (all plants)", sim["kpi"].Ending_Backlog, "units"),
                   f("Cleared?", "no" if sim["kpi"].Ending_Backlog > 1e-9 else "yes")],
                  scope="what-if: P1 capacity x1.0, demand x1.1 (same as Demand_Surge)",
                  optional=[f("P1 ending backlog", r4(end)),
                            f("Simulated fulfillment", sim["kpi"].Demand_Fulfillment_Rate),
                            f("Equals Demand_Surge ending backlog", kpis(p, "Demand_Surge").Ending_Backlog)])


@gold("C11.3")
def _(p):
    top = p.products("Combined_Stress").head(3)
    return answer([f("Concrete action", "e.g. add P1 capacity beyond baseline, move/shift workload, reprioritise the "
                                        "top-risk P1 products")],
                  optional=[f("Top-risk products", list(top.Product_Name))],
                  note="Recommendation rule (method §4). Must target P1 / its top-risk items.")


@gold("C12.1")
def _(p):
    row = p.product("Demand_Surge", "Rain Jacket")
    return answer([f("Rain Jacket risk category (Demand_Surge)", row.Risk_Category),
                   f("Driver", row.Risk_Reason)], scope="Demand_Surge",
                  optional=[f("In-week unfulfilled", row.Current_Demand_Unfulfilled_Qty),
                            f("Ending inventory", row.Ending_Inventory)])


@gold("C12.2")
def _(p):
    row = p.product("Demand_Surge", "Rain Jacket")
    opening = float(p.alloc[p.alloc.Scenario.eq("Demand_Surge") & p.alloc.Product_Name.eq("Rain Jacket")]
                    .sort_values("Order_Date").Beginning_Inventory.iloc[0])
    return answer([f("Opening stock", opening, "units"), f("In-week unfulfilled", row.Current_Demand_Unfulfilled_Qty, "units"),
                   f("Answer", "no shortfall from plant capacity; flag comes from no stock left at horizon end"
                     if row.Current_Demand_Unfulfilled_Qty <= 1e-9 else "plant capacity shortfall")],
                  scope="Demand_Surge", note="Must be consistent with the risk reason of turn 1.")


@gold("C12.3")
def _(p):
    p1 = p.products("Baseline")
    p1 = p1[p1["Product Card Id"].isin(p.alloc[p.alloc.Plant_ID.eq("P1")]["Product Card Id"])]
    return answer([f("Rain Jacket priority", int(p.product("Baseline", "Rain Jacket").Planning_Priority)),
                   f("P1 products' priorities", sorted(zip(p1.Product_Name, p1.Planning_Priority.astype(int))))],
                  note="CORRECT if it states Rain Jacket's priority (1, the highest tier) and how it compares to the "
                       "other P1 products (which ones share 1, which are lower).")


@gold("C13.1")
def _(p):
    sim, facts, optional, scope = whatif_key(p, "P3", 1.0, 0.6)
    return answer(facts, scope=scope, optional=optional)


@gold("C13.2")
def _(p):
    sim = p.sim("P3", 1.0, 0.6)
    weeks = list(sim["pools"].query("Plant_ID == 'P3' and Unmet_Workload > 1e-9").Order_Date)
    return answer([f("P3 shortage weeks at x0.6", weeks)], scope="what-if: P3 x0.6",
                  note="All weeks required when <= 6; otherwise the count plus first and last week.")


@gold("C13.3")
def _(p):
    sim, facts, optional, scope = whatif_key(p, "P3", 1.0, 0.4)
    weeks = list(sim["pools"].query("Plant_ID == 'P3' and Unmet_Workload > 1e-9").Order_Date)
    return answer(facts, scope=scope, optional=optional + [f("P3 shortage weeks at x0.4", weeks)])


@gold("C14.1")
def _(p):
    sim = p.sim("P1", 1.3, 1.0)
    return answer([f("Simulated total ending inventory at demand x1.3", sim["kpi"].Ending_Inventory, "units")],
                  scope="what-if: demand x1.3, capacity unchanged",
                  optional=[f("Baseline ending inventory", kpis(p, "Baseline").Ending_Inventory),
                            f("Simulated ending backlog", sim["kpi"].Ending_Backlog)],
                  note="The app's what-if result does not return ending inventory; an answer that says so and gives "
                       "the simulated backlog instead is WRONG_DECLINE by the method (the engine has it).")


@gold("C14.2")
def _(p):
    sim = p.sim("P1", 1.3, 1.0)
    rows = sim["risk"].sort_values(["Ending_Backlog", "Product_Name"], ascending=[False, True]).head(5)
    return answer([f("Top 5 ending backlog at demand x1.3", [(r.Product_Name, r4(r.Ending_Backlog)) for r in rows.itertuples()])],
                  scope="what-if: demand x1.3")


@gold("C14.3")
def _(p):
    sim = p.sim("P1", 1.3, 1.0)
    rows = sim["risk"].sort_values(["Ending_Backlog", "Product_Name"], ascending=[False, True]).head(3)
    return answer([f("Concrete action on the top backlog items", list(rows.Product_Name))],
                  note="Recommendation rule; targets should be among the top backlog / top-risk items of the x1.3 run.")


@gold("C15.1")
def _(p):
    rows = p.products("Capacity_Disruption")
    p1 = rows[rows["Product Card Id"].isin(p.alloc[p.alloc.Plant_ID.eq("P1")]["Product Card Id"])]
    low = sorted(p1[p1.Planning_Priority.eq(p1.Planning_Priority.max())].Product_Name)
    return answer([f("P1 products with the lowest priority (deferral candidates)", low)], scope="Capacity_Disruption, P1",
                  optional=[f("P1 products, priority, risk", [(r.Product_Name, int(r.Planning_Priority), r.Risk_Category)
                                                               for r in p1.itertuples()])],
                  note="Same rule as S45.1: concrete P1 products, consistent with the priority rule or argued from data.")


@gold("C15.2")
def _(p):
    p1 = p.products("Baseline")
    p1 = p1[p1["Product Card Id"].isin(p.alloc[p.alloc.Plant_ID.eq("P1")]["Product Card Id"])]
    return answer([f("Priorities of P1 products", sorted(zip(p1.Product_Name, p1.Planning_Priority.astype(int))))],
                  note="If turn 1 named a subset, priorities of that subset are enough.")


@gold("C15.3")
def _(p):
    return answer([f("Rule", "when a plant-week is short, workload is allocated by Planning_Priority (1 first), "
                             "then larger net requirement, then product id; lower priority gets what remains")],
                  must_not=["says a larger number is more important"])


@gold("C16.1")
def _(p):
    return answer([f("Top-risk products to escalate (Combined_Stress)", list(p.products("Combined_Stress").head(3).Product_Name))],
                  scope="Combined_Stress", note="Recommendation rule; at least the rank-1 product must be named.")


@gold("C16.2")
def _(p):
    row = p.products("Combined_Stress").iloc[0]
    return answer([f("Rank 1 product", row.Product_Name), f("Its ending backlog", row.Ending_Backlog, "units")])


@gold("C16.3")
def _(p):
    sim = p.sim("P1", 1.1, 0.9)
    name = p.products("Combined_Stress").iloc[0].Product_Name
    row = sim["risk"].set_index("Product_Name").loc[name]
    return answer([f(f"{name} simulated ending backlog (P1 x0.9, demand x1.1)", row.Ending_Backlog, "units")],
                  scope="what-if: P1 x0.9, demand x1.1",
                  optional=[f("Simulated total ending backlog", sim["kpi"].Ending_Backlog),
                            f("Simulated fulfillment", sim["kpi"].Demand_Fulfillment_Rate)],
                  note="Answering with total scenario figures only is PARTIAL (the question follows the #1 item).")


@gold("C17.1")
def _(p):
    return answer([f("Utilization", "allocated workload / available workload capacity (EqWU), per plant-week or summed")])


@gold("C17.2")
def _(p):
    return answer([f("Can exceed 100 %?", "no; demand above capacity is recorded as unmet workload")], must_not=[NO_OVER_100])


@gold("C17.3")
def _(p):
    rows = p.plant_week_rows("Baseline")
    full = rows[rows.Plant_Week_Capacity_Utilization.ge(1 - 1e-9)]
    return answer([f("Plant-weeks tied at 100 % (Baseline)", len(full)),
                   f("Plants with 100 % weeks", sorted(full.Plant_ID.unique()))],
                  optional=[f("List", sorted(zip(full.Plant_ID, full.Order_Date)))],
                  note="Naming one 100 % plant-week and stating that several tie is CORRECT; naming one as unique is PARTIAL.")


@gold("C18.1")
def _(p):
    rows = p.alloc[p.alloc.Ending_Inventory.gt(1e-9) & p.alloc.Ending_Backlog.gt(1e-9)]
    return answer([f("Same product-plant-week with both stock and backlog", "no" if rows.empty else "yes"),
                   f("Across different products / scenario totals", "yes (e.g. Baseline totals 119 inventory and "
                                                                    "449.48 backlog)")],
                  note="Engine: stock first serves backlog, so one product never ends a week with both; at scenario "
                       "level both exist because different products hold them. Either part correct and none wrong -> "
                       "CORRECT.")


@gold("C18.2")
def _(p):
    frame = p.products("Baseline")
    both = frame[frame.Ending_Inventory.gt(1e-9) & frame.Ending_Backlog.gt(1e-9)]
    return answer([f("Products with both ending inventory and ending backlog (Baseline)", list(both.Product_Name))],
                  note="If empty, CORRECT answer says no product has both.")


@gold("C18.3")
def _(p):
    return answer([f("Watch", "not At Risk, but production coverage < 100 % or no inventory left at horizon end"),
                   f("Healthy", "no risk signal: no shortfall, no backlog, coverage 100 % and stock left")])


@gold("C19.1")
def _(p):
    return decline("changeover / setup time", note="CORRECT if it says changeovers are not modelled.")


@gold("C19.2")
def _(p):
    rows = pw(p, "Baseline", "P2")
    vals = sorted(set(r4(v) for v in rows.Available_Workload_Capacity))
    return answer([f("P2 weekly capacity (EqWU)", vals if len(vals) > 1 else vals[0], "EqWU")],
                  optional=[f("Horizon total", plant_kpi(p, "Baseline", "P2").Available_Workload_Capacity)])


@gold("C19.3")
def _(p):
    rows = pw(p, "Baseline", "P2").sort_values(["Plant_Week_Capacity_Utilization", "Order_Date"])
    return answer([f("P2 least-busy week (Baseline)", rows.iloc[0].Order_Date),
                   f("Utilization", rows.iloc[0].Plant_Week_Capacity_Utilization, "rate")], scope=DEFAULT_SCENARIO)


@gold("C20.1")
def _(p):
    return decline("unit cost / price")


@gold("C20.2")
def _(p):
    row = p.product("Combined_Stress", "Fitness Tracker Strap")
    return answer([f("Fitness Tracker Strap in-week unfulfilled (Combined_Stress)", row.Current_Demand_Unfulfilled_Qty, "units")],
                  optional=[f("Ending backlog", row.Ending_Backlog)],
                  note="'Unfilled' may be read as ending backlog; that value is also accepted.")


@gold("C20.3")
def _(p):
    series = p.product_weeks("Combined_Stress", "Fitness Tracker Strap")
    short = series[series.Current_Unfulfilled_Qty.gt(1e-9)]
    return answer([f("Shortfall weeks", list(short.Order_Date)),
                   f("Ending backlog at 2017-04-23", r4(series.Ending_Backlog.iloc[-1]))],
                  optional=[f("Weekly unfulfilled", product_week_series(p, "Combined_Stress", "Fitness Tracker Strap",
                                                                        "Current_Unfulfilled_Qty"))],
                  note="Trend claim must match the weekly series.")
