# Phase 3 — WP1 Root Cause Investigation：Repository Inspection

檢查日期：2026-11-18。實際 HEAD：`4b6c84d99173f2472de7a973c1ca98c3a4b15ec2`。

結論：現有 `sequential_v1` 輸出足以支援 WP1 的觀察型調查。最小方案是延伸 Phase 2 的 Risk Drivers 與既有 drill-down，串接產品、工廠、週次及來源證據；不需要修改規劃引擎、allocation、inventory 或 KPI 公式，也不需要新增輸出 schema 或風險分數。

本報告中的 WP1 指本次 Phase 3 Root Cause Investigation，不是歷史 Route B 文件中的 WP1 validation。尚未實作，等待核准。

## 1. 現有資料流與相關檔案

```text
USER_DATA / SYNTHETIC_DEMO CSV + configuration
  → csv_planning_inputs.load_csv_planning_inputs
  → CanonicalPlanningInputs
  → generate_sequential_scenarios
  → simulate_sequential
      → allocate_workload
      → transition_inventory
  → validate_sequential_results
  → calculate_sequential_kpis
  → run_sequential_planning 發布 12 個 CSV + run_manifest.json
  → dashboard.load_sequential_outputs
  → planning_risk 的彙總與觀察訊號
  → Streamlit Planning Risk Summary
```

主要檔案及責任：

| 檔案 | 與 WP1 的關係 |
| --- | --- |
| `src/csv_planning_inputs.py` | 兩種資料模式、欄位對應、資格判定、來源分類與假設紀錄 |
| `src/demand_preparation.py` | 訂單明細資格 ledger、週需求與 coverage |
| `src/planning_inputs.py` | canonical bundle、business keys 與資料檢查 |
| `src/scenario_generator.py` | 保留原始需求，產生 scenario demand 與 capacity shock |
| `src/sequential_planner.py` | 逐 Scenario × Plant × Week 配置及連續狀態 |
| `src/allocation_engine.py` | 生產配置、workload debit、配置順序與逐筆剩餘容量 |
| `src/inventory_engine.py` | 庫存、receipt、backlog、fulfillment 與 lost sales 轉移 |
| `src/sequential_validator.py` | 發布前獨立驗證入口 |
| `src/kpi_engine.py` | 既有服務、production coverage 與 capacity utilization 定義 |
| `src/run_planning.py` | orchestration、來源 hash、artifact hash 與發布狀態 |
| `src/planning_risk.py` | `product_risk_ranking`、`plant_bottleneck_summary`、`risk_driver_details` 與 scenario comparison |
| `dashboard/scenario_planning_app.py` | run 載入、Phase 2 UI、既有下載及假設檢視 |

Phase 2 已提供產品彙總、工廠每週容量、產品 workload contributor、產品逐週風險訊號與同池 allocation peers。現有 peers 表自動挑出一個 unmet workload 較大的週次；使用者尚不能在同一調查流程自由選擇 Plant × Product × Week。

`load_sequential_outputs` 驗證 manifest 狀態、所有 artifact 路徑及 SHA256，但目前只將 performance、allocation、pools、scenario 四個表載入記憶體；其他來源證據已發布，尚未整合到調查 UI。

## 2. 可用調查欄位與來源 artifacts

調查主鍵為 `Run_ID × Scenario × Plant_ID × Product Card Id × Order_Date`。`Order_Date` 在 canonical outputs 表示週日結束的規劃週，不一定是來源訂單日期。

