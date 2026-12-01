# Demo Repository Release Report

Date: 2026-11-30 UTC. **Result: DEMO REPOSITORY UPDATE SUCCESSFUL.** Scope was the existing private Demo Repository only. No Streamlit Community Cloud deployment, App setting/Secret change, or real AI API request occurred.

## Fixed source and destination

| Item | Verified value |
| --- | --- |
| Original repository source | `main` / `81ed8e24a4b0ff2a248f0858b9545bed54aa51f1`; local HEAD, local `origin/main`, and the previously checked live public remote matched before release |
| Original worktree | 22 modified tracked entries and 59 untracked entries before and after; no existing source file changed |
| Accepted package | `tmp/cloud_release_candidate_20261130_lPxXy5/package/` with 74 payload files and one release manifest |
| Source manifest SHA-256 | `32532c482792680d7df01bac24a36c8d10a76406dabb978a0c8f9797f7596252` |
| Destination | Private `rsm-chl307/SupplyChain-Control-Tower-Demo`, `main` |
| Previous remote HEAD | `281ac77ba0745c1ebea041fc8f347ade07b8b6b2`; rechecked before staging and just before commit |
| New remote HEAD | `9dac92027e5e93f115ea4c68e2a8c1e7f23c8941` |
| Commit message | `release: publish verified 74-file synthetic-only cloud candidate` |

The package manifest contains 74 unique paths and hashes; every payload byte matches the fixed source commit and the accepted package. The release staging at `tmp/demo_release_staging_20261130_meaZeb/payload/` contains exactly those 74 files plus a byte-identical `CLOUD_RELEASE_MANIFEST.json`. Staging and package both have manifest SHA-256 `32532c482792680d7df01bac24a36c8d10a76406dabb978a0c8f9797f7596252`. No uncommitted source bytes entered the Demo checkout.

## File necessity and dependency review

The complete per-file review below records path, class, purpose, startup import closure, import/reference, and omission impact. A path in class E was retained because the Owner specified the accepted 74-file package unchanged; classification did not alter payload bytes. The existing Stage 7/8 package import closure, no-key AppTest, synthetic Planning run, WP1/WP2 comparison and Python 3.12 health test support the retained file set. No required import or dynamically loaded resource was found missing.

## 74-file necessity review

Source: committed 74-file package. This is a per-path retention review, not a new allowlist.
`Startup` is based on the static import closure of the Streamlit entry point; resources are also loaded dynamically.
All 74 paths are retained exactly as accepted. `dashboard/copilot_locale.py` has no package import/reference and is optional for current runtime; it remains because this release must preserve the approved 74-file package.

