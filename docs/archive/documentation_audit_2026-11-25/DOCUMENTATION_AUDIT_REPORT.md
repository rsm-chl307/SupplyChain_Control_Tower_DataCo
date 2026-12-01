# Documentation Audit Report — Phase 1 and Phase 2 Scope Guard

**Audit date:** 2026-11-25  
**Status:** Phase 1 audit with Owner-approved supplement. Phase 2 cleanup is not authorized.  
**Repository:** SupplyChain_Control_Tower_DataCo

## 1. Executive Summary

The repository documentation is distributed across `docs/`, `tmp/`, root files, runtime guide content, fixtures, and operational tool documentation. The initial inventory found 144 files in `docs/` (140 Markdown, 3 JSON, 1 TXT), 54 Markdown files in `tmp/`, and 9 additional project Markdown files outside those locations, plus an explanatory notebook. The `tmp/` tree contains thousands of generated files and is not disposable by default.

The Owner's supplement updates the current P5 state: WP3.1 is locally implemented and 4 Fake tests passed, but it has not been verified or deployed in native Windows. The Owner approved adding `cryptography`; this authorizes local WP3.2–WP3.4 development and Fake tests within existing safety limits, but does not mean WP3.2 is implemented. WP3.3 and WP3.4 are not implemented. No real API call, Generation dispatch, Windows Credential Manager access, or Windows deployment has occurred. Real Provider Lock remains enabled; WP4 has not started.

The P5 eight-scenario evaluation remains in preparation with execution blockers. EV-01 UNKNOWN requires a separate formal close-out. Phase 2 may review completed and accepted work, but no previous B/C/D classification grants permission to modify or remove files. Check references, fixture/runtime use, evidence value, and active-workstream membership for each candidate. When uncertain, preserve it.

## 2. Repository Documentation Inventory

### Inventory summary

| Location | Inventory | Notes |
|---|---:|---|
| `docs/` | 144 files | 140 Markdown, 3 JSON, 1 TXT |
| `tmp/` | 54 Markdown files | Among thousands of reports, logs, run artifacts, images, databases, and copied files |
| Other project Markdown | 9 files | Includes `readme.md`, `AGENTS.md`, implementation spec, runtime guides, fixture/example and tool READMEs |
| Root notebook | 1 | `check_data.ipynb`; contains explanatory analysis |

The initial inventory covered legacy risk/data/KPI definitions; MVP acceptance; bilingual user guides and capability catalogs; scenario-planning notes and Stage 0–5 designs; Route B program governance and six WP specifications; Phase 1/2 UAT and closure; deployment and UI V1.2/V1.2.1 reports; Copilot V1/V1.1/V1.2 and P4/P5 reports; P5 offline evaluation specifications/corpora; diagnostics; root and tool instructions; and `tmp/` reports and generated evidence.

### File families and current recommendations

| Family | Representative paths | Audit classification / planning action |
|---|---|---|
| Entry and accepted baseline | `readme.md`, `AGENTS.md`, `ai_agent_implementation_spec.md` | Keep current entry; preserve rules and legacy baseline |
| Legacy Control Tower definitions | `docs/02_Risk_Dictionary.md` through `docs/07_Dashboard_Design.md` | Historical baseline; archive only after rule cross-check |
| MVP and planning | `docs/MVP_ACCEPTANCE_BASELINE.md`, `docs/MVP_ACCEPTANCE_REPORT.md`, `docs/planning_csv_inputs.md`, `docs/wp2_scenario_tradeoff_analysis_specification.md` | Preserve baseline and data contract; completion report can be summarized; tradeoff spec has source reference |
| Scenario planning | `docs/scenario_planning/` business/interview notes, proposals, developer notes, journal, Stage 0–5 designs | Keep current developer notes/journal and accepted designs; archive older discovery notes only after checking unique decisions |
| Improvement program | `docs/improvement_program/` charter, approved decisions, rules, architecture, contracts, roadmap, pending decisions, change management, WP1–WP6 specs | Preserve approved decisions, business rules, contracts and pending decisions; distinguish implemented slice from original broader plan |
| Phase 1 / Phase 2 | `docs/phase_1/`, `docs/phase_2/` | Review completion/acceptance reports for consolidation; preserve formal baselines, unique evidence and limitations |
| Deployment/UI | `docs/deployment/` | Review completed UI reports as a group; preserve allowlist, source manifest and current operational guidance |
| Copilot/P5 | `docs/ai_copilot/`, `docs/ai_copilot/p5_offline_evaluation/` | Separate completed implementation evidence from active P5/WP3 and authority records; active records are excluded below |
| Runtime/user guidance | `dashboard/user_guide/locales/*.md`, bilingual guides and catalogs | Preserve runtime paths and bilingual coverage; review for duplication only after code/reference checks |
| Fixtures/tools | `tests/fixtures/**/README.md`, `examples/**/README.md`, `tools/windows_api_runner/README.md` | Preserve beside dependencies and operational instructions |
| `tmp/` reports and evidence | Root and nested reports, UAT, baseline snapshots, exchange packages, run manifests, screenshots, logs and databases | No blanket cleanup. Verify use and audit value individually |

