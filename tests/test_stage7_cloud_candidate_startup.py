"""Stage 7 WP7.1: a built Cloud candidate must start on its own.

On 2026-12-01 a candidate built from main failed to import the app entrypoint
because modules the Copilot view needs were missing from the allowlist. The
import check runs in an isolated interpreter whose import path contains only
the candidate, so files in this source worktree cannot mask a missing module.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scripts import build_streamlit_demo_source as builder


_PROBE = r"""
import json, sys
candidate = sys.argv[1]
sys.path.insert(0, candidate)
from streamlit.testing.v1 import AppTest
app = AppTest.from_file(candidate + "/dashboard/scenario_planning_app.py", default_timeout=180)
app.run()
loaded = {name: getattr(module, "__file__", None) or "" for name, module in sys.modules.items()
          if name.startswith(("src.", "dashboard."))}
print(json.dumps({
    "exceptions": [str(item.value) for item in app.exception],
    "outside_candidate": sorted(name for name, path in loaded.items()
                                if path and not path.startswith(candidate)),
    "copilot_loaded": "dashboard.copilot_view" in loaded,
    "tool_orchestrator_loaded": "src.ai_copilot.local_tool_orchestrator" in loaded,
}))
"""


class CloudCandidateStartupTests(unittest.TestCase):
    def test_built_candidate_starts_without_source_worktree(self):
        with tempfile.TemporaryDirectory() as directory:
            candidate = Path(directory) / "candidate"
            builder.build(candidate)
            env = {key: value for key, value in os.environ.items()
                   if key not in ("PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP")}
            completed = subprocess.run(
                [sys.executable, "-I", "-B", "-c", _PROBE, str(candidate)],
                cwd=candidate, env=env, capture_output=True, text=True, timeout=600)
            self.assertEqual(completed.returncode, 0, completed.stderr[-2000:])
            report = json.loads(completed.stdout.strip().splitlines()[-1])
            self.assertEqual(report["exceptions"], [])
            self.assertEqual(report["outside_candidate"], [])
            self.assertTrue(report["copilot_loaded"])
            self.assertTrue(report["tool_orchestrator_loaded"])


if __name__ == "__main__":
    unittest.main()
