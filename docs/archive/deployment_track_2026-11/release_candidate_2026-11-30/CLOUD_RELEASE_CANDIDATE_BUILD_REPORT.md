# Cloud Release Candidate Build & Verification

Date: 2026-11-30 UTC. Scope: local release build and verification only. **Final result: READY WITH LIMITATIONS.** No Demo Repository update, Streamlit Cloud deployment, Git commit/push, real AI request, or Secret access occurred.

## Stage A — Source baseline

| Item | Result |
| --- | --- |
| Source branch / baseline | `main` / `81ed8e24a4b0ff2a248f0858b9545bed54aa51f1` |
| Local `origin/main` / live public `origin/main` | Both equal the baseline SHA; live SHA checked read-only with `git ls-remote` |
| Original worktree at start | 22 modified tracked entries, 59 untracked entries; all preserved |
| Formal source selection | Clean `git archive` of the committed baseline under `tmp/cloud_release_candidate_20261130_lPxXy5/source/` |
| Allowlist and builder | Committed, unchanged by the worktree; all 74 selected working-tree files byte-match HEAD |
| Stage 8 comparison | `git diff` from Stage 8 implementation commit `b9f1d89f7789b5ebe20caef3a6e2bfc1f0f807c0` to this HEAD shows zero allowlist path changes. Rebuilt manifest matches the historical Stage 8 SHA. |

The later HEAD includes work outside the Stage 8 candidate, including P5 and documentation history. None of those paths entered the 74-file package. No uncommitted source or test changes entered the release package. The existing private Demo Repository was separately verified in the prior task as an older 55-payload / 56-tracked-file version; it was not used as this source baseline or modified.

## Stages B–C — Package and integrity

The committed Stage 7 builder `scripts/build_streamlit_demo_source.py` assembled `tmp/cloud_release_candidate_20261130_lPxXy5/package/` from the clean archive and the pinned `docs/deployment/STREAMLIT_CLOUD_ALLOWLIST.txt`. The allowlist SHA-256 is `1f9e474213b3b2200795c8d00382e7676968b56d0239f47431c362d4a368853a`.

| Check | Result |
| --- | --- |
| Payload paths | 74 selected, 74 unique, 74 present; no missing or extra payload path |
| Total package files | 75: 74 payload files plus `CLOUD_RELEASE_MANIFEST.json` |
| Per-file SHA-256 | 74/74 match the generated manifest |
| Manifest SHA-256 | `32532c482792680d7df01bac24a36c8d10a76406dabb978a0c8f9797f7596252` |
| Historical Stage 8 difference | None: zero added, removed, or changed payload files; same manifest SHA |
| Essential files | `dashboard/scenario_planning_app.py`, root `requirements.txt`, `.streamlit/config.toml`, synthetic fixture, Planning/WP1/WP2 modules, locale and guide present |
| Package boundary | No symlink, unexpected path, tests, virtual environment, raw/processed DataCo dataset, P5 dispatch module, Windows Host tool, `.env`, `secrets.toml`, or Python cache |

The standalone manifest is `tmp/CLOUD_RELEASE_CANDIDATE_MANIFEST.json` (byte-identical to the package manifest). The complete 74-path hash inventory is `tmp/CLOUD_RELEASE_CANDIDATE_FILE_LIST.md`. The package manifest is deterministic and names each payload path/hash; the baseline SHA is recorded in this report because the approved manifest schema does not contain a Git field.

## Stage D — Clean Python 3.12 and functional verification

A new environment at `tmp/cloud_release_candidate_20261130_lPxXy5/test_venv/` was created independently of `.venv312`. It installed the **package's** `requirements.txt` without editing the original repository. Python reports **3.12.16**; `pip check` reports no broken requirements; Streamlit, Pandas, NumPy, Plotly, jsonschema and PyArrow import successfully. The first pip attempt failed because sandbox DNS could not reach PyPI; the approved retry completed. Direct runtime dependencies are pinned, while transitive dependencies are not locked.

| Test | Scope | Result |
| --- | --- | --- |
| Existing Stage 8 package probe, executed directly in this package with AI key and real-provider environment flags absent | AppTest Planning, locked/Fake Copilot, packaged synthetic JSON, risk/WP1 and WP2 controls, Baseline vs Combined Stress, 13 planning outputs | PASS; `STAGE8_PACKAGE_PROBE_PASS 13` |
| Direct package synthetic integration | Published Run, 34/34 rule checks, 24 allocation rows, 32 KPI rows, eight product risk rows, WP1 selected-week/shared-pool/peer evidence, 36 WP2 metric rows, four nonempty CSV exports | PASS |
| Streamlit server from this package | Local `127.0.0.1:18766/_stcore/health` | HTTP 200 `ok`; server stopped after check |
| Direct package locale AppTest | English → Traditional Chinese → English | PASS; zero AppTest exceptions |
| Existing Cloud/security tests from clean committed source in the new environment | Stage 7 boundary, Cloud access/credentials/service/question, Stage 6 provider | **40 passed, 0 failed, 0 skipped** |
| Existing Planning tests from clean committed source in the new environment | Runner, risk/WP1, scenario comparison/WP2, inventory transition | **71 passed, 0 failed, 0 skipped** |

