# Phase 3 — WP2 前 Reference / Candidate Comparison 架構對齊

日期：2026-11-18。範圍：唯讀檢查與介面建議；僅新增本報告，未實作 WP2–WP4。

**建議：在既有 published artifacts 與 KPI／risk helpers 上加一個小型、純函式的比較介面。兩側明確選擇 run + scenario，固定 cohort，按 metric grain 比較，回傳數值、可比性與證據定位。無須新 simulation engine 或重設現有資料流程。** USER_DATA、SYNTHETIC_DEMO 沿用同一 sequential_v1 流程；legacy independent-week 不直接混入。

證據限制：repository 找到 WP1 實作、測試與 journal 的 WP2–WP4 研究摘要，但未找到三份獨立 Subagent findings 全文。本報告對齊可查證的程式與摘要，不宣稱已逐項審閱未提供的研究全文。`docs/improvement_program/work_packages/WP2–WP4` 是歷史 Route B 工作包，不等同本次 Phase 3 編號；本報告不據此擴大範圍。以下契約與限制均為待採納設計，並非已實作或新增 business-rule freeze。

## 1. 建議的共同比較介面

概念介面即可，無須先建立 framework：

```python
compare_published_results(reference, candidate, scope) -> ComparisonResult
```

- `reference`、`candidate`：各自持有已驗證 manifest 與獨立 tables bundle；明確指定 `(Run_ID, Scenario)`，不依 Scenario 名稱或第一列猜測 reference。
- `scope`：指定共同 product universe、cohort、plant、完整規劃 horizon、metric IDs 與輸出 grain。兩側使用相同 scope；缺資料不能自動補零或默默取交集。
- `ComparisonResult`：`context`、`cohort_membership`、`metrics`、`evidence_refs` 四部分。各表保持原生粒度，不建立 allocation × ledger × receipts 大寬表。
- 邊界：loader 做 I/O／hash／schema 檢查；比較 helper 只讀 DataFrame、檢查可比性、呼叫既有彙總及計算 candidate − reference；UI 只呈現與下載。

**WP1 可重用，但不是完整 comparison API：**

| 現有能力 | WP2 使用方式／限制 |
| --- | --- |
| `load_sequential_outputs(..., include_evidence=True)` | 兩側各載入一次；重用 published gate、path/hash、run/schema、ID 字串與合法空 receipts 處理 |
| `investigation_views(...)` | 對兩側分別呼叫，供比較結果 drill-down；仍為單一 product × plant × week，不擴成 cohort 聚合器 |
| `filter_investigation_evidence(...)` | 重用單點證據篩選；performance 固定選 plant-week，因此不可直接拿來選 horizon KPI |
| `investigation_evidence_csv(...)` | 重用逐表 native evidence 匯出；比較匯出另加 side、comparison ID、雙側身分與 scope，保留既有 Investigation_* 欄位意義 |
| `investigation_source_status(...)` | 分別提供原始來源可用性／hash 狀態；來源消失不使完整 published evidence 自動失效 |

## 2. 最小資料欄位

不修改既有 CSV schema；先用一個 context dict 與小型 DataFrames 表達。

| 結構 | 必要欄位 |
| --- | --- |
| Comparison context | `Comparison_ID`, `Comparison_Schema_Version`; reference／candidate 各自的 `Run_ID`, `Scenario`, `Schema_Version`, manifest 路徑與 SHA256、`Data_Mode`, `Backlog_Policy`; scope 與可比性檢查結果 |
| Scope | 明確的 product universe IDs、plant IDs、horizon 起迄／週曆、`Cohort_ID`、cohort basis、requested metric IDs／grain；ID 保留字串，不以名稱連接 |
| Cohort membership | `Cohort_ID`, `Product Card Id`, reference `Planning_Priority`, candidate priority、成員／補集標記；缺少或 priority 改變須可見 |
| Metric row | `Comparison_ID`, `Cohort_ID`, `Metric_ID`, definition/version reference、`Aggregation_Level`、適用的 `Plant_ID`／`Order_Date`、`Unit`, `Fulfillment_Basis`, reference/candidate values、兩側 numerator/denominator（比率必填）、`Delta`, `Delta_Unit`, `Comparability_Status`, `Reason` |
| Evidence reference | side、`Run_ID`, `Scenario`, artifact 名稱／path／SHA256、native grain 與 key/filter、source/provenance reference；derived metric 列出使用的來源 artifacts／helper |

