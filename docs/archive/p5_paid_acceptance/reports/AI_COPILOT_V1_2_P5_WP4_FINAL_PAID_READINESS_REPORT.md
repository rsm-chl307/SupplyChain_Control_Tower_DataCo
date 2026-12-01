# P5 WP4 — Final Paid Readiness Workflow

**日期：** 2026-11-23 UTC  
**最終狀態：BLOCKED。** 本報告整合 WP4.3 本地安全 gate、WP4.4 八案 fresh token counting 計畫及 WP4.5 Go/No-Go review。本 prompt **未授權** Input Token Count API；本輪沒有 count 或 Responses Generation 請求，也沒有啟用 paid campaign。若現在建立 fresh Runs，其 trusted Context 會在 300 秒後失效且 harness 關閉會刪除 Run，無法作為未來另行授權 generation 的證據；因此不產生易失效的「待用」Runs 或 digests。

## Executive Summary

檢查目前 repo 的 `eight_call_campaign.py`、`provider.py`、`token_count_evidence.py`、`evaluation_archive.py`、`synthetic_context.py`、P1/quality 模組、八案 corpus、Owner baseline，以及 WP3、WP4、WP4.1、WP4.2 報告。現有 Ledger 已具備單次 reservation/attempt/claim、順序、人審、USD 0.02 slot／USD 0.16 aggregate **本地預約**與 UNKNOWN hold；WP4.1 的 Fake Transport、crash/restart 測試及 WP4.2 的 archive 6-test integration 均通過。Request Profile mismatch 已於 WP4 修復。

仍有三個實質 go/no-go 阻塞：**(1)** WP2 counted Runs 已關閉，八筆歷史 count 均不能沿用於 fresh payload；**(2)** real provider 仍有兩層 hard lock，且尚未有強制每次派送都完成 archive 寫入的 live 工作流程；**(3)** count endpoint 成功不能證明現行 P1 strict JSON Schema 的 generation 相容性。這些不是增加離線測試數量即可消除的缺口。Real Provider 依本次要求保持 Locked。

## Phase 1 — Minimal Safety Gate

| 要求 | 實際程式碼與測試證據 | 判定 |
|---|---|---|
| Single process、Sequential | `eight_call_campaign.py:517-529` 只容許 EV-01→EV-08-LR，前案需 accounted 且 reviewed；`BEGIN IMMEDIATE` 與唯一鍵保護跨程序重複 reservation。Single-process 是待核准執行環境限制，目前沒有專用 PID lock 或 paid orchestrator。 | **PARTIAL**：順序 gate 存在；單程序執行流程未落地 |
| 每 Case 最多一次派送、零自動 retry | `start_paid_attempt()` 只接受 `NOT_STARTED`；`claim_paid_dispatch()` 使用唯一 `dispatch_claims` 且在 transport 前消耗。WP4.1 Fake Transport 四線程測試僅 1 次提交、restart 後 0 次重送；real path 仍鎖住。 | **PASS**（本地／Fake 範圍） |
| USD 0.02／USD 0.16 | Owner policy 固定 `20000`/`160000` micro-USD，`reserve_paid()` 在同一 transaction 先驗 count/approval，再增額且檢查 aggregate ceiling。隔離 Ledger budget 測試已於 WP4.1 通過。**本地預約不是 provider-side 硬收費上限**；實際 charge 缺失時保持 UNKNOWN／HELD。 | **PASS**（本地預約）；實際價格與供應商收費待驗 |
| Timeout／UNKNOWN 立即停止、Owner reconciliation | `record_paid_result()` 無獨立 charge 時一律 UNKNOWN；`_record_outcome()` 設 `HELD`，後續 reservation 被擋；`reconcile_paid_unknown()` 要 Owner 鑑別與 usage/charge 證據。WP4.1 fake timeout/restart 測試已通過。 | **PASS**（本地／Fake 範圍） |
| 每次生成保存 Response、Usage、Charge、Evaluation Archive | WP4.2 `GenerationEvaluationArchive` 可分階段、append-only 保存 raw/parsed response、usage、charge/source、P1/evidence/human review；6/6 integration 通過。**目前 archive API 尚未由 paid dispatch 強制呼叫**。Charge 通常要待 Owner billing reconciliation，UNKNOWN 時用 `null`，Evaluation 不能提前標 COMPLETE。 | **PARTIAL**：持久化能力已實作；每次 live 派送的強制接線未驗證 |
| P1 Strict Schema／Evidence／Ledger | `assess_technical()` 已保留 P5 profile，會重建 request 並驗證 pinned case/source refs；archive 在 evaluation 階段再次執行 P1/evidence validation。現有 P1/P2/P3 contract 未改。 | **PASS**（本地 synthetic）；live API schema 相容未驗 |
| Real Provider 預設 Locked | `provider.py:12,164-167`：`REAL_PROVIDER_DISPATCH_LOCKED=True`；即使更改 flag，無 transport 分支仍被第二 guard 擋住。本輪只補跑 `test_owner_configuration_and_real_dispatch_block`，**1 passed、0 failed**。 | **PASS**（安全 default-deny），亦是 paid go/no-go 阻塞 |

