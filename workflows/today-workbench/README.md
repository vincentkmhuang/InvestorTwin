# Today Workbench Quick-Verify Workflow（方案 A｜D-014）

> 本工作流為 Investor Twin「🏠 今日工作台（Today Workspace V2.0）」之按需快速查證規格書，改編自 Anthropic `financial-services-plugins`（`equity-research`：`thesis-tracker` 查證層與 `catalyst/thesis` 靜音追蹤層），嚴格對齊 [Investor Twin Handbook V2.0](../../docs/Investor%20Twin%20Handbook%20V2.0.md)。

## 1. 憲法邊界（不可逾越）
- **Quick Verify ≠ Full Research ≠ Decision**：今日工作台負責 1 分鐘快速查證與分流，不產出長篇深度研究報告、不做自動估值，亦**絕不輸出買賣建議（Impact ≠ Recommendation）**。
- **強制 Human Gate（只產草稿，不自動寫入）**：AI 執行查證後，僅回傳唯讀草稿於頁內審閱面板；任何對 `data/investment-checks.json` 或 `data/investor-watch.json` 的寫入，必須由投資人親自檢視並點選「確認寫入」。永遠不得自動修改 `data/theses/*.json`、`data/investment-cases.json` 或 `research/`。
- **四類證據嚴格分離（H4）**：所有查證草稿強制分離 `FACT / ESTIMATE / INFERENCE / UNKNOWN`，缺漏時明示 `[UNSOURCED]` 或 `UNKNOWN`，嚴禁捏造新聞或共識數字。
- **Quiet-by-Default（安靜原則）**：針對 `Investor Watch`，若公開搜尋未找到經主流來源或官方公告佐證之實質新證據，必須回傳「尚無重大新 Evidence，維持安靜」，絕不製造假警報。

## 2. 兩份核心技能
1. [skills/investment-check-verifier/SKILL.md](skills/investment-check-verifier/SKILL.md)：對照公開來源與已連結研究卡／Thesis，為 `Investment Check` 產出四類證據與 `Assessment` 建議草稿（`SUPPORTED / CHALLENGED / CHANGED / UNKNOWN`）。
2. [skills/watch-evidence-scanner/SKILL.md](skills/watch-evidence-scanner/SKILL.md)：按需掃描公開來源，檢查 `Investor Watch` 的個人疑問是否已出現可核實之新 Evidence，未達標則維持安靜。

## 3. 執行管線
由 [scripts/run-today-verify-ai.py](../../scripts/run-today-verify-ai.py) 動態讀取上述兩份 `SKILL.md` 規則，透過 `serve.ps1` 之 `/api/today-verify/check` 與 `/api/today-verify/watch` 端點按需呼叫（零排程消耗、零付費資料源）。
