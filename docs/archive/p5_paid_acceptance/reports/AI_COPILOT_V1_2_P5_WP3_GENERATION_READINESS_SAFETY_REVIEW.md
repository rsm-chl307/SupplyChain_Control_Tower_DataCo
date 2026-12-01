# P5 WP3 — Generation Readiness / Safety Review

**日期：** 2026-11-23 UTC  
**範圍：** repository 的 P5 程式碼、測試與既有文件之唯讀審查；未執行 API、付費流程或完整 regression。  
**結論：BLOCKED。**

## Executive Summary

WP2 的八筆 Input Token Count 均為 `gpt-6-luna`、HTTP 200、低於每案 25,000 input tokens，且現有 gate 會檢查完整 Responses payload 與 count projection 的 SHA-256。然而計數時使用的 trusted Runs 已關閉；新的 live Run 產生不同 payload，八筆歷史計數不能沿用。實際付費 generation 也被兩層明確的程式鎖阻擋。這些鎖目前有效地防止網路派送，但不代表付費路徑已可啟用。`assess_technical()` 重建 P5 request 時遺漏 `execution_profile`，使 25,000 output tokens／180 秒的品質評估在預設 P2 限制下失敗。

Ledger 的 `BEGIN IMMEDIATE`、唯一鍵、單次 dispatch claim、Owner 驗證、預算上限與 UNKNOWN hold 提供 fail-closed 基礎；跨程序 reservation 有 offline 測試，付費 claim 的跨程序及 crash 邊界仍缺 focused 證據。Count endpoint 成功不等於 strict P1 schema 的 generation 相容性已證明。未有實際 Responses generation、usage、charge 或 human scoring 證據。

## Findings Register

