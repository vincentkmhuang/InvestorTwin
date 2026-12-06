# Morning Brief Financial Skills Workflow（Rev A8+｜D-013）

> 本工作流為 Investor Twin 每日晨報（Morning Brief）之規格書，改編自 Anthropic `financial-services-plugins`（`equity-research`），並嚴格本土化對齊 [Investor Twin Handbook V2.0](../../docs/Investor%20Twin%20Handbook%20V2.0.md)。

## 1. 憲法邊界（不可逾越）
- **Detect，不 Decide**：Morning Brief 只負責偵測過去 24–48 小時對投資人有意義的變化與未來 5–10 天的催化劑，**絕不輸出買賣建議（Impact ≠ Recommendation）**。
- **唯讀本機投資資料（Read-Only Context）**：管線可讀取本機 `data/portfolio.json`（若有）、`data/investment-cases.json`、`data/theses/*.json`、`research/*/card.json` 與 `data/investor-watch.json`，但**嚴禁自動寫入或修改**上述任何檔案（包含禁止自動調整 `Thesis.status`、禁止自動建立研究卡或部位決策）。
- **四類證據與 `[UNSOURCED]`**：所有外部新聞與報價須經主流來源核對；個人疑問（Investor Watch）與假設影響推論皆須標示為未證實或 `INFERENCE`，找不到來源時標示 `[UNSOURCED]`。
- **不干擾市場頭條排序**：個人持股與投資個案僅用於 `Today's 3 Things`、催化劑標註與條件式前瞻看點，不得將冷門個股公告硬塞進「台灣前五大／全球前五大」市場頭條。

## 2. 與 Anthropic 原版對照表

| 本專案技能 | 對應 Anthropic 原版 | 保留精華 | 切除／本土化改寫 |
| :--- | :--- | :--- | :--- |
| `skills/coverage-pulse/SKILL.md` | `equity-research/morning-note` | 覆蓋標的／持股隔夜動態優先掃描 | 徹底移除 `Trade Ideas`（買賣點子），改為客觀事件＋下一步研究導流；無重大變化保持安靜 |
| `skills/catalyst-linker/SKILL.md` | `equity-research/catalyst-calendar` | 未來事件直接對齊假設檢驗點 | 綁定本機 `caseId` / `thesisId` / `toBeVerified`，並嚴格過濾已過期日期 |
| `skills/thesis-signal-detector/SKILL.md` | `equity-research/thesis-tracker` | 拿新事件比對 Pillars 與 Kill Criteria | 僅保留「偵測與預警層」，禁止自動改寫 Thesis Conviction 或 Status |
| `skills/earnings-preview-trigger/SKILL.md` | `equity-research/earnings-preview` | 財報／法說前整理 2–4 個核心觀察指標 | 改為**7 天內條件式觸發**，平時完全隱藏；指標取自本機個案假設，嚴禁捏造市場共識數字 |

## 3. 執行管線
由 [scripts/generate-morning-brief-ai.py](../../scripts/generate-morning-brief-ai.py) 動態讀取本目錄下 4 份 `SKILL.md` 規則摘要，併入每日 08:00 排程之兩段式 Gemini 搜尋與結構化抽取流程，輸出完全向下相容 Rev A8 的 `data/morning-brief.json`。
