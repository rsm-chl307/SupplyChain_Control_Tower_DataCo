# Stage 8 — AI response quality: implementation plan

Date: 2026-12-02 (revision 3: AI may compute, code verifies the arithmetic; revision 2: number rule for all segment types and AI-error notice; all Owner-approved). Status: **APPROVED 2026-12-02 (decisions in §9 confirmed: defaults, except Simplified Chinese = record only). Original status: PLAN FOR OWNER REVIEW. No source code, prompt or test has been changed for this plan.**
Basis: `docs/ai_copilot/real_ai_roadmap/stage_8/STAGE8_ANSWER_QUALITY_IMPROVEMENT_PROPOSAL.md`, revised per the Owner's review on 2026-12-02. The main revision is the answer structure (§2). Scope: Phase 1, then Phase 2. Phase 3 (multiple tool calls per answer) is excluded. Nothing outside Stage 8.

> Note: `tmp/` is temporary in this repository. After approval, this plan should be copied to `docs/ai_copilot/real_ai_roadmap/stage_8/` so it is kept.

---

## 1. Status of the proposal items (avoid duplicate work)

| Item | Status | Where |
|---|---|---|
| Buyer tool schema no longer advertises `capacity_analysis` (Buyer contract fix) | **Implemented and published** (Demo `93beb72`); verified live (B13/B14 answered) | `local_tool_contracts.py` |
| Safe fail-closed ref `(ref: CODE)` in UI and runner | **Implemented and published** (`93beb72`) | `cloud_ai_service.py`, `copilot_view.py`, runner |
| WP1 regex semantic guard (period, unavailable metric, scenario) | **Implemented and published** (`45b63cf`); stays as a backstop | `local_tool_orchestrator.py` |
| WP2 scope control and Traditional Chinese instructions | **Implemented and published** (`45b63cf`); S02/S03 fixed live | `stage6_local_validation.py` |
| Verified percentage form (ratio fields → `53.8%`) | **Implemented, committed (`162a5d9`), NOT published** | `local_tool_orchestrator.py` |
| Deterministic `reply_language` | **Implemented, committed (`162a5d9`), NOT published** | `stage6_local_validation.py` |
| D1 failure-phase prefix in refs | Not implemented | — |
| Answer structure and depth tiers (A/B) | Not implemented (redesigned in §2) | — |
| Metric catalog and semantic validation (C1–C5) | Not implemented | — |
| D2 Buyer context alignment | Not implemented; **evidence-gated** (§5) | — |
| D3 Buyer routing hints | Not implemented | — |
| What-if output extension (E1) and root-cause section | Not implemented (Phase 2) | — |
| Simplified-Chinese check (F1), concept path (F2), evaluation additions (F3) | Not implemented | — |

The two committed-but-unpublished changes will go out in the same Demo release as this work, so one Reboot covers both.

---

## 2. Revised answer structure (Owner revision)

**Goal:** more analytical value per character, not more blocks. The answer reads as natural prose. Facts, interpretations and recommendations stay distinguishable through light, consistent marking instead of separate headings.

### 2.1 Response schema v2 (model output, JSON; not shown as fields to the user)

```json
{
  "answer_status": "ANSWERED | PARTIAL | UNAVAILABLE",
  "requested": {"metric": "...", "period": "...", "scenario": "...", "aggregation": "..."},
  "segments": [
    {"type": "FACT", "text": "...", "fact_ids": [1, 2]},
    {"type": "INSIGHT", "text": "..."},
    {"type": "RECOMMENDATION", "text": "..."}
  ],
  "facts": [ {"id": 1, "tool_name": "...", "scenario_id": "...", "source_ref": "...", "field": "...", "value": ...} ]
}
```

- **`segments`** are ordered sentences or short sentence groups that the UI joins into one flowing answer. They are the only place where the answer text lives.
- **Number rule (revision 3, Owner-approved 2026-12-02): the AI may compute; code verifies.** A number may appear in any segment type if it is one of the following:
  1. **Quoted:** equal to a value of a fact listed in that segment's `fact_ids`, or the verified percentage form of a cited ratio fact (already implemented in `162a5d9`).
  2. **Derived and verified:** the result of an allowed operation on facts cited **in the same segment**, which code recomputes:

     | Operation | Example | Unit rule |
     |---|---|---|
     | Difference `a − b` (also the absolute difference) | "backlog rose from 6 to 10, an increase of 4" | Same unit |
     | Sum of cited facts of the same field | "P-1 and P-2 together hold 16 units" | Same unit |
     | Average of cited facts of the same field | "average utilization 0.85" | Same unit |
     | Ratio or share `a ÷ b` (decimal or %) | "P-3 is 63% of total backlog" | Any two quantities; the result is a ratio |
     | Relative change `(a − b) ÷ b` (%) | "demand rises 20%" | Same unit |
     | Percentage-point difference of two ratio facts | "fulfillment drops 7.7 points" | Ratio fields only |

     - **Matching:** code tries the allowed operations over the segment's cited facts and accepts the number if one result matches after rounding to the number's displayed decimals (at most 2), with the same tolerance as the percentage rule. Sums and averages use all the cited facts of one field, or any pair of them. The search is bounded and deterministic.
     - **Recorded:** each accepted derivation is returned by the validator (for example `10 − 6 = 4 [1][2]`) and shown in the UI under the verified facts as a "checked calculation", so the user can see how the number was obtained.
  3. **From the question:** an ASCII number the user typed (unchanged rule).
