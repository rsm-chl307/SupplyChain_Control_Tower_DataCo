# Stage 7 — Cloud Security & Release Preparation: Readiness Report

Date: 2026-12-01. Author: Claude. Real AI roadmap Stage 7. Spec: [STAGE7_SPECIFICATION.md](STAGE7_SPECIFICATION.md) (Owner-approved; USD 5/month provider hard limit). **Recommendation: ACCEPT — PASS WITH LIMITATIONS** (the Owner decides).

> **Owner decision (2026-12-01): ACCEPTED — PASS WITH LIMITATIONS.** The Owner also confirmed three Stage 8 prerequisites: (1) the dedicated OpenAI project has a USD 5 monthly limit with "Enforce a hard limit" ON, and the Cloud key belongs to that project; (2) the Cloud Secrets are saved with `AI_REAL_PROVIDER_ENABLED = false` and a temporary unlock-password verifier for testing; (3) the Streamlit app is now public.

## 1. Result per work package

| WP | Result | Evidence | Commit |
|---|---|---|---|
| 7.1 Release build integrity | **PASS** | Fixed a verified startup break: a candidate built from `main` could not start, because the Copilot tool modules were missing from the allowlist. A new isolated-interpreter AppTest builds a candidate and starts it from the candidate alone. It fails on the old allowlist and passes now. | `f3404f1` |
| 7.2 Cloud tool-calling service | **PASS** | `CloudAIService.ask_with_tools` (Stage 6 loop, password grant, fixed model and price policy, both turns reserved up front, no retry, safe codes). The Stage 6 module no longer imports local transports or the key-file loader (`http_safety.py`). 16 service tests. | `e3803e8`, `dce10f2` |
| 7.3 Spend controls | **PASS (app side)**; provider side = Owner action | Provider spend/credit 429 codes → `MONTHLY_BUDGET_REACHED`, and AI is disabled in the process until the UTC month changes. Shared per-process daily cap (30) and session limits. Hard-limit semantics were verified against the official docs. The guarantee is the Owner-configured USD 5 hard limit (runbook §1.1). | `dce10f2` |
| 7.4 Secrets, access, kill switch | **PASS** | `scripts/make_ai_access_verifier.py`: Owner-chosen password, ≥12 characters, fresh salt, never printed. The Secrets inventory, rotation procedure and kill switch (`AI_REAL_PROVIDER_ENABLED=false`) are in the runbook. 4 tests. | `4d66325` |
| 7.5 Copilot UI | **PASS** | "Ask AI" runs the tool loop and shows the source-verified summary, the exact facts with tool/run/scenario/context/section, the AI-generated/synthetic labels and usage. Rephrase and monthly-budget messages are in English and Traditional Chinese. State is cleared on role, Context or authentication change. The Fake path is unchanged when AI is off. 5 AppTest UI tests. | `4d66325` |
| 7.6 Security review and regression | **PASS WITH 1 PRE-EXISTING ISSUE** | §2 and §3 | this commit |
| 7.7 Release candidate and runbook | **PASS** | §4; [STAGE8_DEPLOYMENT_RUNBOOK.md](STAGE8_DEPLOYMENT_RUNBOOK.md) | this commit |

## 2. Regression

Full suite: `.venv312/bin/python -B -m unittest discover -s tests` (Python 3.12.16) → **881 tests, 878 passed, 3 errors** (2,161 s).

