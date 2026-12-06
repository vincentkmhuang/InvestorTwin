---
name: earnings-preview-trigger
description: 改編自 Anthropic earnings-preview（條件式 7 日觸發版）。僅當持股或追蹤個案在未來 7 天內有財報、法說會或關鍵月營收截止日時，自動附上 2–4 個必看檢驗指標，平時完全隱藏。
---

# Earnings Preview Trigger（7 日內財報／法說條件式前瞻）

## 條件觸發規則（缺一不可）
1. 事件日期必須落在 **`briefDate` 至 `briefDate + 7 天`** 之間（含當日）。
2. 事件類型須為 `earnings`（財報、法說會、關鍵月營收公告）或直接關聯持股／個案的重大業績里程碑。
3. 事件必須關聯至本機真實存在的持股或追蹤 `Investment Case`（具備有效 `caseId` 或 `ticker`）。

## 內容護欄
- **零捏造共識數字**：嚴禁自行編造外資共識 EPS 或目標價；前瞻看點優先擷取自該個案既有的 `toBeVerified`、`killCriteria` 與核心估值假設（如毛利率警戒線、水冷佔比、OCF／FCF 轉換率、CapEx 指引），或引用即時搜尋確實查得之官方指引。
- **精簡上限**：每個符合條件的事件最多輸出 **2–4 條**精簡 `previewCheckpoints`（每條 ≤ 45 字），不與深度研究報告混淆。
- **平時安靜**：若未來 7 天內無持股／個案之財報或關鍵營收事件，所有事件的 `previewCheckpoints` 一律維持空陣列 `[]`。