**Phase 1 結論：PARTIAL。** 目前不應新增 paid execution code 或解除 lock 來使測試變綠。依 repo `AGENTS.md`，可信 Run 跨階段生命週期、live dispatch／archive 強制接線及安全政策需要具體 Owner 審查。現有風險的最小方案見下方 Outstanding decisions。

## Phase 2 — Eight-Case Fresh Token Counting Status and Plan

**本輪狀態：NOT STARTED；Input Token Count requests 0／8；fresh Runs 0／8；新 digests 0／8；可用 fresh exact counts 0／8。** WP2 的八筆歷史計數對當時 exact bytes 有效，但其 Runs 已關閉，不能移作此輪證據。`SyntheticHarness.issue()` 的 Context 約 300 秒後過期 (`synthetic_context.py:261-297`)，`close()` 會清除 issuer 與臨時 Run (`:191-195`)。先計數、等待另一輪 Owner 審查、再以新 Run 生成，會造成 digest mismatch；此問題必須在任何 count request 前解決。

| 順序 | Case | Pinned synthetic source／場景 | 本輪 fresh Run／payload／count | 特殊準備 |
|---:|---|---|---|---|
| 1 | EV-01 | `examples/planning/synthetic_demo/`／Baseline | NOT STARTED／—／— | capacity bottleneck evidence |
| 2 | EV-02 | 同 fixture／Demand_Surge | NOT STARTED／—／— | demand surge evidence |
| 3 | EV-03 | 同 fixture／Capacity_Disruption | NOT STARTED／—／— | capacity disruption evidence |
| 4 | EV-04 | 同 fixture／Combined_Stress | NOT STARTED／—／— | inventory shortage evidence |
| 5 | EV-05 | 同 fixture／Baseline | NOT STARTED／—／— | 同 Run Baseline vs Demand_Surge comparison；不得沿用舊 7471 或 WP2 7477 |
| 6 | EV-06 | 同 fixture／Baseline | NOT STARTED／—／— | 同 Run comparison、priority/trade-off evidence |
| 7 | EV-07 | 同 fixture／Baseline | NOT STARTED／—／— | conflicting-signal evidence |
| 8 | EV-08-LR | `tests/fixtures/p5_low_risk_v1/`／Baseline | NOT STARTED／—／— | independent low-risk fixture／restraint evidence |

### 授權後的逐案程序（尚未執行）

1. **先決條件：** Owner 核准可信 live Run 跨 count→generation 的生命週期方案；確認 P1 generation schema 相容性處理方式。若只批准 count 而無可保留的 live Run，計數結果將再次無法供後續付費 generation 使用，應停止而非浪費請求。
2. 依 pinned `cases.v2.json`，每次只準備**一案**。由官方 `SyntheticHarness` 建 fresh `SYNTHETIC_DEMO` Run，保持 issuer/context live；用 `prepare_brief` 和原 P5 paid-profile `build_request`。EV-05/06 用既定同 Run comparison。驗證 manifest、artifact hashes、fixture、Scenario、Brief/evidence refs、model `gpt-6-luna`，無 USER_DATA。
3. `OpenAIResponsesAdapter.call_arguments()` 產生完整 generation body，依既定 canonical JSON 算完整 payload SHA-256、`COUNT_FIELDS` projection SHA-256 與 byte length；兩次本地序列化一致且在請求前重新驗 digest。Byte length 不是 token count；不得更改 P1 schema、tools、instructions 或其他 payload 欄位使請求通過。
4. **取得額外明確授權後**，對該案 exact projection 最多送一次 `POST /v1/responses/input_tokens`；八案依序、絕不併發、零 retry。不得呼叫 `/v1/responses` 或其他 API。HTTP 錯誤、timeout、結果含糊或 token 超過 25,000 時，記錄 FAILED／UNKNOWN 並停止全部序列；不自動重送。
5. 每筆成功記錄 case、live Run／Brief、model、完整與 projection digests、payload bytes、HTTP status、request ID、`input_tokens`、timestamp、實際回傳的 usage/cost 欄位（若無則 `null`），加入 trusted case-specific evidence。`reserve_paid()` 與 archive 的 paid gate 必須對**相同** generation bytes 重算並驗證；任何變動都使 count 失效。

**所需 Owner 授權：** 在 Phase 1 blockers 解決後，另行授權至多八個、逐案、序列執行、各一請求、零 retry 的 Input Token Count API calls；明定 payload digests／Run 保留方案與異常立即停止。此報告沒有提供該授權。更晚的 Responses Generation 需要**再次獨立**授權。

