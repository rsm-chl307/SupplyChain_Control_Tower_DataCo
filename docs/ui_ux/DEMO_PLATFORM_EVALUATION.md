# Demo platform evaluation: alternatives to Streamlit Community Cloud (2026-12-15)

**Owner request:** "開始評估如果不使用 STREAMLIT 作為展示平台，有沒有其他更專業的展示方式，要評估成本（如果可以跟 STREAMLIT CLOUD 一樣不用成本就更好）".

Status: evaluation only. Nothing is built or moved.

## 1. Current setup and its limits

**Current setup:**
- The demo runs on Streamlit Community Cloud from the separate Demo repository.
- It is built by `scripts/build_streamlit_demo_source.py`.
- Runtime dependencies are `streamlit`, `pandas`, `numpy`, `plotly` and `jsonschema`.
- The Copilot reads its OpenAI key and password verifier from `st.secrets`, server side.

**Limits that matter for a portfolio demo:**

| Limit | Effect on a visitor |
|---|---|
| The app sleeps after about 12 hours without visits. Waking it needs a human click on a "wake up" page. | A recruiter opening the link cold first sees a Streamlit sleep page, not the product. |
| The URL is `*.streamlit.app`. Streamlit branding and the default layout and widget look remain. | It reads as "a Streamlit prototype" rather than a product. |
| Resources are shared: 0.078–2 cores and 0.69–2.7 GB, as published in February 2024. | Cold start and first page take seconds. |
| Every release needs an Owner Reboot in the console. | Operational step, not visible to visitors. |

Cost today: US$0, plus the AI usage behind the Owner password.

## 2. Options

Prices and limits come from public pages and 2026 secondary sources (listed in §6). Re-check the vendor pricing pages before choosing, because several sources disagree on details.

### Group 1 — same app, different host (no UI rewrite)

| | Host | Cost | Sleep / cold start | Notes |
|---|---|---|---|---|
| H1 | **Streamlit Community Cloud** (today) | $0 | Sleeps after 12 h; a human must click to wake it | No custom domain. |
| H2 | **Hugging Face Spaces** (Docker or Streamlit SDK, CPU Basic) | $0 | Sleeps after 48 h; a visit wakes it automatically (cold start) | 2 vCPU and 16 GB RAM; secrets are supported. Some 2026 sources say free accounts can no longer create Docker/Streamlit Spaces without PRO (US$9/month). **Must be verified.** |
| H3 | **Google Cloud Run** (container) | $0 within the free tier: 180,000 vCPU-s, 360,000 GiB-s and 2 M requests a month. A billing account (card) is required. | Scales to zero; wakes automatically in seconds | A custom domain is possible. Streamlit keeps a WebSocket open, so each open session is billed as an active request. The free vCPU-seconds are about 50 hours of open sessions a month at 1 vCPU, which is enough for a portfolio. Set a budget alert, because charges are possible if usage exceeds the free tier. |
| H4 | **Render** free web service | $0 | Sleeps after 15 min; about 1 min to wake | 512 MB RAM and 0.1 CPU are likely too small for pandas, the engine and the Copilot. Not recommended. |
| H5 | **Railway / Fly.io** | Railway: about $1/month credit after a trial; Hobby $5/month. Fly.io: pay as you go, roughly $2+/month (free tier unclear). | Always on when paid | Not free in practice. |

**Effect of Group 1:**
- What changes is the sleep page and the URL, not how professional the UI looks.
- The work is small: a Dockerfile, a secrets file built from the platform's secret store, and a release script. That is about 0.5–1 day, plus Owner account setup.

### Group 2 — a more professional presentation layer

