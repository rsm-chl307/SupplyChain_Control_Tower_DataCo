# Stage 7 — test and security evidence

Date: 2026-11-26. All executed tests used local or Fake/Mock paths; no OpenAI request or Cloud Secrets access was performed.

| Check | Exact result |
| --- | --- |
| `python -B -m unittest tests.test_stage7_cloud_release` | 4 tests, OK; pinned list, P5 exclusion, manifest hashes and lock |
| `python -B -m unittest tests.test_ai_copilot_provider tests.test_p5_paid_readiness_adapter tests.test_cloud_question tests.test_stage6_cloud_provider tests.test_ai_copilot_ui` | 37 tests, OK |
| `python -B -m unittest tests.test_stage7_cloud_release tests.test_cloud_ai_service tests.test_stage4_cloud_ai_ui` | 18 tests, OK; overlaps the focused Stage 7 set |
| `python -B -m unittest tests.test_ai_copilot_approval tests.test_ai_copilot_ledger tests.test_ai_copilot_execution_gate tests.test_p5_token_counting_gate` | 25 tests, OK |
| `python -B -m unittest tests.test_run_planning tests.test_planning_pipeline tests.test_planning_risk tests.test_scenario_generator tests.test_scenario_comparison tests.test_inventory_transition tests.test_phase1_risks` | 119 tests, OK |
| Package import from `/tmp/sct-stage7-rc-20261126-a` | `PACKAGE_IMPORT_PASS`; no local P5 modules imported |
| Streamlit AppTest from package, no AI key | `APP_ERRORS 0`, one sidebar page selector; public startup did not require API key |
| Packaged synthetic planning workflow | `load_packaged_config` plus `run_csv_planning` using packaged fixture and isolated temporary output produced 13 planning output paths |
| Package integrity and targeted secret scan | 74 hashes matched, zero unlisted files, zero symlinks, zero credential/private-key literal matches |
| Python syntax parsing of packaged source | 45 Python files parsed with installed Python 3.10 |
| Independent second build | Manifest identical byte-for-byte |
| `git diff --check` | PASS after removing one trailing blank line in the Stage 7 provider edit |

The test groups overlap and are not added into a unique total. Streamlit emitted existing `use_container_width` deprecation and bare-mode warnings; they did not fail the tests. The `python3.12 --version` probe returned command-not-found (127). Python 3.12 dependency installation and runtime acceptance are **NOT VERIFIED**; Python 3.10 syntax and AppTest results do not substitute for them.

Security review: the package has no `tools/`, `src/ai_copilot/provider.py`, `eight_call_campaign.py`, `approval.py`, `ledger.py`, `execution_gate.py`, or `dashboard/copilot_local_gate.py`. Its `credential_provider.py` is the Stage 4–6 backend Streamlit Secrets adapter and contains no credential value. The builder rejects forbidden source before creating output. No raw/processed dataset, local SQLite, runtime exchange, `.env` or `secrets.toml` is listed. The scan inspected the packaged files only; it is not a full repository secrets audit.
