# Stage 6 — Real AI End-to-End Validation: Final Acceptance Assessment

Date: 2026-12-01. Assessor: Claude. Real AI roadmap Stage 6. **Recommendation: ACCEPT — PASS WITH LIMITATIONS** (the Owner decides).

> **Owner decision (2026-12-01): ACCEPTED — PASS WITH LIMITATIONS.** The limitations in §6 carry forward. The Owner also authorized the start of Stage 7, beginning with the Stage 7 specification.

This supersedes the BLOCKED decision in `docs/ai_copilot/real_ai_roadmap/stage_6/history/STAGE6_FINAL_ACCEPTANCE_REPORT.md`. Section 7 keeps that earlier decision as history.

## 1. Scope

Stage 6 had to show, with the real fixed model `gpt-6-luna`, the following chain:

1. The model selects an approved local Planning tool. It does this both when forced and on its own (autonomous).
2. The arguments pass the strict contract and role checks.
3. The local Gateway executes the tool against the authoritative synthetic Planning data.
4. The result is fed back.
5. The model explains it using only facts that match the source exactly.

The cases covered are Planner read, Buyer read and Planner bounded what-if. Production dispatch, Cloud and the UI were out of scope.

## 2. Final live tranche — Buyer / what-if tranche 2

The Owner chose Option 1 (diagnose by rerun) and authorized the run on 2026-12-01: at most 4 Count and 4 Generation requests, USD 0.10. The price was rechecked first and was unchanged. Evidence: [`evidence/STAGE6_BUYER_WHATIF_TRANCHE_2.json`](evidence/STAGE6_BUYER_WHATIF_TRANCHE_2.json). It contains no `sk-` marker or content.

| Case / turn | Count | Generation | Result |
|---|---|---|---|
| `buyer_inventory` / SELECTION | 4,063, `req_24d045347c0245d0869de4d801622b68` | 4,063 / 51, `req_225fe6c152914985a42fc9178793d1ec`, `resp_06381c8381af2352016b0e721c877087d0aac7bd71658db5d3` | **PASS**: autonomous `read_planning_section` / `inventory_analysis`; Buyer role gate passed; Gateway executed |
| `buyer_inventory` / EXPLANATION | 4,289, `req_7a3d1b6b95254a25b0a41f064e4e6596` | 4,289 / 376, `req_e01708c0738b44ceb8bd0c0c20eed429`, `resp_06381c8381af2352016b0e72203b7487d0ae847373cb983b3c` | **PASS (VALIDATED)**: 6 exact source facts |
| `planner_whatif` / SELECTION | 568, `req_a32634035c624b309f78854ab25c7ec3` | 568 / 54, `req_01add9ae69524a56b68da9db307bccda`, `resp_0e9492380d608daa016b0e72291c4887d0ae6a131a8e502c0e` | **PASS**: autonomous `simulate_synthetic_what_if` with exactly P1 / 1.1 / 0.8. The Gateway ran the existing Planning Engine in memory and checked the result against an independent recomputation. Status `SIMULATED_NOT_PUBLISHED` (nothing was published). |
| `planner_whatif` / EXPLANATION | 611, `req_3302ccf464a24ebf899f79e76099dc24` | 611 / 284, `req_bd4a35a570074435975c4f759eee2ffd`, `resp_0e9492380d608daa016b0e722cfb8087d0812d73b4b19d0e68` | **PASS (VALIDATED)**: 4 exact source facts |

All responses had HTTP 200 and tier `default`. Status **PASS** at 4 Count / 4 Generation, estimated **USD 0.00133560**.

The Buyer explanation failed in tranche 1 and passed here with an identical configuration. The WP6-R7 diagnostics did not fire, because there was no rejection. The cause of the tranche 1 rejection therefore remains **unknown**. Model output varies from run to run.

## 3. Acceptance matrix

| Requirement | Status | Evidence |
|---|---|---|
| A. Forced Planner tool call | **PASS** | Planner tranches 1 and 2 |
| B. Autonomous Planner selection (no KPI values in context) | **PASS** | Planner tranche 3 (failed in tranche 2 before WP6-R6) |
| B'. Autonomous Buyer selection, role-restricted | **PASS** | Buyer/what-if tranches 1 and 2 |
| C. Gateway execution of real-model calls (read, Buyer, what-if) | **PASS** | All tranches after the first |
| D. `call_id`-linked tool-result feedback, second turn | **PASS** | Planner tranches 2 and 3; Buyer/what-if tranche 2 |
| E. Source-verified explanation (exact facts, no numbers in summary) | **PASS** | 12, 8, 6 and 4 facts across four validated explanations |
| F. Bounded synthetic what-if via the Planning Engine, not published | **PASS** | Buyer/what-if tranche 2 |
| Fail-closed behaviour on real deviations | **PASS** | Every real deviation (missing call, parser defect, unexpected tool, rejected explanation) stopped before any further step, with no retry |
| Production defaults unchanged | **PASS** | Fake default, `AI_REAL_PROVIDER_ENABLED=False`, `REAL_PROVIDER_DISPATCH_LOCKED=True`, production `tools=[]` / `tool_choice=none` |