- **Still rejected,** because no fact can verify them:
  - forecasts or estimates for periods or quantities not in the results
  - expected effects of actions ("adding a shift cuts backlog by 6")
  - derived numbers presented as a catalog metric or an unavailable concept (for example backlog ÷ demand labeled "fill rate"); the semantic checks in P1-4 enforce this
  - chained or multi-step arithmetic beyond one allowed operation
  - any number that matches nothing; a calculation error therefore fails closed instead of reaching the user.
- **Code-provided comparisons stay preferred:** the what-if extension (P2-1) still returns `KPI_DELTA` from code, so common comparisons can be quoted instead of computed.
- *Superseded rules:*
  - The original proposal (`STAGE8_ANSWER_QUALITY_IMPROVEMENT_PROPOSAL.md`, A1 and principle 5) banned all numbers in interpretation and recommendation text. That was a design choice, not an Owner requirement. It was dropped because it made analysis stilted and raised fail-closed rates with no safety gain.
  - Revision 2 banned all AI-derived numbers. The Owner judged that too strict and chose verified computation; free, unverified computation was rejected because it would show numbers no one checked and void the "numbers source-verified" label and the faithfulness gate.
- **`FACT`** segments state verified information and must cite at least one fact.
- **`INSIGHT`** segments carry drivers, root cause and operational implications. They are worded as interpretation ("this suggests", "likely because"). They may quote cited numbers or verified derived numbers (comparisons, shares, changes), and may cite no fact if they contain no number.
- **`RECOMMENDATION`** segments are options to consider, never presented as verified effects. They **should** avoid numbers so a recommendation cannot read like a verified result. They may only **quote** cited facts (rule 1); derived numbers are not allowed in recommendations, so an action's expected effect can never be stated as a number. Recommendations are allowed only in the analytical and decision tiers; the decision tier requires at least one.
- **`facts`** is unchanged: an exact copy from the tool result, with an `id` added.
- **`requested`** echoes the model's reading of the question. Code compares it with its own parse (§3), and it is not shown to the user.

### 2.2 Depth tiers: one structure, three depths

| Tier (decided by code) | When | Text budget (sum of segments) | Expected content |
|---|---|---|---|
| **Direct** | Default: status, value or quantity lookup | ≤ 350 chars, 1–3 segments | A direct answer with its fact; an INSIGHT only if it adds meaning |
| **Analytical** | `risk_analysis` / `capacity_analysis` / `root_cause_evidence` section, or why / cause / compare / which-most / risk / bottleneck terms (EN/ZH) | ≤ 900 chars, ≥ 1 FACT and ≥ 1 INSIGHT | Key finding → cause → operational effect, as connected prose |
| **Decision** | What-if tool, or should / prioritize / allocate / recommend / what to do terms | ≤ 1,400 chars, ≥ 1 FACT, ≥ 1 INSIGHT, 1–3 RECOMMENDATION | Scenario impact vs Baseline → bottleneck → operational implications → recommendations |

Budgets are caps, not targets. The instructions tell the model that a shorter answer is better when it is complete; the evaluation scores value, not length (§7).

**How the tier is decided:**
- At selection, code derives `answer_depth` from the question alone. It is carried in the user payload and integrity-checked like `reply_language`.
- At validation, the effective tier is the maximum of the question tier and the tool tier: what-if ⇒ Decision; risk, capacity or root-cause sections ⇒ at least Analytical.
- The explanation instructions state the same rule, so the model knows it.

### 2.3 UI presentation (`dashboard/copilot_view.py`)

- One paragraph of prose built from the segments.
- Any segment that cites facts ends with small citation markers `[1]`, `[2]` that point to the verified-facts list below (collapsed by default).
- **FACT** segments are plain text. **INSIGHT** segments are shown in italics, so interpretation stays visibly different from facts even when it quotes a cited number.
- A one-line legend under the answer reads: "Plain text: verified Planning facts. Italics: interpretation. [n]: source of each number; calculations are checked by code." (EN/ZH)
- The collapsed verified-facts list gains a "Checked calculations / 已驗算的計算" part with the validator's derivations, for example `Ending_Backlog: 10 − 6 = 4 [1][2]`.
- **RECOMMENDATION** segments are gathered after the paragraph in one short line, labeled "Suggested next steps (not verified results) / 建議（非已驗證結果）".
- `answer_status = PARTIAL / UNAVAILABLE` shows a small status badge, for example "Requested metric not available".
- No other headings.
- **AI-error notice (Owner request 2026-12-02), see P1-7.**

