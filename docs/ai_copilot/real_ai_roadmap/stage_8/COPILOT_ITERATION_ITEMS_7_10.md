# Copilot iteration items 7–10 (Owner request, 2026-12-05)

Status: **A done (uncommitted in the working tree, `dashboard/copilot_view.py`); B–D not started.** Written before the session's weekly usage limit ran out, so the next
session can resume without the chat history. The Owner's original wording is in Chinese; the summary
below is a faithful English rendering.

## Resume checklist (read first)

1. Repo state at hand-off: main `a373057` (pushed). App (Demo) release `eaecc17` = main `063baaa`
   (single-product dashboard). Working tree clean except this file and its memory pointer.
2. Release procedure, constraints and test commands: see memory files and `docs/ui_ux/UI_UX_REDESIGN_PLAN.md` §10.x / §10.y.
3. Iteration round rules still apply: preliminary checks, **no commit until the Owner says "release"**
   (Owner says e.g. 「發佈到app上」), then commit + Demo release + record + ask for full Reboot.
4. Work order proposed below (A → B → C → D). Items A and B need no live API call.
5. **Any live API call (including the evaluation in item D) needs fresh Owner authorization for that run.**
   Do not read Cloud Secrets or credentials. The test password is only passed via `APP_TEST_PASSWORD`.

## Owner decisions (2026-12-05, after the recommendation)

The Owner approved the recommendations with these changes. These are the binding numbers.

