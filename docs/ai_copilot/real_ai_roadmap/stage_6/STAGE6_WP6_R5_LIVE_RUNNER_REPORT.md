# Stage 6 — WP6-R5 Live Runner and Budget Parameterisation

Date: 2026-12-01. Implementer: Claude. Real AI roadmap Stage 6. Owner approved WP6-R5 on 2026-12-01.

## 1. Objective and scope

Fix finding F1/F2 of [`STAGE6_REMEDIATION_REVIEW_REPORT.md`](STAGE6_REMEDIATION_REVIEW_REPORT.md) so that the next Planner live validation can run exactly the proposed tranche under limits taken from a fresh Owner authorization. The work was offline only. No credential was read and no real Count or Generation request was sent. The production Provider, P5 lock, Gateway, tool registry, Planning Engine and Stage 5 App are unchanged.

## 2. Changes

| File | Change |
|---|---|
| `src/ai_copilot/stage6_live_budget.py` | `Stage6LiveBudget` now requires keyword-only `max_count_requests`, `max_generation_requests` and `limit_usd` (a `Decimal`). There are no defaults. The old module constant `LIMIT = 0.25` and the hardcoded 6/6 caps were removed. Construction fails closed on values outside 1–6 requests or USD 0.01–1.00, on a non-`Decimal` amount and on NaN. The per-Generation reserve (USD 0.01), the 8,000 / 2,500 token caps and Standard-tier reconciliation are unchanged. |
| `scripts/run_stage6_live_validation.py` (new) | This is the durable successor of `docs/ai_copilot/real_ai_roadmap/stage_6/history/run_stage6_live_validation.py`. The `tmp/` copy is left unchanged as the runner of the first live attempt. Changes: (1) named tranches: `planner_tool_calling` = `planner_read_forced` (`forced_read`) followed by `planner_read_auto` (`auto`); `buyer_and_whatif` holds the two later cases, which need their own authorization; (2) a `LiveAuthorization` (tranche, max Count, max Generation, USD limit, output path) is required and validated **before** any credential access; it rejects an unknown tranche, limits that cannot complete the tranche, a non-`.json` path, a missing parent directory and an existing output file; (3) each run writes to a new metadata file named by the operator; (4) `output_item_types` (an allowlist: reasoning / message / function_call / other) is recorded before response parsing, so a rejected response still leaves a safe summary; (5) the credential is loaded only after the authorization and the synthetic-context checks pass; (6) the metadata records the tranche, the planned cases, the authorized limits and `selection_mode` per turn; (7) a CLI takes every limit as a required argument. |
| `tests/test_stage6_live_budget.py` | Rewritten for explicit limits: no-default construction, invalid limits, 4/4 caps, the USD ceiling blocking before the request cap, the uncertain-usage halt and cached-input pricing. |
| `tests/test_stage6_live_runner.py` | Imports the runner from `scripts/` instead of the git-ignored `tmp/`. The previous import would have failed in a clean checkout. New tests: forced→auto full PASS (4/4, ordered turns, distinct fingerprints, item types); a forced no-call or wrong-tool response stops before the Gateway, the second turn and the auto case (1/1); an auto failure after a forced PASS is reported separately (3/3, forced listed as completed); a two-call response is rejected with item types recorded and no call content persisted; authorization failures stop before the credential is read and before the output file is written; an existing output file is never overwritten; the `buyer_and_whatif` tranche completes under its own authorization; the CLI requires every limit. |

The runner is not part of the Cloud deployment. `scripts/` is outside `ALLOWED_ROOTS` in `scripts/build_streamlit_demo_source.py`.

## 3. Tests

| Command | Result |
|---|---|
| `.venv312/bin/python -B -m unittest tests.test_stage6_live_budget tests.test_stage6_live_runner` | **12 PASS, 0 FAIL** |
| `.venv312/bin/python -B -m unittest tests.test_stage6_live_budget tests.test_stage6_live_runner tests.test_stage6_local_validation tests.test_local_tool_contracts tests.test_local_tool_gateway tests.test_stage5_offline_tool_bridge tests.test_ai_copilot_provider tests.test_decision_controls tests.test_stage7_cloud_release tests.test_cloud_paths` | **70 PASS, 0 FAIL** (127.7 s) |
| `git diff --check` | PASS |

All tests used fake credentials, fake transports and a socket-connect guard.

| Acceptance item | Status |
|---|---|
| Limits come only from an explicit authorization | PASS |
| Planner tranche = forced then auto, stop on first failure | PASS |
| Safe item types recorded on rejected responses (F2) | PASS |
| No credential access before authorization validation | PASS |
| Runner and tests reproducible from a clean checkout | PASS (verified on a separate worktree after commit; see §5) |
| Real-model evidence | NOT COVERED (requires new Owner authorization) |

## 4. Remaining limitations

- Findings F3 (the forced path reuses the generic selection instructions) and F4 (the routing hint in the question) are unchanged by design and must be noted when reporting live results.
- Pricing constants reflect the 2026-12-01 check and must be rechecked immediately before any live run.

## 5. Git

This work and the previously uncommitted Stage 6 offline implementation were committed together with explicit paths only. Before the commit, local `main` was moved forward to the published Stage 5 commit `64ca69a` without touching the working tree. Unrelated P5 and documentation changes remain uncommitted. The commit is the one titled `feat(ai-copilot): Stage 6 offline tool-calling loop and parameterised live runner`. After the commit, the Stage 6 test modules were rerun on a separate clean `git worktree` of that commit.

## 6. Next Owner decision

Authorize the Planner live tranche:

```
.venv312/bin/python -B -m scripts.run_stage6_live_validation \
  --tranche planner_tool_calling --max-count 4 --max-generation 4 \
  --usd-limit 0.10 --out docs/ai_copilot/real_ai_roadmap/stage_6/evidence/STAGE6_PLANNER_TRANCHE_1.json
```

The authorization covers credential access through `LocalValidationFileCredential` and at most 4 Count and 4 Generation requests within the stated USD ceiling (USD 0.10 recommended). The run uses no retry and no fallback, and stops at the first failure.