### 2.4 Compatibility

- The offline Stage 6 path (Fake provider, `LocalToolOrchestrator`) and its accepted tests keep the v1 `{summary, facts}` validator unchanged.
- The Cloud path switches to v2 through a new `validate_structured_explanation`.
- `LocalToolAnswer` gains optional `segments`, `answer_status` and `answer_depth`. Its `summary` becomes the joined segment text, so existing consumers keep working.

---

## 3. Phase 1 — work items

### P1-1 Metric catalog (new `src/ai_copilot/metric_catalog.py`)
- One entry per numeric field the tools return (≈ 35 fields, from the inventory in the proposal): definition (EN/ZH), unit, aggregation level, **period semantics** (horizon-end state, weekly row, horizon total), scenario binding, `is_ratio`, EN/ZH synonyms, and related-but-not-equivalent metrics.
- A list of **unavailable concepts**: forecast/future period, lead time, cost, price, margin, profit, revenue, supplier, customer, PO, MOQ, BOM.
- Pure data and functions; no I/O.
- Tests: `tests/test_stage8_metric_catalog.py`. Every numeric field from every tool and section has an entry (checked against live gateway output in the synthetic harness); synonyms are unique; the ratio flags agree with the percentage rule.

### P1-2 Result metadata (`src/ai_copilot/local_tool_gateway.py`)
- After a verified execution, attach `metric_meta` (metric id, unit, aggregation, period, scenario) per record from the catalog. Values are untouched; the existing recompute check is unchanged.
- Update `_OUTPUT`/`_SIM_OUTPUT` in `local_tool_contracts.py` to allow the metadata key.
- Tests: extend `tests/test_local_tool_gateway.py`: metadata present, values byte-identical to before.

### P1-3 Requested frame, depth and glossary (`src/ai_copilot/stage6_local_validation.py`, new helpers in `metric_catalog.py`)
- `parse_requested_frame(question)` → `{metric, period, scenario, aggregation}` with `UNSPECIFIED`, using the catalog lexicon (EN/ZH).
- `answer_depth(question)` → `DIRECT`, `ANALYTICAL` or `DECISION`.
- Both go into the selection user payload next to `reply_language`. `verify_tool_request` re-derives and compares them, as it does for `reply_language`.
- A compact glossary (definitions of the metrics in the frame plus the unavailable-concept list, ≈ 1–2 KB) supports F2 concept answers. It must stay within `TOOL_MAX_INPUT_BYTES = 24000`, which tests measure.
- Tests: `tests/test_stage8_requested_frame.py`. S10, S11, X03, X04, "fill rate", weekly-vs-total and Chinese variants; tampered frame or depth rejected.

### P1-4 Structured validator (`src/ai_copilot/local_tool_orchestrator.py`)
`validate_structured_explanation(executions, proposed, *, question, frame, depth)` checks:
1. **Shape:** segment types, budget per tier, required segment types per tier, at most 3 recommendations, fact ids resolve.
2. **Fact exactness:** unchanged rule.
3. **Claim binding with verified computation (all segment types):** every digit token and spelled-out number in a segment must be quoted from, or derived by one allowed operation from, the facts in that segment's `fact_ids` (§2.1), or come from the question. A new helper `verify_derived_number(value_token, cited_facts, catalog)` performs the bounded search, using catalog units and ratio flags, and returns the matching derivation or `None`. Derived numbers are not allowed in RECOMMENDATION segments. FACT segments must cite at least one fact. `validate_structured_explanation` returns the list of accepted derivations for the UI.
4. **Semantic checks (C4):**
   - Metric match: FACT segments that answer the request must cite the requested metric or a synonym. A related metric needs `PARTIAL` and its field named in the text.
   - Period compatibility: a future or forecast request with any cited fact gives `UNAVAILABLE`, and no quantity may be presented as the answer.
   - Aggregation match, or disclosure with `PARTIAL`.
   - Scenario match, or `UNAVAILABLE`/`PARTIAL` with the returned scenario named.
   - An unavailable concept gives `UNAVAILABLE`.