The source tests run from the clean archive, not the original worktree. Their relevant packaged implementation files are byte-identical to this package. The direct package probes above independently exercise the actual release payload. Test groups are reported separately; the probes are assertions, not counted as unittest methods.

One initial locale probe incorrectly expected result tabs before a Run had been loaded; that assertion failed. A corrected locale-only check passed in both languages with zero exceptions. This was a test-check assumption, not an observed product exception. The first local socket bind and health request were blocked by sandbox policy; the approved loopback retry passed. Streamlit emitted existing bare-mode and `use_container_width` deprecation warnings; a Planning regression emitted an existing Pandas future dtype warning. No test failed in the final runs, and no source file was changed to silence warnings.

**POST-DEPLOYMENT TEST:** actual Streamlit Community Cloud installation/startup, deployed commit, public access, browser rendering, Chinese glyphs, live UI interaction, CSV download, and Cloud logs remain untested here. The historical Executive Dashboard needs excluded reference data and may show its documented unavailable-data message in this synthetic package.

## Stage E — Synthetic-only safety

**PASS for the release package's default/no-Secret execution path.** The package does not include the local P5 `provider.py`, Approval, Ledger, campaign, Windows Runner or Host code. The committed P5 Provider lock remains `REAL_PROVIDER_DISPATCH_LOCKED = True`; the original worktree P5 paths were not modified. A targeted package scan found zero credential-like values and no Secret files; only scan counts were inspected, not credentials.

The package retains a Cloud real-provider implementation as an explicitly configured optional path. `AI_REAL_PROVIDER_ENABLED` defaults to `False` in the backend and UI selection; the default path uses Fake Provider. The package started and ran Planning with no AI key. Its optional Windows Credential Manager import is inside the explicitly selected `runtime == "windows"` branch; it is not needed for Cloud startup. Cloud/security tests passed without a real request. **Actual Streamlit App settings and Secrets are outside this local verification**: before any release, the Owner must verify the target App keeps `AI_REAL_PROVIDER_ENABLED` false and does not add an unnecessary API key. The local package result does not certify account-level Cloud settings.

## Stage F — Owner review decision

| Gate | Decision |
| --- | --- |
| Traceable baseline, committed allowlist, package, file hashes and reproducibility | PASS |
| Python 3.12, dependency consistency, local Streamlit runtime | PASS |
| Core Planning, risk/WP1, trade-off/WP2, CSV and bilingual AppTest | PASS within stated local scope |
| Default synthetic-only/no-key safety and unchanged P5 lock | PASS for package; Cloud settings need Owner verification |
| Original worktree preservation | PASS: original tracked changes remain 22 and original untracked entries remain 59; new RC output is under ignored `tmp/` |

**READY WITH LIMITATIONS.** The release candidate is built and locally verified for Owner review. This is not publication authorization. No blocker remains for this local build; Cloud configuration, deployment and browser acceptance are later gates. The private Demo Repository still contains an older version and requires a separately authorized update before it can serve this candidate.

### Files inspected

`AGENTS.md`; Stage 7 remediation/specification, Stage 8 submission/readiness/test reports; builder and allowlist; package entrypoint, requirements/config, Planning/WP1/WP2 and Cloud safety modules; focused existing tests; current Git status and remote SHA. Previous Deployment Target Verification evidence was reconciled with the current 74-file build.

### Files changed / created / outputs generated

No existing source, test, configuration, P5, Demo Repository or Cloud App file was modified. Created only the new `tmp/cloud_release_candidate_20261130_lPxXy5/` source archive, 74-file package and test environment/outputs, plus the three requested `tmp/CLOUD_RELEASE_CANDIDATE_*` files. Tests created outputs only in the isolated RC directory or their own clean-source temporary locations. No Git commit, push, reset, clean, deployment, real API request or Secret access occurred.

### Known issues

Cloud App settings, deployed version and browser behavior remain unverified; transitive package versions are not repository-locked; existing Streamlit/Pandas warnings remain; the historical reference-data Dashboard is outside this synthetic package. None changed the local validation result.
