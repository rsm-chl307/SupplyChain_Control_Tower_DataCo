# Real AI Credential Minimal Integration — 2026-11-30

## Scope and repository baseline

Branch `main`; HEAD `81ed8e24a4b0ff2a248f0858b9545bed54aa51f1`. Before this work the tree had 22 modified tracked files and 63 untracked files; all were preserved. The actual owner key path was **not opened or inspected**. Testing used only a temporary fake key file created outside the repository.

Final Git status: 24 modified tracked files (the original 22 plus the two files changed here), 63 untracked files, same HEAD. `git diff --check` passed for the two changed files. No commit or push.

## Existing components inspected

| Component | Evidence | Reuse decision |
|---|---|---|
| Credential selector | `src/ai_copilot/credential_provider.py` | Extend the existing explicit runtime selector with `local_validation`; retain Streamlit Secrets and Windows behavior. |
| Local P5 Provider | `src/ai_copilot/provider.py` | `execute_authorized` already accepts an explicit `api_key`; `REAL_PROVIDER_DISPATCH_LOCKED = True` blocks unmocked real dispatch. No change made. A future authorized caller can pass the local credential through this existing seam, subject to all P5 gates. |
| Provider contract | `src/ai_copilot/provider_base.py` | Fake Provider remains available and default in the UI. Fixed model family is already `gpt-6-luna`; no fallback added. |
| Count evidence | `src/ai_copilot/input_token_count_payload.py`, `token_count_evidence.py` | Existing P5 Count evidence is hash-bound to an exact request. Historical counts cannot be reused for a new payload. No Count request made. |
| Reservation / reconciliation | `src/ai_copilot/eight_call_campaign.py`, `tools/windows_api_runner/trial_budget.py` | Existing P5 ledger has reservation, observation and Owner reconciliation. This task did not change those controls. Planner/Buyer `decision_controls.py` remains offline-mock-only and does not grant dispatch. |
| Cloud usage | `src/ai_copilot/cloud_ai_service.py`, `cloud_question.py` | Separate Cloud path; unchanged and not activated. |

## Minimal implementation

Modified `src/ai_copilot/credential_provider.py` and `tests/test_cloud_credential_provider.py` only. `credential_provider("local_validation")` now returns `LocalValidationFileCredential`, which reads `~/.config/pc-validation/openai_api_key` **only** when `get_api_key()` is called. Tests may inject a temporary `Path`; the default path is never read during this task. The loader requires an owner-owned regular file with no group/other permissions, bounds file size, rejects a final-path symlink and invalid/non-ASCII key text, and strips only trailing line breaks. Missing or unsafe files raise sanitized `CredentialUnavailable` messages without path, key or OS exception detail. The credential is returned to the explicit caller and is not cached, logged, written to a prompt or stored in the repository.

The existing selector does not fall back between local, Windows and Streamlit sources. No Provider dispatch, Streamlit setting, P5 lock, model configuration or Planning logic was modified. The fixed Planner/Buyer model remains `gpt-6-luna`.

## Tests and results

| Check | Result |
|---|---|
| `.venv312/bin/python -B -m unittest tests.test_cloud_credential_provider -v` | **PASS:** 8 tests. Includes fake key read, missing file, invalid/insecure file, symlink, explicit selector and no-fallback behavior. |
| `.venv312/bin/python -B -m unittest tests.test_cloud_credential_provider -q` after default-path assertion | **PASS:** 8 tests. The assertion does not read the actual path. |
| `.venv312/bin/python -B -m unittest tests.test_cloud_credential_provider tests.test_cloud_question tests.test_cloud_ai_service tests.test_stage6_cloud_provider tests.test_ai_copilot_provider tests.test_p5_token_counting_gate -q` | **PASS:** 49 tests, 0 failures. Mock failure categories and Streamlit deprecation/context warnings were expected. No real API access. |

## Limits and next stage

Credential loading is ready for an authorized local test harness. It does **not** establish exact Count evidence for a new Planner/Buyer request, authorize paid generation, unlock P5 or bypass Owner approval, budget, reservation and reconciliation. This task intentionally stops before any real API request. A later validation step must use the established count/generation gates for the exact current request and retain sanitized handling of returned usage and billing uncertainty.

## Explicit non-actions

No actual Key read, created, modified, printed, copied or committed. No real OpenAI API call, paid request, Cloud/Demo deployment, Git commit/push, P5 unlock, Streamlit Secrets change, Planning Core change or architecture refactor.
