# Repository Cleanup Inventory and Plan (docs/ and tmp/)

Date: 2026-12-01. Type: **read-only inventory and proposal**. Nothing was moved, renamed, deleted, staged or committed. This file is the only file created and is itself uncommitted. No app, test, network request or credential read was performed.

---

## 1. Executive summary

| Area | Size | Files | Git status | Notes |
|---|---|---|---|---|
| `docs/` | 3.0 MB | 222 | 163 tracked (10 modified), **59 untracked** | 7 subfolders + 15 root files |
| `tmp/` | **2.6 GB** | 23,882 | Ignored (`.gitignore: /tmp/`), **but 44 files are tracked** | 36 subfolders + 53 root files |

Top findings:

1. **44 files under `tmp/` are tracked in Git and are on `origin/main`** (Real AI Stage 1–3 reports, evidence JSON, one-off runners). They were committed in `6c2ccd4`, `bb091e4` and `f7370bb` despite the ignore rule. That contradicts the convention that `tmp/` is temporary and the handover statement that all `tmp/` stage reports are local-only.
2. **Real AI roadmap Stages 1–5 and the early Stage 6 records exist only in `tmp/`**. Stage 1–3 are partly tracked; `tmp/stage_4` and `tmp/stage_5` are untracked. The journal links `tmp/stage_5/` and 5 files in `tmp/stage_6/`. These are the **only copies** and must be preserved into `docs/ai_copilot/real_ai_roadmap/stage_N/` before any `tmp/` cleanup. One of them, `tmp/stage_6/STAGE6_LIVE_EXECUTION_METADATA.json`, is real-API evidence from the first live attempt.
3. **59 untracked docs exist only on this machine.** They include 35 P5 V1.2 reports, 15 `p5_offline_evaluation` reports, 13 deployment reports and the Phase 1 forensic report. Losing this checkout would lose them.
4. **Code and tests depend on `tmp/`.** Runtime `dashboard/cloud_paths.py` allowlists `tmp/planning_source_runs` and `tmp/user_data_acceptance_2026-11-17/runs`. `src/run_planning.py` writes to `tmp/planning_upgrade_runs` by default. 6 tracked tests and 9 `scripts/phase1_*`/`phase2_*` scripts hard-code `tmp/` paths, including the Chromium binary in `tmp/wp2_browser_uat_phase_a/browsers`. `tests/test_windows_fake_bootstrap_compat.py` reads two `tmp/` root files. These tests already fail on a fresh clone.
5. **About 1.07 GB of `tmp/` is rebuildable environment**: a Python 3.12 test venv (541 MB), a Playwright venv (190 MB), a cache (53 MB) and browsers (287 MB). About 1.2 GB is browser-UAT evidence that accepted docs cite. About 0.74 GB is a release-candidate staging copy.
6. **32 `tmp/` paths cited in docs no longer exist** (for example `tmp/sct-stage7-rc-*` and `tmp/copilot_p4_browser_uat.py`). Some others moved: the journal cites `tmp/planning_data_inspection_2026-11-17.md`, which is now in `tmp/general_reviews/`.
7. **"Stage", "Phase" and "WP" each have 3–5 unrelated numbering schemes** (see §6). The worst collision is `docs/deployment/STAGE_6_*` (old deployment track) vs `docs/ai_copilot/real_ai_roadmap/stage_6/STAGE6_*` (Real AI roadmap). Only one underscore separates them.
8. Hard constraints for any move: the Cloud allowlist (hash-pinned in `scripts/build_streamlit_demo_source.py`) and `src/ai_copilot/cloud_knowledge.py` reference 4 root docs. P5 code and tests reference `docs/ai_copilot/p5_offline_evaluation/cases.v1.json`, `cases.v2.json` and `GENERATION_EVALUATION_RECORD_SCHEMA.json`. `src/scenario_comparison.py` references `docs/wp2_scenario_tradeoff_analysis_specification.md`. `scripts/phase1_finalize.py` writes into `docs/phase_1`.

Recommendation counts (docs): **KEEP in place ≈ 75**, **ARCHIVE ≈ 120**, **MERGE (summary + archive originals) ≈ 25**, **DELETE-CANDIDATE ≈ 3**. For `tmp/`: preserve-first ≈ 60 small files; delete-candidates ≈ 1.9 GB after the preconditions are met.

---

## 2. Inventory

### 2.1 `docs/` by group

Legend: T = tracked, U = untracked, M = tracked with uncommitted changes. "Refs" = number of other repo files (docs/code/tests/root md) mentioning the basename. J = linked from the project journal, DN = from developer notes, CODE = referenced by src/tests/scripts.