| | Approach | Cost | Effort | What the visitor gets | Trade-offs |
|---|---|---|---|---|---|
| P1 | **Static showcase site** on GitHub Pages or Cloudflare Pages. It holds a landing page, the problem → approach → results story, interactive charts of precomputed scenario results (JSON exported by the engine), screenshots, a 2–3 minute demo video, and a "Try the live app" link to the existing app. | $0. Static requests are unlimited on Cloudflare Pages and free on GitHub Pages. | About 3–5 days | Loads instantly and never sleeps. A custom design and its own URL, readable in 2 minutes by a recruiter or hiring manager. | Not interactive planning: the live engine and Copilot stay on the app. Exported results must be refreshed when the engine changes; a script does this. |
| P2 | **Web app rewrite**: FastAPI (the existing engine and Copilot, unchanged) with a React/Next.js front end. Front end on Vercel Hobby or Cloudflare Pages ($0); API on Cloud Run or HF Spaces ($0). | $0 within free tiers. Vercel Hobby is personal, non-commercial use only, which a portfolio fits. | About 3–5 weeks for the six pages plus the Copilot chat | Product-grade UI: own design system, fast navigation, real URLs per page. | **Architecture change** (the UI layer is replaced; AGENTS.md needs Owner approval). Two deployments to run. The Streamlit app becomes legacy or must be maintained in parallel. |
| P3 | **stlite** (Streamlit compiled to WebAssembly, served from GitHub Pages) | $0 | About 2–4 days to test | No server, so no sleep. | The same Streamlit look. The first load downloads the Python runtime (tens of seconds). **The Copilot cannot run**, because the API key would be exposed in the browser. The app's background threads (context timers) do not work in the browser. Not recommended. |
| P4 | **BI showcase**: Tableau Public ($0, data is public, which is fine for the synthetic demo), or Power BI publish-to-web (needs a Pro licence, about US$14/user/month). The repo already has `dashboard/supply_chain_control_tower.pbix`. | $0 (Tableau Public) or about $14/month (Power BI) | About 2–4 days | A familiar, "enterprise-looking" dashboard format for supply-chain roles. | Static: no scenario engine, no what-if, no Copilot. It complements the app; it does not replace it. |
| P5 | **Recorded demo video** (2–3 minutes, narrated), hosted on YouTube or Vimeo, unlisted | $0 | About 1 day | Works even when every host is asleep. It shows the Copilot without needing the password. | Not interactive. |

Optional for any option: a custom domain, about US$10–15 a year, for example a `.dev` or `.com` name, with a subdomain per part.

## 3. Assessment

| Criterion | H1 today | H2 HF Spaces | H3 Cloud Run | P1 showcase + app | P2 rewrite |
|---|---|---|---|---|---|
| Looks professional | low | low | low–medium (own domain) | **high** | **high** |
| First impression when cold | sleep page | short wait | seconds | **instant** | seconds (API cold start) |
| Interactive planning and Copilot | yes | yes | yes | via link | yes |
| Cost | $0 | $0* | $0 (card on file) | **$0** | $0 |
| Effort | — | 0.5–1 d | 1 d | **3–5 d** | 3–5 weeks |
| Risk | — | free-tier rules may change | surprise charges if misconfigured | low | high (architecture change) |

\* Subject to the account rule that must be verified.

## 4. Recommendation

**Stage 1 (recommended now, $0):**
- P1, the static showcase site on GitHub Pages or Cloudflare Pages, plus P5, a short demo video embedded in it.
- The Streamlit app stays as the "live demo" behind a button.

This fixes the two things a visitor notices first, the sleep page and the prototype look, without touching the engine or the Copilot. About 4–6 days.

**Stage 2 (optional, $0):**
- Move the live app from Streamlit Cloud to Google Cloud Run (H3), or to Hugging Face Spaces (H2) once its free-account rule is verified.
- Then the live demo wakes by itself, can use the same domain as the showcase site, and releases no longer need a manual Reboot. About 1 day plus Owner account setup.

**Stage 3 (only if the goal becomes a product-grade UI):**
- P2, a FastAPI + React rewrite.
- This is an architecture change and needs its own scope document and Owner approval.

Not recommended:
- P3 (stlite): it is the same look and loses the Copilot.
- H4/H5: not free in practice, or too small.

## 5. Decisions needed

1. Build stage 1 (static showcase site + demo video)? It is a new deliverable outside the current SCOPE.
2. Host for the showcase: GitHub Pages (simplest, same GitHub account) or Cloudflare Pages?
3. Buy a custom domain (about US$10–15/year) or use the free `*.github.io` / `*.pages.dev` address?
4. Stage 2 host: Cloud Run (needs a billing account with a card, and a budget alert), Hugging Face Spaces (verify the free-account rule first), or stay on Streamlit Cloud?
5. Is P2 (rewrite) out of scope for now?

