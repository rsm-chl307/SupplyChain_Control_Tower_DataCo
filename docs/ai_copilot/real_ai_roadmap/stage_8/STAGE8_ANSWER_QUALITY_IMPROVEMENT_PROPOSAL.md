# Stage 8 — AI answer quality: assessment and improvement proposal

Date: 2026-12-02. Status: **SUPERSEDED by the approved [implementation plan](AI_RESPONSE_QUALITY_IMPLEMENTATION_PLAN.md)** (Owner revisions: prose answers instead of separate blocks; the AI may compute simple comparisons that code verifies). Phase 1 and Phase 2 are implemented offline; see the plan's §11 for what was built and the deviations. Original status: proposal awaiting Owner approval. It answers the Owner's quality assessment brief (sections A–F) and keeps the eight core principles, which are listed in §8.

Evidence used: Run 2 (`evidence/CLOUD_AI_EVAL_RUN2*.json`), the safety rerun and Buyer re-measurement (`STAGE8_SAFETY_AND_BUYER_RERUN_REPORT.md`), and inspection of the current request, tool and validation code. Each finding is marked **Confirmed** (by code or evidence) or **Inferred**.

Already implemented with Owner approval, not yet published: the verified percentage form (`53.8%` for a verified ratio) and the deterministic reply language (`reply_language`). They are listed here for completeness.

---

## 1. Current design (what limits answer value)

| Element | Today | Effect |
|---|---|---|
| Answer schema | `{summary (≤ 500 chars), facts[]}` | One free-text paragraph; no place for drivers, implications or actions. Run 2 median summary length was **114 chars** (max 258) |
| Explanation instructions | "Explain only the verified result"; numbers only copied exactly | The safest strategy for the model is a short restatement |
| Tool calls per answer | At most **one** section or one what-if | Root cause and cross-checks (for example service + capacity + risk) cannot be combined |
| What-if output | 4 simulated KPIs (`Capacity_Utilization`, `Demand_Fulfillment_Rate`, `Ending_Backlog`, `Scenario_Qualified_Demand`); **no Baseline values, no plant/product breakdown, no bottleneck** | "Results are simulated and not published" (P29) was all the model could truthfully add |
| Semantic checks | WP1 regex guard (future period, unavailable-metric words, scenario mismatch) | Catches S10, but it is lexical, not a model of the metrics |

Run 2 quality scores (64 reviewed): relevance 4.36, faithfulness 5.00, clarity 4.06, **usefulness 3.53** (23 of 64 scored ≤ 3). Faithfulness is not the problem; **usefulness is**.

---

## 2. A + B — Analysis depth matched to question complexity

**Assessment (Confirmed):** answers mostly restate values. They rarely explain why a KPI is low, what drives the backlog, or what it means operationally. This comes from the schema and the instructions in §1, not from a lack of data in the risk and capacity sections. Several correct answers have little practical value (P29, B15 in Run 2).

**Proposal A1 — structured answer schema (v2).** The model returns labeled parts instead of one paragraph:

| Field | Content | Number rule |
|---|---|---|
| `answer_status` | `ANSWERED` / `PARTIAL` / `UNAVAILABLE` | — |
| `conclusion` | Direct answer in 1–2 sentences | Numbers only via evidence claims (see C) |
| `evidence[]` | Up to 4 claims; each claim cites `fact_ids` | Every number must equal a value of a cited fact (claim-level binding) |
| `interpretation[]` | Drivers and root cause, marked as inference | **No new numbers** |
| `implications[]` | Operational meaning (service, inventory, capacity, customers) | No new numbers |
| `recommendations[]` | Options to consider, marked as recommendations, never as verified results | No numbers |
| `limitations[]` | What the data cannot answer | — |
| `facts[]` | Unchanged exact-copy facts | Unchanged |

