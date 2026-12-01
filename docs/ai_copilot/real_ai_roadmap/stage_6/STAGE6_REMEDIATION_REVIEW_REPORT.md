# Stage 6 — Independent Review of the Planner Tool-Calling Remediation

Date: 2026-12-01. Reviewer: Claude. Real AI roadmap Stage 6 (not the older deployment-track "Stage 6" in `docs/deployment/`).

## 1. Objective and scope

Independently verify Codex's targeted offline remediation (`docs/ai_copilot/real_ai_roadmap/stage_6/history/STAGE6_REMEDIATION_EXECUTION_REPORT.md`) against the diagnosis (`docs/ai_copilot/real_ai_roadmap/stage_6/history/STAGE6_TOOL_CALL_DIAGNOSIS.md`), decide whether it can be accepted as the local implementation baseline, and define what remains before the next Planner live validation.

Out of scope: credential access, any real Count/Generation request, Buyer and what-if live cases, Stage 7/8, Git commit/push. None of these occurred.

## 2. Durable record of the Stage 6 live attempt (summary of temporary evidence)

`tmp/` is temporary, so the essential facts of the first live attempt are copied here.

| Item | Value |
|---|---|
| Authorization (expired, not reusable) | ≤6 Count / ≤6 Generation, USD 0.25, `gpt-6-luna`, Standard tier, no retry |
| Executed | 1 Count + 1 Generation (Planner `planner_read`, selection turn) |
| Count | HTTP 200, 4,811 input tokens, request `req_dfcc34ccb5b246a7b80384e9c9db9688` |
| Generation | HTTP 200, `completed`, tier `default`, 4,811 in / 326 out, request `req_0064b1b98c174467affdeecc9d42bc4b`, response `resp_0a28860d5007c8f2016b0e58138f2c87d0997141832387d865` |
| Request / Count projection SHA-256 | `5a8bcf4a…b80db` / `551d2585…e978` |
| Outcome | No function call → stop code `UNEXPECTED_OR_MISSING_TOOL_CALL` → Stage 6 **BLOCKED**. No Gateway execution, no second turn, Buyer/what-if not sent. |
| Estimated token charge | USD 0.00064410 (estimate from observed usage; invoice not verified) |
| Confirmed cause | Test design inconsistency: `tool_choice=auto` permits a no-tool reply, but the case required a tool call. The model's reason is unknown (raw response not retained). |

## 3. Files inspected

`src/ai_copilot/stage6_local_validation.py` (request builder, `verify_tool_request`, `parse_selection`, `prepare_explanation_request`, offline loop), `docs/ai_copilot/real_ai_roadmap/stage_6/history/run_stage6_live_validation.py`, `src/ai_copilot/stage6_live_budget.py`, `tests/test_stage6_local_validation.py`, `tests/test_stage6_live_runner.py`, `src/ai_copilot/local_tool_contracts.py`, `local_tool_gateway.py`, `local_tool_orchestrator.py` (diff vs `64ca69a`), `src/ai_copilot/provider.py`, `cloud_ai_service.py`, `decision_prep.py`.

Files modified by this review: none in source/tests. Created: this report; moved the handover report into `docs/ai_copilot/real_ai_roadmap/project_handover/`.

## 4. Review findings per work package

| WP | Codex claim | Independent verification | Verdict |
|---|---|---|---|
| R1 Forced vs autonomous | `forced_read` (Planner only) vs `auto` | `tool_choice={"type":"function","name":"read_planning_section"}` only for Planner; Buyer forced rejected at build and verify time; distinct wire and Count fingerprints, cross-mode Count evidence rejected | **PASS** |
| R2 Routing context | Planner auto sees identity + source refs only | `verify_tool_request` enforces the exact 8-key projection and rejects `sections`; explanation turn reuses the same projected input plus the `function_call_output`, so KPI values reach the model only through the verified tool result | **PASS** |
| R3 Error classes | Four separate stop codes | Present in both validation module and runner; unknown/forbidden tools still rejected by the original `TOOL_UNKNOWN` / `ROLE_FORBIDDEN`; schema and numeric bounds not relaxed | **PASS** (see F2) |
| R4 Mock two-turn loop | Forced and auto both complete | Runner tests drive `live.run()` with fake credential/transports and a socket-connect guard; 2 Count + 2 Generation per mode, distinct per-turn fingerprints; no-call / wrong-tool stop at 1+1 with no tool execution | **PASS** |

Production boundary: no changes to `provider.py` (`REAL_PROVIDER_DISPATCH_LOCKED=True`), `cloud_ai_service.py` (`AI_REAL_PROVIDER_ENABLED` default False), fixed model, production `tools=[]` / `tool_choice=none`, Gateway, registry, Planning Engine or Stage 5 App. Confirmed.

### Findings

