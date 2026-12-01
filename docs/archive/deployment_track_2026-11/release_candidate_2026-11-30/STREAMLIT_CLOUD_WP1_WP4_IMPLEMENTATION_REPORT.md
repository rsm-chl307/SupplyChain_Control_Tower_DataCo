# Streamlit Community Cloud WP1–WP4 Implementation Report

**Date:** 2026-11-24 UTC  
**Repository:** `/workspace/SupplyChain_Control_Tower_DataCo`, `main`, HEAD `be425671b27918788dfcec0d39b2d221158cfef7`  
**Overall verdict: NOT READY** for a synthetic-only deployment source. WP1's UI correction passed, but its package-content gate failed. Per the requested stage order, WP2–WP4 were not started.

## Baseline and parallel-work boundary

At start, the working tree was not clean. It already contained uncommitted UI/locale/guide work, Cloud preparation files, modified P5 Provider/Campaign/Quality files, new P5 serializer/orchestrator/evidence/UNKNOWN workflow files and tests, plus cache and documentation changes. The earlier [deployment preparation report](STREAMLIT_CLOUD_DEPLOYMENT_PREPARATION_REPORT.md) was used as the baseline. No branch switch, checkout, reset, clean, merge, commit, push, or deployment occurred.

The P5 UNKNOWN Reconciliation work line was treated as protected. This task did not edit `src/ai_copilot/provider.py`, `eight_call_campaign.py`, `p5_token_count_orchestrator.py`, `token_count_evidence.py`, `input_token_count_payload.py`, `local_token_count_e2e.py`, Windows Runner, their tests, Ledger, Owner Approval, or Paid Campaign. The only shared App edit was a narrow UI path synchronization in `dashboard/scenario_planning_app.py`; it does not alter planning business logic or P5 execution.

## WP1 — UI Regression & Deployment Package Validation

### Finding and fix

The `Active results:` assertion failure was **an actual UI state bug**, not obsolete wording. The English locale still defines that caption. After a successful upload-based Run, `sequential_run_dir` changed but the keyed `ui_published_run_path` text input retained its prior empty value; `_sequential_views()` therefore returned before loading the newly published result. The JSON-configuration route had the same stale-path risk. Both success paths now set `ui_published_run_path` to the newly published Run directory before rendering the text input. The existing upload workflow tests passed after this two-line UI change. No scenario, allocation, KPI, validation, or data rule changed.

### Package validation and blocker

The existing allowlist builder generated `/tmp/sct-cloud-wp1-package-20261124`: **75 files, 683,559 bytes**. Path audit found no `data/`, `tmp/`, tests, notebooks, PBIX, SQLite, Secrets, or other excluded file types; every copied file matched its source bytes. Newly added P5 serializer/orchestrator/evidence/UNKNOWN files were not pulled in by directory scanning.

Content audit then found that three **existing allowlisted files already contain P5 execution runtime**:

| Allowlisted file | Evidence |
|---|---|
| `src/ai_copilot/provider.py` | `OpenAIResponsesAdapter.execute_authorized()` and the HTTP `urlopen` dispatch path. The same file also defines the Fake Provider needed by the demo. |
| `src/ai_copilot/eight_call_campaign.py` | Paid reservation, one-use claim, result and UNKNOWN workflow methods. |
| `tools/windows_api_runner/api_runner.py` | `ApiRunner`, Windows credential access, and real HTTP transport. |

This conflicts with the explicit WP2 rule that the synthetic-only deployment source exclude P5 Runtime. A path-count check alone was insufficient. The Cloud-owned builder now **fails closed before creating a directory** when the allowlist contains the P5 campaign/runner or the provider still contains `execute_authorized`. `docs/deployment/STREAMLIT_CLOUD_PREPARATION.md` now marks the deployment source BLOCKED. An attempted post-guard build returned `ValueError: Synthetic deployment allowlist contains P5 execution runtime`; no output directory was created. The earlier `/tmp` package is for local inspection only and must not be published.

### WP1 tests

| Check | PASS | FAIL/ERROR | SKIPPED | Result |
|---|---:|---:|---:|---|
| Previously failing upload test, before fix | 0 | 1 fail | 0 | Reproduced missing results caption. |
| `tests.test_dashboard_upload_workflow` after fix, Python 3.12 | 3 | 0 | 0 | PASS, including load of published results. |
| UI/User Guide/Copilot suite, Python 3.10 | 16 | 0 | 0 | PASS. |
| Same UI suite, Python 3.12 | 13 | 1 import error | 0 | Test-only `markdown_it` is absent in the existing 3.12 environment; it is not an app import. No dependency change was made to the deployment manifest for a test-only package. |
| Local 75-file package path/source audit | 1 | 0 | 0 | PASS for count, exclusions, and byte consistency. |
| Local package AppTest, Python 3.12, network blocked | 1 | 0 | 0 | PASS: Planning, Copilot Context, Brief, Fake Provider. |
| Synthetic-only package **content** gate | 0 | 1 fail | 0 | FAIL: three allowlisted files contain P5 runtime. |
| Post-guard fail-closed build | 1 | 0 | 0 | PASS: build rejected and created no directory. |
| `git diff --check` | 1 | 0 | 0 | PASS. |