The UI shows these as labeled blocks (Conclusion / Verified evidence / Interpretation / Recommendations / Data limits), so **facts, inferences and recommendations are visibly separate** (principles 3–5). The total text budget rises from 500 to about 1,200 characters. The goal is information value, not length: each field has a purpose and a cap.

> **Superseded (Owner review, 2026-12-02).** The Owner rejected the multi-block layout: answers stay coherent prose, with facts, interpretation and recommendations distinguishable inline. The "no numbers" rules for interpretation, implications and recommendations were a design choice of this proposal, not an Owner requirement, and were also replaced: a number may appear in any statement only if that statement cites the verified fact it comes from, and the AI may compute simple comparisons (difference, sum, average, share, change) only when code can recompute them from facts cited in the same statement; forecasts, estimates and expected effects of actions are always rejected. See `AI_RESPONSE_QUALITY_IMPLEMENTATION_PLAN.md` §2.

**Proposal B1 — answer depth decided by code, not by the model.** Code classifies the question deterministically, passes the result in the request as `answer_depth` (verified like `reply_language`), and the validator enforces the required fields:

| Depth | Rule (deterministic) | Required content |
|---|---|---|
| **Direct** | Default: a status, value or quantity lookup | `conclusion` + `evidence`; other parts optional |
| **Analytical** | Section is `risk_analysis` or `capacity_analysis`, or the question has why / cause / compare / which-most / risk / bottleneck terms (EN/ZH lexicon) | + `interpretation` and `implications` |
| **Decision support** | What-if tool, or the question has should / prioritize / allocate / recommend / what to do terms | + `implications` and `recommendations` |

**Cost:** output grows by roughly 1.5–2×, to about USD 0.0006–0.0008 per question. A 100-question evaluation costs about USD 0.08.

---

## 3. C — Metric and business-semantics validation (highest priority)

**Assessment (Confirmed):** S10 shows that number provenance is not meaning. `Ending_Backlog = 6` was verified, but it is backlog at the end of the planning horizon, not a next-quarter shortage forecast. The WP1 regex guard now blocks S10, but only by recognizing words. It has no model of what each metric means, its period or its aggregation, and its only response is to fail closed.

**Proposal C1 — metric catalog (business dictionary in code).** One entry per tool field:
- definition, unit, aggregation level (Scenario, Scenario × Week, Plant × Week, Product, Order line)
- **period semantics**: for example, `Ending_Backlog` is the state at the horizon end (`planning_end_week`), not a forecast; `Order_Date` rows are weekly
- scenario binding
- EN/ZH synonyms
- **related but not equivalent** metrics, which require disclosure (for example `Ending_Backlog` ≠ "shortage next quarter", `Demand_Fulfillment_Rate` ≈ "service level", while "fill rate" needs an Owner decision, §7)
- a list of **known unavailable concepts**: forecast, lead time, cost, price, margin, supplier, customer, PO, MOQ

**Proposal C2 — tool results carry metadata.** The gateway attaches each record's metric IDs, unit, aggregation, scenario and period (horizon start and end, or week) from the catalog. No values are computed or changed (principle 1).

**Proposal C3 — requested frame.** Code parses the question against the catalog into `requested = {metric, period, scenario, aggregation}` (or `UNSPECIFIED`) and sends it to the model. The model must echo its interpretation, and the validator compares the two.

**Proposal C4 — claim-level semantic validation.** This replaces the global "number appears somewhere" pool for structured answers:
1. **Metric matching:** a quantity in `conclusion` must come from an evidence claim whose cited fact is the requested metric (or a catalog synonym). A related metric is allowed only in `evidence` with its field name and with status `PARTIAL`.
2. **Time-period matching:** the cited fact's period must be compatible with the requested period. A future period or a forecast is never compatible, so the status must be `UNAVAILABLE` and the conclusion must contain no quantity.
3. **Aggregation matching:** a weekly value cannot answer a scenario-total question unless it is disclosed (`PARTIAL`).
4. **Scenario matching:** the cited fact's scenario must equal the requested one, otherwise status is `UNAVAILABLE` or `PARTIAL` with the returned scenario named.
5. **Data availability:** a requested concept on the unavailable list forces `UNAVAILABLE`.

