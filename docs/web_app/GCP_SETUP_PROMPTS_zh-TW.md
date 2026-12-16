# GCP 建置提示詞（給網頁版 Claude 用）

用途：Owner 在網頁版 Claude 逐步建置新版網頁（W4）的 GCP 環境，邊做邊貼主控台截圖確認。
原則：OpenAI 金鑰與 Copilot 密碼只由 Owner 直接輸入 GCP，不經過任何 Claude（網頁版或 Claude Code）。

使用方式：
- 開一個新的網頁版 Claude 對話，先貼「提示詞 0」，之後依序貼 1～6。
- 提示詞 7 要等 Claude Code 把部署設定檔推上 GitHub 後再做；提示詞 8（Cloudflare Pages）在後端上線後做。
- 全部完成後，把「回報給 Claude Code 的資訊」那一段的內容貼回 Claude Code。那些都不是機密。

---

## 提示詞 0：背景與規則（每個新對話先貼這段）

```text
我要在 Google Cloud 上部署一個作品集展示用的網頁後端：FastAPI，打包成 Docker 容器，放在 Cloud Run 上執行；前端放在 Cloudflare Pages，不在 GCP。
我會一步一步貼 GCP 網頁主控台的截圖給你。請你根據截圖告訴我下一步要點哪裡、填什麼。

規則：
1. 一次只給一個步驟。等我貼截圖確認後再往下。
2. 以網頁主控台操作為主。真的需要指令時，只用瀏覽器裡的 Cloud Shell，並先說明那個指令做什麼。
3. 安全：絕對不要要求我提供 OpenAI API 金鑰、密碼或任何 secret 的值。如果截圖中出現金鑰或 secret 的值（例如 sk- 開頭的字串，或很長的十六進位字串），請立刻提醒我刪除那張截圖，並建議作廢、更換那個值。
4. 最小權限：不要建議給服務帳號 Owner 或 Editor 這類大權限；secret 的讀取權只給在單一 secret 上。
5. 目標是全部落在免費額度內。看到可能產生費用的選項時（例如最少執行個體數大於 0、跨區域、保留多版映像檔），請提醒我。
6. 回答用繁體中文；按鈕和選單名稱保留主控台上顯示的原文。

固定設定，請照用，不要改名：
- 區域：asia-east1（台灣），所有服務都用這一區
- 專案 ID：control-tower-web-<我自己加的後綴>（全球不可重複，我會告訴你實際值）
- Secret（4 個）：web-openai-api-key、web-ai-access-salt-hex、web-ai-access-scrypt-hex、web-session-secret
- 執行用服務帳號：web-api-runtime（Cloud Run 執行時使用，只能讀上面 4 個 secret）
- 部署用服務帳號：web-api-deployer（Cloud Build 部署時使用）
- Artifact Registry 倉庫：control-tower（Docker 格式）
- Cloud Run 服務名稱：control-tower-api（之後由 Cloud Build 自動建立，現在不用手動建）
- GitHub repo：rsm-chl307/SupplyChain_Control_Tower_DataCo，分支 main

請先確認你理解，然後等我貼第一個步驟。
```

---

## 提示詞 1：專案、帳單、預算警示

```text
步驟 1：請帶我完成以下事項。
1. 建立新專案，專案 ID 用 control-tower-web-<後綴>。
2. 把專案連結到我的帳單帳戶（如果還沒有帳單帳戶，帶我建立）。
3. 在 Billing → Budgets & alerts 建立預算：範圍只限這個專案，金額 US$5，在 50%、90%、100% 時寄 email 通知我。
完成後，告訴我在哪裡可以看到「專案 ID」和「專案編號（Project number）」，我要記下來。
```

## 提示詞 2：開啟需要的 API

```text
步驟 2：請帶我在這個專案開啟以下 API（APIs & Services → Library），並說明怎麼確認每一個都是 Enabled：
- Cloud Run Admin API（run.googleapis.com）
- Artifact Registry API（artifactregistry.googleapis.com）
- Cloud Build API（cloudbuild.googleapis.com）
- Secret Manager API（secretmanager.googleapis.com）
- Identity and Access Management (IAM) API（iam.googleapis.com）
其他 API 先不要開。如果主控台建議一次開很多 API，請告訴我哪些可以略過。
```

## 提示詞 3：存放 OpenAI 金鑰

```text
步驟 3：請帶我在 Secret Manager 建立一個 secret：
- 名稱：web-openai-api-key
- Replication policy：Automatic
- 不設定 rotation、不設定到期時間、不加 Pub/Sub 通知
- Secret value：我會自己貼上金鑰
注意：我貼上金鑰之後不會截圖那個畫面。請在我按 Create 之前，提醒我確認欄位前後沒有多餘的空白或換行。
完成後，教我怎麼在不顯示值的情況下確認這個 secret 有 1 個 Enabled 的版本。
```

## 提示詞 4：存放 Copilot 密碼的驗證值

在這一步之前，Owner 先在**自己的終端機視窗**（不要用 Claude Code 對話中的 `!` 指令）於專案資料夾執行：

```bash
.venv312/bin/python -B -m scripts.make_ai_access_verifier
```

它會要求輸入兩次新密碼（畫面不顯示），然後印出兩行：
`AI_ACCESS_SALT_HEX = "…"` 和 `AI_ACCESS_SCRYPT_HEX = "…"`。

```text
步驟 4：我已經在自己的電腦用專案的腳本產生了 Copilot 密碼的兩個驗證值（一個 salt、一個 scrypt 雜湊，都是十六進位字串）。請帶我在 Secret Manager 再建立兩個 secret，設定和步驟 3 一樣（Automatic replication，不設 rotation）：
- web-ai-access-salt-hex：值是 AI_ACCESS_SALT_HEX 那行雙引號裡面的字串
- web-ai-access-scrypt-hex：值是 AI_ACCESS_SCRYPT_HEX 那行雙引號裡面的字串
提醒我：只貼雙引號裡面的內容，不要包含名稱、等號或引號。
```

