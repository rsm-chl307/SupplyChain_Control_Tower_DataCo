# Windows Runner Worker 啟動診斷修正

## 現況

已確認：原 Task Action 直接執行 `py.exe`，沒有保存 stdout/stderr；部署腳本只等待 Task `Running`，退出時未回報 `LastTaskResult` 或使用者 log 路徑。`worker.py` 設計為持續輪詢，政策缺失時會持續運作但不派送。這些缺口使前次啟動失敗沒有可用的具體訊息。

未確認：前次 Windows Task 立即退出的根因。此 Container 沒有 Windows PowerShell / Task Scheduler 存取能力；沒有執行部署或 Worker，也沒有將「未達 Running」歸因於 Python、Task Scheduler 或 Worker 程式。

## 修改

- `tools/windows_api_runner/worker_task.ps1`：新增 PowerShell 5.1 相容的薄啟動腳本，從 Runner root 啟動既有 Python Worker。以追加模式保存 stdout/stderr，並記錄 ISO 時間的 START、EXIT 與 Python exit code；啟動腳本本身失敗時只記錄例外類型，不記錄例外內容。
- `tools/windows_api_runner/bootstrap_worker.ps1`：Task Action 改為執行 `powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File worker_task.ps1`，維持原本受限使用者、工作目錄、Container 與 exchange 參數。
- `tools/windows_api_runner/deploy_runner.ps1`：驗證新 Task Action；若 Worker 未進入 Running 或短暫啟動後退出，回報 `Get-ScheduledTaskInfo.LastTaskResult` 及 log 路徑。原先 package 與 Task rollback 邏輯保留，log 位於 package 外，不因 rollback 刪除。
- 更新 `tools/windows_api_runner/README.md`、`source-manifest.json` 及 `tests/test_windows_runner_deployment.py`。`worker.py`、`start_worker.ps1`、`stop_worker.ps1`、`status_worker.ps1` 的行為未修改。

日誌位置：

| 類型 | Windows 路徑 |
|---|---|
| Worker stdout | `%LOCALAPPDATA%\SupplyChainCopilot\logs\worker.stdout.log` |
| Worker stderr | `%LOCALAPPDATA%\SupplyChainCopilot\logs\worker.stderr.log` |
| 啟動、退出與 exit code | `%LOCALAPPDATA%\SupplyChainCopilot\logs\worker.lifecycle.log` |
| 既有 Worker 應用程式 log | `%LOCALAPPDATA%\SupplyChainCopilot\logs\worker.log` |

若 PowerShell 本身未能開始執行，以上 log 可能不存在；此時 Task Scheduler 的 `LastTaskResult` 仍是第一項可用線索。Python 啟動後立即退出時，`worker.lifecycle.log` 應有 `EXIT code=...`，stderr 保留 Python 啟動錯誤。部署腳本於 rollback 前讀取 Task result；rollback 不清除 log。

## 最小驗證

`python -m pytest -q tests/test_windows_runner_deployment.py`：**5 passed**。涵蓋完整 manifest 與雜湊、啟動腳本日誌標記及 Task Action、部署失敗診斷標記、SQLite 備份與不相容 schema 拒絕。`git diff --check` 通過。因本環境沒有 `pwsh` / `powershell`，PowerShell 5.1 語法僅做靜態檢查；Windows 原生解析與執行尚未驗證。未重跑其他模組或完整回歸。

## 下一次 Windows 部署

待 Owner 審查後，在 Windows PowerShell 5.1 以原先單一命令取得並執行最新版部署腳本：

```powershell
$DeployScript = Join-Path $env:TEMP 'P5_WINDOWS_RUNNER_DEPLOY.ps1'
docker cp 'codex-sandbox-lab-005:/workspace/SupplyChain_Control_Tower_DataCo/tools/windows_api_runner/deploy_runner.ps1' $DeployScript
if ($LASTEXITCODE -ne 0) { throw 'Could not retrieve the deployment script.' }
powershell.exe -NoProfile -ExecutionPolicy Bypass -File $DeployScript
```

前置條件與先前部署相同：Docker Container 運行、Windows `py.exe` / Docker CLI 可用、現有 Runner root 存在、Auto-Run 缺失或明確 Disabled、SQLite schema 與 Task 身分符合安全檢查。這次未執行該命令，未啟動 Worker、未讀取 Credential Manager、未呼叫 API，也未修改任何 Windows SQLite、EV-01、Ledger 或 Request/Response。

## 後續 Code Review（條件式部署）

