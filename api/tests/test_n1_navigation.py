"""N1: the page that belongs to a Copilot answer (docs/web_app/COPILOT_NAVIGATION_PLAN.md)."""
import csv
import json
import unittest
from pathlib import Path

from api.copilot.navigation import PAGES, view_target

ROOT = Path(__file__).resolve().parents[2]
CASES = json.loads((ROOT / "api/tests/fixtures/copilot_view_targets.json").read_text())["cases"]
SCENARIOS = ["Baseline", "Demand_Surge", "Capacity_Disruption", "Combined_Stress"]
with (ROOT / "examples/planning/synthetic_realistic/products.csv").open() as file:
    PRODUCTS = {row["Product_ID"]: row["Product_Name"] for row in csv.DictReader(file)}
COLUMNS = ("scenario", "product", "plant", "week", "field")


def target(question, cited=(), answer="", whatif=False, active="Baseline", has_materials=True, previous=None):
    return view_target(question, answer, [dict(zip(COLUMNS, row)) for row in cited], whatif=whatif, active=active,
                       scenarios=SCENARIOS, products=PRODUCTS, plants=["P1", "P2", "P3"],
                       has_materials=has_materials, previous=previous)


class NavigationTests(unittest.TestCase):
    def test_regression_questions_open_the_expected_page(self):
        wrong, last = [], {}
        for case in CASES:
            conversation = case["id"].split(".")[0]
            got = target(case["question"], case["cited"], case["answer"], case["whatif"],
                         previous=last.get(conversation))
            last[conversation] = got or last.get(conversation)
            found = got and [got["page"], got["params"]["scenario"],
                             got["params"].get("product") or got["params"].get("plant")]
            right = any(expected == found if None in (expected, found)
                        else all(want in ("*", have) for want, have in zip(expected, found))
                        for expected in case["expected"])
            if not right:
                wrong.append((case["id"], case["question"], found))
        self.assertEqual(len(CASES), 120)
        self.assertEqual(wrong, [])

    def test_the_page_stays_without_a_clear_target(self):
        row = [["Baseline", "1006", "P1", None, "Ending_Backlog"]]
        self.assertIsNone(target("What if P1 has 80% capacity?", row, whatif=True))
        self.assertIsNone(target("欠單是什麼意思？", row))
        self.assertIsNone(target("What does Performance T-Shirt cost?", row))
        self.assertIsNone(target("Performance T-Shirt 的欠單是多少？"))  # refused or without data

    def test_material_questions_get_a_button_only(self):
        got = target("Sleeping Bag 的布料是跟哪家買的？交期多久")
        self.assertEqual((got["open"], got["page"]), (False, "materials"))
        self.assertIsNone(target("Sleeping Bag 的布料是跟哪家買的？", has_materials=False))

    def test_only_identifiers_of_the_plan_are_used(self):
        got = target("Which products are at risk?", [["Other", "9999", "P9", None, "Risk_Category"],
                                                      ["Demand_Surge", "1003", "P1", None, "Risk_Category"],
                                                      ["Demand_Surge", "1006", "P1", None, "Risk_Category"]])
        self.assertIn(got["page"], PAGES)
        self.assertEqual(got["params"], {"scenario": "Demand_Surge", "product": "1003"})
        self.assertEqual([other["name"] for other in got["others"]], ["Performance T-Shirt"])


if __name__ == "__main__":
    unittest.main()