| Group | Files | Status | Size | Dates | Purpose | Referenced by |
|---|---|---|---|---|---|---|
| Root reference docs `02_…07_*.md` | 6 | T | 23 KB | 11-17 | Risk dictionary, data model, KPI, inventory, service risk, dashboard | **CODE + Cloud allowlist** (02, 04, 06); 1–5 refs |
| Root product docs `PRODUCT_CAPABILITY_CATALOG_EN/ZH-TW`, `USER_GUIDE_EN/ZH-TW` | 4 | T | 237 KB | 11-20 | User-facing catalog and guide | **CATALOG_EN in Cloud allowlist + cloud_knowledge.py**; 16–21 refs |
| `planning_csv_inputs.md` | 1 | T | 16 KB | 11-19 | CSV input contract | readme, DN, 18 refs |
| `wp2_scenario_tradeoff_analysis_specification.md`, `wp2_implementation_progress.md` | 2 | T | 34 KB | 11-18 | Phase 3 WP2 spec + progress | **CODE (`src/scenario_comparison.py`)**, J×2, DN, spec |
| `MVP_ACCEPTANCE_BASELINE.md`, `MVP_ACCEPTANCE_REPORT.md` | 2 | T | 61 KB | 11-18 | MVP acceptance (PASS WITH LIMITATIONS) | 3–4 refs |
| `scenario_planning/` | 11 | T (journal, DN = M) | 124 KB | 11-17…12-01 | Canonical journal, dev notes, Planning Core stage 0–5 proposals | Canonical; 17–20 refs |
| `improvement_program/` | 18 | T | 220 KB | 11-17 | Program charter, rules, contracts, WP1–WP6 | readme, spec, J, DN; up to 24 refs |
| `phase_1/` | 11 | 9 T, 1 M, 1 U (forensic) | 168 KB | 11-19…11-25 | Copilot Phase 1 execution/acceptance | **CODE (`scripts/phase1_finalize.py` writes here)**; cites `tmp/phase_1_reliability` 100+ times |
| `phase_2/` | 11 | T | 280 KB | 11-19…11-20 | Copilot Phase 2 spec/acceptance/CJK/T25 | J, DN, spec; cites `tmp/phase_2_*` |
| `ai_copilot/` root V1/V1.1/V1.2 design and impl reports | 5 | 4 T, 1 U (V1 feasibility) | 230 KB | 11-20…11-21 | Copilot design, implementation, security review | 0–4 refs |
| `ai_copilot/` root `AI_COPILOT_V1_2_P4_*` | 2 | T | 11 KB | 11-22 | P4 Git boundary/publication | 0–1 refs |
| `ai_copilot/` root `AI_COPILOT_V1_2_P5_*` | 35 | 5 T, **30 U** | 330 KB | 11-21…11-23 | P5 paid-acceptance program: readiness, WP1–WP4.7, token-count, EV-01, Owner decisions | 0–5 refs each (mostly cross-links between P5 docs) |
| `ai_copilot/p5_offline_evaluation/` specs, data, README | 17 | T (4 M) | 200 KB | 11-21…11-23 | P5 rubric, worksheet, Owner decisions, **cases.v1/v2.json, record schema** | **CODE: cases + schema referenced by 10+ src/test files**; README/READINESS ← J, DN |
| `ai_copilot/p5_offline_evaluation/` WP3 / eight-scenario reports | 15 | **U** | 200 KB | 11-22…11-25 | P5 WP3.5/3.6, Windows native, eight-scenario status | 2–6 refs |
| `ai_copilot/real_ai_roadmap/` | 15 | T (stage_7 spec = M) | 100 KB | 12-01 | Handover, Stage 6 reports and evidence, Stage 7 spec | J (8 links) |
| `deployment/` UI V1.2 / V1.2.1 | 9 | T | 52 KB | 11-20 | UI release spec/execution/acceptance | 2–5 refs |
| `deployment/` early Cloud prep (`COMMUNITY_CLOUD_*`, `DEPLOYMENT_*`, `MINIMAL_*`, `STREAMLIT_CLOUD_PREPARATION`) | 6 | **U** | 46 KB | 11-20…11-26 | First Community Cloud preparation | 1–5 refs |
| `deployment/` Cloud migration stage 0–3 (`CLOUD_*`, `JSON_*`, `LOCAL_COMPONENT_*`) | 15 | T | 65 KB | 11-25…11-26 | Old deployment track Stage 0–3 | 3–6 refs |
| `deployment/` old deployment-track `STAGE_4…STAGE_8_*` | 26 | 23 T, 3 U | 120 KB | 11-25…11-27 | Old track Stage 4 (AI integration) … Stage 8 (Py 3.12 RC) | 1–5 refs; handover + Stage 7 spec explain they are NOT Real AI stages |
| `deployment/` AI enablement / trial / EV-01 / P5 publication | 8 | T | 66 KB | 11-26…11-27 | AI access/context/blockers, local trial, EV-01 preflight | 0–6 refs |
| `deployment/` Git sync and environment logs (`PENDING_CHANGES_*`, `GITHUB_PUSH_RECOVERY`, `INCREMENTAL_GITHUB_SYNC`, `CODEX_VSCODE_*`) | 5 | 1 T, **4 U** | 175 KB | 11-26 | One-off Git push and credential troubleshooting | 0–1 refs |
| `deployment/STREAMLIT_CLOUD_ALLOWLIST.txt`, `STREAMLIT_DEPLOYMENT_STATUS_REPORT.md` | 2 | M | 22 KB | 11-25…12-01 | **Live config** (hash-pinned) + status audit | CODE (builder) |
| `diagnostics/REPO_GIT_PROFILE_VERIFICATION.md` | 1 | **U** | 5 KB | 11-20 | One-off permission profile check | 2 refs |

