# Stage 6 Planner Tool Calling — 定向離線修正執行報告

日期：2026-12-01。依據 `docs/ai_copilot/real_ai_roadmap/stage_6/history/STAGE6_TOOL_CALL_DIAGNOSIS.md`；以 Owner 最新指示為準，本次只處理 Planner 原始失敗及直接相關的 Mock 工具流程。沒有執行 Buyer、What-if、Stage 5 App、Planning/WP1/WP2 完整回歸，也沒有讀取 Credential 或發送真實 API。

## 範圍與修改檔案

本次修改：

1. `src/ai_copilot/stage6_local_validation.py` — 增加 Planner 專用 `forced_read` 選取模式，保留 `auto`；Planner auto 的選取輸入只含已驗證 Context 身分與來源參照，完整 Brief 留在 Gateway；加入預期工具 gate 與四類失敗處理。Buyer 仍使用原本完整 Context、原本 prompt、`auto`；Buyer 不可選 `forced_read`。
2. `docs/ai_copilot/real_ai_roadmap/stage_6/history/run_stage6_live_validation.py` — 將停止碼分為 `MISSING_TOOL_CALL`、`UNEXPECTED_TOOL_NAME`、`INVALID_TOOL_ARGUMENTS`、`TOOL_RESULT_INVALID`，僅記錄 Responses output item 類型等安全中繼資料。沒有執行此腳本的真實傳輸；既有 live case 清單及過去 Evidence 未改。
3. `tests/test_stage6_local_validation.py` — Planner forced/auto 請求、不同完整/Count 指紋、權限、Mock 兩回合、來源事實及第一回合失敗停止測試。
4. `tests/test_stage6_live_runner.py` — Fake Transport 支援 forced 設定；Planner forced/auto 完整 Mock Runner 與無呼叫/錯工具停止測試。

未修改 Planning Engine、Gateway、Tool Registry、Stage 5 App、生產 Provider、P5 lock、Cloud 設定或 Credential。既有其他未提交檔案保持原狀。`tmp/` 為忽略目錄，報告與本地 runner 不會顯示在一般 `git status` 中。

## WP6-R1 — 分離工具選取模式

**PASS（離線）。**`prepare_selection_request(..., selection_mode="forced_read")` 指定 Responses function `read_planning_section`，僅限 Planner；預設 `auto` 保留。`verify_tool_request` 驗證固定模型、允許的工具定義、模式、角色、完整 request 及 Count projection fingerprints。測試確認 forced 與 auto 指紋不同，跨模式 Count Evidence 被拒絕。強制模式成功不能替代自主模式驗收。

## WP6-R2 — Planner routing Context

**PASS（離線）。**Planner auto 的第一回合只收到 `context_schema_version`、`context_id`、`role`、`planning_run_id`、`scenario_id`、`brief_digest`、`data_status` 與 source-ref ID。`service_analysis` KPI 值與其他 `sections` 不在 selection prompt；完整驗證過的 Brief 仍由 `LocalPlanningToolGateway` 使用。Planner 強制模式及 Buyer 預設輸入保留舊路徑。新 Planner auto 指示明確要求權威 Planning 數值由已核准工具取得。此調整改變第一回合 request fingerprint，未來真實請求必須重新 Count。

## WP6-R3 — 安全錯誤分類

**PASS（離線）。**預期工具的測試路徑把無呼叫、選錯已核准工具、參數無效與工具結果無效分別標為 `MISSING_TOOL_CALL`、`UNEXPECTED_TOOL_NAME`、`INVALID_TOOL_ARGUMENTS`、`TOOL_RESULT_INVALID`。未知或越權工具仍由原有 `TOOL_UNKNOWN` / `ROLE_FORBIDDEN` gate 拒絕；Schema、本地數值界限與結果來源驗證未放寬。執行紀錄只新增 item 類型（白名單：reasoning/message/function_call/other）；不記錄原始模型回覆、參數值、Prompt 或 Credential。

## WP6-R4 — Planner Mock 兩回合流程

**PASS（Mock／離線）。**forced 與 auto 各自完成：Request → Mock selection → 本地 Tool Contract → `LocalPlanningToolGateway.execute` → `call_id` 對應的 `function_call_output` → 獨立第二回合 Count Evidence → Mock explanation → `validate_tool_explanation` 核對來源 fact。兩回合的 Count projection fingerprints 不同；最終 fact 必須與 Gateway 真實 Synthetic Brief 值一致。無呼叫、錯工具或無效參數時，測試斷言 Gateway 不執行、第二回合 Count 不呼叫；Fake Runner 也顯示只停在首回合 1 Count + 1 Generation。Gateway 結果無效會安全停止。