| Path | Class | Purpose | Startup | Import / reference | Can omit without feature loss? |
| --- | --- | --- | --- | --- | --- |
| `.gitignore` | D Configuration / Dependency Required | release-source ignore policy | No / resource | Git release source | runtime yes; release-source hygiene no |
| `.streamlit/config.toml` | D Configuration / Dependency Required | Streamlit upload/message limits | No / resource | Streamlit runtime | no for approved upload/message limits |
| `dashboard/cloud_paths.py` | C UI / User Experience Required | packaged synthetic config and safe Run paths | Yes | `dashboard/scenario_planning_app.py` | core calculations may run; accepted UI no |
| `dashboard/copilot_locale.py` | E Optional / Unnecessary | unused Copilot locale selector helper | No / resource | reviewed feature import or package boundary | yes for current runtime; retained to preserve approved 74-file package |
| `dashboard/copilot_view.py` | C UI / User Experience Required | Fake/default Copilot view | Yes | `dashboard/scenario_planning_app.py` | core calculations may run; accepted UI no |
| `dashboard/display_metadata.py` | C UI / User Experience Required | business labels and help text | Yes | `dashboard/scenario_planning_app.py` | core calculations may run; accepted UI no |
| `dashboard/i18n.py` | C UI / User Experience Required | UI localization loader | Yes | `dashboard/copilot_locale.py`, `dashboard/copilot_view.py`, `dashboard/display_metadata.py` (+more) | core calculations may run; accepted UI no |
| `dashboard/locales/en.json` | C UI / User Experience Required | English/Traditional Chinese UI or guide resource | No / resource | `dashboard/i18n.py` | core calculations yes; accepted bilingual UI no |
| `dashboard/locales/zh-TW.json` | C UI / User Experience Required | English/Traditional Chinese UI or guide resource | No / resource | `dashboard/i18n.py` | core calculations yes; accepted bilingual UI no |
| `dashboard/scenario_planning_app.py` | A Runtime Required | Streamlit entry point and Planning/WP1/WP2 UI | Yes | `src/comparison_io.py` | no |
| `dashboard/user_guide/__init__.py` | C UI / User Experience Required | guide package boundary | Yes | `dashboard/scenario_planning_app.py`, `dashboard/user_guide/guide_content.py` | no for validated guide imports |
| `dashboard/user_guide/guide_content.py` | C UI / User Experience Required | guide content loading | Yes | `dashboard/scenario_planning_app.py` | core calculations may run; accepted UI no |
| `dashboard/user_guide/guide_navigation.py` | C UI / User Experience Required | guide navigation | Yes | `dashboard/scenario_planning_app.py`, `dashboard/user_guide/guide_content.py` | core calculations may run; accepted UI no |
| `dashboard/user_guide/locales/en.md` | C UI / User Experience Required | English/Traditional Chinese UI or guide resource | No / resource | `dashboard/user_guide/guide_content.py` | core calculations yes; accepted bilingual UI no |
| `dashboard/user_guide/locales/zh-TW.md` | C UI / User Experience Required | English/Traditional Chinese UI or guide resource | No / resource | `dashboard/user_guide/guide_content.py` | core calculations yes; accepted bilingual UI no |
| `docs/02_Risk_Dictionary.md` | C UI / User Experience Required | reviewed Copilot business context document | No / resource | `src/ai_copilot/cloud_knowledge.py` | Planning yes; approved Copilot context no |
| `docs/04_KPI_Definition.md` | C UI / User Experience Required | reviewed Copilot business context document | No / resource | `src/ai_copilot/cloud_knowledge.py` | Planning yes; approved Copilot context no |
| `docs/06_Service_Risk_Definition.md` | C UI / User Experience Required | reviewed Copilot business context document | No / resource | `src/ai_copilot/cloud_knowledge.py` | Planning yes; approved Copilot context no |
| `docs/PRODUCT_CAPABILITY_CATALOG_EN.md` | C UI / User Experience Required | reviewed Copilot business context document | No / resource | `src/ai_copilot/cloud_knowledge.py` | Planning yes; approved Copilot context no |
| `examples/planning/synthetic_demo/config.json` | B Core Feature Required | approved synthetic configuration/input fixture | No / resource | packaged synthetic `config.json` / Planning loader | no for packaged synthetic Run |
| `examples/planning/synthetic_demo/demand.csv` | B Core Feature Required | approved synthetic configuration/input fixture | No / resource | packaged synthetic `config.json` / Planning loader | no for packaged synthetic Run |
| `examples/planning/synthetic_demo/external_receipts.csv` | B Core Feature Required | approved synthetic configuration/input fixture | No / resource | packaged synthetic `config.json` / Planning loader | no for packaged synthetic Run |
| `examples/planning/synthetic_demo/initial_inventory.csv` | B Core Feature Required | approved synthetic configuration/input fixture | No / resource | packaged synthetic `config.json` / Planning loader | no for packaged synthetic Run |
| `examples/planning/synthetic_demo/plants.csv` | B Core Feature Required | approved synthetic configuration/input fixture | No / resource | packaged synthetic `config.json` / Planning loader | no for packaged synthetic Run |
| `examples/planning/synthetic_demo/product_plant_mapping.csv` | B Core Feature Required | approved synthetic configuration/input fixture | No / resource | packaged synthetic `config.json` / Planning loader | no for packaged synthetic Run |
| `examples/planning/synthetic_demo/products.csv` | B Core Feature Required | approved synthetic configuration/input fixture | No / resource | packaged synthetic `config.json` / Planning loader | no for packaged synthetic Run |
| `examples/planning/synthetic_demo/weekly_capacity.csv` | B Core Feature Required | approved synthetic configuration/input fixture | No / resource | packaged synthetic `config.json` / Planning loader | no for packaged synthetic Run |
| `examples/planning/synthetic_demo/workload_factors.csv` | B Core Feature Required | approved synthetic configuration/input fixture | No / resource | packaged synthetic `config.json` / Planning loader | no for packaged synthetic Run |
| `examples/planning/templates/demand.csv` | C UI / User Experience Required | downloadable CSV upload template | No / resource | `dashboard/scenario_planning_app.py` (dynamic template path) | synthetic JSON yes; accepted CSV upload flow no |
| `examples/planning/templates/external_receipts.csv` | C UI / User Experience Required | downloadable CSV upload template | No / resource | `dashboard/scenario_planning_app.py` (dynamic template path) | synthetic JSON yes; accepted CSV upload flow no |
| `examples/planning/templates/initial_inventory.csv` | C UI / User Experience Required | downloadable CSV upload template | No / resource | `dashboard/scenario_planning_app.py` (dynamic template path) | synthetic JSON yes; accepted CSV upload flow no |
| `examples/planning/templates/opening_backlog.csv` | C UI / User Experience Required | downloadable CSV upload template | No / resource | `dashboard/scenario_planning_app.py` (dynamic template path) | synthetic JSON yes; accepted CSV upload flow no |
| `examples/planning/templates/plants.csv` | C UI / User Experience Required | downloadable CSV upload template | No / resource | `dashboard/scenario_planning_app.py` (dynamic template path) | synthetic JSON yes; accepted CSV upload flow no |
| `examples/planning/templates/product_plant_mapping.csv` | C UI / User Experience Required | downloadable CSV upload template | No / resource | `dashboard/scenario_planning_app.py` (dynamic template path) | synthetic JSON yes; accepted CSV upload flow no |
| `examples/planning/templates/products.csv` | C UI / User Experience Required | downloadable CSV upload template | No / resource | `dashboard/scenario_planning_app.py` (dynamic template path) | synthetic JSON yes; accepted CSV upload flow no |
| `examples/planning/templates/weekly_capacity.csv` | C UI / User Experience Required | downloadable CSV upload template | No / resource | `dashboard/scenario_planning_app.py` (dynamic template path) | synthetic JSON yes; accepted CSV upload flow no |
| `examples/planning/templates/workload_factors.csv` | C UI / User Experience Required | downloadable CSV upload template | No / resource | `dashboard/scenario_planning_app.py` (dynamic template path) | synthetic JSON yes; accepted CSV upload flow no |
| `requirements.txt` | D Configuration / Dependency Required | pinned runtime dependencies | No / resource | Cloud dependency installer | no for clean dependency installation |
| `src/ai_brief/__init__.py` | C UI / User Experience Required | synthetic decision brief __init__ | Yes | `dashboard/copilot_view.py`, `src/ai_brief/builder.py`, `src/ai_brief/preview.py` (+more) | Planning yes; accepted Copilot preview no |
| `src/ai_brief/adapter.py` | C UI / User Experience Required | synthetic decision brief adapter | Yes | `src/ai_brief/builder.py`, `src/ai_brief/workflow.py` | Planning yes; accepted Copilot preview no |
| `src/ai_brief/builder.py` | C UI / User Experience Required | synthetic decision brief builder | Yes | `src/ai_brief/validation.py`, `src/ai_brief/workflow.py` | Planning yes; accepted Copilot preview no |
| `src/ai_brief/contract.py` | C UI / User Experience Required | synthetic decision brief contract | Yes | `src/ai_brief/builder.py`, `src/ai_brief/preview.py`, `src/ai_brief/validation.py` (+more) | Planning yes; accepted Copilot preview no |
| `src/ai_brief/preview.py` | C UI / User Experience Required | synthetic decision brief preview | Yes | `src/ai_brief/workflow.py` | Planning yes; accepted Copilot preview no |
| `src/ai_brief/validation.py` | C UI / User Experience Required | synthetic decision brief validation | Yes | `src/ai_brief/preview.py`, `src/ai_brief/workflow.py`, `src/ai_copilot/cloud_ai_service.py` (+more) | Planning yes; accepted Copilot preview no |
| `src/ai_brief/workflow.py` | C UI / User Experience Required | synthetic decision brief workflow | Yes | `dashboard/copilot_view.py` | Planning yes; accepted Copilot preview no |
| `src/ai_copilot/__init__.py` | C UI / User Experience Required | Cloud-safe Copilot __init__ | Yes | `dashboard/copilot_view.py`, `src/ai_copilot/cloud_ai_service.py`, `src/ai_copilot/cloud_question.py` (+more) | Planning yes; accepted Copilot view no |
| `src/ai_copilot/cloud_access.py` | C UI / User Experience Required | Cloud-safe Copilot cloud_access | Yes | `dashboard/copilot_view.py`, `src/ai_copilot/cloud_ai_service.py` | Planning yes; accepted Copilot view no |
| `src/ai_copilot/cloud_ai_service.py` | C UI / User Experience Required | Cloud-safe Copilot cloud_ai_service | Yes | `dashboard/copilot_view.py` | Planning yes; accepted Copilot view no |
| `src/ai_copilot/cloud_knowledge.py` | C UI / User Experience Required | Cloud-safe Copilot cloud_knowledge | Yes | `src/ai_copilot/cloud_question.py` | Planning yes; accepted Copilot view no |
| `src/ai_copilot/cloud_question.py` | C UI / User Experience Required | Cloud-safe Copilot cloud_question | Yes | `dashboard/copilot_view.py`, `src/ai_copilot/cloud_ai_service.py` | Planning yes; accepted Copilot view no |
| `src/ai_copilot/credential_provider.py` | C UI / User Experience Required | Cloud-safe Copilot credential_provider | Yes | `dashboard/copilot_view.py`, `src/ai_copilot/cloud_question.py` | Planning yes; accepted Copilot view no |
| `src/ai_copilot/provider_base.py` | C UI / User Experience Required | Cloud-safe Copilot provider_base | Yes | `dashboard/copilot_view.py`, `src/ai_copilot/cloud_ai_service.py`, `src/ai_copilot/cloud_question.py` | Planning yes; accepted Copilot view no |
| `src/ai_copilot/response_contract.py` | C UI / User Experience Required | Cloud-safe Copilot response_contract | Yes | `src/ai_copilot/cloud_ai_service.py`, `src/ai_copilot/provider_base.py` | Planning yes; accepted Copilot view no |
| `src/allocation_engine.py` | B Core Feature Required | single-pool capacity allocation | Yes | `src/allocation_manager.py`, `src/sequential_planner.py` | no for validated Planning/WP1/WP2 |
| `src/allocation_manager.py` | B Core Feature Required | allocation orchestration | Yes | `src/run_planning.py` | no for validated Planning/WP1/WP2 |
| `src/allocation_validator.py` | B Core Feature Required | allocation rule validation | Yes | `src/allocation_engine.py`, `src/allocation_manager.py`, `src/kpi_engine.py` (+more) | no for validated Planning/WP1/WP2 |
| `src/comparison_io.py` | B Core Feature Required | WP2 published-result loading and CSV export | Yes | `dashboard/scenario_planning_app.py` | no for validated Planning/WP1/WP2 |
| `src/csv_planning_inputs.py` | B Core Feature Required | CSV input validation and mapping | Yes | `dashboard/scenario_planning_app.py`, `src/run_planning.py` | no for validated Planning/WP1/WP2 |
| `src/demand_preparation.py` | B Core Feature Required | qualified demand preparation | Yes | `src/csv_planning_inputs.py`, `src/run_planning.py` | no for validated Planning/WP1/WP2 |
| `src/inventory_engine.py` | B Core Feature Required | inventory and backlog transitions | Yes | `src/sequential_planner.py` | no for validated Planning/WP1/WP2 |
| `src/kpi_engine.py` | B Core Feature Required | service and utilization KPIs | Yes | `src/performance_manager.py`, `src/run_planning.py`, `src/scenario_comparison.py` | no for validated Planning/WP1/WP2 |
| `src/performance_evaluator.py` | B Core Feature Required | performance status evaluation | Yes | `src/performance_manager.py` | no for validated Planning/WP1/WP2 |
| `src/performance_manager.py` | B Core Feature Required | KPI evaluation orchestration | Yes | `src/run_planning.py` | no for validated Planning/WP1/WP2 |
| `src/planning_inputs.py` | B Core Feature Required | canonical planning input contract | Yes | `dashboard/scenario_planning_app.py`, `src/allocation_engine.py`, `src/csv_planning_inputs.py` (+more) | no for validated Planning/WP1/WP2 |
| `src/planning_pipeline.py` | B Core Feature Required | horizon planning pipeline | Yes | `src/run_planning.py` | no for validated Planning/WP1/WP2 |
| `src/planning_risk.py` | B Core Feature Required | risk indicators and WP1 investigation | Yes | `dashboard/scenario_planning_app.py`, `src/ai_brief/adapter.py`, `src/ai_brief/builder.py` | no for validated Planning/WP1/WP2 |
| `src/planning_snapshot.py` | B Core Feature Required | planning snapshot construction | Yes | `src/planning_pipeline.py` | no for validated Planning/WP1/WP2 |
| `src/run_planning.py` | B Core Feature Required | planning command and CSV entrypoints | Yes | `dashboard/scenario_planning_app.py`, `src/synthetic_context.py` | no for validated Planning/WP1/WP2 |
| `src/scenario_comparison.py` | B Core Feature Required | WP2 scenario trade-off calculations | Yes | `dashboard/scenario_planning_app.py`, `src/ai_brief/adapter.py`, `src/ai_brief/workflow.py` (+more) | no for validated Planning/WP1/WP2 |
| `src/scenario_generator.py` | B Core Feature Required | scenario input generation | Yes | `src/allocation_validator.py`, `src/run_planning.py` | no for validated Planning/WP1/WP2 |
| `src/sequential_planner.py` | B Core Feature Required | continuous-week planning execution | Yes | `src/run_planning.py` | no for validated Planning/WP1/WP2 |
| `src/sequential_validator.py` | B Core Feature Required | sequential planning validation | Yes | `src/run_planning.py` | no for validated Planning/WP1/WP2 |
| `src/synthetic_context.py` | B Core Feature Required | synthetic Copilot context and fixture binding | Yes | `dashboard/copilot_view.py`, `src/ai_brief/adapter.py`, `src/ai_brief/workflow.py` | no for validated Planning/WP1/WP2 |
| `src/workload_model.py` | B Core Feature Required | workload factor and capacity calculations | Yes | `src/csv_planning_inputs.py`, `src/run_planning.py`, `src/sequential_planner.py` | no for validated Planning/WP1/WP2 |


