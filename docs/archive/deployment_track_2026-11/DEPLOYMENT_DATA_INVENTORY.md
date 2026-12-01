# Deployment Data Inventory（方案 B）

**日期：** 2026-11-20
**核准範圍：** 僅部署 `examples/planning/synthetic_demo/` 中已確認的 SYNTHETIC_DEMO fixture。不得將來源 Repository 的 raw DataCo、access logs、processed data、Runs、Published Artifacts 或 evidence 加入部署來源。

## Synthetic Demo 逐檔查核

來源依據包含原始專案 portable synthetic fixture 的引入紀錄 `ef531b1`、`examples/planning/README.md` 的 synthetic 說明、`config.json` 的 `SYNTHETIC_DEMO`／fixture version、實際 CSV headers／rows 與遮蔽式內容掃描。設定中 8 個檔案引用皆為相對路徑，沒有 `..` 或絕對路徑；8 個檔案均位於同一 synthetic_demo 資料夾。未輸出任何資料列實際值。

| 相對路徑 | 類型／資料量 | 用途／欄位 | 資料來源 | Synthetic 判定 | 個資／憑證風險 | 外部依賴 | App 必要 | 核准 | 理由 |
|---|---:|---|---|---|---|---|---:|---|---|
| `examples/planning/synthetic_demo/products.csv` | CSV；2 筆 | 產品主檔及規劃優先級；欄位：`Product_ID`, `Product_Name`, `Quantity_Unit`, `Planning_Priority` | Git introduction `ef531b1`、portable synthetic fixture；父層 README 及 config 均聲明 SYNTHETIC_DEMO | 已確認 synthetic fixture；欄名／遮蔽式內容檢查通過 | 含 Product_Name 顯示欄；2 筆均為合成商品描述，未見個人識別欄位或常見個資 pattern。 | 僅相對路徑；無外部依賴 | 是 | 核准 | 由使用者明確選定方案 B；8 個 config 引用檔逐一驗證且只依賴此資料夾。 |
| `examples/planning/synthetic_demo/plants.csv` | CSV；1 筆 | 工廠識別主檔；欄位：`Plant_ID` | Git introduction `ef531b1`、portable synthetic fixture；父層 README 及 config 均聲明 SYNTHETIC_DEMO | 已確認 synthetic fixture；欄名／遮蔽式內容檢查通過 | 無個資／憑證欄名；遮蔽式掃描未找到 email、IP literal、credential pattern 或非數值電話 pattern。 | 僅相對路徑；無外部依賴 | 是 | 核准 | 由使用者明確選定方案 B；8 個 config 引用檔逐一驗證且只依賴此資料夾。 |
| `examples/planning/synthetic_demo/product_plant_mapping.csv` | CSV；2 筆 | 產品至工廠映射；欄位：`Product_ID`, `Plant_ID` | Git introduction `ef531b1`、portable synthetic fixture；父層 README 及 config 均聲明 SYNTHETIC_DEMO | 已確認 synthetic fixture；欄名／遮蔽式內容檢查通過 | 無個資／憑證欄名；遮蔽式掃描未找到 email、IP literal、credential pattern 或非數值電話 pattern。 | 僅相對路徑；無外部依賴 | 是 | 核准 | 由使用者明確選定方案 B；8 個 config 引用檔逐一驗證且只依賴此資料夾。 |
| `examples/planning/synthetic_demo/demand.csv` | CSV；7 筆 | 合成訂單行需求；欄位：`Order_Line_ID`, `Product_ID`, `Status`, `Date`, `Quantity` | Git introduction `ef531b1`、portable synthetic fixture；父層 README 及 config 均聲明 SYNTHETIC_DEMO | 已確認 synthetic fixture；欄名／遮蔽式內容檢查通過 | 無個資／憑證欄名；遮蔽式掃描未找到 email、IP literal、credential pattern 或非數值電話 pattern。 | 僅相對路徑；無外部依賴 | 是 | 核准 | 由使用者明確選定方案 B；8 個 config 引用檔逐一驗證且只依賴此資料夾。 |
| `examples/planning/synthetic_demo/workload_factors.csv` | CSV；2 筆 | 產品工作量係數與來源版本；欄位：`Product_ID`, `Workload_Factor`, `Factor_Version`, `Workload_Unit`, `Provenance_Type` | Git introduction `ef531b1`、portable synthetic fixture；父層 README 及 config 均聲明 SYNTHETIC_DEMO | 已確認 synthetic fixture；欄名／遮蔽式內容檢查通過 | 無個資／憑證欄名；遮蔽式掃描未找到 email、IP literal、credential pattern 或非數值電話 pattern。 | 僅相對路徑；無外部依賴 | 是 | 核准 | 由使用者明確選定方案 B；8 個 config 引用檔逐一驗證且只依賴此資料夾。 |
| `examples/planning/synthetic_demo/initial_inventory.csv` | CSV；2 筆 | 期初庫存／backlog 狀態；欄位：`Plant_ID`, `Product_ID`, `Beginning_Inventory`, `Beginning_Backlog`, `Provenance_Type`, `Initial_State_Version` | Git introduction `ef531b1`、portable synthetic fixture；父層 README 及 config 均聲明 SYNTHETIC_DEMO | 已確認 synthetic fixture；欄名／遮蔽式內容檢查通過 | 無個資／憑證欄名；遮蔽式掃描未找到 email、IP literal、credential pattern 或非數值電話 pattern。 | 僅相對路徑；無外部依賴 | 是 | 核准 | 由使用者明確選定方案 B；8 個 config 引用檔逐一驗證且只依賴此資料夾。 |
| `examples/planning/synthetic_demo/external_receipts.csv` | CSV；0 筆 | 外部收貨輸入；目前僅標頭、0 筆；欄位：`Receipt_ID`, `Plant_ID`, `Product_ID`, `Week`, `External_Receipts_Qty`, `Provenance_Type`, `Receipt_Schedule_Version` | Git introduction `ef531b1`、portable synthetic fixture；父層 README 及 config 均聲明 SYNTHETIC_DEMO | 已確認 synthetic fixture；欄名／遮蔽式內容檢查通過 | 無個資／憑證欄名；遮蔽式掃描未找到 email、IP literal、credential pattern 或非數值電話 pattern。 | 僅相對路徑；無外部依賴 | 是 | 核准 | 由使用者明確選定方案 B；8 個 config 引用檔逐一驗證且只依賴此資料夾。 |
| `examples/planning/synthetic_demo/weekly_capacity.csv` | CSV；3 筆 | 每週合成工廠產能；欄位：`Plant_ID`, `Capacity`, `Capacity_Version`, `Provenance_Type`, `Factor_Version`, `Workload_Unit`, `Week` | Git introduction `ef531b1`、portable synthetic fixture；父層 README 及 config 均聲明 SYNTHETIC_DEMO | 已確認 synthetic fixture；欄名／遮蔽式內容檢查通過 | 無個資／憑證欄名；遮蔽式掃描未找到 email、IP literal、credential pattern 或非數值電話 pattern。 | 僅相對路徑；無外部依賴 | 是 | 核准 | 由使用者明確選定方案 B；8 個 config 引用檔逐一驗證且只依賴此資料夾。 |

