# Pending Changes 盤點與同步報告

**Repository：** `/workspace/SupplyChain_Control_Tower_DataCo`
**盤點基準：** `main` at `4bc5098a8907feef5a4487c6ea5ce4af85b7aa67`
**完成後：** `main` at `6e451b9660dd3be09e632e10ff8698b39a267b07`

## 摘要

- 盤點開始時共有 **36 個 pending files**：20 個 tracked modified、16 個 untracked；沒有 staged、Added 狀態或 Deleted 檔案。`git status --short` 曾折疊 `dashboard/locales/`，逐檔展開後共 36 個。
- **PUSH：24 個**已完成 Phase 2 成果，已逐一指定 stage、commit 並 push。
- **KEEP LOCAL：12 個**本機 cache／診斷／forensic 檔案，完整保留。
- **HOLD：0 個**。內容與用途可由現有 Phase 2 驗收文件確認；沒有需要猜測的成果。
- 分類分布：Phase 2 15、Documentation 9、Infrastructure 1、Phase 1 1、Other 10、WP1 0、WP2 0。

## PUSH 檔案（24）

| 檔案 | 階段 | 用途／修改摘要 | 狀態 |
|---|---|---|---|
| `dashboard/scenario_planning_app.py` | Phase 2 | 整合英文／繁中顯示、語言狀態保存、既有流程導引與表格／圖表呈現。 | 已完成；接受報告記錄 T01–T33 PASS |
| `dashboard/display_metadata.py` | Phase 2 | 指標顯示名稱、定義及格式化 helper。 | 已完成；接受報告記錄安全迴歸通過 |
| `dashboard/i18n.py` | Phase 2 | 翻譯字典載入、顯示翻譯、診斷摘要轉譯 helper。 | 已完成；接受報告記錄安全迴歸通過 |
| `dashboard/locales/en.json` | Phase 2 | 英文介面字串目錄。 | 已完成 |
| `dashboard/locales/zh-TW.json` | Phase 2 | 繁體中文介面字串目錄。 | 已完成 |
| `scripts/phase2_browser_acceptance.py` | Phase 2 | 使用既有服務與 Run 的唯讀瀏覽器驗收工具；輸出位置由參數指定。 | 已完成；沒有在本次重跑 |
| `scripts/phase2_safe_regression.py` | Phase 2 | 有明確 allowlist 且阻擋 Planning runner 的安全迴歸工具。 | 已完成；驗收紀錄為 92 PASS |
| `tests/test_phase2_display.py` | Phase 2 | 指標格式、定義與顯示不變條件測試。 | 已完成；本次未重跑 |
| `tests/test_phase2_i18n.py` | Phase 2 | 翻譯 key、placeholder、診斷摘要等契約測試。 | 已完成；本次未重跑 |
| `tests/test_phase2_workflow.py` | Phase 2 | 語言切換、表單狀態與 workflow 行為測試。 | 已完成；本次未重跑 |
| `docs/phase_2/PHASE_2_CJK_RENDERING_DIAGNOSTIC.md` | Phase 2 | 記錄 CJK 字形問題的唯讀診斷與當時環境證據。 | 已完成的歷史診斷 |
| `docs/phase_2/PHASE_2_CJK_RENDERING_REMEDIATION_REPORT.md` | Phase 2 | 記錄字型修復及 T32 限定範圍結果；已補上後續最終驗收狀態。 | 已完成 |
| `docs/phase_2/PHASE_2_INVENTORY_AND_INVARIANTS.md` | Phase 2 | P2-A 盤點、資料／狀態不變條件與實作 allowlist。 | 已完成的內部 checkpoint |
| `docs/phase_2/PHASE_2_T25_BROWSER_COVERAGE_REPORT.md` | Phase 2 | T25 22 個瀏覽器案例及當時服務阻塞結果；已補註後續 T33/P2-G08 通過，並修正 EOF 空白。 | 已完成 |
| `docs/phase_2/PHASE_2_GITHUB_SYNC_REPORT.md` | Phase 2 | 記錄前次 Phase 2 文件同步及本次後續同步。 | 已完成 |
| `ai_agent_implementation_spec.md` | Documentation | 加入 Phase 2 顯示層與範圍紀錄；已校正最終驗收與容器字型限制。 | 已完成 |
| `docs/PRODUCT_CAPABILITY_CATALOG_EN.md` | Documentation | 更新英文能力目錄、雙語能力及 T25/T32 最終驗收狀態。 | 已完成 |
| `docs/PRODUCT_CAPABILITY_CATALOG_ZH-TW.md` | Documentation | 同步繁中能力目錄、雙語能力及 T25/T32 最終驗收狀態。 | 已完成 |
| `docs/USER_GUIDE_EN.md` | Documentation | 更新語言操作、CSV 表單保留行為及最終驗收／字型限制。 | 已完成 |
| `docs/USER_GUIDE_ZH-TW.md` | Documentation | 同步繁中語言操作、表單行為及最終驗收／字型限制。 | 已完成 |
| `docs/planning_csv_inputs.md` | Documentation | 更正 CSV upload/mapping workflow 已實作，並記錄 Phase 2 顯示層邊界。 | 已完成 |
| `docs/scenario_planning/dashboard_design_proposal.md` | Documentation | 保留設計歷史並補上 Phase 2 最終驗收結論。 | 已完成 |
| `docs/scenario_planning/developer_notes.md` | Documentation | 記錄顯示層實作邊界及最終 T32/T33 結果。 | 已完成 |
| `docs/scenario_planning/project_journal.md` | Documentation | 加入 Phase 2 交付摘要與最終驗收狀態。 | 已完成 |

