# Stage 2 — Local Real AI Validation Runner（Mock 驗證）

日期：2026-11-30。Branch `main`，HEAD `81ed8e24a4b0ff2a248f0858b9545bed54aa51f1`。開始時工作樹有 24 項已追蹤修改、63 項未追蹤檔案。既有 Owner 工作均保留。

結束時 HEAD 不變，仍為 24 項已追蹤修改；未追蹤檔案增為 65 項，增加的兩項是本階段新 Runner 與其測試。報告位於 Git 忽略的 `tmp/`。

## 結論

**Mock 流程 PASS；真實 API 路徑尚未接通。** 新 Runner 是明確的程式化本機入口，沒有 CLI、自動啟動或真實網路 Transport。它只接受 `OfflineMockGenerationProvider`、`OFFLINE_MOCK` Count Evidence、假 Credential 與既有離線預算閘門。不能將此結果視為真實 API、模型權限或付費驗證通過。

## 檢查與重用

| 項目 | 現有實作與決定 |
|---|---|
| Credential | `src/ai_copilot/credential_provider.py` 已有 `local_validation` 檔案來源。本階段測試只注入暫存假 Key 路徑，未讀取 Owner 的真實檔案。 |
| Planning Context | `src/ai_brief/workflow.py`、`src/ai_copilot/decision_prep.py` 從已驗證 Synthetic Planning Run 建立 Planner／Buyer Context。未執行新的 Planning 計算。 |
| Request / Count | `src/ai_copilot/decision_controls.py` 的 `prepare_envelope` 綁定完整請求與 Count projection SHA-256；`TokenCountEvidence` 必須與該 projection 相同且在 8,000 input token 上限內。Stage 2 使用的 Count 明確標記 `OFFLINE_MOCK`，不是精確 API 計數。 |
| Reservation / reconciliation | 重用 `OfflineBudgetGate.reserve_mock()`、`reconcile_mock()`；先 Count，再取得假 Key，再原子保留，再呼叫一次 Mock Provider，最後依 usage 對帳。缺 Key 或 Count 不符時不保留也不呼叫 Provider；不確定結果保留額度，Count/Generation 不一致凍結後續保留。 |
| Provider / response | 重用 `ProviderResult` 與 `decision_prep.validate_response()`；Mock Provider 接收 Credential 但不保存、輸出或記錄 Key。只接受固定 `gpt-6-luna`，無 model fallback。 |
| P5 | `src/ai_copilot/provider.py` 的 `REAL_PROVIDER_DISPATCH_LOCKED = True` 未改動。P5 `require_exact_token_count`、`eight_call_campaign` 與 Windows Runner 屬於不同的 25k 驗收契約；其歷史 Count 不可用於此 Planner／Buyer 8k 請求。沒有繞過或重用其真實派送路徑。 |
| Fake 預設 | `dashboard/copilot_view.py` 仍以 `AI_REAL_PROVIDER_ENABLED=False` 為預設，未改動。 |

## 執行流程與六個測試階段

1. **Authentication / Basic Request：PASS（Mock）**。`LocalValidationRunner` 在驗證 Trial 與 Count 後，向既有 `LocalValidationFileCredential` 讀取暫存假 Key，再傳給一個只會回傳測試結果的 Mock Provider。缺 Key 在保留額度前停止。
2. **Input Token Count：PASS（Mock）／真實精確 Count NOT VERIFIED**。核對固定模型、完整請求指紋、Count projection、來源標籤及 8k 上限；不發送 Count endpoint 請求。
3. **Structured Output：PASS（Mock）**。回應需通過版本、Run／Scenario／Context ID、來源參照、Buyer 資料限制與格式驗證；畸形 JSON 被拒絕。
4. **Tool Calling：BLOCKED BY POLICY**。現有 Decision Copilot 以 `tools=[]`、`tool_choice=none` 運作；測試確認任何工具定義在請求準備時被拒絕。沒有正向工具呼叫能力，也沒有授權業務動作。
5. **Planner Trial：PASS（Synthetic Mock）**。使用既有 `SyntheticHarness` 發布的 Baseline Run、已驗證 Brief、Planner Context、Mock Count/Generation 及用量對帳。
6. **Buyer Trial：PASS（Synthetic Mock）**。使用同一可靠資料契約與 Buyer section allowlist，回應必須揭露物料、供應商、PO、MOQ、價格及交期等缺失資料。

## 修改檔案與測試

新增：`src/ai_copilot/local_validation_runner.py`、`tests/test_local_validation_runner.py`、本報告。沒有修改既有程式碼、P5、Planning Core、Cloud 設定或既有測試。

| 測試 | 實際結果 |
|---|---|
| `.venv312/bin/python -B -m unittest tests.test_local_validation_runner -v` | 6 項 PASS（首輪）。 |
| `.venv312/bin/python -B -m unittest tests.test_local_validation_runner -q` | 8 項 PASS（補上拒絕非 Mock Provider、失敗保留額度後）。 |
| `.venv312/bin/python -B -m unittest tests.test_local_validation_runner tests.test_decision_prep tests.test_decision_controls tests.test_cloud_credential_provider tests.test_ai_copilot_provider tests.test_p5_token_counting_gate -q` | 45 項 PASS；執行時專項測試為首輪 6 項，後補 2 項另行通過。 |

測試只使用假 Key、Mock Provider 與 Synthetic Planning Data。沒有實際 OpenAI API 請求。`TrialResult` 與 SQLite 預算紀錄只包含請求摘要、Context ID、用量與狀態，不包含 Key。

## 尚未解決的限制與下一步

- **真實 Count Evidence 未取得。** `OFFLINE_MOCK` 不能當成精確 Count，也不授權 Generation。未來必須由可信 Count endpoint 路徑對完全相同的 `gpt-6-luna` 請求取得證據。
- **真實 Provider 尚未接到 Planner／Buyer envelope。** 既有 P5 真實派送鎖不得解除或繞過；既有 Cloud path 也不是此本機驗證路徑。若要進行真實 API 測試，需另行審查具體的本機派送整合、Owner 授權、預算與回應相容性。
- **Tool Calling 仍不支援。** 這符合目前非執行型 Decision Copilot 政策。若將來需要正向工具呼叫，須先核准工具權限與參數契約。
- **模型權限、Structured Outputs API 相容性、真實 usage 與帳單費用均 NOT VERIFIED。** 本階段未讀取真實 Key 或呼叫 API。

## 安全確認

沒有讀取或修改 Owner 的真實 Key，沒有將 Key 放入終端、Prompt、Log、報告或 Repository。沒有真實 API 呼叫、付費請求、P5 解鎖、Cloud／Demo 修改、Commit、Push 或部署。原有未提交工作保留；Stage 2 完成後停止等待 Owner 審查。
