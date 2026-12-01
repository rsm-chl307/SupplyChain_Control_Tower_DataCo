# Streamlit Community Cloud Deployment Status

**狀態：Stage 3A PASS（deployment source 已 push）；Stage 3B 暫停於 Streamlit Community Cloud OAuth，App 尚未部署。**

## Deployment target

- Platform：Streamlit Community Cloud
- Deployment-only repository：[`rsm-chl307/SupplyChain-Control-Tower-Demo`](https://github.com/rsm-chl307/SupplyChain-Control-Tower-Demo)（Private）
- Branch：`main`
- Local／remote commit：`a2ad90b9693cec4f24b857a21a830dd39906027c`（root commit，0 parent）
- Remote tracked file count：50；全部 SHA-256 與 manifest 相符
- Entrypoint：`dashboard/scenario_planning_app.py`
- Python：3.12（Community Cloud default；本地驗證 CPython 3.12.16）
- Dependencies：root `requirements.txt`：Streamlit 1.56.0、Pandas 2.3.3、NumPy 2.2.6、Plotly 6.5.2
- Demo Data：核准的 8 個 `examples/planning/synthetic_demo/` 檔案，詳見 [Deployment Data Inventory](DEPLOYMENT_DATA_INVENTORY.md)。
- Public Demo URL：尚未建立。不得以 local URL 當公開網址。

## 已完成的本機 deployment verification

| 項目 | 結果 |
|---|---|
| Dependency installation / imports，Python 3.12.16 | PASS |
| Headless Streamlit server startup；health endpoint | PASS：HTTP 200；首頁 HTTP 200 |
| Synthetic Demo planning | PASS：SYNTHETIC_DEMO，SUCCEEDED / PASSED |
| Dashboard、Planning、WP1、WP2 tab load | PASS：AppTest 0 exceptions；共 9 個 workflow tabs |
| English / Traditional Chinese state | PASS：zh-TW locale loads，AppTest 0 exceptions |
| CSV size/row guard | PASS：2 MiB/file、5 MiB/run、50,000 rows/file |
| Legacy Run path overwrite protection | PASS：6 regression cases |
| Actual Community Cloud / public URL / browser visual rendering | NOT RUN；需 owner 完成 Streamlit GitHub OAuth 並建立 App |

Local tests are not a substitute for Cloud deployment verification. Cloud build logs、public Browser、CJK glyph appearance、actual CSV upload/download and restart behavior remain unverified.

## Stage 3A 執行紀錄

- GitHub Repository：`https://github.com/rsm-chl307/SupplyChain-Control-Tower-Demo.git`；Visibility: Private。
- 遠端 branch：`main`；commit `a2ad90b9693cec4f24b857a21a830dd39906027c`；commit 無 parent。
- Push 前唯讀 `git ls-remote --heads --tags` 沒有任何 refs；因此沒有可達 branches、tags、commits 或檔案。以一般 `git push -u origin main` 發布，未使用 force push。
- Push 後遠端 refs 僅有 `main` 並指向預期 SHA；遠端 tree 50/50 路徑及 SHA-256 全匹配 manifest，沒有 raw/processed data、Runs、Published Artifacts、evidence 或原始 Git history。
- 原始 Repository `main`／`origin/main` 保持 `6e451b9660dd3be09e632e10ff8698b39a267b07`；working tree 原有修改保留；9,272 個 Runs/evidence/tmp fingerprints 無變更。
- GitHub Git push authentication 成功，**不代表 Streamlit Community Cloud OAuth 已授權**。未登入或檢查 Streamlit OAuth scope，也未部署 App。

## Stage 3B owner 操作

請以具有該 Repository admin 權限的帳號登入 Streamlit Community Cloud，連接 GitHub 並授權此 Private Repository。Streamlit 文件指出，private repo 存取需要額外 `repo` OAuth scope；本次沒有推定該 scope 已授權。完成後請回覆「Streamlit GitHub 授權完成」，不需要提供憑證。[Connect GitHub account](https://docs.streamlit.io/deploy/streamlit-community-cloud/get-started/connect-your-github-account)、[GitHub OAuth scopes](https://docs.streamlit.io/deploy/streamlit-community-cloud/status)。

授權完成後才會建立 Community Cloud App，使用 branch `main`、entrypoint `dashboard/scenario_planning_app.py`、Python 3.12。Public Demo URL 目前尚未建立；原始 `SupplyChain_Control_Tower_DataCo` 不會作為 deployment remote。

## Storage / restart / runtime 限制

- App 只帶核准的 synthetic demo；Legacy independent-weeks UI 不提供。
- Upload 每檔 2 MiB、每次總量 5 MiB、50,000 rows/file；未建立登入、資料庫、外部 storage 或 rate-limit service。無登入 public app 仍可能遭遇資源消耗。
- Upload staging input 在當次處理後清除；Run artifacts 在 session-specific runtime directory。Cloud restart/redeploy 或 runtime replacement 後不保證保留，不可視為永久記錄。
- Python 3.12.16 local build PASS；實際 Cloud build/health/browser 尚待執行。CJK text state PASS，Cloud browser glyph fallback 尚未視覺驗證。
- 建議部署後驗證 Dashboard、synthetic run、WP1、WP2、雙語、CSV download，以及公開 App 設定與敏感資料掃描；只使用 synthetic fixtures。
