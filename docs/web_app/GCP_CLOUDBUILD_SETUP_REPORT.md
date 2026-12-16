# GCP Cloud Build Setup Report (W4, web API)

Date: 2026-12-16. Status: **configuration written and validated offline. Nothing deployed.** Production deployment waits for the Owner's approval.

The Owner asked for this report at `tmp/GCP_CLOUDBUILD_SETUP_REPORT.md`. It is kept here instead because `tmp/` is ignored by Git, and reports belong in `docs/`.

## 1. What was and was not done

Done:
- Inspected the repository, `api/cloudbuild.yaml`, `api/Dockerfile.dockerignore` and `api/tests/test_w4_deploy_config.py`.
- Fixed one image defect.
- Added a fourth secret to the setup steps and the read-only audit script.

Not done:
- No GCP command was run. This environment has no gcloud and no GCP sign-in.
- No Cloud Build trigger was created or run.
- Nothing was deployed.
- No secret value was read or written anywhere.
- The repository has no GitHub Actions or other CI (no `.github/`), so no existing CI/CD was touched.

## 2. Repository findings (sources)

| Item | Value | Source |
|---|---|---|
| Dockerfile | `api/Dockerfile` (python:3.12-slim, non-root `appuser`) | file |
| Build context | **Repository root** (the Dockerfile copies `api/`, `src/`, `examples/`, `dashboard/user_guide/locales/`) | Dockerfile header and COPY lines |
| Ignore file | `api/Dockerfile.dockerignore` (allowlist; applied by BuildKit) | file |
| Entrypoint | `uvicorn api.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers` | Dockerfile CMD; `api/main.py` `app = create_app()` |
| Port | 8080 (`ENV PORT=8080`) | Dockerfile |
| Python dependencies | `api/requirements.txt` (fastapi, uvicorn, python-multipart, pandas, numpy, jsonschema) | file |
| Health check | `GET /api/health` | `api/routers/system.py` |
| Build-time variable | `APP_GIT_COMMIT` (build arg) | Dockerfile; `api/settings.py` |
| Fixed in image | `WEB_COOKIE_SECURE=1` (Secure, SameSite=None cookies; no `/api/docs`) | Dockerfile; `api/settings.py`, `api/main.py` |
| Web settings | `WEB_SESSION_SECRET` (**required** when `WEB_COOKIE_SECURE=1`, 32+ characters; otherwise the API refuses to start), `WEB_ORIGINS` (CORS, comma-separated) | `api/settings.py` `Settings.from_env` |
| Copilot settings | `OPENAI_API_KEY`, `AI_ACCESS_SALT_HEX`, `AI_ACCESS_SCRYPT_HEX`, `AI_REAL_PROVIDER_ENABLED`, `AI_MODEL_ID`, `AI_PRICE_MODEL_ID`, `AI_PRICE_INPUT_USD_PER_MILLION`, `AI_PRICE_OUTPUT_USD_PER_MILLION`, `AI_SESSION_ESTIMATED_USD_LIMIT`, optional `AI_PROCESS_DAILY_QUESTION_LIMIT` (default 30) | `api/copilot/service.py` `env_settings`; `src/ai_copilot/cloud_ai_service.py` |
| Copilot defaults | AI off at first; model `gpt-6-luna`; prices 0.10 / 0.50 USD per million; session limit 0.06 | `docs/ai_copilot/real_ai_roadmap/stage_7/STAGE8_DEPLOYMENT_RUNBOOK.md` §1.3 |
| Service and resource names | Cloud Run `control-tower-api`; Artifact Registry `control-tower`; `web-api-runtime`; `web-api-deployer`; region `asia-east1` | `docs/web_app/GCP_SETUP_PROMPTS_zh-TW.md` (the names the Owner set up with) |
| Process state | Sessions, background jobs and Copilot limits are in process memory; one instance only | `api/sessions.py`, `api/jobs.py`; SCOPE W4 (`--max-instances 1`) |
| Background work | Plan runs and Copilot questions run on a thread pool; the browser polls every 500 ms | `api/jobs.py`; `web/src/api/client.ts` `waitForJob` |

**Image defect fixed:** the Dockerfile copies `dashboard/user_guide/locales/` (added in W3), but the ignore file did not allow it, so a BuildKit build would have failed. It is now allowed, and `test_w4_deploy_config` fails if a copied folder is missing from the ignore file again.

## 3. Configuration summary (`api/cloudbuild.yaml`)

