# Streamlit Community Cloud Compatibility Audit

**Date:** 2026-11-24 UTC  
**Scope:** Read-only inspection of the current working tree and existing deployment records. No app, API, paid workflow, or Cloud build was run.  
**Verdict:** The planning and synthetic preview code is portable with modest packaging work. The current P5 manual API workflow is **not** Cloud-ready with equivalent safety and output guarantees. Credential retrieval is the smallest code difference; durable state and execution authorization are the material blockers.

## 1. Executive Summary

The Streamlit entry point is `dashboard/scenario_planning_app.py`. It imports the planning backend from `src`, the bilingual UI modules, and `dashboard/copilot_view.py`. The currently displayed Copilot is an offline synthetic preview backed by `FakeProvider`; it does not invoke the Windows runner or real generation. P5 input-token counting lives in a separate request/response exchange and a Windows CLI. Real generation remains locked in `src/ai_copilot/provider.py` and requires separate authorization.

The Windows runner already separates `CredentialStore`, `Transport`, and `ExecutionStateStore` behind `ApiRunner`. Reusing its validated package, fixed endpoint, response sanitization, UUID/digest checks, and one-use state is the minimum code direction. Add a Streamlit Secrets implementation of the same credential interface only at the platform boundary; keep Windows Credential Manager locally. Streamlit may call the same runner core in-process after an explicit operator confirmation tied to the exact prepared request. Replacing the CLI `EXECUTE` prompt with a generic button or a secret being present would weaken the current contract.

