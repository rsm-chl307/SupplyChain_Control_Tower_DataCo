# P5 WP4 — Generation Readiness Remediation

**日期：** 2026-11-23 UTC  
**最終狀態：BLOCKED。** 本次僅完成可在既有 contract 內安全修復且可離線驗證的 Request Profile mismatch。Paid Generation 仍未獲授權，也仍無可執行的可信端到端路徑。

## Executive Summary

已先建立、讀取並逐項核對 [WP3 Review](AI_COPILOT_V1_2_P5_WP3_GENERATION_READINESS_SAFETY_REVIEW.md) 與現行程式碼、測試、WP2 count 證據及 Owner baseline。WP3 共 8 項 Findings：CRITICAL 2、HIGH 3、MEDIUM 3。H-01 為可在本次範圍內安全修復的 confirmed defect，已修正並通過 focused 測試。C-01、C-02 涉及 trusted Run 壽命與 real dispatch 啟用的架構／安全政策；H-02 需要持久 archive／可能的 Ledger migration；H-03 缺 generation strict-schema 相容性證據。這些項目依 repo `AGENTS.md` 與本次授權保持 BLOCKED，未解鎖或繞過任何 gate。

## WP3 Findings Review and Remediation Scope

| ID / 優先級 | 重新核對的性質 | 狀態 | 本次證據／未完成原因 |
|---|---|---|---|
| C-01 / P0 | Confirmed blocker：WP2 counted Runs 已關閉，`SyntheticHarness` 清除 issuer/context，fresh Run digest 不同 (`src/synthetic_context.py:143-195,261-297`; `token_count_evidence.py:145-175`) | **BLOCKED** | 不變更可信 Run 身分或重用舊 count。`tests/test_p5_token_counting_gate.py` 選定的 stale/digest 測試 4/4 通過；可信 live Run 跨 count→generation 需要 Owner 核准的架構方案及另行 count 授權。 |
| C-02 / P0 | Confirmed blocker：real transport 受 flag 及無條件 guard 雙鎖封閉 (`provider.py:12,153-167`) | **BLOCKED** | 保留鎖。解鎖是付費 dispatch 安全政策與實際 API 路徑變更；本次沒有 Owner 的 paid generation 授權，也不能執行 provider method。 |
| H-01 / P0 | Confirmed defect：`assess_technical()` 重建 P5 request 時落入 P2 預設 profile (`quality_evaluation.py:122-138`; `provider.py:93-113`) | **FIXED** | 將原 request 的 `execution_profile` 傳給 `build_request`，原本的 `verify_request` 與 exact equality gate 保留。新增 P5 paid-profile trusted Brief 的 P1 驗證及 profile 篡改拒絕測試；focused 1/1、品質 suite 9/9、離線 P5 integration 21/21 通過。 |
| H-02 / P1 | Missing implementation：WP2 evaluation record schema 仍為提案，Ledger 未存完整 generation→evaluation trace (`eight_call_campaign.py:251-300,741-752,814-841`; `GENERATION_EVALUATION_RECORD_SCHEMA.json`) | **BLOCKED** | 不新增 database migration、Ledger 持久欄位或覆蓋既有歷史記錄。需 Owner 審查 append-only protected archive 與 Ledger linking 設計；目前 usage/charge 由 paid observation/Owner reconciliation 分開處理。 |
| H-03 / P1、Paid go/no-go | Missing evidence：count endpoint 成功不證明現有 strict P1 JSON Schema 能用於 generation (`response_contract.py:13-57`; `provider.py:281-292`) | **BLOCKED** | 保留 P1 schema。沒有允許 API／network；不能聲稱 live 相容。若需改 schema 或 API contract，需 Owner 核准。 |
| M-01 / P2 | Confirmed test gap：`execute_authorized` mock seam 將 25,000 bytes 誤作 offline token proxy (`provider.py:172-176`) | **NOT FIXED** | 目前 real dispatch 仍鎖；修正需同步調整 mock paid seam，而本次禁止執行 paid dispatch/generation provider methods，無法提供對應測試證據。保持 fail closed。 |
| M-02 / P0 verification | Potential operational risk：claim 與結果/UNKNOWN 為分段交易；crash 後保留 IN_PROGRESS 或需要 Owner 對帳 (`eight_call_campaign.py:572-647,707-752,851-900`) | **BLOCKED** | 程式碼顯示 claim-before-send、唯一鍵、`BEGIN IMMEDIATE`、UNKNOWN hold；本次不得呼叫 paid dispatch／Ledger mutation，故跨程序付費 claim 與 crash 注入整合測試未執行。不可標為已完整證實。 |
| M-03 / P2 | Potential risk：目前不可達的 urllib real 分支未顯式設定 redirect/proxy/no-retry policy (`provider.py:187-216`) | **NOT FIXED** | 保留 real lock；啟用 transport 前需 offline fake HTTP 驗證 credential 及重送邊界。 |