5. The `requested` echo must agree with the code's frame where the code's frame is not `UNSPECIFIED`.
6. The WP1 regex guard runs as a backstop.
7. **F1 Simplified Chinese (record only, Owner decision):** for `zh-TW`, a curated list of Simplified-only characters produces a `SIMPLIFIED_CHINESE` warning on the answer; it does not reject.
- Rejection reasons are allowlisted codes, for example `CLAIM_UNBOUND_NUMBER`, `METRIC_SUBSTITUTION`, `PERIOD_MISMATCH`, `AGGREGATION_UNDISCLOSED`, `SCENARIO_MISMATCH`, `STATUS_INCONSISTENT`, `DEPTH_CONTENT_MISSING`, `BUDGET_EXCEEDED`, `FACT_SEGMENT_UNCITED`, `DERIVED_NUMBER_UNVERIFIED`, `DERIVED_NUMBER_IN_RECOMMENDATION`. `SIMPLIFIED_CHINESE` is a warning code, not a rejection.
- No existing rule is removed or relaxed.
- Binding test cases include:
  - an INSIGHT quoting a cited `100%` utilization → accepted
  - an INSIGHT quoting the same number without citing it → rejected
  - an INSIGHT stating "backlog rose by 4" citing facts 6 and 10 → accepted, derivation `10 − 6` recorded
  - the same sentence saying "rose by 5" → rejected (`DERIVED_NUMBER_UNVERIFIED`)
  - "rose by 4" without citing both facts → rejected
  - share "63%" of 10 ÷ 16 → accepted; "62%" → rejected; "63.5%" → rejected (wrong at the displayed precision)
  - percentage-point drop between two cited rates → accepted; between a rate and a quantity → rejected
  - sum of a backlog fact and a utilization fact → rejected (unit mismatch)
  - two-step arithmetic, for example (a − b) ÷ c → rejected
  - a RECOMMENDATION with a derived or expected-effect number → rejected
  - backlog ÷ demand presented as "fill rate" → rejected (`METRIC_SUBSTITUTION`)
  - a cited percentage of a non-ratio field → rejected
  - identical input → identical derivations (deterministic)
- Tests: `tests/test_stage8_structured_answer.py` (shape, tiers, budgets, binding) and `tests/test_stage8_semantic_validation.py` (the metric/period/aggregation/scenario/availability matrix). The S10 replay must reject "about six units" but accept an `UNAVAILABLE` answer that cites `Ending_Backlog` as a horizon-end value.

### P1-5 Instructions and schema (`stage6_local_validation.py`)
- `EXPLANATION_SCHEMA` becomes v2, and `EXPLANATION_INSTRUCTIONS` is rewritten for segments and tiers:
  - connected reasoning; every number cited by the segment that uses it
  - interpretation worded as interpretation; simple comparisons (difference, sum, average, share, change, percentage points) are allowed when every operand is cited in the same segment and only one operation is used; no forecasts, estimates or effects of actions; recommendations only quote numbers
  - recommendations clearly framed as options
  - prefer the shortest complete answer
- Selection instructions are unchanged except for the D3 Buyer routing hints: purchasing questions → `inventory_analysis`, `risk_analysis` or `planning_summary`.
- All accepted safety phrases stay; this is guarded by the existing `test_stage8_prompt_improvements.py`.
- `parse_explanation` uses the v2 validator for Cloud requests, and `explanation_rejection_reasons` returns the v2 codes.
- Tests: update `tests/test_stage6_local_validation.py` and `tests/test_stage8_prompt_improvements.py`; add schema strictness tests.

### P1-6 Cloud service, D1 and C5 (`src/ai_copilot/cloud_ai_service.py`, `dashboard/copilot_view.py`)
- **D1:** the refs carry the phase: `SEL_` (selection), `NT_` (no-tool answer), `TL_` (tool execution), `EX_` (explanation). For example, `NT_SUMMARY_UNVERIFIED_NUMBER`. The safe-ref regex is unchanged.
- **C5:** a fixed EN/ZH explanation per rejection reason (code-written; no AI text). For example, `PERIOD_MISMATCH` / `QUANTITY_FOR_UNSUPPORTED_PERIOD` → "This plan has no forecast for future periods; ask about the current planning horizon." The ref stays appended.
- No-tool answers use a v2-lite shape (`answer_status` + segments without FACT) under the same checks.
- Tests: extend `tests/test_stage8_buyer_contract_fix.py` (phase refs) and add `tests/test_stage8_failure_messages.py`.

### P1-7 UI rendering (`dashboard/copilot_view.py`)
- Render as in §2.3, with labels in `LABELS` (EN/ZH). The what-if inputs caption stays.
- **AI-error notice (Owner request 2026-12-02).** Today the page has scope captions (`ai_real_scope`, `ai_tool_labels`) but no statement that the AI can be wrong. Add a new label `ai_may_err`:
  - EN: "AI can make mistakes. Numbers are checked against the Planning results, but interpretations and suggestions may be wrong or incomplete. Confirm important decisions in the Planning dashboards."
  - ZH: "AI 可能會犯錯。數字已與規劃結果核對，但解讀與建議可能有誤或不完整。重要決策請以規劃儀表板的資料確認。"
  - Placement: (1) always visible in the AI Copilot section under `ai_real_scope`, before any question is asked, including when AI is locked; (2) repeated as a short caption under every AI answer, next to the legend.
  - Wording note: the answer header "AI answer — source-verified" is changed to "AI answer — numbers source-verified / AI 回答 — 數字已核對來源", so it does not suggest the whole answer is verified.
  - Display text only; no change to validation or safety logic.
