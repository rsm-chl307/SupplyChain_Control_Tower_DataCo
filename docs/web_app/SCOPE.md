# FastAPI + React Web App — Development Scope

Status: **APPROVED** (2026-12-15). The Owner answered 「全部照建議並核准」: every §9 recommendation is accepted and approvals A1–A5 are granted. GCP credentials are still read only with fresh approval at the time of use.
Source: the Owner asked "如果開發 fastapi+react 版本的話 原版本可以不受影響嗎", then decided "用你的建議先用 a，然後開始寫 FastAPI + React 版本的範圍文件". Background: `docs/ui_ux/DEMO_PLATFORM_EVALUATION.md` §7 (option P2).

Purpose: fix what this phase builds, what it does not build, how the existing Streamlit app is protected, and how "done" is judged. Anything not listed in §5 is out of scope. A new idea found during development goes to §8 (future items) and is not built.

---

## 1. Goal

Build a second, product-grade front end for the same planning engine and Copilot:
- A React single-page app with its own design system, per-page URLs, fast navigation and a responsive layout.
- A FastAPI back end that calls the existing `src/` engine, brief and Copilot modules.

The Streamlit app keeps running unchanged and stays the reference until the Owner decides otherwise (§9 Q1).

## 2. Approvals this phase needs

These go beyond the current architecture, so they need explicit Owner approval (AGENTS.md, "Architecture Changes" and "Approval / Permission Policy"):

| # | Item | Why it needs approval |
|---|---|---|
| A1 | A second UI and an HTTP API layer | Architecture change (new layer; the UI is no longer only Streamlit) |
| A2 | New Python dependencies, kept in a separate `api/requirements.txt`: `fastapi`, `uvicorn`, `python-multipart`, plus `httpx` for tests | New dependency rule |
| A3 | A Node.js toolchain and npm packages in `web/`: React, TypeScript, Vite, a UI library, a chart library, a router, a data-fetching library, i18n, Vitest | New dependency and environment |
| A4 | Hosting: the API on Google Cloud Run, the front end on free static hosting | New cloud resources; GCP credentials need fresh approval |
| A5 | A separate OpenAI API key or project with its own spend cap, and a separate access password for the new app | Credentials and AI spend |

## 3. Frozen rules

**Business rules.** The following stay unchanged:
- Net Demand definition, priority order, allocation, backlog / lost-sales %, line, changeover and material rules, KPI definitions and scenario definitions.
- Countermeasure rules (WP-2), risk thresholds and defaults.

The new app only **presents** engine outputs and passes parameters, exactly as the Streamlit UI does (AGENTS.md, UI rules).

**Copilot rules.** No new tools, no new answer rules, and no change to verification, retry, salvage or refusal behaviour:
- Number checks run in `src/ai_copilot`, unchanged.
- Spend guards keep the same limits: per-question reserve, session, daily and monthly budgets, 5 wrong passwords → about 15 min lockout, unlock for up to 30 min.

**Data.** Only synthetic demo data and user uploads, as today. No DataCo raw or processed files are served. The upload privacy notice is kept.

## 4. Isolation of the existing Streamlit app (Owner decision 2026-12-15: option A)

The Streamlit app, its tests and its Cloud release must not change because of this phase.