Community Cloud does not guarantee persistence of locally written files [Streamlit data connection guidance](https://docs.streamlit.io/develop/concepts/connections/connecting-to-data). Therefore local SQLite on Cloud is suitable only for disposable demo runs, not authoritative duplicate protection, UNKNOWN reconciliation, paid campaign/Owner approval, or audit evidence. The requirement that local and Cloud have the same workflow, validation, and durable outputs cannot be met for P5 paid execution by a credential adapter alone. Do not enable P5 live execution on Cloud until a persistence and authorization design is explicitly approved. A synthetic, no-paid Cloud demo is achievable now, subject to data and dependency packaging.

## 2. Current Architecture

| Area | Current implementation | Implication |
|---|---|---|
| Entry point | `dashboard/scenario_planning_app.py:1594` / `main()`; root is derived from `__file__` and added to `sys.path` | Entry point can be selected directly in Community Cloud; repository-relative imports are deliberate. |
| Planning | `src.run_planning`, CSV input validation, scenario/allocation/KPI and risk modules | Business calculations are shared backend code. No Cloud fork is needed. |
| UI | `dashboard/i18n.py`, `display_metadata.py`, `user_guide/*`, `copilot_view.py` | Locale/guide files must be included in deployment source. |
| Legacy view | `data/processed/planning_snapshot.csv` and processed scenario outputs; `run_planning(DATA_ROOT, ...)` writes under `data/processed/scenario_runs` | Full source checkout has tracked processed outputs; synthetic-only deployment source does not. Legacy UI cannot provide the same output without those inputs. Existing run directory blocks overwrite. |
| Sequential view | Default JSON path `examples/planning/synthetic_demo/config.json`, resolved against repository root; `run_csv_planning` writes to `tmp/planning_upgrade_runs` | Works with included fixture and writable runtime directory. User can enter other server-side paths, so deployment content is the available scope. |
| CSV upload | Bytes retained in `st.session_state`; input staging uses `TemporaryDirectory` under repository `tmp`; published run artifacts stay under `tmp/planning_upgrade_runs` | Input staging is cleaned; published outputs depend on the Cloud instance lifetime. Session State only holds paths and upload bytes for the live WebSocket session. |
| Copilot UI | `SyntheticHarness` creates temporary run from pinned fixture; `FakeProvider` renders validated preview | No live P5 count/generation entry in current Streamlit UI. `Timer` closes the temporary trusted Context after roughly 305 seconds. |
| P5 count | `src/ai_copilot/windows_runner_exchange.py` prepares/collects packages; `p5_token_count_orchestrator.py` tracks one request/case; Windows host CLI performs actual count | Exchange and CLI are outside the Streamlit presentation path. |
| Generation | `src/ai_copilot/provider.py` has real-dispatch lock and separate transport guard; campaign, Ledger, approval, response contract, archive enforce additional gates | Cloud credential availability does not authorize generation. |

`st.session_state` holds locale, workspace, uploaded bytes and mappings, published run path, comparison/investigation selections, Copilot harness/context/timer/results, and approval reference. A browser reload resets Session State, per [Streamlit documentation](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.session_state); a surviving server file is not equivalent to a surviving trusted Context or authorization. The current app reads `COPILOT_LOCAL_OWNER_MODE`, `STREAMLIT_SHARING_MODE`, `COPILOT_LEDGER_PATH`, `COPILOT_OFFLINE_TEST_SNAPSHOT`; Owner verifier reads `COPILOT_OWNER_SALT_HEX` and `COPILOT_OWNER_SCRYPT_HEX`. The P5 exchange reads `P5_WINDOWS_RUNNER_EXCHANGE_PATH`; Windows CLI state uses `LOCALAPPDATA`. No `st.secrets` use was found in current source. `local_owner_gate()` is explicitly loopback-only and disabled when sharing mode is set, so the existing Owner UI is unavailable on Cloud by design.

## 3. Streamlit Cloud Target Architecture

For the already approved synthetic demo: deploy the **same** Streamlit entry point, backend modules, fixtures, validation, and Fake Provider. Package direct Python dependencies and required fixture/locale/schema files. Use instance-local `tmp` only for reconstructable runs and offer output downloads while the session and instance remain live.

For any later authorized P5 count workflow: keep the exact request builder, `validate_request_package()`, `ApiRunner.execute()`, fixed `UrllibTransport`, response package format, P5 collection, and evidence gate shared. Provide platform-specific adapters only for credential retrieval and UI/CLI confirmation/transport handoff. Windows host CLI can remain a local operator interface; Cloud Streamlit must invoke the same core in-process because it has no access to the user's Windows Credential Manager or `docker cp`. The core's state and P5 workflow stores must have persistence with equivalent crash recovery and duplicate protection. That storage decision is outside this audit and cannot be silently substituted with `st.session_state` or ephemeral SQLite.

No AWS, Azure, GCP, PostgreSQL, Redis, or enterprise platform is needed for the synthetic demo. Such infrastructure is not recommended here. A later paid Cloud execution design requires an explicit durable-state decision and separate approval.

## 4. Local vs Cloud Differences

| Concern | Local | Community Cloud | Minimum treatment |
|---|---|---|---|
| OpenAI key | Windows Generic Credential `SupplyChainCopilot/OpenAI` | App Secrets, read through `st.secrets` | Both implement runner `CredentialStore.get_api_key()`; never put key in request package, URL, logs, or repository. |
| Operator surface | CLI displays case/UUID/model/payload digest/destination and requires `EXECUTE` | Streamlit UI | Explicit per-request confirmation of same metadata; confirm before dispatch, never from secret presence or session flag alone. |
| Request transport | Docker copy between container exchange and Windows host | Same-process package bytes/files | Preserve package validation and collection checks; omit only file-copy mechanics. |
| Runtime data | Local filesystem survives process restart if retained | Local writes may disappear on restart/redeploy | Reconstruct demo runs; block durable workflows until persistence decision. |
| OS | Windows host runner, Linux/container project | Linux | Do not import Windows APIs in Cloud credential adapter. Current runner imports `ctypes` safely; Windows API is called only by its credential class. |
| Python/packages | Local versions may differ | Cloud selectable Python; default currently 3.12 | Pin/test a supported version and all direct dependencies. [Cloud deployment docs](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy). |

## 5. Credential Provider Design

Keep the existing `CredentialStore` protocol in `tools/windows_api_runner/api_runner.py`. `WindowsCredentialManager` remains the local implementation. A small Cloud adapter reads one named value from `st.secrets` at execution time, returns it to the shared runner core, and emits only a safe missing/invalid error. Choose adapter at the application composition boundary, not inside business rules or request serialization. The caller must not cache, display, persist, or send key bytes to the browser; `ApiRunner` already checks that the key is absent from the package and sanitizes the response. Do not infer authorization from key availability.

Cloud Secrets are configured in the app settings, outside Git. The official mechanism exposes them through `st.secrets` [Streamlit Secrets management](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management). The repository `.gitignore` currently excludes `/tmp/`, caches, and virtualenvs, but does **not** explicitly exclude `.streamlit/secrets.toml`, `.env`, or key files. Add those ignores only in a separately authorized implementation; inspect tracked files and history before publishing any source. Never copy the local Windows credential into this audit.

## 6. API Runner Integration Changes

1. Reuse `validate_request_package()` and `ApiRunner.execute()` unchanged in meaning. Their current contracts include strict fields, UUID, canonical SHA-256 payload digest, P5 brief/request/projection/manifest digests, fixed `input_token_count` operation/model/URL, credential rejection in payload, bounded packages/responses, safe response sanitization, unique request ID and case/run/operation/payload, no automatic redispatch, and `UNKNOWN` on uncertain transport/persistence.
2. Extract or expose a platform-neutral invocation that accepts a validated package, credential provider, durable execution store, explicit one-time confirmation, and response destination. Keep `_confirm_prompt()`, Windows path checks, `LOCALAPPDATA`, and `docker cp` instructions in Windows-only CLI/handoff code. `UrllibTransport` is already platform neutral; no OpenAI SDK is required for token count.
3. Wire Streamlit only after the P5 orchestrator prepares the **same** exact package. Show request metadata and require an operator action tied to that UUID/digest. Execute once through shared core and collect the same response package with the existing `WindowsHostTokenCountExchange` and `require_exact_token_count()` checks. Do not bypass `P5TokenCountOrchestrator` unresolved/UNKNOWN state or the evidence gate. A browser rerun/retry must not create a second dispatch.
4. Preserve separate, stricter generation gates in `provider.py`, `eight_call_campaign.py`, `approval.py`, `ledger.py`, `response_contract.py`, and `evaluation_archive.py`. The current Streamlit app does not implement a live P5 UI. Adding one, altering Owner approval semantics, or unlocking generation requires separate authorization and is not part of deployment packaging.

The current runner `ExecutionStateStore` writes SQLite before dispatch and the P5 orchestrator writes another SQLite database beside the exchange. Even if Streamlit invokes the same core, Cloud instance replacement can lose both, reopening duplicate risk. This is a hard blocker for equivalent P5 behavior.

## 7. Persistence and Filesystem Risks

| Artifact | Current location/owner | Classification | Cloud lifecycle assessment |
|---|---|---|---|
| Pinned synthetic fixture, templates, locales, schema/corpus | `examples/planning/synthetic_demo`, `examples/planning/templates`, `dashboard/locales`, docs/P5 schemas | Reconstructable demo data | Safe as reviewed deployment source; source inclusion is required. |
| Raw DataCo and tokenized logs, derived processed outputs | `data/raw` (~183 MB), `data/processed` (~11 MB) | Source/demo reference data; derived outputs reconstructable only with source and approved pipeline | Existing deployment inventory excludes them. Do not place raw or derived DataCo data in a public demo without the already documented source decision. Synthetic-only source will not show identical Legacy output. |
| Upload staging and `SyntheticHarness` Run | OS temp or repository `tmp` | Temporary execution data | Instance-local is sufficient only while active; upload staging is cleaned, Context expires. |
| Sequential published Runs, manifests, CSV downloads | `tmp/planning_upgrade_runs`; `data/processed/scenario_runs` for Legacy | User-generated data / reproducible outputs | May disappear on restart; keep output download path visible and do not promise durable history. Paths in Session State may become stale. |
| Windows runner executions | `%LOCALAPPDATA%/SupplyChainCopilot/runner_state.sqlite3` | Workflow state / duplicate protection | No Cloud equivalent yet; ephemeral SQLite is insufficient for live calls. |
| P5 count workflow and request/response packages | exchange root (`P5_WINDOWS_RUNNER_EXCHANGE_PATH` or repo `tmp/windows_runner_exchange`), `.p5_token_count_workflow.sqlite3`, `requests/`, `responses/` | Workflow state and audit/evidence data | Must survive restart, remain consistent, and reject duplicate/UNKNOWN resubmission. Current Cloud filesystem cannot guarantee this. |
| Owner approval + identity marker; execution Ledger; eight-case campaign | Caller-provisioned SQLite path (`COPILOT_LEDGER_PATH` in local preview), adjacent `.identity` marker | Workflow state / authorization / spend evidence | Authoritative state. Do not provision, migrate, or replace for Cloud as a routine deployment change. |
| Generation evaluation archive | Caller-provisioned SQLite path, records and raw/parsed response | Audit/evidence data | Must remain durable and verifiable; Cloud local storage is insufficient. |
| Browser acceptance profile `.db` and numerous `tmp` files | Ignored `tmp` (~1.9 GB locally) | Test/runtime artifacts | Not app databases; keep excluded from deployment. |

No application SQLite database was found checked into the tracked source. The SQLite paths above are runtime/caller-provisioned. Existing `tmp` browser profile databases are test artifacts. A [Streamlit reboot](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app/reboot-your-app) can replace a running app; [local file persistence is not guaranteed](https://docs.streamlit.io/develop/concepts/connections/connecting-to-data). Resource limits also make the full raw-data checkout and 1.9 GB local `tmp` unsuitable as a default demo bundle [Cloud limits](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app).

## 8. Required Changes — prioritized by necessity

| Priority | Change | Necessity |
|---|---|---|
| P0 | Decide deployment content and output contract: synthetic-only demo vs full local DataCo/Legacy views. Use the existing approved synthetic deployment inventory; do not claim parity for absent data. | Required before declaring local/Cloud output parity. |
| P0 | Create a direct-dependency manifest for the deployed source and test selected Python version. Current checkout has no root `requirements.txt`, `pyproject.toml`, `packages.txt`, or `.streamlit/config.toml`; code uses Streamlit, Pandas, NumPy, optional Plotly, and `jsonschema` through Brief/response modules. | Required for reproducible Cloud imports. `packages.txt` is not currently justified. [Cloud dependency docs](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies). |
| P0 for live P5 | Approve a durable workflow/runner-state and evidence design with crash recovery and one-use semantics, plus a Cloud operator authorization mechanism. Keep P5 locked until complete. | Hard blocker; credential adapter alone does not satisfy safety parity. |
| P1 for live P5 | Implement `st.secrets` credential adapter behind existing `CredentialStore`; reuse `ApiRunner` and P5 collector, replacing Windows CLI/file-copy boundary only. | Minimum code change for cross-platform API execution after P0. |
| P1 | Ignore local secrets files explicitly; verify exact deployment tree and source permissions before publishing. | Prevent accidental credential/data inclusion. |
| P2 | Verify Cloud browser, upload/download, language rendering, session restart, and safe failure behavior with synthetic fixtures; compare deterministic outputs to local using same fixture/config/version. | Acceptance validation, not new business logic. |

## 9. Deployment Readiness Checklist

- [x] Entry point identified: `dashboard/scenario_planning_app.py`.
- [x] Planning/preview code is repository-relative and synthetic fixture exists.
- [ ] Current checkout has a deployable dependency manifest and selected/tested Python version. Historical isolated deployment source reported Python 3.12.16 with Streamlit 1.56.0, Pandas 2.3.3, NumPy 2.2.6, Plotly 6.5.2; it is a separate snapshot and does not certify this working tree or P5. Include `jsonschema` if the current Copilot path is packaged.
- [ ] Confirm deployment source includes exact source, fixtures, locales, guide, and schemas required by the current app, while excluding raw DataCo/logs, `tmp`, evidence, and credentials.
- [ ] Explicit `.gitignore` coverage for `.streamlit/secrets.toml` and local secret files; no secret committed or printed.
- [ ] Cloud Secrets configured and credential adapter implemented; no key access performed in this audit.
- [ ] Shared P5 runner integrated with equivalent manual confirmation and durable state. **Blocked / not authorized.**
- [ ] Cloud build, browser, restart, output parity, and filesystem behavior verified. Not run in this audit.
- [ ] Actual Cloud app existence/status verified. Existing `docs/deployment/COMMUNITY_CLOUD_DEPLOYMENT.md` reports a separate private synthetic-only repository pushed, with Cloud OAuth/deployment pending at that record's date; no live status was checked here.

## 10. Recommended Implementation Sequence

1. Freeze a precise synthetic-demo parity target: same fixture, config, backend, validation, and outputs on local and Cloud. Treat Legacy/DataCo screens as unavailable if excluded by the approved deployment inventory; document that scope honestly.
2. In a separately authorized stage, package current app dependencies and non-secret assets; select/test Cloud Python, improve secret ignores, and run offline local regression on the deployment tree. Keep P5 live paths disabled.
3. Decide whether Cloud is intended to execute **only** the synthetic preview or also live P5 token count. If live P5 is required, obtain approval for durable workflow/evidence persistence and equivalent human authorization before implementation. Do not migrate Ledger/Owner Approval or unlock generation as a side effect.
4. After that decision, add the Cloud credential adapter and in-process runner invocation around the existing package/runner/collector. Test fake transport duplicate, crash/UNKNOWN, digest, evidence, and manual-confirmation paths on both platforms. Only later seek separate authorization for any real call or generation.
5. Validate Cloud deployment and compare exact deterministic outputs using the same source and data; check restart behavior explicitly. Deployment itself requires a separate request.

## 11. Read-only Confirmation and Audit Evidence

**No existing source code, tests, configuration, documentation, Git history, or runtime data was modified.** The only file created is this requested report at `tmp/STREAMLIT_CLOUD_COMPATIBILITY_AUDIT.md`. No Windows Credential Manager access, API key retrieval, real API request, generation, paid campaign, Real Provider unlock, Ledger/Owner Approval mutation, deployment, or Cloud resource creation occurred. Existing uncommitted P5/UI changes were present before this audit and were left untouched.

**Files inspected:** `AGENTS.md`, `.gitignore`, `readme.md`; `dashboard/scenario_planning_app.py`, `copilot_view.py`, `i18n.py`, `display_metadata.py`; `src/run_planning.py`, `synthetic_context.py`, relevant `src/ai_brief/*` and `src/ai_copilot/*` modules; `tools/windows_api_runner/api_runner.py` and README; deployment inventory/source/status records and P5 readiness records. Repository file listings, tracked file list, runtime SQLite filenames, sizes, and Git status were read without opening credential stores or runtime database contents.

**Files changed:** none. **Files created:** this report only. **Tests performed:** read-only static inspection and comparison with official Streamlit Community Cloud documentation; no app/test execution because those paths can write runtime state. **Test results:** entry point, dependencies, state paths, and current P5 integration identified; Cloud compatibility remains unverified by execution. **Outputs generated:** this report. **Known issues:** current checkout lacks dependency manifest, current Cloud deployment state was not queried, no runtime parity or restart test was run, and live P5 state persistence/authorization are unresolved.
