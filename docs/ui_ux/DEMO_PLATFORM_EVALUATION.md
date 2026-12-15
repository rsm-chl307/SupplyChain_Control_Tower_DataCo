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