| Rule | How it is enforced |
|---|---|
| New code lives only in `api/` (FastAPI) and `web/` (React). No file under `dashboard/` is edited for this phase. | Review of every diff; a test fails if the phase touches `dashboard/` (see §7). |
| `src/` changes are **additive only**: new functions or modules. No signature or behaviour change to existing functions. **Exception, Owner 2026-12-26** (「允許這次修正改動共用的 src」): the Copilot fixes after evaluation V2 may change the files named in `api/tests/test_isolation.py` (ten, and `cloud_question.py` by a second decision on 2026-12-27). They improve the Copilot of both apps. Any other file needs a new decision. | All existing test modules (148 today) must pass before every merge. |
| Copilot UI logic (chat log, clarification, refusal details, alias labels, unlock gate) is **copied** into `api/` (option A). `dashboard/copilot_view.py` is not imported by the API, because it imports Streamlit, and it is not changed. | The duplication is accepted. A later move to shared code (option B) needs a separate decision. |
| Streamlit dependencies stay in `requirements.txt`. API dependencies go in `api/requirements.txt`. Front-end dependencies go in `web/package.json`. | `requirements.txt` is unchanged (checked by test). |
| The Streamlit Cloud package is unaffected. The build allowlist (`docs/deployment/STREAMLIT_CLOUD_ALLOWLIST.txt`, hash-locked, roots `dashboard`, `src`, `examples`, `docs`, `.streamlit`) cannot include `api/` or `web/`. | Release check: the allowlist hash is unchanged, and the package diff contains only intended `src/` additions. |
| Locale texts are reused **read-only**: the web build copies `dashboard/locales/*.json` and adds web-only keys in `web/src/locales/`. | The source files are never edited by the web build. |
| A separate Cloud Run service, URL, OpenAI key or spend cap, and password. | Testing the new app never uses the Streamlit app's AI budget. |
| No feature freeze: the Streamlit app may still get Owner-requested changes. They are listed in the web backlog and ported in a later phase. | Backlog section in §Progress. |

## 5. In scope (phased)

Build order: W0 → W1 → W2 → W3 → W4. Each phase ends with tests, a screenshot review set and a progress entry. If the Owner keeps the UI-redesign autonomy, phases run without a per-phase review (§9 Q10).

### W0 Foundations (about 3–4 days)
- **Repository layout:** `api/` (FastAPI app, routers, session store, job runner, tests) and `web/` (Vite + React + TypeScript).
- **API foundations:**
  - Health endpoint and version endpoint (git commit, engine schema version).
  - Signed session cookie with a server-side in-memory store, single instance.
  - CORS restricted to the web origin; CSRF protection for state-changing calls.
  - A job runner for long calls (plan runs, Copilot questions) with polling. Server-sent events only if polling proves too slow.
- **Web foundations:**
  - App shell: header, navigation for the 6 pages, language switch (zh-TW default, en).
  - Design tokens and a theme; error and loading states; routing with one URL per page.
- **Tooling:** a local dev script that runs API and web together; a Dockerfile for the API (reused from the Cloud Run work if H3 is done first).

### W1 Overview, Scenarios and Copilot (about 2 weeks)

The first visible version and the main portfolio story.

**Overview:**
- Automatic load of the extended demo plan.
- Risk alert sentence and KPI cards with trends.
- Plant × week capacity heat map; clicking a cell opens the root-cause view in W2. Until then it links to the Risks page.
- Top-5 risk list.
- Four-scenario stress-test cards with a scenario switch.
- "Main shortage causes" card; first-use tour.

**Scenarios:**
- Scenario comparison and the trade-off table.
- Live adjustments (demand %, capacity %, lost-sales %) with a recalculation of the 4 scenarios.

**Copilot:**
- Password unlock, viewpoint switch and suggested questions.
- Chat log with up to 10 turns and a "new conversation" button.
- Clarification options for ambiguous terms.
- Verified answer display: "✓ all numbers checked", collapsible Sources, labels for interpretation and recommendations, repair notes.
- Refusal feedback phase 1 (A+B+C).
- The same budgets and lockout.

### W2 This week, Risks and Materials (about 1.5–2 weeks)

**This week:** the four action groups, mark done (session only), CSV export.

**Risks:**
- Product risk list and product dashboard; custom risk thresholds.
- Plant bottlenecks with the line view.
- Root-cause investigation (plant → product → week) and scenario risk.

**Materials:**
- Shortage list, material supply/demand timeline, planned purchase orders.
- Expedite suggestions, coverage weeks, supplier filter and summary.
- "Add to countermeasures".

### W3 Data and countermeasures (about 1.5–2 weeks)