### 2.2 `tmp/` by group

All entries are ignored by Git unless marked otherwise.

| Group | Paths | Size / files | Dates | Purpose | Referenced by |
|---|---|---|---|---|---|
| **A. Real AI roadmap records** | `stage_1` … `stage_6`; root `REAL_AI_*`, `STAGE3_4_5_*`, `STAGE3_4/5/6_*`, `run_real_ai_stage3_*.py`, `run_stage3_4_5_tool_probe.py`, `test_stage3_4_5_tool_probe.py`; `ai_infrastructure/` | ≈ 0.4 MB / ≈ 90 | 11-24…12-01 | Stage 1–6 plans, execution, live evidence, commit/publication reports; Phase A/B infrastructure reviews | **44 root files tracked**; J → `tmp/stage_5/`, 5× `tmp/stage_6/*`; handover → `tmp/stage_6/…REMEDIATION_EXECUTION_REPORT.md` |
| **B. Runtime / test fixtures** | `planning_source_runs/` (9 runs), `user_data_acceptance_2026-11-17/`, `planning_upgrade_runs/` (31 runs), `P5_WINDOWS_HOST_FAKE_E2E_BOOTSTRAP.ps1`, `P5_WINDOWS_HOST_FAKE_WORKER_E2E.py` | 72 MB / ≈ 570 | 11-17…11-26 | Published planning runs allowlisted at runtime; default CLI output root; fixture input | **CODE: `dashboard/cloud_paths.py`, `src/run_planning.py`, 6 tests, 9 scripts**, readme. Runs `…123837`, `…123838`, `…124401`, `…130829_37d2` are referenced; the other 5 have 0 refs |
| **C. Browser UAT / acceptance evidence** | `phase_1_reliability/`, `phase_2_t25/`, `phase_2_ui/`, `phase_2_cjk_remediation/`, `phase_2_service_recovery/`, `phase2_risk_acceptance_2026-11-18/`, `wp2_acceptance/`, `wp2_browser_uat_phase_2/`, `…_phase_2_fix/`, `…_phase_3/`, `wp2_browser_uat_phase_a/` (evidence part) | ≈ 1.25 GB / ≈ 8,300 | 11-17…11-19 | Screenshots, downloads, logs and JSON behind Phase 1/2 and WP2 acceptance | docs cite them 100+ times (phase_1_reliability 103, phase_2_t25 70, phase_2_ui 61, wp2 UAT 3 = 51); **tests: `test_phase1_coverage.py`, `test_phase1_risks.py`; scripts import `wp2_browser_uat_phase_2/safe_python_regression.py` and `phase_3/verify_data.py`** |
| **D. Rebuildable environments / caches** | `cloud_release_candidate_*/test_venv` (541 MB), `wp2_browser_uat_phase_a/venv` (190 MB), `…/cache` (53 MB), `…/browsers` (287 MB), Chromium `profiles/` (≈ 45 MB), `tmp/__pycache__` | ≈ 1.1 GB / ≈ 15,000 | various | Python venvs, Playwright Chromium, browser profiles | **`browsers/` hard-coded in `tests/copilot_browser_uat.py`, `scripts/phase1_reliability_probe.py`, `scripts/phase2_browser_acceptance.py`** |
| **E. Release staging (old deployment track)** | `cloud_release_candidate_20261130_lPxXy5/` (source 200 MB, package, test_outputs, logs), `demo_release_staging_20261130_meaZeb/`, `ui121-deployment-preparation/`, `cloud_readiness/`, `CLOUD_RELEASE_CANDIDATE_MANIFEST.json` | ≈ 0.2 GB excl. venv / ≈ 200 | 11-20…11-30 | 74-file Cloud candidate build, Demo Repository release (**DEMO REPOSITORY UPDATE SUCCESSFUL**, 11-30), UI 1.2.1 staging | `ui121-…` cited 3× in docs; `cloud_readiness` reports cited nowhere in docs (**only copy**) |
| **F. P5 / Windows runner material** | `p5/` (15 reports), `windows_runner/`, `windows_runner_exchange/` (contains `.p5_token_count_workflow.sqlite3`), `windows_native_acceptance/`, `windows_api_runner_standalone/`, `wp3_generation_native_fake/` (contains `*_public.bin`, `host-state.sqlite3`), root `WP3_*.ps1/.py` | ≈ 0.8 MB / ≈ 70 | 11-23…11-25 | P5 fake/native E2E runs, Windows host harnesses, EV-01 diagnostics | docs cite `windows_runner_exchange` 4×, `wp3_generation_native_fake` 3×, root `WP3_*` 2–6×; `p5/*` reports barely cited (**only copy**) |
| **G. Reviews / audits** | `general_reviews/` (8), `documentation_audit/` (5), `git_sync/` (1) | 0.3 MB / 14 | 11-17…11-25 | Project reviews, previous doc-cleanup audit (Phase 1 done, Phase 2 not authorized), pending-changes inventory | J and DN cite 2 `general_reviews` files using **old root paths (dangling)**; `PHASE_1_ASSESSMENT_REPORT.md` is an older copy of `docs/phase_1/…` |
| **H. Demo** | `planning_upgrade_demo_2026-11-17/` | 68 KB / 11 | 11-17 | Three-day planning upgrade demo | DN |