## Old versus new Demo repository

The previous remote tree had 56 tracked files: 55 old payload files and `DEPLOYMENT_SOURCE_MANIFEST.json`. Its manifest SHA-256 was `ff2fc02e6cbb251067824a196354dfa27026bfacbba651076432cf0a56e9f9f1`. The new tree has **74 payload files plus one manifest**, with 24 added paths (23 payload plus the new manifest), 12 updated, 5 removed (4 old payload plus old manifest), and 39 unchanged. `release_diff.json` in staging is the machine-readable comparison.

### Added (24)

- `CLOUD_RELEASE_MANIFEST.json`
- `dashboard/cloud_paths.py`
- `dashboard/copilot_locale.py`
- `dashboard/copilot_view.py`
- `docs/02_Risk_Dictionary.md`
- `docs/04_KPI_Definition.md`
- `docs/06_Service_Risk_Definition.md`
- `docs/PRODUCT_CAPABILITY_CATALOG_EN.md`
- `src/ai_brief/__init__.py`
- `src/ai_brief/adapter.py`
- `src/ai_brief/builder.py`
- `src/ai_brief/contract.py`
- `src/ai_brief/preview.py`
- `src/ai_brief/validation.py`
- `src/ai_brief/workflow.py`
- `src/ai_copilot/__init__.py`
- `src/ai_copilot/cloud_access.py`
- `src/ai_copilot/cloud_ai_service.py`
- `src/ai_copilot/cloud_knowledge.py`
- `src/ai_copilot/cloud_question.py`
- `src/ai_copilot/credential_provider.py`
- `src/ai_copilot/provider_base.py`
- `src/ai_copilot/response_contract.py`
- `src/synthetic_context.py`