- **F1 (blocking for the next live run, not for offline acceptance).** The live runner is not yet configured for the proposed tranche. `CASES` still holds the original three cases (Planner read, Buyer, what-if) and calls `prepare_selection_request` without `selection_mode`, so in a real run the Planner case would now be *auto only*. Forced mode is exercised only through a test monkeypatch. `stage6_live_budget.py` still hardcodes 6 Count / 6 Generation / USD 0.25 and the runner records `authorized_budget_usd: "0.25"` — values of the expired authorization. The output path is fixed and the runner refuses to start while the previous metadata file exists (`PRIOR_TRIAL_METADATA_EXISTS`), which is safe but also means it cannot run a new tranche without changes.
- **F2 (minor, diagnostic).** `output_item_types` is only recorded after `parse_selection` succeeds. If the live response fails parsing (e.g., mixed message + call, multiple calls), the safe item-type summary is lost — the same diagnostic gap that made the first failure hard to analyse.
- **F3 (minor).** The forced Planner path reuses `SELECTION_INSTRUCTIONS` ("If no tool applies, reply briefly"), which contradicts a forced call. Harmless because `tool_choice` overrides it, but worth noting.
- **F4 (note).** The Planner question text includes "Use source-backed Planning evidence", a mild routing hint. Acceptable, but autonomous-selection results should be reported with this caveat.
- **F5 (note).** Codex's final regression was 4 targeted tests. That is narrower than the earlier 46-test post-live set; this review covered that gap (§5).

## 5. Tests performed

Code hashes for `stage6_local_validation.py`, the runner, both Stage 6 test files and `local_tool_contracts.py` were recorded before the run and re-verified identical after Codex's report was delivered, so the results below apply to the final remediation code.

| Command | Result |
|---|---|
| `.venv312/bin/python -B -m unittest tests.test_stage6_live_budget tests.test_stage6_live_runner tests.test_stage6_local_validation tests.test_local_tool_contracts tests.test_local_tool_gateway tests.test_stage5_offline_tool_bridge tests.test_ai_copilot_provider tests.test_decision_controls` | **52 PASS, 0 FAIL** (192.9 s) — same module set as the 46-test post-live regression, +6 new tests |
| `git diff --check` | PASS (no output) |

All tests used synthetic data and fake transports; no credential or network access.

| Acceptance item | Status |
|---|---|
| Offline remediation R1–R4 | **PASS** |
| Stage 4/5 tool and provider regression (targeted) | **PASS** |
| Live runner ready for new tranche | **FAIL** (F1) |
| Real-model forced call / autonomous selection / post-tool explanation | NOT COVERED |
| Buyer, what-if live, browser UAT, full Planning/App regression | NOT COVERED |

## 6. Decision

The remediation is **accepted as the current local Stage 6 implementation baseline (offline only)**. It does not establish real-model Tool Calling; Stage 6 remains **BLOCKED** until new authorized live evidence exists.

## 7. Remaining work before the next Planner live validation

Minimal offline change (WP6-R5, estimated small, runner/ledger only):

1. Replace the hardcoded case list with an explicit Planner tranche: `planner_read_forced` (`forced_read`) and `planner_read_auto` (`auto`), both expecting `read_planning_section` / `service_analysis`. Buyer and what-if removed from this tranche.
2. Make Count/Generation limits and the USD ceiling explicit constructor parameters of `Stage6LiveBudget` (this tranche: 4 / 4 / Owner-defined ceiling), recorded in metadata; no default inherited from the expired authorization.
3. Write to a new metadata file per tranche; keep the refuse-to-overwrite guard.
4. Record `output_item_types` before parsing so failures still leave a safe summary (F2).
5. Offline tests for the above with fake transports only; rerun the 8-module targeted set.

Proposed live tranche (requires new Owner authorization; **not authorized**):

| Case | Turns | Count | Generation |
|---|---|---|---|
| A. Forced Planner call → Gateway → feedback → explanation | 2 | 2 | 2 |
| B. Autonomous Planner selection → Gateway → feedback → explanation | 2 | 2 | 2 |
| **Total maximum** | | **4** | **4** |

Fixed `gpt-6-luna`, Standard tier, ≤8,000 counted input / 2,500 output per Generation, fresh Count before every Generation, no retry/fallback, stop on first failure. Run A first; if A fails, stop (B would not be meaningful). If A passes and B returns no call, record "autonomous selection not passed" — A does not substitute for B. Token-only upper estimate at the caps: USD 0.0082 for four Generations; the existing reservation policy holds USD 0.01 per Generation, so a ceiling of at least USD 0.04 is needed (a USD 0.10 ceiling gives headroom). Pricing must be rechecked immediately before execution.

Buyer and bounded what-if live cases remain separate, later acceptance items.

## 8. Security and Git status

No credential read, no API request, no Cloud action, no commit/push/reset/clean. Branch `main`, local HEAD `f6e0bf7`, behind `origin/main` (`64ca69a`) by one commit; 0 staged. This review added only untracked documentation under `docs/ai_copilot/real_ai_roadmap/`.

## 9. Recommended Owner decisions

1. Approve WP6-R5 (runner/ledger parameterisation, offline only).
2. After WP6-R5 passes, authorize the 4 Count / 4 Generation Planner tranche with a USD ceiling (recommended USD 0.10) and confirm credential access through `LocalValidationFileCredential`.
