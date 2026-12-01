# Stage 4.1 — Tool Architecture and Contracts

**PASS (local/offline contract only).** Based on `tmp/STAGE4_ARCHITECTURE_ASSESSMENT.md`, added `src/ai_copilot/local_tool_contracts.py` and `tests/test_local_tool_contracts.py`. No production provider, UI, P5, Planning Core or Cloud configuration changed.

The immutable registry exposes two Responses API-compatible function definitions: `read_planning_section(section)` for bounded source-backed demand, inventory, capacity, service or risk sections, and Planner-only `inspect_synthetic_scenario(scenario, section)` for one of the existing synthetic published scenarios. Buyer cannot access the scenario tool or capacity section. Strict closed input schemas, bounded JSON arguments, duplicate-key rejection, output shape and size checks, sanitized stable error codes, role checks and fresh definition copies prevent registry mutation or unauthorized names/parameters. No executor exists in this work package; functions cannot run here. Output records must later be checked against `ValidatedBrief.verify()` by WP4.2.

Demand uses the existing `Scenario_Qualified_Demand` field; tool contracts do not calculate metrics. Scenario inspection is read-only selection of already produced synthetic Planning Engine results, not a new production run or arbitrary what-if. No supplier/PO or write function exists. Production `tools=[]`/`tool_choice=none`, Fake default, `AI_REAL_PROVIDER_ENABLED=False` default and `REAL_PROVIDER_DISPATCH_LOCKED=True` remain untouched.

Command: `.venv312/bin/python -B -m unittest tests.test_local_tool_contracts tests.test_decision_prep tests.test_decision_controls -q` → **19 PASS, 0 FAIL**. Tests cover role isolation, closed arguments, duplicate JSON keys, unknown tools, copy isolation and invalid result rejection. No Real API request, Commit, Push or deployment. WP4.2 may proceed.

## Synchronized publication review

After original-checkout synchronization to WP3, the Stage 4.1 registry remained in the approved six-file Stage 4 scope. Re-run command `.venv312/bin/python -B -m unittest tests.test_local_tool_contracts -q` → **3 PASS, 0 FAIL**. The earlier 19-test result is historical and includes other modules. The registry and production tool prohibition were unchanged by the Stage 4.3 supplementation.
