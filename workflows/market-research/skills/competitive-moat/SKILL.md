---
name: competitive-moat
version: "1.0"
origin_reference: anthropics/financial-services/plugins/vertical-plugins/financial-analysis/skills/competitive-analysis/SKILL.md
subordinate_to:
  - docs/Investor Twin Handbook V2.0.md
  - workflows/market-research/agents/research-orchestrator.md
data_source_policy: public-only (D-004)
---

# Skill: `competitive-moat` — 競爭格局與護城河評估

## 1. 目標
釐清目標產業中的主要玩家、真實競爭壁壘與近期策略動作，判斷一家公司究竟是**具備 3–10 年可持續優勢（符合 Core 8–10 年 / Satellite 3–5 年持有週期）**，還是只靠短期缺貨或題材受益。

---

## 2. 兩段式檢查點（保留 Anthropic 最核心紀律）
- **Phase 1（確認對手清單與比較軸線）**：在 `research-orchestrator` 的 Checkpoint 1 中，先確認要比較的「主角 vs. 對手群」（或同業橫向矩陣）與關鍵比較維度，避免展開後才發現漏掉關鍵競爭者（如日系／韓系／陸系替代對手）。
- **Phase 2（核准後深挖）**：只以核准後的對手名單與比較軸線進行一手查核。

---

## 3. 必查維度與執行步驟

### Step 1｜主要玩家定位矩陣（Player Positioning）
列出核心玩家（含美股／海外領先者與台股主要競爭者），對照：
- 核心產品／在價值鏈中的位置
- 公開可驗證的市佔率或市場地位（若無官方／權威統計則標 `[UNSOURCED]`）
- 主要終端客戶群與綁定深度
- 核心營收來源佔比（確認該主題對公司是「主菜」還是「微不足道的小菜」）

### Step 2｜護城河與競爭基礎（Basis of Competition）
逐項檢驗該產業決勝點屬於哪幾類，並以 `[FACT]` 佐證：
1. **技術與良率門檻**：專利、製程微縮、光電／材料配方、長期良率累積。
2. **客戶認證與轉換成本**：是否需 1–2 年以上驗證周期、是否深度嵌入客戶規格。
3. **規模經濟與資本密度**：產能擴張門檻、折舊與單位成本優勢。
4. **生態系／標準鎖定**：是否掌握產業標準或軟硬整合平台。

### Step 3｜近期策略動作與威脅辨識（Strategic Moves & Threats）
回顧過去 6–12 個月的一手公告（財報、法說會、資本支出、併購、合作聯盟），重點回答：
- 領先者是在**擴大護城河**，還是面臨**後進者追趕／技術路線替代**？
- 是否出現可能觸發既有 Thesis `invalidationConditions` 的競爭訊號（例如：關鍵客戶導入第二供應商、替代技術提前商業化、價格戰）？

---

## 4. 標準輸出格式
1. **競爭定位對照表**（公司｜市場｜價值鏈位置｜主題營收佔比｜護城河類型｜驗證狀態｜來源與 `asOf`）
2. **護城河強弱與可持續性評析**（對應 Core 8–10 年／Satellite 3–5 年視角，嚴格標註 `[FACT]` 與 `[INFERENCE]`）
3. **反面威脅與替代風險清單**（刻意尋找挑戰既有 Thesis 的反證）