## 6. Sources

The search date is 2026-12-15. These are mostly secondary 2026 pricing guides, plus the vendors' own pages where available.
- Streamlit Community Cloud limits: https://fastero.com/blog/streamlit-community-cloud , https://dev.to/hpoyrazk/where-to-host-a-streamlit-app-in-2026-so-it-does-not-sleep-community-cloud-vs-hugging-face-spaces-33mg
- Hugging Face Spaces: https://huggingface.co/docs/huggingface_hub/en/package_reference/space_runtime , https://fastero.com/blog/hugging-face-spaces , https://freetier.wiki/services/hugging-face-spaces/
- Google Cloud Run: https://cloud.google.com/run/pricing , https://exodus.elim.io/blog/the-cloud-run-free-tier-explained
- Render: https://actualdatabase.com/render-free-vs-starter-pricing/ , https://gregale.dev/articles/does-render-free-tier-sleep
- Railway / Fly.io: https://dev.to/abhijais1/railway-render-and-flyio-free-tiers-compared-what-you-get-in-2026-29bf , https://www.saaspricepulse.com/tools/flyio
- Vercel Hobby: https://costbench.com/software/developer-tools/vercel/free-plan/ , https://www.sofast.host/blog/is-vercel-free/
- Cloudflare Workers/Pages: https://developers.cloudflare.com/workers/platform/limits/ , https://developers.cloudflare.com/pages/functions/pricing
- stlite: https://github.com/whitphx/stlite , https://bergam0t.github.io/streamlit_book/stlite_github_pages.html
- Power BI / Tableau Public: https://www.datafuji.com/en/power-bi-pricing , https://algoscale.com/blog/tableau-vs-power-bi-key-differences/

## 7. Deep dive: H3 (same app on Google Cloud Run) and P2 (FastAPI + React) — 2026-12-15

**Owner request:** "評估 同一個程式換到 Google Cloud Run 以及 FastAPI + React 重寫前端這兩者".

### 7.1 Facts measured in this repository

| Item | Value |
|---|---|
| Streamlit UI code (`dashboard/*.py`) | 6,372 lines; `scenario_planning_app.py` 2,903 and `copilot_view.py` 1,427 |
| UI state | 264 `st.session_state` references. Chat log, clarification choices, AI unlock grant, Copilot context and harness, uploads, live adjustments. |
| UI-independent backend (`src/`, `src/ai_brief`, `src/ai_copilot`) | 19,850 lines. Only `credential_provider` imports Streamlit, lazily, for `st.secrets`. |
| Tests | 148 modules; 36 use Streamlit or `AppTest` |
| Import time (streamlit, pandas, plotly, Copilot) | 1.3 s, about 160 MB RSS (local WSL) |
| Auto-load of the extended demo plan (one engine run) | 4.5 s locally, about 160 MB |
| AI usage guards | Per-process, in memory (`CloudAIService` lock, daily counter, session reservations), plus the OpenAI project spend limit as the hard cap |
| Background work | One `threading.Timer` per Copilot context (cleanup after about 5 min) |

### 7.2 H3 — the same Streamlit app on Google Cloud Run

**What changes:**

| Part | Work |
|---|---|
| Container | A `Dockerfile` from `python:3.12-slim`. It installs `requirements.txt` and runs `streamlit run dashboard/scenario_planning_app.py --server.port $PORT --server.address 0.0.0.0 --server.headless true`. The packaged file list from `scripts/build_streamlit_demo_source.py` is reused, so the same 126 files ship. |
| Secrets | Secret Manager holds the current Streamlit secrets file. It is mounted as `/app/.streamlit/secrets.toml`, so the code that reads `st.secrets` is unchanged. |
| Service settings | `--max-instances 1` (keeps the in-memory AI counters single, and session affinity is moot). `--min-instances 0` (free; cold start). `--timeout 3600` (Streamlit WebSocket). `--session-affinity`. 1 vCPU and 1 GiB (the in-memory filesystem also holds uploads). Region `asia-east1` (Taiwan) or `us-central1`. |
| Release | One script: build, push and `gcloud run deploy`. It replaces "push the Demo repo, then the Owner clicks Reboot". A new revision serves traffic automatically. The old revision stays for a one-command rollback. |
| Owner setup (once) | Create the GCP project and billing account. Set a budget alert at US$1–5. Grant a deploy identity. Credentials are needed to deploy, so this needs fresh Owner approval (credential rule). |

