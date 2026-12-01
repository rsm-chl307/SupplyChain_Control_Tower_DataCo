# Stage 7 — Cloud Security & Release Preparation: Specification

Date: 2026-12-01. Author: Claude. Real AI roadmap Stage 7. Status: **APPROVED by Owner 2026-12-01** (hard limit USD 5; implementation authorized). Implementation complete; see [STAGE7_READINESS_REPORT.md](STAGE7_READINESS_REPORT.md)..

## 1. Objective

Prepare a Streamlit Community Cloud release candidate in which the Copilot uses the real `gpt-6-luna` model. The model works through the Stage 6 source-verified tool-calling loop (Owner decision A), behind a single Owner-defined password, with total spend capped by a USD 5/month provider-side hard limit (Owner decision 2026-12-01, superseding USD 10). Stage 7 ends with a locally validated, reproducible release candidate and a Stage 8 deployment runbook. Deployment, Cloud Secrets configuration and live Cloud tests are Stage 8.

The product remains a scenario-based decision-support prototype running on synthetic demo data. The Planning Engine remains the only source of authoritative numbers.

## 2. Inputs and binding decisions

| Source | Content |
|---|---|
| Owner decisions 2026-12-01 | Real AI in Cloud behind a single Owner-chosen password (the password Cloud app users enter to unlock the AI Copilot; Planning pages stay public); option A (tool-calling loop); **USD 5/month** global hard limit (revised from USD 10); Git and Cloud operations pre-authorized; credential use and real API requests need fresh authorization each time |
| Stage 6 acceptance (PASS WITH LIMITATIONS) | Validated loop in `src/ai_copilot/stage6_local_validation.py` with the Stage 4 Gateway/contracts. Limitation: single-sample reliability, so fail-closed refusals are expected occasionally. |
| Earlier deployment track (2026-11-24…27, accepted for its own scope) | Cloud-only allowlist builder (`scripts/build_streamlit_demo_source.py`, hash-pinned 74-file list, P5 runtime exclusion); Python 3.12 runtime; password gate `cloud_access.py` (scrypt verifier in Secrets, 5-failure lockout, 30-min signed grant); `CloudAIService` (per-session and per-process limits, price policy, single-dispatch reservation); `CloudOpenAIProvider` (single-turn, no tools); `StreamlitSecretsCredential`; a separate private Demo repository and Streamlit app URL |
| Unchanged | Local and dev defaults stay Fake. P5 `REAL_PROVIDER_DISPATCH_LOCKED=True` stays (P5 runtime is excluded from Cloud). Planning business rules, fixed model, no business-data writes. |

## 3. Verified current gaps

1. **The release build is broken (blocking).** Since Stage 5, `dashboard/copilot_view.py` imports `local_tool_orchestrator`, which is not in the allowlist. Neither are `local_tool_contracts.py`, `local_tool_gateway.py`, `local_whatif.py` and `decision_prep.py`. Verified on 2026-12-01: a candidate built from `main` fails `import dashboard.scenario_planning_app` with `ModuleNotFoundError`, so the **whole app** would fail to start. The currently deployed Demo runs older source and is not affected until it is redeployed.
2. **No tool calling in the Cloud path.** `CloudOpenAIProvider` sends a single structured request without tools, and the Stage 6 loop exists only in the local validation path.
3. **Spend controls are process-local.** `CloudAIService` limits reset when the app process restarts, and there is no monthly or provider-side cap.
4. **No supported way exists to produce the password verifier** (`AI_ACCESS_SALT_HEX` / `AI_ACCESS_SCRYPT_HEX`), and no Secrets inventory or rotation procedure is documented.
5. **UI.** The real-AI path presents the single-turn advisory, while the tool view uses the deterministic adapter. Neither presents a real-model tool answer or explains fail-closed refusals.

## 4. Work packages

Each package is tested before the next one starts.

