# AI Decision Copilot V1.2 — P5-R Remediation and P5-C Planning Report

Date: **2026-11-22 UTC**. **P5-R: PASS WITH LIMITATIONS for offline preparation. P5-C: planning complete; paid acceptance NOT READY and NOT AUTHORIZED.** The Owner decided that GPT-6 Luna (`gpt-6-luna`) is the first and only candidate for this stage, the evaluation must cover **eight invocations**, and deployment is local-first. No higher-tier search or automatic switch was performed.

## Repository and preserved evidence

Original repository `/workspace/SupplyChain_Control_Tower_DataCo`, branch `main`, HEAD `6e451b9660dd3be09e632e10ff8698b39a267b07`. Pre-existing tracked Dashboard/locales/docs/cache edits and untracked V1.1/V1.2/P5 work were present. They were preserved. Reviewed P5-A/B assessment and report, the offline package, case tests, `src/synthetic_context.py`, deterministic risk/runner modules, P1/P2 provider and response code, and P3 approval/ledger code. Existing `cases.v1.json`, original V1.1 pinned fixture bytes/hashes, rubric thresholds, Provider Adapter and P3 security contract were not modified.

## Findings remediated or planned

| Finding | Action and evidence | Status / residual |
|---|---|---|
| AB-01 genuine Low-risk gap | Added independently pinned `tests/fixtures/p5_low_risk_v1/` with synthetic inputs and SHA-256 manifest. Existing deterministic runner produces two Baseline `Healthy` products, zero ending backlog and lost sales, fulfillment `1.0`, positive ending inventory. Added focused test. | **PARTIAL:** genuine deterministic fixture exists, but V1.1 trusted issuer still accepts only the original pinned fixture. EV-08-LR cannot be used for a trusted Brief or paid call until separately reviewed integration. |
| AB-02 one versus eight calls | Designed eight named, one-use slot campaign with per-slot and aggregate ceiling, atomic SQLite reservation, unique approvals, crash/UNKNOWN hold and no retries. | **PLANNED ONLY:** existing one-allowance P3 ledger untouched. New policy implementation/provisioning requires separate Owner authorization. |
| AB-03 manual quality assertions | Added `EIGHT_CASE_REVIEWER_WORKSHEET.md` for all proposed eight slots, with refs/values, expected findings, forbidden conclusions, human scoring and adjudication. | **PREPARED:** no model outputs scored. Existing 0–4 rubric and 80/85 gates unchanged. |
| AB-04 exact float display | Worksheet requires exact canonical evidence for validation and separate review of any future rounded display. | **DOCUMENTED:** no values/contracts changed. |
| AB-05 alias/snapshot | Proposed immutable dated snapshot preference; if unavailable, explicit Owner decision on moving alias risk. | **OPEN:** no dated snapshot verified or selected; no production activation. |
| AB-06 strict schema/SDK mapping | Listed exact P1 schema/SDK/Responses compatibility as a future gate. | **OPEN:** no SDK installation or live request permitted in this task. |
| AB-07 2,500 output cap | Evaluated hidden reasoning/JSON completion risk. Proposed future 25,000-token output envelope and 16,000 measured-input gate, with a stop if exceeded. | **PROPOSAL ONLY:** current 2,500 cap and 60-second timeout unchanged; new cap would require separately authorized code/policy work and cost review. |
| AB-08 entitlement/retention/actual cost | Added account/project, data-control, exact synthetic payload and digest approval gates; itemized eight-call estimates. | **OPEN:** no account, API key, actual retention configuration or charge observed. |

### Trust and corpus decision

`tests/fixtures/p5_low_risk_v1/` is **not** passed to `SyntheticHarness`; the trusted issuer has a hard-coded original fixture and hash map. Its new SHA-256 manifest and test pin only the independent P5 input. A low-risk `ValidatedBrief`, source refs and Request Digest do not yet exist. Altering the existing issuer or using monkeypatching to claim trust would violate the approved V1.1 boundary. The proposed eight-case set is EV-01–EV-07 plus EV-08-LR. Original EV-08 remains intact as an additional signal-control case, and no corpus revision was silently applied. Owner review is required to admit the second fixture through a secure trusted pathway and approve a new corpus version before paid evaluation.

## Eight-invocation ledger design

