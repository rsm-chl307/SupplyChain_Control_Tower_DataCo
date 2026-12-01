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
