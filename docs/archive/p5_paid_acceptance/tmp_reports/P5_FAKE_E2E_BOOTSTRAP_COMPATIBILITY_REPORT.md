# P5 Phase B — Fake E2E Bootstrap Compatibility

## 修改與原因

- `tmp/P5_WINDOWS_HOST_FAKE_E2E_BOOTSTRAP.ps1`：移除不存在的 `tools/__init__.py` 依賴；以目前 18 個 Runner manifest 檔案核對已安裝版本。缺檔或 SHA-256 不符立即停止，不補裝或覆寫 Runner。
- 同一腳本將 Auto-Run policy 缺失視為有效的 deny-by-default 狀態；存在時仍要求 `enabled=false`。前後均不建立或修改政策檔。
- Task 檢查改用現行 `powershell.exe` + `worker_task.ps1` Action；維持使用者 SID、受限 RunLevel 與互動 LogonType 驗證。Task 必須已 Running；腳本不安裝、啟動、停止或重啟正式 Worker。
- `Invoke-DockerChecked` 改用明確的字串陣列參數，避免舊版 Windows PowerShell 的剩餘參數綁定歧義。
- `tests/test_windows_fake_bootstrap_compat.py`：加入本次相容性與隔離邊界的最小靜態測試。

## 修正前後

| 項目 | 修正前 | 修正後 |
|---|---|---|
| `tools/__init__.py` | 強制要求，來源不存在 | 不要求 |
| Policy 缺失 | 視為錯誤 | 保留缺失即拒絕正式派送 |
| Task Action | 預期舊 `py.exe` | 預期現行 PowerShell wrapper |
| Runner 檔案 | 可能補裝缺檔 | 僅核對，不寫入安裝目錄 |
| 正式 Worker | 停止再啟動 | 只讀取 Running 狀態 |

## Fake / Real 隔離證據

Fake Harness `tmp/P5_WINDOWS_HOST_FAKE_WORKER_E2E.py` 建立 `ApiRunner(FakeCredentials, FakeTransport, ExecutionStateStore(tempdir))`，並以注入的記憶體 `LocalAutoRunPolicy` 執行 Fake case。它沒有建立 `WindowsCredentialManager` 或 `UrllibTransport`；正式 Worker 的 Auto-Run policy 仍缺失。Harness 以 `DockerCliExchange` 複製測試 Request/Response，且驗證同一 UUID、身分、digest、單次 Fake transport、重複執行及 UNKNOWN 不重派。

Container P5 CLI 使用 `P5_WINDOWS_RUNNER_EXCHANGE_PATH` 指向 `native_fake_acceptance_<GUID>` 隔離子目錄，其 workflow SQLite 位於該 exchange 內；Host Fake Runner 使用 `tempfile.TemporaryDirectory()` 建立測試 SQLite，Host exchange 使用 `fake_acceptance_<GUID>`。不使用 EV-01 原始路徑、UUID 或正式 Runner SQLite。正式 Worker 仍只監看預設 exchange，政策缺失時不會派送。

## 測試

`python -m pytest -q tests/test_windows_fake_bootstrap_compat.py`：**1 passed**。測試檢查：18 個 Runner 檔案與 manifest 一致、舊 initializer 假設已移除、缺失政策被接受、Task 不被啟停、Runner 目錄不會補寫、隔離目錄與 Fake 依賴存在。`git diff --check` 通過。Fake Harness 僅做 Python 語法編譯檢查，未執行 E2E。本環境沒有 Windows PowerShell 5.1，Host 原生語法與執行仍待驗證。

## 尚存限制與下一步

此次只做程式碼修正及離線檢查；未執行 Windows Fake E2E、部署、API、Credential Manager、Task 控制、Auto-Run、EV-01 或正式 SQLite 操作。腳本仍需在 Windows Host 的下一階段授權下原生驗證。下一步最小流程是：從 Container 將這份 Fake Bootstrap 複製到 Host 暫存路徑，執行一次；它先核對 Task/Runner/policy，再啟動獨立 Fake Harness 與 Container 的隔離 P5 workflow，核對 `Evidence gate: PASS`、一次 Fake transport、同一 UUID 和雙向 `docker cp`。若任何核對失敗即停止，不改動正式 Worker 或政策。

**狀態：READY FOR OWNER REVIEW OF NATIVE FAKE E2E。** 不代表 Fake E2E 已通過。