## 其餘部署資料檔

| 相對路徑 | 用途／資料來源 | Synthetic／風險判定 | 外部依賴 | App 必要 | 核准決定與理由 |
|---|---|---|---|---:|---|
| `examples/planning/README.md` | 說明 portable CSV 範例及 synthetic fixture；文件稱 demo 不依賴 DataCo | 文件，不含資料列；僅引導至 CSV contract 文件 | `docs/planning_csv_inputs.md` 相對連結 | 文件用途 | 納入；使用者可了解資料語意與限制。 |
| `docs/planning_csv_inputs.md` | CSV 欄位、輸入驗證與來源契約 | 文件，不含使用者資料或秘密 | 無 | 文件用途 | 納入；為 planning CSV interface 的配套說明。 |
| `examples/planning/templates/*.csv`（9 個） | 空白 CSV schema template，只有欄名、沒有事實資料 | header-only schema；不是 DataCo 衍生值；無個資資料列 | 無 | 是，Upload workflow 提供下載 | 納入；所有 9 個模板都只有 schema 欄，支援 upload mapping。 |
| `dashboard/locales/en.json`, `dashboard/locales/zh-TW.json` | App 英文與繁體中文 UI 文案 | UI 文案，非使用者／客戶資料 | 無 | 是 | 納入；雙語介面必要。 |

