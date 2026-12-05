---
name: dna-valuation-check
version: "1.0"
origin_reference: anthropics/financial-services/plugins/vertical-plugins/financial-analysis/skills/comps-analysis/SKILL.md
subordinate_to:
  - docs/Investor Twin Handbook V2.0.md (Ch. 4.1, 4.4)
  - workflows/market-research/agents/research-orchestrator.md
data_source_policy: public-only (D-004; no CapIQ/FactSet assumption)
---

# Skill: `dna-valuation-check` — Investor DNA 基本面與估值檢核

## 1. 目標
取代 Anthropic 原本仰賴 CapIQ／FactSet MCP 的賣方同業倍數表（`comps-analysis`），改以**公開合法資料**與 **Investor Twin Handbook 4.4 指定指標**，檢核候選公司的長期財務體質、歷史估值區間與左側安全邊際觀察背景。

> **嚴正邊界**：本技能只負責整理客觀財務數據、估值相對位置與離群異常標記，**絕不給出目標價、合理買點或買賣建議**（`Impact ≠ Recommendation`）。

---

## 2. 必須檢核的 Investor DNA 指標（Handbook 4.4）

針對每一家通過初步範圍確認的核心觀察公司，依下列欄位檢核：

| 類別 | 核心指標 | 檢核重點（成長型＋左側交易視角） |
|---|---|---|
| **長期獲利穩定度** | 10 年 EPS 趨勢（含近年度與最新季報） | 確認是長期能穩定賺錢的複利企業，還是單年題材暴衝或虧損公司 |
| **股東回饋紀律** | 歷年股利發放紀錄與股利殖利率 | 檢核配息連續性，對照大／中／小型股門檻 |
| **成長動能** | 營收規模與 YoY 成長率、毛利率／營益率變化 | 確認成長是來自本業放量，還是業外收益 |
| **歷史估值區間** | 本益比（P/E）、P/E River 相對位置 | 目前處於歷史區間低檔、中軸、還是高檔溢價？ |
| **資產與週期估值** | 股價淨值比（P/B）、P/B River 相對位置、ROE | 特別適用於資本密集或景氣循環供應鏈標的 |
| **技術面背景（僅觀察）** | Bollinger Bands ±2 相對位置 | 僅作左側交易之價格位置觀察參考，不作為買賣訊號 |

---

## 3. 無付費資料庫下的查核紀律（遵循 D-004）
1. **資料來源優先**：MOPS 財報／公開資訊觀測站、證交所／櫃買中心公開資訊、公司官網 IR 年報與法說簡報、SEC EDGAR（美股）、以及可追溯日期的權威公開財經數據頁。
2. **嚴禁腦補歷史 10 年數據**：
   - 若公開搜尋只能確認最近 1–3 年財報，而無法完整驗證連續 10 年／15 年 EPS 與股利，**必須誠實標註 `[PARTIAL]` 或 `[UNSOURCED]`（寫明已驗證區間，例如「僅驗證 2022–2025，完整 10 年待人工於財報網站核對」）**。
   - **絕對不可憑記憶補寫舊年度 EPS、股利或 P/E River 區間。**
3. **離群值與定義一致檢查（保留 `comps-analysis` 精華）**：
   - 比較同業時，必須統一標明口徑（TTM vs. Forward、稀釋 EPS vs. 基本 EPS、幣別 TWD vs. USD、基準日期 `asOf`）。
   - 若某公司虧損（負 EPS）導致 P/E 無意義，或本益比因題材極度偏離同業中位數，必須明確標記為 `[OUTLIER]` 並說明原因。

---

## 4. 標準輸出格式
1. **同業基本面與估值檢核表**（含口徑說明、幣別、`asOf` 日期與 `[FACT]`/`[ESTIMATE]`/`[UNSOURCED]` 標記）
2. **離群值與財務警訊說明**（例如：營收成長但毛利下滑、高本益比已高度定價未來題材、虧損無本益比支撐）
3. **待人工補核欄位清單**（明確列出哪些歷史 10 年資料或 P/E River / Bollinger Bands ±2 圖表需由使用者於慣用看盤／財報工具做最終確認）
