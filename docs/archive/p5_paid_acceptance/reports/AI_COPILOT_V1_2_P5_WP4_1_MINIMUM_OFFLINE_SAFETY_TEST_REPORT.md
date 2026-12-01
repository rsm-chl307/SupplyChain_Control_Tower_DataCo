# P5 WP4.1 — Minimum Necessary Offline Safety Testing

**日期：** 2026-11-23 UTC  
**最終狀態：BLOCKED。** 本輪指定且可執行的離線安全測試均通過；完整 Generation Evaluation Traceability 尚無持久實作可驗證，且 WP3/WP4 的 paid generation blockers 仍在。離線通過不構成付費生成 readiness 或授權。

## Scope and test selection

先檢查 [WP3 Review](AI_COPILOT_V1_2_P5_WP3_GENERATION_READINESS_SAFETY_REVIEW.md)、[WP4 Report](AI_COPILOT_V1_2_P5_WP4_REMEDIATION_REPORT.md)、現有 tests、`provider.py`、`eight_call_campaign.py`、`token_count_evidence.py`、`synthetic_context.py`、`response_contract.py`、`quality_evaluation.py` 及 proposed record schema。WP4 已通過且本輪程式碼未變的四項 token evidence focused tests、九項品質測試及 21 項 synthetic P5 integration 測試，本輪**沒有重跑**。只補上 adapter one-shot、隔離 Ledger 併發／重啟／UNKNOWN、record schema，以及缺少的 fake paid dispatch claim 邊界。

| 必要項目 | 為何必要、重用證據與本輪結果 | 狀態 |
|---|---|---|
| 1. Trusted Run lifecycle | WP4 已通過 `test_ev05_live_evidence_is_preserved_and_fresh_run_is_stale`、`test_each_case_accepts_only_exact_digest_bound_evidence` 等 4 項：fresh Run 不得借用 WP2 full/projection digest，八案 token gate 對 model/cap/digest fail closed。本輪新測試另以 live synthetic Brief 建 P5 request，isolated Ledger binding 與預約前檢查通過。未再呼叫 count API。歷史 WP2 Runs 已關閉，不能驗證真正跨 count→generation 的 live 身分連續性。 | **PASS**（stale 阻擋）；paid lifecycle 仍是 blocker |
| 2. Dispatch Lock | 重用 `test_success_and_no_retry`、`test_timeout_connection_and_arbitrary_transport_rejected`；新增 `test_concurrent_claim_timeout_restart_and_unknown_never_resend`：4 threads 各持 Fake Transport，只有 1 個取得 test Ledger 的 durable claim／提交 fake timeout，總 transport calls=1；其餘 3 個未送出，restart 後重派仍遭拒。Real provider lock 未改。 | **PASS**（隔離 Fake Transport 範圍） |
| 3. Crash / UNKNOWN | 重用 offline Ledger 的 concurrent duplicate、cross-process reservation、UNKNOWN/restart、IN_PROGRESS/restart 與 Owner-policy missing accounting 測試；新增測試在 claim 後、結果記錄前重新開啟 test Ledger 模擬 crash，state 保持 `IN_PROGRESS` 且不能再派送；fake timeout 記錄後 state=`UNKNOWN`、campaign=`HELD`、claim count=1，不能自動重送。 | **PASS**（隔離 test Ledger 範圍） |
| 4. Generation Schema | WP4 已通過 synthetic P1 response／evidence tests：exact source slot 接受、invented value 拒絕、六維／Critical Failure／human review 規則；本輪不重跑未變程式碼。Fake adapter 的 one-shot／timeout 測試也通過。這證明本地 P1 strict validation，不證明 OpenAI generation endpoint 相容。 | **PASS**（本地 synthetic schema/evidence） |
| 5. Evaluation Traceability | 本輪重用 `test_count_history_and_future_record_schema`：八案 proposed record 含 Run、Brief、payload full/projection digest、model、count request metadata，JSON Schema 接受，壞 digest 拒絕；`test_sequential_review_and_budget_reservation` 證明隔離 offline Ledger 可連結 request digest、usage、charge、review 與順序。然而 schema 測的是 `generation=NOT_RUN`，Ledger 並無將 actual trusted Run/full payload、raw/parsed output、generation request metadata、usage/charge、六維 evaluation 連成持久不可變紀錄；無真實 generation 結果可驗。 | **BLOCKED**（端到端持久追溯） |

