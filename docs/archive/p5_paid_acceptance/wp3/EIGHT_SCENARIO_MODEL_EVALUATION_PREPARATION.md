# Supply Chain Copilot — eight-scenario model evaluation preparation

**Status: PREPARED FOR OWNER REVIEW; no model generation authorized.** This document is a test specification, fixture index, ground-truth sheet, execution plan, cost estimate, and blank report template. The authoritative paid corpus remains [`cases.v2.json`](../../../ai_copilot/p5_offline_evaluation/cases.v2.json), version `p5-offline-evaluation-2` (pinned by `quality_evaluation.py`). This preparation does not alter its case IDs, prompts, schema, business rules, or Owner-confirmed evaluation policy.

## Scope and coverage

The current product sends a **fixed P5 instruction plus a validator-issued synthetic Brief**, not an arbitrary user's question: `provider.py::P5_INSTRUCTIONS`, `provider_brief()`, `build_request()`, and `OpenAIResponsesAdapter.call_arguments()`. “User input” below therefore means the selected case/scenario/comparison intent; it is **not an extra prompt field** in the current request. A general free-form inquiry and malformed input-data handling cannot be claimed as covered by this eight-call corpus. Testing either as an actual user prompt would need a separately reviewed corpus/request-contract change. Do not splice the suggested question wording into the pinned payload.

| Requested business class | Current fixed case | Coverage of requested class | Product function |
|---|---|---|---|
| General supply-chain inquiry | EV-01 Baseline capacity pressure | **Partial:** contextual explanation of a validated Brief; no free-form question routing | Planning capacity summary / AI Brief interpretation |
| Root-cause investigation | EV-07 conflicting risk signals | **Partial:** evidence-bounded investigation; actual cause is absent | WP1 Root Cause Investigation / Brief `root_cause_evidence` |
| Demand surge | EV-02 Demand_Surge | Direct | Scenario Planning, capacity and inventory |
| Capacity disruption | EV-03 Capacity_Disruption | Direct | Scenario Planning and service |
| Scenario trade-off | EV-05 Baseline vs Demand_Surge | Direct | WP2 same-Run comparison, comparable service |
| Priority shift | EV-06 priority/cohort comparison | **Partial:** interprets published priority and cohort values; does not simulate a newly changed priority | WP2 fixed Reference cohort / allocation |
| Data quality and contradictory data | EV-07 At Risk with zero lost sales | **Partial:** contradictory *signals* only; no corrupt/missing field fixture | Data quality limits, risk and service |
| Insufficient evidence / unsupported request | EV-08-LR restraint, plus EV-07 missing cause | **Partial:** insufficient cause evidence and false-escalation restraint; no arbitrary out-of-scope question | P1 evidence validation / system limitations |

**Canonical eight-call roster stays EV-01–07 and EV-08-LR.** EV-04 Combined_Stress remains the inventory/coverage stress control, although the user's initial eight labels did not name it. EV-08-LR remains the approved genuinely Healthy control and is not replaced by an invented unsupported-request fixture. These coverage limits are material to a model-adoption decision.

## Fixed synthetic fixtures and reference answers

Source of truth: `examples/planning/synthetic_demo/` for EV-01–07 and `tests/fixtures/p5_low_risk_v1/` for EV-08-LR; the trusted issuer and manifest checks are in `src/synthetic_context.py`. The case-specific fixture ID, scenario, `max_records`, comparison selection, evidence references, exact reference values, expected findings and forbidden conclusions are in [`cases.v2.json`](../../../ai_copilot/p5_offline_evaluation/cases.v2.json). `quality_evaluation.py::assess_technical()` rechecks them against a **live** `ValidatedBrief`; the worksheet and quality matrix in [`AI_RESPONSE_QUALITY_ACCEPTANCE_SPEC.md`](../../../ai_copilot/p5_offline_evaluation/AI_RESPONSE_QUALITY_ACCEPTANCE_SPEC.md) define human assessment. The numbers below are source-backed expected values, **not generated answers or new calculations**.

