# P5 WP4.6.1 — Dispatch Archive Integration

**狀態：BLOCKED。** 已核對 provider dispatch 與現有 `GenerationEvaluationArchive`。本輪未修改程式碼或測試，因現有 archive 資料模型不支援可安全追加的「dispatch 前 pre-record → dispatch 後 response」兩段流程；直接呼叫現有 API 會把 response 作為 GENERATION entry 寫入，不能先建立 pre-record，且 append-only trigger 不允許事後補欄位。

## 已確認的實作缺口

- `OpenAIResponsesAdapter.execute_authorized()` 目前在 `campaign.claim_paid_dispatch()` 後直接呼叫 transport；未要求 archive pre-record，也未在返回前追加結果。
- `GenerationEvaluationArchive` 目前僅有 `GENERATION`、`EVALUATION` 兩階段與 `UNIQUE(record_id, phase)`。`_phase_integrity()` 將 GENERATION 定義為包含最終 response 狀態；沒有 PRE_DISPATCH phase 或 append response event API。
- Archive generation admission 對 paid profile 要求正式 trusted token evidence、Ledger dispatch claim 與 provider observation。測試可用 isolated paid draft，但建立該流程會消耗 test-only Owner approval；本輪限制「不消耗 Owner Approval」未明確豁免 isolated fixture，故不執行該 paid path。
- 若把 pre-record 寫成 GENERATION，response 後無法在 append-only 設計內補 Request ID／Model ID／raw response；若覆寫 row 或放寬 trigger，會破壞 OD-02 append-only 規則。正確最小修改需為 archive 增加獨立 PRE_DISPATCH 與 DISPATCH_RESULT event、entry-chain 讀回規則，並讓 provider 先追加 PRE_DISPATCH、成功取得 claim 後送一次 transport，再追加 DISPATCH_RESULT。response append 失敗必須使 campaign HELD/UNKNOWN，禁止重派。

## 必要後續實作（本輪未執行）

1. 擴展獨立 archive schema version（不改 Ledger schema）：新增事件型 append-only entries，事件類型至少 `PRE_DISPATCH`、`DISPATCH_RESULT`、`UNKNOWN`；stable record ID 綁同一 Run、完整 payload digest 與 count evidence。
2. 新增 archive preflight API：重新驗證 trusted Brief、payload/projection digest、trusted token evidence、Case、Model、Ledger reservation 與 budget；archive 寫入成功才回傳 dispatch permit。不可自行消耗/繞過 Owner approval。
3. 接入 fake-capable dispatch workflow：pre-record 必須先於 `claim_paid_dispatch` 和 transport；transport 僅一次；所有 timeout/例外回傳 UNKNOWN 並停止；結果追加失敗不重送，slot 保持 UNKNOWN/HELD。
4. 使用明確隔離測試 Ledger 與 test-only Owner verifier 測試 archive-before-dispatch、response append failure、UNKNOWN identity、missing usage/charge、same Run/digest/count binding。這會在 test database 消耗**測試專用** approval；須由 Owner 確認此測試用 approval 屬於「不消耗 Owner Approval」禁令的例外，或提供無 approval 的安全測試 seam。生產 approval 不涉及。

上述內容是實作方案，並非已完成程式碼。OD-03 的 real EV-01 schema compatibility 仍需未來獨立授權的 generation；本輪不修改 P1 schema。

## 測試與檔案

- Focused tests：未執行；無 source/test 修改，無法宣稱通過。
- 新增檔案：本報告。
- 檢視檔案：`src/ai_copilot/provider.py`、`src/ai_copilot/evaluation_archive.py`、`src/ai_copilot/eight_call_campaign.py`、`tests/test_p5_evaluation_archive.py`、`tests/test_p5_wp4_1_offline_dispatch.py`。
- Git status：保留檢視前既有 staged、unstaged、untracked 狀態；新增項目只有本報告。

## 剩餘限制與安全確認

Archive-before-dispatch 尚未實作或強制；因此同一 Run／Payload／Token Evidence 的派送生命週期仍未有此 workflow 的測試證據。Real provider lock 保持啟用。此輪無 API、Token Counting、Responses Generation、USER_DATA、正式 Ledger／資料庫修改、production Owner Approval 消耗、commit、push 或 deploy。OD-03 live generation 相容性留待獨立授權的 EV-01。完成後停止，未進行 Token Counting 或 Paid Generation。
