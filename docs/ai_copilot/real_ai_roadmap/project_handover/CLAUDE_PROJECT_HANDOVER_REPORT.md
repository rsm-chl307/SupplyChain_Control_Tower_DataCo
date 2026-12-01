# Claude Project Handover Audit — Supply Chain Planning Copilot

Date: 2026-12-01 (audit snapshot taken 06:06–06:10 UTC). Auditor: Claude (taking over from Codex).
Scope: read-only repository, documentation and test audit. No source, test or documentation file was modified. No credential was read, no API request sent, no Git write operation performed.

> **Addendum (2026-12-01, later):** Codex completed the remediation after this snapshot (`docs/ai_copilot/real_ai_roadmap/stage_6/history/STAGE6_REMEDIATION_EXECUTION_REPORT.md`). The independent review is recorded in [`../stage_6/STAGE6_REMEDIATION_REVIEW_REPORT.md`](../stage_6/STAGE6_REMEDIATION_REVIEW_REPORT.md). This report was moved from `tmp/project_handover/` to `docs/` because `tmp/` is reserved for temporary files; long-lived Real AI roadmap records are kept under `docs/ai_copilot/real_ai_roadmap/<stage>/`. Statements in §4 describe the mid-flight snapshot.

## 1. Verdict

| Item | Status |
|---|---|
| Stage 1–4 (Credential, Runner, Real AI Basic, Tool Contracts/Gateway/Orchestrator) | Committed on `main`; consistent with reports. |
| Stage 5 Copilot Product Integration | **Verified**: `origin/main` = `64ca69a7f20903dfcfbff5ce8918054e2f8f08a0`; Stage 5 files in worktree are byte-identical to that commit. |
| Stage 6 Real AI E2E | **BLOCKED** (confirmed). Codex remediation is **in progress, not complete** — see §4. |
| Stage 7 / Stage 8 (Real AI roadmap) | Not started. **Naming collision** with an older, already-accepted "Stage 7/8" deployment track — see §5.2. |
| Production safety locks | Intact (see §6). |

## 2. Git state (verified)

| Check | Result |
|---|---|
| Branch | `main`, tracking `origin/main` |
| Local HEAD | `f6e0bf70910540f318ad20ec89337d48e209c5b7` (Stage 4 commit) |
| `origin/main` | `64ca69a7f20903dfcfbff5ce8918054e2f8f08a0` (Stage 5), local is **behind 1** (not fetched/merged locally; remote ref already present) |
| Staged | 0 files |
| Tracked modified | 27 (incl. 10 tracked `src/__pycache__/*.pyc`) |
| Untracked | 67 entries (directories counted once) |
| Stage 5 files vs `64ca69a` | `dashboard/copilot_view.py`, `tests/test_stage5_copilot_product_ui.py`, `tests/test_stage5_offline_tool_bridge.py` byte-identical. The two Stage 5 test files show as *untracked* only because local HEAD predates `64ca69a`. |
| `tmp/` | Git-ignored (`.gitignore:2 /tmp/`). **Correction (2026-12-01, from the repository cleanup inventory):** 44 files under `tmp/` (the Real AI Stage 1–3 reports, evidence and scripts) were force-added in earlier commits and are on `origin/main`. Everything else under `tmp/` is local-only. |

### Attribution of uncommitted changes (by content and mtime)

| Group | Files | Belongs to |
|---|---|---|
| Stage 6 offline work (after Stage 5 commit at 03:29) | `local_tool_contracts.py` (what-if tool, API schema strips min/max; local bounds retained), `local_tool_gateway.py` (what-if dispatch + provenance re-check), `local_tool_orchestrator.py` (behaviour-preserving extraction of `validate_tool_explanation`), new `local_whatif.py`, `stage6_live_budget.py`, `stage6_local_validation.py`, `tests/test_stage6_*`, `tests/test_local_tool_contracts.py`, journal Stage 6 entries | Stage 6 |
| Stage 6 remediation (after diagnosis 05:48) | `stage6_local_validation.py` (06:03), `tests/test_stage6_local_validation.py` (06:04), `tests/test_stage6_live_runner.py` (06:01), `docs/ai_copilot/real_ai_roadmap/stage_6/history/run_stage6_live_validation.py` (06:03) | **Codex, in progress** |
| Pre-existing P5 / Phase work (2026-11-23 → 11-25) | `quality_evaluation.py`, `tests/synthetic_only_suite.py`, `tests/test_p5_quality_evaluation.py`, `tests/test_synthetic_context_lifecycle.py`, `docs/ai_copilot/**`, `docs/phase_1/**`, P5 EV-05 journal/dev-notes entries | Not Stage 6 — preserve |
| Older deployment track docs (untracked) | `docs/deployment/STAGE_7_CLOUD_RELEASE_*`, `COMMUNITY_CLOUD_DEPLOYMENT.md`, etc. | Earlier deployment numbering — see §5.2 |
| Compiled caches | `src/__pycache__/*.pyc` (tracked) | Noise; see §7 |