## 測試與驗收矩陣

| 項目 | 結果 | 證據／限制 |
|---|---|---|
| Planner forced request 與 Count fingerprint | PASS | 定向 unit test；Buyer forced 拒絕 |
| Planner autonomous request 與 Count fingerprint | PASS | 定向 unit test；routing Context 無 KPI `sections` |
| Planner forced Mock 完整工具流程 | PASS | Fake Transport + 本地 Gateway + 第二回合來源 fact |
| Planner autonomous Mock 完整工具流程 | PASS | Fake Transport + 本地 Gateway + 第二回合來源 fact；**不證明真實模型會自主選工具** |
| Missing / unexpected / invalid args / invalid result | PASS | 定向負面測試與安全停止碼 |
| 角色權限、Schema、來源事實 | PASS | 原有驗證與直接關聯測試；未放寬 |
| 真實模型 forced、自主選取及 post-tool explanation | NOT COVERED | 本次無真實 API 授權，需另行 Owner 授權與新 Count |
| Buyer、what-if、Browser UAT、完整 Stage 6 / App / Planning 回歸 | NOT COVERED | 最新 Owner 指示明確排除本次範圍；不以 Mock 代替 Browser 或 Real API 驗收 |

執行紀錄：

| 時點 | 命令／範圍 | 結果 |
|---|---|---|
| R1 後 | `.venv312/bin/python -B -m unittest tests.test_stage6_local_validation -q` | 11 PASS、0 FAIL；執行於最新範圍縮小前 |
| R2 後 | 同上 | 11 PASS、0 FAIL；執行於最新範圍縮小前 |
| R3／R4 初驗 | Stage 6 local validation + live runner 相關 suite | 12 PASS、0 FAIL；包含既有 Buyer/what-if，執行於最新範圍縮小前 |
| 新 Planner 測試 | 六個指定的 Planner 測試（unit + Fake Runner） | 6 PASS、0 FAIL |
| 最後權限限制修改後 | `.venv312/bin/python -B -m unittest tests.test_stage6_local_validation.Stage6LocalRequestTests.test_planner_forced_and_auto_requests_have_distinct_exact_counts tests.test_stage6_local_validation.Stage6LocalRequestTests.test_invalid_or_unauthorized_output_fails_closed tests.test_stage6_live_runner.Stage6LiveRunnerOfflineTests.test_planner_forced_and_auto_are_distinct_complete_mock_loops tests.test_stage6_live_runner.Stage6LiveRunnerOfflineTests.test_planner_no_call_and_wrong_tool_stop_before_gateway_and_second_turn -q` | 4 PASS、0 FAIL |

早期較廣的測試屬於原先「完整 Stage 6 離線驗證」指示下已啟動的工作；收到最新定向指示後，新增與最後重跑均限於 Planner 直接關聯測試。最後定向回歸為 **4 PASS、0 FAIL**；本次新增 Planner 測試初驗為 **6 PASS、0 FAIL**。所有測試均使用 Synthetic 資料、Mock/Fake Transport；沒有真實 API。

## 安全、Repository 與下一步

靜態檢查：`src/ai_copilot/provider.py` 的 `REAL_PROVIDER_DISPATCH_LOCKED=True`；`src/ai_copilot/decision_prep.py` 固定 `gpt-6-luna`；`dashboard/copilot_view.py` 與 `src/ai_copilot/cloud_ai_service.py` 以 `AI_REAL_PROVIDER_ENABLED` 預設 False 選擇 Fake 路徑；`src/ai_copilot/decision_controls.py` 生產請求仍 `tools=[]`、`tool_choice=none`。本次修改沒有觸碰上述設定或生產 dispatch。Stage 8 仍是最後 roadmap 階段。

原始工作樹起始及結束 `git status --porcelain=v1` 均為 **94 項**（含既有大量 tracked/untracked；本次 Stage 6 程式與測試檔本來就是 untracked，`tmp/` 輸出為 ignored），branch 為 `main` 且落後 `origin/main` 1 commit。未執行 reset、clean、checkout、Commit、Push 或部署。`git diff --check` 執行無輸出。唯一尚需的 Owner 決定是**是否另行授權新的真實 Count/Generation 請求與支出上限**，分別驗證 forced 與 autonomous；之前剩餘 API 額度沒有使用。本次完成後停止，不自動 Live Validation。