**Code Review：PASS；Windows 部署：尚未執行。** 逐段審查發現一項啟動診斷缺陷：Windows PowerShell 5.1 在 `$ErrorActionPreference='Stop'` 下可能將 Python 的原生 stderr 提升為終止錯誤，遮蔽原本的 exit code。已在 `worker_task.ps1` 的 Python 呼叫期間暫時使用 `Continue`，立即恢復原設定，並以 `$LASTEXITCODE` 記錄與傳遞退出碼。未修改 Python Worker。

Task Action 使用 `powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File`，指向部署根目錄中的 `worker_task.ps1`；參數、WorkingDirectory 和受限互動使用者在 Bootstrap 與部署檢查中一致。PowerShell 同步等待 Python Worker；Worker 的 `run_forever()` 會持續輪詢，包裝腳本不會先行結束。部署腳本會檢查 Running 並再採樣，若退出會回報 `LastTaskResult` 及三個 log 路徑，然後執行原有回復流程；log 位於被替換的 Runner package 外，不會被 rollback 刪除。

Auto-Run 缺失或 Disabled 時，Worker 在輪詢 Docker 與讀取憑證前返回；部署腳本拒絕 Enabled 或無法解析的政策。Task 參數與新增的 lifecycle log 只含路徑、時間、退出碼及安全的例外類型。Worker 在目前禁止 Auto-Run 的部署狀態不會取得 API Key。未對 Windows 主機的實際政策、憑證或歷史資料做任何操作。

重新產生 `source-manifest.json`，18 個部署檔案 SHA-256 全部與原始檔一致；Manifest SHA-256：`d347a9a35e74c0018ff289f658ee079ddec901fbf50d52b265eef48833c6d7f2`。最小測試再次執行：**5 passed**；`git diff --check` 通過。仍無法在目前環境執行 Windows PowerShell 5.1 原生解析、Task Scheduler 或 Docker CLI，因此上述 PASS 是程式碼審查結論，並非主機部署結果。前次啟動失敗的真正原因仍需下次 Host log 與 `LastTaskResult` 判定。

條件式部署已由 Owner 在本次任務授權；可使用上節單一 Windows PowerShell 命令。部署失敗後保留 log、回報 `LastTaskResult` 與 rollback 結果，不自動重試。部署成功後停止於 Worker 狀態與 Disabled 政策檢查，不執行 Native Fake E2E。

## Principal 驗證失敗：後續診斷與修正

前次 Windows 執行已證實 Task 可安裝並產生 lifecycle START，隨後部署腳本在 Principal 檢查時 Rollback。Bootstrap 註冊值為 `UserId=$env:USERDOMAIN\$env:USERNAME`、`LogonType=Interactive`、`RunLevel=Limited`。原 Deploy 檢查把 UserId 與該字串直接比較，並只接受 RunLevel 字串 `Limited`；Task Scheduler 讀回可能以 SID 和 XML 名稱 `LeastPrivilege` 表示相同設定。這個過窄比較已確認是程式缺陷；因前次沒有列印實際 Principal 值，當次 Windows 回傳形式仍無法確證。[Microsoft 的 `New-ScheduledTaskPrincipal` 文件](https://learn.microsoft.com/en-us/powershell/module/scheduledtasks/new-scheduledtaskprincipal?view=win10-ps)列出 `Interactive` 和 `Limited`，而 [Task Scheduler schema](https://learn.microsoft.com/en-us/windows/desktop/taskschd/task-scheduler-schema)使用 `InteractiveToken` 和 `LeastPrivilege`。

僅修改 `deploy_runner.ps1` 的 Principal 驗證：將讀回 UserId 解析為 SID，與目前 Windows 使用者 SID 比對；LogonType 僅接受 `Interactive`/`InteractiveToken`，RunLevel 僅接受 `Limited`/`LeastPrivilege`。無法解析 SID 或任何不符仍會拒絕並 Rollback。失敗訊息在 Rollback 前列出實際與預期的 UserId、SID、LogonType、RunLevel；不包含 Credential 或 API Key。Bootstrap 的受限互動設定與 `worker_task.ps1` 未改。

重新產生 source manifest；Manifest SHA-256：`409d72fc2e20f2ec04cce395257df24cde7375504cdc428526d1c11485693ca3`，部署腳本 SHA-256：`6e8d844e6c12469d4f16738b55d4da30ff90453039bb0264eb2d17d2d53af8dd`。最小測試：`python -m pytest -q tests/test_windows_runner_deployment.py`，**6 passed**；`git diff --check` 通過。此為離線靜態驗證；無 Windows PowerShell 5.1 執行環境。

下次部署前請確認 Auto-Run 仍缺失或 Disabled、現有 Windows Runner 與 SQLite 備份仍在；執行上節單一部署命令後，若 Principal 再次被拒絕，保留並回傳新增的 actual/expected 診斷。**本次未重新部署，未修改 Windows Task、SQLite、EV-01 或任何 API 狀態。**