### Updated (12)

- `.gitignore`
- `dashboard/locales/en.json`
- `dashboard/locales/zh-TW.json`
- `dashboard/scenario_planning_app.py`
- `dashboard/user_guide/locales/en.md`
- `dashboard/user_guide/locales/zh-TW.md`
- `requirements.txt`
- `src/allocation_manager.py`
- `src/allocation_validator.py`
- `src/performance_evaluator.py`
- `src/performance_manager.py`
- `src/run_planning.py`

### Removed (5)

- `DEPLOYMENT_SOURCE_MANIFEST.json`
- `README.md`
- `docs/planning_csv_inputs.md`
- `examples/planning/README.md`
- `tests/test_deployment_safety.py`

Removal reasons:

| Path | Reason |
| --- | --- |
| `DEPLOYMENT_SOURCE_MANIFEST.json` | Old 55-file format replaced by the accepted 74-file `CLOUD_RELEASE_MANIFEST.json`; both must not coexist. |
| `README.md` | Old repository introduction is absent from the approved release package and not referenced by the new app. |
| `docs/planning_csv_inputs.md` | Old standalone guidance is absent from the approved package; current bilingual guide and CSV templates provide the shipped user flow. No new source module references the old path. |
| `examples/planning/README.md` | Old example explanation is absent from the approved package; the synthetic config and fixture files themselves remain. No runtime reference was found. |
| `tests/test_deployment_safety.py` | Old deployment test belongs to development validation, not the production source tree; accepted package excludes tests. |