**修復數：1/8 FIXED。** 剩餘：P0 C-01、C-02、M-02 的付費安全驗證；P1 H-02、H-03；P2 M-01、M-03。H-03 也是付費 go/no-go 阻塞項。

## Root Cause, Change and Compatibility

H-01 的根因是 `build_request()` 的 `execution_profile` 預設為 `P2_OFFLINE`，而 `assess_technical()` 原本只傳 model、output cap、timeout。P5 的 25,000 output tokens／180 秒在 P2 的 2,500／60 限制下立即拒絕。修正只在重建呼叫加入 `execution_profile=request.execution_profile`；保留 request 的 canonical digest 驗證、Brief evidence checks、P1 `classify_response`、既有 P1 response schema 與 P2 provider contract。新測試使用 validator-issued synthetic Brief 和 P5 paid-profile request，但**只呼叫離線 `assess_technical`**，沒有呼叫 generation provider 或付費 Ledger methods。

### 修改檔案

- `src/ai_copilot/quality_evaluation.py`：一處 profile 傳遞。
- `tests/test_p5_quality_evaluation.py`：P5 paid-profile technical assessment／profile tamper focused test。
- `docs/ai_copilot/AI_COPILOT_V1_2_P5_WP3_GENERATION_READINESS_SAFETY_REVIEW.md`：本輪先完成的唯讀 WP3 findings 快照。
- `docs/ai_copilot/AI_COPILOT_V1_2_P5_WP4_REMEDIATION_REPORT.md`：本報告。

以上 code/test 檔原先已有使用者未提交修改；本次只追加上述最小差異，既有其他差異仍保留。未修改 P1 schema、P2 provider contract、P3 Ledger、資料庫、token evidence 記錄或 planning/KPI/risk/comparison logic。

## Focused Tests Results

| 指令／範圍 | 結果 | 安全範圍 |
|---|---|---|
| `python3 -m unittest tests.test_p5_quality_evaluation.P5QualityTests.test_paid_profile_technical_assessment_preserves_request` | 1 passed，0 failed | 只建 synthetic P5 request 並離線做 P1 technical assessment。 |
| `python3 -m unittest tests.test_p5_quality_evaluation` | 9 passed，0 failed | P2 原測試與 P5 profile focused test 均通過。 |
| 指定 `tests.test_p5_token_counting_gate.TokenCountingGateTests` 的 payload shape、fresh-Run stale、digest/model/cap、八案 evidence binding 四項測試 | 4 passed，0 failed | 只呼叫 local builder／`require_exact_token_count`；沒有呼叫 paid methods、API 或 Ledger。 |

所有上述測試均以 `PYTHONDONTWRITEBYTECODE=1` 執行。共 14 次 focused test 執行、0 failed；其中 1 次為稍後 9-test suite 的重複測項。未以 byte length 當 exact token count。

## P0 Integration Test Results

**BLOCKED／未完成付費端到端整合。** 離線 focused suite 已覆蓋 P5 profile、八案 payload shape 與 evidence fail-closed，但本次明文禁止呼叫 `reserve_paid()`、paid dispatch、generation provider、Owner Approval consumption 或 Ledger mutation。因此無法在本次授權下執行 paid reservation→claim→crash/timeout/UNKNOWN 的 P0 integration；也不能把現有 offline reservation 測試當作付費路徑通過證據。對 C-01、C-02、M-02 維持阻塞。

## P5 Integration Test Results

執行一次安全的**離線 P5 子集合**：`tests.test_p5_quality_evaluation`、`tests.test_p5_quality_corpus`、`tests.test_p5_offline_evaluation_cases`、`tests.test_p5_low_risk_admission`、`tests.test_p5_low_risk_fixture`，**21 passed、0 failed**。覆蓋 P5-D 品質門檻、固定八案 corpus、P1 evidence、synthetic trusted Context/Brief、low-risk admission。這不是完整 paid P5 integration；含 paid Ledger／dispatch 的測試因本次禁止執行而未跑。沒有執行 full regression/security/UAT。