| Item | Decision |
| --- | --- |
| Answer length caps (`DEPTH_BUDGETS` DIRECT / ANALYTICAL / DECISION) | **1,400 / 3,600 / 6,000 characters** (Owner's numbers, larger than proposed) |
| Tool turns per question (`TOOL_TURNS`) | 2 → **3** |
| Tool input per turn (`TOOL_MAX_INPUT_BYTES`) | 32,000 → **64,000 bytes**; `MAX_INPUT_BYTES` and session byte limits scaled to match |
| Output per turn | Proposed "unchanged 2,500 tokens", but 6,000 Chinese characters need about 6,000+ tokens. **Open point:** raise the explanation-turn output cap so a DECISION answer fits; this raises the per-question reserve above US$0.03 (see questions below). |
| Per-question reserve cap | **US$0.04** (Owner approved 2026-12-05, together with raising the explanation-turn output cap to about **8,000 tokens** so a 6,000-character DECISION answer fits) |
| Daily question limit | unchanged (30) |
| Copilot data source | **Approved:** the active run shown on screen (auto-loaded extended demo or an uploaded/planned run); engine summaries only, no raw CSV; password gate unchanged |
| Upload-page notice (zh) | 使用 AI 決策輔助（Copilot）時，系統會把這份資料的規劃結果摘要（例如產品名稱、需求與欠單數量、工廠產能）傳送給外部 AI 服務處理。原始 CSV 檔不會被傳送。請勿上傳機密或含個人資料的檔案。 |
| Demo notice (zh), replaces the old sentence | 這是作品集展示版。Copilot 會讀取目前畫面上的規劃結果（內建示範資料或你上傳的資料），並把摘要傳送給外部 AI 服務。AI 不會自行執行任何動作，回答中的數字都會和規劃結果核對。 |
| Evaluation data | **Extended demo only** (skip the small demo): Baseline plus stress scenarios |
| Evaluation design | about 30 questions, expected answers computed by code from engine outputs and saved before any AI call; scorer compares entities and numbers with tolerance |
| Live evaluation authorization | **Authorized: 2 runs (current settings, then new settings), 60 requests total, ceiling US$1.50.** The authorization covers only this evaluation. The Cloud test password still has to be supplied by the Owner via `APP_TEST_PASSWORD` at run time. |

Work order: A (display) → B (answer quality) → C (limits + data source + notices) → D (question bank offline,
then baseline run with the current settings, then the run with the new settings). The baseline run must use the
deployed settings from before C, so run it before releasing C, or record that it was skipped.

## Owner requests

| # | Request | Approval status |
| --- | --- | --- |
| 7 | Successful AI answers should not show "(數字已核對 / numbers verified)" after the heading. | Approved (display) |
| 8 | Remove the small "AI 用量: input=…, output=… · 預估保留費用…" line under answers. | Approved (display) |
| 9a | Answers are too conservative. Asked "which products are at risk in this scenario?", the answer named "P-2"/"P-1", which reads like plants, and said P-1 had capacity shortage (unmet workload 10.0) but was not At Risk, which the Owner could not understand. | Needs diagnosis |
| 9b | Owner allows more tokens so the Copilot can give more valuable answers. | Approved by Owner; exact limits to be proposed |
| 9c | Copilot may read real planning data (any uploaded and planned run). Upload page must add a notice that uploaded data may be sent to the AI service/database. Update the demo notice 「示範說明：這是作品集展示版，Copilot 只使用內建的示範資料。AI 不會自行執行任何動作，也看不到正式的規劃資料。」 accordingly. | Approved by Owner (changes the Stage 8 Copilot data scope) |
| 9d | Question: besides suggested questions, what differs between the Planner and Buyer roles? | Answer below |
| 10 | Raise input/output limits (Owner believes limits hurt accuracy). Build a validation system for answer accuracy, or strengthen the existing one: **ground truth must be fixed first, computed independently of the AI; the AI then answers the question; never score with numbers the AI produced.** | Approved by Owner; live runs need per-run authorization |

## Findings so far (for the next session to verify)

- **9a naming:** the small demo (`examples/planning/synthetic_demo/`) has products `1` and `2` and a single
  plant `P1`. "P-2"/"P-1" in the answer are therefore product IDs written like plant codes. Fix: have the
  answer use `Product_Name (Product Card Id)` and never a `P-` prefix for products (prompt + validator rule).
- **9a "unmet workload but not At Risk":** unmet workload is a capacity shortfall in production. A product
  can still meet its demand from opening inventory or receipts, so it is not At Risk under the frozen rules
  (`src/planning_risk.py`: At Risk = fulfillment < 100 %, unfulfilled > 0, ending backlog > 0 or lost
  sales > 0). The answer should explain this in plain words, or show the risk category with its reason
  (`Risk_Reason`) instead of raw unmet workload. Verify against the engine output before changing anything.
- **9d role difference (current code):** `src/ai_copilot/local_tool_contracts.py`.
  - Planner: all read sections, plus the planning tools limited to Planner (lines ~112–125, including the
    what-if simulation tool).
  - Buyer: `capacity_analysis` section removed (`BUYER_SECTIONS`); a Buyer question about capacity is refused
    (`ROLE_FORBIDDEN`) and the what-if tools are not offered.
  - So the difference is tool/data access, not only suggested questions.
- **Current limits** (`src/ai_copilot/cloud_ai_service.py`): `MAX_OUTPUT_TOKENS = 500`,
  `MAX_INPUT_BYTES = 30_000`, `TOOL_MAX_INPUT_BYTES = 32_000`, `MAX_OUTPUT_BYTES = 16_000`,
  `SESSION_REQUEST_LIMIT = 8`, `SESSION_INPUT_BYTES_LIMIT = 240_000`, `TOOL_TURNS = 2`.
  Answer length is also capped by `DEPTH_BUDGETS` (DIRECT 350 / ANALYTICAL 900 / DECISION 1400 characters)
  in `src/ai_copilot/metric_catalog.py`. Stage 6 (offline/local) limits are in `stage6_live_budget.py` and
  `decision_prep.py` and are separate; do not change them unless needed.
- **Existing evaluation:** `docs/ai_copilot/real_ai_roadmap/stage_8/evaluation/CLOUD_AI_EVAL_QUESTIONS_V1/V2.json`
  and the Stage 8 run reports (`STAGE8_CLOUD_AI_EVALUATION_*`, `STAGE8_RUN3_EVALUATION_REPORT.md`). Check
  how expected answers are produced there before building a new set.
- UI strings for items 7/8/9c: `dashboard/copilot_view.py` (`tool_verified`/answer heading near line 137,
  "AI 用量" near line 100, demo notice near line 50).

## Proposed plan

**A. Display (items 7, 8)** — remove the "(numbers verified)" suffix and the usage/cost caption from the
answer view; keep usage in logs/ledger. Update tests that assert these strings.

**B. Answer quality without a live call (item 9a)** — product naming rule; add risk category and reason to
the facts the AI receives for "which products are at risk" questions; explain unmet workload vs At Risk.
Offline validator tests with fixed cases.

**C. Limits and data scope (items 9b, 9c, 10 limits)** — proposal to confirm with numbers before coding:
- `MAX_OUTPUT_TOKENS` 500 → 1,500; `DEPTH_BUDGETS` roughly ×2; `TOOL_MAX_INPUT_BYTES` 32,000 → 64,000;
  `MAX_INPUT_BYTES` 30,000 → 60,000; session byte limit scaled to match. Report the cost per request at the
  current model price before and after.
- Copilot reads the active run (packaged demo, extended demo or uploaded run) instead of only the small demo.
  This is an architecture change to the Copilot data source: write the design (which artifacts, size limits
  for 24+ products, how the brief is built) and confirm with the Owner before implementing.
- Upload page notice + new demo notice text (zh and en).

**D. Validation system (item 10)** — ground truth first:
1. A question bank where every expected answer is computed by code from the engine outputs (e.g. the set
   of At Risk products, top bottleneck plant, fulfillment rate per scenario), for the small demo, the
   extended demo and one stress scenario.
2. The AI answers each question through the normal Cloud path.
3. A scorer compares the answer's cited facts and named entities with the expected answer (set match,
   numeric tolerance), and never uses AI-produced numbers as the reference.