**Cost at portfolio traffic:**
- **Cloud Run:** $0 within 180,000 vCPU-s, 360,000 GiB-s and 2 M requests a month. Each open browser tab holds a WebSocket and is billed as an active request. 180,000 vCPU-s is about 50 tab-hours a month at 1 vCPU.
- **Secret Manager:** $0. One secret is used, within 6 active versions and 10,000 accesses a month.
- **Artifact Registry:** $0 up to 0.5 GB. One image of about 300–400 MB, with old images cleaned up.
- **Cloud Build:** $0 within 2,500 build-minutes a month. Alternatively, build locally.
- **Egress:** cents a month.
- **Optional `--min-instances 1`** removes cold starts but is billed for idle time: about US$5–10/month for 1 vCPU / 0.5–1 GiB. Not recommended.
- **Risk:** a link shared widely could exceed the free tier. Mitigations are `--max-instances 1`, the budget alert and the existing OpenAI spend cap.

**Visitor experience:**
- No sleep page. A cold visit waits about 10–20 s: container start, 1.3 s imports and 4.5 s demo load, slower on 1 vCPU. A warm visit is instant.
- The URL is `*.run.app`, or a custom domain via a domain mapping or load balancer.
- **The look is unchanged.** This fixes the sleep page and the URL, not the prototype look.

**Effects on behaviour:**
- **AI counters reset on every cold start** (as today on a Reboot), so with scale to zero the per-process daily cap is weaker. The OpenAI project spend limit stays the hard cap. A shared counter (Firestore free tier) is optional, about 0.5 day.
- **Session affinity is best effort** and the WebSocket timeout is at most 60 min. A tab open for more than an hour reconnects and loses its Streamlit session state, the same as a Streamlit Cloud restart.
- Uploads and run folders live in instance memory and disappear when it scales to zero. This matches today's "results are not kept permanently" note.

**Effort:** about 1–1.5 days. That covers the Dockerfile, the secrets mount, the deploy script, a smoke test, a 7-question live Copilot check and docs. Add about 30 minutes of Owner console setup.

**Architecture:** unchanged. The Streamlit app and backend are the same; only the host differs. Streamlit Cloud can be kept as a fallback during the switch.

### 7.3 P2 — FastAPI back end + React front end

**Target shape:**
- **API:** FastAPI on Cloud Run, the same host as H3, so the container work is reused. It wraps the existing `src/` modules: planning runs, results, uploads and mapping, live adjustments, countermeasures, downloads, Copilot unlock/ask.
- **Server-side sessions:** a signed cookie plus an in-memory store, single instance. This replaces `st.session_state`.
- **Long calls:** an engine run takes seconds and a Copilot answer 20–90 s, so they run as jobs with polling or server-sent events.
- **Front end:** React + TypeScript (Vite) on Cloudflare Pages or Vercel Hobby ($0). It uses a component library (for example MUI or shadcn/ui), charts (Plotly.js or ECharts), tables (TanStack/AG Grid Community), and `react-i18next` reusing `dashboard/locales/*.json`.

**Work breakdown (full parity):**

| Part | Estimate |
|---|---|
| API layer over `src/`: about 25–35 endpoints, sessions, jobs, upload handling, CORS, CSRF and auth for the AI unlock | 1.5–2 weeks |
| Move the Copilot UI logic out of `copilot_view.py` into a backend service: chat log, clarification, refusal details, alias labels, context/harness lifecycle, password gate and budgets. **Re-verify the Stage 8 security controls.** | 0.5–1 week |
| React front end: header and navigation, six pages (Overview, This week, Risk, Materials, Scenarios with countermeasures, Data/upload), Copilot chat, the in-app guide, tour, zh-TW/en | 2.5–3.5 weeks |
| Tests: API tests replacing the 36 Streamlit/AppTest modules, Playwright end-to-end tests, and re-pointing the live-eval runner | 1 week |
| Deploy, docs, live Copilot check, cut-over | 0.5 week |
| **Total** | **about 6–8 weeks** for parity. This is longer than §2's rough 3–5 weeks, which did not count the Copilot logic move and test rewrite. |

