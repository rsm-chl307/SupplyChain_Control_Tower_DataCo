# Streamlit Cloud Deployment Preparation — Main Repository Integration

**Date:** 2026-11-24 UTC  
**Target:** `/workspace/SupplyChain_Control_Tower_DataCo`, branch `main`, HEAD `be425671b27918788dfcec0d39b2d221158cfef7`  
**Source worktree:** `/tmp/sct-streamlit-cloud-prep`, branch `streamlit-cloud-prep-20261124`, same HEAD  
**Status:** **CLOUD PREPARATION INTEGRATED INTO MAIN REPOSITORY** as uncommitted working-tree changes. No deployment, publication, commit, or push was performed.

## Repository states and conflict handling

Before integration, `main` already contained uncommitted UI/locale documentation changes, P5 Provider/Campaign/Quality changes, untracked P5 workflow files/tests, and modified Python cache files. The Cloud worktree had uncommitted `.gitignore` and copied UI/locale changes, plus new Cloud files and an unchanged Windows Runner snapshot. Neither side had committed this work. No files were deleted.

The shared UI files (`dashboard/scenario_planning_app.py`, both locale JSON files, `dashboard/user_guide/*`) and Windows Runner code/schema files were byte-identical between the two working trees at comparison. They were **not** copied into `main`. The Windows Runner README differed; `main`'s current version was kept. Local P5 files, including `src/ai_copilot/provider.py`, `eight_call_campaign.py`, `quality_evaluation.py`, `p5_token_count_orchestrator.py`, `token_count_evidence.py`, `input_token_count_payload.py`, `local_token_count_e2e.py`, and all their tests were not edited, reset, merged, or replaced. All original uncommitted work remains in place.

Only Cloud-owned files were added to `main`. The sole existing file edited here was `.gitignore`, with the same seven-line Secrets/environment/staging exclusions as the Cloud worktree. The package builder was adapted **in main only** because its original recursive directory scan would have pulled newly added, unreviewed P5 source into the demo. A fixed 75-path manifest now controls inclusion. The builder and deployment instructions in `main` intentionally differ from the Cloud worktree's earlier versions.

## Integrated files

| Path | Purpose / status |
|---|---|
| `.gitignore` | Added exclusions for `.streamlit/secrets.toml`, `.env*`, deployment staging. |
| `.streamlit/config.toml` | 2 MB upload and 10 MB message limits. |
| `requirements.txt` | Pins Streamlit 1.56.0, Pandas 2.3.3, NumPy 2.2.6, Plotly 6.5.2, `jsonschema` 4.26.0. |
| `src/ai_copilot/credential_provider.py` | Explicit Windows Credential Manager or Streamlit Secrets provider selection; no fallback or dispatch. |
| `tests/test_cloud_credential_provider.py` | Fake-credential, missing/invalid Secrets, and source-selection tests. |
| `scripts/build_streamlit_demo_source.py` | Builds a fresh, 75-file synthetic demo package from fixed manifest. |
| `docs/deployment/STREAMLIT_CLOUD_ALLOWLIST.txt` | Reviewed exact path list; prevents inclusion of new P5/runtime files by directory scan. |
| `docs/deployment/STREAMLIT_CLOUD_PREPARATION.md` | Deployment review instructions, configuration, demo scope, P5 limits. |
| `tmp/STREAMLIT_CLOUD_DEPLOYMENT_PREPARATION_REPORT.md` | This integration report; `tmp` remains ignored by Git. |

The new credential provider is not wired to the current Streamlit UI or a real API dispatch. It reads a key only if a future, separately authorized caller calls `get_api_key()`. The Cloud source is `st.secrets["OPENAI_API_KEY"]`; the Windows selection reuses the existing runner class. Tests use fake values only. Key presence is not execution authorization.

## Deployment package validation

Running `python -B scripts/build_streamlit_demo_source.py /tmp/sct-demo-integrated-20261124-final` from **main** prepared exactly 75 allowlisted files (683,365 bytes). Every packaged file matched its current main source byte-for-byte at final validation. The package contains the current `dashboard/scenario_planning_app.py`, Synthetic Demo fixture, templates, locales/guide, shared planning modules, credential adapter, and tested dependency/configuration files. It contains no `data/`, `tmp/`, tests, notebooks, images, PBIX, Secrets, SQLite, or browser artifacts. The package's `src/ai_copilot/provider.py` matches the current main file byte-for-byte.

