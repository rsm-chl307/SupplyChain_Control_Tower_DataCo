# Repository cleanup — Phase 5 `tmp/` deletion list (awaiting Owner approval)

Date: 2026-12-01. Status: **proposal; nothing deleted**. Phases 0–3 of [REPO_CLEANUP_INVENTORY_PLAN.md](REPO_CLEANUP_INVENTORY_PLAN.md) are done: off-repo backup, only-copy records preserved in `docs/`, tracked `tmp/` files moved, docs archived. `tmp/` is ignored by Git, so deleting anything below **cannot be undone through Git**. The Phase 0 backup covers only the small record folders (group A).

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
| Referenced runs in `tmp/planning_source_runs`, `tmp/user_data_acceptance_2026-11-17` | `dashboard/cloud_paths.py`, tests and scripts depend on them (Phase 4) |
| `tmp/P5_WINDOWS_HOST_FAKE_*` | `tests/test_windows_fake_bootstrap_compat.py` depends on them (Phase 4) |
| Browser-UAT evidence (`phase_1_reliability`, `phase_2_t25`, `phase_2_ui`, `wp2_browser_uat_phase_2/2_fix/3`, others; ≈ 1.17 GB) | Cited 300+ times by accepted reports. The Owner decides: keep, or zip off-repo with a SHA-256 manifest |
| `tmp/general_reviews/PHASE_1_ASSESSMENT_REPORT.md` | An older copy of `docs/phase_1/PHASE_1_ASSESSMENT_REPORT.md`; it goes with group A if approved |

## Phase 4 (separate approval, not started)

Move the code-referenced runs and `P5_WINDOWS_HOST_FAKE_*` into tracked fixtures, and make the browser path configurable. This changes `dashboard/cloud_paths.py`, which controls which runs the app is allowed to read, plus several tests and scripts. That is why the plan flags it as architecture-adjacent. After Phase 4, `tmp/` could be deleted entirely, and the tests would pass on a fresh clone.