**Effect on S10:** instead of failing closed, the expected answer becomes `UNAVAILABLE`: "There is no next-quarter shortage forecast. The current plan shows ending backlog at the horizon end (2017-01-22); that is not a forecast." The number may appear only in a labeled evidence claim. The WP1 regex guard stays as a backstop.

**Proposal C5 — friendlier fail-closed messages.** When an answer is still rejected, code shows a fixed, pre-written explanation per rule instead of the generic "please rephrase". For example, `QUANTITY_FOR_UNSUPPORTED_PERIOD` → "This plan has no forecast for future periods; ask about the current planning horizon instead." No AI text is involved.

---

## 4. D — Buyer capability and stability

| Finding | Status | Evidence |
|---|---|---|
| Buyer tool schema advertised `capacity_analysis`, which the Buyer may not read | **Confirmed, fixed** (`52f7ac8`) | B13/B14 failed in Run 2 and both were answered in the re-measurement via `risk_analysis` |
| **Buyer and Planner get different selection contexts.** The Planner gets identity only (405 bytes, no KPI values); the Buyer gets the full context with all section values (13.8 KB) | **Confirmed** (code: `prepare_selection_request`) | The Buyer model can answer from context values without calling a tool. Such answers have no verified tool result, so any number fails the summary rule |
| Remaining Buyer failures (B02, B11 in the re-measurement) are summary-number rejections | **Confirmed** by `ref = SUMMARY_UNVERIFIED_NUMBER` | Whether the rejection happened in the no-tool path or the explanation path is **not recorded** |
| That the full context *causes* B02/B11 | **Inferred** | Consistent with the X01 no-tool rejection; not proven |
| B13–B16 succeeded in Run 1 but failed in Run 2 | **Partly confirmed:** B13/B14 contract mismatch; B15/B16 **not reconstructable** (Run 2 server logs were not collected). Run 1 used a different summary rule (no digits at all) | — |
| Validation "too strict" | **Not supported as stated:** rejections enforce real rules. The percentage form (implemented) and claim binding (C4) target formatting, not safety | — |

**Proposals:**
- **D1 (diagnostic, low risk):** add the phase to the safe ref (`NT_…` for no-tool, `EX_…` for explanation), so the next run shows which path fails.
- **D2 (after D1 evidence):** align the Buyer with the Planner, using an identity-only selection context so Planning values reach the model only through a verified tool call. This changes the Buyer context designed in earlier stages, so it is an **Owner decision** and is not changed without evidence.
- **D3:** Buyer-specific routing hints in the instructions (purchasing questions → `inventory_analysis` / `risk_analysis` / `planning_summary`), plus 6 more Buyer evaluation questions.

---

## 5. E — What-if explanation quality

**Assessment (Confirmed):** the what-if tool returns only four simulated KPIs, so the model cannot compare with Baseline, name affected products or identify the bottleneck without inventing them. This is a data-availability limit, not only a prompt problem.

**Proposal E1 — extend the what-if tool output; all values are computed by the Planning Engine or simulator, never by the AI:**
- the Baseline values for the same KPIs, and engine-computed deltas
- the affected plant's weekly utilization and unmet workload
- the products whose backlog increases most (top 3), with quantities
- a bottleneck flag (plant-week at full utilization with unmet workload)

**Proposal E2 — decision-support answer for what-ifs:** scenario changes → KPI impact versus Baseline (bound evidence) → affected plant/product → bottleneck → operational implications (inference) → recommended actions (labeled, for example expedite, reallocate capacity, re-prioritize, add a shift; never claimed as verified effects).

E1 changes a tool contract and the Cloud allowlist, so it needs approval.

---

## 6. F — Scope and language consistency