The full `main` repository itself tracks large DataCo raw and processed data. Do **not** point a public Cloud deployment directly at the full main branch. The 75-file output is a local review artifact, not a published Git repository or deployment. New P5 modules outside the reviewed list are intentionally absent; this package supports the Synthetic/Fake Provider demo, not Cloud P5 real execution.

## Tests performed in main

| Test | Result |
|---|---|
| Credential Provider unit tests with fake credentials | **PASS 4/4**, including missing Secrets fail-closed and no fallback. |
| Integrated 75-file package AppTest on CPython 3.12.16 | **PASS**: Planning, Copilot Context, Brief, Fake Provider; socket connections blocked. |
| Package path/exclusion check | **PASS**: 75 paths; no excluded data or sensitive file category. |
| Local P5 offline Provider/Runner/Payload/E2E regression | **PASS 31/31**, fake credentials/transports only. |
| Full `tests.synthetic_only_suite integrated` | **PASS 202/202**, 0 failures, 0 errors, 0 skipped; guarded synthetic-only run, 651.724 seconds. |
| `git diff --check` | **PASS**, no whitespace errors. |

The prior Cloud worktree's broader regression had one existing UI-content assertion failure (`Active results:` caption text) after the concurrent locale change; no shared UI/test file was modified here to mask it. This assertion is outside the guarded full synthetic suite. Streamlit emitted existing widget/default-value and `use_container_width` warnings in AppTest; no AppTest exception occurred.

## Cloud settings and Local/Cloud differences

Cloud review target: entry point `dashboard/scenario_planning_app.py`, Python 3.12, root `requirements.txt`, `.streamlit/config.toml`, only the reviewed synthetic source package. `packages.txt` is unnecessary for the tested demo. Local Windows credential retrieval remains Windows Credential Manager; Cloud credential retrieval is Streamlit Secrets through the same `get_api_key()` shape. No key was requested, read, printed, or stored during integration. The Synthetic Demo uses the same Streamlit/planning/Fake Provider code as main at packaging time. Existing DataCo/Legacy outputs are outside the public synthetic package by prior data-scope decision.

Cloud local files are not durable across app lifecycle changes. Demo runs and uploads can be recreated/downloaded, but P5 runner state, UNKNOWN reconciliation, duplicate protection, paid Ledger, Owner approvals, and archive evidence cannot safely rely on Cloud's ephemeral filesystem. No Cloud P5 in-process runner, manual dispatch UI, durable state solution, or real generation path was implemented. Real Provider remains locked and all P5 safety gates remain untouched.

## Before actual deployment

1. Review all 75 paths and the newest main/P5 source before publication. Rebuild and retest if source changes; compare exact source snapshots. The original worktree still contains its uncommitted copied UI/Runner snapshot and older recursive builder/doc; do not merge it wholesale.
2. Resolve the existing stale UI-caption test expectation in the UI development stream and rerun affected tests without changing planning business logic.
3. Create/review a separate synthetic-only Git deployment source. Do not publish the full main repository's DataCo files or runtime artifacts.
4. Separately authorize any Cloud deployment, configure repository/branch/entry point/Python 3.12, and perform actual Cloud browser/restart checks. No API Secret is required for Fake Provider demo.
5. Obtain a separate architecture and authorization decision before any Cloud real API execution, including durable P5 state and exact manual authorization. Do not infer permission from configured Secrets.

## Safety and files inspected

**Files inspected:** Git branch/HEAD/status/diffs in both worktrees; current UI, guide, locale, Windows Runner, P5 Provider/Orchestrator/Evidence files, synthetic suite, package builder and manifest, dependency/configuration files. **Files changed:** `.gitignore` only among pre-existing main files. **Files created:** seven Cloud files listed above plus this ignored report. **Outputs generated:** 75-file local demo package and this report. **Known issues:** Cloud deployment/restart untested, P5 Cloud persistence and real API path unsupported, prior stale UI-caption assertion remains, main and Cloud worktree changes remain uncommitted. No original runtime data or P5 file was modified by this integration.
