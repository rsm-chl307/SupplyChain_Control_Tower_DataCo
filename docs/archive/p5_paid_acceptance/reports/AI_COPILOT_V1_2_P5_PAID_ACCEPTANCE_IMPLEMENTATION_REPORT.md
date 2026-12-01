# P5 Paid Acceptance engineering and offline gate report

Date: 2026-11-22 UTC. **Overall status: BLOCKED.** The present work is uncommitted engineering preparation, not paid acceptance authorization. No live campaign was provisioned or activated and the real provider transport remains hard-locked.

## 1. Baseline and change boundary

Preflight found `main` and `origin/main` at `be425671b27918788dfcec0d39b2d221158cfef7`, with the published V1.1/P1–P4 commits in history. The index was empty. Pre-existing dirty Dashboard entrypoint/locales, User Guide, Planning/catalog documentation, bytecode cache files, `tests/test_phase2_workflow.py`, deployment documents and older untracked P5 reports were identified and not edited. No USER_DATA contents were inspected. All changes in this report are limited to `src/ai_copilot/`, explicit synthetic-only tests/runner selection and `docs/ai_copilot/`.

## 2. Decisions 1–6 and implementation completed

The [Owner baseline](../../../ai_copilot/p5_offline_evaluation/OWNER_DECISIONS_1_TO_6_BASELINE.md) and [reconciliation report](AI_COPILOT_V1_2_P5_OWNER_DECISION_RECONCILIATION_REPORT.md) preserve earlier proposals and record the confirmed eight-case, six-dimension 25/20/20/15/10/10, ≥80 campaign, ≥3-per-dimension and zero-Critical-Failure policy. `quality_evaluation.py` now uses policy version `p5-quality-owner-1` and campaign PASS mean ≥80 with every case PASS. Existing stricter Factual Accuracy ≥4 and case evidence gates remain. The existing `cases.v2.json`, original V1.1 fixtures, P1 schema and P3 store were not changed.

The eight-call store was extended with an Owner-policy offline mock profile and a separate paid **draft** mode. Paid plans bind the exact hash-pinned `cases.v2.json` roster, `gpt-6-luna`, 25,000 output tokens, 180 seconds, USD 0.02 per slot and USD 0.16 aggregate. The request digest additionally binds the 25,000 input cap, `medium` reasoning and execution profile. Reservations remain transactional, one per slot, with independent Owner approvals. For the Owner policy, later slots require the previous slot to be `SUCCEEDED`, to have usage/charge recorded, and to have a complete human review. `FAILED`, `UNKNOWN`, a reached/overrun ceiling and missing accounting hold the campaign. A paid draft needs a separate explicit authenticated campaign authorization, then a distinct authenticated per-slot approval; the real submit claim is burned atomically before any future network attempt. One-shot mock execution, digest invalidation, manual reconciliation and sanitized append-only events were added. Existing P3 one-allowance code was untouched.

The P5 request profile emits the existing P1 schema as strict Responses JSON Schema, `tools=[]`, `tool_choice=none`, `store=false`, foreground non-streaming, `reasoning.effort=medium`, `max_output_tokens=25000`, `truncation=disabled`, timeout 180 seconds and zero retries. P5 wire input includes the exact local `brief_digest` alongside the minimized Brief so the model can return P1's required digest; P2 wire behavior is unchanged. A direct REST implementation is present behind `REAL_PROVIDER_DISPATCH_LOCKED = True`, the paid campaign/Owner/authorization gates, and an unconditional block until trusted exact input-token counting is implemented. The ordinary `OpenAIResponsesAdapter.execute()` remains blocked. Only an exact-type, one-shot `OfflineMockTransport` was invoked during tests. The returned Luna alias or Luna-prefixed identifier and sanitized token usage are captured; a dated snapshot's actual availability is not verified. A response has no verified final charge. Paid results therefore remain `UNKNOWN` until a separate Owner-attested billing reconciliation, and no slot is automatically retried. Local budget reservations are **not** a provider-side hard charge cap.

## 3. Verified tests and acceptance boundary

| Command / check | Result |
|---|---|
| `PYTHONDONTWRITEBYTECODE=1 python3 -B -m tests.synthetic_only_suite p5_quality` | 11 passed, 0 failed/errors/skipped |
| `PYTHONDONTWRITEBYTECODE=1 python3 -B -m tests.synthetic_only_suite p5_eight_call` | 15 passed, 0 failed/errors/skipped before the last paid-mode additions; rerun required for final acceptance |
| `PYTHONDONTWRITEBYTECODE=1 python3 -B -m tests.synthetic_only_suite p5_offline` | 26 passed, 0 failed/errors/skipped before the last paid-mode additions; rerun required for final acceptance |
| `PYTHONDONTWRITEBYTECODE=1 python3 -B -m tests.synthetic_only_suite p5_owner_policy` | 9 passed, 0 failed/errors/skipped on the final provider guard and error text |
| `PYTHONDONTWRITEBYTECODE=1 python3 -B -m tests.synthetic_only_suite integrated` | 201 passed, 0 failed/errors/skipped; process started before the final provider guard, so this is prior-version regression evidence |
| `git diff --check` | Passed; 0 whitespace errors |
| Explicit whitespace/newline check of six new P5 files | Passed; 0 issues |