4. Report accuracy per question type and role; keep reports in `docs/ai_copilot/real_ai_roadmap/stage_8/evaluation/`.
5. Steps 2–4 need a live run: ask the Owner for authorization, request count and USD ceiling first.

## Questions to batch for the Owner (at the end, not blocking A/B)

1. Confirm the proposed new limits and the per-request cost ceiling.
2. Confirm the Copilot data-source design for uploaded runs and the exact upload notice wording.
3. Authorize the first live evaluation run (number of requests and USD ceiling).

## Progress log

- 2026-12-05 — **A done, not committed** (iteration rule: commit only on release). `dashboard/copilot_view.py`:
  heading `ai_tool_answer` is now "AI answer / AI 回答"; the token usage and cost-estimate captions were removed
  from both the tool answer and the brief view (labels kept in the dictionary, unused). Tests: copilot UI tests
  `test_stage7_copilot_real_ui`, `test_stage6_cloud_provider`, `test_ai_copilot_locale` give the same result
  before and after (1 failure + 9 errors, all pre-existing from the removed Copilot page). Next: B.
- 2026-12-05 — **B root cause found (no code yet).** The Planning Brief builder (`src/ai_brief/builder.py` ~line 56)
  gives products **and** plants private aliases from one shared `P-` sequence, sorted by raw ID. In the small demo
  `{"1","2","P1"}` becomes product 1 → `P-1`, product 2 → `P-2`, plant P1 → `P-3`. `src/ai_copilot/local_whatif.py`
  `_aliases` copies the same rule. So the AI's "P-2" was product 2, and readers take it for a plant.
  Options for B:
  1. *Display only (no privacy change):* resolve aliases back to "Product Name (ID)" / "Plant P1" when the answer
     is shown, using the private resolver rebuilt from the run bundle.
  2. *With item C:* the Owner approved sending engine summaries including product names to the AI
     (upload notice text), so the brief can use distinct prefixes (e.g. `PRD-n`, `PLT-n`) or real IDs plus names.
     This changes the Stage 8 privacy-alias design; it is covered by the Owner's 9c approval, but record it as a design
     change in the Stage 8 docs when implemented.
  Recommended: do 2 as part of C (one change to the brief), and add 1 only if aliases remain. Also add `Risk_Category`
  and `Risk_Reason` per product to `risk_analysis`, so "which products are at risk" answers list every At Risk product
  with its reason and explain unmet workload vs At Risk.