**W3-0 Materials review changes (do first; Owner review of W2, 2026-12-16).** Display only: no planning rule or engine output changes. Build in the web app **and** the Streamlit app (Owner: 「streamlit也做對應更新」; an Owner-requested Streamlit change under §4 "no feature freeze", tested with the full Streamlit suite).
1. **Time range instead of "this week" (option A).** Planned POs already have their own release week across the horizon (release = need week − lead time); only the supplier summary column and the This week release group were limited to planning week 1. Add a time-range choice (this week / next 4 weeks / next 8 weeks / whole horizon); every supplier-summary column uses the same range. Add a supplier × week order-schedule table (POs and quantity per release week, next release week).
2. **Supplier summary redesign** (answers "which supplier to talk to in this period, about what, who first"). Columns:
   - Supplier.
   - Materials supplied (names, replacing the "Materials" count).
   - Lead time (weeks).
   - Shortage weeks **per plant** as small chips (e.g. "P1 5 weeks", "P2 1 week"); distinct weeks per plant, not plant × week rows.
   - First shortage week.
   - POs to release in the range: count, quantity with unit, next release week.
   - Expedite: pull-ins and emergency orders (count) and quantity.
   - Past-due releases (count).
   - Status: urgent (past-due or emergency) / expedite / normal ordering; the table sorts by it.
3. **KPI "Unmet quantity from material shortage" becomes "Products affected by material shortage"**: the number of distinct products with at least one week whose binding constraint is MATERIAL in the scenario. Show the product count only; no product-family breakdown (Owner: 「直接顯示產品類別，不用寫大類」).
4. **Expedite suggestions in columns** (approved 2026-12-16): action (pull in / emergency order), PO, PO quantity, original arrival week, suggested arrival week, weeks earlier, suggested quantity, and a note "the remaining N still arrives in week W" when only part of the PO is pulled in.
5. **Planned POs show MOQ, lot size and the extra quantity** (approved 2026-12-16): extra = planned PO quantity − net requirement (e.g. EVA 4,500 − 4,011.2 = 488.8).
6. **Three-line explanation at the top of the Materials page** (approved 2026-12-16): planned PO = new order with its own release week; expedite = ask for an existing PO earlier; past due = need inside the lead time, only stock, open POs or expediting can help.
- Not in W3-0: option B, a per-material order cycle (period order quantity) in the MRP. It would change the planning rule; recorded in §8.

**Data page:**
- Upload of the 9 core CSVs and the 8 optional line/material CSVs, with column mapping and aliases.
- Order-status selection and template download.
- Readiness check (READY/BLOCKED with reasons) and the privacy notice.
- Run the plan; downloads (KPI results, allocation detail, run log, evidence).

**Countermeasure simulation (WP-2):** line hours / plant capacity, PO pull-in and priorities, producing the fifth scenario and the side-by-side comparison.

**In-app user guide:** the 9 chapters, rendered from the existing guide markdown, read-only.