The initial audit classified files by groups and estimated 208 human-facing items. The estimates are planning aids, not approval. Refresh the inventory and review every candidate before Phase 2 operations.

## 3. Current Documentation Structure

The root project entry is lowercase `readme.md`; there is no root `README.md`. It opens with a Control Tower framing and does not provide a concise current Copilot/P5 status. Documentation centers include legacy project definitions, scenario planning, Route B, Phase 1/2, deployment/UI and Copilot/P5. The offline evaluation README is useful, but accumulated dated sections complicate status reading.

Some Markdown files are application runtime content. JSON corpora and schemas are consumed by source/tests; deployment allowlists and test fixtures are also path dependencies. Similar subject matter does not make these safe to merge or move.

## 4. Current Project State and Baselines

| Area | Current state | Authority/evidence |
|---|---|---|
| Core planning | Frozen allocation and KPI business rules | `AGENTS.md`, stage designs, `ai_agent_implementation_spec.md`, source and tests |
| Phase 1 | Formally closed PASS WITH LIMITATIONS; closure does not authorize later stages | `docs/phase_1/PHASE_1_CLOSURE_AND_BASELINE.md`, final acceptance report |
| Sequential planning | Reduced slice implemented; six-WP Route B plan is broader historical direction | `readme.md`, `docs/improvement_program/README.md`, contracts and code |
| Phase 2 presentation | Accepted reports and current UI/guide files exist | Phase 2 final acceptance/service reports and dashboard |
| P5 WP3 | Active and incomplete; section 5 | Latest WP3 report below |
| P5 eight-scenario evaluation | Preparation active; execution blocked | Preparation, execution status, blocker plan, paid readiness |
| EV-01 | UNKNOWN state; formal close-out is separate | Original request/response, workflow database and reconciliation evidence |
| Windows Runner | Count Runner exists; native verification/deployment pending | Tool README, WP1.1 acceptance, deployment evidence |
| Real Generation | No dispatch; Real Provider Lock enabled | Current provider code and P5 authority/readiness records |
| WP4 | Not started | Latest WP3 report / P5 plan |

Git status at initial audit: 0 staged, 30 unstaged and 114 untracked entries. Modified/untracked files are current evidence and are not presumed disposable.

## 5. Latest P5 / WP3 Status

Latest authoritative report: `docs/ai_copilot/p5_offline_evaluation/WP3_WINDOWS_GENERATION_DISPATCH_IMPLEMENTATION_REPORT.md`.

| Work item | Current status |
|---|---|
| WP3.1 Owner Password verifier and Request binding | Locally implemented; 4 Fake tests passed. Not verified or deployed in native Windows. |
| WP3.2 Host Trust Anchor and asymmetric Permit | Was blocked pending dependency approval. Owner has approved adding `cryptography`. Implementation remains pending; dependency approval is not completion. |
| WP3.3 Generation Worker | Not implemented. |
| WP3.4 End-to-end Integration | Not implemented. |
| Authorized continuation | Local WP3.2–WP3.4 implementation and Fake tests authorized within existing safety boundaries. |
| Real API/Generation | None have occurred. Real Provider Lock remains enabled. |
| Windows | No Credential Manager access or deployment has occurred. |
| WP4 | Not started. |

This status is attributed to the Owner-designated latest report. This audit did not independently rerun WP3 tests or operate Windows.

## 6. Active Workstream Inventory

