# Deployment Source Manifest

**建置方式：** 從原始 Repository 的明確檔案 allowlist 複製必要程式、已核准 synthetic fixture、CSV templates 與設定；沒有複製原始 `.git`。
**Local isolated repository：** `/tmp/sct-community-deployment`
**Branch / root commit：** `main` / `a2ad90b9693cec4f24b857a21a830dd39906027c`
**Parent commits：** 無；`git rev-list --count HEAD` 為 1。
**Git remotes：** none（GitHub Repository 尚未建立或 push）。
**Tracked files：** 50。Working tree clean；執行測試的 temporary files 均被 `/tmp/` ignore 且未追蹤。

## Allowlist 與 SHA-256

下表是新 repository commit 中 50 個 tracked files 的完整 manifest。

| 相對路徑 | bytes | SHA-256 |
|---|---:|---|
| `.gitignore` | 94 | `30491f68a08befe0933fe584739e6af8ebac54ddf22c98f9d9a936bd4f60a6d1` |
| `.streamlit/config.toml` | 47 | `3441bfe60c0ffa857c3049d71ac8ce28a6515464df441f58e80e2bf4f56cd59a` |
| `README.md` | 1,014 | `ef05ab2f727816a749a077dabc89eb70ff62b3ad6c09898bf50a74898a282abf` |
| `dashboard/display_metadata.py` | 4,191 | `7d580d1e0edbd5c3bed474e249fd109658ab28fcd9b5c307910eb24204336ff7` |
| `dashboard/i18n.py` | 2,113 | `15bf2bee7232adae262b7441a480b28fa0530506a0dd8bc9b2b3de9fccd188b7` |
| `dashboard/locales/en.json` | 33,406 | `451d8efaaee9af3c8526464f6f4f49a2c49f3b0f3fd13bce434e242bbdc8bf3b` |
| `dashboard/locales/zh-TW.json` | 31,333 | `dda319281f32b73c86c4b90b19db1055b9c5b466dab28c3691782eee79ef1b5d` |
| `dashboard/scenario_planning_app.py` | 92,567 | `aacfd41b4ac398d8fe818cb668d7413f17ee667eb051747b5acba7cb4d44f1c5` |
| `docs/planning_csv_inputs.md` | 15,585 | `4007501c015ac4e31747c09ee55b81d2d8e6c2fa8ad3df83c60a1fe936833e9d` |
| `examples/planning/README.md` | 1,251 | `853812a9f3e8c70714ef64fb1ebcf4943eb5a1e7e97584611c2726039c62d4f4` |
| `examples/planning/synthetic_demo/config.json` | 2,029 | `6611a61d72433729241c584438d641d2ef4290716fcdc5177b4baf244e521904` |
| `examples/planning/synthetic_demo/demand.csv` | 235 | `fb2f44256bc4ea28e22ed9900818ec7f44e35683da8c694bd1228d2540cfcc68` |
| `examples/planning/synthetic_demo/external_receipts.csv` | 99 | `f5ad33a2dc7fef667c4a33ba6812b9fe7519723629a3aad2f7ea634bec1c106c` |
| `examples/planning/synthetic_demo/initial_inventory.csv` | 168 | `11baf5c688fb1287624fa7cecaaccf489f39bd7bfe32c17191d5187d1d19fc1c` |
| `examples/planning/synthetic_demo/plants.csv` | 12 | `457033301960c8441008d608ba7d057a03e485f47f92d0ebb430bd95237e6f12` |
| `examples/planning/synthetic_demo/product_plant_mapping.csv` | 30 | `a485d4fc94ca1d0e4aad9a5d91fe4858fe4f35d8560872c39141d7d15c604d53` |
| `examples/planning/synthetic_demo/products.csv` | 78 | `612c3b8a87efec1d21981acb401d685fa949dc62fac482f487b3049639e09393` |
| `examples/planning/synthetic_demo/weekly_capacity.csv` | 247 | `ee782c07e0f1062d7d7e83c46d33b1e68cfcdfd75f129572974a1e4102e82569` |
| `examples/planning/synthetic_demo/workload_factors.csv` | 140 | `1d801e1491eb3ccae4623c4ba9790abade79a10b149eee174271fdbdbe177dbb` |
| `examples/planning/templates/demand.csv` | 57 | `501ed390fe5afb2bb9b972171d1a5a0f732d732026ff7cadcbc799793215f496` |
| `examples/planning/templates/external_receipts.csv` | 58 | `cfccfb8401ef3481bee5ee2fe48b6f1026fdafb79c36c16b47b4a13655f8272b` |
| `examples/planning/templates/initial_inventory.csv` | 45 | `8f5f9a8b5117d4fe304466a0e9044183a58690edc25a88332bb55bb08534c582` |
| `examples/planning/templates/opening_backlog.csv` | 38 | `70d27306eb2ccdd1d53b95c04139ba6f0e8bc4ffb0a49dba7c905a0fe9b1dac0` |
| `examples/planning/templates/plants.csv` | 20 | `5edc001444b60809a94d0c5a5c9261bca86b23aa920621309519fdcd9d7cca55` |
| `examples/planning/templates/product_plant_mapping.csv` | 20 | `e5a9128d5fd173cf17090fc62f3957d9d671841f19c38de9bbfcf78521ddd2c4` |
| `examples/planning/templates/products.csv` | 56 | `e290f758fc2b38d4f172efce2241df5ab85b66794f3566dddda341b63c426046` |
| `examples/planning/templates/weekly_capacity.csv` | 37 | `dcfd53a326e05ec610d65276b5aed6381b5c258ec54a6b4dff409e58b0d4dda4` |
| `examples/planning/templates/workload_factors.csv` | 56 | `55e0419adb7f4d6b6694da4104e4f86b5a8f0d1d8d166b57475f4a07b97f4399` |
| `requirements.txt` | 59 | `449cbb2b6042203920183f6c3491eea97c6e538bbdfe3d07759a4f7aaacc82f2` |
| `src/allocation_engine.py` | 5,044 | `181351c7e1392a301f15ed7c2b729fc3e03d417258b543de910d9c17b491b95c` |
| `src/allocation_manager.py` | 1,228 | `6f36196d26cc981a917cd80e969392ce3fab6388a6338caa996b43e3a920d9a0` |
| `src/allocation_validator.py` | 6,917 | `dc5dc5d78e2f204c7b038ff5ce6541b4aaea3556baa7ea6c252716995fc24534` |
| `src/comparison_io.py` | 2,631 | `2036eb189a3a27a36ae94ce07bbf1409a574881e9791add460adc756bc578a5e` |
| `src/csv_planning_inputs.py` | 33,160 | `d64d462d0b575d950d4d0d9b89a4bc4f495e30def0c48654b05c3df2b8cf6c35` |
| `src/demand_preparation.py` | 6,302 | `4cb987202079f59e2dc0496726a6123ac9184ce2248bac6019ab3064d83aebec` |
| `src/inventory_engine.py` | 2,610 | `18fdd39e95e9e4c397437251dfa9d80b1cea4b1536cb07d942d2a3d7826bb340` |
| `src/kpi_engine.py` | 10,751 | `5ac906af48069edc74d2079efe54007b2b1f6cc31ae90ccd83a90cc510f39395` |
| `src/performance_evaluator.py` | 1,520 | `478c14d64771ec517dc768d58600de1c5981d7b09780393d60a8b51cbe7a1dc2` |
| `src/performance_manager.py` | 2,191 | `0ac0645954fbea9977e09281b49ffe31438736362ea2fcf3c89e35753d41c6f6` |
| `src/planning_inputs.py` | 3,162 | `81d4e8a8627bc3c152bfdb03e085a3864c2bc0ea480f20f177f38d4236ff7115` |
| `src/planning_pipeline.py` | 5,812 | `db6b55992bbb54f8fc0e3fe185519656d050508d408df7df701b34d87f778609` |
| `src/planning_risk.py` | 24,243 | `fd2256b6883d74f69e8acae940258aa7e96660cd856317b315414ec02acb5987` |
| `src/planning_snapshot.py` | 9,281 | `47ec6263c994f3330408f545cde2356728e042b4dde2b9cfc787bb503e0eafba` |
| `src/run_planning.py` | 23,417 | `b3c02e0972d12d0be4c39a5f700819be01a820b01f674f637265d1f8f42f916c` |
| `src/scenario_comparison.py` | 30,003 | `50c74a6b6fdf7a12688d0835f3160495bdef16d4e31a11123f50c47e3a006bd7` |
| `src/scenario_generator.py` | 17,093 | `5b01ac73d829fc45b1b7445daa25238ab32771c5a89c4b6a63244dd074836b06` |
| `src/sequential_planner.py` | 9,244 | `ced2642affdedeb783713c5cc11844c248ef58704947edfe2ffe59823a434f1d` |
| `src/sequential_validator.py` | 9,820 | `6818088c8dfa0c946ef685e643edc57158a2923fd19755592b21d1219ae98e1c` |
| `src/workload_model.py` | 4,058 | `6354bddfd0ca1b4146d84070aed2c9e828a2ccc5a4798fc465846648597ffdb2` |
| `tests/test_deployment_safety.py` | 2,720 | `4a695de185c6f6bf47138a924de8d90f3f4ae3fd3b1d75aab5a48055770f6e67` |

