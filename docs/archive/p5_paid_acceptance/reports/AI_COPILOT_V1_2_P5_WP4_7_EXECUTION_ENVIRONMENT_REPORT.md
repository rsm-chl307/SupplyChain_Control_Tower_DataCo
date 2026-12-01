# P5 WP4.7 — EV-01 Execution Environment Report

## 結論

**BLOCKED — 尚不具備進入 EV-01 的環境條件。** 未呼叫 API、未執行 Token Count 或 Generation，也未建立 Run、Dispatch Intent 或消耗 Owner Approval。

## 環境檢查

| 項目 | 狀態 | 結果 |
|---|---|---|
| OpenAI Key 檔案 | BLOCKED | `/root/.config/openai/ev05.env` 存在，權限為 `0600` 且由 root 持有。檔案內容格式未能安全驗證為可載入的 `OPENAI_API_KEY` 設定；沒有載入或使用該值。檢查期間，診斷輸出意外暴露了檔案中的秘密值。該 Key 應由 Owner 立即撤銷並輪替；本次不再讀取或使用它。 |
| Key Loader | NOT VERIFIED | `/root/.config/openai/load_ev05_key.sh` 存在，權限為 `0600`、root 持有，`bash -n` 語法檢查通過。為避免再次接觸已暴露的秘密，沒有執行或 source Loader，因此不能確認它能成功載入 Key。 |
| Campaign Ledger | BLOCKED | `COPILOT_LEDGER_PATH` 未設定。Repo 只找到 Dashboard 的通用 Ledger 環境變數接線，沒有可確認的正式 P5 Campaign Ledger 路徑；本次未找到已配置的正式 Ledger 檔案。沒有建立或修改 Ledger，也未呼叫初始化或預約流程。 |
| Owner Verifier | BLOCKED | `COPILOT_OWNER_SALT_HEX` 與 `COPILOT_OWNER_SCRYPT_HEX` 均未設定。`OwnerVerifier.from_environment()` 會在缺少設定時 fail closed。沒有產生假身分或憑證。 |
| Production Archive | BLOCKED | Repo 沒有正式 Archive 路徑環境變數；Archive 建構需要明確路徑並驗證既有檔案身分、權限及 schema。沒有推測路徑、建立 Archive 或執行 Legacy Schema Extension。WP4.6.3 提供了唯讀 schema 狀態檢查及明確擴充方法，但正式目標尚未指定。 |
| Live Transport | LOCKED | `REAL_PROVIDER_DISPATCH_LOCKED = True`。`execute_authorized()` 對沒有明確 Fake Transport 的路徑拒絕執行；Real Provider 仍受鎖保護。本次未修改鎖或測試連線。 |
| EV-01 Preflight Dry Run | BLOCKED | 因 Key 需輪替且未安全驗證、Ledger 路徑與 Owner Verifier 缺失、Production Archive 路徑未指定，以及 Real Provider Lock 仍啟用，無法進入受控 EV-01 流程。依安全界線，沒有建立 Fresh Run 或呼叫會檢查/消耗正式授權的執行流程。 |

## 實作與檔案變更

- 本次沒有修改環境設定、憑證、Ledger、Archive、程式碼或既有文件。
- 新增本報告：`docs/ai_copilot/AI_COPILOT_V1_2_P5_WP4_7_EXECUTION_ENVIRONMENT_REPORT.md`。
- 本次沒有設定任何環境變數。
- 檢查前後保留了既有 staged、unstaged 與 untracked 工作；只新增上述報告。

## Owner 尚需提供／處理

1. 撤銷並輪替已暴露的 OpenAI Key，再以安全且符合 Loader 預期的格式更新外部秘密檔；不得將 Key 放入 Repository 或報告。
2. 透過既有正式程序配置 P5 Campaign Ledger 的明確路徑，並確認目標 Ledger 已存在且身分有效。
3. 透過既有正式程序配置 Owner Verifier 憑證；不得以測試憑證代替。
4. 指定既有 Production Archive 的確切路徑，並確認是否需要由 Owner 單獨核准 WP4.6.3 Legacy Event Schema Extension。不可自動建立或遷移正式 Archive。
5. 在任何 EV-01 Token Count 或 Generation 之前，另行處理 Real Provider Lock 與執行授權。WP4.7 不授權解除鎖定或呼叫 API。

## 安全確認

沒有呼叫 Input Token Count、Responses Generation 或其他網路服務；沒有 Real Provider Dispatch、Owner Approval 消耗、正式 Ledger／Archive 寫入、USER_DATA 使用、Commit、Push 或 Deploy。未輸出或複製 Key 到 Repository；但檢查期間的診斷輸出曾意外暴露該值，因此必須先撤銷及輪替，不能將目前 Key 視為安全可用。
