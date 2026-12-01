# P5 Windows Native Fake Provider E2E 唯讀 Readiness

## 結論

**目前不宜直接執行舊版 Fake E2E Bootstrap。** Windows Task 顯示 Running、`LastTaskResult=0x41301`，且 lifecycle 有 START、無 EXIT，這支持 PowerShell wrapper 仍在執行的判斷；然而沒有 Host 端 Python 行程或輪詢證據，不能確認 Python Worker 健康。Auto-Run 缺失且 Disabled 時，正式 Worker 原本就不會輪詢 Docker，stdout/stderr 空白符合此設計，並非成功輪詢的證明。

本次僅讀 Repository 程式與使用者提供的 Windows 狀態，未讀 Windows 主機、SQLite、Request/Response 或憑證；未執行 Worker、Fake E2E、部署或任何 API。

## A. Windows Runner 是否部署成功？

**部分可確認。** Task 已安裝並 Running，wrapper 的 START 代表至少執行到 `worker_task.ps1` 的啟動紀錄（該檔第 11–14 行）。但本次無法讀取 Windows 安裝檔並與 Container manifest 比對，不能確認所有 Runner 檔案都已同步。Container 端 `source-manifest.json` 的 18 個檔案與 `deploy_runner.ps1` 的 SHA-256 均在本次唯讀計算中一致；這不是 Windows 安裝的雜湊驗證。

## B. Python Worker 是否能確認正常持續運作？

**不能確認。** `worker_task.ps1` 第 19–29 行同步等待 `py.exe -3 -m tools.windows_api_runner.worker`，Python 結束後才記錄 EXIT 及退出碼。未見 EXIT 支持包裝腳本尚未正常結束，但無法排除啟動或檔案 I/O 卡住。Task Scheduler Running/`0x41301` 是 Task 當下狀態，不是 Python 子程序或 `poll_once()` 成功的證據。`worker.py` 第 252–263 行確有持續輪詢設計；第 113–126 行在政策缺失或 Disabled 時先返回，不會存取 Docker 或憑證，因此空的 stdout/stderr 也是預期結果。處理請求的 `RunnerError` 與例外會寫入 `worker.log`（第 115–141 行）；主程序未處理的例外則可能令 Python 退出並由 wrapper 的 stderr/EXIT 捕捉。Task 由 Task Scheduler 啟動，依設計不依賴開啟部署命令的 PowerShell 視窗；本次沒有在 Host 關閉視窗後驗證該行為。

## C. Fake Provider E2E 是否已具備執行條件？

**程式元件具備，現有操作入口仍有阻礙。** Container 的 `local_token_count_e2e.py` 第 55–99、160–225 行可用 SyntheticHarness 建立可信 Run/Brief/ProviderRequest、Prepare 唯一 UUID、等待 Response、Collect 並通過 Evidence Gate。`tmp/P5_WINDOWS_HOST_FAKE_WORKER_E2E.py` 第 60–87 行使用既有 FakeCredentials/FakeTransport、隔離的暫存 SQLite 與注入的記憶體 Fake policy；第 89–159 行以實際 `DockerCliExchange` 複製、驗證並回傳套件。這條 Fake 路徑不建立 WindowsCredentialManager 或 UrllibTransport，也不需啟用正式 Auto-Run。

但舊 `tmp/P5_WINDOWS_HOST_FAKE_E2E_BOOTSTRAP.ps1` 第 84 行要求不存在的 `tools/__init__.py`，第 174、219 行又要求政策檔必須存在，與目前「政策檔不存在」的安全狀態衝突；第 165–169 行還預期舊版 `py.exe` Task Action。因此**不能直接執行該 Bootstrap**。正式 `deploy_runner.ps1` 已採新 manifest 與 PowerShell Task Action，但它只部署與啟動 Worker，不執行 Fake E2E。先前 `tmp/P5_WINDOWS_HOST_FAKE_E2E_ACCEPTANCE_REPORT.md` 描述的是舊腳本與未執行計畫，不能作為本次 Native PASS 證據。

## D. 尚存阻礙與安全邊界

1. 需要 Host 端唯讀確認 Task 的 PowerShell 行程確實有 `py.exe`/Python 子程序，並檢查 `worker.log`、Task Action/Principal 及 Windows 安裝檔雜湊。沒有這些證據，Worker 健康為 **NOT VERIFIED**。
2. 需要一個與目前 manifest、新 Task Action 及政策檔缺失狀態相容的 Fake 專用操作入口；舊 Bootstrap 不可直接使用。本次唯讀授權不允許修正它。
3. Fake E2E 必須使用全新、隔離的 Container/Host exchange 與測試 SQLite。Container CLI 預設將 workflow SQLite 放在 exchange 內（`p5_token_count_orchestrator.py` 第 165–180 行）；不可使用預設 EV-01 exchange，否則既有 UNKNOWN gate 與歷史檔案可能受影響。
4. 正式 Worker 政策缺失時拒絕派送，且本次不能啟用 Auto-Run。Fake harness 的臨時記憶體 policy 僅綁定 FakeTransport/FakeCredentials；其實際 Host 執行及 Docker 雙向交換尚未驗證。

## E. 下一步最小流程（未執行）

1. 由 Windows Owner 唯讀核對 Task Action、Principal、Python 子程序、`worker.log` 與部署檔案雜湊；不要啟停 Task 或讀取 Credential Manager。
2. 另行授權後，對舊 Fake E2E Bootstrap 做最小相容修正或提供等價的 Fake 專用入口，保留政策缺失即拒絕正式派送的規則。
3. 使用 GUID 命名的隔離 exchange/SQLite，啟動 Fake harness 與 Container P5 CLI，驗證同一 UUID、Request/Response digest、FakeTransport 僅一次、Collect/Evidence Gate PASS、UNKNOWN/重複保護，並再次確認正式政策缺失且 EV-01 未變。

**Readiness：NOT READY for direct Native Fake E2E execution.** 沒有任何真實 OpenAI API 呼叫、Credential Manager 存取、Auto-Run 啟用、EV-01 狀態修改、正式 SQLite 修改或 Git 清理。
