# Streamlit Community Cloud 部署準備度稽核

**日期：** 2026-11-20 UTC
**Repository：** `/workspace/SupplyChain_Control_Tower_DataCo`
**Branch / HEAD：** `main` / `6e451b9660dd3be09e632e10ff8698b39a267b07`
**稽核範圍：** 唯讀盤點；未修改程式、設定、Runs、Published Artifacts 或 evidence；未建立或推送部署 commit。

## 1. Executive Summary

**Audit Verdict: BLOCKED。** App 使用 Streamlit，入口與本機資料路徑大致可供 Community Cloud 執行，且 repository 有明確標示為 synthetic 的小型 Demo Data。但目前不能證明所有會隨 repository 複製到部署環境的資料都適合公開。Git 追蹤的 `data/raw/DataCoSupplyChainDataset.csv` 含有個人資料欄位名稱（Customer Email、Customer Password、姓名、街道、郵遞區號及座標）；`data/raw/tokenized_access_logs.csv` 有 `ip` 欄位。稽核沒有讀取或輸出這些欄位的原始值，也沒有找到足以確認去識別、公開授權或再散布許可的逐檔來源紀錄。

另有一項部署前必須修正的檔案保護風險：Legacy 模式的日期預設為 2017-01-01 至 2017-12-31，按下 Run 時呼叫 `run_planning(DATA_ROOT, ...)` 而未指定輸出路徑；runner 預設寫入 `data/processed/scenario_runs/20170101_20171231`，這正是 repository 內已存在的資料目錄。使用者在該模式按 Run 可能覆寫已提交的結果。此路徑必須改為唯一的新 Run 目錄並做隔離驗證，才可部署。

依任務的 Stop Conditions，Stage 2 與 Stage 3 暫不開始。尚未建立 preparation/deployment 報告、requirements/config 檔、部署分支或公開 App。

## 2. Application Architecture

- **Streamlit 入口：** `dashboard/scenario_planning_app.py`。
- **本機啟動方式：** `python -B -m streamlit run dashboard/scenario_planning_app.py`，從 repository root 啟動。
- **架構：** 單一 Streamlit presentation/orchestration app，使用 `src/` 的既有 planning、allocation、validation、KPI、WP1、WP2 模組；業務引擎並非另一個 HTTP API。
- **Import：** App 會將由 `__file__` 推導的 repository root 加入 `sys.path`，再匯入 `dashboard` 與 `src` 模組。路徑不是硬編碼 `/workspace/...`，對 Cloud checkout root 較有利。
- **主要資料模式：** Sequential workload 預設進入 upload workflow；使用者可切到 JSON configuration。Demo JSON 指向 `examples/planning/synthetic_demo/`。Legacy independent weeks 預設載入 `data/processed/scenario_runs/20170101_20171231/`（若存在）。
- **部署特有依賴：** 未發現 Docker、Container hostname、`/workspace` 固定路徑或本機服務作為 app 啟動必要條件。T32 的 CJK 字型曾在本機容器安裝，但沒有 repository 內的安裝宣告；Cloud 是否有相同字型尚未驗證。

Streamlit Community Cloud 會從 repository root 初始化 app，entrypoint 可位於子目錄；因此此入口位置本身可用。部署前仍需在 Cloud 選定 repository、branch 與 entrypoint，並由使用者完成帳號登入／授權。[File organization](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/file-organization)、[Deploy your app](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)

## 3. Environment and Dependencies

- **稽核 interpreter：** Python 3.10.20。
- **檢視到的套件版本：** Streamlit 1.56.0、Pandas 2.3.3、NumPy 2.2.6。Plotly 在此 interpreter 中未安裝；App 對 Plotly import 有 optional fallback，但 Legacy chart code 會呼叫 Plotly API，完整 Legacy 視圖需要明確確認該依賴。
- **Dependency definition：** repository 沒有 `requirements.txt`、`pyproject.toml`、Pipfile、`environment.yml` 或其他 app dependency lock/manifest。
- **Python compatibility：** Community Cloud 部署 UI 預設 Python 3.12，部署時可選仍受支援的版本；本機版本及套件組合尚未在 Cloud Python runtime 驗證。[Community Cloud deploy](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)
- **必要準備（解除其他 blocker 後）：** 建立精簡且可重現的 root `requirements.txt`，列出 app 實際依賴（至少 Streamlit/Pandas/NumPy；Plotly 是否列為必需需依 Legacy 功能要求確認），並在 Cloud 選定一個相容 Python 版本。此稽核未安裝或新增任何套件。
- **Configuration：** 未找到 `.streamlit/config.toml`、`packages.txt` 或 `runtime.txt`。沒有證據顯示目前需要 Community Cloud secrets；程式與設定掃描未發現 `st.secrets`／環境變數讀取或明顯硬編碼 credential。此為當前檔案掃描，不是完整 Git 歷史 secrets audit。