| Step | What | Image |
|---|---|---|
| `build` | `docker build --file=api/Dockerfile --build-arg=APP_GIT_COMMIT=$SHORT_SHA` with context `.` (repository root), tag `asia-east1-docker.pkg.dev/$PROJECT_ID/control-tower/control-tower-api:$COMMIT_SHA` | `gcr.io/cloud-builders/docker` |
| `push` | Push that tag (an explicit step, so the image exists before the deploy step) | `gcr.io/cloud-builders/docker` |
| `deploy` | `gcloud run deploy control-tower-api` | `gcr.io/google.com/cloudsdktool/cloud-sdk:slim` |

Cloud Run settings:

| Setting | Value | Why |
|---|---|---|
| Runtime identity | `web-api-runtime@$PROJECT_ID.iam.gserviceaccount.com` | It is the only account that can read the secrets |
| Secrets (Cloud Run integration, by name, `:latest`) | `OPENAI_API_KEY`, `AI_ACCESS_SALT_HEX`, `AI_ACCESS_SCRYPT_HEX`, `WEB_SESSION_SECRET` ← `web-openai-api-key`, `web-ai-access-salt-hex`, `web-ai-access-scrypt-hex`, `web-session-secret` | No value in the YAML, Dockerfile or image |
| Plain variables | `WEB_ORIGINS`, `AI_REAL_PROVIDER_ENABLED`, `AI_MODEL_ID`, `AI_PRICE_MODEL_ID`, the two `AI_PRICE_*`, `AI_SESSION_ESTIMATED_USD_LIMIT` | Trigger substitutions, so the Owner can change them in the trigger without a commit |
| Port | 8080 | Dockerfile |
| CPU and memory | 1 vCPU, 2 GiB | Measured about 10 MB per loaded session (process memory plus `/tmp`, which is in memory on Cloud Run); the 200-session cap needs about 2 GB in the worst case |
| Instances | min 0, max 1 | In-memory state; scales to zero when idle |
| CPU allocation | `--no-cpu-throttling` (instance-based billing), `--cpu-boost` | Background threads would stall between polls under request-based billing |
| Access | `--ingress=all`, `--allow-unauthenticated` | Public demo; Copilot stays behind the password |
| Concurrency, timeout | 80, 300 s | Requests are short; long work runs as jobs |

Build options:
- `serviceAccount` is `web-api-deployer` (also set on the trigger).
- `logging: CLOUD_LOGGING_ONLY` is required for a user-chosen build account. The deployer has Logs Writer.
- Build timeout is 20 minutes.

Substitution defaults:

| Name | Default |
|---|---|
| `_REGION` | `asia-east1` |
| `_AR_REPOSITORY` | `control-tower` |
| `_SERVICE` | `control-tower-api` |
| `_RUNTIME_SA` | `web-api-runtime` |
| `_WEB_ORIGINS` | empty (the API then allows only localhost) |
| `_AI_REAL_PROVIDER_ENABLED` | `false` |
| `_AI_MODEL_ID`, `_AI_PRICE_MODEL_ID` | `gpt-6-luna` |
| `_AI_PRICE_INPUT_USD_PER_MILLION` | `0.10` |
| `_AI_PRICE_OUTPUT_USD_PER_MILLION` | `0.50` |
| `_AI_SESSION_ESTIMATED_USD_LIMIT` | `0.06` |

## 4. Validation performed

| Check | Result |
|---|---|
| YAML syntax, strict mode with unique keys (the `yaml` parser already in `web/node_modules`; no new dependency) | Pass. Top-level keys are all Cloud Build keys; every step key is valid; all arguments and substitution values are strings |
| `api.tests.test_w4_deploy_config` (new, 5 tests) | Pass. Checks: secrets by name only, with no key-like or verifier-like value; plain variable names are ones the code reads, and no secret is a plain variable; port, max instances, CPU allocation, service accounts and Dockerfile path; every substitution is declared and used; every copied folder is in the build context and exists |
| Negative check | The test fails with the old ignore file (`dashboard/user_guide/locales/`) |
| Full API suite | 67 tests OK |
| Memory probe (local, extended demo) | 5 sessions: process memory went from 97 to 145 MB, plus about 2.5 MB of `/tmp` per session; a plan run takes about 4 s |
| Read-only audit script, updated for `web-session-secret` | Tested against a fake gcloud; reports the missing secret as FAIL |

**Not verifiable here** (no gcloud or Docker in this environment); confirmed on the first real build:
- The `gcloud run deploy` flags.
- An empty `WEB_ORIGINS` value being accepted.
- The BuildKit re-include of `dashboard/user_guide/locales/`.

## 5. Pre-deployment checklist