A **reduced scope** (Overview, Scenarios and the Copilot chat in React; everything else stays in Streamlit behind a link) is about 3–4 weeks. It leaves two UIs to maintain.

**Cost:**
- **Hosting:** $0, with the API under the Cloud Run free tier and the front end on free static hosting.
- **Custom domain:** about US$10–15/year, optional.
- **New dependencies need approval:** fastapi, uvicorn and python-multipart (Python), plus a Node toolchain and npm packages.

**Benefits:**
- A product-grade look and own design system, without Streamlit's full-page rerun.
- Each page has its own URL and is responsive on mobile.
- The API can serve other clients later, such as Power BI or scripts.

**Risks:**
- **Architecture change** (AGENTS.md: stop and get approval) and new dependencies.
- Weeks with two UIs, or a feature freeze.
- **Regression risk in the validated Copilot path:** the unlock, budgets, verification display and refusal feedback must be rebuilt and re-tested, including a live check.
- The Owner's review time grows, because every page needs a UX pass again.

### 7.4 Side by side

| | H3 Cloud Run (same app) | P2 FastAPI + React |
|---|---|---|
| Fixes the sleep page | ✅ cold start of about 10–20 s | ✅ static front end instant; API cold start about 10 s on first data call |
| Fixes the prototype look | ❌ | ✅ |
| Hosting cost | $0 (card on file; budget alert) | $0 (same, plus free static hosting) |
| Effort | 1–1.5 days | 6–8 weeks (parity) / 3–4 weeks (reduced) |
| Architecture change | No | Yes (approval) |
| New dependencies | No (Docker and gcloud are tooling, not app dependencies) | Yes |
| Risk to the Copilot | Low (same code; one live check) | Medium–high (rebuild and full re-verification) |
| Reusable for the other | Its container and Cloud Run service become the P2 API host | — |

### 7.5 Recommendation

1. **Do H3 first.** It is small, $0, and changes no architecture. It removes the sleep page and the manual Reboot, and every part of it is reused by P2.
2. **Decide P2 separately,** after H3 and the static showcase (§4 stage 1). The showcase site already solves the "first impression" problem for recruiters. P2 is worth it only if the goal becomes a product-grade interactive UI. If chosen, write a scope document first (pages, parity vs reduced, cut-over plan) and take it through a grill and approval, as for earlier phases.

### 7.6 Decisions needed

1. Proceed with H3 (Cloud Run)? If yes, the Owner creates the GCP project and billing account with a budget alert, and approves the deploy credentials.
2. Region: `asia-east1` (Taiwan, closer for zh-TW reviewers) or `us-central1` (closer for US reviewers)?
3. Keep Streamlit Cloud running in parallel as a fallback for a few weeks?
4. P2: not now; revisit after H3 and the showcase. Or start a scope document now (reduced or full parity)?

**Sources added for §7:**
- Cloud Run WebSockets: https://docs.cloud.google.com/run/docs/triggering/websockets
- Cloud Run minimum instances: https://docs.cloud.google.com/run/docs/configuring/min-instance
- Cloud Run cost optimization: https://docs.cloud.google.com/run/docs/tips/services-cost-optimization
- Streamlit on Cloud Run (community): https://discuss.streamlit.io/t/how-to-configure-an-idle-timeout-for-a-streamlit-app-deployed-on-gcp-cloud-run/89252
- Secret Manager pricing: https://cloud.google.com/secret-manager/pricing
- Cloud Build: https://cloud.google.com/build
- Artifact Registry free tier: https://agentdeals.dev/vendor/google-artifact-registry
- Min-instance idle cost estimate: https://www.usage.ai/blogs/gcp/cloud-run-pricing/
