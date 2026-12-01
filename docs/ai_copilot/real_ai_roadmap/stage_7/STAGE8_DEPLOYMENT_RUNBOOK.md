# Stage 8 Deployment Runbook — Cloud Copilot with Real AI

Prepared in Stage 7 (WP7.7), 2026-12-01. Audience: the Owner and Claude. Stage 8 is the final roadmap stage.

The order matters: **the provider hard limit comes before the API key is used, and the app is deployed with AI switched off before AI is switched on.**

## 1. Owner actions (Claude has no access to these consoles)

### 1.1 OpenAI: dedicated project with a hard limit (required before AI is enabled)

1. In the OpenAI platform, create a **new project** used only by this Cloud app, e.g. `supplychain-copilot-cloud`.
2. Project settings → **Limits** → Spend → **Edit spend limit**. Set the monthly spend limit to **5** (USD), turn **"Enforce a hard limit" ON**, then Save. Alerts alone do not stop traffic ([OpenAI Spend limits](https://developers.openai.com/api/docs/guides/spend-limits)). Once the limit is reached, requests return `429 project_spend_limit_exceeded`, and the app then shows "monthly AI budget reached". Recorded spend can slightly exceed the limit while enforcement propagates.
3. Create an **API key inside this project**. Do not reuse the local validation key.
4. Tell Claude: "hard limit 5 USD enforced on the dedicated project". Do not send the key.

### 1.2 Unlock password (your choice)

Run locally from the repository root:

```
.venv312/bin/python -B -m scripts.make_ai_access_verifier
```

Type your chosen password twice. It needs at least 12 characters, and 16 or more are recommended. The script prints two lines (`AI_ACCESS_SALT_HEX`, `AI_ACCESS_SCRYPT_HEX`). The password itself is never shown or stored. Share the password only with the people who should use the AI Copilot. To change it later, rerun the script and replace both lines.

### 1.3 Streamlit Cloud Secrets

In the Streamlit Community Cloud app → Settings → **Secrets**, paste the following. Keep AI **off** for the first deployment:

> Copy only the nine setting lines, from `OPENAI_API_KEY` to `AI_SESSION_ESTIMATED_USD_LIMIT`. Do not copy the code-fence marker line (```` ```toml ````) or a bare `toml` line, because Streamlit rejects them as invalid TOML. Replace every `<…>` placeholder with the real value and keep the quotes. `AI_REAL_PROVIDER_ENABLED` is an unquoted boolean.

```toml
OPENAI_API_KEY = "<key from 1.1, dedicated project>"
AI_ACCESS_SALT_HEX = "<from 1.2>"
AI_ACCESS_SCRYPT_HEX = "<from 1.2>"
AI_REAL_PROVIDER_ENABLED = false        # kill switch; true only after step 2.4
AI_MODEL_ID = "gpt-6-luna"
AI_PRICE_MODEL_ID = "gpt-6-luna"
AI_PRICE_INPUT_USD_PER_MILLION = "0.10"
AI_PRICE_OUTPUT_USD_PER_MILLION = "0.50"
AI_SESSION_ESTIMATED_USD_LIMIT = "0.06"
```

| Secret | Purpose | Safe default / if missing |
|---|---|---|
| `OPENAI_API_KEY` | Dedicated-project key | Missing → AI shows "configuration unavailable"; Planning works |
| `AI_ACCESS_SALT_HEX` / `AI_ACCESS_SCRYPT_HEX` | Password verifier | Missing → AI cannot be unlocked |
| `AI_REAL_PROVIDER_ENABLED` | **Kill switch**. It must be the TOML boolean `true` to enable AI. | `false` / missing → Fake path only; no OpenAI call |
| `AI_MODEL_ID`, `AI_PRICE_MODEL_ID` | Must both be `gpt-6-luna` | Mismatch → AI refuses (fail closed) |
| `AI_PRICE_*_USD_PER_MILLION` | Standard rates checked on 2026-12-01; used for the app-side reservation | Must match the official price page |
| `AI_SESSION_ESTIMATED_USD_LIMIT` | Per-session reservation ceiling. Each question reserves USD 0.0073 (2 turns, byte-proxy), so 0.06 allows the 8-question session limit. | — |
| `AI_PROCESS_DAILY_QUESTION_LIMIT` (optional, added in Stage 8) | Temporary override of the per-process daily question cap. Must be a TOML integer from 1 to 500. Used only for the Stage 8 evaluation. **Remove the line afterwards** to return to the default of 30. | Absent → 30. Invalid (e.g. quoted, 0, >500) → AI refuses with "configuration unavailable". |

Never commit a `secrets.toml`. The release builder rejects that file name.

## 2. Stage 8 sequence (Claude, with the Owner's actions above)

1. **Publish the candidate.** Build from `main` with `scripts/build_streamlit_demo_source.py` and compare its manifest with the Stage 7 readiness report. Publish it to the Demo repository the Streamlit app deploys from. Git and Cloud operations are pre-authorized; access to the private Demo repository must be confirmed at that point.
2. **Deploy with AI off.** Smoke test the public Planning pages, Copilot unlock with the password, a wrong password and the lockout, and the Fake path. There are no OpenAI calls at this step.
3. **The Owner confirms 1.1** (hard limit enforced) **and authorizes the live Cloud test**: count of real questions and a USD ceiling. A real API request needs a fresh authorization.
4. **The Owner sets `AI_REAL_PROVIDER_ENABLED = true`.** Claude runs the authorized live questions (suggested: one Planner read, one Buyer read, one what-if) and checks the answers, the facts, and the usage captions.
5. **Browser UAT** on the public URL: English and Traditional Chinese, a fail-closed message, role switch, expiry.
6. **Stage 8 acceptance report** under `docs/ai_copilot/real_ai_roadmap/stage_8/`.

> **Lesson from Stage 8 (2026-12-01): after every publish, use "Reboot app".** Streamlit Cloud's automatic "Pulling code changes … Updated app!" re-runs the page script, but objects held in `st.cache_resource` survive it. The shared `CloudAIService` is one of these objects, so it kept the pre-update code, and the new `AI_PROCESS_DAILY_QUESTION_LIMIT` override was ignored until a full reboot. A full reboot also resets the process-local counters.

## 3. Operations

| Situation | Action |
|---|---|
| Stop AI immediately | Set `AI_REAL_PROVIDER_ENABLED = false` in Secrets (no redeploy needed). Planning stays up. |
| Password leaked or needs a change | Rerun the helper and replace both `AI_ACCESS_*` Secrets. Existing sessions expire within 30 minutes. |
| Key leaked | Revoke the key in the dedicated OpenAI project, create a new one and update `OPENAI_API_KEY`. |
| "Monthly AI budget reached" shown | The provider hard limit was hit. AI returns automatically after the monthly reset, or earlier if the limit is raised. |
| Frequent "please rephrase" | This is an expected Stage 6 limitation: the model output failed source verification, and nothing is retried. Record the frequency during UAT. |

## 4. What each limit does and does not guarantee

- **Guarantee:** the OpenAI project hard limit (USD 5/month, enforced by the provider for all processes and users).
- **Pacing only** (resets when the app restarts): 30 questions per process per day; per session, 8 questions, 3 per minute, 1 second spacing, and the USD 0.06 reservation; no identical question resent in a session.
- **Access:** a single shared password. The lockout (5 failures → 15 minutes) is per browser session, so password strength is what stops guessing.
