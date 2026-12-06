"""Plant → Product → Week hand-off resolution (Owner request 2026-12-06). Display logic only."""
import unittest

import pandas as pd

from dashboard.scenario_planning_app import (
    _first_problem_week, _plant_products, _resolve_investigation_entry, _sorted_ids,
)


def _rows(*records):
    columns = ["Scenario", "Plant_ID", "Product Card Id", "Product Name", "Planning_Priority", "Order_Date",
               "Unmet_Workload", "Current_Unfulfilled_Qty", "Allocation_Order", "Ending_Backlog"]
    return pd.DataFrame([dict(zip(columns, ("Baseline", *record))) for record in records])


# X is made at P1 (first unmet week 2017-05-07) and P2 (first unmet week 2017-01-08).
SOURCE = _rows(
    ("P1", "X", "Ex", 2, "2017-01-08", 0.0, 0.0, 1, 0.0),
    ("P1", "X", "Ex", 2, "2017-05-07", 3.0, 2.0, 1, 2.0),
    ("P2", "X", "Ex", 2, "2017-01-08", 4.0, 5.0, 2, 5.0),
    ("P2", "Y", "Why", 3, "2017-01-08", 0.0, 0.0, 1, 0.0),
    ("P2", "Z", "Zed", 1, "2017-01-08", 9.0, 1.0, 3, 1.0),
    ("P2", "Y", "Why", 3, "2017-01-15", 0.0, 0.0, 1, 0.0),
)


class RootCauseNavigationTests(unittest.TestCase):
    def test_product_entry_uses_plant_of_first_problem_week(self):
        week = _first_problem_week(SOURCE, "Baseline", "X")
        self.assertEqual(week, "2017-01-08")
        chosen = _resolve_investigation_entry(SOURCE, {"plant": None, "product": "X", "week": week})
        self.assertEqual(chosen, {"investigation_plant": "P2", "investigation_product": "X",
                                  "investigation_week": "2017-01-08"})

    def test_product_entry_without_week_picks_earliest_problem(self):
        chosen = _resolve_investigation_entry(SOURCE, {"plant": None, "product": "X", "week": None})
        self.assertEqual(chosen["investigation_plant"], "P2")
        self.assertEqual(chosen["investigation_week"], "2017-01-08")

    def test_product_without_problem_leaves_week_unset(self):
        # No week is chosen, so the select box starts on the first week (no stale week is reused).
        chosen = _resolve_investigation_entry(SOURCE, {"plant": "P2", "product": "Y", "week": None})
        self.assertEqual(chosen, {"investigation_plant": "P2", "investigation_product": "Y"})

    def test_plant_week_entry_selects_most_affected_product(self):
        chosen = _resolve_investigation_entry(SOURCE, {"plant": "P2", "product": None, "week": "2017-01-08"})
        self.assertEqual(chosen["investigation_product"], "Z")   # largest unmet workload (9.0)

    def test_unknown_plant_resolves_nothing(self):
        self.assertEqual(_resolve_investigation_entry(SOURCE, {"plant": "P9", "product": None, "week": None}), {})

    def test_plant_products_ranked_by_unmet_workload(self):
        table = _plant_products(SOURCE, "Baseline", "P2")
        self.assertEqual(table["Product Card Id"].tolist(), ["Z", "X", "Y"])
        self.assertEqual(table.set_index("Product Card Id").loc["Y", "First_Problem_Week"], "—")
        self.assertEqual(int(table.set_index("Product Card Id").loc["X", "Problem_Weeks"]), 1)

    def test_ids_sort_numerically_when_all_numbers(self):
        self.assertEqual(_sorted_ids([1004, 2, 191, 10]), [2, 10, 191, 1004])
        self.assertEqual(_sorted_ids(["10", "2", "001"]), ["001", "2", "10"])
        self.assertEqual(_sorted_ids(["SKU-B", "SKU-A", "2"]), ["2", "SKU-A", "SKU-B"])


if __name__ == "__main__":
    unittest.main()