無意義的 grain 欄位用 null，不用「All」偽裝成真實 ID。值不存在或 denominator=0 保留 N/A 與原因；delta 亦為 N/A，不轉成零。`Delta = candidate − reference`；率差輸出為 percentage points，quantity/workload 保留原單位。MVP 不需要相對百分比變化或綜合分數。

## 3. Metric aggregation rules

比較前必須相同 metric 定義、輸出 grain、cohort、horizon、週曆及相容單位。四種既有 performance grain 分開選取：Scenario、Scenario × Plant、Scenario × Week、Scenario × Plant × Week；不可混合加總或重複計數。

| 指標 | 安全聚合與比較規則 |
| --- | --- |
| Demand／production／receipts／lost sales | 在 allocation 原生 product × plant × week 上加總 flows；確認 quantity unit 一致。`Current_Unfulfilled_Qty` 跨週加總表示同週未履行量，不代表期末 backlog 或永久損失 |
| 週服務率 | `Fulfilled_Current_Qty / Scenario_Qualified_Demand`；basis=`CURRENT_WEEK_COHORT`。不可加入本週補交的前週 backlog |
| Horizon 服務率 | `(Σ Fulfilled_Current_Qty + Σ Fulfilled_Horizon_Backlog_Qty) / Σ Scenario_Qualified_Demand`；basis=`HORIZON_ORIGIN_COHORT`，排除 opening-origin fulfillment |
| Production coverage | `Σ Internal_Production_Qty / Σ Required_Production_Qty`；不可平均各產品／週的 rates，也不可用來替代客戶服務率 |
| Ending inventory／backlog | 每個 plant-product 取共同 horizon 終點的 stock，再跨產品加總；保留 opening-origin 與 horizon-origin backlog 區分。禁止跨週加總 stock，禁止以最後「有資料」的週掩蓋缺少終點 |
| Workload／utilization | 全廠容量只從唯一 Scenario × Plant × Week pools 取值；utilization 使用 Σ allocated workload / Σ available capacity。cohort allocated/unmet workload 來自該 cohort 的 allocation rows；不把全廠 utilization 當 cohort 自有 utilization |
| Bottleneck plant-weeks | 從 unique pools 計數 `Workload_Shortage`；不是 product shortages 數。滿載本身不等於 shortage |

補充限制：

- Rates 用合計 numerator／denominator 重算，0/0 沿用 N/A；絕不平均百分比。現有全體 performance rows 優先直接使用；cohort 結果重用 `product_risk_ranking` 的 horizon 聚合及其 flow components，不另寫服務公式。若需要擴充共用聚合，維持既有 KPI 定義、單一計算責任，WP4 不重算。
- Cohort workload 如呈現占全廠容量的比例，須明確命名為「cohort workload / shared plant capacity」，不能稱為 cohort capacity utilization；WP2 MVP 可只列 workload quantity 與獨立 pool context。
- 不同 quantity units 不相加；workload unit、factor/calibration 定義不同時，workload delta 應阻擋。版本不同先檢查實際定義／數值差異，不因名稱相同就視為等價。
- WP2 MVP horizon 指標只比較完整且相同的 run horizon。週篩選可比較既有同週 KPI／stocks；不得將 allocation 任意裁切後重算「子 horizon service」：現有 aggregate backlog attribution 無法區分裁切前後的 demand origins。

## 4. Priority cohort 與補集

**使用 planning priority，不使用 risk ranking／Top N 當固定 cohort。** 既有 engine 明定 priority 1、2、3；介面先支援顯式集合，例如 `Priority ∈ {3}`，標為「Priority 3」，不自行宣告 ABC A 或新的高優先業務門檻。