### WP7.1 — Release build integrity (fixes gap 1)
- Add the reviewed Copilot dependencies to the allowlist and to the builder's `CLOUD_COPILOT_MODULES`: the Stage 4 tool modules, `local_whatif.py`, `decision_prep.py` and the Stage 6 loop module(s) used in WP7.2. Re-pin `ALLOWLIST_SHA256`.
- Review each added file for P5 runtime, credential paths, filesystem writes and network code.
- New regression test: build a candidate into a temp directory and import the app entrypoint and the Copilot view **from the candidate**, so this class of break cannot recur.
- Acceptance: the candidate imports and starts under Python 3.12; the builder's P5 guards still pass.

### WP7.2 — Cloud tool-calling Copilot service (decision A)
- New backend entry `CloudAIService.ask_with_tools` (or a sibling service with the same gate). It applies the password grant and the rate and budget checks, then runs the Stage 6 loop: selection (`auto`, role-filtered tools, Planner routing context) → local contract validation → Gateway execution on the synthetic Planning Run → `function_call_output` → explanation → `validate_tool_explanation`.
- Reuse the Stage 6 builders and parsers; do not duplicate them. Rename or re-export the module under a Cloud-appropriate name only if needed for clarity.
- Credential: `StreamlitSecretsCredential` only. Fixed `gpt-6-luna`, Standard tier, `store=False`, no fallback model, **no automatic retry**.
- Count is not called in Cloud. Each turn is bounded by the byte-proxy input cap and `max_output_tokens`, the same model the existing Cloud path uses. Stage 6 shows selection inputs of 0.5–4.8k tokens.
- `max_output_tokens = 2,500` per turn, consistent with Stage 6. Reasoning tokens count as output, and Stage 6 explanations used up to 608.
- Any deviation fails closed with a safe code: missing or unexpected tool, invalid arguments, tool-result invalid, explanation rejected, incomplete, provider error or timeout. Stage 6 R7 rejection-reason identifiers go to logs only.

### WP7.3 — Spend controls (USD 5/month hard limit)

Worst case per question = 2 turns × (8,000 in × $0.10/M + 2,500 out × $0.50/M) = **USD 0.0041**.