| 調查項目 | 現有欄位 | 來源 artifact |
| --- | --- | --- |
| 對象與情境 | `Scenario`, `Plant_ID`, `Product Card Id`, `Product Name`, `Order_Date`, `Run_ID`, `Schema_Version` | `allocation_result.csv`, `scenario_snapshot.csv` |
| 原始與情境需求 | `Gross_Demand`, `Qualified_Demand`, `Excluded_Demand`, `Scenario_Qualified_Demand`, `Incremental_Demand` | `allocation_result.csv`, `scenario_snapshot.csv`；原始週彙總另見 `weekly_demand.csv` |
| 需求完整性 | `Coverage_Status`, `Coverage_Basis`, `Eligibility_Version` | `demand_coverage.csv`, `weekly_demand.csv`；部分欄位也隨 allocation 保留 |
| 需求來源明細 | `Is_Qualified`, `Exclusion_Reason`, gross/qualified/excluded quantities；訂單格式有 `Order Item Id`, `Order Status`, `Source_Order_Date`；週格式有 `Source_Record_ID`，若提供則有 `Status` | `eligibility_ledger.csv` |
| 可用及基準容量 | `Baseline_Workload_Capacity`, `Available_Workload_Capacity`, `Remaining_Workload_Capacity`, `Workload_Shortage` | `capacity_pools.csv`；基準與版本另見 `capacity_baseline.csv` |
| 生產及配置 | `Required_Production_Qty`, `Internal_Production_Qty`, `Allocated_Workload`, `Allocation_Order`, `Remaining_Workload_After_Row`, `Planning_Priority`, `Allocation_Policy`, `Quantity_Step` | `allocation_result.csv` |
| 未滿足需求 | `Unmet_Production_Qty`, `Unmet_Workload`, `Current_Unfulfilled_Qty`, `Lost_Sales_Qty` | `allocation_result.csv`；plant-week `Unmet_Workload` 見 `capacity_pools.csv` |
| 庫存與外部供給 | `Beginning_Inventory`, `External_Receipts_Qty`, `Ending_Inventory` | `allocation_result.csv`；來源分別見 `initial_state.csv`, `external_receipts.csv` |
| backlog | `Beginning_Backlog`, `Beginning_Opening_Backlog`, `Ending_Backlog`, `Ending_Opening_Backlog`, `Ending_Horizon_Backlog`, `Backlog_Policy` | `allocation_result.csv` |
| fulfillment | `Fulfilled_Current_Qty`, `Fulfilled_Backlog_Qty`, `Fulfilled_Opening_Backlog_Qty`, `Fulfilled_Horizon_Backlog_Qty` | `allocation_result.csv` |
| 服務與效率指標 | `Demand_Fulfillment_Rate`, `Production_Coverage_Rate`, `Capacity_Utilization`, `Demand_Fulfillment_Numerator`, `Demand_Fulfillment_Denominator`, `Fulfillment_Basis`, `Ratio_Zero_Policy` | `performance_result.csv` |
| workload 假設 | `Workload_Factor`, `Workload_Unit`, `Factor_Version`, `Provenance_Type` | `workload_factors.csv`；部分欄位也在 allocation/pools |
| 供給證據 | `Receipt_ID`, `External_Receipts_Qty`, `Receipt_Schedule_Version`, `Provenance_Type`；初始狀態有 `Initial_State_Version` | `external_receipts.csv`, `initial_state.csv` |
| 執行與來源證據 | Configuration、Sources、Column_Mapping、Classification、Assumptions、Source_Hashes、artifact Path/SHA256/Rows、發布與驗證狀態 | `run_manifest.json`；驗證結果見 `validation_result.csv` |

使用方式：

- 產品調查：沿 allocation 的完整 Plant × Product × Week key 取原始列，重用 `risk_driver_details` 的同週容量 join 及 `Risk_Signals`。
- 工廠調查：先取唯一 Scenario × Plant × Week pool，再顯示該池全部產品，依既有 `Allocation_Order` 排序；不能把重複到產品列的 shared capacity 再加總。
- 需求證據：ledger、weekly demand 與 coverage 通常沒有 Scenario，應以同 run 的 Plant × Product × Week 篩選，明確標示為情境前的需求來源；情境增量由 scenario snapshot 與 configuration 支持。
- stock/backlog：逐週顯示 trajectory；horizon ending stock 使用各 plant-product 最後一週，沿用 Phase 2，不能跨週加總。
- KPI：performance 已有 Scenario、Scenario × Plant、Scenario × Week、Scenario × Plant × Week 四種 grain。產品 horizon 指標重用 `product_risk_ranking`。未提供的 product-week service rate 不應冒充已發布 KPI；WP1 可直接顯示該列的需求及 fulfilled/unfulfilled 數量。

## 3. 缺少的資料與限制