提交前發現一些能力目錄／指南仍描述「中文字形驗收失敗」。依較新的最終服務驗證報告，T32 已在修復後的受測 Chromium 通過，但字型仍是 container-local。因此更新了當前狀態文字並保留早期診斷／實作階段的歷史結論，沒有改動驗收結果或 evidence。

## KEEP LOCAL 檔案（12）

| 檔案 | 階段 | 用途 | 狀態／保留原因 |
|---|---|---|---|
| `src/__pycache__/allocation_engine.cpython-310.pyc` | Other | Python bytecode cache。 | 本機暫存；不是原始碼 |
| `src/__pycache__/allocation_manager.cpython-310.pyc` | Other | Python bytecode cache。 | 本機暫存；不是原始碼 |
| `src/__pycache__/allocation_validator.cpython-310.pyc` | Other | Python bytecode cache。 | 本機暫存；不是原始碼 |
| `src/__pycache__/kpi_engine.cpython-310.pyc` | Other | Python bytecode cache。 | 本機暫存；不是原始碼 |
| `src/__pycache__/performance_evaluator.cpython-310.pyc` | Other | Python bytecode cache。 | 本機暫存；不是原始碼 |
| `src/__pycache__/performance_manager.cpython-310.pyc` | Other | Python bytecode cache。 | 本機暫存；不是原始碼 |
| `src/__pycache__/planning_pipeline.cpython-310.pyc` | Other | Python bytecode cache。 | 本機暫存；不是原始碼 |
| `src/__pycache__/planning_snapshot.cpython-310.pyc` | Other | Python bytecode cache。 | 本機暫存；不是原始碼 |
| `src/__pycache__/run_planning.cpython-310.pyc` | Other | Python bytecode cache。 | 本機暫存；不是原始碼 |
| `src/__pycache__/scenario_generator.cpython-310.pyc` | Other | Python bytecode cache。 | 本機暫存；不是原始碼 |
| `docs/diagnostics/REPO_GIT_PROFILE_VERIFICATION.md` | Infrastructure | 本機 `repo-git` 權限與 mount 驗證報告。 | 本機診斷資料；依範圍不公開同步 |
| `docs/phase_1/PHASE_1_USAGE_CONSUMPTION_FORENSIC_REPORT.md` | Phase 1 | 本機 usage/consumption forensic 分析。 | 本機 forensic 報告；依範圍不公開同步 |

## GitHub 同步結果

- **Commit:** `6e451b9660dd3be09e632e10ff8698b39a267b07`
- **Commit message:** `feat: deliver accepted Phase 2 bilingual presentation`
- **Commit 檔案數：** 24；2,841 insertions、289 deletions。
- **Push：** 成功，`origin/main` 已更新。
- **最終狀態：** branch `main`；Local HEAD 與 `origin/main` 相同；ahead/behind `0/0`。
- 10 個 cache 及兩份 KEEP LOCAL 報告仍在工作目錄，未 stage、未 commit、未刪除。

## 檢查與未完成事項

- 逐檔確認 staged 路徑與 24 個核准清單完全一致；沒有混入 cache、local diagnostics、Run、evidence 或 Published Run artifacts。
- `git diff --check` 與 staged diff check 通過；兩份 locale JSON 可解析。credential pattern scan 沒有命中。
- 本次沒有重跑測試、UAT、Planning、服務或 Run；使用既有 Phase 2 最終驗收結果作為完成依據。
- 沒有新增 HOLD 檔案。Phase 2 最終報告仍標示待 owner review；container-local 字型的重建持久性未建立；Phase 1 七個 negative Published E2E/browser 子層仍未覆蓋；原 port 8502 服務消失原因仍未確認。這些是已記錄限制，非本次 pending 未完成開發項目。
- 本整理報告建立於 repository 的 `tmp/PENDING_CHANGES_INVENTORY_REPORT.md`，未 stage、commit 或 push。