**Verified on 2026-12-01** ([OpenAI Spend limits guide](https://developers.openai.com/api/docs/guides/spend-limits)):
- A spend **alert** "Sends a notification; API traffic continues"; "Spend alerts do not enforce a cap."
- A project **hard limit** is opt-in. In Project settings → Limits → Spend → "Edit spend limit", set the monthly amount and turn on **"Enforce a hard limit"**. Once reached, requests billed to that project get HTTP **429 `project_spend_limit_exceeded`**.
- "Enforcement is not instantaneous, so recorded spend can slightly exceed the configured amount." The limit resets with the next monthly cycle.

Control layers and what each one does and does not guarantee:

| Layer | What it does | Guarantee? |
|---|---|---|
| L1. OpenAI project hard limit (Owner action) | A dedicated project and API key used only by the Cloud app; monthly hard limit **USD 5.00** with "Enforce a hard limit" ON (Owner decision). Any documented propagation overshoot is expected to be small, because the app paces requests and a single question costs at most USD 0.0041. | **Yes, the only hard global guarantee.** It is enforced by the provider for every process, restart and user. |
| L2. App per-process daily cap (30 questions) and per-session limits | Slows usage and limits abuse inside one running process | **No.** The counters live in memory. A restart resets them, and multiple processes each have their own counter. |
| L3. App behaviour on 429 `project_spend_limit_exceeded` / `organization_spend_limit_exceeded` / `credit_balance_exhausted` | Shows "monthly AI budget reached" and disables AI in that process until the cycle resets; no retry | Prevents repeated rejected calls; spend control itself comes from L1 |

Gate: real AI must not be enabled in Cloud (Stage 8) until the Owner confirms that L1 is configured with "Enforce a hard limit" ON for the dedicated project. Claude has no access to the OpenAI dashboard and cannot verify the setting itself.

A durable app-side global counter (an external database) is not proposed. With L1 in place it adds cost and a new dependency without adding a guarantee.

### WP7.4 — Secrets, access and kill switch
- The **password is chosen entirely by the Owner.** The local helper `scripts/make_ai_access_verifier.py` asks the Owner to type it twice (`getpass`, no echo), enforces a minimum strength (≥ 12 characters), generates a random salt and prints only `AI_ACCESS_SALT_HEX` / `AI_ACCESS_SCRYPT_HEX` for the Owner to paste into Streamlit Secrets. The password never passes through Claude, Git or logs, and only the salted scrypt verifier is stored. Changing the password means rerunning the helper and replacing the two Secrets.
- The lockout (5 failures → 15 minutes) is per browser session, so a new session starts with a fresh attempt counter. Protection against guessing therefore relies on password strength and the scrypt cost, and L1 caps the spend in any case. The Owner should use a long passphrase (≥ 16 characters recommended).
- Secrets inventory (names, purpose and the safe default of each) and a rotation procedure, documented in the Stage 8 runbook. No values are committed. `secrets.toml` stays excluded by the builder.
- Kill switch: `AI_REAL_PROVIDER_ENABLED=false` (the default) returns the app to the Fake path without a redeploy. Removing the verifier disables unlock.

### WP7.5 — Copilot UI for the real tool path
- After unlock, with the real provider enabled: the role (Planner/Buyer) and the question go to WP7.2. The answer shows the summary, the exact facts with tool name, scenario and source reference, the "synthetic data / AI-generated explanation" labels, and token usage.
- Fail-closed refusals show a plain-language message ("could not produce a source-verified answer; please rephrase"). Nothing is retried automatically.
- With AI disabled or the app locked, the existing Fake path and the offline tool preview stay as they are. The public Planning pages need no password (unchanged).
- English and Traditional Chinese labels use the existing locale mechanism.

### WP7.6 — Security review and regression
- Sanitized logging: request IDs, usage, stop codes and tool names only; never the prompt, response, arguments, password or key.
- Tests: gate bypass attempts (no grant, expired or forged grant, lockout), role-forbidden tools, every fail-closed code, no network without the flag, kill switch, secrets absent → AI unavailable while the Planning pages work, and a secret-pattern scan of the built candidate.
- Regression: the full test suite under Python 3.12, plus Streamlit AppTest for the Copilot page in Fake and mocked-real modes.
- No new dependency is expected. If one becomes necessary, stop and ask the Owner.

### WP7.7 — Release candidate and readiness
- Build the candidate twice and compare the hashes (deterministic). Record the manifest, `main` SHA and test evidence.
- Stage 8 runbook. Owner steps: create the OpenAI project and key and set the budget; generate the verifier; enter Secrets. Claude steps: publish the candidate to the Demo repository, deploy, smoke-test (Fake first, then real under a fresh API authorization) and run the browser UAT.
- Stage 7 readiness report with PASS / FAIL / NOT COVERED per WP.

## 5. Out of scope

- Deployment, Cloud Secrets entry and any real API request (Stage 8; real requests also need a fresh Owner authorization).
- Real DataCo data in Cloud.
- Multi-user accounts.
- A durable external quota store (it would need a new service or dependency, which is an Owner decision).
- Any Stage 9.

## 6. Defaults proposed (Owner may override)

| # | Decision | Proposed default |
|---|---|---|
| 1 | Count call in Cloud | Not used; byte-proxy and output caps bound each turn |
| 2 | Output cap per turn | 2,500 tokens |
| 3 | Daily question cap per process | 30 (pacing only; not a guarantee, see WP7.3) |
| 4 | Automatic retry on fail-closed | None; the user may rephrase (counts against limits) |
| 5 | Provider-side guarantee | Dedicated OpenAI project + key, **hard limit USD 5.00/month with "Enforce a hard limit" ON** (Owner decision) (Owner sets and confirms before AI is enabled) |
| 7 | Password | Chosen by the Owner, ≥ 12 characters enforced (≥ 16 recommended); generated into a verifier locally by the Owner |
| 6 | Legacy single-turn real path (`CloudOpenAIProvider`) | Not used when the real provider is enabled; kept in code for now, removal deferred |

## 7. Acceptance criteria for Stage 7

All WPs PASS. The built candidate starts under Python 3.12 with AI disabled and with AI enabled against mocked transports. Every gate and cap is tested. No secret appears in the source, the candidate or the logs. The full regression passes. The readiness report and runbook are published under `docs/ai_copilot/real_ai_roadmap/stage_7/`.