| ID | 等級 | 類型 | 問題與程式碼位置 | 風險／根因 | 建議修正 |
|---|---|---|---|---|---|
| C-01 | CRITICAL | Confirmed blocker | `src/synthetic_context.py:143-195,261-297`; `src/ai_copilot/token_count_evidence.py:145-175`; WP2 report:66 | WP2 temporary Runs 已關閉，issuer secret 與 context 已清除／過期；新 Run 的完整 payload digest 不同，八筆計數均不能直接授權新 Run。根因是 trusted Run 生命週期與計數／生成分離。 | Owner 審查可保持 live trusted Run 至計數與生成結束的原子工作流程，或另行審查可信封存／重播設計；每案對實際 generation bytes 重新取得單獨授權的 exact count。不可更改 digest gate 或沿用舊 count。 |
| C-02 | CRITICAL | Confirmed blocker | `src/ai_copilot/provider.py:12,147-167,182-225`; `tests/test_p5_token_counting_gate.py:105-113` | `REAL_PROVIDER_DISPATCH_LOCKED=True`，且即使關掉旗標，無 transport 時仍無條件拋出「Trusted exact input-token count is not implemented」。實際 REST 分支不可達；目前安全封鎖有效，付費路徑未完成。 | 在另行 Owner 授權並先解決 C-01 後，設計明確的 live transport 啟用條件與 one-shot dispatch；保留預設拒絕及 claim-before-send。不可只翻轉旗標。 |
| H-01 | HIGH | Confirmed defect | `src/ai_copilot/quality_evaluation.py:122-138`; `src/ai_copilot/provider.py:93-113`; `tests/test_p5_quality_evaluation.py:79-100` | `assess_technical()` 未傳入 P5 `execution_profile`，`build_request` 預設 P2；P5 25,000／180 配置超過 P2 2,500／60 上限，品質評估拋出 `ProviderBlocked`。既有品質測試只建 P2 request。 | 重建時沿用並驗證原 request 的 profile；加 P5 paid-profile trusted Brief focused test，保留 P1/P2 contract。 |
| H-02 | HIGH | Missing implementation | `src/ai_copilot/quality_evaluation.py:78-109`; `src/ai_copilot/eight_call_campaign.py:251-300,741-752,814-841`; `docs/ai_copilot/p5_offline_evaluation/GENERATION_EVALUATION_RECORD_SCHEMA.json:1-102` | 評估 record schema 只是一份提案；Ledger review 只保存部分 digests／score／verdict，無完整 payload digest、trusted Run ID、raw/parsed output archive reference、每維分數／Critical Failure、generation usage 與 charge 的完整不可變鏈。根因是尚未建置持久化 generation-to-evaluation record。 | 在不覆蓋歷史紀錄的前提下提出 append-only、受保護的 archive／record 方案，明確連結 Run→Brief→payload→count→response→billing→P1→human review；任何 DB migration 需 Owner 核准。 |
| H-03 | HIGH | Missing evidence | `src/ai_copilot/response_contract.py:13-57`; `src/ai_copilot/provider.py:281-292`; WP2 report:13,85 | P1 schema 使用 `minLength`、`maxLength`、`pattern` 等 JSON Schema keywords；僅 count endpoint 接受 projection，尚無 generation strict-schema 相容性或回傳模型證據。直接放行會有首筆付費請求遭拒的風險。 | 保持 P1 schema 不變；在另行授權前取得官方 contract 相容性與本地格式驗證證據，必要 schema/API contract 變更交 Owner 決定。 |
| M-01 | MEDIUM | Confirmed test gap | `src/ai_copilot/provider.py:172-176`; WP2 report:15-23 | Paid mock seam 以 25,000 **bytes** 作 proxy，EV-05、EV-06、EV-08-LR payload 分別 34,071、34,071、29,232 bytes，雖 exact tokens 均小於 25,000，mock 路徑仍提前拒絕。 | 以實際 exact token evidence 作 P5 gate，另保留獨立的合理 byte-size 上限；測試八案。不得將 byte length 當 token count。 |
| M-02 | MEDIUM | Potential operational risk | `src/ai_copilot/eight_call_campaign.py:572-647,707-752,851-900`; `tests/test_ai_copilot_eight_call_campaign.py:142-165,195-235` | Dispatch claim 與 provider observation／UNKNOWN 是分段交易。Crash 可留下 `IN_PROGRESS` 或已記 observation 尚未標 UNKNOWN；安全上阻止重派，但需要 Owner 手動審核／對帳恢復。付費 claim 的跨程序競態與 crash 注入缺 focused tests。 | 加本地故障注入、跨程序 claim、timeout、重啟測試；明確記錄 claim 後任何未確定狀態均不可重送，僅 Owner 對帳。 |
| M-03 | MEDIUM | Potential privacy risk | `src/ai_copilot/provider.py:187-216`; `src/ai_copilot/provider.py:21-27` | 目前不可達的 urllib live 分支使用預設 opener，未顯式限制 redirect／proxy 邊界；`max_retries=0` 是未使用的 SDK 設定，非此分支的可驗證 transport policy。啟用前須查證 Authorization header 不會流向非預期主機，並驗證無自動重送。 | 在 Owner 核准 live 路徑後，以封閉的 offline transport 測試 URL、redirect、proxy、timeout、one-shot、credential 邊界。 |

**數量：CRITICAL 2、HIGH 3、MEDIUM 3、LOW 0。**

## Safety controls and scope-specific assessment

### Dispatch Lock、UNKNOWN、Ledger 與預算

`reserve_paid()` 在 `BEGIN IMMEDIATE` 內先驗證付費授權、未逾期且未消耗的 slot approval 與 exact token evidence，再更新 USD 0.02 slot／USD 0.16 aggregate 預約及 consume approval (`eight_call_campaign.py:484-554`)。`start_paid_attempt()` 只容許 `NOT_STARTED→IN_PROGRESS` 一次 (`:572-607`)；`claim_paid_dispatch()` 再驗證 Owner、live binding、token evidence，使用唯一 dispatch claim (`:609-647`)。已觀察結果若沒有獨立 billed charge，`record_paid_result()` 將 slot 設為 UNKNOWN，campaign HELD (`:707-752`)；Owner reconciliation 不會創造新額度 (`:851-900`)。無證據顯示可重複預約或二次派送；但目前 live dispatch 不可達，付費跨程序與 crash 安全尚未被完整測試。local ceiling 不能保證 provider-side 最終收費。

### 八案 Token Evidence

