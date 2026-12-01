# 74-file necessity review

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