| Workstream | Status | Authoritative documents |
|---|---|---|
| P5 Windows Generation Dispatch WP3.1–WP3.4 | Active. WP3.1 local only (4 Fake tests); WP3.2 dependency approved, implementation pending; WP3.3/WP3.4 not implemented. Local continuation authorized under existing limits. | `WP3_WINDOWS_GENERATION_DISPATCH_IMPLEMENTATION_REPORT.md`; current WP3 specifications/development notes; current dispatch interfaces and operating instructions |
| P5 eight-scenario evaluation | Preparation active; execution blocked. Offline framework completion is not evaluation completion. | `EIGHT_SCENARIO_MODEL_EVALUATION_PREPARATION.md`; `EIGHT_SCENARIO_EVALUATION_EXECUTION_STATUS.md`; `EIGHT_SCENARIO_BLOCKER_RESOLUTION_PLAN.md`; `P5_PAID_ACCEPTANCE_READINESS.md` |
| EV-01 UNKNOWN and formal close-out | UNKNOWN remains; close-out is separate and outstanding. Preserve original UUID, hashes, packages and state evidence. | `tmp/EV01_REAL_E2E_FAILURE_DIAGNOSTIC.md`; `tmp/EV01_UNKNOWN_RECONCILIATION_ASSESSMENT.md`; `tmp/P5_UNKNOWN_RECONCILIATION_IMPLEMENTATION_REPORT.md`; original exchange and workflow SQLite |
| Windows Host Runner/native acceptance | Native verification and deployment pending; Fake/Linux evidence is not native acceptance. | `tools/windows_api_runner/README.md`; current Runner interfaces/instructions; WP1.1 Windows Host acceptance report; relevant `tmp/` reports |
| P5 Owner authority and paid evaluation gates | Active boundary. Real Generation remains gated. | `OWNER_DECISION.md`; `OWNER_DECISIONS_1_TO_6_BASELINE.md`; active security, authorization and readiness records |
| Other active development/pending authorization | Must be refreshed from current status and checked against code, tests, scripts and project documents immediately before Phase 2. Do not infer inactivity from untracked status. | Current Git status, source, tests, docs and operational artifacts |
| Documentation cleanup | Planning only; Phase 2 awaits Owner authorization. | This report |

## 7. Phase 2 Inclusion / Exclusion Matrix

| Work group | Phase 2 scope |
|---|---|
| Phase 1 completion reports/evidence | May review for consolidation. Preserve frozen closure, acceptance, limitations and unique tests. |
| Phase 2 completion reports/evidence | May review. Preserve acceptance and unique findings/evidence. |
| Completed UI V1.2/V1.2.1 reports | May review after verifying current UI and guide coverage. |
| Completed Copilot V1.1/V1.2 implementation reports | May review against current code/tests; preserve security findings and limitations. |
| Completed WP1/WP2 implementation summaries | May review after verifying acceptance; preserve decisions, test evidence and native/Fake distinctions. |
| Other completed work | Individual verification required. Old B/C/D labels do not authorize changes. |
| Active WP3 report/specs/notes, Generation interfaces and operating instructions | **Excluded. Do not edit, merge, rename, move, archive or delete.** |
| P5 authority/evaluation records: Owner decisions, eight-scenario preparation/status/blocker plan, paid readiness, active security/authorization/readiness | **Excluded. Preserve unchanged.** |
| EV-01 original Request/Response, hashes, UUID references, workflow SQLite, reconciliation and UNKNOWN/HELD evidence | **Excluded. Preserve unchanged.** |
| `cases.v1.json`, `cases.v2.json`, `GENERATION_EVALUATION_RECORD_SCHEMA.json`; runtime guide files; fixtures and READMEs | **Excluded. Preserve paths and contents.** |
| Source/test/script/deployment referenced files | **No move/delete** until all dependencies and required accompanying changes are approved and verified. |
| `tmp/` artifacts used by tests or operational workflows | **Excluded. Preserve.** |
| Other `tmp/` artifacts | No default disposition; verify purpose, evidence and dependencies. Preserve if uncertain. |

## 8. Completed Work Documents to Review First

These are review candidates, not pre-approved edits:

1. Phase 1 completion, regression, reliability, UAT and closure reports. Keep formal closure and acceptance authoritative.
2. Phase 2 implementation, browser/UAT, service verification, CJK remediation and final acceptance. Keep acceptance and distinct diagnostics.
3. UI V1.2/V1.2.1 specification, execution, content audit, guide coverage and acceptance. Check current UI and both languages.
4. Copilot V1.1/V1.2 completed implementation reports. Verify features against code/tests; preserve security findings and limits.
5. Completed WP1/WP2 implementation summaries. Preserve exact historical count identities and native-versus-Fake provenance.
6. Other work only when code, tests, acceptance, evidence and active-workstream checks support completion.

For any eventual consolidation, compare decisions, findings, test evidence, limitations, dates and authority; retain originals until a concrete disposition is approved.