Community Cloud 會依 entrypoint/repository 中的依賴檔建立新環境；若沒有 dependency file，不能依賴本機已安裝套件集合。[App dependencies](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies)

## 4. Data and Storage Assessment

### 已檢查的資料位置

- `examples/planning/synthetic_demo/`：小型 portable synthetic fixture，README 與其 configuration 明確標示 SYNTHETIC_DEMO，適合作為後續確認後的優先 Demo Data。
- `examples/planning/user_data/`：README 說明範例值為 synthetic；仍應保持該說明與實際檔案一致。
- `examples/planning/dataco_reference/`：DataCo reference configuration；不是預設 synthetic demo。
- `data/processed/`：repository 追蹤的 dashboard／planning 輸出與 2017 scenario Run。Legacy 預設會讀取其中既有輸出。
- `data/raw/`：三個 tracked CSV，合計約 183 MB。`DataCoSupplyChainDataset.csv` 約 92 MB、53 欄；僅檢查欄名，未讀取原始值。欄名包含 `Customer Email`、`Customer Password`、`Customer Fname`、`Customer Lname`、`Customer Street`、`Customer Zipcode`、`Latitude`、`Longitude` 等。`tokenized_access_logs.csv` 約 92 MB，欄名包含 `ip`。`DescriptionDataCoSupplyChain.csv` 為欄位說明。

README 的總體描述稱資料為模擬資料，但未提供上述原始檔逐檔的資料來源、匿名化說明或公開再散布授權；「tokenized」檔名也不足以證明 IP 欄位已匿名化。因此目前無法確認這些資料可以進入公開部署 checkout。Community Cloud 會複製 repository 的檔案到 app 環境；即使 repository 檢視權限或 app sharing 設定不同，資料仍會存在於執行環境。[File organization](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/file-organization)

### 執行期寫入與持久性

