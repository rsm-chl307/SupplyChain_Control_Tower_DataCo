# Minimal Deployment Preparation（Stage 2）

**結論：PASS — deployment-only source 可進入 Stage 3 手動授權閘門。**

## 完成項目與修改範圍

Stage 2 全部修改只在全新隔離路徑 `/tmp/sct-community-deployment`；原始 Repository 的程式碼、設定、資料、index 與 `main` ref 未變更。Stage 2 新增及調整如下：

- 50 個 allowlist 檔案形成 deployment-only Git repository；root commit `a2ad90b9693cec4f24b857a21a830dd39906027c`，沒有 parent history、沒有 remote、尚未 push。
- `dashboard/scenario_planning_app.py`：部署固定使用核准 `SYNTHETIC_DEMO` config；隱藏依賴被排除 raw/processed files 的 Legacy 模式；JSON config 不再接受任意路徑；Run outputs 放入 per-session `tmp`；載入 Run 僅允許當前 session workspace；CSV 限制單檔 2 MiB、單次總量 5 MiB、單檔 50,000 rows。
- `src/run_planning.py`：Legacy run 預設使用日期加隨機 ID 的唯一 `tmp/legacy_runs/` 路徑；任何已存在輸出目錄都安全中止；禁止輸出到 `data/processed/` 或其子目錄；建立目錄使用 `exist_ok=False`。計算、KPI、資料契約未修改。
- `requirements.txt`：固定 `streamlit==1.56.0`、`pandas==2.3.3`、`numpy==2.2.6`、`plotly==6.5.2`。Plotly 是 Legacy chart imports 的必要直接依賴；其他三個是 app/backend direct imports。
- `.streamlit/config.toml`：`maxUploadSize=2` MiB、`maxMessageSize=10` MiB。`.gitignore` 排除 Python cache、tmp、`.env` 及 Streamlit secrets。
- `tests/test_deployment_safety.py`：新增 6 個低風險 regression cases；不執行正式 Planning 或使用原始 Runs。
- README、CSV input contract、fixture README、9 個 header-only templates、兩種語系檔案為 deploy source allowlist 的必要文件/UI/data。

## Demo Data 核准結果

8 個 `examples/planning/synthetic_demo` JSON/CSV 檔已逐一核准；完整欄位、筆數、pattern scan、引用路徑及 SHA-256 見 [DEPLOYMENT_DATA_INVENTORY.md](DEPLOYMENT_DATA_INVENTORY.md)。來源由 fixture 引入紀錄、portable synthetic README、config metadata 與實際遮蔽式內容檢查互相佐證。沒有未確認檔案進入部署來源。

排除 DataCo raw、Access Logs、Dataco reference、USER_DATA、processed data、Runs、Published artifacts、evidence、diagnostics、forensic reports、cache 與原 Git history。

## Dependency / Python Runtime

Streamlit 官方文件說明 Community Cloud 預設 Python 3.12，且支援仍接收安全更新的正式 Python 版本；本次選用 Community Cloud 預設 **Python 3.12**（實測 CPython 3.12.16），避免選用已停止 security support 的 3.10。Dependencies 如上固定。乾淨 Python 3.12.16 venv 安裝 37 個 resolved packages，`uv pip check` 通過，app 與 23 個本地 imports 通過。Python 3.10.20 clean venv 也曾通過同組 direct dependency 安裝與 `pip check`。

[Community Cloud deployment runtime/dependencies](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)、[Dependency files](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies)。

## Run output isolation 與資料保護

- Legacy 預設 2017-01-01 至 2017-12-31 產生全新唯一暫存路徑；原目錄即使存在也不會被當作新輸出目錄。明確指定已存在目錄會在寫入前拒絕。
- 新 Run 只寫入該 browser session 的 `/tmp/.../planning_upgrade_runs/<random-session-id>/`；Legacy API 寫入 `tmp/legacy_runs/<date>_<random-id>/`。不會覆蓋 tracked `data/processed`。
- CSV uploads 先在 `TemporaryDirectory` 供 runner 讀取，呼叫結束後刪除；當次 Run 留在 session 專屬暫存目錄，以供同 session 顯示／下載。Session memory 仍持有 Streamlit upload state，session 結束後不保證保留或可復原。
- `.streamlit` 沒有 static file serving 設定；執行期檔案不當作公開靜態檔案。App 不使用 `st.secrets`，也沒有必要的 secrets。

## Validation 結果

| 查核 | 結果 |
|---|---|
| clean Python 3.12.16 requirements install / compatibility | PASS；37 packages resolved，dependency check 無 broken requirements |
| local imports / import graph | PASS；Streamlit、Pandas、NumPy、Plotly 及 23 個 local modules |
| synthetic demo data load/run | PASS；SYNTHETIC_DEMO，SUCCEEDED / PASSED，12 output tables/artifacts |
| Dashboard / Planning / WP1 / WP2 smoke | PASS；AppTest no exceptions，9 tabs 包含 Overview、Risk/Root Cause/Investigation、Scenario Trade-off |
| English / Traditional Chinese | PASS at AppTest text/state layer；zh-TW 標題與選單載入 |
| CSV upload limits | PASS；small CSV accepted；2 MiB 與 50,000 row over-limit rejected；config 另限總量 5 MiB |
| Legacy Run path protection | PASS；6 regression tests；default dates unique、不重用、existing path refused、`data/processed` refused |
| Streamlit startup | PASS；Python 3.12.16 headless server，health `200`、homepage `200`；測試服務已停止 |
| Source allowlist / clean new history | PASS；50 files、root commit only、無 remote、無敏感資料目錄／原 Git history |
| credential scan | PASS；secret assignment 0、GitHub token pattern 0 |
| Runs/evidence/source data fingerprints | PASS；baseline 9,272 files、0 changed、0 missing |
| `git diff --cached --check` on new source | PASS |

AppTest 有 140 行 Streamlit `use_container_width` deprecation warnings；無 runtime exceptions，屬既有 API 使用警告，未在此進行無關 UI migration。Local AppTest 顯示繁中文字元，但沒有真實 Cloud browser 做 font rendering 視覺驗收。

## 已知限制與 Stage 3 gate

- Cloud local filesystem 與 session Run 不具永久儲存保證；restart/redeploy 會使暫存 Runs／uploads 消失。這是可操作 Demo，不是正式資料平台。
- 公開無登入 App 對 upload／planning 設有大小／列數限制，但沒有跨使用者身份驗證、quota 或 rate-limit；Community Cloud 資源限制與濫用風險仍存在。
- 真實瀏覽器中 CJK fallback、Cloud 部署 log 與 browser console 尚未驗證；部署後必須 smoke test。
- Legacy independent-weeks 依賴被排除的 raw/processed data，因此 deployment-only app 不提供此模式。
- Python 3.12 與 dependencies 在本地實測；Community Cloud 實際 build 仍需部署後確認。
- Stage 2 gate 通過。Stage 2 結束時，Stage 3 尚待 owner 建立／授權 GitHub deployment repository（該段狀態已由下方 Stage 3A 更新取代）。


## Stage 3A 更新（2026-11-20）

隔離 source 已推送至 Private GitHub Repository `https://github.com/rsm-chl307/SupplyChain-Control-Tower-Demo.git`，branch `main`，root commit `a2ad90b9693cec4f24b857a21a830dd39906027c`；遠端只有這一個 branch、commit 無 parent，50 個檔案與 manifest 全匹配。原始 main 與所有 fingerprints 保持不變。Stage 3B 仍等待 owner 完成 Streamlit GitHub OAuth；Git push 成功不作為 OAuth 已授權的證據。