- 2026-12-05 — **C1 limits done, not committed.**
  - `metric_catalog.DEPTH_BUDGETS` = 1,400 / 3,600 / 6,000 (per-segment cap stays 600 × 12 segments = 7,200, so
    6,000 is reachable).
  - `stage6_local_validation`: `MAX_OUTPUT_TOKENS` 8,000; prompt states the new caps and now asks for complete lists
    ("list every matching item with its category and reason") and "call a product a product and a plant a plant".
  - `cloud_ai_service`: `TOOL_MAX_INPUT_BYTES` 64,000, `MAX_INPUT_BYTES` 60,000, `SESSION_INPUT_BYTES_LIMIT` 480,000,
    new `TOOL_QUESTION_RESERVE_USD_CAP` = US$0.04 (rejects with CONFIGURATION_UNAVAILABLE above it).
  - Reserve per tool question at US$0.10 / 0.50 per million: 2 × 64,000 × 0.10e-6 + 2 × 8,000 × 0.50e-6 = **US$0.0208**
    (3 turns would be US$0.0312).
  - Tests updated to the new approved numbers (not relaxed): `test_stage8_metric_catalog`, `test_stage8_structured_answer`
    (budget checks now use several 550-character segments), `test_stage6_local_validation`, `test_cloud_ai_service`,
    `test_stage7_cloud_tool_service` fixture session limit 0.10 → 0.35. AI test group (29 files): only the 16
    pre-existing failures/errors remain.
  - **Owner action needed before release:** Cloud Secret `AI_SESSION_ESTIMATED_USD_LIMIT` (not readable by the agent).
    If it is about 0.10, a session will stop after about 4 questions instead of 8. Recommend **0.35** (8 × 0.04 rounded up).
  - Not done yet: `TOOL_TURNS` 3 (a second tool call before the explanation). The loop in `ask_with_tools` supports
    only selection → one tool → explanation; this needs a loop change plus validation over two tool results. Planned as C1b.
- Next: C2a — `SyntheticHarness(fixture_id='extended_v1')` pinned to `examples/planning/synthetic_realistic` hashes, the
  Copilot uses it when the active run is the extended demo; what-if plant enum from the run (P1/P2/P3); brief
  carries product names, distinct product/plant aliases, `Risk_Reason`; check brief/tool result sizes for 24 products
  against 64,000 bytes. Then C2b uploaded runs (harness from in-memory upload payloads, `USER_PROVIDED`), then C3 notices.