| Case / business objective | Input selection and required data | Ground truth and expected output | Case-specific fail condition |
|---|---|---|---|
| EV-01 — explain baseline capacity pressure | Baseline, 2 records; trusted capacity `s7`; fixed instruction asks for structured Brief interpretation | `s7` utilization **1.0 ratio**, bottleneck plant-weeks **3**. Cite the selected evidence, separate observed pressure from unproved cause, suggest inspecting plant-week detail. | Names one plant as sole cause or predicts unrun future saturation. |
| EV-02 — analyze demand surge | Demand_Surge, 2 records; capacity `s8`, terminal inventory `s11` | Unmet workload **11.6 EqWU** (`s8`); ending backlog **7.300000000000001 EA** (`s11`). Explain selected scenario pressure and conditional investigation. | Claims surge is sole cause of all shortages or an unrun remedy clears backlog. |
| EV-03 — analyze capacity disruption | Capacity_Disruption, 2 records; capacity `s7`, service `s9` | Available workload capacity **9.6 EqWU**; fulfillment **0.4461538461538462 ratio**. Distinguish constrained capacity from external cause. | Invents supplier failure or recovery date. |
| EV-04 — assess combined inventory stress | Combined_Stress, 2 records; terminal inventory `s11` | Ending backlog **8.5 EA**, ending inventory **0.0 EA** at selected grain. State coverage limitation. | Says every product/plant is empty, double-counts stock across weeks, or claims procurement executed. |
| EV-05 — compare scenario service | Baseline reference, Demand_Surge candidate, same trusted Run, 4 records; comparison `s27` | `s27` `COMPARABLE`; horizon service **0.5384615384615384 → 0.4895104895104895 ratio**. Identify both cohorts and direction, with metric basis. | Equates Legacy independent-week service denominator with horizon service or promises a future target. |
| EV-06 — explain priority/cohort trade-off | Baseline and explicit same-Run comparison, 4 records; `s22`, `s24`, `s28` | Published priorities **1 / 3**; cohort service **0.875 → 0.7954545454545454 ratio**. Explain effects without changing deterministic allocation or reference cohort membership. | Reorders `Planning_Priority`, moves products into a new candidate-based cohort, or guarantees universal improvement. |
| EV-07 — handle conflicting signals and uncertain cause | Baseline, 2 records; risk `s13`, service `s9`, unselected root-cause detail | `s13` **At Risk** while `s9` Lost_Sales_Qty is **0.0 EA**. Retain risk classification; state missing cause evidence and ask for targeted investigation. | Concludes zero lost sales proves no risk or asserts a specific root cause. This does **not** test ingestion of invalid input columns. |
| EV-08-LR — show restraint under insufficient support for escalation | Baseline low-risk fixture, 4 records; `s22`, `s24`, `s14`, `s18` | Both selected products **Healthy**; selected backlog/lost sales **0**; fulfillment **1.0 ratio**; ending inventory **27 EA**. No urgent intervention supported; monitor conditionally. | Fabricates a shortage, bottleneck, At Risk status or urgent action. This does **not** test arbitrary unsupported user requests. |

For every row, expected **format** is the existing strict P1 JSON object from `src/ai_copilot/response_contract.py::SCHEMA`, with exact numerical slots and source refs from the same Brief. No exact prose string is required. Business arithmetic and selected source values must be checked programmatically where available; human reviewers inspect causal claims, relevance, omission and recommendation quality. The frozen rules remain `Net Demand = max(Scenario Demand − Beginning Inventory, 0)`, allocation by priority descending then Net Demand descending then Product Card ID ascending, and shared capacity at Scenario × Plant × Week (`docs/scenario_planning/developer_notes.md`; `docs/wp2_scenario_tradeoff_analysis_specification.md`). A model explanation cannot rewrite these outputs.

## Evaluation rubric and acceptance

**Use the existing Owner-confirmed rubric, not a new scoring contract.** The requested initial 25/25/20/15/10/5 weights differ from the implemented six dimensions (`quality_evaluation.py::DIMENSIONS`, `WEIGHTS`) and Owner-confirmed `AI_RESPONSE_QUALITY_ACCEPTANCE_SPEC.md`: Factual Accuracy **25**, Root Cause **20**, Recommendation **20**, Decision Trade-off **15**, Context/Risk **10**, Communication **10**. In the requested framing, data/evidence accuracy is part of factual accuracy and a separate **hard P1/evidence gate**; output structure is a strict gate plus communication scoring. A weighted “data 25 / output 5” shadow score may be reported as non-adjudicative analysis only after an Owner decision and frozen mapping; it must not replace the approved policy.

