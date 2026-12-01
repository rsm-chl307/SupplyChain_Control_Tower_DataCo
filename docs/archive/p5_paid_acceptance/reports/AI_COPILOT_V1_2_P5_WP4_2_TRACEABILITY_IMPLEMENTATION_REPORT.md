# P5 WP4.2 — Persistent Generation Evaluation Traceability

**日期：** 2026-11-23 UTC  
**最終狀態：IMPLEMENTED WITH LIMITATIONS。** 獨立 archive 已能以 synthetic、隔離 Ledger 完整保存及讀回 Run→Brief→Payload→Token Evidence→Generation Response→Usage/Charge→P1/Evidence Validation→Evaluation→Human Review。付費生成仍不具備 readiness，亦未被授權。

## Executive Summary

實作前已讀 [WP3](AI_COPILOT_V1_2_P5_WP3_GENERATION_READINESS_SAFETY_REVIEW.md)、[WP4](AI_COPILOT_V1_2_P5_WP4_REMEDIATION_REPORT.md) 與 [WP4.1](AI_COPILOT_V1_2_P5_WP4_1_MINIMUM_OFFLINE_SAFETY_TEST_REPORT.md) 報告，並檢查既有 `GENERATION_EVALUATION_RECORD_SCHEMA.json`、Eight-call Ledger、token evidence、P1 response validator、quality evaluation 與 synthetic issuer。WP4.1 的持久追溯缺口以**獨立 SQLite archive 模組**處理；既有 Ledger、P1/P2/P3 contracts、Run/Scenario/Comparison/Evidence 身分與業務邏輯均未修改。

## Architecture and data flow

1. 呼叫端持有 live `ValidatedBrief`、canonical `ProviderRequest`、case definition、`ExactTokenCount`、已觀察的 `ProviderResult` 與 Eight-call Ledger。`append_generation()` 重新驗證 pinned case、live Run/Brief、完整 Responses payload、count projection、model/cap、token evidence 與 Ledger reservation／observation。付費 profile 另要求 evidence 是既有 trusted tuple 中的同一筆，且通過 `require_exact_token_count()`；若沒有新的 exact count，仍 fail closed。
2. Archive 追加 `GENERATION` entry：stable record ID、Run/manifest/Brief、evidence refs、完整 payload／projection digests、token metadata、返回 model/request ID、raw response bytes/ref/digest、usage、Ledger 可證的 charge/source，以及 P1/evaluation `NOT_RUN`。`UNKNOWN` 明確保留，缺 usage/charge 用 `null`，不偽造成功。
3. 在 Ledger 已完成 usage/charge 對帳與 `case_reviews` 後，`append_evaluation()` 從 pinned case 和同一 live Brief **重新**執行 technical assessment 與 P1 strict/evidence validation，核對 `CaseResult`、六維分數、Critical Failure、兩位 reviewer、adjudicator、response digest 與 Ledger review。它追加新 `EVALUATION` entry，保存 canonical parsed response、P1/evidence PASS、human verdict 與 Ledger review timestamp。
4. `history(record_id)` 驗證 entry hash chain、schema、階段、不可變 Run/Brief/Payload/token/generation 身分與 raw/parsed digests，讀回獨立的 generation/evaluation entries。不同 Run 的相同 Case 產生不同 stable record ID；舊紀錄不覆蓋。

此模組**沒有** provider、HTTP、dispatch、retry 或 Ledger 寫入能力。呼叫端需在現有安全流程中顯式使用 append APIs；本階段未接入被鎖住的 real provider。

## Storage design and schema

- 新模組：`src/ai_copilot/evaluation_archive.py`。新建時要求專屬不存在的路徑，檔案權限 `0600`，拒絕 symlink／替換。`archive_meta` 保存 archive version 與既有 record JSON Schema 的 SHA-256；schema 改變時開啟舊 archive 會失敗，避免靜默重解釋。
- `archive_entries` 為專用資料表；`entry_id` 分別識別 generation／evaluation，`record_id` 依既有 WP2 公式雜湊 `{corpus_version, case_id, run_id, model, full_payload_sha256}`。`UNIQUE(record_id, phase)` 擋重複；SQL triggers 拒絕 UPDATE/DELETE。新增 Run 或日後已核准的 model version 可有新 record ID。
- Generation row 內封存 immutable raw response BLOB，記錄 `archive:<record_id>:raw` 與 SHA-256；Evaluation row 封存 canonical parsed JSON BLOB，記錄 `archive:<record_id>:parsed` 與 SHA-256。後續 entry 以 `previous_digest` 指向前一 entry；`entry_digest` 包含 record、artifact digests、Ledger linkage、狀態與時間。
- 沿用 `docs/ai_copilot/p5_offline_evaluation/GENERATION_EVALUATION_RECORD_SCHEMA.json` 作為 record 格式；新增的 archive SQLite schema **只存在於獨立檔案**。**既有 Ledger schema 無 migration、無修改。**
- Archive 建立及寫入使用 SQLite transaction；一個 entry 的 metadata 與 artifact bytes 一起 commit。跨 archive／Ledger 的兩個資料庫交易不宣稱原子，也不宣稱 exactly-once external generation。

## Ledger linkage, integrity and failure handling