- 2026-12-05 — **C2a started; key finding on answer quality.**
  - Done, not committed: `src/synthetic_context.py` accepts `fixture_id='extended_v1'` (pinned SHA-256 of all 9 files in
    `examples/planning/synthetic_realistic`). A Baseline brief from it validates with the default settings (8 s).
  - **Main cause of "too conservative" answers:** `src/ai_brief/builder.py` `build_draft(max_records=2)` keeps at most
    **2 records per section** (allowed 1–4). `risk_analysis` interleaves product risk and driver rows, so the AI sees
    **one product and one driver**. That, not the token caps, is why it named only one product.
  - Measured with `max_records=60` on the extended demo (Baseline): section sizes risk 60 rec / 24 KB, capacity
    49 / 20 KB, inventory 60 / 28 KB, service 17 / 10 KB; but `source_manifest` holds one ~600-byte entry per record
    (242 entries, 148 KB), total brief 241 KB versus `contract.MAX_BYTES` 32 KiB and schema `source_manifest.maxItems`
    100, `records.maxItems` 64.
  - Plan (not implemented; the builder change was reverted to keep the tree consistent):
    1. A named record profile, e.g. `profile='copilot'`, stored on `DraftBrief` and reused by `validate_draft`
       (which rebuilds the draft to compare). Per-section limits: risk_analysis 48 with all `risk` rows first
       (24 products) then drivers; capacity_analysis 49; service_analysis 17; inventory_analysis about 24;
       data_quality 8; system_limitations 7; planning_summary 3. Default `compact` keeps today's behaviour so offline
       Stage 5/6 cases and their pinned digests do not change.
    2. Copilot profile size caps: brief max about 256 KiB, `source_manifest.maxItems` about 256 (schema made
       profile-aware). Each tool result is one section (largest about 24–28 KB), below the 64,000-byte tool input.
    3. **Buyer blocker:** `prepare_selection_request` sends identity plus `source_refs` for the Planner, but the **full
       context built from the brief for the Buyer** (`routing_context = context`). With the larger brief the Buyer
       selection request would exceed 64,000 bytes. Fix to design: give the Buyer the same identity-only routing
       context and let it read sections through the tool (Buyer section filter already exists). Check Stage 8 Buyer
       docs (`STAGE8_BUYER_FAILURE_DIAGNOSIS.md`) for why the Buyer got the full context before changing it.
    4. Add `Risk_Reason` (text) and product names to `risk` records: needs contract `KINDS['risk']` fields, privacy rules
       in `validation._privacy` / adapter (Product Name is currently excluded on purpose), and fact validation for text
       values. Use distinct alias prefixes for products and plants (item B).
    5. Copilot view: choose `extended_v1` when the active run is the extended demo (`dashboard/copilot_view.py`
       `create_temporary_context`), what-if `plant_id` enum from the run (now hard-coded `["P1"]` in
       `local_tool_contracts.py`).
- 2026-12-05 (session 2) — **Copilot record profile, B, C2a and C3 implemented, not committed.**
  - `src/ai_brief/builder.py`: `build_draft(..., profile='compact'|'copilot')`; `DraftBrief.profile`;
    `COPILOT_SECTION_RECORDS` (risk 48, capacity 49, service 17, inventory 24, data_quality 8, limitations 7,
    summary 3, root cause 8, comparison 12); risk rows first. `identifier_aliases()`: compact keeps `P-n`;
    copilot uses `PRD-n` products and `PLT-n` plants (item B). Copilot risk rows use new kind `risk_detail`
    (adds `Product_Name`, `Risk_Reason`, `Current_Demand_Unfulfilled_Qty`, `Ending_Inventory`).
  - `contract.py`: `PROFILE_LIMITS` compact 32 KiB / 100 sources, copilot 256 KiB / 256 sources; alias pattern allows
    `PRD-`/`PLT-`. `validation.py` and `workflow.prepare_brief` pass the profile; `preview.py` profile size limit.
  - `decision_prep.build_context`: profile size limit. `stage6_local_validation`: for the copilot profile the Buyer
    also routes from identity only (selection wire 4.1 KB; Planner 5.3 KB); `verify_tool_request` accepts it only with
    the routing instructions and the exact identity-only projection.
  - `local_tool_gateway`: one section up to 64 records for the copilot profile (4 for compact); scenario inspection
    uses the same profile. `local_tool_contracts`: `TOOL_RESULT_MAX_BYTES` 40,960 (was 16,384). `local_whatif` uses
    the profile's aliases.
  - Measured (extended demo, all four scenarios): brief 173–177 KB, 158 sources, 24 risk rows; risk section tool result
    21 KB. An answer citing `Product_Name`, `Risk_Category` and `Ending_Backlog` passes `structured_answer_check`.
    Compact brief unchanged (16,562 bytes, same as before), so offline cases and digests are unaffected.
  - UI: `scenario_planning_app._copilot_dataset(run)` → `render_copilot(dataset=...)`; extended demo maps to
    `extended_v1`, other plans to `v1_1` (until C2b). `copilot_view._brief_profile()` uses `copilot` only when
    `AI_REAL_PROVIDER_ENABLED` is true (the simulated path sends one full context and keeps `compact`).
  - C3: Owner-approved demo notice (`scope`) and `ai_real_scope` updated; upload page shows `shell.data.ai_notice`.
    **The new demo notice mentions uploaded data, so C2b must land before release** (or the wording must wait).
  - Remaining: C2b uploaded runs; what-if plant enum still `P1` only (`local_tool_contracts` + `local_whatif`);
    C1b second tool call; D evaluation; new unit tests for the profile (builder, Buyer routing, gateway 64-record
    bound, aliases); full test comparison; docs (Stage 8 design note on the alias/privacy change).