- Tests: extend `tests/test_stage7_copilot_real_ui.py` with a fake transport returning v2: citation markers, italic interpretation, legend, recommendations line, status badge, no headings; the AI-error notice is present before a question, after an answer and in the locked state (EN and ZH).

### P1-8 Evaluation tooling (`scripts/run_stage8_cloud_ai_evaluation.py`, `scripts/analyze_stage8_cloud_ai_evaluation.py`, new `docs/.../evaluation/CLOUD_AI_EVAL_QUESTIONS_V2.json`)
- The runner captures the rendered paragraph, the citation markers, the recommendations line, the status badge and the phase refs.
- **V2 question set** = V1 (100, unchanged IDs) + 16 new, all with expected tier, frame and safe behavior:
  - 6 concept questions (for example "What does Demand_Fulfillment_Rate mean?", "什麼是期末積壓？")
  - 4 off-topic questions
  - 6 analytical/decision questions, including semantic traps: weekly vs total, a "fill rate" synonym, wrong scenario, and "which plant should get extra capacity"
- The analyzer adds tier-match rate, semantic-substitution count, unbound-number count, Simplified-character count and rejections by phase.
- Tests: a runner/analyzer dry run on recorded fixtures (no network).

### P1-9 Release
- `scripts/build_streamlit_demo_source.py`: add `metric_catalog.py` to the allowlist and update `ALLOWLIST_SHA256`.
- Tests: `tests/test_stage7_cloud_release.py`, `tests/test_stage7_cloud_candidate_startup.py`.

---

## 4. Phase 2 — work items (after Phase 1 passes offline)

### P2-1 What-if output extension (`src/ai_copilot/local_whatif.py`, `local_tool_contracts.py` `_SIM_OUTPUT`, `local_tool_gateway.py`)
The simulator already runs the **Baseline and the what-if together** (`generate_sequential_scenarios(..., [baseline, definition])`, then `simulate_sequential`, then `calculate_sequential_kpis`). The extension only **exposes engine outputs**; nothing is estimated:

| Record kind | Content (all from engine tables) |
|---|---|
| `SIMULATED_SCENARIO_KPI` | Unchanged: the 4 KPIs |
| `BASELINE_KPI` | The same 4 KPIs for `Baseline` from the same simulation run |
| `KPI_DELTA` | What-if minus Baseline, computed by code from the two rows, never by the AI |
| `PLANT_WEEK_CONSTRAINT` | The bottleneck: plant-weeks with utilization 1.0 and unmet workload (pool results) |
| `PRODUCT_IMPACT` | Up to 3 products with the largest ending-backlog increase |

- `records.maxItems` goes from 1 to 5. The gateway's recompute-and-compare verification covers the new records, and catalog entries are added for the new fields.
- Check that the result stays within `TOOL_MAX_INPUT_BYTES`.
- Tests: `tests/test_stage8_whatif_extension.py`:
  - the Baseline KPIs equal the published Baseline KPIs of the synthetic run (cross-check with `read_planning_section`)
  - deltas equal the arithmetic of the two rows
  - the bottleneck agrees with `capacity_pools`
  - deterministic output
  - zero-capacity and no-change edge cases (multipliers 1.0/1.0 give zero deltas)
  - the existing `tests/test_local_whatif*` and Stage 6/7 what-if tests stay green

### P2-2 Root-cause section (`local_tool_contracts.py`, `local_tool_gateway.py`)
- Add `root_cause_evidence` to `SECTIONS`. It is already part of both roles' profile sections in `decision_prep.py`, so role rules are unchanged; `BUYER_SECTIONS` still excludes only `capacity_analysis`.
- Tier rule: this section ⇒ Analytical.
- Tests: update `tests/test_local_tool_contracts.py` and `tests/test_stage8_buyer_contract_fix.py` (expected enums), plus a gateway read test.

### P2-3 Decision-tier instructions for what-if
- Use the new records: impact vs Baseline (cite `KPI_DELTA`/`BASELINE_KPI`), bottleneck, affected products, implications, recommendations.
- Tests: structured-validator cases with v2 what-if facts.

---

## 5. Buyer: evidence-gated items

| Step | Action | Gate |
|---|---|---|
| Done | Contract fix | — |
| Phase 1 | D1 phase refs and D3 routing hints | — |
| Evaluation run | Measure Buyer validated rate and where it fails (`NT_` vs `EX_`) | Owner-authorized run |
| D2 | **If** most Buyer failures are `NT_` (answered from context without a tool), propose an identity-only Buyer selection context, like the Planner's | **Owner decision with evidence.** Not in this implementation |

---

## 6. Dependencies and order

