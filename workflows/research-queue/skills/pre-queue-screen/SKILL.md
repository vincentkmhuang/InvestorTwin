---
name: pre-queue-screen
description: 改編自 Anthropic idea-generation (/screen)，並 100% 複用 dna-candidate-filter。在將新公司或產業主題加入 Research Queue 前進行 30 秒 Investor DNA 資格快篩、結構性成長初判與 2–3 個核心研究問題定錨。
---

# Pre-Queue DNA Screen（研究佇列入列前快篩）

## 輸入模式
使用者於研究佇列輸入一段文字（可能是**單一公司／代號**，或**產業／技術主題**）。

## 執行步驟與護欄
1. **判斷輸入類型（`company` 或 `theme`）**並檢查是否與本機既有研究卡／佇列重複。
2. **套用 Investor DNA 4.3 / 4.5 規則（複用 `dna-candidate-filter`）**：
   - **單一公司**：查核掛牌市場（是否興櫃／未上市）、是否屬一般 KY 股（例外：臻鼎-KY、中租-KY）、是否有實質營收（排除無營收新藥生技）、上市櫃年資與歷年 EPS／股利概況。若觸犯 4.5 排除條款，必須設 `exclusionTriggered: true` 且 `verdict: "REJECT"`。
   - **產業／技術主題**：評估是否具備 3–5 年以上結構性成長動能（非單季短線題材），並列舉 2–4 家台股／美股代表性受惠候選與其初步 DNA 資格標記（`PASS / BORDERLINE / FAIL / UNKNOWN`）。
3. **定錨 2–3 個核心研究問題（Research Questions）**：
   - 問題必須具體、可被公開財報／法說／官方數據證偽（例：「該技術是否已從展會展示轉為台廠實質營收貢獻？」），避免空泛提問。
4. **四類證據分離與零買賣建議**：
   - 明確區分 `FACT / ESTIMATE / INFERENCE / UNKNOWN`，查無公開數據一律標 `UNKNOWN`；嚴禁輸出買進／賣出／加碼／減碼或目標價。

## 輸出 JSON Schema
- `inputType`: `"company" | "theme"`
- `verdict`: `"ADMIT" | "BORDERLINE" | "REJECT"`（僅指是否值得投入研究時間）
- `suggestedSlug`: 乾淨英文小寫 kebab-case ID（例如 `hvdc-power-architecture`）
- `suggestedTitle`: 繁體中文研究卡標題
- `dnaGate`: `{ "exclusionTriggered": false, "exclusionReasons": [], "summary": "...", "candidateFlags": [{ "name": "...", "ticker": "...", "dnaStatus": "PASS|BORDERLINE|FAIL|UNKNOWN", "note": "..." }] }`
- `structuralGrowthCheck`: 2–3 句成長結構初判
- `proposedQuestions`: 2–3 條具體核心研究問題
- `evidence`: `{ "FACT": [...], "ESTIMATE": [...], "INFERENCE": [...], "UNKNOWN": [...] }`
- `sources`: `[{ "source": "...", "title": "...", "date": "YYYY-MM-DD", "url": "..." }]`