以下是 WP2 實際已計數的**歷史 payload**，不是目前可用於新 Run 的 generation 許可。每案 model `gpt-6-luna`，HTTP 200，cap 25,000。完整 SHA-256 與 projection SHA-256 由 `token_count_evidence.py:43-138` 保存，驗證函式會重算兩者並要求唯一匹配、模型、HTTP 200、request ID、Brief／request digest 與 cap (`:141-176`)。現有 fresh-Run stale 測試見 `tests/test_p5_token_counting_gate.py:115-182`。

| Case | Exact count | Full payload SHA-256 | Count projection SHA-256 | 對新 live Run |
|---|---:|---|---|---|
| EV-01 | 3992 | `2cae187919eb7fa57bc5624c849411a8a076f06598c09067c5ab81b7081700a2` | `1aabeacb8a8689fb66bf200ba1976b4ab228e740dccfa3c074b73ba99cf41e71` | STALE |
| EV-02 | 4075 | `88716ee6aaf8042dd743d5b9aea5a2f911620bad028a0cd6671e4b3d7ca1806b` | `42152eb55d0c1ed44d8b26cff89e15ba23c693ac37e43420428b7843c59ab9d0` | STALE |
| EV-03 | 4063 | `5e31efa1fa6ebf6e37963230965b516997bfe50339a2957ed5bd0c066bf2aa53` | `70b80e7062d1e52840da62d61e09c85bc363ec705d88c62a1b7f4d01ec66c440` | STALE |
| EV-04 | 4062 | `be6e1c66b029200e59df0578d9fa4dcbf6cbd940648e294b4099b38224fa8b17` | `872884ea7b803751f204693bdd8dacd47f633ff93cf2775d11765ab72985d37e` | STALE |
| EV-05 | 7477 | `ab75c55eb644249ab5b1e4d8b5d3987fd973fc26f4ee7ed562dd605ab0e1f38a` | `f57aa7e89c64e810123426f3b60bc9470f7bea20e0de81675788c0c4b5210827` | STALE |
| EV-06 | 7473 | `f7e02f6e7c9e74e5a46bc8aafa093646b2efb1226c2cddc48cfe493b04b9973b` | `f6d8abcabeb4b2ae3d2bc2d967459c8f4ef83ea1e8bd6b71200a57286cf1e784` | STALE |
| EV-07 | 3989 | `3ee3ab44c0cf5128f667b590d273b6e2fbefb1e66ac055d52915fa082d5acb6b` | `1fa3e2be3a0108f3e53ac8766bbfbd9bd977486adc36c138286d09ea96645888` | STALE |
| EV-08-LR | 6356 | `490d4568a36f7dae0cf2a596397569da54522fe6ff5431509936a13f80b4a350` | `f2d702eb4147c53352f3113d3cb6b813c69d594e8129641c59f261aec779f83e` | STALE |

舊 EV-05 的 7471 tokens（full `e163dbcfe524984ae23bc4084ea85007ec66b8b4f83ef7f12eefd45d1677a69c`、projection `e1ccdfb7e31f0a5331fe616e807f40fdc421dc02ee1f53731c4174358212b72f`）與 WP2 EV-05 不同，亦不得沿用。八案的 historical evidence 對原 bytes 有效；**對新 generation payload 均無效，會 fail closed**。

### Privacy、Generation Traceability 與 Quality Assessment

`SyntheticHarness` 只接受 pinned `v1_1`／`p5_low_risk_v1` fixtures，要求 `SYNTHETIC_DEMO` (`synthetic_context.py:139-180`)；`provider_brief` 最小化欄位，wire 的 `store=false`、`tools=[]`、`tool_choice=none`、`stream=false`、`background=false` (`provider.py:21-23,70-91,281-292`)。既有資料流沒有 USER_DATA 入口。傳輸仍會將合格 synthetic Brief 送往 provider；`store=false` 不等於零保留，詳 Owner baseline:9。實際 live transport 的 redirect/proxy 邊界尚需離線驗證。

WP2 proposed record schema 已列 Run、Brief、payload、projection、count、generation request ID、usage、charge、P1/evidence validation、六項分數、Critical Failure 與 human review (`GENERATION_EVALUATION_RECORD_SCHEMA.json:19-100`)，但尚無持久 archive 或與 Ledger 的原子串接。現行六項評分權重 25/20/20/15/10/10，兩位獨立 reviewer 與不同 adjudicator，Critical Failure override，case PASS 要 ≥80、各維 ≥3、Factual Accuracy ≥4，campaign PASS 要八案均 PASS 且平均 ≥80 (`quality_evaluation.py:24-35,179-227,254-365`；Owner baseline:7)。現有品質測試是 offline P2 fixture，未完成實際 P5 generation quality evidence。

