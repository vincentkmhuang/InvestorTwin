---
name: coverage-pulse
description: 改編自 Anthropic morning-note。掃描過去 24–48 小時經主流媒體證實之事件，優先偵測是否涉及本機 Core/Satellite 持股與追蹤投資個案，並精準填入 Today's 3 Things（零買賣建議，無變化則保持安靜）。
---

# Coverage Pulse（持股與追蹤個案優先偵測）

## 觸發與資料來源
- 讀取本機唯讀清單：`data/portfolio.json`（Core 8–10 年／Satellite 3–5 年持股）、`data/investment-cases.json`（已建模標的）、`research/*/card.json`。
- 搭配即時搜尋結果（過去 24–48 小時主流權威財經媒體與官方公告）。

## 篩選規則
1. **高訊噪比門檻**：僅收錄對核心營收、毛利、供應鏈地位、法說展望、重大資本支出或主要客戶（如 NVIDIA / CSP / 晶圓代工龍頭）有實質影響的事件。
2. **禁止硬湊與雜訊**：若過去 48 小時無涉及持股或個案的實質事件，`today3Things` 可誠實輸出 `0` 件，絕不拿一般市場頭條或未經雙來源證實的 Investor Watch 疑問湊數。
3. **禁止扭曲 Top 5**：冷門個股消息只放在 `today3Things`，不得擠掉台灣／全球前五大市場頭條。

## 輸出欄位規範（併入 `today3Things[]`）
- `signalType`: `"coverage_pulse"` 或 `"research_update"`
- `ticker`: 標的代號（僅限本機持股／個案中真實存在者，無則 `null`）
- `caseId`: 對應之既有 `Investment Case ID`（無則 `null`）
- `researchId`: 對應之既有 `Research Card ID`（無則 `null`）
- `nextAction`: 單句非交易性下一步（例如「開啟雙鴻個案核對 Q4 毛利率預期」「進今日工作台建立 Investment Check」），**嚴禁出現買進／賣出／加碼／減碼字樣**。