| Error | Cause | Resolution |
|---|---|---|
| `test_stage6_cloud_provider.Stage6CloudUITests` ×2 | These old deployment-track UI tests asserted the legacy single-turn real path (`copilot_ask` → `CloudOpenAIProvider`). WP7.5 intentionally replaced it (Owner decision A; spec default #6). | The tests were updated to assert the new behaviour: the legacy provider is never constructed, `copilot_ask_live` is shown, and a missing key leaves no answer and makes no call. The module reruns at **11/11 PASS**. |
| `test_phase1_ui_layers` (import error) | **Pre-existing.** It requires the environment variable `P1_EVIDENCE_ROOT` (Phase 1 browser evidence) and has done so since `4674e8b`. It is unrelated to Stage 7. | Not changed (out of scope). Listed in the repository cleanup inventory as a fresh-clone test dependency. |

No real API request and no network access were used by any test. The new tests patch `socket.connect` to fail.

## 3. Security review

| Check | Result |
|---|---|
| Secret scan of the built candidate (`sk-` tokens ≥20 chars, `secrets.toml`, `.env`, `*.pem`/`*.key`, Bearer literals) | **0 findings** |
| Local paths in the candidate | 2 benign: a deny-pattern regex in `ai_brief/validation.py`, and the default path of the local key loader (unused in Cloud) in `credential_provider.py` |
| P5 runtime in the candidate (`execute_authorized`, `eight_call_campaign`, P5 dispatch lock module) | **0** (builder guards unchanged) |
| Network-capable modules in the candidate | Only `cloud_question.py` (fixed `api.openai.com` HTTPS POST, no redirects) |
| Logging | Request IDs, usage, stop codes, tool names and rejection-rule identifiers only. Tests assert that the question, password, key and fabricated values never appear in logs or session state. |
| Access | Backend requires the signed grant (UI hiding is not relied on). A forged or expired grant, or no grant, gives `ACCESS_DENIED` with no dispatch. |
| Kill switch | `AI_REAL_PROVIDER_ENABLED` must be the boolean `true`. Anything else gives the Fake path or `CONFIGURATION_UNAVAILABLE`. |
| New dependencies | None (`requirements.txt` unchanged) |
| Local defaults | Unchanged: Fake provider, P5 `REAL_PROVIDER_DISPATCH_LOCKED=True` (P5 runtime excluded from Cloud), production Planning rules |

## 4. Release candidate

| Item | Value |
|---|---|
| Builder | `scripts/build_streamlit_demo_source.py`, allowlist **81 files**, `ALLOWLIST_SHA256 = 5bac9fb2a242bd316e5bf65a77e8fd4af5eeb5d20c5ab867bf9555f789c3afe8` |
| Determinism | Two independent builds are byte-identical (`diff -r`) |
| `CLOUD_RELEASE_MANIFEST.json` SHA-256 | `03718e7d5d88975bf0e14a80d5ae5ae2e9970cddb0f2086fdc6e444e01636574` (from source at `4d66325`; the later Stage 7 commits change only tests and docs outside the allowlist) |
| Startup | Candidate starts in isolation (WP7.1 test); AI off → Fake path; AI on → tool loop (mocked transport) |

Stage 8 must rebuild from the then-current `main` and compare the manifest hash before publishing.

## 5. Limitations carried into Stage 8

1. Reliability of real-model answers is still single-sample (Stage 6 limitation), so users may see "please rephrase" fail-closed messages. Stage 8 UAT should record how often.
2. App-side limits are process-local and pace usage only. The spend guarantee depends on the Owner enabling the USD 5 hard limit (runbook §1.1). AI must not be enabled before that is confirmed.
3. The lockout is per browser session, so the password's strength is the guessing defence.
4. A question that has been used is not accepted again in the same session, even after a failure. The user must rephrase; this prevents double spend.
5. The legacy single-turn real provider code remains in the repository, unused when AI is on. Its removal is deferred.
6. `test_phase1_ui_layers` needs `P1_EVIDENCE_ROOT` (pre-existing).

## 6. Recommended Owner decision

Accept Stage 7 as **PASS WITH LIMITATIONS** and authorize Stage 8, following the runbook. Before AI is enabled in Cloud, Stage 8 needs these Owner actions: create the dedicated OpenAI project with the USD 5 hard limit enforced and its own key; generate the password verifier; enter the Secrets. It also needs a fresh authorization for the live Cloud test questions.
