# Owner Verifier Configuration Assessment

## 結論

**目前 Container 的 Owner Verifier 未設定。** 唯讀檢查只輸出兩個必要變數的布林狀態：

- `COPILOT_OWNER_SALT_HEX`: MISSING
- `COPILOT_OWNER_SCRYPT_HEX`: MISSING

沒有讀取或輸出變數內容、密碼、API Key 或 Credential Manager。Repository 內沒有找到 Owner Verifier 的 `.env` 初始化檔或自動載入設定。既有 WP4.7 環境報告也記錄當時這兩個變數均未設定。

因此，若現在繼續 `--reconcile-failed`，CLI 會先顯示證據、要求 UUID 確認及隱藏式密碼輸入，之後 `OwnerVerifier.from_environment()` 仍會因缺少設定而拒絕結案。這是預期的 fail-closed 行為。

## 實作與驗證方式

`src/ai_copilot/approval.py:30-49` 的 `OwnerVerifier.from_environment()` 只讀取上述兩個環境變數，並驗證 salt 為 16 bytes、digest 為 64 bytes。缺少或格式無效會拋出 `ApprovalBlocked`。程式沒有預設密碼，也沒有首次啟動時自動建立 Owner 身分的流程。

`OwnerVerifier.derive()`（`approval.py:52-59`）接受至少 16 個字元的密碼；若未傳 salt，會產生隨機 salt，並以 scrypt (`n=2^14, r=8, p=1`) 產生 verifier digest。密碼本身不會由 `derive()` 保存。`authenticate()`（`approval.py:61-72`）會重新計算 scrypt digest，並以 constant-time compare 驗證。

Reconciliation CLI 在 `src/ai_copilot/local_token_count_e2e.py:121-142` 使用 `getpass` 隱藏輸入密碼，再呼叫 `reconcile_confirmed_failure()`。Reconciliation 不使用 Demo 密碼、不讀取 API Key，也不呼叫 Windows Runner。

## 設定來源與首次初始化

本次檢查到的執行期來源只有環境變數。程式不會自行讀 `.env` 或其他設定檔。Repository 文件指定 Owner verifier 應由 Owner 私下配置在本機環境；沒有發現提供初始化設定的產品 CLI。

若要初始化，Owner 需自行選擇新的長密碼（至少 16 字元），使用 `OwnerVerifier.derive()` 取得隨機 salt 與 scrypt digest，並把這兩個十六進位 verifier 值安全地載入執行 P5 CLI 的 Container process 環境。應使用 Owner 控制、Repository 外部且權限受限的秘密配置；不要把密碼放入 shell command arguments、Repository、Docker image、日誌或一般共享檔案。密碼只在 `--reconcile-failed` 的隱藏提示中輸入。

目前沒有正式的設定檔 loader，因此單純建立 `.env` 不會生效；必須由啟動 P5 CLI 的同一執行環境明確匯入兩個變數。設定程序應避免把密碼或 verifier 值回顯到終端或日誌。這次沒有執行初始化或修改任何設定。

## 對其他 P5 Owner Authorization 的影響

這兩個變數不是只供 UNKNOWN reconciliation 使用：

- `src/ai_copilot/eight_call_campaign.py:193-196` 載入 `OwnerVerifier.from_environment()`，並要求它與 campaign ApprovalStore 中持久化的 verifier 相同。
- `eight_call_campaign.py:218-223` 的 Campaign provisioning 也使用相同環境 verifier 和 Owner 密碼驗證。
- Campaign 的後續 Owner 授權、撤銷及 reconciliation 操作會對 ApprovalStore 中保存的 verifier 驗證密碼。
- `src/ai_copilot/execution_gate.py:13-18` 會比較設定的 verifier 與已 provisioned Ledger verifier。

所以初始化這組環境變數會建立共用的本機 Owner 身分設定，但**不會自行建立、消耗或授予任何 Case Approval、Ledger reservation、Dispatch 權限或 Paid Generation 授權**。若日後更換 salt/digest，既有 ApprovalStore/Ledger 的 verifier 可能與環境設定不一致，campaign 或 execution gate 會拒絕操作；更新前須先檢視既有 store 與遷移流程，不應直接覆寫設定。

## 唯讀檢查範圍與安全結果

- 檢查 `OwnerVerifier` 實作、呼叫點、P5 reconciliation CLI、設計文件與 WP4.7 環境報告。
- 只檢查當前 process 中兩個變數是否為非空，結果均為 MISSING；未顯示其值。
- 沒有讀取 API Key、Credential Manager 或密碼。
- 沒有修改環境、設定、資料庫或檔案。
- 沒有執行 Reconciliation、Prepare、Runner 或 API。

**回答：目前 Container 沒有設定 Owner Verifier。** 若 Owner 尚未建立，需先安全初始化 `OwnerVerifier` 並將 salt/digest 配置到執行 P5 CLI 的環境；之後才可用該密碼進行明確授權的 reconciliation。舊 EV-01 的結案仍需 Owner 另外授權。