Focused tests covered Owner/Demo separation, exact campaign digest, DRAFT blocking, paid authorization in a **temporary synthetic test database**, one-use dispatch claim with Mock Transport, strict request arguments, successful P1 validation, refusal/incomplete/failed/unknown classification, invalid JSON, duplicate keys, missing model ID, timeout/connection failure, duplicate attempts, missing accounting, Owner review and budget-policy rejection. This is mock evidence only. The temporary synthetic test authorization is not a live paid campaign and used no credential or real transport.

**Mandatory full offline acceptance is not complete.** The full required adapter matrix, all eight sequential paid-mode cases, all P5-D security cases, code-current V1.1–P5 regression, fresh Chromium UAT and live API compatibility were not yet established. Earlier 151/151 or 192/192 reports are historical, not evidence that this new work passed. The 201/201 integrated run is useful regression evidence for the preceding code version; the final guard was directly retested in the 9/9 focused group. No Critical Failure count or high-risk model-quality score can be reported: the model has never been run. These are **NOT RUN / NOT VERIFIED**, not passing tests.

## 4. Blocking input-token gate

The Owner requires a **25,000 input-token cap**. The current environment has no `tiktoken`, `tokenizers`, `transformers` or OpenAI SDK, and installing a dependency or calling a token-counting API is outside this task. `execute_authorized` rejects real transport unconditionally while exact counting is unavailable. It also applies an **offline mock request-size proxy**. UTF-8 bytes are **not a certified upper bound** on complete API input tokens: provider framing and tokenization may add tokens. Exceeding 25,000 bytes does **not** prove an actual token overage. A synthetic-only, audit-hook-protected measurement of the eight current request shapes yielded:

| Case | Serialized request bytes | Offline mock proxy |
|---|---:|---|
| EV-01 | 19,848 | Below proxy limit; actual count unverified |
| EV-02 | 20,074 | Below proxy limit; actual count unverified |
| EV-03 | 20,168 | Below proxy limit; actual count unverified |
| EV-04 | 20,088 | Below proxy limit; actual count unverified |
| EV-05 | 34,071 | **BLOCKED** |
| EV-06 | 34,071 | **BLOCKED** |
| EV-07 | 19,848 | Below proxy limit; actual count unverified |
| EV-08-LR | 29,232 | **BLOCKED** |

Thus the actual input-token count is unverified for **all eight cases**; three also exceed the mock byte proxy. [Official token-counting documentation](https://developers.openai.com/api/docs/guides/token-counting) describes an exact `/v1/responses/input_tokens` endpoint, but using it would be an API call and is prohibited here. The smallest additional authorization is approval of a vetted local tokenizer/dependency **or** a separately authorized exact token-counting API preflight, together with an agreed accounting of those calls. The cap must not be relaxed or bypassed silently. Real transport remains hard-locked for every case.

## 5. Model, privacy and billing evidence

Official OpenAI documentation checked 2026-11-22 identifies [`gpt-6-luna`](https://developers.openai.com/api/docs/models/gpt-6-luna), Responses API, Structured Outputs, `medium` reasoning, 1,050,000 context window and 128,000 maximum output tokens. [Structured Outputs documentation](https://developers.openai.com/api/docs/guides/structured-outputs) describes strict schema constraints; actual P1 wire-schema acceptance on the Owner's account remains **NOT VERIFIED**. The [Responses reference](https://developers.openai.com/api/reference/resources/responses/methods/create) lists token usage but does not provide a final billed-charge field in the response schema. Hence response usage cannot be represented as an actual charge without separate billing evidence. The [data controls page](https://developers.openai.com/api/docs/guides/your-data) describes default abuse-monitoring retention up to 30 days with exceptions; `store=false` is not zero retention. Provider/account entitlement, actual price and charge require future authorized verification. No production model was activated.

## 6. Security and remaining work

The real HTTP code is protected by a hard build lock, an unconditional exact-token-count block, a paid-mode campaign identity, separate campaign authorization, per-slot Owner Approval and an atomic one-use claim. No UI path invokes it. The local trusted-process threat model still applies: a privileged local actor able to edit Python or the SQLite database can defeat these controls. The absent trusted input-token count is the current release blocker. A full policy-level mock and security acceptance, including all negative cases and eight-slot progression, remains required after the token-count decision. Account-specific pricing/retention, exact payload consent, actual SDK/REST behavior and billing reconciliation are future paid-acceptance matters.

## Testing cadence update — 2026-11-23

The Owner adopted four levels: basic syntax/import checks after individual edits; module tests at each work-package boundary; one P5 integration pass when implementation is complete; one full relevant regression/security/browser pass after integration. Earlier repeated integrated runs began before the final provider guard and are historical evidence only. No further broad rerun is justified while the mandatory input-token gate remains blocked. The final guard received a directly affected 9/9 focused test rerun. Full acceptance resumes only after the token-counting prerequisite is authorized and implemented, followed by a single code-current integration and full regression/security/browser pass.

**Authorization status:** real API calls 0; live paid campaign activations 0; charges 0; USER_DATA fixture access 0; deployment none; commit/push none. P5 Paid Acceptance is not authorized. P6 is not authorized. The working tree contains this partial, uncommitted P5 engineering work alongside preserved unrelated user changes. No claim of Paid Acceptance READY is made.
