# Stage 3.1-Diagnostic — Planner Input Token Count HTTP 400

## 結論

**Planner Count：PASS。** 修正送往 OpenAI 的嚴格 Structured Outputs Schema 表示後，唯一一次獲准的真實 Planner Count 回傳 HTTP 200、`input_tokens = 4791`，並建立與完整 Request 及 Count 投影指紋相符的獨立 `REAL_API` Evidence。Buyer Count、Generation 均未執行。

原 HTTP 400 的**已確認問題範圍**是原 Request 的嚴格 Schema 包含未列於官方受支援子集的 `uniqueItems` 與 `const` 表示；修正兩者後，相同流程的 Planner Count 成功。原 400 的錯誤正文當時未保存，故**無法再區分到底是哪一個關鍵字單獨觸發拒絕**，亦不應聲稱取得原錯誤的 `error.param`。原 Request ID：`req_38de0e913c4c49de9a47061850b3de89`。

## 規格與本地檢查

- 官方 [Responses Input Token Count API](https://developers.openai.com/api/reference/resources/responses/subresources/input_tokens/methods/count) 接受 `model`、`instructions`、`input`、`text`、`tools`、`tool_choice`、`truncation`；目前 Count 投影正好包含這七個欄位，沒有把 Generation 專屬 `store`、`stream`、`background`、`max_output_tokens` 送至 Count 端點。
- Planner Envelope 固定 `model = gpt-6-luna`，`input` 為包含 Synthetic Planning Context 的字串，`text.format` 為嚴格 JSON Schema，`tools = []`、`tool_choice = none`、`truncation = disabled`。Count 投影由完整 Envelope 直接計算，兩者 SHA-256 於送出前驗證。
- [官方 Structured Outputs 指南](https://developers.openai.com/api/docs/guides/structured-outputs) 指出 `strict: true` 僅支援 JSON Schema 子集，遇不支援 Schema 會報錯。原 Schema 的 `uniqueItems`、`const` 未列於指南的受支援集合；其他 `minLength`、`maxLength`、`pattern`、`maxItems` 屬指南提到的限制，文件特別說明 fine-tuned models 另有限制。本次未因猜測而移除那些本地驗證約束。
- [官方 GPT-6 Luna 模型頁](https://developers.openai.com/api/docs/models/gpt-6-luna) 載明固定 API ID。成功的 Count 回覆證明本次 Key 與該模型在 Count 端點可用；**不證明 Generation 權限或相容性**。

## 修正與安全診斷

| 檔案 | 變更 |
|---|---|
| `src/ai_copilot/decision_controls.py` | 保留完整本地 `RESPONSE_SCHEMA` 驗證；僅在 API Request Envelope 的 Schema 複本移除 `uniqueItems`，將固定版本的 `const` 改為單值 `enum`。完整 Envelope 與 Count 投影因此重新產生並綁定新指紋。 |
| `src/ai_copilot/real_token_count.py` | HTTP 失敗只解析並允許輸出 Status、經格式限制的 Request ID、`error.type`、`error.code`、`error.param`。解析失敗時欄位為 unavailable；不輸出完整回應正文、Provider 訊息或 Request Payload。仍為單次、固定端點、無重試。 |
| `tests/test_real_token_count.py` | 新增 API Schema 關鍵字及錯誤白名單／敏感字串不外洩的 Mock 測試。 |
| `tmp/run_real_ai_stage3_1_diagnostic.py` | 本次獨立 Planner-only 執行入口；成功才以獨立檔案保存 Evidence。 |

## 驗證結果

| 項目 | 結果 |
|---|---|
| 離線 Unit Tests | **30 PASS，0 FAIL**；命令：`.venv312/bin/python -B -m unittest tests.test_real_token_count tests.test_decision_controls tests.test_local_validation_runner tests.test_decision_prep -q` |
| 沙盒內連線 | 網路失敗；無 HTTP Status／Request ID，不計為真實 Count 回覆，沒有自動重試 |
| 經授權的沙盒外 Planner Count | **HTTP 200，4791 input tokens**；Request ID `req_6ff28662f2a44f70820e8f6cdc205657` |
| Model ID | `gpt-6-luna` |
| Evidence Source | `REAL_API` |
| 完整 Request SHA-256 | `422d8e3dadb410b03fdf53c186743abe36074de550dd6fde18db44e69e9a7422` |
| Count 投影 SHA-256 | `10bffe35b146377134e276252f47cf56318a14d1b01def959ea4374bed5468c8` |
| Evidence 與原 Request Fingerprint | **PASS**；`verify_real_count_evidence` 驗證完整 SHA、投影 SHA、Context ID、固定 Model、HTTP 200 與正整數 Count |
| `OFFLINE_MOCK` 隔離 | **PASS**；Mock Evidence 不可通過 Real Evidence 驗證，Real Evidence 也不可用於離線 Mock accounting |
| Evidence 檔案 | `tmp/REAL_AI_STAGE3_1_DIAGNOSTIC_PLANNER_EVIDENCE.json` |
| Buyer Count／Generation | **NOT ATTEMPTED** |

## 剩餘界限與停止點

- 本次證明真實 Planner Count 可行，但未做 Buyer Count、Generation、Token Usage Reservation／Reconciliation 或真實問答驗收。
- 原始 HTTP 400 的精確 `error.type`、`error.code`、`error.param` 未被記錄，故精確到單一 Schema 關鍵字的因果歸屬為 **NOT VERIFIED**。
- P5 `REAL_PROVIDER_DISPATCH_LOCKED = True`、Fake Provider 預設、固定 Model ID 均未改動。未修改 Planning Core、Credential File、Cloud 或 Demo Repository；沒有 Commit、Push、部署或真實 Generation。原工作樹修改及未追蹤檔案均保留。