## 3. Verified capabilities (source + tests, not reports alone)

- Fixed model `gpt-6-luna` enforced in `provider_base.py`, `decision_prep.py`, `evaluation_namespace.py`.
- `REAL_PROVIDER_DISPATCH_LOCKED = True` (`src/ai_copilot/provider.py:11`); `AI_REAL_PROVIDER_ENABLED` defaults `False` (`cloud_ai_service.py:131`).
- Stage 4 tool registry: `read_planning_section`, `inspect_synthetic_scenario`, plus Stage 6 `simulate_synthetic_what_if` (Planner-only, demand 1.0–1.2, capacity 0.8–1.0, plant P1, in-memory, result re-derived and byte-compared in Gateway).
- Stage 6 local request builder separates `forced_read` (`tool_choice={"type":"function","name":"read_planning_section"}`, Planner only) from `auto`; auto Planner routing context carries identity/provenance and `source_refs` only, no KPI sections.
- Distinct stop codes `MISSING_TOOL_CALL`, `UNEXPECTED_TOOL_NAME`, `INVALID_TOOL_ARGUMENTS`, `TOOL_RESULT_INVALID` exist in both the validation module and the runner.
- Second turn uses `tools=[]`, `tool_choice="none"`.

## 4. Stage 6 remediation — current status

**Codex remediation is not complete.** Its source/test files were last modified 2–9 minutes before this audit; no Codex remediation execution report exists yet. I did not edit any of these files.

Provisional, read-only snapshot (files hash-checked unchanged across the run):

```
.venv312/bin/python -B -m unittest tests.test_stage6_live_budget tests.test_stage6_live_runner \
  tests.test_stage6_local_validation tests.test_local_tool_contracts tests.test_local_tool_gateway \
  tests.test_stage5_offline_tool_bridge tests.test_ai_copilot_provider tests.test_decision_controls
→ Ran 52 tests in 192.9s — OK (52 PASS, 0 FAIL)
```

This is the same targeted set that previously ran 46 tests; +6 tests come from the remediation. **This is a mid-flight snapshot, not acceptance evidence.**

Remediation plan items vs. observed code:

| Diagnosis item | Observed |
|---|---|
| 1. Forced vs autonomous split | Implemented in `prepare_selection_request` / `verify_tool_request`; tested (distinct wire + Count fingerprints). |
| 2. Planner routing context | Implemented (auto Planner only). Buyer and forced paths still receive the full context — consistent with the plan. |
| 3. Distinct error codes | Implemented in module and runner; tested for no-call, wrong tool, bad args, invalid result. |
| 4. Mock tool execution loop | Forced and auto both complete the Mock two-turn loop in tests. |
| Live runner re-scoping | **Not yet done.** `run_stage6_live_validation.py` `CASES` is still the original three cases (planner_read / buyer_inventory / planner_whatif), does not pass `selection_mode`, and hardcodes `authorized_budget_usd: "0.25"`. |
| Budget ledger | `stage6_live_budget.py` still hardcodes 6 Count / 6 Generation / USD 0.25 from the **expired** authorization. |

Safety observation: the runner refuses to start if `STAGE6_LIVE_EXECUTION_METADATA.json` exists (`PRIOR_TRIAL_METADATA_EXISTS`), so it cannot accidentally re-run today. Minor: its comment says the credential is loaded "after static pricing checks", but `run()` loads it first.

## 5. Discrepancies and risks

