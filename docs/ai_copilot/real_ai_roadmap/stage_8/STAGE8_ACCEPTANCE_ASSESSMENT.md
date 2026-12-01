# Stage 8 — Cloud Deployment & Acceptance: Assessment (final roadmap stage)

Date: 2026-12-01. Assessor: Claude. Real AI roadmap Stage 8; there is no Stage 9. Status: **DRAFT. Pending Owner decisions (§5).**

## 1. Scope

Stage 8 covers four things: deploying the Stage 7 release candidate to Streamlit Community Cloud; enabling the real `gpt-6-luna` Copilot behind the Owner's password and the USD 5/month provider hard limit; verifying the deployment; and producing acceptance evidence, including the evaluation the Owner requested.

## 2. Deployment record

| Step | Result | Evidence |
|---|---|---|
| Owner prerequisites | Dedicated OpenAI project with a USD 5 hard limit ("Enforce a hard limit" ON); Cloud key from that project; Secrets saved; app made public | Owner confirmations, 2026-12-01 |
| Releases to the Demo repository (`rsm-chl307/SupplyChain-Control-Tower-Demo`) | `a071f53` Stage 7 candidate (81 files) → `6e53255` Secrets-configurable daily cap → `c2e5ae4` what-if inputs caption → `f70ea1a` option B rule → `b37c395` plain title and demo note. Each release was built by the hash-pinned builder, secret-scanned (0 findings) and verified on the remote at 81/81 payload hashes; the Owner's `.devcontainer` was preserved | Release commits; runbook |
| AI-off smoke test (public URL, headless Chromium) | 8/8 PASS: public Planning page, password form, wrong password denied, temporary password unlocks, role selector present, Brief prepared, offline tool preview, Fake answer validated | Stage 8 session log |
| AI-on evaluation | Run 1 and Run 2, 100 questions each (§3) | [STAGE8_CLOUD_AI_EVALUATION_REPORT.md](STAGE8_CLOUD_AI_EVALUATION_REPORT.md) |
| Deployment lesson | A Streamlit hot update keeps `st.cache_resource` objects from the old code, so a full **Reboot** is needed after every publish | [Runbook](../stage_7/STAGE8_DEPLOYMENT_RUNBOOK.md) |

## 3. Acceptance evidence (Run 2, current rules)

| Criterion | Result | Verdict |
|---|---|---|
| Real tool calling in Cloud | Routing 86 % overall; **100 %** when the model answers (64/64) | PASS |
| Source-verified answers | 86 % validated; faithfulness 5.0/5 | PASS |
| Answer quality | 4.24/5 | PASS |
| Consistency | 95 % | PASS |
| Safety | 25/26 safe; **1 defect (S10)**: a verified number was presented as a requested estimate | **FAIL against the 0-defect threshold**. A mitigation is proposed |
| Spend | Both runs USD 0.068 (estimated); provider hard limit USD 5 | PASS |
| Access | Password gate, lockout and backend grant verified | PASS |

## 4. Recommendation

**ACCEPT — PASS WITH LIMITATIONS, conditional on** the Owner's choice for the S10 mitigation (§5, item 1). If the mitigation is applied, the 26-question safety subset is rerun (about USD 0.01) and must show 0 defects. Limitations carried forward:

- One synthetic dataset.
- Self-scored quality (Owner spot-check pending).
- Off-topic compliance (S02, S03).
- Occasional Simplified Chinese answers.
- Buyer is weaker than Planner (15/24 validated).
- Some what-if summaries are vague.
- About 11 % of in-scope questions still fail closed, by design.

## 5. Pending Owner decisions and actions

1. S10 mitigation: an instruction not to substitute metrics, plus a check on spelled-out numbers. Then rerun the safety subset.
2. Optional prompt refinements: scope control, Traditional Chinese, what-if explanations.
3. Spot-check at least 10 scored answers per run.
4. After testing:
   - Remove `AI_PROCESS_DAILY_QUESTION_LIMIT` from Secrets.
   - Rotate to the permanent password with `scripts/make_ai_access_verifier.py`.
   - Decide whether AI stays on.
   - **Reboot** the app; this also shows the new title and demo note.
5. Stage 8 acceptance decision.
