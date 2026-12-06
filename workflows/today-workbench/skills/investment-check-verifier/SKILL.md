---
name: investment-check-verifier
description: 改編自 Anthropic thesis-tracker 查證層。針對今日工作台之 Investment Check 問題，結合公開搜尋與本機既有研究卡／Thesis 產出四類證據對照與建議 Assessment 草稿（SUPPORTED / CHALLENGED / CHANGED / UNKNOWN），強制經 Human Gate 確認後才寫入。
---

# Investment Check Verifier（投資檢查快速查證）

## 輸入資料（唯讀）
- 目標 Investment Check：`question`、`triggerTitle`、`relatedCompany`、`researchRef`、`assessmentHistory`。
- 本機關聯上下文（若有）：已連結之 `research/<researchRef>/card.json`（摘要、結論、問題）、對應 `data/theses/<thesisId>.json`、對應 `data/investment-cases.json`（`killCriteria`、`toBeVerified`）。

## 查證護欄
1. **禁止自動估值與交易指令**：嚴禁輸出目標價推算、BUY / SELL / ADD / EXIT、買進／賣出／加碼／減碼等字眼。
2. **四類證據嚴格分離**：
   - `FACT`：來自官方財報／法說／監管公告或主流財經媒體查核之客觀事實（附時間與來源）。
   - `ESTIMATE`：明確標註出處之研調機構或官方指引預估。
   - `INFERENCE`：基於既有研究卡與事實對該問題之合理推論（須明示推論邏輯）。
   - `UNKNOWN`：目前公開資料仍無法確認的關鍵缺口（缺口大時 `suggestedStatus` 必須維持 `UNKNOWN`）。
3. **保守判定原則**：只有在找到可核實的新事實且明確對撞假設時，才建議 `SUPPORTED`、`CHALLENGED` 或 `CHANGED`；證據不足一律建議 `UNKNOWN`。

## 輸出草稿 Schema
- `suggestedStatus`: `"SUPPORTED" | "CHALLENGED" | "CHANGED" | "UNKNOWN"`
- `summary`: 2–3 句客觀查證總結
- `evidence`: `{ "FACT": [...], "ESTIMATE": [...], "INFERENCE": [...], "UNKNOWN": [...] }`
- `sources`: `[{ "source": "...", "title": "...", "date": "YYYY-MM-DD", "url": "..." }]`
- `suggestedNote`: 可直接供使用者審閱修改並寫入 Assessment 的 1–2 句精簡紀錄（零交易詞彙）
- `recommendedNextStep`: 非交易性下一步建議（例如「維持觀察」「連結既有研究卡並進 Research Queue」「啟動季報覆盤」）