- CSV upload workflow 在暫存目錄寫入輸入，產生的 sequential Run 預設寫到 repository `tmp/planning_upgrade_runs/`；JSON planning workflow 也指定相同 tmp root。Legacy `run_planning` 未指定 `output_dir`，會寫入 `data/processed/scenario_runs/<date-range>/`，其中預設日期已對應現存 2017 結果目錄，形成前述覆寫風險。
- `.gitignore` 忽略 root `/tmp/`；這只影響 Git tracking，不會使 runtime storage 變成持久或安全隔離儲存。
- Community Cloud 上由 app 執行產生的檔案不應視為跨 session、重啟或 redeploy 的持久資料；不應將雲端本機目錄當成 Run/evidence 歸檔。官方說明也指出，執行期生成檔案不保證跨 session 保留；大量／大型服務檔案可能觸及資源限制。[Static file serving limitations](https://docs.streamlit.io/develop/concepts/configuration/serving-static-files)
- 可使用唯讀 synthetic Demo Data 避免新增資料儲存服務；如要保留使用者 Run，需另作持久化設計與授權，不能在本次假設 Community Cloud filesystem 可永久保存。

## 5. Security Assessment

- **公開資料風險：** 尚未確認 raw DataCo 及 IP log 的值是否合成／去識別、license 是否允許再散布。這是明確 blocker；沒有將任何資料值複製到本報告。
- **GitHub visibility：** `origin` 是 `https://github.com/rsm-chl307/SupplyChain_Control_Tower_DataCo.git`，本機 `main` 與 `origin/main` 同為 `6e451b9660dd3be09e632e10ff8698b39a267b07`。本次無法獨立確認該 GitHub repository 是 public 或 private；可推送不代表具有公開再散布授權。
- **Credentials/secrets：** app/config 掃描未發現 `st.secrets`、環境變數讀取或明顯硬編碼 credential；沒有 `.env`、`secrets.toml` 或本機 Streamlit secrets 檔。`.gitignore` 目前沒有明確忽略 `.env`／`secrets.toml`，但本次未發現這些檔案存在。若未來新增 secrets，依官方機制只放 Cloud app settings，絕不可提交 repository。[Secrets management](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management)
- **公開 app 的輸入面：** App 提供不需登入的 CSV upload、任意資料規模的計算路徑及下載功能；目前沒有應用層使用者身份／quota 控制。公開服務前需明確接受公開使用者提交資料及消耗 app 資源的風險，並確認錯誤／log 不會包含敏感輸入。
- **Account permission：** Community Cloud 部署需使用者透過 GitHub 等方式登入並授權 repository；官方文件指出部署者需對 repository 有 admin 權限。Agent 沒有代替使用者登入／授權。[Trust and security](https://docs.streamlit.io/deploy/streamlit-community-cloud/get-started/trust-and-security)

## 6. Functional Compatibility

| 功能 | 稽核判斷 | 限制／所需驗證 |
|---|---|---|
| 首頁與 Dashboard | 條件式可部署 | entrypoint 可由 Streamlit 啟動；現有 processed CSV 會隨 repository 進入 Cloud checkout。未在 Cloud 實際啟動。 |
| Planning Workflow | 有條件 | synthetic JSON／CSV Demo 可用；CSV uploads 可在單次 runtime 產生 Run，但 filesystem 非持久。公開輸入的資源與隱私處理未定。 |
| WP1 | 有條件 | 依賴成功載入 Published Run 與 evidence artifacts；Cloud path 僅代表當前 checkout/session，不保證 durable。 |
| WP2 | 有條件 | 依賴同一 Run 的 scenario artifacts；不能依賴本機外部 Runs 或舊的 `/workspace` 絕對路徑。 |
| Bilingual UI | 有條件 | Phase 2 報告記錄 T32 在修復後 runtime PASS；字型是 container-local，repository 未宣告字型安裝，Cloud 顯示繁中尚未驗證。 |
| CSV Upload / Download | 有條件 | Streamlit API 路徑存在；容量、runtime memory、下載尺寸及 upload 暫存清理尚未於 Cloud 驗證。 |
| Run creation | **阻擋** | Legacy 預設輸出目錄會與已提交的 2017 Run 重合，部署前須改成不覆寫既有 artifacts 的 unique output path。 |
| Published Artifacts | 限制 | 只能視為執行個體內暫時結果；Cloud filesystem 不可作為長期保存。不得宣稱持久 Published Run。 |

以上是 source/config 靜態檢查與 Phase 2 既有驗收證據，不是 Community Cloud 執行驗收。

## 7. Deployment Blockers

1. **資料公開資格未確認：** tracked raw CSV 含 password/email/name/address/geo 欄位名稱，access log 含 IP 欄位；無逐檔去識別與授權證據。任務明確要求無法確認公開資料時停止。
2. **既有 Run 覆寫路徑：** Legacy 預設日期／runner output directory 指向已提交的 2017 Run；按 Run 有覆寫檔案風險，違反保護 Runs/Published Artifacts 的限制。
3. **Cloud dependency/runtime 未定義：** 無 `requirements.txt`，Plotly 在本次檢查 interpreter 未安裝，Python runtime 未選定；不能宣稱 Dashboard 對 Cloud 相容。
4. **Community Cloud 尚未授權：** 部署需使用者登入、GitHub 授權及 repository admin 權限；這一步必須由帳號持有人操作。
5. **公開上傳風險與 persistence 邊界未接受：** 無登入的 public app 接受使用者資料並執行計算；Cloud 本機 Run 不持久。尚未定義公開 Demo 對使用者資料與 Run 的處理告知／邊界。

## 8. Recommended Minimal Changes

解除 blocker 後，建議只做下列範圍：

1. 由資料負責人逐檔確認 `DataCoSupplyChainDataset.csv`、`tokenized_access_logs.csv`、衍生 processed files 是否可公開及其授權；若不能確認，使用 deployment-only source/branch 僅包含核准的 synthetic Demo，不覆蓋或刪除 `main` 上既有資料。
2. 將 Legacy Run 輸出改為唯一、新建且不與 tracked data/evidence 重疊的目錄，並加一個針對路徑不覆寫的低風險 regression check；不改計算與資料契約。
3. 新增根目錄 `requirements.txt`，固定與受測環境相容的直接依賴；指定 Cloud 支援且已驗證的 Python 版本。確認 Plotly 是否要作完整 dashboard 的必要依賴。
4. 以 Cloud runtime 驗證 CJK 字型；若缺字，才採最小明確的系統字型依賴設定，避免依賴本機容器狀態。
5. 在部署文件明確說明 Run 暫存與 redeploy/restart 行為；不引入外部儲存或資料庫，除非 owner 另行要求。
6. 由 owner 登入 Streamlit Community Cloud 並授權 GitHub；設定 repository/branch/entrypoint 為 `dashboard/scenario_planning_app.py`，再進行實際 deployment 與 public URL 驗證。

## 9. Audit Verdict

**BLOCKED — 暫停於 Stage 1。**

現有 Streamlit 架構與 synthetic Demo 顯示可採小幅部署準備，但資料公開資格與 Run output 覆寫風險尚未解除。依 Stop Conditions，本次不建立 requirements/config、不改 App、不執行 upload/planning、不 stage/commit/push、不登入／授權 Community Cloud，也不建立 Stage 2 或 Stage 3 報告。

## 需要 owner 決定的唯一事項

請確認部署資料範圍採以下哪一種：

- **A. 核准現有資料：** 提供逐檔確認，說明 raw DataCo、含 `Customer Password`／email／姓名／地址／座標的欄位，以及 access-log `ip` 欄位均為可公開再散布的合成／去識別資料，並確認授權；或
- **B. 限定公開 Demo：** 授權建立 deployment-only branch/source，只帶核准的 synthetic Demo Data，排除 DataCo raw/access logs 及未確認的衍生檔案；保留目前 `main` 與所有原始使用者資料不變。

在 owner 選定資料範圍前，不進入 Stage 2/3。其後 Community Cloud 登入與 GitHub 授權仍需由 owner 親自完成。


---

## Stage 2/3 執行附錄（2026-11-20）

Stage 1 原始 `BLOCKED` 結論保留為當時資料範圍未核准的歷史紀錄。Owner 已在本任務明確選定方案 B：僅使用已確認的 `SYNTHETIC_DEMO` fixture。

Stage 2 已在 `/tmp/sct-community-deployment` 建立全新、無父歷史的 deployment-only Git repository，local root commit 為 `a2ad90b9693cec4f24b857a21a830dd39906027c`。50 個逐路徑 allowlist 檔案通過資料範圍、secret scan、Python 3.12.16 依賴安裝、AppTest、synthetic planning、Run 輸出保護與本機 Streamlit health check。原始 `main`／HEAD／origin/main 均維持 `6e451b9660dd3be09e632e10ff8698b39a267b07`；未提交或推送原始 Repository。既有 `tmp` 9,268 個檔案與 tracked Run 4 個 artifact，共 9,272 個 fingerprint，前後完全一致。

Stage 2 verdict：**PASS（deployment-only source ready）**。Stage 3 尚未建立 GitHub repository 或 push；需要 owner 選定新 Repository visibility 並完成 GitHub／Streamlit OAuth。見 `COMMUNITY_CLOUD_DEPLOYMENT.md`。


## Stage 3A 更新（2026-11-20）

Deployment-only source 已推送到 Private Repository `https://github.com/rsm-chl307/SupplyChain-Control-Tower-Demo.git` 的 `main`；遠端 commit 為 `a2ad90b9693cec4f24b857a21a830dd39906027c`，無 parent。遠端 allowlist 50/50 路徑與 SHA-256 全匹配；原始 `main`、工作目錄使用者修改及受保護 fingerprints 仍未改變。Stage 3B 尚未登入／檢查 Streamlit OAuth，App 尚未部署，沒有公開 URL。完整 push 證據記於 `COMMUNITY_CLOUD_DEPLOYMENT.md`。