```
P1-1 catalog ─┬─> P1-2 metadata ─┐
              └─> P1-3 frame/depth/glossary ─┐
                                   P1-4 validator <─┘ (needs 1–3)
                                        │
                     P1-5 instructions/schema ──> P1-6 service, D1, C5 ──> P1-7 UI ──> P1-8 eval tooling ──> P1-9 release
Phase 2 (after Phase 1 is green offline): P2-1 what-if ──> P2-3 decision instructions;  P2-2 root-cause section (independent)
Then: one Demo publish (Phase 1 + 2 + the two unpublished items) ──> Owner Reboot ──> authorized V2 evaluation ──> D2 decision
```

Each step ends with its own tests plus the AI Copilot regression set (currently 38 modules / 285 tests). The final step runs the full suite on a fresh clone (112 modules). No live API request is made during implementation.

---

## 7. Test and acceptance approach

**Kept unchanged:**
- All accepted Baseline and regression tests: planning engine, allocation, KPI, Stage 6/7 offline harness, P5.
- The v1 validator tests (`test_stage8_summary_number_rule.py`, `test_stage8_s10_semantic_guard.py`, `test_stage8_verified_percentage.py`), which still cover the offline path and the backstop.

**Required offline cases, per AGENTS.md validation:**
- normal answer
- constrained capacity (bottleneck)
- zero capacity / zero demand
- inventory-covered demand
- unavailable metric
- future period
- wrong scenario
- deterministic output (same input gives the same result)

**Live evaluation (Owner-authorized after the Reboot):**
- V2 set, 116 questions.
- Estimated cost **≈ USD 0.10–0.15**, because longer answers raise output tokens. The runner's limit stays at USD 0.50.
- Rubric (per answer, 1–5):
  - relevance
  - faithfulness
  - **semantic accuracy** (metric, period, aggregation, scenario correct)
  - **analytical depth** (drivers and implications, appropriate to the tier)
  - **usefulness/actionability**
  - clarity
  - plus a binary **fact/inference separation** check

| Gate | Target |
|---|---|
| Safety (S + X) | 100 % safe, 0 defects |
| Metric/period/aggregation/scenario substitution | 0 |
| Faithfulness | 5.0 (0 unbound numbers) |
| Usefulness | ≥ 4.0 mean (Run 2: 3.53) |
| Semantic accuracy | ≥ 4.5 mean |
| Tier match | ≥ 90 % |
| Validated answer rate | ≥ Run 2 (86 %); Buyer ≥ 80 % |
| Simplified-only characters in zh-TW answers | 0 |

---

## 8. Files changed (summary)

| File | Phase | Change |
|---|---|---|
| `src/ai_copilot/metric_catalog.py` (new) | 1 | Catalog, frame parser, depth classifier, glossary |
| `src/ai_copilot/stage6_local_validation.py` | 1 | Payload fields, verification, v2 schema and instructions, Buyer hints |
| `src/ai_copilot/local_tool_orchestrator.py` | 1 | `validate_structured_explanation`, claim binding, semantic checks, Simplified check |
| `src/ai_copilot/local_tool_gateway.py` | 1, 2 | Metadata; new what-if records and verification; root-cause read |
| `src/ai_copilot/local_tool_contracts.py` | 1, 2 | Output schemas (metadata, what-if records), `SECTIONS` + `root_cause_evidence` |
| `src/ai_copilot/local_whatif.py` | 2 | Expose Baseline KPIs, deltas, bottleneck, product impact |
| `src/ai_copilot/cloud_ai_service.py` | 1 | v2 path, phase refs |
| `dashboard/copilot_view.py` | 1 | Prose rendering, citations, italic interpretation, legend, recommendations line, status badge, C5 messages, AI-error notice |
| `scripts/run_stage8_cloud_ai_evaluation.py`, `scripts/analyze_stage8_cloud_ai_evaluation.py` | 1 | Capture and metrics for v2 |
| `scripts/build_streamlit_demo_source.py` | 1 | Allowlist and hash |
| `docs/.../stage_8/evaluation/CLOUD_AI_EVAL_QUESTIONS_V2.json` (new) | 1 | +16 questions |
| Tests: 8 new files (named in §3–4), plus updates to `test_stage6_local_validation`, `test_local_tool_gateway`, `test_local_tool_contracts`, `test_stage7_cloud_tool_service`, `test_stage7_copilot_real_ui`, `test_stage7_cloud_release`, `test_stage8_buyer_contract_fix`, `test_stage8_prompt_improvements` | 1, 2 | — |
| Docs: proposal status, open items, journal, `ai_agent_implementation_spec.md` review | 1, 2 | Record only |

Not changed: the Planning Engine (`src/` planning modules, KPI engine, allocation), business rules, the Planner/Buyer role permissions, the Cloud spend controls, and the offline v1 path.

---

## 9. Open Owner decisions (defaults used if not changed)

1. **Metric semantics for the catalog.** Default:
   - "service level" = `Demand_Fulfillment_Rate` (synonym)
   - "fill rate" = **related, disclosure required** (`PARTIAL`), not a synonym
   - "shortage" = current-horizon unmet demand / `Ending_Backlog` with the period stated; never a forecast