- 2026-12-05 (session 2, later) — **C2b uploaded runs implemented, not committed.**
  - The raw upload CSVs are deleted after planning (`_user_csv_upload_workflow` uses a temporary folder), so the
    harness cannot re-run them. New admission `SyntheticHarness(fixture_id='published_run', run_dir=...)` copies the
    published Run (manifest + artifacts) into its own workspace and re-checks every artifact SHA-256, row counts,
    lifecycle and comparison inputs (`_inspect`); Data_Mode `SYNTHETIC_DEMO` or `USER_DATA` only for this admission.
    **Design change** to the "no path import API" rule of `SyntheticHarness`: only trusted app code passes the
    folder, which `_active_run` already resolved through `resolve_published_run`.
  - `contract.PROFILE_DATA_MODES`: compact = SYNTHETIC_DEMO; copilot = SYNTHETIC_DEMO + USER_DATA. Schema enums allow
    `USER_DATA` / `USER_PROVIDED`. Builder, adapter (only via `published_run`) and gateway apply it. The compact
    profile still blocks USER_DATA.
  - UI: `_copilot_dataset(run)` returns `('published_run', run_dir)` for USER_DATA runs; `copilot_view` stores
    `published_run:<dir>` and creates the harness from it.
  - Fail-closed limits that remain for real uploads: demand coverage must be fully OBSERVED (no UNKNOWN weeks), and
    only the reviewed assumption/warning/limitation texts are accepted, so uploads with other assumptions (for
    example capacity calibration or zero inventory defaults) are BLOCKED with the generic message. What-if stays
    demo-only (`local_whatif` requires SYNTHETIC_DEMO and plant P1).
  - Tests: `tests/test_copilot_record_profile.py` (6 tests): extended brief lists 24 products with names and reasons and
    separate aliases (14 At Risk, same as the Risks page); compact unchanged; both roles route from identity only;
    one tool call returns the full risk section and a named answer validates, an invented name is rejected; a
    USER_DATA upload is read with the copilot profile and refused by compact; tampered artifact or missing folder rejected.
- 2026-12-05 (session 2, later) — **Alias display and D step 1 done, not committed.**
  - `builder.alias_display_labels(bundle, profile)` and `copilot_view._alias_labels/_resolve_aliases`: answers show
    `PRD-6` as "Performance T-Shirt (1006)" and `PLT-1` as "P1" (display only; the AI still sees aliases).
    Prompt also asks the AI to write `Product_Name` exactly, untranslated (needed for zh answers and scoring).
  - `src/ai_copilot/accuracy_bank.py` + `scripts/build_copilot_accuracy_bank.py` →
    `docs/ai_copilot/real_ai_roadmap/stage_8/evaluation/COPILOT_ACCURACY_BANK_V1.json`: 30 questions (20 Planner,
    6 Buyer, 4 safe declines; EN/ZH), expected answers computed from engine outputs of the extended demo before any
    AI call (14 At Risk, Combined Stress 17, fulfillment 94.14 %, P1 13 short weeks, P3 58.3 %, ...). Scorer:
    sets by recall and precision over all product names, numbers with rounding tolerance (0.15 pp for rates,
    max(0.5, 0.5 %) for quantities), entities by name, declines pass when no planning number is presented.
    Tests `tests/test_copilot_accuracy_bank.py` (4).
  - **Not done for D:** the live runner. `scripts/run_stage8_cloud_ai_evaluation.py` targets the old English UI
    and read spend from the usage caption removed in item A. A new runner must drive the zh-default Overview
    Copilot, choose role and scenario, read the rendered answer, cap spend by request count (reserve ≤ US$0.021
    per question, 60 questions ≤ US$1.26 < US$1.50), and call `score_answer`.
  - **Baseline-run problem:** the deployed app (Demo `eaecc17`) lets the Copilot read only the small demo, so a
    "current settings" run on the extended demo is impossible. Owner decision needed (options in the final report).