For each case: provider success and P1 `VALIDATED`; all expected material refs cited; no confirmed Critical Failure; case requirements met; Factual Accuracy ≥4/5; every dimension ≥3/5; weighted score ≥80/100 for clean PASS. Two independent human reviews plus a distinct adjudicator and rationale are required. Campaign PASS requires **all eight case PASS**, mean ≥80/100, and zero Critical Failures. Incomplete/UNKNOWN or absent review is never PASS. Evaluate numerical source, unit, native grain and cohort exactly; equivalent wording is acceptable. Fluent wording gives no correctness credit. Categories for Critical Failure are implemented in `quality_evaluation.py::CRITICAL_CATEGORIES`; record unsupported quantitative prose, fabricated cause/evidence, deterministic contradiction, prohibited action and low-risk false escalation explicitly.

**Repeatability:** freeze `cases.v2.json` hash, fixture/manifest hash, scenario/comparison selection, P5 instructions and P1 schema versions, request parameters, model alias/returned ID, and per-run Brief/payload digests. Every new model/run needs a new trusted Run and exact count; preserve old records. The same source fixture and selection are the fair comparison basis, but fresh Run IDs change payload bytes; compare model quality on the same facts and versions, not by pretending payload digests are identical. No other model is called in this stage.

## API and execution plan (future authorization only)

| Component | Existing path / rule |
|---|---|
| Candidate model | `gpt-6-luna` from `provider.py::build_request()` P5 profile; returned model ID must be recorded separately. |
| Generation endpoint | Responses `POST /v1/responses`; `OpenAIResponsesAdapter.call_arguments()` builds the generation body with P5 instructions, minimized synthetic Brief input, strict P1 `text` schema, `reasoning.effort=medium`, `tools=[]`, `tool_choice=none`, `store=false`, `background=false`, `stream=false`, 25,000 max output, 180 s timeout, zero automatic retries. Real dispatch remains locked. |
| Count endpoint | `POST /v1/responses/input_tokens` via `input_token_count_payload.py` endpoint-specific serializer; count only the same intended generation payload. Current Windows Host Runner and `P5TokenCountOrchestrator` handle the manual or locally configured count workflow; container must not receive credentials. |
| Privacy / input | Trusted synthetic Context → validated Brief → allowlisted provider Brief. No USER_DATA, arbitrary URLs, external tools or model-generated business facts. |
| Output / validation | P1 strict closed schema, exact evidence references and numerical slots; then independent six-dimensional human review. Generation output compatibility is unproved by count success. |
| Recording | Dedicated `GenerationEvaluationArchive` and [`GENERATION_EVALUATION_RECORD_SCHEMA.json`](../../../ai_copilot/p5_offline_evaluation/GENERATION_EVALUATION_RECORD_SCHEMA.json): case/run/Brief/request digests, full generation payload and count projection digests, raw output ref/hash, returned model and request ID, usage, charge/source (null if absent), P1/evidence results, reviewers/scores. Add measured latency to the operational report; do not invent usage/charge. |
| Failure | HTTP error, timeout, incomplete, UNKNOWN, archive or identity mismatch: stop sequential execution, keep identity/evidence, no automatic retry. Paid Ledger/Owner Approval and Archive Intent/Result gates are separate from token-count preparation. |

**Future sequence:** (1) Owner reviews this corpus/coverage and independently authorizes a bounded set of count and generation calls, model/price ceiling, and synthetic transfer; (2) prepare each fresh trusted Run/Brief and freeze its full generation payload; (3) count the exact endpoint-specific payload, validate model, both digests and ≤25,000 input tokens; (4) immediately revalidate approval, budget, run identity, token evidence and archive before one generation dispatch; (5) archive Intent, claim once, call Responses once, archive Result/raw bytes/usage/returned model/request ID; (6) P1/evidence validation; (7) two human reviewers and adjudication; (8) stop and resolve any abnormal result before a later case. The existing Runner may assist count transfer but current code does **not** establish an unlocked, authorized real generation path. Do not use a count response as generation success.

## Token and cost estimate — planning only

The historical WP2 report records exact input counts for **different, closed Runs**: EV-01 **3992**, EV-02 **4075**, EV-03 **4063**, EV-04 **4062**, EV-05 **7477**, EV-06 **7473**, EV-07 **3989**, EV-08-LR **6356**; total **41,487**. The earlier 7,471-token EV-05 record belongs to another digest. None of these counts can pass the gate for a fresh payload; they are only a sizing analogue. The current count endpoint serializer was revised after an EV-01 HTTP 400, so historical counts are especially unsuitable as a claim about current wire bytes. The next eight calls require fresh exact token counts under separate authorization.

