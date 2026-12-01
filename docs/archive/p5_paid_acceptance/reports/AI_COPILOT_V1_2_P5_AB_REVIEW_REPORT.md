# AI Decision Copilot V1.2 — P5-A / P5-B Review Report

Date checked: **2026-11-22 UTC**. **Recommendation: NOT READY for Paid Acceptance under the current eight-case acceptance criteria.** GPT-6 Luna remains the first candidate. This is a documentation and offline evidence review; no model-quality result or paid authorization is asserted.

## Scope, baseline and deliverables

Repository: `/workspace/SupplyChain_Control_Tower_DataCo`, branch `main`, HEAD `6e451b9660dd3be09e632e10ff8698b39a267b07`. The working tree already contained numerous tracked edits and untracked P1–P4/P5 files. They were preserved. Reviewed all seven files in `docs/ai_copilot/p5_offline_evaluation/`, the existing P5 preparation report, the case test/explicit runner, `src/ai_copilot/provider.py`, `response_contract.py`, and P3 approval/ledger references. The detailed new assessment is `p5_offline_evaluation/REVIEW_AND_COMPATIBILITY_ASSESSMENT.md`; this report summarizes its decision and evidence. Existing preparation records were not rewritten.

## Findings and severity

| ID | Severity | Finding | Acceptance consequence |
|---|---|---|---|
| AB-01 | MEDIUM | EV-08 has zero lost sales but remains in an At Risk Brief; there is no genuinely Low-risk validated case. | Cannot establish false-escalation behavior on fully Low-risk scenarios. |
| AB-02 | HIGH | Eight-case rubric requires at least eight independent model responses; P3 grants one paid allowance. | One future call is a smoke test only, not eight-case acceptance or adoption evidence. |
| AB-03 | MEDIUM | Live synthetic tests verify refs, values and P1 numerical slots; expected prose findings and forbidden conclusions are human review prompts, not automated quality assertions. | Predefine reviewer worksheet/adjudication before observing outputs. |
| AB-04 | LOW | Canonical binary-float evidence can have long decimal renderings. | Keep exact equality; explain display rounding separately if later approved. |
| AB-05 | MEDIUM | [Official model page](https://developers.openai.com/api/docs/models/gpt-6-luna) lists only the `gpt-6-luna` alias under snapshots; no dated snapshot was verified. | Do not claim a pinned production snapshot. Owner must resolve alias-versus-snapshot policy. |
| AB-06 | MEDIUM | Luna lists Structured Outputs, but exact strict P1 schema acceptance and installed SDK/runtime response mapping are untested. [Structured Outputs guide](https://developers.openai.com/api/docs/guides/structured-outputs). | Exact-schema compatibility requires separately authorized live acceptance; no adapter change now. |
| AB-07 | MEDIUM | Local max output is 2,500 tokens including reasoning; OpenAI documents that exhausted reasoning tokens can yield `incomplete` before visible output. [Reasoning guide](https://developers.openai.com/api/docs/guides/reasoning). | Owner must review output/reasoning/timeout/cost policy; no cap changed here. |
| AB-08 | MEDIUM | Organization/project entitlement, data controls and actual charge are unknown. Published rate limits are not access proof. [Rate limits](https://developers.openai.com/api/docs/guides/rate-limits), [data controls](https://developers.openai.com/api/docs/guides/your-data). | Verify account-specific conditions and exact transfer/cost authorization before any call. |

No demonstrated Luna incompatibility, API failure, or security bypass was observed. Findings AB-05–08 are documented uncertainty and readiness gaps, not confirmed provider defects.

## Official compatibility facts

All official pages below were checked **2026-11-22 UTC**. [GPT-6 Luna model documentation](https://developers.openai.com/api/docs/models/gpt-6-luna) identifies API ID `gpt-6-luna`, `v1/responses` support, Structured Outputs support, a **1,050,000-token** context, **128,000** maximum output tokens, and published standard rates per million text tokens of **$0.10 input / $0.01 cached input / $0.50 output**. It also lists $0.125 cache-write pricing, >272K-input pricing changes, and published Luna rate-limit tiers: Free unsupported; Build 5,000 RPM / 2M TPM; Launch 10,000 / 10M; Grow 30,000 / 180M. These are documentation facts, not account-specific access, a cost estimate, or a charge.

The [Structured Outputs guide](https://developers.openai.com/api/docs/guides/structured-outputs) requires all object properties and `additionalProperties:false`, imposes schema size/depth limits, and states unsupported strict schemas are rejected. Locally the project's P1 schema has 16 closed objects, 64 properties, maximum nesting depth 5, 14 enum entries and 950 name/enum characters; local static shape fits the documented count limits, but **exact Luna API acceptance remains NOT VERIFIED**. The [reasoning guide](https://developers.openai.com/api/docs/guides/reasoning) says `max_output_tokens` includes hidden reasoning and formatting; the 2,500 local cap may limit a complete JSON response. No live response, latency, usage or charge was measured.

The [data-controls guide](https://developers.openai.com/api/docs/guides/your-data) describes default abuse-monitoring retention up to 30 days, subject to exceptions and approved controls. `store=false` does **not** guarantee zero retention. The [rate-limit guide](https://developers.openai.com/api/docs/guides/rate-limits) says tier limits do not establish model access for a specific org/project/key. [ChatGPT subscription API credits](https://developers.openai.com/api/docs/guides/chatgpt-api-credits) require separate eligible linked-organization activation; ChatGPT access was not treated as API entitlement.

## Compatibility matrix and decision

| Requirement | Assessment |
|---|---|
| Provider interface and DTOs | COMPATIBLE WITH LIMITATIONS — offline seam exists; real SDK mapping untested. |
| Request Digest and privacy projection | COMPATIBLE for local construction — full Brief digest and allowlisted outbound projection are bound. |
| Responses API | COMPATIBLE WITH LIMITATIONS — documented endpoint; no account/live test. |
| Strict P1 response schema | NOT VERIFIED for Luna — local schema shape checked; no exact API acceptance test. |
| P1 response validator | COMPATIBLE as local validation; no semantic-truth or model-quality proof. |
| Model snapshot | NOT VERIFIED — documented alias only; no dated snapshot selected. |
| Token and timeout limits | COMPATIBLE WITH LIMITATIONS — model maxima exceed local cap, but reasoning/output fit and latency unknown. |
| P3 Owner Approval and ledger | COMPATIBLE WITH LIMITATIONS — single allowance supports one separately authorized call, not eight-case scoring. |
| Account entitlement, actual price/retention behavior | NOT VERIFIED for this account/request. |

The review found no **INCOMPATIBLE** item established by documentation and code alone. That does not establish paid-test readiness.

## Validation and file changes

- `PYTHONDONTWRITEBYTECODE=1 python3 -B -m tests.synthetic_only_suite p5_offline`: **26 passed, 0 failures, 0 errors, 0 skipped** in **117.623 seconds**. Explicit modules: `tests.test_p5_offline_evaluation_cases`, `tests.test_ai_copilot_provider`, `tests.test_ai_copilot_response_contract`, `tests.test_ai_brief_workflow`. The runner uses synthetic-only data/path and socket guards; no unrestricted discovery was used.
- Local schema count inspection: **16 closed objects, 64 properties, depth 5, 14 enum values, 950 name/enum characters**. This is a static check, not API validation.
- `git diff --check`: **PASS**, exit 0. The two new untracked reports were also checked for a final newline and trailing whitespace (**PASS**, 2/2). Existing tracked and untracked work was preserved.

Created this report and `p5_offline_evaluation/REVIEW_AND_COMPATIBILITY_ASSESSMENT.md`. No application source, provider adapter, existing test case, pinned fixture/hash, rubric threshold or configuration was modified.

## Owner decisions and next gate

The Owner must decide the paid objective (**one-call smoke test** or **eight-or-more-call quality study**), disposition of missing Low-risk coverage, acceptance of the rubric and reviewer sheet, alias versus dated snapshot policy, exact reasoning/output/timeout settings, pricing basis and maximum cost ceiling, account entitlement/data retention, and the exact minimized synthetic request/digests. Any expanded paid campaign or change to protected P3/adapter contracts needs its own authorization. If Luna later fails an authorized evaluation, record its case-level deficiencies and request Owner review; do not automatically switch models.

**P5 paid acceptance: NOT AUTHORIZED. P6 deployment: NOT AUTHORIZED.** No production model was activated. Official-document browsing was read-only; there were **zero real OpenAI API calls, zero charges, zero USER_DATA access**, and no SDK installation, commit, push or deployment.