### Unchanged (39)

- `.streamlit/config.toml`
- `dashboard/display_metadata.py`
- `dashboard/i18n.py`
- `dashboard/user_guide/__init__.py`
- `dashboard/user_guide/guide_content.py`
- `dashboard/user_guide/guide_navigation.py`
- `examples/planning/synthetic_demo/config.json`
- `examples/planning/synthetic_demo/demand.csv`
- `examples/planning/synthetic_demo/external_receipts.csv`
- `examples/planning/synthetic_demo/initial_inventory.csv`
- `examples/planning/synthetic_demo/plants.csv`
- `examples/planning/synthetic_demo/product_plant_mapping.csv`
- `examples/planning/synthetic_demo/products.csv`
- `examples/planning/synthetic_demo/weekly_capacity.csv`
- `examples/planning/synthetic_demo/workload_factors.csv`
- `examples/planning/templates/demand.csv`
- `examples/planning/templates/external_receipts.csv`
- `examples/planning/templates/initial_inventory.csv`
- `examples/planning/templates/opening_backlog.csv`
- `examples/planning/templates/plants.csv`
- `examples/planning/templates/product_plant_mapping.csv`
- `examples/planning/templates/products.csv`
- `examples/planning/templates/weekly_capacity.csv`
- `examples/planning/templates/workload_factors.csv`
- `src/allocation_engine.py`
- `src/comparison_io.py`
- `src/csv_planning_inputs.py`
- `src/demand_preparation.py`
- `src/inventory_engine.py`
- `src/kpi_engine.py`
- `src/planning_inputs.py`
- `src/planning_pipeline.py`
- `src/planning_risk.py`
- `src/planning_snapshot.py`
- `src/scenario_comparison.py`
- `src/scenario_generator.py`
- `src/sequential_planner.py`
- `src/sequential_validator.py`
- `src/workload_model.py`

