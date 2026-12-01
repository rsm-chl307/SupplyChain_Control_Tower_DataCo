# Phase A Consolidated Infrastructure Review — 2026-11-30

## Executive summary and repository baseline

Four reviews completed against branch `main`, HEAD `81ed8e24a4b0ff2a248f0858b9545bed54aa51f1`. At start: 22 modified tracked paths and 61 untracked paths (including the prior two Planner/Buyer files); four earlier `tmp/` reports existed. No source code was modified during Phase A. Detailed evidence is in `REAL_AI_PROVIDER_REVIEW.md`, `REAL_AI_TOKEN_COUNTING_REVIEW.md`, `REAL_AI_PRICING_COST_REVIEW.md`, and `REAL_AI_SECURITY_REVIEW.md`.

## Findings by domain

- **Provider — BLOCKER, confirmed:** `decision_prep.py` uses the obsolete `gpt6-luna` string. Official model ID is `gpt-6-luna`; Responses structured outputs/tools are documented. Real account entitlement is unverified. Existing P5 and Cloud routes remain separate; Fake is default and P5 locked.
- **Token — BLOCKER, confirmed:** Planner/Buyer cap check uses untrusted supplied integers, with no exact count evidence bound to the complete prompt. P5 historical exact counts are for a different payload. Bytes are not token counts. The official count endpoint can account for full request structure, but no request is permitted in this phase.
- **Pricing — HIGH, confirmed:** Planner/Buyer estimates have no verified policy or atomic budget gate. Official Standard Luna rates were read on 2026-11-30; special tiers, cache writes and tools require distinct policy. The future US$1 ceiling is not spending authority.
- **Security — HIGH, confirmed:** Offline Context is source-backed, but it needs a sealed request/admission boundary and usage reconciliation. Existing Cloud configuration can select a separate real path without P5; this is an activation risk requiring later governance review, not a change to make here.

## Existing contracts and dependencies

`ValidatedBrief` from `src/ai_brief/validation.py` is the Planning source of truth. `src/ai_copilot/decision_prep.py` supplies role profiles and prompt/response contracts. `provider_base.py` supplies the shared ProviderRequest/Result and Fake Provider. `token_count_evidence.py` and `eight_call_campaign.py` are distinct P5 campaign controls. `cloud_ai_service.py` uses process-local Cloud policy and byte proxies and does not establish the new 8k/2.5k profile. Existing Planning/WP1/WP2 outputs remain unchanged.

## Phase B remediation scope

1. Correct only the inactive Planner/Buyer fixed model constant and assert it in tests.
2. Add a canonical offline request envelope with fixed model, no tools/streaming, complete instructions, role, question, Context and response contract; fingerprint it. Require caller-supplied **trusted exact** count evidence for the identical envelope; no local estimate may claim exactness.
3. Add Decimal Standard-text pricing policy with source/date/tier metadata and a thread-safe offline reservation/reconciliation interface, parameterized by the future US$1 ceiling. Reject unknown categories, missing usage, overrun and uncertain outcomes; never dispatch.
4. Add tests for tampering, token bounds, budget concurrency, missing usage, tools, role isolation, malformed response and security defaults.

## Owner decisions / externally blocked items

No new model decision is needed. Future paid authorization, verified account access, final service-tier/region/tool policy, precise price recheck and Cloud activation governance remain separate decisions. Live model compatibility and exact token-count endpoint behavior for this account are NOT VERIFIED without API use.

## Explicitly out of scope

No real API/count request, paid validation, SDK dependency, P5/Cloud dispatch change, Secret access or modification, Demo/Cloud deployment, business logic change, or autonomous tool execution. In-scope blockers will be resolved only for **offline preparation**; actual paid validation remains externally blocked.