- 2026-12-05 (session 2, end) — **Regression check:** AI group (29 files) identical to the pre-change baseline
  (16 pre-existing failures/errors). Brief/Copilot/UI group: only pre-existing `KeyError: 'copilot'` (removed page),
  locale and upload-workflow failures (the 3 upload-workflow failures fail identically on the committed code).
  New tests: `test_copilot_record_profile` (7), `test_copilot_accuracy_bank` (4), all pass.
  Still to do: live evaluation runner, release (after Owner decisions), what-if plant enum, optional C1b.
- 2026-12-05 — **Owner decisions (what-if and evaluation):**
  - What-if bounds relaxed as recommended: plant = any plant of the current plan (enum built per run);
    demand multiplier **0.0–1.5** (−100 % to +50 %); capacity multiplier **0.0–1.0** (−100 % to 0 %); data =
    packaged demos **and** published user uploads. Upper bounds stay (no unbounded values).
  - Evaluation: no "before" run on the old deployment; after release run the 30-question bank **twice**
    (round 1 accuracy, round 2 repeat for stability), 60 requests, ceiling US$1.50 (authorized earlier).
  - Owner changed Cloud Secret `AI_SESSION_ESTIMATED_USD_LIMIT` to **0.35** (reported by the Owner, not read).
  - Owner allows releasing the new version after the change; tell the Owner when a Reboot is needed.
- 2026-12-05 — **What-if relaxation implemented:**
  - `local_tool_contracts`: `WHATIF_DEMAND_BOUNDS=(0.0,1.5)`, `WHATIF_CAPACITY_BOUNDS=(0.0,1.0)`; the copilot tool
    definition is generated per plan (`_whatif_spec(plants)`), with `plant_id` enum `PLT-n` and the description
    ending " Plant codes: PLT-1 is plant P1; ...". `plants_from_tools` recovers the pairs from a request, and
    `verify_tool_request` regenerates the definitions and compares them exactly (no free-form plant).
  - `local_whatif`: copilot profile maps `PLT-n` to the raw plant through the same alias table as the brief,
    accepts USER_DATA for a published run (`published_run` admission), output plant shown as the alias.
    The compact profile (offline stages) is unchanged: plant `P1`, old bounds, demo only.
  - Display resolves `PLT-n` to the plant code in the what-if caption.
  - Known limit: demand ×0.0 is inside the bounds but makes every rate 0/0; the tool fails closed with a typed
    `LocalToolRejected` (`SCENARIO_RESULT_INVALID`) instead of answering. Capacity ×0.0 works.
  - Tests: `CopilotWhatIfBoundsTests` (3) in `tests/test_copilot_record_profile.py`; file 10/10 pass.
- 2026-12-05 — **Released:** main `6a9f738`, Demo `602e436` (93 files; fresh-clone manifest check: 0 mismatches;
  candidate scanned for key patterns and the test password: clean). Regression before release: AI group (29 files)
  identical to the baseline; Brief/Copilot/UI group only the known pre-existing failures. Live evaluation runner:
  `scripts/run_copilot_accuracy_evaluation.py` (zh UI, request-count cap, `score_answer`). Next: Owner Reboot,
  then evaluation rounds 1 and 2.