- `U`：比較 context 明確列出的共同 product universe；plant 與 horizon 範圍亦固定。先確認兩側均有完整 coverage。跨 run 有產品新增／缺失時，預設阻擋 cohort delta並列出差異；如日後支援 intersection，必須由使用者明選並揭露排除產品及各側需求。
- `C = {p ∈ U | reference Planning_Priority(p) ∈ selected_priorities}`。
- `Complement = U \ C`。三組 `ALL(U)`、`SELECTED(C)`、`COMPLEMENT(U\C)` 使用明確成員表，不按 candidate 結果重新分組。C 與補集互斥且聯集為 U；空 cohort 顯示 empty／N/A。
- Priority basis 固定 reference run/scenario，保存成員 IDs、篩選式與 basis。candidate priority 改變時仍比較相同產品，標為 priority-policy change，不稱為「同 priority 群組自然變化」。同一產品在 reference 中 priority 不一致則阻擋該分類。
- 補集相對於已宣告 U，而非所有原始資料產品；因 coverage／單位／scope 排除的產品另列，不能偷偷放進補集。

## 5. Cross-policy safeguards

目前 `calculate_sequential_kpis` 的 Baseline deltas 有同 grain、同 backlog policy gate；`scenario_risk_comparison` 會自行重算 Baseline deltas，product／plant deterioration 也會保留跨政策差值。後兩者可作觀察來源，**不能直接成為新共同比較介面的安全 gate**。

建議 per-metric status：`COMPARABLE`、`DESCRIPTIVE_ONLY`、`BLOCKED`，並附明確 reason；缺少 policy 不是「未改變」。

- 預設同 policy 比較。異 policy 時標示 `POLICY_CONTRAST: CARRY_FORWARD → LOST_SALES`（依實際方向），兩側均顯示 policy、service、terminal backlog、lost sales 與 opening state。
- 跨 policy 的相容數值只可作 descriptive side-by-side／delta；不得據 backlog 下降判定改善、產生 winner、排名或 WP4 action recommendation。LOST_SALES backlog=0 不代表需求獲得服務。
- 不合併 backlog 與 lost sales 為新 KPI，也不假設兩者互換。服務、production、workload 結果都可能因 policy 改變，只能描述，不單獨歸因需求／容量 shock。
- 初始 backlog、receipt schedule、priority、factors、capacity basis、eligibility、來源或 scenario 參數也變動時，逐項列出 differences。受影響 metric 降為 descriptive 或 blocked，不能聲稱 controlled comparison。
- Unsupported schema、ambiguous/missing reference、duplicate keys、coverage／units／metric basis 不相容：阻擋受影響 metric；run／artifact 完整性失敗則不接受該 run。禁止靠 warning 後仍輸出可信排名。

## 6. WP3 最小 Run Lineage

現有 manifest 已有 Run_ID／Schema_Version、執行時間／狀態、Configuration、Scope、Data_Mode、Input_Validation（mapping／classification／assumptions）、Source_Hashes、artifacts path／SHA256／Rows、Python／Pandas。這是基礎，但**沒有 parent linkage 與完整執行程式版本證據；不能僅靠 Run_ID 保證可重播**。

WP3 後續只需在既有 manifest 上增補可追溯資訊，無須 run database：

1. `Parent_Run_ID`／`Parent_Scenario`（原始 run 為 null），child Run_ID、來源 manifest digest、建立時間；reference 比較對象另存於 comparison context，不自動等同 parent。
2. `Execution_Mode`（source-backed 或 canonical replay）、明確 parameter patch、patch 前後有效 Configuration 與 scenario 定義；backlog/allocation policy、quantity step、horizon 必須可辨識。
3. 執行使用的完整 input artifact references／hashes：demand／coverage／eligibility、product/plant mapping／priorities／units、initial state、receipts、factors、capacity 與版本／假設；canonical replay 必須確認是否足以重建全部實際輸入，不能把 allocation 輸出直接當成新的 opening state。
4. Planner/KPI 程式 revision 或 source digest、dirty-worktree fingerprint（目前尚未 commit）、metric definition version 及現有 environment。單記 Git HEAD 無法識別未提交實作。
5. Child 自己的 validation report、publication status、output artifacts hashes；parent artifacts 保持 immutable，失敗 child 不覆寫 parent、不成為可比較 published run。

來源檔失蹤時，仍可比較已驗證的 published outputs；「可比較」與「可重新執行」是不同 capability，應分別標示。source-backed execution 與 canonical replay 的選擇仍需 WP3 明確決定，本次不實作。

