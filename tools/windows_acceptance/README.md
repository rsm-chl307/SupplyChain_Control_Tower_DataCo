# Windows acceptance harnesses (historical, P5)

Owner-run Windows host scripts from the superseded P5 Windows runner work (WP3 / WP3.5-B / WP3.6, P5 fake end-to-end). They were kept in the ignored `tmp/` folder until repository cleanup Phase 4 (2026-12-02), which copied them here. The tests that check them statically now read them from this folder:

| File | Checked by |
|---|---|
| `P5_WINDOWS_HOST_FAKE_E2E_BOOTSTRAP.ps1`, `P5_WINDOWS_HOST_FAKE_WORKER_E2E.py` | `tests/test_windows_fake_bootstrap_compat.py` |
| `WP3_5_B_WINDOWS_SECURITY_ACCEPTANCE.ps1` | `tests/test_wp35b_windows_acceptance_script.py` |
| `WP3_6_WINDOWS_READ_ONLY_PREFLIGHT.ps1` | `tests/test_wp36_host_preflight_script.py` |
| `WP3_WINDOWS_NATIVE_FAKE_ACCEPTANCE.ps1`, `WP3_WINDOWS_NATIVE_FAKE_HOST.py`, `WP3_WINDOWS_NATIVE_FAKE_CONTAINER.py` | `tests/test_wp3_generation_deployment.py` |

The only content change is the scripts' references to their own location (`tmp/<file>` became `tools/windows_acceptance/<file>`). The runtime working folders they use (`tmp/windows_runner_exchange`, `tmp/wp3_generation_native_fake`) are unchanged: they are created at run time and match the runner's default exchange path.

These files are **not** part of the deployable runner package in `tools/windows_api_runner/`, whose contents must match `source-manifest.json`. Historical reports in `docs/archive/` still cite the old `tmp/` paths; those reports are left unchanged.
