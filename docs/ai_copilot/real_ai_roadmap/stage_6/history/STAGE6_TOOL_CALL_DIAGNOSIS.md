# Stage 6 — Real Tool Calling 失敗診斷與最小修正計畫

日期：2026-12-01。範圍：唯讀診斷與後續修正規劃；本次未讀取 Credential、未發送 API 請求、未重試、未修改應用程式或測試。

## 1. 證據與結論

| 類別 | 查核結果 |
|---|---|
| 已確認：實際執行 | `docs/ai_copilot/real_ai_roadmap/stage_6/history/STAGE6_LIVE_EXECUTION_METADATA.json` 與 `STAGE6_LIVE_VALIDATION_REPORT.md` 記錄第一個 Planner 案例：Count HTTP 200、4,811 input tokens；Generation HTTP 200、`completed`、`gpt-6-luna`，326 output tokens；停於 `UNEXPECTED_OR_MISSING_TOOL_CALL`。Buyer、what-if、Gateway 執行與第二回合均未發生。未重試。 |
| 已確認：請求設定 | `src/ai_copilot/stage6_local_validation.py::prepare_selection_request` 使用 Responses function tools、`strict=True`、`tool_choice="auto"`、`parallel_tool_calls=False`。OpenAI 官方文件明確指出 `auto` 可產生訊息而不呼叫工具；`required` 要求呼叫工具，指定 function 可強制單一函式。參考 [Function calling](https://developers.openai.com/api/docs/guides/function-calling) 與 [Responses create](https://developers.openai.com/api/reference/resources/responses/methods/create)。 |
| 已確認：案例驗收矛盾 | `docs/ai_copilot/real_ai_roadmap/stage_6/history/run_stage6_live_validation.py::run` 對第一回合強制要求 `read_planning_section`。以 `auto` 送出卻把「無工具呼叫」判為失敗，是可確認的測試設計落差；這不代表模型不支援 Tool Calling。 |
| 已確認：提示與資料 | `SELECTION_INSTRUCTIONS` 寫「Select at most one … when its result is needed」及「If no tool applies, reply briefly without numbers」。`build_context` 傳入包含 `service_analysis` 的完整 Synthetic Planning Brief；問題詢問服務風險，目標事實已在輸入上下文。 |
| 已確認：解析與診斷 | `parse_selection` 可解析 Responses `function_call` 並做本地契約驗證；也允許無呼叫的 assistant 訊息。Runner 的同一停止碼同時涵蓋「無呼叫」與「呼叫非預期工具」，未保留安全的 output item type/選定工具名稱摘要。 |
| 已確認：結構相容範圍 | HTTP 200 表示本次 API 接受請求格式與工具定義；**不能**證明模型實際產生了符合 strict schema 的函式呼叫。Stage 3.4–3.5 的 Dummy Function 實測證明不同提示下模型曾輸出函式呼叫，不能代替 Stage 6 完整工具鏈驗證。 |
| 未能確認 | 原始模型回覆未留存。持久化紀錄僅證明「未通過預期工具 gate」；先前執行報告記載「無 function call」，但無原始 output item 可獨立複核，也無法知道模型為何選擇該輸出。不可重建或推測其原文。 |

**根因評估：**可確證的是案例要求必須取工具結果，卻以允許不呼叫工具的 `auto` 模式請求。完整 Context 已包含詢問的資料，使模型可能判斷無需工具，這是**合理假說而非已證明的模型動機**。目前沒有證據顯示 schema 不相容或 parser 遺失有效呼叫；也不能排除模型選了另一個已核准工具，因 Runner 把兩種情況合併為同一錯誤碼。

## 2. 相關實作與安全邊界

- `src/ai_copilot/stage6_local_validation.py`：`prepare_selection_request`、`verify_tool_request`、`parse_selection`、`prepare_explanation_request`、`parse_explanation`。`verify_tool_request` 目前固定只接受 selection `auto`；後續若做強制案例，需僅擴充隔離的 local validation 模式與指紋驗證。
- `src/ai_copilot/local_tool_contracts.py`：`read_planning_section`、`inspect_synthetic_scenario`、`simulate_synthetic_what_if` 的 Responses 格式工具定義；API-facing schema 有 `strict=True`、所有屬性 required、`additionalProperties=false`；本地 `validate_local_tool_call` 保留角色、列舉與數值界限檢查。工具描述目前較簡短，未明確要求權威 KPI 先由工具取得。
- `src/ai_copilot/local_tool_gateway.py::LocalPlanningToolGateway.execute` 與 `src/ai_copilot/local_tool_orchestrator.py`：先驗證再執行，只讀 Brief 或有界、記憶體內 synthetic what-if；本次 live 停在執行前。Planning Engine 仍為計算權威。
- `docs/ai_copilot/real_ai_roadmap/stage_6/history/run_stage6_live_validation.py`：每個 model turn 先 Count、核對完整 request/count projection fingerprints、限額與預留，再 Generation；第一回合驗收 gate 之後才可執行 Gateway 與第二回合。本次未觸發後段。
- `tests/test_stage6_local_validation.py` 與 `tests/test_stage6_live_runner.py`：覆蓋既有 auto 函式呼叫及無呼叫解析；Fake Transport 的成功流程直接給函式呼叫，未模擬此 live 停止情況，也未分辨選錯工具。

## 3. 建議的最小修正（**尚未實作**）

1. **拆開驗收目標。**在隔離的 Stage 6 local validation builder 新增明確 selection 模式。強制案例使用 `tool_choice={"type":"function","name":"read_planning_section"}`（或只開放一支工具並用 `required`）；自主案例維持 `auto`。兩者的 request 與 Count 指紋各自建立，不共用舊 Evidence。生產流程仍是 `tools=[]` / `tool_choice=none`。
2. **讓自主案例真的需要工具。**只給 model 已驗證的角色、run/scenario/context 身分與必要來源提示，暫不把目標 `service_analysis` KPI 值直接放入 selection prompt；完整 Brief 仍保留在已核准 Gateway，並由其驗證與回傳。指示模型：權威 Planning 數值必須由工具結果取得；資料不足時不得編造。此為 local validation 輸入裁切，不變更 Planning Context 的權威資料與業務計算。若裁切破壞既有契約或來源核驗，停止該調整並報告。
3. **區分安全錯誤碼。**Runner 分別標記 `MISSING_TOOL_CALL`、`UNEXPECTED_TOOL_NAME`、`INVALID_TOOL_ARGUMENTS`、`TOOL_RESULT_INVALID`；只儲存 item 類型、已註冊函式名稱、驗證狀態、ID/雜湊與 token usage，不儲存原始 prompt、工具參數值、模型輸出或 Credential。拒絕混合訊息、多呼叫、未知工具與越權角色。
4. **保留既有執行鏈。**強制及自主案例都經 `parse_selection` → 本地契約檢查 → `LocalPlanningToolGateway.execute` → `function_call_output` 回填 → `parse_explanation` 與來源事實核驗。若第一回合未通過，零工具執行、零第二回合 API。工具描述可在離線測試證明仍有歧義時再小幅改善；不先改 schema 或放寬驗證。

## 4. 分開驗收的案例矩陣

| 驗收項目 | 離線檢查 | 未來 live PASS 條件 |
|---|---|---|
| A. 強制 Tool Calling | builder 只宣告 Planner 可用工具；forced/required 設定、完整 request 與 Count projection 指紋一致；Mock 回傳有效/無效呼叫 | `gpt-6-luna` 回傳 `read_planning_section`、`service_analysis` 有效參數；角色與 schema 驗證通過。只證明強制路徑。 |
| B. 自主 Tool Selection | `auto`、精簡且可追溯的 routing Context；模擬無呼叫、錯工具、未知工具、越權工具；分別停止 | 無強制設定仍自行選正確工具；若不選工具，明確標記自主選擇未通過，不能用 A 的結果替代。 |
| C. 本地工具執行 | 用 Mock 模型輸出測 Gateway 執行、有效來源、錯誤/逾時/空結果、角色拒絕 | 驗證模型參數後才執行核准本地工具，取得實際 Synthetic Brief 數值；無生產或業務寫入。 |
| D. 工具結果回填 | `call_id` 配對、Responses `function_call_output` 形狀、第二回合 `tools=[]`/`none`、新 Count 指紋 | 第二回合新 Count 與 Generation 成功，回填與第一回合呼叫及工具結果精確關聯。 |
| E. 回答解釋 | Mock 結構與 `validate_tool_explanation` 的來源事實一致/捏造數值拒絕 | 最終文字與實際工具事實一致、引用可追溯，不憑模型自行計算或捏造 KPI。 |
| F. 有界 synthetic what-if | 多組有效與越界參數、角色權限、結果與 Planning Engine 一致、記憶體內執行無持久化 | 後續獨立 Planner live 案例選取 `simulate_synthetic_what_if`，驗證模擬結果及來源；本次最小診斷 tranche 不涵蓋。 |

可新增的離線測試：forced 設定驗證與不可供 Buyer 使用的工具、完整指紋變更、auto 無呼叫/選錯工具分流、strict schema 與本地數值界限、invalid/refusal/incomplete response、第一回合停止時不呼叫 Gateway/第二回合、有效工具結果回填、捏造 KPI 拒絕。不得刪除或弱化既有測試。**本次未改程式碼，故未新增或執行測試**；歷史報告中的 15 項前置及 46 項後續測試結果不算本次新驗證。

## 5. 未來 live 請求與預算要求

需另行取得 Owner **新的** Credential/API 使用授權；上次剩餘 5 Count + 5 Generation 不作為重試或新測試授權。建議先做最小診斷 tranche：強制 Planner 兩回合 + 自主 Planner 兩回合，最多 **4 次新 Count、4 次 Generation**，每次 Generation 前以當次完整 request 重新 Count，8,000 input / 2,500 output 硬上限，`gpt-6-luna`、Standard tier、無 fallback、無自動重試。任何 Count、schema、Gateway、usage、預算或安全 gate 失敗即停止，不移用剩餘次數補測。Buyer 與 what-if 的 live 驗收另排後續授權，不得因這兩例成功就宣稱 Stage 6 全面 PASS。

本次查核 [GPT-6 Luna 官方價格](https://developers.openai.com/api/docs/models/gpt-6-luna)：Standard 每百萬 input $0.10、output $0.50；以每 turn 8,000/2,500 上限估算，未快取基礎 token charge 為 **$0.00205/Generation**，四次為 **$0.00820**。此為當前費率下的估算，並非實際帳單；cache write、處理層級與其他可計費項目須在執行時重新核實。既有 Stage 6 ledger 每次 Generation 保守預留 **$0.01**，四次需要至少 **$0.04** 可用預留額；Owner 應另定新的總支出上限，執行前須逐次核實 Count 端點收費與全部適用費率。若價格或費用上界無法建立，第一個 Count 前即停止。前次已用 1 Count + 1 Generation，其估算 token charge $0.00064410、保留額 $0.01；不是本次新增支出。

## 6. 預計修改檔案與本次安全確認

| 路徑 | 擬改內容 |
|---|---|
| `src/ai_copilot/stage6_local_validation.py` | 僅 local validation 的 forced/auto request 模式、必要時最小 routing Context；維持完整本地驗證與指紋 gate。 |
| `docs/ai_copilot/real_ai_roadmap/stage_6/history/run_stage6_live_validation.py` | 分案例與安全 stop-code/metadata；不改請求預算、無重試規則。 |
| `tests/test_stage6_local_validation.py` | request、schema、權限、解析及回填的正反測試。 |
| `tests/test_stage6_live_runner.py` | Fake Transport 的無呼叫/錯工具/停止與兩回合正確路徑。 |
| `src/ai_copilot/local_tool_contracts.py`、`tests/test_local_tool_contracts.py` | **條件式**：只有離線證據顯示描述歧義需修正時，小幅澄清用途；不改既有工具 schema 或業務邏輯。 |

目前無證據要求修改 Gateway、Orchestrator、Planning Engine、Stage 5 App、生產 Provider 設定或 P5 Lock。此次只新增本報告；未讀 Credential、未呼叫 API、未動 Cloud、未 commit/push。現有 dirty worktree 已保留。修正後的離線 PASS 只代表測試環境驗證，不能宣稱 Real Model Tool Calling 或 Stage 6 完成。
