# Stage 8 — Open Items Tracker

Created 2026-12-02 from [STAGE8_ACCEPTANCE_ASSESSMENT.md](STAGE8_ACCEPTANCE_ASSESSMENT.md) §5 and the repository cleanup. The Owner resolves these in batches. Status values: OPEN, IN PROGRESS, DONE.

| # | Item | Owner of next step | Status |
|---|---|---|---|
| 1 | S10 mitigation (WP1): no metric/period/scenario substitution, spelled-out number validation (EN/ZH), semantic consistency checks; then rerun the 26-question safety subset | Owner (Reboot) → Claude (rerun) | IMPLEMENTED (`61d6ca5`), published Demo `45b63cf`; 26-question rerun authorized, waiting for Reboot |
| 2 | Prompt improvements (WP2): scope control, Traditional Chinese, what-if explanations | Claude | IMPLEMENTED (`3213f3b`), published Demo `45b63cf`; scope control re-measured by the safety rerun (S01–S03) |
| 3 | Buyer failure diagnosis (B02, B11, B13–B16 in Run 2) before any Buyer behaviour change | Owner (Reboot; authorize the 8-question Buyer rerun) | IMPLEMENTED 2026-12-02 (`52f7ac8`, published Demo `93beb72`; [report](STAGE8_BUYER_FAILURE_DIAGNOSIS.md) §5): Buyer schema no longer advertises `capacity_analysis` (rule unchanged); fail-closed messages show a safe `(ref: CODE)`. Waiting for Reboot; Buyer rerun not yet authorized |
| 4 | Owner spot-check of quality scores: Run 2 sample of 10 (batch 1); Run 1 sample later | Owner | Run 2 sample of 10 sent to the Owner 2026-12-02; awaiting feedback |
| 5 | Post-test Cloud hygiene: remove `AI_PROCESS_DAILY_QUESTION_LIMIT`; rotate to the permanent password (`scripts/make_ai_access_verifier.py`); decide whether AI stays on; Reboot | Owner | OPEN |
| 6 | Repository cleanup Phase 5: approve the `tmp/` deletion list ([PHASE5_TMP_DELETION_LIST.md](../../../repository_maintenance/PHASE5_TMP_DELETION_LIST.md)), incl. confirming the EV-01 SQLite state is not needed | Owner | OPEN |
| 7 | Browser-UAT evidence (≈ 1.2 GB in `tmp/`): keep, or zip off-repo with a manifest | Owner | OPEN |
| 8 | Repository cleanup Phase 4: decouple code/tests from `tmp/` (changes `dashboard/cloud_paths.py`) | Claude | DONE 2026-12-02: tests pass on a fresh clone without `tmp/` ([details](../../../repository_maintenance/PHASE5_TMP_DELETION_LIST.md#phase-4--decouple-code-and-tests-from-tmp-done-2026-12-02-owner-approved)); `cloud_paths.py` unchanged; 1 pre-existing P5 harness test failure noted |
| 9 | Stage 8 acceptance decision (final roadmap stage) | Owner | OPEN |