## 9. Owner Review Required

- Any active WP3, Windows Runner, P5 authorization, paid-readiness or evaluation blocker file.
- EV-01 artifacts, UNKNOWN/HELD state, close-out evidence and retention duration.
- `tmp/` artifacts with uncertain test, fixture, operational or audit use.
- Files with unclear source/test/script/deployment consumers or external GitHub links.
- Conflicting dated statements about completion, readiness, authorization or policy.
- Whether published URLs must remain stable and whether bilingual shortened guides/catalogs must retain full coverage.
- Concrete Phase 2 file groups and exact permitted operations.

## 10. Consolidation Opportunities

| Group | Possible canonical summary | Retain and risks |
|---|---|---|
| Phase 1 | Concise completion page linked to frozen closure | Preserve PASS WITH LIMITATIONS, gaps, evidence and no-later-stage authorization |
| Phase 2 | Concise completion page | Preserve accepted scope and distinct findings; nested `tmp/` evidence may support reproduction |
| UI V1.2/V1.2.1 | Completion and guide coverage summary | Preserve version decisions and bilingual evidence; verify current UI |
| Copilot V1.1/V1.2 | Implementation summary | Clearly separate offline implementation from live Generation; retain security review |
| WP1/WP2 | Completion summaries with evidence links | Retain test scope, count identities, limitations and native verification qualification |
| Active P5/WP3 | No consolidation authorized | Active records are excluded; status/date conflicts must not be erased |

## 11. Proposed Target Structure

For future approved cleanup, use a small navigation structure:

```text
readme.md
docs/
  overview/
  baselines/
  implementation/
  operations/
  archive/
```

Keep runtime-consumed corpora/schemas, UI guides, fixture READMEs and operating instructions at current paths unless dependent changes are expressly authorized and verified. Use one entry route to explain purpose, architecture, accepted baselines, completed work, active work, blockers and historical evidence.

## 12. Word Count and Readability

Initial approximate whitespace word counts: English/Chinese capability catalogs 12,905/8,693; V1 feasibility plan 8,355; V1.1 implementation 6,701; V1.2 implementation 4,957; English user guide 3,618. Whitespace counts distort Chinese length. Future summaries should follow the requested length targets while detailed evidence remains linked in secondary records. No shortening is authorized here.

## 13. Reference and Dependency Risks

- `readme.md` contains image references that did not resolve at the expected relative paths.
- Some Phase 1 report links appear to use incorrect relative depth.
- Source/tests/scripts reference P5 corpora and schema, deployment allowlist, and specific `tmp/` runs, browser outputs and Windows exchange paths.
- Source-produced metric references the WP2 tradeoff specification.
- EV-01 SQLite and original exchange packages are operational evidence.
- Nested copied baselines may contain links that resolve differently from their originals.
- External links to reports and all Markdown anchors were not fully enumerated.

Before any approved move/delete, repeat a full reference, fixture, runtime, test, deployment and evidence check for that exact candidate. The initial link scan only checked path existence and did not validate every anchor.

## 14. Recommended Cleanup Sequence

1. Owner reviews this status and scope guard.
2. After Phase 2 approval, refresh Git status and inventory.
3. Select only completed work groups from section 8.
4. Verify every candidate's source/test/script/deployment references, fixture/runtime use, evidence value and active-workstream status.
5. Draft concise summaries and compare against source records for decisions, unique findings, conflicts and evidence.
6. Present concrete moves/merges/deletions and link impact for Owner review where needed.
7. Perform only approved changes; retain originals until disposition is approved.
8. Validate links and dependencies after approved path changes; inspect final diff for scope.

## 15. Estimated File Counts

The initial planning estimates for 208 human-facing files were 22 primary/current, 51 consolidation review, 79 archive review, 15 deletion candidates and 41 preserve unchanged. These rough estimates are not authorization and overlap in risk. Recalculate after refreshing the inventory and applying the active WP3 scope. Generated `tmp/` evidence was excluded and requires separate retention review.

## 16. Areas Not Verified

Native Windows WP3 verification/deployment, live Host state and Credential Manager, current deployed cloud service, external report links, all anchors, every generated binary and every historical test claim were not verified. No real API or Generation execution occurred.

## 17. Completion and Change Boundary

This document combines the initial documentation audit with the Owner's WP3 and Phase 2 scope supplement. It does not start Phase 2. No existing project document, source, test or configuration was changed; no file was moved, merged or deleted; nothing was staged, committed or pushed; no Windows Host or real API was operated.
