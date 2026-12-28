"""Option A isolation checks (docs/web_app/SCOPE.md §4 and §7.4)."""
from __future__ import annotations

import re
import subprocess
import unittest

from api.settings import REPO_ROOT

# Last commit before web-app code (scope approved on top of it).
BASELINE = "862c84c"
PROTECTED = ("dashboard", "requirements.txt", "docs/deployment/STREAMLIT_CLOUD_ALLOWLIST.txt", ".streamlit")
# Owner-requested Streamlit changes (SCOPE §4 "no feature freeze"); each entry names its decision.
OWNER_REQUESTED = {
    # W3-0 Materials review, Owner 2026-12-16: 「streamlit也做對應更新」.
    "dashboard/buyer_views.py", "dashboard/enterprise_views.py", "dashboard/scenario_planning_app.py",
    "dashboard/locales/en.json", "dashboard/locales/zh-TW.json",
    "dashboard/user_guide/locales/en.md", "dashboard/user_guide/locales/zh-TW.md",
    # Owner 2026-12-16: the W1 web wording also in Streamlit (Copilot notice).
    "dashboard/copilot_view.py",
    # Priority 1 is the highest, Owner 2026-12-28: 「把整個邏輯改成1最高，相對應的DATASET也要改」.
    "dashboard/countermeasure_views.py",
}
# Existing src/ files the Owner allowed to change, by decision (SCOPE §4). Both apps share them.
OWNER_ALLOWED_SRC = {
    # Copilot fixes after evaluation V2, Owner 2026-12-26: 「允許這次修正改動共用的 src」.
    "src/ai_brief/builder.py", "src/ai_brief/contract.py", "src/ai_copilot/local_tool_contracts.py",
    "src/ai_copilot/local_tool_gateway.py", "src/ai_copilot/local_tool_orchestrator.py",
    "src/ai_copilot/local_whatif.py", "src/ai_copilot/metric_catalog.py",
    "src/ai_copilot/stage6_local_validation.py", "src/planning_risk.py", "src/synthetic_context.py",
    # Size limit of a provider reply, Owner 2026-12-27: 「允許修改 src/ai_copilot/cloud_question.py」.
    "src/ai_copilot/cloud_question.py",
    # Priority 1 is the highest, Owner 2026-12-28 (see above); also the files listed before.
    "src/allocation_engine.py", "src/allocation_validator.py", "src/line_material_planner.py",
    "src/planning_snapshot.py", "src/run_planning.py", "src/sequential_validator.py",
    # Same change: the P5 cases name priorities, so the pins of that file and the "highest" group moved.
    "src/ai_copilot/eight_call_campaign.py", "src/ai_copilot/quality_evaluation.py",
    "src/ai_copilot/local_token_count_e2e.py",
}


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=REPO_ROOT, capture_output=True, text=True, check=False)


class Isolation(unittest.TestCase):
    def test_api_never_imports_dashboard_or_streamlit(self):
        pattern = re.compile(r"^\s*(from|import)\s+(dashboard|streamlit)\b", re.M)
        for path in (REPO_ROOT / "api").rglob("*.py"):
            if path.name in ("test_copilot_parity.py", "test_w2_parity.py"):  # Compare copied logic with the original.
                continue
            self.assertIsNone(pattern.search(path.read_text(encoding="utf-8")), str(path))

    def test_streamlit_files_unchanged_since_baseline(self):
        if _git("cat-file", "-e", f"{BASELINE}^{{commit}}").returncode != 0:
            self.skipTest("baseline commit not available (shallow checkout)")
        diff = _git("diff", "--name-only", BASELINE, "--", *PROTECTED)
        self.assertEqual(diff.returncode, 0, diff.stderr)
        changed = set(diff.stdout.split()) - OWNER_REQUESTED
        self.assertEqual(changed, set(), "web-app phase changed protected Streamlit files without an Owner request")

    def test_src_changes_are_additive_only(self):
        if _git("cat-file", "-e", f"{BASELINE}^{{commit}}").returncode != 0:
            self.skipTest("baseline commit not available (shallow checkout)")
        diff = _git("diff", "--name-status", BASELINE, "--", "src")
        changed = [line for line in diff.stdout.splitlines() if line and not line.startswith("A")
                   and not (line.startswith("M\t") and line[2:] in OWNER_ALLOWED_SRC)]
        self.assertEqual(changed, [], "existing src/ files may not be modified or deleted without an Owner decision")

    def test_allowlist_excludes_web_roots(self):
        text = (REPO_ROOT / "docs/deployment/STREAMLIT_CLOUD_ALLOWLIST.txt").read_text(encoding="utf-8")
        for line in text.splitlines():
            self.assertFalse(line.strip().startswith(("api/", "web/")), line)


if __name__ == "__main__":
    unittest.main()
