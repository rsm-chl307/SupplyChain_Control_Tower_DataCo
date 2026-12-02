# Archive — historical records (not current)

Created 2026-12-01 during the repository cleanup (plan: [`../repository_maintenance/REPO_CLEANUP_INVENTORY_PLAN.md`](../repository_maintenance/REPO_CLEANUP_INVENTORY_PLAN.md)). Files here were **moved or copied unchanged**. Only relative links were adjusted so they still resolve. Each document is a dated historical record of a completed or superseded workstream. None of them describes the current system. For the current program, see [`../ai_copilot/real_ai_roadmap/`](../ai_copilot/real_ai_roadmap/) and the [project journal](../scenario_planning/project_journal.md).

Accepted reports may cite evidence under `tmp/`, such as browser-UAT screenshots. Those citations are historical. The evidence stays local, outside Git, and some of it may no longer exist.

## Folders

| Folder | Program and dates | Status |
|---|---|---|
| `deployment_track_2026-11/` | **Old deployment track** "Stage 0–8" (DT-0…DT-8, 2026-11-24…27): Cloud migration, AI integration, security/cost controls, OpenAI provider activation, Cloud release preparation, Python 3.12 RC | DT-7 accepted for its own scope; superseded by Real AI Stages 7–8. **Not** the Real AI roadmap stages |
| `deployment_track_2026-11/release_candidate_2026-11-30/` | 74-file Cloud candidate and the Demo Repository release of 2026-11-30 (copied from `tmp/cloud_readiness`, Demo staging review/diff, manifest) | Superseded by the Stage 7/8 81-file releases |
| `p5_paid_acceptance/` | P5 paid-acceptance program for AI Copilot V1.2 (2026-11-21…25): `reports/` (P5 V1.2 reports), `wp3/` (WP3 and eight-scenario reports), `tmp_reports/` (P5 diagnostics copied from `tmp/p5`) | Superseded by the Real AI roadmap. The P5 dispatch lock (`REAL_PROVIDER_DISPATCH_LOCKED=True`) and the P5 data/specs in `../ai_copilot/p5_offline_evaluation/` remain live |
| `p4_git_publication/` | P4 Git boundary and publication remediation (2026-11-22) | Completed |
| `ui_v1_2/` | UI V1.2 / V1.2.1 release specification, execution and acceptance (2026-11-20) | Completed |
| `git_publication/` | One-off Git push, sync and pending-changes inventories (2026-11-19…26) | Completed; outcomes are in Git history |
| `documentation_audit_2026-11-25/` | Earlier documentation audit and cleanup (copied from `tmp/documentation_audit`) | Historical input to the 2026-12-01 cleanup |
| `reviews_2026-11-17/` | Project, data-inspection, data-source and specification reviews (copied from `tmp/general_reviews`) | Historical |
| `environment/` | Workstation and tool troubleshooting (Codex/VS Code environment, Git profile check) | Historical |

## Naming glossary

| Term | Meaning | Where |
|---|---|---|
| **Planning Core Stage N (PC-N)** | Original planning engine build: Stage 0–5 (allocation, KPI, performance evaluation) | `../scenario_planning/stage_N_*` |
| **Deployment-track Stage N (DT-N)** | Old Cloud/AI deployment track, Stage 0–8 (2026-11) | `deployment_track_2026-11/` (`STAGE_N_*`, `CLOUD_STAGE_0_3_*`) |
| **Real AI Stage N (RAI-N)** | Current Real AI roadmap, Stages 1–8; **Stage 8 is final** | `../ai_copilot/real_ai_roadmap/stage_N/` (`STAGEN_*`) |
| Real AI Stage 3 sub-steps | `REAL_AI_STAGE3_1…3_3E`, `STAGE3_4_5_*` (Count/Generation/tool-probe runs) | `../ai_copilot/real_ai_roadmap/stage_3/` |
| Copilot Phase 1 / 2 | Copilot reliability and presentation phases | `../phase_1/`, `../phase_2/` |
| "Phase 3 — WP1/WP2" | Planning improvement Phase 3 work packages | journal, `../wp2_*` |
| WP (unqualified) | Reused by several programs. Always qualify it: `IP-WP2` (improvement program), `P5-WP3.6`, `RAI-S6 WP6-R7`, `DT-8 WP8.x` | — |

The root reference docs start at `02_` (there is no `01_`). They stay in place because `02`, `04`, `06` and the English catalog are pinned in the Cloud allowlist.

## Off-repo archive of deleted `tmp/` material (2026-12-02)

Repository cleanup Phase 5 deleted most of the ignored `tmp/` folder with Owner approval (see `../repository_maintenance/PHASE5_TMP_DELETION_LIST.md`). Before deletion, the material that existed nowhere else was archived **outside the repository**:

- **Location:** the Owner's Windows folder `supply chain control tower\supplychain_backups\` (copied from the build location `/root/supplychain_backups/` in the dev container). The Owner confirmed all six SHA-256 checks on Windows.
- **Verification:** every zip was extracted to a scratch folder and compared file by file with its manifest (all identical). Its contents were scanned for API-key patterns, including members of nested trace zips; there were no matches.

| Zip | Files | Original | Zip | Zip SHA-256 | Per-file manifest (its SHA-256) |
|---|---|---|---|---|---|
| `tmp_group_B_unreferenced_runs.zip` | 442 | 36.6 MB | 3.2 MB | `5b9da8068acd6a8d1e7a5009834e429009baeafd6e3ac72e392829c603e9d70c` | `tmp_group_B_unreferenced_runs.manifest.json` (`52105ffdca8924fd73deca4b588e48944a733f9dc730f3f167766713df80eebd`) |
| `tmp_group_F_p5_run_state.zip` | 26 | 0.2 MB | 0.0 MB | `cab320b707500d2fba1c4da1553f2627fecc913ff2763e1d0b78c5cd0a04b969` | `tmp_group_F_p5_run_state.manifest.json` (`cbe55195674add1d3ddfa4453591c7e9682b7e18a0164b353efd101d07d8ef03`) |
| `tmp_item7_browser_uat_evidence.zip` | 1096 | 1220.4 MB | 997.0 MB | `4185341b18d6208ed6dcd3b9955a16805adf7ccb7684a6a66419c14d6e8e40d7` | `tmp_item7_browser_uat_evidence.manifest.json` (`20bb5baa0c7cc0a147dd2ad4096b2088fefc377d715020fca15a0c81f4c3cbfa`) |

`SHA256SUMS.txt` in the same folder lists all six hashes. Each manifest records the original `tmp/`-relative path, size and SHA-256 of every file.

**Citations in accepted reports:** paths such as `tmp/phase_1_reliability/…`, `tmp/phase_2_t25/…`, `tmp/phase_2_ui/…`, `tmp/wp2_browser_uat_phase_2/…`, `tmp/windows_runner_exchange/…` or `tmp/wp3_generation_native_fake/…` in accepted reports now refer to this archive. Extract the matching zip into a folder named `tmp/` to resolve them. The accepted reports themselves were not edited. Browser profiles (`…/profiles/`) were deleted without archiving (rebuildable, group D).

**Not archived:** group A (Real AI Stage 1–6 records and reviews; all 71 files already have copies under `docs/`), group D (virtual environments, caches, browser profiles) and group E (release staging reproducible from Git).

**Historical scripts:** `scripts/phase1_*.py` and `scripts/phase2_*.py` drive or verify the Phase 1/2 browser acceptance against these evidence folders. They can no longer run directly; restore the item 7 zip into `tmp/` first.
