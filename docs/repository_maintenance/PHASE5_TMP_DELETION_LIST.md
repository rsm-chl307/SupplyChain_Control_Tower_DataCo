# Repository cleanup — Phase 5 `tmp/` deletion list

Date: 2026-12-01 (proposal); executed 2026-12-02. Status: **DONE** — see [Execution](#execution-2026-12-02). Phases 0–3 of [REPO_CLEANUP_INVENTORY_PLAN.md](REPO_CLEANUP_INVENTORY_PLAN.md) are done: off-repo backup, only-copy records preserved in `docs/`, tracked `tmp/` files moved, docs archived. `tmp/` is ignored by Git, so deleting anything below **cannot be undone through Git**. The Phase 0 backup covers only the small record folders (group A).

## Groups proposed for deletion

| Group | Paths | Size | Why it is safe | Recovery |
|---|---|---|---|---|
| A. Records already preserved | `tmp/stage_1…6`, `ai_infrastructure`, `cloud_readiness`, `p5`, `documentation_audit`, `general_reviews`, `git_sync` | ≈ 0.8 MB | Copied into `docs/` and verified (byte-identical except link fixes; JSON parses) | Phase 0 backup + `docs/` |
| D. Rebuildable environments and caches | `tmp/cloud_release_candidate_20261130_lPxXy5/test_venv`, `tmp/wp2_browser_uat_phase_a/cache`, `tmp/__pycache__`, browser `profiles/` under `wp2_browser_uat_phase_2/2_fix/3/a` and `phase_1_reliability/*/profiles` | ≈ 650 MB | No code reference; recreated on demand | Rebuild |
| E. Reproducible release staging | `tmp/cloud_release_candidate_20261130_lPxXy5/source` + `package`, `tmp/demo_release_staging_20261130_meaZeb/payload`, `tmp/ui121-deployment-preparation` | ≈ 202 MB | The builder can reproduce it from Git; the outcomes are archived | Builder + Git |
| B. Unreferenced generated planning runs | `tmp/planning_source_runs/sequential_20261117T124943_d7942a9066b1`, `…20261126T150813_83880ea1bce2`, `…20261126T151026_180a4101565c`, `tmp/planning_upgrade_runs/*` | ≈ 37 MB | Not cited by docs, code or tests. Note: the local app lists runs from `tmp/planning_source_runs`; these three would disappear from that local list | Re-run planning |
| F. P5 run state | `tmp/windows_runner_exchange`, `tmp/wp3_generation_native_fake` (SQLite workflow/host state, `.bin` files) | ≈ 0.3 MB | P5 is superseded; its reports are archived. **Confirm that the EV-01 SQLite state is no longer needed** | None |

Total if all approved: **about 0.9 GB** of 2.6 GB.

## Kept (not proposed)

| Path | Reason |
|---|---|
| `tmp/wp2_browser_uat_phase_a/venv` (190 MB), `…/browsers` (287 MB) | The Stage 8 Cloud evaluation runner and the browser tests use them |
| Referenced runs in `tmp/planning_source_runs`, `tmp/user_data_acceptance_2026-11-17` | After Phase 4, tests use tracked copies in `tests/fixtures/published_runs/`; the originals are still cited by the historical `scripts/phase1_*`/`phase2_*` and are not in an approved deletion group |
| `tmp/P5_WINDOWS_HOST_FAKE_*`, root `tmp/WP3_*` | After Phase 4, tests read the tracked copies in `tools/windows_acceptance/`; the originals are not in an approved deletion group |
| Browser-UAT evidence (`phase_1_reliability`, `phase_2_t25`, `phase_2_ui`, `wp2_browser_uat_phase_2/2_fix/3`, others; ≈ 1.17 GB) | Cited 300+ times by accepted reports. The Owner decides: keep, or zip off-repo with a SHA-256 manifest |
| `tmp/general_reviews/PHASE_1_ASSESSMENT_REPORT.md` | An older copy of `docs/phase_1/PHASE_1_ASSESSMENT_REPORT.md`; it goes with group A if approved |

## Phase 4 — decouple code and tests from `tmp/` (DONE 2026-12-02, Owner-approved)

Verification was a full test run on a fresh clone without `tmp/` (112 modules), before and after the change.

**Baseline (fresh clone, before):** 3 modules failed and 4 modules ran 0 tests.

| Module | Cause | Fix |
|---|---|---|
| `test_phase1_coverage` | Read four accepted runs from `tmp/planning_source_runs` and `tmp/user_data_acceptance_2026-11-17` | Byte-identical copies tracked in `tests/fixtures/published_runs/` (≈ 330 KB); the test reads them there |
| `test_phase1_ui_layers` | Read `P1_EVIDENCE_ROOT` at import time, although only the evidence-report writer (`main()`) uses it | The variable is read inside `main()` only |
| `test_synthetic_context_lifecycle` | Not `tmp/`-related: the committed test predates the AI password gate | The pending test-only update (unlock with an offline test verifier) is committed |
| `test_windows_fake_bootstrap_compat`, `test_wp35b_windows_acceptance_script`, `test_wp36_host_preflight_script`, `test_wp3_generation_deployment` | Read Windows harness scripts from `tmp/`; function-style tests, so `unittest` collects 0 tests | Scripts copied to `tools/windows_acceptance/` (see its README; only self-path references changed); tests read them there |

**Not changed, on purpose:**
- `dashboard/cloud_paths.py`. Its `tmp/` run roots are optional (a missing root is skipped), and no test needs a pre-existing run there: UI tests create disposable runs at run time. The runtime allowlist therefore stays as approved.
- Runtime output folders created on demand (`tmp/planning_upgrade_runs` CLI default, `tmp/windows_runner_exchange`). They are working folders, not content dependencies.
- The historical acceptance scripts `scripts/phase1_*.py` and `scripts/phase2_*.py`. They drive the browser against, and write into, the Phase 1/2 evidence folders (group C), so they remain tied to that evidence.
- `tests/copilot_browser_uat.py` (opt-in browser UAT): the Chromium path can now be set with `COPILOT_UAT_CHROMIUM`; the default is still `tmp/wp2_browser_uat_phase_a/browsers/…`, which is kept.

**Known pre-existing failure:** `test_windows_fake_bootstrap_compat` fails against both the original `tmp/` script and the copy, because the runner manifest later gained `external_issuer.py`, `trial_budget.py` and `preflight_trial.ps1`, which the superseded P5 bootstrap script does not list. It was hidden because `unittest` does not collect function-style tests. Not fixed (historical P5 harness).

## Execution (2026-12-02)

Owner approval: delete groups A, B, D and E; archive group F and the browser-UAT evidence (item 7, including Playwright traces) before deleting them; keep `tmp/wp2_browser_uat_phase_a/venv` and `browsers/`. Group A was not archived because all 71 files already have copies under `docs/` (51 byte-identical, 20 with link fixes).

**Pre-checks:** Phase 4 was done, and the full test suite was run on a fresh clone without `tmp/` (one known pre-existing failure, accepted by the Owner, option A). The `du` sizes matched the list (D measured 674 MB against ≈ 650 MB, from larger browser profiles). The code reference search found only runtime working-folder names (`tmp/windows_runner_exchange`, `tmp/wp3_generation_native_fake`, recreated on demand), the optional Phase 1 evidence output root, and the historical `scripts/phase1_*`/`phase2_*`.

**Archive:** B, F and item 7 were zipped outside the repository and verified file by file. The Owner copied them to Windows and confirmed the SHA-256 values. Details and hashes: [`docs/archive/README.md`](../archive/README.md#off-repo-archive-of-deleted-tmp-material-2026-12-02). Before deleting each archived group, the current files were re-checked against its manifest.

| Group | Deleted paths (under `tmp/`) | Freed |
|---|---|---|
| A | `stage_1` … `stage_6`, `ai_infrastructure`, `cloud_readiness`, `p5`, `documentation_audit`, `general_reviews`, `git_sync` | 0.6 MB |
| B | `planning_source_runs/sequential_20261117T124943_d7942a9066b1`, `…20261126T150813_83880ea1bce2`, `…20261126T151026_180a4101565c`; all 31 runs in `planning_upgrade_runs/` (folder kept) | 36.6 MB |
| F | `windows_runner_exchange`, `wp3_generation_native_fake` | 0.2 MB |
| D | `cloud_release_candidate_20261130_lPxXy5/test_venv`, `wp2_browser_uat_phase_a/cache`, `__pycache__`, all browser `profiles/` folders (8) | 656.3 MB |
| E | `cloud_release_candidate_20261130_lPxXy5/source`, `…/package`, `demo_release_staging_20261130_meaZeb/payload`, `ui121-deployment-preparation` | 209.5 MB |
| Item 7 | `phase_1_reliability`, `phase_2_t25`, `phase_2_ui`, `phase_2_cjk_remediation`, `phase_2_service_recovery`, `phase2_risk_acceptance_2026-11-18`, `wp2_acceptance`, `wp2_browser_uat_phase_2`, `…_phase_2_fix`, `…_phase_3`; in `wp2_browser_uat_phase_a`: `batch_1`, `reports`, `screenshots`, `downloads`, `temp`, `smoke_probe.py` | 1,228.8 MB |

**Result:** `du -sh tmp` went from 2.6 GB to **512 MB**. Remaining: `wp2_browser_uat_phase_a/venv` and `browsers` (476 MB, kept), the six referenced runs in `planning_source_runs` and `user_data_acceptance_2026-11-17` (not in an approved group), the original Windows harness scripts at the `tmp/` root (copies tracked in `tools/windows_acceptance/`), and small folders that were not on the list (`windows_runner`, `windows_native_acceptance`, `windows_api_runner_standalone`, `planning_upgrade_demo_2026-11-17`, release-candidate `test_outputs`/logs, Demo staging reports).

**Post-checks:** the Stage 8 evaluation runner starts (`--help` only, no API request), and its Chromium and Playwright still work. After deletion, the full suite passed: 108 unittest modules (956 tests), and 6 of 7 function-style Windows tests (the failure is the known, Owner-accepted P5 harness test). Before the change, the fresh-clone baseline had 935 tests with 3 failing modules.