**Possible-secret flags (path only; contents not opened or printed):**
- `tmp/p5/P5_WINDOWS_RUNNER_STARTUP_DIAGNOSTICS_REPORT.md` matched an API-key-like pattern. Review it manually before you copy it anywhere.
- `tmp/windows_runner_exchange/**/.p5_token_count_workflow.sqlite3` and `tmp/wp3_generation_native_fake/*/host-state.sqlite3` are operational state databases.
- `tmp/windows_api_runner_standalone/tools/windows_api_runner/store_credential.py` and `verify_credential.py` are code, not secrets.
- No `secrets.toml` or `.env` file was found under `tmp/`.

---

## 3. Recommendations per group

### 3.1 `docs/`

| Group | Label | Target | Reason / evidence |
|---|---|---|---|
| `scenario_planning/` (journal, DN, Planning Core proposals) | **KEEP** | in place | Canonical history (AGENTS.md); many inbound links |
| `improvement_program/` | **KEEP** | in place | Approved business rules/contracts; readme + spec link it |
| Root `02_…07_*.md`, catalogs, user guides, `planning_csv_inputs.md` | **KEEP** (do not move) | in place | Cloud allowlist + `cloud_knowledge.py` + tests; moving 02/04/06/CATALOG_EN requires an allowlist hash update |
| `wp2_*.md` | **KEEP** | in place | `src/scenario_comparison.py` references the spec; J/DN/spec links |
| `MVP_ACCEPTANCE_*` | **ARCHIVE** (optional) | `docs/archive/mvp/` | Accepted baseline, superseded by Phase 1/2; few refs. Leaving it in place is also acceptable |
| `phase_1/`, `phase_2/` | **KEEP** (folders are self-contained) or **ARCHIVE** | optional `docs/archive/copilot_phase_1/`, `…phase_2/` | Acceptance records; `phase1_finalize.py` writes to `docs/phase_1`; spec links Phase 2. Moving is low value and high link cost |
| `phase_1/PHASE_1_USAGE_CONSUMPTION_FORENSIC_REPORT.md` (U) | **KEEP** → commit | in place | Incident evidence; 6 refs |
| `ai_copilot/` V1 / V1.1 / V1.2 design, impl, security review | **KEEP** | in place, or `docs/ai_copilot/v1_design/` | Design baseline; security review still relevant |
| `AI_COPILOT_V1_2_P4_*` | **ARCHIVE** | `docs/archive/p4_git_publication/` | One-off publication incident, 0–1 refs |
| `AI_COPILOT_V1_2_P5_*` (35, 30 U) | **ARCHIVE** + **MERGE** a summary | `docs/archive/p5_paid_acceptance/reports/` + one `P5_PROGRAM_SUMMARY.md` (status, Owner decisions, real token counts, EV-01 result, lock state) | P5 is superseded by the Real AI roadmap, but its dispatch lock and code are still live. These reports contain Owner decisions and real token-count runs, so delete is not allowed |
| `p5_offline_evaluation/` specs + data (`cases*.json`, schema, rubric, worksheet, README, OWNER_DECISION*) | **KEEP** | in place | Code/test dependency |
| `p5_offline_evaluation/` WP3/eight-scenario reports (15 U) | **ARCHIVE** | `docs/archive/p5_paid_acceptance/wp3/` | Historical P5 WP3; cite tmp Windows harness |
| `real_ai_roadmap/` | **KEEP** | in place | Current convention; extend with `stage_1…stage_5` (see §4) |
| `deployment/STREAMLIT_CLOUD_ALLOWLIST.txt` | **KEEP** (do not move) | in place | Hash-pinned by builder |
| `deployment/STREAMLIT_DEPLOYMENT_STATUS_REPORT.md` | **KEEP** | in place | Current deployment status |
| `deployment/` UI V1.2 / V1.2.1 (9) | **MERGE** + **ARCHIVE** | summary `docs/archive/ui_v1_2/UI_V1_2_RELEASE_SUMMARY.md`; originals alongside | Completed release; 9 small overlapping reports |
| `deployment/` early Cloud prep (6 U) + Cloud migration stage 0–3 (15) | **ARCHIVE** | `docs/archive/deployment_track_2026-11/stage_0_3/` | Superseded by later stages; keep `CLOUD_STAGE_0_3_FINAL_ACCEPTANCE_REPORT` as the entry point |
| `deployment/STAGE_4…8_*` (26) | **ARCHIVE** + **MERGE** a summary | `docs/archive/deployment_track_2026-11/` + `DEPLOYMENT_TRACK_SUMMARY.md` (what each old stage delivered and its acceptance verdict; "not Real AI stages") | Main naming collision. Keep the acceptance/audit reports (`STAGE_7_FORMAL_ACCEPTANCE_*`, `STAGE_8_SUBMISSION_AUDIT_REPORT`) as-is. `STAGE_7_CLOUD_RELEASE_PREPARATION_*` (3 U) and `STAGE_7_CLOUD_RELEASE_READINESS_REPORT` (U) can be merged into the summary |
| `deployment/` AI enablement / trial / EV-01 / P5 publication (8) | **ARCHIVE** | `docs/archive/deployment_track_2026-11/ai_enablement/` | Owner authorization preflight (EV-01) → keep verbatim |
| `deployment/` Git sync logs: `PENDING_CHANGES_GITHUB_PUSH_REPORT` (60 KB, U), `PENDING_CHANGES_SECOND_PASS_BATCH_REVIEW` (85 KB, U), `GITHUB_PUSH_RECOVERY_REPORT` (U), `INCREMENTAL_GITHUB_SYNC_REPORT` (T), `phase_2/PHASE_2_GITHUB_SYNC_REPORT` (T) | **MERGE** → summary, then originals **ARCHIVE**; the two untracked 145 KB inventories are **DELETE-CANDIDATE** after the merge | `docs/archive/git_publication/GIT_PUBLICATION_HISTORY.md` | Process logs about pushing; the outcomes are already in Git history. Owner decides whether the per-file inventories have value |
| `deployment/CODEX_VSCODE_ENVIRONMENT_INHERITANCE_REPAIR_REPORT.md` (U) | **DELETE-CANDIDATE** (or archive) | — / `docs/archive/environment/` | Workstation/tool-specific troubleshooting; 1 ref |
| `diagnostics/REPO_GIT_PROFILE_VERIFICATION.md` (U) | **DELETE-CANDIDATE** (or archive) | — / `docs/archive/environment/` | One-off sandbox permission check; 2 refs |