## 隔離與排除驗證

- `git rev-list --parents -n1 HEAD` 只有 root commit，無原始 main 歷史 parent；新 repository 是獨立 Git history。
- Tracked allowlist 不含 `data/`、`tmp/`、Runs、Published Artifacts、evidence、diagnostics、usage forensic、`.pyc`、Python cache、`.env` 或 Streamlit secrets。
- `credential_scan_matches`：API/secret assignment pattern 0；GitHub token pattern 0。沒有 `.streamlit/secrets.toml`。
- 原始 Repository 沒有被 stage、commit 或 push；deployment repo 沒有 remote。
- Source import graph 涵蓋入口 import 的 23 個 local Python modules；相對於 app 的所有 `src.*`／`dashboard.*` 靜態 import 均在 allowlist。JSON config 的 8 個 inputs 都在 fixture 目錄中。


## Stage 3A 遠端同步附錄（2026-11-20）

- Repository：`https://github.com/rsm-chl307/SupplyChain-Control-Tower-Demo.git`（Private）。
- Remote branch `main` 指向 root commit `a2ad90b9693cec4f24b857a21a830dd39906027c`，0 parent；push 前遠端無 refs，push 後只有 `main`。
- 遠端 tree 50 個檔案與本 manifest 路徑集合一致，從 `origin/main` 讀取各 blob 計算的 SHA-256 50/50 全匹配。Forbidden path count 0。
- Deployment source 已設定 `origin` 並完成一般 push；目前 local `main` 與 `origin/main` 同步，working tree clean。先前 26 個 `tmp/` 測試輸出仍為 ignored、未追蹤，沒有推送。
- GitHub push 驗證不代表 Streamlit Community Cloud OAuth 授權完成。