## Phase 3 — Final Paid Readiness Go / No-Go Checklist

| Gate | 本輪判定 |
|---|---|
| 八個 fresh trusted Runs、Brief 與 exact token evidence | **NO-GO**：0／8；歷史 WP2 evidence 不可沿用 |
| Full payload／projection digest 與實際 generation request 相同 | **NO-GO**：尚無 fresh bytes；跨授權階段 Run 會過期 |
| 單程序、嚴格順序、one-use dispatch、zero retry | 本地 Ledger／Fake tests 有證據；paid operational workflow 未落地 |
| USD 0.02 slot／USD 0.16 total | 本地預約 gate 有證據；實際 provider 價格／收費無法在本輪驗證或保證 |
| Timeout／UNKNOWN stop 與 Owner reconciliation | 本地／Fake tests 有證據；live path 未執行 |
| Evaluation Archive 保存／讀回完整紀錄 | WP4.2 synthetic integration **6/6 PASS**；paid dispatch 強制接線未完成 |
| P1 strict schema／evidence validation | 本地 synthetic **PASS**；generation API schema 相容性未證明 |
| Usage／Charge 來源與 human review | Archive 使用 Ledger／Owner 對帳來源，缺失以 `null` 表示；live 結果尚無 |
| Real Provider dispatch lock | **LOCKED**；本輪 focused test 1/1 PASS；不得自行解除 |
| 獨立 Owner Paid Generation authorization | **NO-GO**：本輪未授權 |

**Phase 3 判定：NO-GO／BLOCKED。** Phase 2 未啟動且三項核心阻塞仍存在，不能把本地安全測試或 WP2 歷史 count 當成 paid generation readiness。

## Tests, changes and Git status

- **本輪新執行：** `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_p5_paid_readiness_adapter.OwnerPolicyAdapterTests.test_owner_configuration_and_real_dispatch_block` → **1 passed、0 failed**；只用 synthetic Brief 與 fake key 字串，無網路能力。
- **沿用既有結果：** WP4.1 最小離線安全測試 **11/11 PASS**（Fake claim、timeout/restart/UNKNOWN、隔離 Ledger、record schema）；WP4.2 archive integration **6/6 PASS**，其後新增的 Ledger reference check 已另以受影響的完整鏈 focused test **1/1 PASS**；WP4 的 synthetic P5 子集合 **21/21 PASS**。本輪未修改 Provider／Ledger／archive／P1 code，故不重跑完整測試。**Fresh Run／新 Token Evidence 測試未執行**，因本輪不建立可供未來使用的 live Runs，也未獲 count API 授權。
- **本輪修改檔案：** 無既有 source、tests、configuration、Ledger 或 database 修改。**新增檔案：** 本報告。Git status 前後差異只有本報告為新的 untracked 檔案；既有 staged、unstaged、untracked 工作均保留。

## Outstanding decisions and remaining blockers

1. **可信 Run 生命週期（WP3 C-01）：** Owner 需選擇可驗證的 live count→generation 同 Run 流程，或先核准保留／重播 trusted Run 的架構。現行「先八案 count、之後另行審查生成」與 300 秒 Context 壽命不相容；未解決前不應送新 count requests。
2. **強制 archive 接線與 real dispatch（C-02／WP4.2 限制）：** Owner 需審查最小 single-process paid orchestrator：每案一次 claim→send→記錄 provider observation／UNKNOWN→append raw archive；billing 對帳後才 append evaluation；archive 失敗保留 HELD／UNKNOWN，絕不重派。Real Provider 預設保持 Locked，任何解鎖需另行授權與測試。不得只翻轉 flag。
3. **P1 generation schema 相容性（H-03）：** 現有 `minLength`、`maxLength`、`pattern` 等 strict schema 關鍵字尚無 live generation 相容性證據。不得用 count endpoint 成功推論生成可用；若需要改 P1/API contract，先取得 Owner 核准。
4. **實際價格與超額風險：** 需在未來 paid authorization 前重新核對模型價格與 output/reasoning 收費。Ledger 只保障本地預約和超額後停止，不能保證 provider-side charge 永不超過 USD 0.02。
5. **測試剩餘：** 完整八案 fake paid path 因 EV-05/06/08-LR 的 25,000-byte mock proxy 會先拒絕；跨程序 paid claim、真實 transport redirect/proxy 與受授權的 generation schema 相容性仍未驗證。這些不宜以放寬 token cap 方式處理。

## Safety confirmation

本輪 **0** OpenAI Input Token Count requests、**0** Responses Generation requests、**0** 其他 API/network requests；沒有檢查或輸出 `OPENAI_API_KEY`，沒有 USER_DATA、paid campaign activation、正式 Owner Approval 消耗、正式 Ledger reservation/mutation、database migration、real provider 解鎖、commit、push 或 deploy。完成本報告後停止，等待 Owner 審查；不進入 Paid Generation。