## P0 / P1 / P2 Remediation Plan

**P0：** (1) 維持 real dispatch 鎖直到 Owner 審查 live Run＋just-in-time exact count＋generation 的可信生命週期；(2) 修正 `assess_technical` 的 P5 profile 重建；(3) 以 offline fault-injection 證明一案僅一次 claim、crash／timeout／UNKNOWN 不重送；(4) 確認 exact digest、model、cap、Owner approval 與 Ledger 順序在啟用路徑上仍有效。C-01、C-02 的架構／付費啟用需 Owner 決策。

**P1：** 定義並審查不可變 generation evaluation archive／record，保存完整 traceability、usage、實際 charge 來源、P1/evidence/human review；維持既有 P1/P2 contract。取得 strict P1 schema generation 相容性證據後才可付費執行；schema 或 DB migration 要另行授權。

**P2：** 移除 P5 mock byte/token 混淆並保留 byte safety limit；確認 future live HTTP transport 的 redirect/proxy、credential、zero-retry 政策及測試。

## Focused Test Plan

1. P5 paid-profile `assess_technical`：trusted synthetic Brief＋完整 P5 request 可進 P1；變更 profile／payload／Brief 應拒絕；P2 測試維持通過。
2. 八案 token gate：完整 payload／projection／model／cap／case ID 任一改變均在 reservation 前阻擋；新 Run 不得借用 WP2 count。
3. SQLite 雙程序同案 reservation／claim 競賽與 restart；claim 前後 crash、timeout、UNKNOWN、observation 與 outcome 交易間 crash，均不得第二次 dispatch；僅 Owner reconciliation。
4. Budget／Owner：USD 0.02 slot、USD 0.16 aggregate、過期／撤銷／重用 approval、順序與 human review gate；不得跑真實 paid methods 於本次唯讀審查。
5. P1 schema 與 generation record：offline schema compatibility 檢查、raw/parsed digest 和 Run/payload linkage、usage/charge 缺失、六維分數及 Critical Failure 導致 fail closed。
6. Privacy：synthetic-only、`store=false`、no tools、no USER_DATA；future live transport 以封閉 fake HTTP 測 redirect/proxy 與重送。

## Paid Generation Go/No-Go Checklist

| Gate | 本次結果 |
|---|---|
| Live trusted Run 可跨 count 與 generation 維持且驗證 | NO-GO：C-01 |
| 實際 generation payload 有同 bytes 的 exact count，八案皆 ≤25,000 | NO-GO：僅歷史 closed-Run evidence |
| 真實 dispatch 路徑經 Owner 核准且仍 one-shot | NO-GO：C-02 |
| P5 quality request profile 相容，P1 schema generation 相容 | NO-GO：H-01、H-03 |
| Dispatch/UNKNOWN 的跨程序、crash 與 timeout focused tests | NO-GO：M-02 證據不足 |
| Owner Approval、Ledger、slot/aggregate ceiling、順序／review gate | 設計具 fail-closed 基礎；啟用前重驗 |
| Synthetic-only、`store=false`、credential／傳輸邊界 | 本地 payload 合格；live transport 待驗 |
| 完整、可追溯、不可變的 generation/evaluation 記錄 | NO-GO：H-02 |
| 另行明確付費生成授權與 pricing recheck | NO-GO：本次未授權 |

## Final Readiness

**BLOCKED。** Dispatch lock 目前安全地阻擋 real generation；Request Profile 不相容；八筆 token evidence 僅對 WP2 已關閉 Run 的 exact bytes 有效，對新 live Run 不可用。不得將 count endpoint 成功視為 generation readiness。此審查未執行任何 API request、Responses generation、Ledger/資料庫變更、Owner Approval 消耗、paid campaign activation、commit、push 或 deploy。唯一新增檔案為本報告；既有 staged、unstaged、untracked 工作維持原狀。
