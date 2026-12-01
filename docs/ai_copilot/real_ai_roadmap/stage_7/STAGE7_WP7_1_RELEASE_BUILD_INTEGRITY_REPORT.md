# Stage 7 — WP7.1 Release Build Integrity

Date: 2026-12-01. Implementer: Claude. Real AI roadmap Stage 7. Spec: [STAGE7_SPECIFICATION.md](STAGE7_SPECIFICATION.md) (Owner-approved 2026-12-01; the provider hard limit was set to USD 5).

## 1. Problem (verified)

A Cloud candidate built from `main` with `scripts/build_streamlit_demo_source.py` could not start. Since Stage 5, `dashboard/copilot_view.py` imports `src.ai_copilot.local_tool_orchestrator`, and that module and its dependencies were missing from `docs/deployment/STREAMLIT_CLOUD_ALLOWLIST.txt`. `dashboard/scenario_planning_app.py` imports the Copilot view at startup, so `import dashboard.scenario_planning_app` failed with `ModuleNotFoundError: src.ai_copilot.local_tool_contracts`. The currently deployed Demo runs older source and was not affected; a redeploy would have broken it.

## 2. Changes

| File | Change |
|---|---|
| `docs/deployment/STREAMLIT_CLOUD_ALLOWLIST.txt` | +5 reviewed modules: `decision_prep.py`, `local_tool_contracts.py`, `local_tool_gateway.py`, `local_tool_orchestrator.py`, `local_whatif.py` (74 → 79 files) |
| `scripts/build_streamlit_demo_source.py` | `ALLOWLIST_SHA256` re-pinned to `d4c9b4afd9d35269fcfed2205d87fa0830afbfa15736a3b4f79cec26e252a30b`; the five modules were added to `CLOUD_COPILOT_MODULES` with a review note. The P5 runtime guards are unchanged. |
| `tests/test_stage7_cloud_candidate_startup.py` (new) | Builds a candidate into a temp directory. An isolated interpreter (`-I`, import path = candidate only, `PYTHONPATH` removed) then runs the app entrypoint through Streamlit AppTest. The test asserts no exceptions, no module loaded from outside the candidate, and that the Copilot view and tool orchestrator are loaded. |

Security review of the added modules: grep plus a reading of their imports. There is no network, socket or HTTP code, no credential or API-key access, no file writes, no subprocess or `eval`, and no P5 runtime (`provider`, `ledger`, `approval`, `execute_authorized`). Every in-repo import was already in the allowlist.

## 3. Tests

| Command | Result |
|---|---|
| New test with the **old** allowlist (in-process patch of manifest and hash) | **FAILS** as intended: `No module named 'src.ai_copilot.local_tool_contracts'` |
| `tests.test_stage7_cloud_candidate_startup` with the new allowlist | PASS |
| `tests.test_stage7_cloud_release tests.test_stage7_cloud_candidate_startup tests.test_cloud_paths tests.test_cloud_knowledge tests.test_stage5_copilot_product_ui tests.test_stage5_offline_tool_bridge tests.test_local_tool_contracts tests.test_local_tool_gateway tests.test_stage6_cloud_provider` | **49 PASS, 0 FAIL** |
| `tests.test_cloud_access tests.test_cloud_ai_service tests.test_cloud_credential_provider tests.test_cloud_question tests.test_cloud_runtime_paths tests.test_stage4_cloud_ai_ui tests.test_stage8_local_runtime` | **34 PASS, 0 FAIL** |
| `git diff --check` | PASS |

The environment was `.venv312` (Python 3.12). There were no network or API calls.

## 4. Status

WP7.1 **PASS**. The Stage 6 loop module (`stage6_local_validation.py`) is intentionally not yet in the allowlist. It will be added in WP7.2 together with the Cloud tool-calling service, after its own review.