## 排除資料類別

- `data/raw/`：DataCo 資料集與 access logs（含未核准欄位），完全未複製。
- `data/processed/`、Legacy 2017 Run、其他 source runs、Published artifacts、evidence、`tmp/`、diagnostics、usage forensic reports：全部未複製。
- `examples/planning/dataco_reference/`、`examples/planning/user_data/`：不屬核准 synthetic fixture；未複製。
- 原始 `.git`：未複製；deployment repository 以新的 root commit 起始。

## 遮蔽式檢查結果

8 個 Demo 檔：欄位名稱未命中 email/password/phone/address/geo/IP/token/secret/customer/person 類敏感欄；檢查值時只記錄 pattern counts，email、IPv4 literal、credential assignment 與非數值電話 pattern 均為 0。`Product_Name` 為產品名稱欄，但其 2 筆 fixture 值為合成商品描述，未檢出個人姓名或聯絡資訊 pattern。`external_receipts.csv` 是 0 筆資料的 header-only optional input。檔案 SHA-256 如下：

| 相對路徑 | bytes | SHA-256 |
|---|---:|---|
| `examples/planning/synthetic_demo/config.json` | 2,029 | `6611a61d72433729241c584438d641d2ef4290716fcdc5177b4baf244e521904` |
| `examples/planning/synthetic_demo/demand.csv` | 235 | `fb2f44256bc4ea28e22ed9900818ec7f44e35683da8c694bd1228d2540cfcc68` |
| `examples/planning/synthetic_demo/external_receipts.csv` | 99 | `f5ad33a2dc7fef667c4a33ba6812b9fe7519723629a3aad2f7ea634bec1c106c` |
| `examples/planning/synthetic_demo/initial_inventory.csv` | 168 | `11baf5c688fb1287624fa7cecaaccf489f39bd7bfe32c17191d5187d1d19fc1c` |
| `examples/planning/synthetic_demo/plants.csv` | 12 | `457033301960c8441008d608ba7d057a03e485f47f92d0ebb430bd95237e6f12` |
| `examples/planning/synthetic_demo/product_plant_mapping.csv` | 30 | `a485d4fc94ca1d0e4aad9a5d91fe4858fe4f35d8560872c39141d7d15c604d53` |
| `examples/planning/synthetic_demo/products.csv` | 78 | `612c3b8a87efec1d21981acb401d685fa949dc62fac482f487b3049639e09393` |
| `examples/planning/synthetic_demo/weekly_capacity.csv` | 247 | `ee782c07e0f1062d7d7e83c46d33b1e68cfcdfd75f129572974a1e4102e82569` |
| `examples/planning/synthetic_demo/workload_factors.csv` | 140 | `1d801e1491eb3ccae4623c4ba9790abade79a10b149eee174271fdbdbe177dbb` |

## 功能適用性

Synthetic fixture 有 7 筆 demand、2 products、1 plant、3 週 capacity、2 workload factors、2 initial-state rows，收貨資料為 0 筆；設定含四個情境。以 Python 3.12.16 執行實際 synthetic planning，狀態 `SUCCEEDED`／`PASSED`，產生 12 類 Run artifact。AppTest 載入 Dashboard、Planning、WP1 risk/root-cause/investigation 與 WP2 scenario trade-off tabs，未觸發例外。

此 fixture 足夠支援受限 Demo 的 workflow smoke test；它不代表真實營運資料，也不擴大 Phase 1/2 驗收結論。