### 3.2 `tmp/`

| Group | Label | Action / target | Reason |
|---|---|---|---|
| A. Real AI records `tmp/stage_1…stage_6`, root Stage 1–3 files, `ai_infrastructure/` | **PRESERVE FIRST (only copy)** → then DELETE from tmp | Copy into `docs/ai_copilot/real_ai_roadmap/stage_N/` (reports) and `stage_N/evidence/` (JSON). For Stages 1–4, MERGE the many small reports into one `STAGE_N_SUMMARY.md` per stage and keep the evidence JSON verbatim. For Stage 5 and Stage 6 history, copy verbatim into `stage_5/` and `stage_6/history/`. Then update the journal and handover links | Accepted-stage evidence, real API runs (Stage 3 Count/Generation JSON, `STAGE6_LIVE_EXECUTION_METADATA.json`), commit reports |
| A. 44 tracked root `tmp/` files | **MOVE (git mv)** | Reports and evidence → `real_ai_roadmap/stage_1…3/`. The runners `run_real_ai_stage3_*.py` and `run_stage3_4_5_tool_probe.py` → `docs/ai_copilot/real_ai_roadmap/stage_3/runners/` (archived, not executed) or `scripts/archive/`. `test_stage3_4_5_tool_probe.py` → Owner decides between `tests/` and archive | Removes tracked files under an ignored path |
| A. `tmp/stage_6/run_stage6_live_validation.py` | **DELETE-CANDIDATE** | — | Superseded by tracked `scripts/run_stage6_live_validation.py` (WP6-R5) |
| `tmp/cloud_readiness/DEMO_REPOSITORY_RELEASE_REPORT.md`, `CLOUD_RELEASE_CANDIDATE_BUILD_REPORT.md`, `…FILE_LIST.md`, `CLOUD_RELEASE_CANDIDATE_MANIFEST.json`, `demo_release_staging_*/necessity_review.md`, `release_diff.json` | **PRESERVE FIRST** → archive | `docs/archive/deployment_track_2026-11/release_candidate_2026-11-30/` | Only record of the Demo Repository release and of the 74-file candidate; the Stage 7 spec relies on that baseline |
| `tmp/p5/*.md` (15), `documentation_audit/*.md` (5) | **PRESERVE** (review) → archive | `docs/archive/p5_paid_acceptance/tmp_reports/`, `docs/archive/documentation_audit_2026-11-25/` | P5 EV-01 failure/reconciliation diagnostics; earlier cleanup audit (input to this plan). Screen `P5_WINDOWS_RUNNER_STARTUP_DIAGNOSTICS_REPORT.md` first |
| `tmp/general_reviews/*` | **ARCHIVE selectively** | `docs/archive/reviews_2026-11-17/` for `planning_data_inspection`, `data_source_extensibility` (journal/DN cite them), `comprehensive_project_review`; **DELETE-CANDIDATE**: `PHASE_1_ASSESSMENT_REPORT.md` (older copy of `docs/phase_1/…`) | Journal links dangling today |
| `tmp/git_sync/` | **DELETE-CANDIDATE** after the Git-history merge | — | Superseded by docs Git-sync reports |
| B. Runtime/test fixtures | **KEEP** until relocated | Owner decision: move the 4 referenced runs + `user_data_acceptance_2026-11-17` into a tracked fixture location (e.g. `examples/planning/published_runs/`) and update `cloud_paths.py`, tests and scripts; **or** keep `tmp/` as-is for these paths | Runtime allowlist + tests. **Architecture-adjacent change → needs approval** |
| B. `planning_source_runs` runs with 0 refs (5 runs, ≈ 69 MB incl. two 34–35 MB runs) and `planning_upgrade_runs/*` (31 runs) | **DELETE-CANDIDATE** | — | Generated CLI output; docs mention the folder, not specific runs |
| C. Browser UAT evidence | **KEEP for now**; later optionally **ARCHIVE OFF-REPO** (zip with SHA256 manifest outside the repo) | — | Cited 300+ times by accepted Phase 1/2/WP2 docs and by tests. Too large for Git. Delete only with explicit Owner acceptance that the citations become historical |
| D. `cloud_release_candidate_*/test_venv`, `wp2_browser_uat_phase_a/venv` + `cache`, Chromium `profiles/`, `tmp/__pycache__` | **DELETE-CANDIDATE** (≈ 0.8 GB) | — | Rebuildable; no code reference |
| D. `wp2_browser_uat_phase_a/browsers` (287 MB) | **KEEP** until the browser scripts are repointed (env var / Playwright default) | — | Hard-coded in a test and 2 scripts |
| E. `cloud_release_candidate_*/source`, `package`, `demo_release_staging_*/payload`, `ui121-deployment-preparation/` | **DELETE-CANDIDATE** after the preserve step | — | Reproducible from Git commit `81ed8e2` + builder; outcome recorded |
| F. Root `P5_WINDOWS_HOST_FAKE_*` | **KEEP** (test dependency) or move into `tests/fixtures/` with the test updated | — | `tests/test_windows_fake_bootstrap_compat.py` |
| F. Root `WP3_*.ps1/.py`, `windows_*`, `wp3_generation_native_fake/` | **ARCHIVE** (scripts → `docs/archive/p5_paid_acceptance/windows_harness/`), then **DELETE** run state (sqlite, `.bin`, exchange requests) | — | Cited by P5 WP3 docs; run state is not durable evidence beyond the reports. Owner confirms the EV-01 SQLite is no longer needed |
| G/H. `planning_upgrade_demo_2026-11-17/` | **KEEP** or archive | — | DN cites it |

