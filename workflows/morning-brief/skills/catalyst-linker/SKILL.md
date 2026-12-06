---
name: catalyst-linker
description: 改編自 Anthropic catalyst-calendar。將未來 5–10 天重要事件與本機持股、投資個案、Thesis 待驗證項目連結，凸顯「為什麼這件事跟我的假設有關」。
---

# Catalyst Linker（假設導向催化劑日曆）

## 執行規則
1. **嚴格時效濾網**：僅保留日期 `>= briefDate` 的未來 5–10 天已確認事件（央行會議、CPI/NFP、台股月營收截止日、追蹤標的財報／法說／主要客戶發表會），嚴禁列入過去日期。
2. **個人化關聯標註**：若該事件直接影響本機 `data/portfolio.json`、`data/investment-cases.json` 或 `data/theses/*.json` 中的任一標的／假設，必須標註對應 ID 與一句具體的「**假設檢驗點（`linkedVerifyPoint`）**」。
3. **誠實缺漏**：僅在具明確因果關聯時填寫 `caseId` / `thesisId` / `researchId` / `ticker`，無關之總經事件維持 `null`，絕不牽強附會。

## 輸出欄位規範（併入 `upcomingEvents[]`）
- `ticker`: 關聯標的代號（無則 `null`）
- `caseId`: 對應既有 `Investment Case ID`（無則 `null`）
- `researchId`: 對應既有 `Research Card ID`（無則 `null`）
- `thesisId`: 對應既有 `Thesis ID`（無則 `null`）
- `linkedVerifyPoint`: 1 句具體說明「此事件將檢驗哪條 `toBeVerified` 或 `killCriteria`」（不含買賣建議；若無對應則 `null`）。