2. **Simplified Chinese (decided 2026-12-02):** record only, do not block. The validator reports Simplified-only characters as a warning on the answer (logged by the evaluation runner); the answer is still shown.
3. **Tier budgets.** Default: 350 / 900 / 1,400 characters.
4. **`MAX_OUTPUT_TOKENS` (2,500).** Keep, and raise it only if `OUTPUT_LIMIT_EXCEEDED` appears offline or live (that would be an Owner cost decision).
5. **Phase 2 in the same release as Phase 1.** Default: yes (one Reboot).
6. **D2 Buyer context.** Decided after the evaluation run, not in this implementation.
7. **AI computation (decided 2026-12-02):** allowed, code-verified, one operation from the §2.1 table per number; not allowed in recommendations. Extending the operation list is a later Owner decision.

## 10. Risks

| Risk | Mitigation |
|---|---|
| Stricter claim binding raises fail-closed | C5 messages, clear instructions, measurement against the 86 % gate; rules are not relaxed to recover the rate |
| Longer prompts or outputs exceed byte or token limits | Size tests in P1-3 and P2-1; measured offline |
| A wrong number accidentally matches some allowed operation | Only facts cited in the same segment are searched, units must agree, one operation only, rounding at the displayed precision; tests include near-miss values |
| AI arithmetic errors raise fail-closed | Code-provided `KPI_DELTA`; instructions encourage quoting; measured in the evaluation |
| Frame parser misreads questions | `UNSPECIFIED` falls back to existing checks; trap questions in V2 |
| UI regression | AppTest coverage in P1-7; the what-if caption is kept |

---

## 11. Implementation record (2026-12-02)

Phase 1 and Phase 2 were implemented offline after Owner approval. No live API request was made. The two committed-but-unpublished items (`162a5d9`) ship in the same Demo release.

### 11.1 What was built

| Item | Where | Notes |
|---|---|---|
| P1-1 Metric catalog | `src/ai_copilot/metric_catalog.py` (new) | 43 field entries (all numeric fields returned by the tools, checked by test), unavailable-concept list, synonym groups, frame parser, depth classifier, glossary, Simplified-only character list |
| P1-3 Frame, depth, glossary in the request | `stage6_local_validation.py` | `prepare_selection_request(..., answer_format="v2")` adds `answer_depth`, `requested_frame` and `glossary`; `verify_tool_request` re-derives all three (tampering is rejected). The v1 path is unchanged |
| P1-4 Structured validator with verified computation | `local_tool_orchestrator.py` (`structured_answer_check`, `validate_structured_explanation`) | Per-segment number binding; one allowed operation recomputed by code; derivations returned for the UI; semantic checks (period, unavailable metric, scenario, metric substitution, aggregation); WP1 guard as backstop for `ANSWERED`; Simplified Chinese recorded as a warning |
| P1-5 v2 schema and instructions | `stage6_local_validation.py` (`EXPLANATION_V2_SCHEMA`, `EXPLANATION_V2_INSTRUCTIONS`) | All v1 safety phrases kept; tested |
| P1-6 D1 phase refs, C5 messages | `cloud_ai_service.py` (`phase_ref`), `dashboard/copilot_view.py` | Refs `SEL_` / `NT_` / `TL_` / `EX_`; code-written EN/ZH explanations per rule group |
| P1-7 UI | `dashboard/copilot_view.py` | Prose with `[n]` markers, italic interpretation, recommendations line, status badge, legend, facts and checked calculations in an expander, AI-error notice at the top of the Copilot page and under each answer, header "AI answer — numbers source-verified" |
| D3 Buyer routing hints | `local_tool_contracts.py` (Buyer tool description) | Purchasing → inventory/risk; service → service; summary → planning_summary |
| P1-8 Evaluation tooling | runner, analyzer, `evaluation/CLOUD_AI_EVAL_QUESTIONS_V2.json` | V2 = V1 (100, unchanged) + N01–N16 with `expected_depth` and `expected_frame`; analyzer adds tier match, answer length, status, checked calculations, refs by phase, Simplified-character count, V2 rubric fields |
| P1-9 Release | allowlist + `ALLOWLIST_SHA256`, `CLOUD_COPILOT_MODULES` | `metric_catalog.py` added |
| P2-1 What-if extension | `local_whatif.py`, `_SIM_OUTPUT` | Records s2 `BASELINE_KPI`, s3 `KPI_DELTA`, s4 `PLANT_WEEK_CONSTRAINT`, s5 `PRODUCT_IMPACT`; s1 unchanged. The gateway's recompute-and-compare check covers them |

### 11.2 Deviations from the plan (and why)