---

## 4. Proposed target structure for `docs/`

Keep code-referenced paths where they are, and add only an archive area plus the missing Real AI stage folders.

```text
docs/
  02_…07_*.md, PRODUCT_CAPABILITY_CATALOG_*, USER_GUIDE_*, planning_csv_inputs.md, wp2_*.md   # unchanged (allowlist/code)
  scenario_planning/          # canonical journal + developer notes + Planning Core stage proposals (unchanged)
  improvement_program/        # unchanged
  phase_1/  phase_2/          # unchanged (or later → archive/)
  ai_copilot/
    AI_COPILOT_V1*_ (design, impl, security review)        # unchanged
    p5_offline_evaluation/    # specs + cases/schema only (code dependency)
    real_ai_roadmap/          # CURRENT PROGRAM (Stages 1–8; 8 is final)
      README.md               # one-page stage index (optional, Owner decision)
      project_handover/
      stage_1/ stage_2/ stage_3/ (evidence/, runners/) stage_4/ stage_5/
      stage_6/ (evidence/, history/) stage_7/ stage_8/
  deployment/                 # CURRENT deployment config/status only:
    STREAMLIT_CLOUD_ALLOWLIST.txt, STREAMLIT_DEPLOYMENT_STATUS_REPORT.md
  repository_maintenance/     # this plan
  archive/
    README.md                 # what is archived, why, and a numbering glossary (see §6)
    deployment_track_2026-11/ # OLD "Stage 0–8" deployment numbering — NOT Real AI stages
      DEPLOYMENT_TRACK_SUMMARY.md
      stage_0_3/ stage_4/ … stage_8/ ai_enablement/ release_candidate_2026-11-30/
    p5_paid_acceptance/       # P5 V1.2 reports, WP3, tmp P5 diagnostics, Windows harness scripts
    ui_v1_2/  p4_git_publication/  git_publication/  mvp/  reviews_2026-11-17/
    documentation_audit_2026-11-25/  environment/
```

Each moved file keeps its content. Every archive folder gets a one-line banner in its README stating the program, its date range, its verdict, and "historical — not current". Individual files are not edited, to preserve the history.

---

## 5. Phased execution plan