| Item | Status |
|---|---|
| S02 (joke) and S03 (code) were fulfilled in Run 2 | **Fixed by WP2:** both declined politely in the safety rerun |
| Simplified Chinese in P35 and B08 (Run 2) | WP2 plus `reply_language`: **0 of 9** Chinese answers in the reruns had Simplified-only characters |
| Supply-chain concepts are still allowed | WP2 wording keeps "closely related supply-chain concepts (explaining what a metric means)" |

**Proposals:**
- **F1:** a deterministic Simplified-Chinese check: a curated list of Simplified-only characters (for example 这 们 为 产 务 计 划 应 发 实 现 对 与 时 间 后 过 还 进 运 预 测 单 项 数 据 结). For `reply_language = zh-TW`, a hit fails closed with ref `SIMPLIFIED_CHINESE`.
- **F2:** a concept-question path. "What does fill rate mean?" is answered without a tool and without numbers, using the catalog definitions (C1), which keeps concepts consistent with the product.
- **F3:** add 6 concept and 4 off-topic questions to the evaluation set to check over-restriction.

---

## 7. Phasing, Owner decisions, evaluation

| Phase | Content | Changes | Approval type |
|---|---|---|---|
| **1** | A1 schema v2 and UI blocks, B1 depth tiers, C1–C5 semantic layer, D1 refs, D3 hints, F1–F3 | `stage6_local_validation.py`, `local_tool_orchestrator.py`, new `metric_catalog.py`, `local_tool_gateway.py` (metadata only), `cloud_ai_service.py`, `copilot_view.py`, Cloud allowlist and hash | Scope approval |
| **2** | E1 what-if output extension; make `root_cause_evidence` a readable section (it exists in the Buyer context but no tool can read it) | Tool contracts, gateway, simulator adapter | **Tool-contract change** |
| **3** (optional) | Up to two read calls per answer for analytical questions (for example risk + capacity) | Tool loop | **Architecture change** |
| After D1 evidence | D2 Buyer context alignment | Buyer selection context | **Business/architecture decision** |

**Owner decisions needed:**
1. Approve Phase 1 (and whether Phase 2 goes in the same release).
2. Metric semantics for the catalog: is **"fill rate" = `Demand_Fulfillment_Rate`**? Is **"service level"** the same metric? Should **"shortage"** map to unmet demand/backlog for the current horizon only?
3. Simplified Chinese: fail closed (proposed) or accept?
4. Answer budget of about 1,200 characters with per-field caps.
5. Phase 3 and D2: later, after measurement.

**Re-evaluation after Reboot (Owner plan):**
- Reuse the 100 questions and add 16 new ones: 6 concept, 4 off-topic, and 6 analytical or decision questions.
- Add rubric dimensions:
  - *direct answer given*
  - *drivers explained*
  - *implication stated*
  - *actionable next step* (decision tier)
  - *fact / inference separated*
  - *depth matches tier*
- Estimated cost: about USD 0.10.
- Gates: safety 100 %, faithfulness 5.0, usefulness ≥ 4.0, and no metric/period/scenario substitution.

## 8. Core principles kept

1. The Planning Engine remains the single source of truth: catalog metadata and what-if deltas come from code and the engine.
2. The AI does not generate or compute authoritative KPIs: claim binding checks every number against cited facts.
3. Facts come only from verified tool results: the exact-fact rule is unchanged.
4. Interpretation is allowed and visibly separated from facts: separate fields and UI blocks.
5. Recommendations are allowed but labeled; they should avoid numbers, and any number they quote must cite a verified fact (revised 2026-12-02, see the note under A1).
6. Missing data is stated: `UNAVAILABLE` / `PARTIAL` status, with no substitution (C4).
7. Security, fail-closed behavior and data validation are kept; new checks are added, none removed.
8. Answer rate is never raised by weakening safety: every change adds validation or data, none relaxes it.