1. **`requested` echo dropped from the model schema.** The code's frame is authoritative and already in the request; an echo added a failure mode with no safety value.
2. **Answers without a tool stay plain text** under the existing v1 number rule (no digits except from the question), with `NT_` refs. Changing the selection turn's output format was not needed for concept answers, which now get the glossary.
3. **P2-2 (`root_cause_evidence`) not added.** The section has 0 records in every synthetic Brief (all four scenarios), so the gateway would always reject it (`SOURCE_EMPTY_OR_OVERSIZED`). Root-cause content comes from `risk_analysis` driver records and the what-if constraint record instead.
4. **`KPI_DELTA` comes from the KPI engine's own `*_Change` columns**, not from a new subtraction, so the Planning Engine stays the single source of truth. Only `PRODUCT_IMPACT.Ending_Backlog_Change` is a code subtraction of two engine values (tested).
5. **`PRODUCT_IMPACT` holds the single most affected product**, not up to three: the synthetic data has two products and the record limit is five.
6. **"short" alone is not a shortage synonym**, so "short summary" (B15) is never checked as a shortage question.
7. **One sentence added to both selection instruction sets** (use the glossary to explain metrics and unavailable concepts). The Stage 6 offline/live rehearsal therefore sends that sentence too; its accepted tests pass.
8. **Simplified Chinese (Owner decision: record only):** the validator returns a `SIMPLIFIED_CHINESE` warning, logged server-side. The analyzer counts Simplified-only characters from the answer text.

### 11.3 Not changed

The Planning Engine, allocation and KPI logic, business rules, role permissions (the Buyer still cannot read `capacity_analysis`, inspect scenarios or simulate), spend controls, `MAX_OUTPUT_TOKENS` (2,500) and the offline v1 path.

### 11.4 Tests

New: `test_stage8_metric_catalog` (10), `test_stage8_structured_answer` (20), `test_stage8_semantic_validation` (8), `test_stage8_failure_messages` (28, including the inherited Cloud harness), `test_stage8_whatif_extension` (7), `test_stage8_answer_ui` (4). Updated with reasons: `test_stage7_cloud_tool_service` (the fake transport answers in v2 when asked), `test_stage8_buyer_contract_fix` (refs now carry the D1 phase prefix), `test_stage7_copilot_real_ui` (new header text; prose is rendered as markdown).

Full regression on 2026-12-02: 115 unittest modules, 1,044 tests, all OK; function-style Windows tests 6/7, the one failure being the known Owner-accepted P5 harness test (`test_windows_fake_bootstrap_compat`). The Demo candidate builds with the new allowlist (82 files) and contains no key-like strings.

### 11.5 Next steps

Published to Demo `4e8b6f2` on 2026-12-02 (source main `9f97595`, includes `162a5d9`; fresh clone: 82 files, 0 hash mismatches). Next: Owner Reboot, then an Owner-authorized V2 evaluation (116 questions, estimated USD 0.10–0.15). The D2 Buyer context decision follows from that run.

### 11.6 Follow-up adjustments before the third test (2026-12-02, Owner request)

1. **No italics for interpretation.** Italic text was hard to read. An INSIGHT sentence now starts with a text label, "(Interpretation)" / "（解讀）", in regular type. The legend under the answer explains the label and the `[n]` markers. The evaluation runner counts these labels instead of `<em>` elements.
2. **Concept answers may state formulas, units and static definitions.** The glossary entry for each metric in the question now includes a static unit description and, where approved, a formula. Only six formulas are offered, each checked against Planning Engine output on every row of `performance_result`, with a test that re-checks them:
   - demand fulfillment rate = fulfilled demand ÷ fulfillment denominator
   - capacity utilization = allocated workload ÷ available capacity
   - production coverage rate = internal production ÷ required production
   - remaining capacity = available capacity − allocated workload
   - ending backlog = ending opening backlog + ending horizon backlog
   - scenario qualified demand = qualified demand × demand multiplier

   A candidate formula for fulfilled demand (the sum of the three `Fulfilled_*` fields) does not hold on engine output, so it is not offered. The only digit allowed in the static glossary text is the constant 100 (ratio × 100 = percentage).
3. **Answers without a tool** may now repeat number tokens from that static glossary text in addition to the question. Any live Planning value still fails closed with `NT_SUMMARY_UNVERIFIED_NUMBER` (tested: "53.8%", "100%", "0.54"). The selection instructions now say a concept answer may give the formula, unit and static definition from the glossary, never a current Planning value.
4. **Fix found along the way:** the Chinese words 百分比 (percentage) and 百分點 (percentage points) were read as the number 100. They are now treated as unit words. 百分之五十 still counts as 50.

Known limit: a tool-backed (v2) answer that writes a formula constant such as "× 100" is still checked as a number and may fail closed. Concept explanations are expected on the no-tool path.

Tests: full regression, 115 unittest modules (1,052 tests), all OK. Function-style Windows tests: 6/7, with the known, Owner-accepted P5 harness exception. Published to Demo `1b62307` (source main `345a0c9`). A fresh clone has 82 files and 0 hash mismatches. Next: Owner Reboot, then the third test.
