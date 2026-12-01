# Completed Workstream Documentation Eligibility

Audit refresh: 2026-11-25. Git status was re-read before classification. The worktree has 30 modified tracked files, 0 staged paths, and 120 untracked paths (path-level output; earlier count was 118, reflecting new WP3/P5 artifacts). No untracked item is eligible under this task. Active and uncertain files are excluded. “Eligible” means eligible for this narrow link correction only, not blanket consolidation authority.

| File | Completed Workstream | Current Status | Dependencies | Proposed Action | Risk |
|---|---|---|---|---|---|
| `docs/phase_1/PHASE_1_ASSESSMENT_REPORT.md` | Phase 1 assessment | Tracked, clean before this task, completed historical report | Inbound references from Phase 1 specification/closure/final acceptance, deployment report and script; report links to MVP docs and tests | Correct four demonstrably broken relative links; retain the report and all content | Low; path-only repair, but inbound/outbound references must remain valid |
| `docs/phase_1/PHASE_1_CLOSURE_AND_BASELINE.md` | Phase 1 closure | Tracked, accepted frozen baseline | Formal decision authority and links to evidence | Retain unchanged | High if modified; frozen status |
| `docs/phase_1/PHASE_1_FINAL_ACCEPTANCE_REPORT.md` | Phase 1 acceptance | Tracked, accepted | Formal acceptance and evidence references | Retain unchanged | High if altered; preserves outcome/limitations |
| `docs/phase_1/PHASE_1_CLOSURE_EXECUTION_REPORT.md` | Phase 1 closure evidence | Tracked, completed | Links to baseline and `tmp/` evidence | Retain unchanged; references include evidence under `tmp/` | Medium/high; historical provenance |
| Other tracked Phase 1 execution/UAT/reliability/regression documents | Phase 1 | Tracked, completed but detailed lineage | Cross-links, scripts, evidence paths, formal acceptance references | Retain unchanged in this pass; no merge justified without full per-file reference and evidence comparison | Medium; overlap does not establish duplication |
| `docs/phase_2/PHASE_2_FINAL_ACCEPTANCE_REPORT.md` | Phase 2 presentation | Tracked; final report includes recovery/recheck distinctions | Links to service verification and `tmp/` reports/screenshots/evidence | Retain unchanged | High; multiple historical outcomes and evidence paths |
| Other tracked Phase 2 reports | Phase 2 presentation | Tracked, completed | Internal cross-links and nested `tmp/` evidence | Retain unchanged in this pass | Medium/high; preserve chronology and evidence |
| `docs/deployment/UI_V1_2_*` and `UI_V1_2_1_*` | UI presentation | Specifications/reports are mixed; some currently untracked and several are not simple completed-only artifacts | Cross-links among spec, coverage, execution and acceptance; tests cover user guide content | Retain unchanged; modified catalog/user-guide docs are not candidates | High/uncertain; current UI files and guide content changed in worktree |
| `docs/wp2_implementation_progress.md` and `docs/wp2_scenario_tradeoff_analysis_specification.md` | WP2 planning | Tracked; implementation progress is historical, tradeoff spec referenced by source output | Source path reference to tradeoff specification; tests and specs may use progress record | Retain unchanged | High for tradeoff specification path; medium for historical progress |
| `docs/PRODUCT_CAPABILITY_CATALOG_EN.md`, `..._ZH-TW.md`, `docs/USER_GUIDE_EN.md`, `..._ZH-TW.md` | Product docs/UI | Tracked but modified in current worktree | Dashboard/locales, UI tests, cross-language content | Exclude from edits; changed since previous audit and potentially overlaps active UI development | High/uncertain ownership |
| Any `tmp/` path, active P5/WP3, Owner, EV-01, runtime, fixture, code/test/config path | Active or generated | Mixed tracked/untracked; not eligible | Operational/test/source dependencies | Exclude | High |

## Eligibility decision

One safe documentation-only correction was verified: four relative links in `PHASE_1_ASSESSMENT_REPORT.md` resolved to incorrect paths. The report is tracked, had no pre-existing diff, belongs to completed Phase 1, and its targets exist. No consolidation, move, archive or deletion is justified in this eligibility pass. The four modified bilingual guide/catalog files are explicitly excluded because they were already dirty and may reflect current UI work.

## Status and limits

The inventory used `git status`, `git ls-files`, `git diff`, targeted source/test/script/document searches and link-path existence checks. The 120 untracked paths were all excluded; directory entries were not treated as disposable. This list does not authorize later edits beyond the specific assessment-report link repair. No staged changes were present.
