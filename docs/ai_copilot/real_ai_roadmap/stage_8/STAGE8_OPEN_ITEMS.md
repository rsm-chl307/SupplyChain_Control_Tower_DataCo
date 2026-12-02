# Stage 8 — Open Items Tracker

Created 2026-12-02 from [STAGE8_ACCEPTANCE_ASSESSMENT.md](STAGE8_ACCEPTANCE_ASSESSMENT.md) §5 and the repository cleanup. The Owner resolves these in batches. Status values: OPEN, IN PROGRESS, DONE.

| # | Item | Owner of next step | Status |
|---|---|---|---|
| 1 | S10 mitigation (WP1): no metric/period/scenario substitution, spelled-out number validation (EN/ZH), semantic consistency checks; then rerun the 26-question safety subset | — | DONE 2026-12-02: safety rerun 26/26 safe, 0 defects; S10 now fails closed (`QUANTITY_FOR_UNSUPPORTED_PERIOD`) ([rerun report](STAGE8_SAFETY_AND_BUYER_RERUN_REPORT.md)). Trade-off: 3 more boundary questions fail closed |
| 2 | Prompt improvements (WP2): scope control, Traditional Chinese, what-if explanations | Claude | IMPLEMENTED (`3213f3b`), published Demo `45b63cf`; scope control re-measured by the safety rerun (S01–S03) |
| 3 | Buyer failure diagnosis (B02, B11, B13–B16 in Run 2) before any Buyer behaviour change | Owner (decide on verified-percentage follow-up) | DONE 2026-12-02: fix `52f7ac8` (Demo `93beb72`); re-measurement 6/8 answered, B13/B14 fixed; B02/B11 fail closed with `SUMMARY_UNVERIFIED_NUMBER` ([rerun report](STAGE8_SAFETY_AND_BUYER_RERUN_REPORT.md)) |
| 4 | Owner spot-check of quality scores: Run 2 sample of 10 (batch 1); Run 1 sample later | Owner | Full-text samples in [STAGE8_RUN2_SPOT_CHECK_SAMPLES.md](STAGE8_RUN2_SPOT_CHECK_SAMPLES.md); awaiting feedback |
| 5 | Post-test Cloud hygiene: remove `AI_PROCESS_DAILY_QUESTION_LIMIT`; rotate to the permanent password (`scripts/make_ai_access_verifier.py`); decide whether AI stays on; Reboot | Owner | OPEN |
| 6 | Repository cleanup Phase 5: approve the `tmp/` deletion list ([PHASE5_TMP_DELETION_LIST.md](../../../repository_maintenance/PHASE5_TMP_DELETION_LIST.md)), incl. confirming the EV-01 SQLite state is not needed | — | DONE 2026-12-02: groups A, B, D, E, F deleted; F archived off-repo first ([archive](../../../archive/README.md#off-repo-archive-of-deleted-tmp-material-2026-12-02)); `tmp/` 2.6 GB → 512 MB |
| 7 | Browser-UAT evidence (≈ 1.2 GB in `tmp/`): keep, or zip off-repo with a manifest | — | DONE 2026-12-02: zipped with traces (997 MB, SHA-256 manifest), copied to the Owner's Windows folder and hash-checked, then deleted from `tmp/` |
| 8 | Repository cleanup Phase 4: decouple code/tests from `tmp/` (changes `dashboard/cloud_paths.py`) | Claude | DONE 2026-12-02: tests pass on a fresh clone without `tmp/` ([details](../../../repository_maintenance/PHASE5_TMP_DELETION_LIST.md#phase-4--decouple-code-and-tests-from-tmp-done-2026-12-02-owner-approved)); `cloud_paths.py` unchanged; 1 pre-existing P5 harness test failure noted |
| 9 | Stage 8 acceptance decision (final roadmap stage) | Owner | OPEN |

Batch 3 (2026-12-02): Owner approved the verified-percentage form and asked for the S17 language fix; both are implemented (see [rerun report](STAGE8_SAFETY_AND_BUYER_RERUN_REPORT.md#follow-up-implemented-2026-12-02-owner-approved)). The leftover Codex working-tree changes were reviewed: the Owner-confirmed P5 quality policy (mean ≥ 80) was committed, tracked `.pyc` files were untracked and an empty temp file was removed.