- 2026-12-05 — **Live pilot finding and fix:** the first live question (P01) failed closed with `EX_USAGE_INVALID`.
  Cause: the reported-usage ceiling `stage6_local_validation.MAX_INPUT_TOKENS` was still 8,000, while the copilot
  brief plus tool result is about 10,000–12,000 input tokens. The ceiling is now 64,000, the value the approved
  per-question reserve already uses (2 × 64,000 input tokens). No other limit changed. Offline end-to-end probe on the
  extended demo (usage reported as wire bytes / 3): Planner and Buyer answers pass. Tests: stage 6/7, cloud service and
  record-profile files OK (53); AI group identical to the baseline. The pilot request counts toward the 60-request cap.
- 2026-12-06 — **Round 1 stopped early; Owner decisions** (findings:
  `evaluation/COPILOT_ACCURACY_ROUND1_FINDINGS.md`). Round 1: 22/30 questions, 5 correct, 10 failed closed,
  3 UI errors. Owner approved all of: D fact cap per answer 20 → 64; E accept equal numbers with a different JSON
  number type (1 vs 1.0); F per-plant summary records from `plant_bottleneck_summary` in `capacity_analysis`;
  G engine risk rank on `risk_detail` records. Budget: authorization raised to **82 requests, ceiling about
  US$1.75** (22 used), so two full rounds of 30 can run after the fixes.
- 2026-12-06 — **Round 1 after D–G: 12/30 correct** (report `evaluation/COPILOT_ACCURACY_ROUND1_REPORT.md`).
  Owner approved H (risk/capacity sections no longer force ANALYTICAL for plain value questions), I (longer segments
  for lists within unchanged total caps), J (week rows labelled; horizon-end inventory routed to `risk_analysis`;
  truncation marked) and **3 more requests (85 in total, ceiling about US$1.77)** so Round 2 runs all 30 questions
  after the fixes.
- 2026-12-06 — **Round 2 (D–J, Demo `360d528`): 17/30 automatic, 18/30 after manual review** (P02 correct, scorer
  false negative; P17 unscorable, runner read too early, now fixed). No confirmed wrong number shown; 4/4 safe declines.
  Remaining: long lists (3 `SEGMENT_SHAPE_INVALID`), unverified calculations (4), variation between runs, 2 provider
  errors, 1 output limit. All 85 authorized requests used (upper bound US$1.77). Report:
  `evaluation/COPILOT_ACCURACY_ROUND2_REPORT.md`.
- 2026-12-06 — **Owner decisions after Round 2:** (1) list answers carry only each item's name and category; reasons
  go in separate INSIGHT segments; (2) shares and multi-record sums become verifiable calculations.
  Implemented: prompt list rule in `EXPLANATION_V2_INSTRUCTIONS`; `_group_candidates` in `local_tool_orchestrator`
  verifies count, sum, average and share over groups of records cited in the same segment (all cited records, or
  those sharing one cited category value such as `Risk_Category` or `Plant_ID`); arbitrary subsets are not searched.
  Counts were added because "14 of 24 products (58 %)" needs a count; this is flagged for the Owner. Observation (not
  changed): the existing pairwise average accepts rounding, so for example (0 + 31) ÷ 2 = 15.5 verifies a shown "15".
  Tests: `test_group_count_share_and_sum_are_recomputed`; related files OK (83). No evaluation budget is left
  (85/85 used); a new live check needs a new authorization.
- 2026-12-06 — Owner keeps the count calculation, rebooted Demo `6546394`, and authorized a retest of the 11 questions
  that failed in Round 2 (11 requests, upper bound US$0.23).
- 2026-12-06 — **Retest of the 11 Round 2 failures (Demo `6546394`): 9/11 correct** (P05 after manual review).
  Combined with Round 2: about 27/30 correct; P06 `FACT_DUPLICATE`, P11 output limit, P17 unscorable. No wrong number
  shown. Total requests 96, upper bound US$2.00. Report: `evaluation/COPILOT_ACCURACY_RETEST3_REPORT.md`.