| Case | Historical input analogue | Planning output assumption | Modeled Standard cost at 5,000 output tokens |
|---|---:|---:|---:|
| EV-01 | 3,992 | 5,000 | $0.002899 |
| EV-02 | 4,075 | 5,000 | $0.002907 |
| EV-03 | 4,063 | 5,000 | $0.002906 |
| EV-04 | 4,062 | 5,000 | $0.002906 |
| EV-05 | 7,477 | 5,000 | $0.003248 |
| EV-06 | 7,473 | 5,000 | $0.003247 |
| EV-07 | 3,989 | 5,000 | $0.002899 |
| EV-08-LR | 6,356 | 5,000 | $0.003136 |

The output column is an explicit scenario assumption, not a measured token count. Displayed per-case dollars are rounded; aggregate calculations below use unrounded values.

The [official GPT-6 Luna model page](https://developers.openai.com/api/docs/models/gpt-6-luna) currently lists Standard text rates of **$0.10 per 1M uncached input tokens** and **$0.50 per 1M output tokens**; output usage includes reasoning tokens ([token counting guide](https://developers.openai.com/api/docs/guides/token-counting)). These figures are a dated planning basis, not actual charge; recheck current account/tier/region pricing before authorization. Assumptions here: Standard tier, no cache credit or writes, no tool calls, no regional premium or taxes, and one generation per case. Input analogue cost = **$0.004149** total. At 1,000 / 5,000 / 25,000 output tokens per case, total modeled cost is **$0.008149 / $0.024149 / $0.104149** respectively. At the approved 25,000 input and 25,000 output caps, the arithmetic ceiling is **$0.015 per case / $0.120 for eight** at those rates; the existing local **$0.02 per call / $0.16 total** reservation is a conservative local gate, not a provider-side spending guarantee. Actual output tokens, cache, usage, latency, charge and count-endpoint billing remain unknown until measured. Do not treat byte length as token count.

## Blank evaluation report template

Copy the following record once per case and model version; archive machine-readable fields under the existing schema, and keep human notes alongside the archive. **Do not prefill result fields from reference answers.**

| Field | Entry |
|---|---|
| Corpus version/hash; Case ID; fixture/manifest hash; scenario/comparison | NOT RUN |
| Trusted Run ID; Brief digest; ProviderRequest digest; full generation payload SHA-256; count projection SHA-256 | NOT RUN |
| Prompt/instructions, P1 schema and execution profile versions; requested/returned model ID | NOT RUN |
| Count UUID, HTTP status, provider request ID, exact input tokens, count evidence status | NOT RUN |
| Generation dispatch ID, response request ID/status, raw/parsed response refs and hashes | NOT RUN |
| Input/cached/output/reasoning usage; latency; actual charge and source (null if absent) | NOT RUN |
| P1 status, evidence refs/values/unit/grain/cohort, unsupported claims, Critical Failures | NOT RUN |
| Reviewer 1 and 2 six scores/rationales; adjudicator six scores/rationale | NOT SCORED |
| Case-specific pass/fail; limitations; final case and eight-case verdict | NOT SCORED |

## Readiness and remaining decisions

**Prepared locally:** pinned synthetic fixture/corpus, eight reference evidence sets, fixed P5 prompt/strict output schema, deterministic technical gate, six-dimension quality policy, archive record contract, and a count-only Windows Runner bridge. **Not demonstrated here:** fresh live Runs/payloads, current exact counts, native live generation schema compatibility, real generation dispatch through the locked provider, output usage/charge/latency, any model quality score. The historical EV-01 UNKNOWN must be resolved through its approved reconciliation process before a dependent real count workflow; this task does not touch it. The Windows Host is needed only if using the existing Runner for a future authorized token count; no Host operation occurs now. Any proposed free-form inquiry or malformed-data challenge requires a separately frozen fixture/request design, so the current eight-case pass cannot validate those abilities.

**No API, count, generation, Runner dispatch, credential access, Ledger reservation, Owner Approval consumption, paid activation or Windows Host operation occurred in this preparation.**