## 7. WP1 compatibility 結論與 WP4 消費方式

**WP1 核心與既有 exports 不需先修改，沒有阻擋 WP2 的 engine／artifact 相容性缺口。** WP2 增加雙側 wrapper 與 comparison context 即可；單點 evidence 維持原 API。若 WP2 接用既有 Baseline comparison helpers，必須在新入口加上述 policy／grain／cohort gate；不可原樣使用其隱含 reference 或跨政策 deltas。

WP4 可直接消費 `ComparisonResult.metrics`、可比性／reason、cohort membership 與 evidence_refs，做解釋及後續已核准規則的呈現。WP4 不再計算 fulfillment、backlog、utilization 或另一套 deltas。缺少所需 metric 時回到共同比較層補充已核准定義；未核准的 action rules、門檻或成本假設不由 UI／WP4 自行發明。

## 8. 最小 WP2 實作範圍（待另行授權）

1. 先支援同一 published sequential_v1 run 內兩個顯式 scenarios；介面保留兩側 Run_ID，跨 run 僅在相容性檢查完整後開放。
2. 提供固定 U、顯式 priority 集合及補集；先做完整 horizon 的全體／產品 cohort 服務、terminal backlog、lost sales、allocated/unmet workload；共享 pool context 獨立顯示。
3. 以既有 loader、KPI outputs、product horizon helper 與 WP1 evidence helpers 完成小型純比較函式；新增 comparison context／metric／evidence export wrapper，不改 planner／inventory／allocation／KPI 公式。
4. 加上 metric-level comparability、N/A、policy contrast、雙側 lineage 與 deterministic sorting；保留兩種資料模式及現有 WP1 navigation。
5. 測試明確 reference／candidate 與方向、cohort／補集完整性、mixed grains、zero denominator、terminal stocks、pool 不重複、policy mismatch、缺週／缺產品、unit mismatch、字串 ID、證據 fan-out／非 mutation、兩種模式。沿用 normal／constrained／zero capacity／zero demand／inventory-covered fixtures 做 regression。

不含新的 simulation controls、child-run replay、WP3 lineage 寫入、WP4 recommendations／action rules、UI 全面改版、Power BI、AI 或新 dependencies。這是本次共同比較能力的最小切片，不代表未取得的 WP2 research 全文已確認全部需求。

## 本次檢查紀錄

- **Files inspected：** `AGENTS.md`；`src/planning_risk.py`、`kpi_engine.py`、`performance_manager.py`、`planning_inputs.py`、`sequential_planner.py`、`inventory_engine.py`、`run_planning.py`，並檢索 `csv_planning_inputs.py`；`dashboard/scenario_planning_app.py`；相關 `test_planning_risk.py`、`test_sequential_pipeline_upgrade.py` 內容及 dashboard tests 介面；`tmp/phase3_wp1_repository_inspection.md`；project journal、developer notes、stage_4_design_proposal、ai_agent_implementation_spec，以及歷史 improvement-program 索引／相關段落。
- **Files changed：** 無既有檔案變更。
- **Files created／Outputs generated：** 僅本報告 `tmp/phase3_comparison_architecture_alignment_2026-11-18.md`。
- **Checks performed／Results：** 以 `python -B` 標準函式庫唯讀核對以下兩個既有 runs，各 12 artifacts 的 SHA256、Rows、Run_ID／Schema_Version，以及 allocation／pool keys 唯一性；全數通過。確認四種 KPI grains 與 policy 欄位存在。`git diff --check` 通過。
  - USER_DATA：`tmp/user_data_acceptance_2026-11-17/runs/sequential_20261117T133913_e22d0f430e98/`
  - SYNTHETIC_DEMO：`tmp/planning_source_runs/sequential_20261117T130829_37d2418290d1/`
- **Tests：** 本次未重跑 full suite／AppTest，避免唯讀 review 建立新 runs；181 passed 是使用者狀態及 journal 記錄，並非本次重測結果。
- **Known issues：** 未找到 WP2–WP4 獨立 findings 全文；現有 source-backed／replay 選擇、simulation controls 與 action rules 仍未決。現有工作樹已含 WP1 與 caches／tmp 變動，全部保留；無 commit／push。