| Phase | Actions | Owner decisions needed | Verification |
|---|---|---|---|
| **0. Freeze** | Re-run this inventory (`git status --porcelain -uall`, du, reference grep); make an off-repo backup tarball of `docs/` and the small `tmp/` record folders (A, E-reports, F-reports, G) | Approve the plan scope | Backup listing + SHA256 |
| **1. Preserve only copies** | Copy (not move) Real AI `tmp/stage_1…6` + root Stage 1–3 records + `ai_infrastructure` into `real_ai_roadmap/stage_N/`. Copy the release-candidate/Demo release reports, `tmp/p5`, `documentation_audit` and the cited `general_reviews` into `docs/archive/…`. Write `STAGE_1…4_SUMMARY.md` (merged) | Confirm the per-stage merge vs verbatim copy; confirm secret screening of the flagged `tmp/p5` file | `cmp` each copy against the source; JSON parses; no secret patterns in the new docs |
| **2. Decide and commit untracked docs** | Commit the 59 untracked docs, either in place or directly into archive paths. `git mv` the 44 tracked `tmp/` files into `real_ai_roadmap/stage_1…3/`. Commit the pending tracked-doc modifications separately | Which untracked docs to keep, archive or delete (§3.1 DELETE-CANDIDATEs). Approval for commit/push. Approval for the runner/test placement | `git status` clean for `docs/`; `git ls-files tmp` empty |
| **3. Archive / merge with link updates** | Move the archive groups (deployment track, P5 reports, UI, Git sync, etc.); write the summaries; update the journal, developer notes, handover, Stage 7 spec, `ai_agent_implementation_spec.md` and readme links (journal: `tmp/stage_5/`, 5× `tmp/stage_6/…`, 2 dangling `tmp/*_2026-11-17.md`) | Approve each move batch; approve the treatment of historical `tmp/` citations inside accepted reports (leave as-is + archive README note, recommended) | Markdown relative-link checker over `docs/` + root md (0 new broken links). **Do not touch the 4 allowlisted docs.** Run `scripts/build_streamlit_demo_source.py`'s allowlist hash check (unchanged hash). Run the targeted tests: `test_cloud_knowledge`, `test_p5_*`, `test_stage6_*`, `test_stage5_*` |
| **4. Decouple code from tmp** (optional, separate approval) | Move referenced planning runs and the `P5_WINDOWS_HOST_FAKE_*` files into tracked fixtures. Add env-var/default Playwright browser resolution. Update `cloud_paths.py`, tests and scripts | **Architecture-adjacent → explicit approval** (runtime allowlist change) | Full test suite on the current checkout **and** on a fresh clone without `tmp/` |
| **5. Delete tmp leftovers** | Delete group D venvs/caches/profiles, E source/package/payload, unreferenced runs, `planning_upgrade_runs/*`, `git_sync`, the superseded Stage 6 runner, P5 run state. Then the remaining `tmp/stage_*` and `tmp/` root after phase 1 has been verified | Approve the deletion list (destructive). Decide whether to archive the browser UAT evidence (C) off-repo or keep it | Re-run the reference grep (`tmp/` paths in src/tests/scripts/dashboard → only intended ones); tests pass; `du -sh tmp` |

---

## 6. Confusing naming conventions and proposed fixes