1. **沒有經驗證的因果歸因。** 同時出現 demand surge、容量下降、零 opening inventory 或 backlog，只支持「同週觀察到」，不能宣稱某訊號造成多少短缺，也不能宣稱某高優先產品造成其他產品缺貨。
2. **生產配置是模擬結果。** `Internal_Production_Qty` 不是實際工廠產量證明；workload/capacity 也可能來自合成假設或 user-provided inputs，必須保留 provenance 與 planning interpretation。
3. **來源追溯精度不同。** ORDER_LINES 保留訂單行 ID；WEEKLY 的 `csv-record-N` 是本次輸入產生的識別，不是原始業務訂單 ID，也不是跨版本穩定 ID。週輸入無法還原未提供的訂單明細。
4. **情境增量沒有對應的新訂單行。** `Incremental_Demand` 是 scenario multiplier 的結果，不能虛構訂單來源。
5. **backlog 只區分 opening-origin 與 horizon-origin。** 沒有逐訂單的 backlog aging、每筆欠單何時被滿足或客戶承諾日期。
6. **沒有實際機台停機、缺料、供應商延遲、班表或產線事件資料。** Receipt 日期代表該週可用，不足以判斷是否遲交；也不能推導真實停機根因或 OTIF。
7. **服務指標有 grain 與 cohort 差異。** 週 KPI 衡量 current-week cohort；horizon 指標包含後續履行 horizon-origin backlog，排除 pre-horizon obligations。0/0 顯示 N/A，不能轉成 100%。
8. **full utilization 不等於 shortage。** 應同時顯示 unmet workload、剩餘容量與 quantity step；整批取整也可能使剩餘容量與 unmet production 同時存在。
9. **證據 join 必須防止 fan-out。** ledger 一個週 key 可有多筆，receipt 也可多筆。應作獨立 evidence 表，不可直接展開到 allocation 再彙總數值。
10. **既有 risk details 是欄位子集。** `risk_driver_details` 沒有保留所有原始欄位，例如 ending inventory、receipt 數量、fulfillment、Run_ID 等；這些多數已在 allocation，不是 engine 缺資料。
11. **來源檔案可搬移或消失。** manifest 有原始 path/hash，但不保證原始 CSV 永遠可用。優先使用 hash 驗證後的 published artifacts；原始檔不可用時明確說明，不重新讀入另一版本補洞。
12. **合法空表及可選欄位。** external receipts 可以是 header-only；不能套用核心結果必須非空的規則。週需求可能沒有 status；不同輸入的 provenance、quantity-unit 欄名也可能不同，應依實際 schema 顯示可用證據。

## 4. 建議 WP1 UI 與互動流程

在現有 Planning Risk Summary 裡延伸 Risk Drivers 為「Root Cause Investigation」，保留既有 risk summary 與其他頁面。

1. **從風險進入。** Product Risk 與 Plant Bottlenecks 的既有 selector 旁增加 Investigate 操作，帶入目前 run、scenario 與 product 或 plant；也允許直接在 investigation 中選擇。
2. **選擇調查對象。** 產品路徑：Product → Plant → Week。工廠路徑：Plant → Week → 該週產品清單 → Product。使用 product ID 作 key，同時顯示名稱，避免同名產品混淆。
3. **顯示選定週的事實。** 分組呈現需求、shared capacity、production allocation、inventory/receipts、backlog/fulfillment；各表保留 Run_ID 與完整選取 key。先呈現已發布數值，不新增業務門檻。
4. **顯示相鄰週與同池配置。** 產品 trajectory 用於查看狀態延續；同 plant-week 的全部產品依 Allocation_Order 顯示，包含 Remaining_Workload_After_Row、優先序與 quantity step。不要再自動以其他壓力最大的週取代使用者選取週。
5. **顯示共同出現的觀察。** 重用 `Risk_Signals` 與 Phase 2 風險理由，使用「observed together」措辭；清楚區分 product unmet workload 與 plant-week unmet workload。
6. **提供 Supporting Evidence 區塊。** 顯示選定 key 的原始 allocation、pool、scenario、需求 ledger/coverage、receipts、opening state、factor 與 manifest 來源資訊；支援下載篩選證據 CSV。初始狀態標示為 horizon opening，不能誤標成每週重新輸入的 opening inventory。

選擇另一 run 或 scenario 時重新檢查 selector 值，避免殘留不存在的 plant/product/week。缺少來源明細應顯示 unavailable 及原因；合法無 receipts 顯示「沒有排定 external receipts」。

## 5. 最小實作範圍與受影響檔案