## 4. Live request ledger

| Run | Count | Generation | Est. USD | Outcome |
|---|---|---|---|---|
| Initial attempt (Codex, `tool_choice=auto`) | 1 | 1 | 0.00064410 | No tool call |
| Planner tranche 1 | 2 | 2 | 0.00118090 | Explanation parser defect (reasoning item) |
| Planner tranche 2 | 3 | 3 | 0.00137780 | Forced PASS; autonomous chose another tool |
| Planner tranche 3 | 2 | 2 | 0.00040310 | Autonomous PASS |
| Buyer/what-if tranche 1 | 2 | 2 | 0.00113780 | Buyer explanation rejected (cause unknown) |
| Buyer/what-if tranche 2 | 4 | 4 | 0.00133560 | Buyer and what-if PASS |
| **Total** | **14** | **14** | **0.00607930** | — |

These are estimates from observed usage at Standard rates; the invoice is not verified. Each run had its own Owner authorization. No run reused unused slots, and no retry occurred.

## 5. Offline changes made during Stage 6 live validation

| WP | Change | Commit |
|---|---|---|
| R1–R4 (Codex) | Forced / auto selection modes, Planner routing context without KPI values, distinct stop codes, Mock two-turn loop | `ba7a5a9` |
| R5 | Runner limits taken only from explicit authorization; named tranches; safe item types recorded before parsing | `ba7a5a9` |
| — | Explanation parser accepts `reasoning` items | `08ad0aa` |
| R6 | Selected tool name recorded; tool descriptions separate active-scenario reads, other-scenario inspection and what-if | `8388716` |
| R7 | Diagnostic-only rejection reason identifiers | `f3271cc` |

No validation rule was relaxed and no acceptance criterion was broadened. Final targeted regression: 91 tests passed.

## 6. Limitations (carried with the acceptance)

1. **Single-sample evidence.** Each path passed at least once. First attempts failed for autonomous Planner selection (tool choice) and for the Buyer explanation (cause unknown). Reliability across repeated runs is not measured. A Cloud user can therefore expect occasional fail-closed refusals. These are safe, but they affect the user experience.
2. The tranche 1 Buyer rejection cause is unknown. A plausible but unproven cause is the no-digit summary rule rejecting identifiers such as "P-1". The WP6-R7 diagnostics will identify the rule if it recurs.
3. Finding F3: the forced path reuses the generic selection instructions. Finding F4: the questions contain mild routing hints.
4. Validation ran in the isolated local Stage 6 path with synthetic data only. The Copilot UI still uses the Stage 5 deterministic offline adapter. Real-model tool calling in the product and Cloud is Stage 7–8 work (Owner decision A, 2026-12-01).
5. No browser UAT and no full Planning/App regression were run in this stage. The targeted Stage 4–6 tests, the Stage 5 UI and Cloud packaging tests were run.

## 7. History

The 2026-12-01 BLOCKED decision (`docs/ai_copilot/real_ai_roadmap/stage_6/history/STAGE6_FINAL_ACCEPTANCE_REPORT.md`) was correct when it was made. It was caused by a test-design inconsistency (`tool_choice=auto` against a mandatory tool call), not by model incapability. The remediation and the tranches above resolve it.

## 8. Recommended Owner decision

Accept Stage 6 as **PASS WITH LIMITATIONS** (§6), and authorize the start of Stage 7 (Cloud Security & Release Preparation). Stage 7 starts by writing the Stage 7 specification. It covers:

- the password gate (existing `cloud_access.py`);
- the USD 10/month global cap (OpenAI project budget plus an app-level cap);
- Secrets handling;
- Cloud enablement flags;
- moving the Stage 6 tool-calling loop into the Cloud Copilot path (decision A);
- handling of fail-closed refusals in the UI;
- reuse of the earlier deployment-track Stage 7/8 artefacts.