## 提示詞 4b：Session 簽章密鑰（2026-12-16 補上；後端沒有它無法啟動）

這個值不需要人知道，由 Cloud Shell 隨機產生後直接存入，畫面上不會顯示。

```text
步驟 4b：我要在 Cloud Shell 執行下面兩個指令，建立第 4 個 secret「web-session-secret」（用來簽署登入 session 的隨機值，任何人都不需要知道它的內容），並只讓 web-api-runtime 讀取。請先解釋每個指令做什麼，確認它們不會在畫面上印出 secret 的值，再讓我執行：

openssl rand -base64 48 | tr -d '\n' | gcloud secrets create web-session-secret --project=control-tower-web-yj12mklj9 --replication-policy=automatic --data-file=-

gcloud secrets add-iam-policy-binding web-session-secret --project=control-tower-web-yj12mklj9 --member=serviceAccount:web-api-runtime@control-tower-web-yj12mklj9.iam.gserviceaccount.com --role=roles/secretmanager.secretAccessor
```

## 提示詞 5：服務帳號與權限

```text
步驟 5：請帶我建立兩個服務帳號並設定最小權限（IAM & Admin → Service Accounts）。

A. web-api-runtime（Cloud Run 執行時用）
- 專案層級不給任何角色。
- 分別到 4 個 secret（web-openai-api-key、web-ai-access-salt-hex、web-ai-access-scrypt-hex、web-session-secret）的 Permissions 分頁，只給這個帳號「Secret Manager Secret Accessor」角色。

B. web-api-deployer（Cloud Build 部署用）
- 專案層級給：Cloud Run Admin、Artifact Registry Writer、Logs Writer。
- 在 web-api-runtime 這個服務帳號的 Permissions 上，給 web-api-deployer「Service Account User」角色（讓它能用 web-api-runtime 部署）。
- 不要給它任何 Secret Manager 角色。

完成後，教我怎麼檢查：web-api-deployer 沒有任何 Secret Manager 權限；web-api-runtime 只在那 4 個 secret 上有權限。
```

## 提示詞 6：Artifact Registry 倉庫與清理規則

```text
步驟 6：請帶我在 Artifact Registry 建立倉庫：
- 名稱：control-tower
- 格式：Docker
- 位置：Region → asia-east1
- 加清理規則（Cleanup policies）：只保留最新 2 個版本，其餘刪除（先不要用 dry run，直接生效）
目的是讓映像檔總量維持在免費的 0.5 GB 以內。完成後教我在哪裡看倉庫目前用了多少空間。
```

## 提示詞 7：連接 GitHub 並建立自動部署（等 Claude Code 通知後再做）

```text
步驟 7：部署設定檔已經在 GitHub repo 的 main 分支（路徑：api/cloudbuild.yaml）。請帶我：
1. 在 Cloud Build → Repositories（2nd gen），區域 asia-east1，建立 GitHub 連線並連結 repo rsm-chl307/SupplyChain_Control_Tower_DataCo。GitHub App 的授權範圍只選這一個 repo。
2. 建立 Trigger：
   - 名稱：deploy-web-api，區域 asia-east1
   - 事件：Push to a branch，分支 ^main$
   - Included files filter：api/**、src/**、examples/**、dashboard/user_guide/locales/**
   - 設定檔：Cloud Build configuration file，路徑 api/cloudbuild.yaml
   - Service account：web-api-deployer
3. 手動按一次 Run 測試，並教我在哪裡看建置紀錄。如果失敗，教我只複製錯誤訊息那幾行（不要包含任何 secret 值），我會轉給負責開發的人。
```

## 提示詞 8：Cloudflare Pages 前端（後端上線後再做）

```text
步驟 8：後端已經在 Cloud Run 上線。請帶我在 Cloudflare Pages 建立前端：
- 連接 GitHub repo rsm-chl307/SupplyChain_Control_Tower_DataCo，分支 main，授權範圍只選這一個 repo
- Root directory：web
- Build command：npm ci && npm run build
- Build output directory：dist
- Framework preset：None（或 Vite 也可以，但以上面三個欄位為準）
- 環境變數（Production）：
  - NODE_VERSION = 22
  - API_ORIGIN = https://control-tower-api-104425004560.asia-east1.run.app （Cloud Run 服務網址，結尾不要有 /）
  - **不要**設定 VITE_API_BASE（前端要走同網域的 /api 代理，設了反而會繞過代理）
- 專案名稱建議用 control-tower-web（會決定網址 https://<專案名稱>.pages.dev）
- Preview deployments：只保留 main 分支（其他分支的預覽網址不會被後端接受，這是刻意的）
- 注意：建置時會讀 repo 裡 web 以外的 dashboard/locales（語系檔），所以要整個 repo 一起 clone（預設就是）
- 說明：repo 裡的 web/functions/api/[[path]].ts 是 Cloudflare Pages Function，會把 /api/* 轉送到 API_ORIGIN，Pages 會自動部署它，不需要另外設定
完成後告訴我前端網址在哪裡看（我要回報的是 https://xxxx.pages.dev 這個網址）。
```

---

## 回報給 Claude Code 的資訊（都不是機密，可以直接貼）

- 專案 ID、專案編號
- 兩個服務帳號的 email（web-api-runtime@…、web-api-deployer@…）
- 4 個 secret 的名稱，以及各自是否有 1 個 Enabled 版本（**不要貼值**）
- 步驟 7、8 完成後：Cloud Run 服務網址、Cloudflare Pages 網址