整輪測試累計 **35 次執行、0 failed**，包含重複的 quality 測項；不以此宣稱 paid generation readiness。

## Remaining Findings, Risks and Owner Decisions

1. **P0／C-01：trusted Run 生命週期。** 提議 Owner 選擇並審查：同一 live issuer/context 在有限期限內串接 exact count 與單次 generation；或設計受保護、可驗證且不改變 Run/Brief/evidence 身分的封存／重播。兩方案均需新安全審查；fresh payload 每案 exact count 需另行 API 授權，WP2 historical 8 counts 不可沿用。
2. **P0／C-02：real dispatch 啟用。** 先定義 paid transport 的預設拒絕、Owner explicit authorization、單次 durable claim、無 retry、timeout/UNKNOWN、credential/redirect/proxy policy。不可僅修改 `REAL_PROVIDER_DISPATCH_LOCKED`。實際 generation 需獨立 Owner 授權。
3. **P0／M-02：付費安全測試。** Owner 若允許在隔離測試 Ledger 上呼叫 paid methods，才可做雙程序 claim、crash 注入、restart、UNKNOWN、Owner reconciliation、budget/approval 原子性驗證；絕不可對真實 paid Ledger 執行。
4. **P1／H-02：不可變 traceability。** 建議 append-only metadata record 以 `(corpus, case, Run, model, full payload digest)` 定位，綁 Brief/manifest、count projection、generation request ID、raw/parsed response digest/ref、usage、獨立 charge 來源、P1/evidence validation、六維 reviewer/adjudicator、Critical Failure；受保護 raw archive 與 Ledger 連結需 Owner 審查，任何 migration 另行授權。
5. **P1／H-03：strict schema 相容。** 需要官方 generation contract 與受授權的相容性驗證；不得推斷 count endpoint 的成功等於 generation 成功，也不得自行放寬 P1 schema。
6. **P2／M-01、M-03：** 可在後續已核准階段改良 mock size gate，驗證 future HTTP transport 的 redirect/proxy／重送政策；不影響現有 default-deny。

**Regression risks：** H-01 變更會讓 P5 request 經過原先不可達的 technical assessment 後續 P1 validation；現有 21-test 離線子集合均通過，但未有真實 model output。未測過的 paid flow、跨程序 crash、schema live 相容性、billing evidence 和持久 archive 仍是實質風險。修改 paid transport 或 Run trust architecture 可能影響現有 digest 與 Owner approval binding，必須重新計數與回歸驗證。

## Updated Generation Readiness Checklist

| Gate | WP4 結果 |
|---|---|
| P5 quality request profile／P1 離線 technical assessment | **PASS**，H-01 已修復且測試通過 |
| 八案歷史 count 之 full/projection digest、model、25,000 cap gate | **PASS for historical bytes**；fresh Run 仍 stale |
| 同一 live trusted Run 的 count→generation 身分連續性 | **NO-GO**，C-01 |
| Owner 核准且經測試的 real one-shot dispatch | **NO-GO**，C-02、M-02 |
| P1 strict schema 的 generation 相容性 | **NO-GO**，H-03 |
| 完整 raw output／usage／charge／human review append-only trace | **NO-GO**，H-02 |
| Approved pricing、slot USD 0.02／total USD 0.16、Owner paid authorization | **NO-GO**；未做實際 paid acceptance |
| Synthetic-only、`store=false`、no USER_DATA | 離線路徑符合；live transport 待安全驗證 |

## Explicit Safety Confirmation

本次 **0** OpenAI Token Count API requests、**0** Responses Generation requests、**0** 其他付費／network requests。未檢查、輸出或記錄 API key。未執行 `reserve_paid()`、paid dispatch、generation provider methods、Owner Approval consumption、paid campaign activation、Ledger reservation/mutation/reconciliation 或資料庫 migration。未使用 USER_DATA；未 commit、push、deploy，亦未使用 Git reset/clean/checkout/restore/stash。原有 staged、unstaged、untracked 變更均保留。本次狀態 **BLOCKED**；尚有付費生成阻塞項，等待 Owner 審查及下一階段明確授權，不進入 WP5。