## Focused execution evidence

| 本輪執行 | 數量 | 結果 |
|---|---:|---|
| 新增 `tests.test_p5_wp4_1_offline_dispatch` | 1 | PASS |
| 既有 adapter／offline Ledger／Owner-policy test draft／record schema 選定測試 | 9 | PASS |
| 既有 offline Ledger sequential review／usage／charge 測試 | 1 | PASS |
| **合計** | **11** | **11 PASS、0 FAIL** |

全部使用 `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest ...`；沒有執行完整 regression。上述 WP4 已通過的 token／P1／quality tests 未重複執行。沒有因測試失敗而修改 source code。

### 新測試的隔離邊界

新增的 [offline dispatch test](../../../../tests/test_p5_wp4_1_offline_dispatch.py) 建立 `TemporaryDirectory` 中的 test-only SQLite Ledger、pinned synthetic Brief、測試專屬 Owner verifier／approval，以及**exact type** `OfflineMockTransport`。它只在 test-local patch 中 stub `require_exact_token_count`，用以獨立驗證 paid claim 的互斥性；此 stub 不構成新 payload 的 exact count evidence，也沒有進入 source code 或正式 Ledger。真正的 token gate 仍以 WP4 已通過的四項 digest/model/cap focused tests 為證。測試中的 synthetic approval 僅存在於隨測試銷毀的臨時 DB；**沒有消耗任何實際 Owner Approval**。Fake timeout 沒有網路能力或 model output。

## Remaining paid generation blockers

1. **C-01：** WP2 八筆 counted payload 的 trusted Runs 已關閉。未核准 live Run 跨 exact count→generation 工作流程；fresh Run 仍需新的、逐案授權的 exact count，歷史 count 不可沿用。
2. **C-02：** Real provider 仍由 hard lock 與無條件 guard 阻擋；未啟用、未測真實 transport。需要 Owner 審查安全政策與獨立 paid generation 授權。
3. **H-02／本輪第 5 項：** Proposed evaluation record schema 尚未有受保護、append-only 的持久 archive／與 Ledger 的完整 Run→Brief→payload→generation→billing→evaluation linkage。任何 migration 或 trust architecture 改動需要另行核准。
4. **H-03：** 本地 synthetic P1 validation 通過，但 count endpoint 與 Fake Transport 不證明 strict JSON Schema 對實際 generation API 相容。
5. **M-02 殘餘證據：** 本輪證明同一程序的 4-thread paid claim、restart、UNKNOWN；付費 claim 的**跨程序**競賽及 claim→observation 交易間的真實 process-kill 故障注入尚未驗證。既有 cross-process 測試只覆蓋 offline reservation。
6. **M-01/M-03：** 大 payload 的 paid mock byte proxy 與未啟用 live HTTP redirect/proxy 邊界仍待後續 review。

## Next-stage condition

本輪結果可供 Owner 審查 WP4 的離線安全證據，**尚不具備進入 Paid Generation 的條件**。需先決定 trusted Run／exact count 生命週期、real dispatch 政策、完整 traceability 設計，並取得 strict schema generation 相容性及專項授權。不得因本輪 11/11 測試通過而解鎖 provider 或進入 WP5。

## Files and safety confirmation

**新增：** `tests/test_p5_wp4_1_offline_dispatch.py`、本報告。**既有 source/test/config：** 未修改。Git baseline 中的其他 staged、unstaged、untracked 工作保持原狀；本輪只新增上述兩個 untracked 檔案。無 API／network request、無 Responses Generation、無真實 Paid Dispatch、無 real provider 啟用、無正式 Ledger／資料庫或 Owner Approval 修改、無 USER_DATA、無 schema migration、無 commit／push／deploy。隔離 test Ledger 和 test-only approval 在臨時目錄建立並於測試結束清除。
