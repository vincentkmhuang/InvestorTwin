---
name: company-deep-dive
version: "1.0"
tier: optional
origin_reference: anthropics/financial-services/plugins/vertical-plugins/equity-research/commands/initiate.md
subordinate_to:
  - docs/Investor Twin Handbook V2.0.md
  - docs/INVESTOR_TWIN_STATUS_AND_DECISIONS.md
  - workflows/market-research/agents/research-orchestrator.md
data_source_policy: public-only (D-004)
---

# Skill: `company-deep-dive` — 單公司商業模式與長期體質深拆（選用技能｜D-016）

## 1. 目標與適用時機
本技能將 Anthropic `equity-research` 的 `/initiate`（Initiating Coverage 深度剖析框架）本土化改造為 **Investor Twin 單公司體質深拆 SOP**，並**徹底移除賣方券商的買賣評級、目標價與短期操作口吻**（`Impact ≠ Recommendation`）。

- **何時勾選**：當你已從產業卡片鎖定 1–2 家核心標的（準備評估是否納入 Core 8–10 年／Satellite 3–5 年觀察名單，或準備進入估值案例前），想把單一公司的商業模式、護城河實證、資本配置品質與經營團隊紀錄一次拆透時啟用。
- **核心原則**：嚴格遵守四級證據分離（`[FACT]` / `[ESTIMATE]` / `[INFERENCE]` / `[UNKNOWN]`），所有查無一手公開佐證之數字一律標示 `[UNSOURCED]`，嚴禁猜補。僅採免費合法公開來源（MOPS 年報與財報附註、公司 IR、法說會官方逐字稿、TWSE/TPEx、SEC 10-K/20-F），不依賴付費機構資料庫。

---

## 2. 必查五大深拆維度

### Step 1｜商業模式與營收結構拆解（Business Model & Revenue Mix）
以最近 1–3 年年報／季報與法說會資料查核：
1. **產品線／業務別營收佔比與毛利率差異**：確認本次研究主題對該公司究竟是「核心主引擎」還是「佔比微小的題材小菜」（對齊 L1–L4 驗證）。
2. **營收品質與週期屬性**：區分經常性／長約／高轉換成本收入，或高度依賴單一景氣循環／資本支出週期的專案收入。
3. **單位經濟與獲利槓桿**：毛利率與營業利益率隨產能利用率或產品組合變化的歷史彈性（標明 `[FACT]` 年份與數字）。

### Step 2｜客戶與供應商集中度與議價能力（Concentration & Bargaining Power）
查核年報「重要進銷貨客戶名單」與法說會揭露：
1. **大客戶集中度**：前 1–3 大客戶營收佔比（若揭露）；單一關鍵客戶砍單或轉單對獲利的潛在衝擊。
2. **上游關鍵料件／設備依賴**：是否受制於單一上游供應商、關鍵耗材或先進製程產能分配。
3. **定價權與成本轉嫁能力**：過去原料漲價、匯率波動或關稅變動期間，公司毛利率是否具備轉嫁能力（附歷史年度實證，查無則標 `[UNSOURCED]`）。

### Step 3｜10 年財務體質與資本配置品質（10-Year Quality & Capital Allocation）
以 Investor DNA（Handbook 4.4）視角檢視長期複利品質：
1. **長期獲利穩定性**：近 5–10 年營收、EPS、毛利率與營業利益率軌跡；景氣低谷年度是否仍具獲利與正現金流能力。
2. **資本報酬與現金流轉換**：ROE／ROIC 趨勢、營業現金流對淨利轉換率（OCF / Net Income）、自由現金流（FCF）是否長期能支應資本支出與現金股利。
3. **資本配置紀錄**：股利發放率紀律、資本支出（CapEx）的歷史回收紀錄、是否頻繁增資稀釋股本，以及歷史併購是創造綜效還是認列商譽減損。

### Step 4｜經營團隊紀錄與公司治理（Management Track Record & Governance）
1. **法說會指引兌現度（Guidance Track Record）**：過去 4–8 季管理層對營收、毛利率或新產品量產時程的說法，與後續實際財報是否一致（區分「穩健保守」或「反覆遞延」）。
2. **治理結構與利益一致性**：主要大股東持股、董監酬金／庫藏股或現金股利政策是否對小股東友善、資訊揭露透明度。
3. **Investor DNA 紅線覆核**：再次確認是否觸犯 Handbook 4.5 排除條款（無營收、興櫃、無營收新藥生技、非例外 KY 股）。

### Step 5｜Core / Satellite 結構屬性定性（非買賣建議）
依上述一手事實，中性歸納該公司屬於：
- **偏向 Core（8–10 年長抱結構）特徵**、**偏向 Satellite（3–5 年成長循環）特徵**、或 **資料不足尚無法定性（`UNKNOWN`）**。
- 明確列出「若要升級為正式 Investment Case，仍缺哪 2–3 項關鍵一手數據」。

---

## 3. 禁止事項（Constitutional Guardrails）
- **嚴禁**輸出買進／賣出／持有評級、目標價、建議倉位比例或進出場時機（`Impact ≠ Recommendation`）。
- **嚴禁**將券商報告預測或媒體專訪口頭願景當作 `[FACT]`；所有非一手數據須降級標註或標為 `[UNSOURCED]`。

---

## 4. 標準輸出格式（整合於 `research-brief.md` 延伸章節）
1. **單公司商業模式與營收主軸表**（產品／應用｜營收佔比｜毛利貢獻特徵｜主題暴露層級 L1–L4｜來源與 `asOf`）
2. **集中度與議價能力評估**（客戶集中度｜供應商瓶頸｜歷史轉嫁實證｜風險等級）
3. **長期體質與資本配置檢核表**（ROE/ROIC｜OCF/NI 轉換｜FCF 與 CapEx 紀律｜配息紀錄｜Guidance 兌現度，缺漏標 `[UNSOURCED]`）
4. **Core / Satellite 結構定位與未補缺口清單**（嚴格分離 `[FACT]` 與 `[INFERENCE]`）
