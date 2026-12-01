# Stage 7 — Cloud release preparation implementation

Date: 2026-11-26. Status: **PASS WITH LIMITATIONS** for local release preparation. No Cloud deployment or paid API request occurred.

## Baseline and scope

Initial repository: `main` at `be425671b27918788dfcec0d39b2d221158cfef7`; 35 modified tracked paths, 182 untracked paths, zero staged paths. Existing changes and historical P5 evidence were preserved. The Stage 7 [specification](STAGE_7_CLOUD_RELEASE_PREPARATION_SPEC.md) and [plan](STAGE_7_IMPLEMENTATION_PLAN.md) define the approved boundary.

## Implementation

The former 75-path deployment list contained `eight_call_campaign.py`, the paid `provider.py` entry point and Windows Runner files, so the existing builder correctly rejected it. The reviewed list now has 74 Cloud-required paths: Streamlit UI, Planning Engine, WP1/WP2 dependencies, Stage 4–6 Cloud AI modules, four reviewed business-definition documents, synthetic fixture, templates, locale and guide files, requirements and Streamlit configuration. Raw/processed business data, runtime state, Windows tools and local paid execution modules are excluded.

`src/ai_copilot/provider_base.py` contains the existing safe request/response, Fake and mock contract. `provider.py` retains the P5 paid adapter and `REAL_PROVIDER_DISPATCH_LOCKED=True`; P5 callers keep the original interface. Cloud modules import the safe contract. `dashboard/copilot_local_gate.py` holds the existing local Owner UI; the Cloud package excludes it. The Cloud app only loads that module behind the existing explicit local-mode, loopback and absolute-ledger-path checks. No P5 authorization condition or Planning formula was changed.

The builder retains its existing fail-closed P5 checks, pins the reviewed allowlist SHA-256 (`1f9e474213b3b2200795c8d00382e7676968b56d0239f47431c362d4a368853a`), rejects unreviewed Copilot modules and symlink paths, and emits `CLOUD_RELEASE_MANIFEST.json` with per-file SHA-256 values. It writes only to a fresh directory outside the repository. The source package does not include the builder itself.

## Files

Created: `src/ai_copilot/provider_base.py`, `dashboard/copilot_local_gate.py`, `tests/test_stage7_cloud_release.py`, Stage 7 specification and implementation plan, and the three Stage 7 acceptance reports. Modified: `src/ai_copilot/provider.py`, `src/ai_copilot/cloud_question.py`, `src/ai_copilot/cloud_ai_service.py`, `dashboard/copilot_view.py`, `scripts/build_streamlit_demo_source.py`, `docs/deployment/STREAMLIT_CLOUD_ALLOWLIST.txt`, `docs/deployment/STREAMLIT_CLOUD_PREPARATION.md`. Several of these were pre-existing untracked files; their Stage 4–6 content was retained.

## Reproducible candidate

Run `python -B scripts/build_streamlit_demo_source.py /tmp/sct-stage7-rc-NEW` with a nonexistent path. The preserved local candidate is `/tmp/sct-stage7-rc-20261126-a`. It contains 74 allowlisted files plus the manifest; manifest SHA-256 is `3f999e5cc7d1a4adaee11699a53b8e49478392a77cd8ab00e563795164aabcc7`. A second independent build at `/tmp/sct-stage7-rc-20261126-b` produced an identical manifest. This package is an inspection artifact, not an authorized deployed release.

## Limits

Only Python 3.10 is installed here; actual Python 3.12 installation/startup was not verified. Streamlit Community Cloud deployment, deployed SHA, public browser behavior, formal Secrets and real model compatibility remain unverified. Stage 8 and Stage 9 require separate Owner authorization. See the [test report](STAGE_7_CLOUD_RELEASE_PREPARATION_TEST_REPORT.md) and [readiness report](STAGE_7_CLOUD_RELEASE_READINESS_REPORT.md).