Streamlit logged pre-existing `use_container_width`, widget default/Session State, and bare `ScriptRunContext` warnings. The WP1 AppTest had no exception. The Python 3.12 UI-suite import error is a test-environment gap; the P5-content failure is the deployment blocker.

**WP1 status: FAIL / BLOCKED** on the required synthetic-only package security condition. The UI regression itself is fixed and verified.

## WP2 — Synthetic-only Deployment Source

**Not started (0 tests, 0 PASS, 0 FAIL, 0 SKIPPED)** because WP1 did not pass. No standalone Git deployment source, public repository, push, or publication was created. The existing 75-file package is not an acceptable synthetic-only source while it contains the three P5 runtime files above.

The minimum conflict resolution requires coordinated source separation: move the shared request/Fake Provider code needed by the UI out of the module containing paid dispatch, then update the same local/Cloud UI import path; remove campaign and Windows runner from the deployment allowlist; confirm the Cloud adapter's lazy Windows import remains unreachable in Cloud. This would touch P5-owned `provider.py` or shared UI imports and must be reviewed with the P5 work line. This task did not implement or overwrite that refactor.

## WP3 — Cloud Runtime Simulation

**Not started (0 tests, 0 PASS, 0 FAIL, 0 SKIPPED)** because WP2 did not produce an approved deployment source. WP1 did run a limited Python 3.12 AppTest on the local inspection package with outbound `socket.connect` blocked. That is not a clean-environment install, a Cloud browser test, or Cloud restart verification. Existing `requirements.txt` pins Streamlit 1.56.0, Pandas 2.3.3, NumPy 2.2.6, Plotly 6.5.2 and `jsonschema` 4.26.0; installation from an approved deployment source still requires WP3 verification.

## WP4 — Cloud Persistence & Operational Limitations

**Not started (0 tests, 0 PASS, 0 FAIL, 0 SKIPPED)** under the stage gate. The prior preparation report already identifies these unresolved limits: `st.session_state` and the synthetic Context live only within a session; upload staging and generated Run outputs use temporary or instance-local files; Cloud reboot/redeploy can remove those files. Synthetic fixture inputs can be rebuilt from the reviewed source, while downloaded outputs must be retained by the user if needed later. No new persistence behavior or safety fix was implemented in this WP.

For real P5 execution, the existing restriction remains explicit: UNKNOWN recovery has no Cloud durable state; Owner Authorization cannot rely on Session State; duplicate protection cannot rely on ephemeral SQLite; Paid Generation Ledger and evidence archives cannot live on Cloud ephemeral storage; API Secrets presence does not grant dispatch authorization. No Cloud real P5 API, durable Ledger, or new Owner Authorization architecture was introduced.

## Files changed, created, and inspected

| File | Action in this task |
|---|---|
| `dashboard/scenario_planning_app.py` | Two narrow Session State assignments after successful Run publication. Existing uncommitted UI work preserved. |
| `scripts/build_streamlit_demo_source.py` | Added fail-closed P5-content checks before output creation. |
| `docs/deployment/STREAMLIT_CLOUD_PREPARATION.md` | Marked current package BLOCKED and documented the source conflict. |
| `tmp/STREAMLIT_CLOUD_WP1_WP4_IMPLEMENTATION_REPORT.md` | Created this report. |

Inspected Git status, the previous preparation report, the 75-path manifest, builder, Streamlit app and Copilot imports, locale, upload UI test, provider, campaign, Windows Runner, credential adapter, dependencies and Streamlit config. Existing P5 code and test baselines were not edited.

## Remaining work before deployment review

1. Coordinate the Provider/Fake split with the P5 owner without changing P5 safety contracts or creating a second Fake business-logic implementation. Reconcile shared UI imports and update the allowlist; preserve local behavior.
2. Complete WP1 package-content audit and tests with an accepted synthetic-only source. Then perform WP2 source audit and dependency validation, WP3 clean Python 3.12 install/runtime/browser checks, and WP4 persistence analysis in order.
3. Keep DataCo raw/processed data and P5 runtime outside any public deployment source. Obtain separate authorization before creating Git resources or deploying.

## Safety confirmation

**No real OpenAI API call, API Key read/output/modification, Windows Credential Manager access, real P5 dispatch, Generation unlock, Paid Ledger/Owner Approval modification, Git commit/push/merge, public repository creation, or Streamlit deployment occurred.** The local AppTest blocked outbound socket connections. No P5 Reconciliation file or test was overwritten.
