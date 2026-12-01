# Stage 3.1-B — Buyer Real Input Token Count

## 結論

**PASS。** Buyer 的 Synthetic Planning Context 使用現有 Request Envelope 與 Stage 3.1 修正後的 API Structured Output Schema，向官方 Responses Input Token Count API 送出**一次**真實 Count 請求。API 回傳 HTTP 200、`input_tokens = 4321`。已建立獨立的 `REAL_API` Evidence，並驗證完整 Request 與 Count 投影指紋。

## 執行基準與方法

- Repository：`main`，HEAD `81ed8e24a4b0ff2a248f0858b9545bed54aa51f1`。原工作樹已有 24 項 tracked 修改與 67 項 untracked 項目；均保留。
- 固定 Model ID：`gpt-6-luna`；沒有模型替代或 fallback。
- 使用 `SyntheticHarness` 的 Baseline Synthetic Planning Brief、`build_context(role="BUYER")` 與現有 `prepare_envelope`。問題為既有 Buyer 試驗問題：哪些產品因庫存風險需要採購關注。
- `validated_count_wire` 從完整 Envelope 建立 Count 投影並在送出前驗證 SHA-256；投影包含 `model`、`instructions`、`input`、`text`、`tools`、`tool_choice`、`truncation`。
- Credential 由 `LocalValidationFileCredential` 在執行時取得；Key 未輸出、記錄或寫入 Repository。
- 唯一使用的真實 API 端點為 `POST /v1/responses/input_tokens`；[OpenAI 官方 Count API 參考](https://developers.openai.com/api/reference/resources/responses/subresources/input_tokens/methods/count)。沒有使用 Generation 端點。

## 實際結果

| 項目 | 結果 |
|---|---|
| Buyer Count Request | 一次，成功 |
| HTTP Status | **200** |
| Model ID | `gpt-6-luna` |
| Buyer Input Tokens | **4321** |
| Count Evidence Source | `REAL_API` |
| OpenAI Request ID | `req_7483e552dcc84a02b8ef91cc1c2abc69` |
| 完整 Request SHA-256 | `ebba9591674c98da1bf0c58ff84dea32a9b9f4c1acedac560eba5279b262e953` |
| Count Projection SHA-256 | `a72e152f1f0d4468e59fc9446bdf5e320ce7da1407ea0148f01b254cf3e7d53d` |
| Evidence 與原始指紋比對 | **PASS**；`verify_real_count_evidence` 驗證來源、Model、Context ID、兩個 SHA-256、HTTP 200 與有效正整數 Count |
| `OFFLINE_MOCK` 隔離 | **PASS**；送出前以 Mock Evidence 確認 Real Evidence 驗證會拒絕，相關單元測試亦通過 |
| Evidence 檔案 | `tmp/REAL_AI_STAGE3_1B_BUYER_EVIDENCE.json` |

## 測試與檔案

- 真實請求前執行：`.venv312/bin/python -B -m unittest tests.test_real_token_count tests.test_decision_controls tests.test_local_validation_runner tests.test_decision_prep -q`；**30 PASS，0 FAIL**。
- 本次新增 `tmp/run_real_ai_stage3_1b_buyer.py`、本報告與 Buyer Evidence JSON。沒有修改既有程式碼、測試或設定。
- 原有 Stage 3.1 Planner Count **未重新執行**；本次入口只有 Buyer 路徑。

## 安全與界限

- P5 `REAL_PROVIDER_DISPATCH_LOCKED = True` 未修改；Fake Provider 預設未修改。
- 沒有 Generation、真實 Buyer 問答、Usage Reservation／Reconciliation 或後續 paid validation。Count 成功不等於 Generation 已驗證。
- 沒有自動 Retry、Commit、Push、部署、Cloud 設定變更或 Credential File 變更。
- 原始工作樹的未提交修改及未追蹤檔案均保留。