| 檔案 | 建議變更 |
| --- | --- |
| `dashboard/scenario_planning_app.py` | 擴充現有 risk UI、串接選擇狀態與 evidence 區塊；延伸既有 artifact 載入流程，按需讀取額外證據；延續 manifest path/hash 驗證、identifier 字串保留與 run/schema 檢查 |
| `src/planning_risk.py` | 僅在需要共用且可單獨測試時增加小型純函式，組織 investigation filters/既有觀察結果；重用 risk_driver_details，不複製風險分類或引擎計算；核心函式不做 CSV I/O |
| `tests/test_planning_risk.py` | investigation key、觀察值、排序、非 mutation 與 edge cases |
| `tests/test_dashboard_upload_workflow.py` | USER_DATA 風險入口、plant/product/week 選擇與 evidence 顯示 |
| `tests/test_sequential_pipeline_upgrade.py` | 額外證據 artifact 的載入、identity/hash 與合法空 receipts 行為 |
| `tests/test_dashboard_app.py` | 如適合，加入獨立 sequential AppTest 類別覆蓋 SYNTHETIC_DEMO；不要讓新測試受既有 legacy data skip 條件影響 |
| `docs/scenario_planning/project_journal.md` | 僅於 WP1 實作完成後記錄範圍、限制與實際測試結果 |

不需要新 dependency、新 pipeline、新輸出檔、新 schema、planning rerun、AI/LLM、composite score 或新的 recommendation capability。保留 legacy independent-week 路徑，WP1 聚焦現有 sequential 兩種資料模式。不進入 WP2、WP3、WP4。

## 6. 建議測試及本次檢查結果

### 實作後應執行的測試

- **兩種資料模式端到端：** USER_DATA 使用 custom headers 與 WEEKLY inputs；SYNTHETIC_DEMO 使用 ORDER_LINES。兩者均從風險摘要進入 product 與 plant 調查，檢查 Baseline 及 Combined Stress。
- **隔離與主鍵：** 不跨 run/scenario/plant/product/week；切換 run 後清除失效選擇；保留 leading-zero、literal `NA` 與字串 ID；同名產品仍獨立。
- **正常及受限容量：** 顯示值逐欄符合 artifact；同池 peers 與 allocation order 正確；容量僅計一次；full utilization 無 unmet workload 時不稱為 shortage。
- **零容量、零需求、庫存覆蓋需求、receipt 覆蓋需求：** 正確顯示結果、N/A 與來源；不將沒有 receipt rows 視為錯誤。
- **backlog：** CARRY_FORWARD、LOST_SALES、opening-origin/horizon-origin，及先未滿足後補足的情況；不混用同週與 horizon service 語意。
- **quantity step：** 容量仍有餘額但 unmet production 存在時保留觀察，不作錯誤因果推論。
- **證據：** order IDs 與 generated weekly IDs 分別呈現；status-free weekly、coverage 產生的零需求、multiple ledger/receipt rows、source file 不可用均有明確表達；scenario 增量不虛構來源明細。
- **資料防護：** artifact hash mismatch、mixed run/schema、缺欄位、null/non-finite、duplicate pool、unmatched pool；不悄悄補零；optional KPI 缺失不阻擋其他有效觀察。
- **確定性及無副作用：** 同一選擇產生相同結果與排序；pure helpers 不改變輸入 DataFrame；調查操作不重新執行 planning、不修改 published artifacts。
- **回歸：** 執行 `python -B -m unittest discover -s tests` 及 `git diff --check`，保留 Phase 1/2 行為。

### 本次實際執行

- 檢查 Git HEAD、status、現有 source/interfaces、Phase 2 UI、相關測試與歷史範圍說明。
- 以唯讀標準函式庫腳本檢查兩個既有 published runs：
  - USER_DATA：`tmp/user_data_acceptance_2026-11-17/runs/sequential_20261117T133913_e22d0f430e98/`
  - SYNTHETIC_DEMO：`tmp/planning_source_runs/sequential_20261117T130829_37d2418290d1/`
- 兩者各 12 個 artifact 的 SHA256、manifest row count、Run_ID、Schema_Version 檢查通過；allocation/pool business key 唯一，且每筆 allocation 都能對應 plant-week pool。
- 直接檢查兩者 CSV headers，確認上述主要 investigation fields 及四種 KPI aggregation grains 存在。這是既有 runs 的證據檢查，不代表新的 WP1 UI 已通過測試。
- 檢查期間 `git diff --check` 通過。本次未重跑完整 suite 或 AppTest，避免 read-only inspection 產生新 runs；169 tests passed 是上一個 publishing turn 已執行的 baseline。
- 未修改程式、測試、configuration 或既有文件；依使用者後續要求只新增本報告。原有 caches、tmp acceptance artifacts 與 generated runs 均保留。

等待使用者核准 WP1 實作範圍，尚未開始實作。