- 寫入前在同一 Ledger read transaction 中驗證現有 campaign／slot、reservation、review、provider observation 與 dispatch claim；Archive 僅讀取。內部 request digest、Brief/projection digest、model、provider request ID、response digest、usage/charge 必須一致。
- Charge 只從 Ledger 已記錄的 `charge_micro` 取值。付費資料標記 `OWNER_ATTESTED_BILLING`；離線 mock 標記 `SYNTHETIC_TEST_ACCOUNTING`。缺 charge/source 用 `null`，完整 evaluation 必須已有 usage、charge 與 Ledger review。Archive 不做第二份財務預約或扣款。
- Paid generation entry 必須有 one-use dispatch claim、provider observation、既有 trusted exact token evidence。未知或缺失證據拒絕；不會從 synthetic test count 提升成 paid evidence。
- Generation 與 Evaluation 分開追加；evaluation 寫入失敗時僅保留未評估的 generation entry。未知結果保留原 record ID，無法被當成 complete evaluation。重試 archive 寫入會因唯一鍵／階段檢查拒絕或安全地完成缺少的第二階段，不會呼叫 provider 或複製 Ledger accounting。
- Raw／parsed bytes 的 SHA-256 與 entry hash chain 在讀取時重新驗證；triggers 阻止一般 SQL 更新／刪除。這是本地可稽核性，**不是**防止擁有檔案系統完全控制權者重寫整個 archive 的密碼學簽章。

## Focused and integration tests

新增 `tests/test_p5_evaluation_archive.py`，只用 pinned synthetic fixtures、測試專屬 Owner verifier、臨時隔離 Ledger/archive；其中 synthetic count 是**測試 fixture**（非 API 回傳、非 paid trusted evidence），usage/charge 也僅來自明確的 synthetic Ledger accounting。沒有真實 Owner Approval 或正式 Ledger 操作。

| 必要情境 | 測試證據 |
|---|---|
| 完整保存與讀回、Run/Brief/payload/count/response/request metadata/usage/charge/P1/evidence/六維評分/human review | `test_complete_lineage_persists_across_restart` |
| 不同 Run 的歷史紀錄不覆蓋 | `test_later_run_appends_without_replacing_history` |
| Payload、projection、token cap/model/Run、Ledger request ID mismatch 拒絕 | `test_payload_token_and_ledger_mismatch_rejected` |
| UNKNOWN、缺 usage/charge 保留不完整且不能評估 | `test_unknown_and_missing_accounting_stay_incomplete` |
| 缺 Ledger review、偽造 technical evidence 拒絕 | `test_evaluation_requires_revalidated_evidence_and_review` |
| Archive failure 無 Ledger 變更；partial evaluation 不顯示完成 | `test_archive_failure_never_changes_ledger_or_completes_record`，以及完整鏈測試中的 evaluation 寫入故障注入 |
| Duplicate generation/evaluation、SQL UPDATE/DELETE 拒絕、restart 後仍可驗證 | `test_complete_lineage_persists_across_restart` |

**最終 traceability integration：6 passed、0 failed**（`PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_p5_evaluation_archive`）。實作期間曾有 1 個 focused failure：evaluation append 回傳物件未附上已封存的 raw response；已修正，受影響 focused test 重跑通過。最後 Ledger reference 檢查增加後，受影響完整鏈 focused test 1/1 通過。未執行完整 P5 regression，也未重跑未變更的 WP4.1 tests。

## Files created or modified

**新增：** `src/ai_copilot/evaluation_archive.py`、`tests/test_p5_evaluation_archive.py`、本報告。**既有 source、P1/P2/P3 contracts、Ledger schema、token-count evidence、fixtures、tests 與其他文件：未修改。** Git baseline 中原有的 staged、unstaged、untracked 內容保留；本輪只增加上述檔案。

## Remaining limitations and Generation Readiness Checklist

| Gate | WP4.2 結果 |
|---|---|
| Synthetic Run→Evaluation 持久保存／重啟讀回／不可變稽核 | **PASS**；6/6 focused integration tests |
| UNKNOWN、缺 accounting、partial write、duplicate fail closed | **PASS**；隔離測試範圍 |
| Paid exact token evidence 與 Archive binding | **Code gate present**；WP2 closed-Run evidence 對 fresh Run 仍 stale |
| Real trusted Run 跨 count→generation 生命週期 | **NO-GO**；WP3 C-01 未解 |
| Real provider dispatch | **NO-GO**；WP3 C-02 hard lock 未改 |
| Strict P1 schema 的實際 generation API 相容性 | **NO-GO**；WP3 H-03 尚無授權證據 |
| Live usage／charge／human identity 外部驗證 | **NO-GO**；只有 synthetic 測試，paid billing 仍依 Owner 對帳 |
| Cross-database 原子性／本地 archive 防完全檔案系統控制者竄改 | **限制**；以 fail-closed、獨立 transaction、hash chain 與權限控管降低風險，不能宣稱 exactly-once external generation |

本階段解決 WP4.1 的**本地持久追溯實作**缺口；不代表付費生成 ready。需要 Owner 另行審查 C-01／C-02／H-03、安全流程接入與付費授權後，才可討論下一階段。**本輪 0 OpenAI API requests、0 Responses Generation、0 Token Count calls、0 real provider dispatch、0 正式 Ledger/Owner Approval 變更、0 USER_DATA、0 commit/push/deploy。**
