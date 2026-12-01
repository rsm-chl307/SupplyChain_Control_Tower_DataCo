# WP4.6.3 — Legacy Archive Compatibility

## Result

**PASS.** Legacy archives with the expected P5 archive version and record-schema digest are detected without changing their data. The event schema is added only through an explicit, idempotent extension call. Old `GENERATION`/`EVALUATION` history remains readable, and a migrated archive supports the WP4.6.2 Fake Dispatch Lifecycle.

## Minimal Compatibility Change

Changed `src/ai_copilot/evaluation_archive.py`:

- Added `dispatch_event_schema_state(path)` to identify `LEGACY_MISSING`, `PRESENT`, or `PARTIAL` event schema state after validating the existing archive identity, version, and schema digest.
- Added the explicit `extend_legacy_event_schema(path)` operation. It uses a SQLite write transaction and `CREATE ... IF NOT EXISTS` for the event table, indexes, and append-only triggers. It returns `EXTENDED` or `ALREADY_PRESENT`.
- Reused one additive schema helper for new archive provisioning and legacy extension.
- Left `archive_meta`, `archive_entries`, their record format, and the legacy `history()` reader unchanged. No entry is updated, deleted, or rewritten.
- Did not make `__init__` migrate archives implicitly. Archives with an incompatible partial event table fail closed; the extension does not attempt destructive repair.

The extension validates the existing archive contract before writing. No production archive was opened or migrated.

## Required Focused Tests

`tests/test_p5_wp4_6_3_legacy_archive_compat.py` uses temporary archives and synthetic test fixtures.

| Required check | Result |
|---|---|
| Legacy archive identified by missing event table | PASS |
| Event schema safely added | PASS |
| Existing GENERATION and EVALUATION contents/digests preserved | PASS |
| Extended archive reads old history after restart | PASS |
| Extended legacy archive accepts Fake Dispatch Lifecycle | PASS |
| Repeated extension is idempotent and preserves history | PASS |

Final isolated run: **6/6 PASS**. `py_compile` for the changed archive module and new test module passed. During the first run, the helper queried the lifecycle fixture’s unused fresh archive instead of the migrated archive; the accessor was corrected to use the migrated archive path and the complete six-test module then passed.

The Fake Dispatch test used a temporary paid-policy Ledger, synthetic approval verifier, pinned synthetic Brief, and exact-type Fake Transport. No production approval, Ledger, or Archive was used. Existing WP4.6.2 lifecycle evidence (6/6) and legacy archive tests (6/6) were also available and remained passing; the latter were exercised in the initial focused run.

## Files Changed

- `src/ai_copilot/evaluation_archive.py`
- `tests/test_p5_wp4_6_3_legacy_archive_compat.py`
- This report.

No provider, Ledger, archive-entry, response-schema, or provider-contract changes were needed.

## Boundaries and Remaining Limitations

- Extension is explicit and local. No production DB/archive migration was performed.
- An archive with a different archive version or record-schema digest is rejected; a partial/incompatible event table is not repaired automatically.
- The migration is additive but still writes to the archive path passed by its caller. Production use requires its own authorization and operational review.
- No API, Token Count, Responses Generation, or Real Provider Dispatch occurred. `REAL_PROVIDER_DISPATCH_LOCKED` remains enabled.

No USER_DATA was used. No formal Owner Approval or persistent production data was consumed or modified. No commit, push, or deployment occurred.