The final published file list is the 74-row necessity table above plus `CLOUD_RELEASE_MANIFEST.json`; it is also exactly the `files` object in the manifest. No extra tracked file remains.

## Security and pre-push gates

| Check | Result |
| --- | --- |
| P5 Dispatch/Approval/Ledger/campaign and Windows Host tools | Absent from staging and remote tree; original P5 lock remains unchanged |
| `.env`, `secrets.toml`, raw/processed DataCo data, virtual environments, caches, test files | Absent from tracked release tree |
| Credential-like value scan | Zero matching payload files for targeted API-key/token/private-key patterns; no real credential or Secret value was read, printed, or copied |
| Synthetic-only default | `AI_REAL_PROVIDER_ENABLED` defaults to false; Fake/no-key path passed the accepted package AppTest and direct synthetic run. Optional Cloud real-provider code remains dormant unless separately configured. |
| Windows independence | Only an optional lazy Windows credential branch exists in shared adapter; package starts without Windows tools or Credential Manager |
| Staging and Git index | 75 exact paths; index bytes were checked against staging; no unstaged tracked diff in Demo checkout |
| Release candidate tests | New isolated Python 3.12.16 environment, dependency check, package startup/health 200, synthetic Planning/WP1/WP2/CSV/locale checks passed; clean-source Cloud/security 40/40 and Planning 71/71 passed in the preceding Release Candidate build |