1. **Runner/ledger still encode the previous authorization** (6/6, USD 0.25). A new live tranche must be parameterised to the new Owner authorization (proposed 4 Count / 4 Generation, new ceiling) and must not inherit the old remaining USD 0.24.
2. **Two different "Stage 7/8" tracks.** `docs/deployment/STAGE_7_*` and `STAGE_8_*` (2026-11-26/27) belong to an earlier deployment numbering: Stage 6 = OpenAI provider activation spec, Stage 7 = Cloud release preparation (**ACCEPTED** 2026-11-27 for 7.1–7.6), Stage 8 = Python 3.12 RC + GitHub publication, and those documents refer to a "Stage 9" for paid AI activation. The current Real AI roadmap (Stage 5 journal entry onward) redefines Stage 7 = Cloud Security & Release Prep and Stage 8 = Cloud Deployment & Acceptance, with Stage 8 final. This is a real risk of confusing reports, and also an **opportunity**: much of the old Stage 7/8 work (74-file Cloud allowlist, deterministic source builder/manifest, Python 3.12 venv, P5 lock in clean source) is probably reusable for new Stage 7.
3. **No written specification exists for Real AI Stage 7 or Stage 8** beyond one-line descriptions in `docs/ai_copilot/real_ai_roadmap/stage_5/STAGE5_IMPLEMENTATION_PLAN.md` and the journal. The handover says "review and execute the existing Stage 7 roadmap" — the only detailed Stage 7 roadmap in the repo is the *old* one.
4. **Local HEAD behind `origin/main` by one commit.** Harmless now (contents identical), but any future commit made from this checkout without first fast-forwarding would diverge from the published Stage 5 commit.
5. **Stage 4 accepted modules were modified for Stage 6** (`local_tool_contracts.py`, `local_tool_gateway.py`, `local_tool_orchestrator.py`). Changes are additive/refactor-only and covered by passing Stage 4/5 tests, but they will need explicit mention in Stage 6 acceptance.
6. **All stage evidence lives in git-ignored `tmp/`.** Only journal summaries are version-controlled; loss of this checkout loses the evidence.
7. Diagnosis is correctly framed: `tool_choice=auto` vs mandatory-tool acceptance is a confirmed design inconsistency; the model's reasoning is unknown (raw response not retained). I found nothing that contradicts it.

## 6. Owner constraints — verified intact

Fake Provider default; `gpt-6-luna` fixed; `AI_REAL_PROVIDER_ENABLED=False`; `REAL_PROVIDER_DISPATCH_LOCKED=True`; production `tools=[]` / `tool_choice=none` (Stage 6 work is isolated in `stage6_local_validation.py`, production builder not touched). No credential read or API call during this audit. No Git write.

## 7. Outstanding work

| # | Item | Owner of next step |
|---|---|---|
| 1 | Finish Stage 6 offline remediation incl. runner re-scope to forced + auto Planner cases and new-authorization budget parameters | Codex (in progress) |
| 2 | Independent review of the completed remediation diff + targeted tests | Claude, after Codex report |
| 3 | New Owner authorization for Planner live tranche (≤4 Count / ≤4 Generation, new USD ceiling) | Owner |
| 4 | Buyer live case; Planner what-if live case | Separate later authorization |
| 5 | Stage 6 acceptance decision | Owner |
| 6 | Write Real AI Stage 7 spec, explicitly reconciling with old deployment Stage 7/8 artefacts | Claude, after Stage 6 accepted |
| 7 | Stage 8 Cloud deployment & acceptance | After Stage 7 |

**Potential Future Refactor (not proposed for now):** untrack `src/__pycache__/*.pyc` (tracked compiled files create diff noise) — requires an Owner-approved Git change.

## 8. Recommended next Owner decisions

1. Let Codex finish; send me its execution report and I will independently review the diff and rerun the targeted 8-module set (≈3 min) plus anything the diff touches.
2. Decide whether the Stage 6 runner should take its limits (counts, USD ceiling) from explicit run-time authorization parameters instead of constants — I recommend yes, so a stale authorization can never be reused.
3. Confirm that the earlier accepted deployment Stage 7/8 artefacts are to be treated as **input** to the new Real AI Stage 7 (not as its completion).
4. Optionally, authorize a fast-forward of local `main` to `origin/main` (`git merge --ff-only`) before any future Stage 6 commit.