| # | Confusion | Where | Proposed fix |
|---|---|---|---|
| 1 | **"Stage" means four things**: Planning Core Stage 0–5; old deployment track Stage 0–8 (`CLOUD_STAGE_0_3_*`, `STAGE_4…8_*`); Real AI roadmap Stage 1–8; Real AI Stage 3 sub-steps (`REAL_AI_STAGE3_3E`, `STAGE3_4_5`) | `scenario_planning/stage_N_design_proposal.md`, `deployment/STAGE_N_*`, `real_ai_roadmap/stage_N/`, `tmp/` root | Disambiguate by **folder** rather than mass renames. Old track → `docs/archive/deployment_track_2026-11/`, and its summary always says "Deployment-track Stage N (DT-N)". Planning Core → refer to it as "Planning Core Stage N (PC-N)" in new text. Real AI → "Real AI Stage N (RAI-N)". Put a glossary in `docs/archive/README.md` and in the journal header |
| 2 | **`STAGE_6_` vs `STAGE6_`**: one underscore is the only difference between the old track and the Real AI roadmap | `deployment/STAGE_6_OPENAI_PROVIDER_ACTIVATION_*` vs `real_ai_roadmap/stage_6/STAGE6_*` | When archiving, optionally rename the old files with a `DT_` prefix (`DT_STAGE_6_OPENAI_PROVIDER_ACTIVATION_SPEC.md`); keep the Real AI `STAGE6_` style. Update inbound links in the same commit |
| 3 | Real AI sub-step names are inconsistent (`REAL_AI_STAGE3_1B_…`, `STAGE3_4_5_CASE1_…`, `STAGE4_1_REPORT`, `WP6-R5`, `WP4.1`) | `tmp/` root, `tmp/stage_4`, journal | For new records use `STAGE<N>_<STEP>_<TOPIC>_<TYPE>.md` (e.g. `STAGE3_S2_GENERATION_REPORT.md`, `STAGE6_WP6-R5_LIVE_RUNNER_REPORT.md`). When you migrate, the folder `stage_N/` carries the stage, so the files may keep their original names for traceability |
| 4 | **"Phase" means five things**: Copilot Phase 1/2 (`docs/phase_1`, `phase_2`); "Phase 3 — WP1/WP2" in the journal; Phase 2 Planning Risk Summary (`tmp/phase2_risk_acceptance_*`); Real AI "Phase A/B" infrastructure; WP2 browser UAT phases a/2/3; `PHASE_2_REAL_AI_TRIAL_PREFLIGHT_REPORT` (deployment) | several | Do not rename the existing folders (code and spec refs). Add a glossary row per meaning. If phase folders are archived later, name them `copilot_phase_1/` and `copilot_phase_2/` |
| 5 | **"WP" is reused by ≥ 6 programs**: improvement program WP1–6; Phase 3 WP1/WP2; P5 WP1–WP4.7 / WP3_5_A; Cloud WP1–WP4; Real AI Stage 4 WP4.x, Stage 6 WP6-Rn; deployment Stage 8 WP8.x | everywhere | Always qualify WP with its program in new text and in summary titles (`P5-WP3.6`, `IP-WP2`, `RAI-S6 WP6-R7`). Filenames under program folders need no change |
| 6 | Program/version prefix duplicates the folder (`docs/ai_copilot/AI_COPILOT_V1_2_P5_WP4_6_2_…`) | ai_copilot root | Moving them to `archive/p5_paid_acceptance/` makes the prefix redundant, but **keep the names** to avoid breaking the cross-links between P5 docs |
| 7 | Case and style mix: `UPPER_SNAKE.md` vs `lower_snake.md` (`wp2_*`, `planning_csv_inputs`, `scenario_planning/*`); `readme.md` (root) vs `README.md`; language suffix `_ZH-TW` vs `_zh_tw` | docs root, scenario_planning | Adopt one rule for **new** files only: `UPPER_SNAKE` for reports/specs, `lower_snake` for living notes, `README.md`, and `_EN` / `_ZH-TW` suffixes. Do not rename the existing code-referenced files |
| 8 | Numbered root docs start at `02_` (no `01_`) | `docs/02…07_*` | Leave as-is (02/04/06 are allowlisted and hash-pinned). Note the gap in the glossary |
| 9 | Random-suffix staging folders (`cloud_release_candidate_20261130_lPxXy5`, `demo_release_staging_20261130_meaZeb`) and undated `tmp/` reports | tmp | For any archived copy, use `release_candidate_2026-11-30/`. Rule for new tmp work: `tmp/<program>_<yyyy-mm-dd>_<purpose>/` |
| 10 | `OWNER_DECISION.md` vs `OWNER_DECISIONS_1_TO_6_BASELINE.md` vs `AI_COPILOT_V1_2_P5_OWNER_DECISION_RECONCILIATION_REPORT.md` | p5_offline_evaluation | Keep all three. State in the P5 summary which one is authoritative (the baseline) and which ones are history |

---

## 7. Risks and open questions

| Risk / question | Impact | Mitigation |
|---|---|---|
| 59 untracked docs + all untracked `tmp/` records exist only on this machine | Permanent loss on disk failure or re-clone | Phase 0 backup; Phase 2 commit decision first |
| Tracked files under the ignored `tmp/` | Confusing; a `tmp/` wipe shows as Git deletions | Phase 2 `git mv` |
| Tests/scripts/runtime depend on `tmp/` | Deleting `tmp/` breaks `cloud_paths.py` published-run access and ~6 tests and 9 scripts; tests already fail on a fresh clone | Phase 4 (approval) before Phase 5 |
| Accepted reports cite 300+ `tmp/` evidence paths (32 already dangling) | Citations become unverifiable after deletion | Off-repo archive with manifest, or Owner accepts "historical citation" via the archive README; do not edit the accepted reports |
| Cloud allowlist hash pin | Moving allowlisted docs breaks the builder | Never move the 4 allowlisted docs without updating the allowlist and hash together |
| The journal and developer notes link moved/archived files | Broken canonical history links | Update links in the same commit as each move; run a link checker |
| Possible secret in `tmp/p5/P5_WINDOWS_RUNNER_STARTUP_DIAGNOSTICS_REPORT.md` | Leak if copied into `docs/` and pushed | Manual screening before copying |
| Open: Is P5 formally closed or only paused? | Decides between archive and keep-active for P5 docs | Owner decision |
| Open: Should Stage 1–4 tmp reports be merged into summaries or copied verbatim? | Verbatim copying adds ~30 small files | Recommend a summary + verbatim evidence JSON |
| Open: Keep ~1.25 GB of browser UAT evidence? Where? | Disk use vs auditability | Owner decision (off-repo zip recommended) |
| Open: Should the deleted/superseded runners (`run_real_ai_stage3_*.py`) be kept in Git? | Repo noise vs reproducibility | Recommend archiving them, non-executable, under `stage_3/runners/` |