`git diff --cached --check` identified five cosmetic new-blank-line-at-EOF notices in accepted source files (`docs/04_KPI_Definition.md`, `src/allocation_manager.py`, `src/allocation_validator.py`, `src/performance_evaluator.py`, `src/performance_manager.py`). The reviewed candidate bytes were kept unchanged to preserve the manifest. No other diff-check issue or functional/security failure was found. Local ignored test outputs under the independent Demo checkout were not staged or published; the tracked tree was exactly 75 files.

## Commit, push and remote verification

The independent checkout `/tmp/sct-community-deployment` began clean on `main` at `281ac77ba0745c1ebea041fc8f347ade07b8b6b2`. Remote `main` was checked read-only twice before publication and had not moved. The 75 accepted files were copied from staging; the five obsolete paths were removed by exact path; `git add --` received exactly the 75 accepted paths. The commit used the prior Demo commit's existing author/committer identity for this one invocation, without changing Git configuration.

Commit: `9dac92027e5e93f115ea4c68e2a8c1e7f23c8941` (`release: publish verified 74-file synthetic-only cloud candidate`). A normal `git push origin main` succeeded: `281ac77..9dac920 main -> main`; no force push or history rewrite occurred. A subsequent `git fetch origin main` and live `git ls-remote` both resolved remote `main` to the new SHA. The GitHub tree API returned the same commit SHA, `truncated=false`, and exactly 75 blob paths.

The fetched `origin/main` tree was then checked against the accepted manifest: **74/74 remote payload SHA-256 values matched**, remote manifest bytes matched the original package, no missing or extra tracked path remained, and entry point, root requirements and `.streamlit/config.toml` were present. Remote manifest SHA-256: `32532c482792680d7df01bac24a36c8d10a76406dabb978a0c8f9797f7596252`. No P5 execution module, Windows Host tool or Secret file was published. The independent Demo checkout is clean at the remote SHA.

## Remaining Cloud work and limits

Streamlit Community Cloud App settings, actual deployed commit, Python version, public access, runtime logs and Browser UAT remain unverified and were not changed here. The Owner must separately decide and authorize any Cloud action. The release source includes an optional real Cloud provider path; the current Cloud App's `AI_REAL_PROVIDER_ENABLED` setting and Secrets must be reviewed by the Owner before claiming the deployed App itself is Synthetic-only. This release contains no API key and does not enable that path.

## Files inspected, changed, created, tests and outputs

Inspected the fixed package, Stage 7/8 reports, prior Release Candidate build report, current Git status, private Demo checkout/remote, all 74 paths and their references, old/new manifest, Git index, GitHub remote tree and fetched payloads. Created staging review/diff evidence and this report under the original repository's ignored `tmp/`. Changed only the independent Demo checkout's precise release paths and its Git history via the authorized commit/push. Original repository source, configuration, tests, P5 modules, pending tracked/untracked work and accepted candidate remained unchanged. Tests/results are in the preceding build report and the security/remote gates above; no new product test was needed because staging was byte-identical to the tested candidate. Generated outputs: final Demo commit and this report. Known limits are the Cloud verification items above and cosmetic EOF notices. No real AI API call, Secret read, Cloud deployment, or Cloud setting change occurred.