The separate `P5_C_BUDGET_AND_AUTHORIZATION_PROPOSAL.md` specifies explicit new-campaign provisioning rather than resetting the existing one-allowance ledger; eight immutable case slots; exact one-use digest approvals; `BEGIN IMMEDIATE` reservation with per-slot and total ceiling checks; durable accounting events; full reservation retention after UNKNOWN; process-restart hold for unresolved IN_PROGRESS; manual Owner-attested reconciliation; and no automatic retry, resubmission or fallback. All of this is **design**, not implemented ledger behavior. The existing P3 ledger remains one-allowance and fail-closed.

## Output and cost proposal, not production configuration

P5-A/B previously checked [OpenAI's Luna model page](https://developers.openai.com/api/docs/models/gpt-6-luna) and [reasoning guide](https://developers.openai.com/api/docs/guides/reasoning) on **2026-11-22**. This task made **no network request**; prices are reused planning assumptions and must be reverified before approval. The reasoning guide explains that `max_output_tokens` includes hidden reasoning and formatting tokens; the existing 2,500 limit may yield an incomplete response before complete P1 JSON. No Luna reasoning/latency data exists. A proposed 25,000 output-token maximum exceeds the current builder bound and needs later explicit authorization; proposed measured input gate is 16,000 tokens.

For each of EV-01–07 and EV-08-LR, the stress estimate is **$0.0161** assuming 16,000 input tokens charged conservatively at both $0.10/MTok and a separate $0.125/MTok cache-write allowance, plus 25,000 output tokens at $0.50/MTok. This intentionally overcounts possible input/cache pricing to create planning headroom. The proposed ceiling is **$0.02 per call** and **$0.16 total**; eight-call stress estimate is **$0.1288**. These are **NOT APPROVED / NOT SET** in any ledger and not actual charges. Exact input tokens, rates, region, taxes, cache treatment and output policy must be reviewed again. The full per-case table and formula are in the P5-C proposal.

## Files created and updated

Created:

- `tests/fixtures/p5_low_risk_v1/`: nine synthetic input files, `MANIFEST.json`, `README.md`.
- `tests/test_p5_low_risk_fixture.py`.
- `docs/ai_copilot/p5_offline_evaluation/EIGHT_CASE_REVIEWER_WORKSHEET.md`.
- `docs/ai_copilot/p5_offline_evaluation/P5_C_BUDGET_AND_AUTHORIZATION_PROPOSAL.md`.
- This report.

Updated: `tests/synthetic_only_suite.py` with an explicit `p5_low_risk` group, and package `README.md`, `SYNTHETIC_EVALUATION_CASES.md`, `OWNER_DECISION.md` with append-only P5-R/P5-C status. No deterministic KPI, allocation, Planning, Context issuer, Brief validator, P1/P2/P3 service, production model setting or deployment file was changed.

## Validation

- `PYTHONDONTWRITEBYTECODE=1 python3 -B -m tests.synthetic_only_suite p5_low_risk`: **1 passed, 0 failures, 0 errors, 0 skipped**. It verifies nine input hashes, the synthetic-only temporary Run, two `Healthy` Baseline products and temporary-workspace cleanup.
- `PYTHONDONTWRITEBYTECODE=1 python3 -B -m tests.synthetic_only_suite p5_offline`: **26 passed, 0 failures, 0 errors, 0 skipped** in **115.273 seconds**. This explicit group runs versioned case/P1/P2/V1.1 tests only.
- Offline `Decimal` and SHA-256 check: **PASS**, nine fixture files; $0.0161 per call, $0.1288 eight-call estimate and $0.16 proposed aggregate ceiling.
- `git diff --check`: **PASS**, exit 0 after final document validation. New untracked files were also checked separately for whitespace and parseability.

No unrestricted test discovery or mixed-data suite was run. The temporary Run was created only under a fresh temporary directory and removed by the test. This test does not prove V1.1 issuer admission of the new fixture.

## Remaining Owner decisions and stop

Owner must approve a reviewed second-fixture trusted Context design and corpus revision; worksheet/rubric use; new eight-slot ledger implementation/provisioning; dated-snapshot or alias policy; exact output/reasoning/timeout/input-token policy; intended API organization entitlement; current pricing and retention; exact minimized synthetic payload/Brief/Request Digests; proposed per-call and aggregate ceilings; and finally a **separate explicit eight-call paid authorization**. No P5-D/P5-E or P6 work began.

**Paid acceptance: NOT AUTHORIZED. Production model: NOT ACTIVATED. P6: NOT AUTHORIZED.** Zero USER_DATA access, zero real OpenAI API calls, zero API charges, zero credential access, zero SDK installs, and no commit, push or deployment.
