# Phase 1 — Backend Deployment Report (Cloud Run)

**Date:** 2026-12-16
**Scope:** the Owner's "Production Deployment Authorization — Phase 1: Backend Only": Cloud Build, Artifact
Registry, the Cloud Run back end and health checks.
**Not in scope, and not done:** the Cloudflare Pages front end, the Pages API proxy, Copilot AI activation,
OpenAI requests and any other paid infrastructure. Phase 2 and Phase 3 wait for explicit Owner approval.

Claude has no gcloud access in this environment. The Owner ran every GCP command in Cloud Shell. Claude wrote the
configuration and the read-only audit, ran the smoke tests from outside against the public URL, and wrote this
report from the outputs the Owner pasted.

## 1. Git commit and publication status

| Commit | Content | On GitHub `main` |
|---|---|---|
| `977d272` | `api/cloudbuild.yaml`, image ignore-file fix, `api/tests/test_w4_deploy_config.py` | Yes |
| `1e23b4a`, `7c409ad`, `9efd64e` | Read-only audit script: gates for triggers and Artifact Registry, other secrets, post-deploy checks | Yes |
| `22ba7b6` | Audit reads cleanup policies with `describe`; shows trigger approval | Yes (the commit the service runs) |

- Pushed with normal fast-forward pushes, with no force push and no history rewrite.
- The audit versions were first published on a separate branch, `w4-audit`, so that `cloudbuild.yaml` reached
  `main` only after the pre-deployment gates passed. That branch still exists; deleting it needs the Owner's OK.

## 2. GCP resource configuration

| Item | Value |
|---|---|
| Project | `control-tower-web-yj12mklj9` (region `asia-east1`) |
| Runtime service account | `web-api-runtime`: no project roles; Secret Accessor on the 4 app secrets only |
| Deploy service account | `web-api-deployer`: project roles `run.admin`, `artifactregistry.writer`, `logging.logWriter`; Service Account User on the runtime account only; no Secret Manager role |
| Secrets (names only) | `web-openai-api-key`, `web-ai-access-salt-hex`, `web-ai-access-scrypt-hex`, `web-session-secret`; 1 enabled version each |
| Artifact Registry | Docker repository `control-tower`; cleanup rules: keep the latest 3, delete older than 14 days; dry run off |
| Cloud Build | 2nd-gen GitHub connection; trigger `deploy-web-api` on push to `^main$`, config `api/cloudbuild.yaml`, runs as `web-api-deployer`, included files `api/**`, `src/**`, `examples/**`, `dashboard/user_guide/locales/**` |
| Cloud Run service | `control-tower-api`: 1 vCPU, 2 GiB, min 0 / max 1 instance, concurrency 80, timeout 300 s, CPU always allocated, startup CPU boost, public ingress, unauthenticated invoke |

**Pre-deployment audit** (`deploy/gcp/audit_readonly.py`, run by the Owner):
- First run: 4 FAIL. The deployer had a project-level Service Account User role; the deployer lacked Service
  Account User on the runtime account; the runtime account lacked access to `web-openai-api-key`; the Artifact
  Registry repository was missing.
- The Owner fixed all four with the commands provided.
- Second run: **0 FAIL**, with 2 warnings:
  - the Cloud Build service agent's conditional Secret Manager admin role, which Google creates for the GitHub
    connection;
  - a cleanup-policy warning that turned out to be a false alarm in the audit itself (fixed in `22ba7b6`).

## 3. Cloud Build execution result

- The Owner reported that the build and deployment completed. The build status and duration were not pasted, so
  they are not recorded here.
- The running service reports commit `22ba7b6`, which confirms the image came from the published `main`.

## 4. Cloud Run deployment revision

- Revision: **`control-tower-api-00001-4d7`**, Ready = True.

## 5. Health check result

The smoke tests were run by Claude from outside GCP on 2026-12-16:

| Check | Result |
|---|---|
| `GET /api/health` | 200 `{"status":"ok"}`; 8.3 s on a cold start |
| `GET /api/version` | commit `22ba7b6`, engine `sequential_v1` |
| Session cookie | `HttpOnly; SameSite=None; Secure` |
| Security headers | present |
| Demo plan job (extended demo) | done in 8.6 s |
| Materials page | 200; the supplier range opens on one week (2017-01-08) |
| `GET /api/docs` | 404 (API docs are off in production) |
| Request from an unknown origin | no CORS header returned |

## 6. Runtime identity verification

Post-deployment audit (`--post-deploy`, run by the Owner): the service runs as
`web-api-runtime@control-tower-web-yj12mklj9.iam.gserviceaccount.com`. **PASS.**

## 7. Secret integration status (names only)

- All four environment secrets are Secret Manager references, by name: `OPENAI_API_KEY`, `AI_ACCESS_SALT_HEX`,
  `AI_ACCESS_SCRYPT_HEX`, `WEB_SESSION_SECRET`. **PASS.**
- No secret appears as a plain environment value. **PASS.**
- No secret value was read, printed or stored by Claude or by the audit; the audit refuses any command that
  contains `access`.

## 8. AI-disabled verification

- The service has `AI_REAL_PROVIDER_ENABLED='false'` (post-deploy audit: **PASS**).
- `GET /api/copilot` reports `configured: true` and `real_enabled: false`.
- No question was sent to the Copilot, and no OpenAI request was made during Phase 1.

## 9. Deployment URL

- API: `https://control-tower-api-104425004560.asia-east1.run.app`. The older form
  `https://control-tower-api-zjs6gbbrxq-de.a.run.app` points to the same service.
- There is **no website yet**. The URL serves only the API (for example `/api/health`). The front end is Phase 2.

## 10. Remaining risks and unresolved items

1. **Front end not deployed (Phase 2).** Users cannot open the web app in the Cloud yet. Deploying it needs the
   Owner's approval.
2. **Cross-site cookie.** A front end on `pages.dev` calling an API on `run.app` uses a third-party cookie, which
   Safari and private windows block. The proposed fix is a Cloudflare Pages Function that proxies `/api/*`, so the
   cookie is first-party. Phase 2 decision.
3. **`WEB_ORIGINS` is empty.** No browser origin is allowed yet. It must be set to the front-end origin in Phase 2.
4. **AI activation (Phase 3).** Before turning it on, confirm the session limit (US$0.06), the prices
   (0.10 / 0.50 per million tokens) and the separate OpenAI project cap.
5. **One warning-level log entry** in the 2 hours after deployment. The audit printed it as `{}`, which means it
   was a structured audit entry rather than application text. Cause unknown. It can be checked in Logs Explorer
   (severity ≥ WARNING, service `control-tower-api`).
6. **Cold start about 8 s** with min instances 0. This is acceptable for a demo; setting min 1 would cost money
   (not approved).
7. **State lives in memory.** Sessions, uploads and jobs are lost when the instance restarts or a new revision
   deploys. This is by design (SCOPE §6), with max instances 1.
8. **Trigger approval.** The audit shows whether `deploy-web-api` requires manual approval. Approval is
   recommended so that a push to `main` does not deploy on its own; the Owner should confirm the setting.
9. **Extra secret `cloudflare-pages-api-token`.** It exists in the project; neither app account can read it (audit
   PASS). Its purpose is the Owner's to confirm.
10. **Budget alert.** SCOPE §7 item 6 asks for a budget alert. Its presence was not checked by the audit.
11. **W4 acceptance is not done:** security review, Playwright end-to-end tests, accessibility, the parity
    checklist and the live Copilot check. Until they pass, the web app is not yet a replacement for the Streamlit
    app.
12. **Branch `w4-audit`** can be deleted (Owner's OK needed).