### W4 Hardening, deployment and acceptance (about 1 week)
- **Deploy:** API on Cloud Run (`--max-instances 1`, secrets from Secret Manager); front end on static hosting (§9 Q5).
- **Security review of the API:** session, CSRF, CORS, upload limits, path handling, rate limits, error messages without content.
- **Accessibility and performance:** keyboard navigation, contrast, first load under 3 s warm.
- **Tests:** Playwright end-to-end for the main journeys in both languages.
- **Live Copilot check:** at most 10 questions under the ≤ US$1 pre-authorization, taken from existing banks.
- **Key handling (proposed 2026-12-16, awaiting the Owner's confirmation): Claude never sees the OpenAI key or the password.**
  - The Owner creates the separate OpenAI project and key (A5) with a monthly cap, and types it straight into Secret Manager (Console "Create secret", or `read -rs` piped to `gcloud secrets create --data-file=-` in Cloud Shell). It is never in chat, the repository, a local file, a shell argument or Claude's terminal.
  - The password verifier: the Owner runs `scripts/make_ai_access_verifier.py` and stores the two values the same way.
  - Only the Cloud Run runtime service account gets `roles/secretmanager.secretAccessor`, on these secrets only. The credential Claude deploys with gets Cloud Run, Artifact Registry and `actAs` on that service account, but no Secret Manager role, so it cannot read the values; deploys refer to secrets by name (`--set-secrets OPENAI_API_KEY=web-openai-api-key:latest`).
  - Remaining trust point: anyone who can deploy can ship code that reads the environment. Mitigations: the code is reviewed in Git, Secret Manager data-access audit logs are on, the Owner can rotate the key at any time, and the OpenAI project's cap bounds the cost.
  - The live check runs against the deployed service, so no key is needed on the development machine.
- **Image fix found 2026-12-16:** `api/Dockerfile.dockerignore` does not allow `dashboard/user_guide/locales/`, which the Dockerfile copies (W3), so an image build would fail. Fix at the start of W4.
- **Docs:** README section, developer notes, project journal, feature guide (`FEATURES_AND_DEMO_GUIDE_zh-TW.md`), deployment notes.

**Total:** about 6–8 weeks for parity with today's Streamlit app.

## 6. Out of scope this phase

- Any change to the engine, KPIs, scenarios, countermeasure rules or Copilot rules, tools and answer behaviour.
- Retiring, changing or restyling the Streamlit app.
- Moving shared Copilot UI logic into `src/` (option B).
- User accounts, multi-user collaboration, persistent storage of uploads or runs between sessions, databases.
- Multi-instance scaling, or shared AI counters across instances (Firestore etc.).
- Mobile-native apps, PDF export, Power BI integration.
- The static showcase site and demo video (separate decision, `DEMO_PLATFORM_EVALUATION.md` §4).
- "This week" = planning week 1 for the Copilot (open Owner item).

## 7. Acceptance for the phase

1. **Parity of numbers.** For the extended demo plan, every KPI, table and chart value shown by the web app equals the engine output and the value the Streamlit app shows. This is checked by API tests against engine CSVs, and by an end-to-end check that compares a fixed list of on-screen values.
2. **Feature parity.** Every feature in §5 W1–W3 works in zh-TW and en. A checklist maps each Streamlit feature to its web counterpart.
3. **Copilot parity.**
   - The same verification, budgets, lockout and refusal feedback, covered by offline API tests mirroring the existing Copilot UI tests.
   - A live check of ≤ 10 questions scores no worse than the latest Streamlit live checks, and shows no unverified number.
4. **Isolation (option A).**
   - `dashboard/` and `requirements.txt` are unchanged by the phase.
   - All existing test modules pass.
   - The Streamlit Cloud package built after the phase differs from the one before only by intended additive `src/` files.
   - The allowlist hash is unchanged.
5. **Security.** The API review findings are fixed. No secret is in the repository or the front-end bundle. The upload privacy notice is shown.
6. **Cost.** Hosting stays at $0 within free tiers; a budget alert is set. AI spend in testing stays within the separate cap.
7. **Docs updated** as listed in W4.

## 8. Future items (recorded, not built)

- Option B: share Copilot UI logic between both UIs.
- Retire the Streamlit app, or keep it as an "engineering view" (Owner decision after acceptance).
  - 2026-12-16: the Owner intends to retire Streamlit once the web app matches it. That condition is **not met yet**: only the back end is deployed, and the W4 acceptance (§7) is open. Streamlit stays live and unchanged until the Owner confirms retirement after acceptance.
- Persistent runs and shareable result links.
- Server-sent events / streaming Copilot answers.
- A custom domain for the web app and API.
- Optional order cycle per material or supplier (e.g. order every 2 weeks, combining later needs); blank keeps today's weekly lot-for-lot rule. Changes the MRP rule and both apps' results; needs an Owner decision (raised 2026-12-16, deferred).
- Changeover-aware line sequencing: the engine schedules in the frozen priority order and does not reorder to reduce changeovers, so changeover counts are higher than a deliberately sequenced plan (note from the 2026-12-16 review; frozen rule, not planned).

## 9. Decisions (Owner accepted every recommendation in **bold**, 2026-12-15)

| # | Question | Options | Recommendation |
|---|---|---|---|
| Q1 | End goal | (a) The web app replaces Streamlit after acceptance; (b) both stay long-term | **Decide after acceptance; until then both run, and Streamlit stays the reference** |
| Q2 | Scope | (a) Full parity W0–W4, 6–8 weeks; (b) stop after W1 (about 3 weeks) and decide again | **(a), but with a checkpoint after W1. The Owner can stop there with a usable showcase.** |
| Q3 | UI library | (a) MUI (enterprise look, rich components, MUI X DataGrid community); (b) shadcn/ui + Tailwind (modern, more custom work) | **(a) MUI**: fastest to a professional dashboard |
| Q4 | Charts | (a) Apache ECharts (heat maps, large data, polished); (b) Plotly.js (same as today); (c) Recharts | **(a) ECharts** |
| Q5 | Front-end hosting | (a) Cloudflare Pages; (b) GitHub Pages; (c) Vercel Hobby (non-commercial clause) | **(a) Cloudflare Pages**: unlimited static requests, preview deploys per branch |
| Q6 | API hosting | (a) Cloud Run, the same project as option H3; (b) Hugging Face Spaces | **(a) Cloud Run**, so H3 (moving the Streamlit app) is done first or alongside |
| Q7 | Branch strategy | (a) Merge each finished phase to `main` (isolation guaranteed by §4); (b) a long-lived `web-app` branch merged at the end | **(a)** smaller reviews, and the Streamlit release is unaffected by design |
| Q8 | AI credentials for the new app | (a) Separate OpenAI project/key with its own monthly cap; (b) share the current key | **(a)** |
| Q9 | Tests | API: unittest + FastAPI TestClient (needs `httpx`). Web: Vitest + Playwright (Playwright is already used for live evals). | **As listed** |
| Q10 | Review rhythm | (a) Phases run without per-phase review, review points listed at the end (as in the UI redesign); (b) Owner reviews screenshots after each phase | **(b) for W1** (the look is the goal), **(a) for W2–W4** |
| Q11 | Brand and look | (a) Keep today's colours and "Control Tower" name; (b) new visual identity | **(a)** keep it consistent with the Streamlit app and docs |

---

## Progress

- 2026-12-15: draft written.
- 2026-12-15: Owner approved the scope: all §9 recommendations, A1–A5. W0 started.
- 2026-12-15: **W0 done.**
  - API foundations: health, version, session cookie, CSRF/Origin checks, CORS, jobs, security headers, Dockerfile.
  - Web shell: 6 routed pages, zh-TW/en, light/dark theme, error and not-found states.
  - Isolation tests are in place. Tests: API 18, web 11; the existing 148 modules pass.
  - Details: `docs/scenario_planning/developer_notes.md`. Next: W1.
- 2026-12-15: **W1 built** (awaiting the Owner's screenshot review).
  - Overview and Scenarios pages with live adjustment (`db2033c`); numbers match the engine outputs.
  - Copilot on the Overview page: unlock with lockout, viewpoint, suggested questions, 10-question chat, clarification, verified answers with Sources, refusal feedback A+B+C. Logic copied into `api/copilot/` (option A); a parity test compares it with `dashboard/copilot_view.py`.
  - Tests: API 40 (plus 4 parity tests in the Streamlit venv); web 23.
  - Differences from Streamlit, for review: the Copilot follows the page scenario instead of its own selector; the expired 5-minute Context is rebuilt automatically; no simulated-AI preview and no `copilot_debug` draft view.

- 2026-12-16: **Owner reviewed the W1 screenshots** and asked for wording changes before W2:
  - Copilot notice: drop "portfolio demo" and "the AI never takes actions on its own".
  - Past-due purchase orders: "早該下單" (judgemental) becomes "應及早下單" / "to order early".
  - Scenario name "複合壓力" / "Combined Stress" becomes "需求及產能變動" / "Demand & Capacity Change".
  - Done in the web app only, through `web/src/locales/overrides.*.json` (dashboard/locales untouched). The screenshot model now answers in the question's language; the real Copilot already does (`reply_language`).
  - Refusal explanations are still hard to understand: research and options in `docs/web_app/COPILOT_REFUSAL_EXPLANATION_OPTIONS.md` (awaiting the Owner's choice; not built). W2 started.
- 2026-12-16: **W2 built.**
  - This week: four groups, session-only done marks, CSV export.
  - Risks: product risk list and dashboard, custom risk criteria, plant bottlenecks with the line view, root-cause investigation with evidence downloads, scenario risk.
  - Materials: KPIs, shortages, supplier filter and summary, expedite suggestions with "add to countermeasures" (simulation in W3), coverage weeks, timeline, planned and past-due POs.
  - Copied buyer and risk rules are checked by `api/tests/test_w2_parity.py`.
  - Tests: API 50, parity and isolation 11, web 34.
  - Review points (autonomy, Q10 (a)): "add to countermeasures" only records the lever until W3; the product risk table shows the compact columns (technical-column switch arrives with the Data page); evidence source-file status and the manifest JSON are not shown (server paths).
- 2026-12-16: **Owner review of W2 (Materials), part 1.** Explained the supplier summary columns (counts of materials / plant-week shortages / POs / suggestions), planned POs (MRP to safety stock, MOQ and lot rounding, release = need − lead time) versus expedite suggestions (pull in an existing open PO, min(PO, shortfall), else emergency), and the changeover source (hours per switch from `changeovers.csv`, counts and hours computed by the engine). Decisions: option A time range, the supplier summary redesign, the KPI change, Streamlit updated too. Recorded as W3-0; the Owner is continuing the review before W3 starts.

- 2026-12-16: Owner approved review items 4–6 into W3-0 and started W3 (autonomy: no per-phase review).
- 2026-12-16: **W3-0 and W3 built** (awaiting the Owner's review).
  - W3-0, web and Streamlit: time range for the supplier summary; supplier overview by status with per-plant shortage chips; order schedule; KPI "products affected by material shortage"; expedite suggestions in columns with the "remaining N" note; planned POs with MOQ, lot size and the extra quantity; three guide lines on the Materials page; the user guide text.
  - Data page: small or extended demo, active-run downloads and assumptions, upload of the 9 core and 8 line/material CSVs (raw CSV bodies, 10 MB per file, 40 MB per session, session-only), column mapping with aliases and source classification, order-status classification, templates, explicit assumptions, readiness check, privacy notice, run.
  - Countermeasure simulation on the Scenarios page (line hours or plant capacity, PO pull-in, priorities), the fifth scenario and the side-by-side comparison; refused levers are worded with the engine limit.
  - In-app user guide: the 9 chapters from the guide Markdown in a drawer opened from the header; it can reopen the first-use tour.
  - Copied logic (Data page helpers, guide parsing, countermeasure rules, W3-0 buyer rules) is checked by `api/tests/test_w2_parity.py`; the Streamlit files changed are the Owner-requested ones listed in `api/tests/test_isolation.py`.
  - Tests: API 58, parity and isolation 15, web 41; typecheck, lint and build OK; the 148 Streamlit modules pass (the Copilot modules that time out under 8-way parallel runs passed when re-run one at a time; 5 Windows-only modules run no tests on Linux). Browser check on the real API: no console errors.
  - Review points:
    - The supplier overview and expedite tables are wider than the page and scroll sideways; the right-hand columns (pull-ins, emergency orders, past due) need a scroll.
    - Loading a demo or running uploaded data clears the countermeasure set (Streamlit keeps it, but its levers name the old lines and POs).
    - The Data page has no "show technical columns" switch, no saved-results path and no legacy model (Streamlit "Advanced"); validation messages are the engine's English text, as in Streamlit.
    - A header-only CSV (for example an empty receipts file) is refused at upload, as Streamlit's preview refuses it; use the explicit assumption instead.
    - The KPI counts products; it does not list them (the Owner's 「直接顯示產品類別，不用寫大類」 was read as "count only").
    - The guide introduction is reworded for the web drawer (web overrides file).

- 2026-12-16: **Owner answers after the W3 review** (W3 itself is still open for review).
  - Copilot refusal explanations: first and second batch approved (O1, O2, O7, O8; O3, O6). Built in the web app: the cause type with its own look (the AI's error was stopped / the plan does not have this data / outside what the Copilot can look up), the reason with the user's words and the cited metrics, the system's reading of the question with the mismatched part marked, an "edit the question" button with the problem words marked, questions built from that reading, technical details collapsed, and a line saying what the Copilot can answer. Display only; the verify-then-withhold rule is unchanged.
  - The W1 wording is now in Streamlit too (scenario name 需求及產能變動 / Demand & Capacity Change, 應及早下單, Copilot notice); the web overrides keep only the guide-drawer sentence.
  - "Products affected by material shortage" stays a count (no product names).
  - The supplier summary opens on one week (this week); the user can choose 4, 8 weeks or the whole horizon. A one-week range is worded as a single week.
  - Tests: API 62 (4 new for the refusal explanation), web 42; Streamlit: the buyer, countermeasure, enterprise, guide, locale and Copilot modules re-run.

- 2026-12-16: Owner: O4 and O5 deferred until batches 1 and 2 have been tested.

- 2026-12-16: **W4 started — Cloud Build config** (not deployed). `api/cloudbuild.yaml` (build → push → Cloud Run, secrets by name, runtime `web-api-runtime`, max 1 instance, instance-based CPU), image ignore-file fix, `api/tests/test_w4_deploy_config.py`, read-only GCP audit script. Found: a fourth secret `web-session-secret` is required; the cross-site session cookie fails in Safari and Incognito (proposal: Cloudflare Pages Function proxy, needs Owner approval). Report: `GCP_CLOUDBUILD_SETUP_REPORT.md`. API 67 OK.

- 2026-12-16: **W4 Phase 1 deployed — back end only** (Owner authorisation "Phase 1: Backend Only").
  - Two read-only audit runs before deployment: the first had 4 FAIL, which the Owner fixed; the second had 0 FAIL. Cloud Build trigger `deploy-web-api` → Artifact Registry → Cloud Run `control-tower-api`, revision `control-tower-api-00001-4d7`, commit `22ba7b6`.
  - Post-deploy audit 0 FAIL: runtime identity, secrets by name, AI off, 2 GiB, max 1 instance. Claude's external smoke tests: health, version, cookie flags, demo job, Materials page, no API docs, no CORS for unknown origins. No OpenAI request was made.
  - Not done: the front end, the Pages proxy and the AI (Phase 2/3, awaiting approval); W4 acceptance. Report: `PHASE1_BACKEND_DEPLOYMENT_REPORT.md`.
  - Owner question "is the Cloud version the same as Streamlit; retire Streamlit?": not yet; see §8.
  - The presentation prompts (`docs/presentation/`) were updated to the web app and the demo v2 numbers, and the screenshots were re-captured from the web app.

- 2026-12-16: **Owner approved Phase 2** (front end on Cloudflare Pages with a same-origin proxy).
  - Built: `web/functions/api/[[path]].ts`, a Pages Function that forwards `/api/*` to `API_ORIGIN` (the Cloud Run URL). The logic and 4 tests are in `web/src/proxy/`. The session cookie becomes first-party, so Safari and private windows keep it. The API still checks the Origin and the CSRF token. Web 46 tests, typecheck, lint and build OK.
  - The front end is built with `VITE_API_BASE` unset (same origin). Setup prompt 8 is updated: `API_ORIGIN`, `NODE_VERSION=22`, production branch only.
  - Next: the Owner creates the Pages project and reports the `*.pages.dev` URL. Claude then sets `_WEB_ORIGINS` in `api/cloudbuild.yaml`, which redeploys the API, and runs the end-to-end smoke test through the Pages URL.
  - The Owner asked whether the AI screenshot needs a new key: no, the cloud app uses `web-openai-api-key`. Turning the AI on in the cloud is the Phase 3 switch.

- 2026-12-23: **Owner: SpecGuard on this site in two versions, built locally first.** The rules version needs no AI and no password. The AI-assisted version will need a password, like the Copilot; for now it is a design preview marked "in development". Publishing needs a separate Owner approval.
  - Built on branch `feat/specguard`: pages `/specguard` and `/specguard/ai`, the portal card, and a proxy rule that sends `/api/spec/*` to `SPEC_API_ORIGIN`. Each service receives only its own session cookie. The planning API is unchanged.
  - The checking service is in the repository `material-supply-assurance` (`docs/development/28_SPEC_WEB_P9.md`). Local start: its `scripts/run_spec_web.sh`, then `npm run dev` here.
  - The portal no longer mentions RAG for SpecGuard, because the current version does not use it.
  - Web 76 tests, typecheck, lint and build OK. Not deployed.
  - 2026-12-24 progress check after the container interruption: `feat/specguard` started clean at `49e845a`. Subsequent local commits added standard samples and connected the password-protected AI flow, including consent before sending visitor document text to OpenAI. The portal now labels AI extraction as testing and password protected; replay-mode unlock copy distinguishes stored replies from live calls, and the data-sharing copy explicitly applies to live calls. The local replay-only service and Vite dev server were started; `/specguard`, `/specguard/ai`, `/api/spec/health`, and `/api/spec/session` returned HTTP 200 through the Vite proxy. Browser screenshots at 1440px and 390px showed no horizontal overflow. Focused tests passed (20/20), as did typecheck, lint, and build. A parallel full test run had three unrelated load timeouts; all three files passed when rerun with one worker. No deployment or paid AI call was made.
  - 2026-12-24: **SpecGuard upload-first UI/UX revision, local review pending.** Both routes now put material selection and a keyboard-accessible drag/click upload area in the main column; selected-file details and the confidentiality check appear after selection. Samples are in a collapsed side panel (10 on rules, 5 on AI). An upload-only material preselection is carried to confirmation, where a difference from the detector is shown and the visitor can change it; imported samples keep their own suggested choice. The AI password appears in a dialog when upload starts, with a pending dropped file retained after unlock; the status bar also lets a visitor unlock after importing a sample. Replay mode allows uploaded documents for rules-only checking; the backend test confirms it has no provider reply for new uploads. AI workflow and transmission details remain available in an accordion, the AI result counts are combined, and a comparison appears only after acceptance. Opened results lead the layout and have a return-to-upload action; document list, clearing, reviewer and human review remain. Local browser captures for both routes at 1440px and 390px cover start, selected file, confirmation and results in ignored `tmp/`; all 16 captures had no horizontal overflow. Two additional 390px light-theme captures also had no horizontal overflow. The parallel `npm test` run passed 88/89 with one W3Pages load timeout; W3Pages passed 7/7 alone, and the final SpecGuard test file passed 19/19. A further serial full-suite attempt met unrelated page load timeouts and was stopped. Typecheck, lint and build passed. No deployment or paid AI call was made.
  - 2026-12-24: **UI/UX revision taken over and finished by Claude Code (Owner request), local review pending.** Review fixes: a file that arrives without a chosen material is refused on every path; dragged text or links no longer remove the selected file; the hidden file input is no longer a second keyboard stop; the material buttons no longer contain a nested radio input and expose `aria-pressed`. Own-file upload was followed to the results in a browser on `/specguard` at 1440px and `/specguard/ai` at 390px (replay mode, no paid call), no horizontal overflow. Tests: SpecGuard 20/20, all other files 71/71; typecheck, lint and build passed. Not committed, not deployed.
  - 2026-12-24: **Second UI round after the Owner's review.** The notice now says in plain words that the buyer requirements are assumed values; all replay wording is gone; the password dialog can show the password, trims pasted spaces, keeps a wrong entry for correction and names the lock rule. The local preview on port 5180 calls the live AI (unlock and, for own files, consent are still enforced by the service). Checked in a browser: wrong password, unlock, own upload, consent, live answer; and one sample. SpecGuard 20/20, other files 71/71, typecheck, lint, build OK. Not committed, not deployed.
  - 2026-12-24: **Third UI round (wording).** The count says that the rules did not read these items and that the AI may not find them; the sample list no longer tells where the values are; each doubt is a plain statement to confirm with its reason. The checks and the need to tick every point are unchanged. SpecGuard 20/20, other files 71/71, typecheck, lint, build OK; one live sample in a browser. The Owner then asked for a more professional wording of the count and approved commit and publication.

### Streamlit changes to port later (backlog)

- ~~The 2026-12-16 wording changes (Copilot notice, "應及早下單", scenario name)~~ — ported 2026-12-16 at the Owner's request.
- The web Copilot refusal explanations (O1–O3, O6–O8), only if the Owner asks.