| # | Item | Who | Status |
|---|---|---|---|
| 1 | Run the read-only audit in Cloud Shell (`deploy/gcp/audit_readonly.py`) and paste the result | Owner | Pending |
| 2 | Create `web-session-secret` and give `web-api-runtime` Secret Accessor on it (prompt 4b, Cloud Shell; the value is never shown) | Owner | **Missing, blocks start-up** |
| 3 | Artifact Registry repository `control-tower` (Docker, asia-east1, keep the latest 2) (prompt 6) | Owner | Unknown until the audit |
| 4 | Budget alert of US$5 on the project | Owner | Unknown (the audit cannot read budgets) |
| 5 | Cloud Build GitHub connection (2nd gen, asia-east1, only this repository) | Owner | In progress |
| 6 | Trigger `deploy-web-api`: push to `^main$`; files `api/**`, `src/**`, `examples/**`, `dashboard/user_guide/locales/**`; config `api/cloudbuild.yaml`; service account `web-api-deployer` | Owner | **After the production deployment approval** |
| 7 | Smoke test after the first deploy: `GET /api/health`, `/api/version` (commit), a demo plan load. AI stays off | Claude | After 6 |
| 8 | Front end on Cloudflare Pages, then set `_WEB_ORIGINS` and redeploy | Owner, Claude | After 7, and depends on issue 3 below |
| 9 | Live Copilot check: at most 10 questions, ≤ US$1, after the Owner sets `_AI_REAL_PROVIDER_ENABLED=true` | Owner, Claude | Later |

## 6. Open issues

1. **Blocker: `web-session-secret` does not exist yet.**
   - The image sets `WEB_COOKIE_SECURE=1`, and `Settings.from_env` then requires `WEB_SESSION_SECRET` (32+ characters). Without it every instance exits at start-up.
   - This secret was not in the original list of three. Prompt 4b creates it in Cloud Shell from `openssl rand`, so no one sees the value.
   - The project then has five secrets in total, including the GitHub connection token that Cloud Build stores. That is within the free six.
2. **Audit not run yet.** The service accounts, IAM, APIs, secrets and the Artifact Registry repository are unconfirmed.
3. **High (architecture; needs an Owner decision before the front end goes live): the session cookie is cross-site.**
   - The front end (`*.pages.dev`) and the API (`*.run.app`) are different sites. The session cookie is therefore a third-party cookie (SameSite=None; Secure).
   - Safari on Mac and iOS, and Chrome Incognito, block third-party cookies by default. In those browsers every request would start a new session, so the app cannot load a plan or use the Copilot.
   - Proposed fix: a Cloudflare Pages Function that proxies `/api/*` to Cloud Run. The browser then sees one site, the cookie becomes first-party, and `WEB_ORIGINS` and CORS are no longer needed. It is within the Cloudflare free tier (100,000 requests a day).
   - Alternatives:
     - Firebase Hosting rewrites, which changes the front-end host decision Q5.
     - A header token instead of a cookie, which changes the API and the client.
     - A custom domain for both, which is out of scope.
   - `api/cloudbuild.yaml` works either way. This is a front-end deployment change and needs approval (AGENTS.md, architecture changes).
4. **`WEB_ORIGINS` is unknown** until the Cloudflare Pages project exists. With the proxy in issue 3 it is not needed.
5. **Copilot spend settings need confirmation.**
   - The values come from the Streamlit runbook.
   - `AI_SESSION_ESTIMATED_USD_LIMIT=0.06` was sized for an 8-question Streamlit session at the earlier reserve. The web app allows 10 questions, and a tool question may reserve up to US$0.04.
   - The prices were checked on 2026-12-01.
   - The Owner should confirm both before turning AI on. They are trigger substitutions, so no commit is needed.
6. **Cost model.**
   - Instance-based billing charges while an instance is up, including about 15 minutes idle after the last request.
   - The free tier for this mode is 240,000 vCPU-seconds and 450,000 GiB-seconds a month. At 1 vCPU and 2 GiB that is about 62 hours of instance time. Each visit uses roughly 15–30 minutes, so this is about 120–250 visits a month free.
   - Beyond that the cost is a few US cents per hour. The US$5 budget alert covers it.
7. **Secrets are pinned to `:latest`.** A new secret version takes effect on the next deploy or new instance. To rotate: add a version, destroy the old one, then redeploy or start a new revision.
8. **Manual builds.** `$COMMIT_SHA` and `$SHORT_SHA` are filled by the trigger only. A manual `gcloud builds submit` needs `--substitutions=COMMIT_SHA=…,SHORT_SHA=…`. Use the trigger's Run button instead.
9. **Expected audit warning.** The Cloud Build service agent may get project-level Secret Manager access when the GitHub connection is created, because it stores the GitHub token. The audit labels this as expected.

## 7. Approval needed

Production deployment means creating the trigger and its first run, which deploys `control-tower-api`. It waits for:
- The Owner's approval.
- Issues 1 and 2 being resolved.
- A decision on issue 3 before the front end is published. The back end can be deployed and smoke-tested first.
