"""Option A isolation checks (docs/web_app/SCOPE.md §4 and §7.4)."""
from __future__ import annotations

import re
import subprocess
import unittest

from api.settings import REPO_ROOT

# Last commit before web-app code (scope approved on top of it).
BASELINE = "862c84c"
PROTECTED = ("dashboard", "requirements.txt", "docs/deployment/STREAMLIT_CLOUD_ALLOWLIST.txt", ".streamlit")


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
        self.assertEqual(diff.stdout.strip(), "", "web-app phase changed protected Streamlit files")

    def test_src_changes_are_additive_only(self):
        if _git("cat-file", "-e", f"{BASELINE}^{{commit}}").returncode != 0:
            self.skipTest("baseline commit not available (shallow checkout)")
        diff = _git("diff", "--name-status", BASELINE, "--", "src")
        changed = [line for line in diff.stdout.splitlines() if line and not line.startswith("A")]
        self.assertEqual(changed, [], "existing src/ files may not be modified or deleted")

    def test_allowlist_excludes_web_roots(self):
        text = (REPO_ROOT / "docs/deployment/STREAMLIT_CLOUD_ALLOWLIST.txt").read_text(encoding="utf-8")
        for line in text.splitlines():
            self.assertFalse(line.strip().startswith(("api/", "web/")), line)


if __name__ == "__main__":
    unittest.main()
