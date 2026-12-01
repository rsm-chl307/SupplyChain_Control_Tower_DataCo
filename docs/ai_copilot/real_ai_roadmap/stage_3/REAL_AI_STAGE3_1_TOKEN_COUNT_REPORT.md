# Stage 3.1 — Real OpenAI Input Token Count

## 結論

**BLOCKED。** Planner 的第一次真實 Input Token Count 請求收到 HTTP 400，因此依本階段停止條件中止。Buyer 請求未送出；兩個角色均未取得真實 Token Count，亦未建立成功的 `REAL_API` Count Evidence。沒有以 `OFFLINE_MOCK` 數值代替。

## 基準與執行範圍

- 原始 Repository：`main`，HEAD `81ed8e24a4b0ff2a248f0858b9545bed54aa51f1`。
- 固定 Model ID：`gpt-6-luna`；沒有模型替代或 fallback。
- 使用既有 Synthetic Planning Data、Planner／Buyer Context 與 Request Envelope 構造請求。Count 投影由同一 Envelope 產生，送出前驗證完整 Envelope 與投影的指紋。
- 使用既有 `LocalValidationFileCredential` 於執行時載入暫時 Credential；Key 未寫入程式碼、輸出、Log、Evidence 或本報告。
- 唯一真實 API 端點：`POST /v1/responses/input_tokens`。未使用 Responses Generation 端點。

## 實際結果

| 項目 | Planner | Buyer |
|---|---|---|
| 真實 API Request | 已送出一次 | 未送出 |
| API 狀態 | HTTP 400，`COUNT_HTTP_ERROR` | NOT ATTEMPTED |
| Request ID | `req_38de0e913c4c49de9a47061850b3de89` | 無 |
| Real Input Token Count | NOT AVAILABLE | NOT AVAILABLE |
| Count Evidence Source | `REAL_API` Evidence 未建立 | `REAL_API` Evidence 未建立 |
| 送出前 Envelope／Count 投影指紋 | PASS | 本次未送出 |
| 回傳 Evidence 與原始 Request Fingerprint 比對 | NOT VERIFIED，無成功回傳 | NOT VERIFIED |

HTTP 400 的具體原因**尚未確認**。安全處理刻意沒有保留或輸出 API 錯誤正文，因此不能把任何靜態推測當作已確認原因。現有嚴格回應 Schema 含 `minLength`、`maxLength`、`uniqueItems`、`maxItems`，其中部分約束可能與 Structured Outputs 的受支援子集不相容；請求欄位或 Model ID／帳戶相容性亦可能造成拒絕。這些都只是待查假設，不能據此改變固定模型或宣稱已取得 Count。官方參考：[Input Token Count API](https://developers.openai.com/api/reference/resources/responses/subresources/input_tokens/methods/count)、[Token Counting Guide](https://developers.openai.com/api/docs/guides/token-counting)、[Structured Outputs Guide](https://developers.openai.com/api/docs/guides/structured-outputs)。

## 程式與測試

- `src/ai_copilot/decision_controls.py`：加入共用 Count wire 驗證，綁定完整 Envelope 與 Count 投影指紋；既有離線驗證仍只接受 `OFFLINE_MOCK`。
- `src/ai_copilot/real_token_count.py`：加入獨立 `REAL_API` Evidence 類型與驗證、單次 Count HTTPS 傳輸、固定端點、有限回應大小及不含 Key／回應正文的錯誤處理。沒有重試或 Generation 路徑。
- `tests/test_real_token_count.py`：以假 Key 與 Mock Transport 測試成功、指紋竄改、Evidence 類型隔離、HTTP 錯誤、逾時及不合法回應。
- `tmp/run_real_ai_stage3_1_count.py`：本階段獨立執行入口；Planner 失敗即停止，未執行 Buyer。
- 真實呼叫之前執行：`.venv312/bin/python -B -m unittest tests.test_real_token_count tests.test_decision_controls tests.test_local_validation_runner tests.test_decision_prep -q`；**29 tests PASS，0 FAIL**。
- `OFFLINE_MOCK` Evidence 無法通過 `verify_real_count_evidence`，且沒有建立任何成功的 Real Count Evidence JSON。

## 停止點與後續判斷

本階段已停止於 Planner HTTP 400。下一次真實呼叫應先在另外授權的診斷步驟中，安全地取得 API 回覆的非敏感 `code`／`param`（不保存 Prompt、Key 或完整錯誤正文），確定拒絕原因，再決定是否需要修正 Count Request。此次不得以 Mock Count 繼續至 Generation。

## 安全與工作樹

- P5 `REAL_PROVIDER_DISPATCH_LOCKED = True` 未修改；Fake Provider 預設未修改。
- 沒有 Generation、真實 Planner／Buyer 問答、Commit、Push、部署或 Cloud 設定變更。
- 沒有輸出或記錄 API Key；沒有修改 Credential File。
- 原有工作樹修改及未追蹤檔案均保留；沒有執行清理、重設或覆蓋。
