---
name: multi-method-valuation
version: "1.0"
origin_reference: anthropics/financial-services/plugins/agent-plugins/model-builder/skills/dcf-model/SKILL.md
subordinate_to:
  - docs/Investor Twin Handbook V2.0.md (Ch. 4.1, 4.4, 8.1)
  - workflows/model-builder/agents/valuation-orchestrator.md
deterministic_engine: scripts/model-builder-engine.py
---

# Skill: `multi-method-valuation` — 多重估值、敏感度矩陣與反推預期

## 1. 目標
直接對齊 InvestorTwin [investment-cases.json](../../../data/investment-cases.json) 既有的 **8 種估值方法架構**，建立「**主方法＋輔方法＋交叉檢核**」的多重估值視角，並透過確定性腳本產出 **Bear / Base / Bull 區間、安全邊際 `buyUnder`、2D 敏感度矩陣與現價反推隱含預期（Reverse Valuation）**。

> **嚴禁單點目標價與報牌**：所有輸出必須以「假設條件 → 對應區間」表達，明確指出「哪些假設必須成立，該區間才成立」。

---

## 2. 支援之 8 種標準估值方法（由 `model-builder-engine.py` 確定性計算）

| 方法名稱（與 `investment-cases.json` 鍵名一致） | 適用公司類型 | 核心公式與輸入 | 特別注意事項 |
|---|---|---|---|
| **`Historical PE`** | 獲利穩定、具 5–10 年歷史倍數區間之台美股（最貼合 **P/E River**） | `referenceEPS × historicalPE{Bear, Base, Bull}` | 須註明 `referenceEPS` 是 TTM、近一年 FY 或週期常態化 EPS |
| **`Forward PE`** | 高成長且有明確近 1–2 年營運能見度之公司 | `forwardEPS × reasonablePE`（可附 Bear/Bull 區間） | `forwardEPS` 屬 `[ESTIMATE]`／`[ASSUMPTION]`，不可偽裝為 `[FACT]` |
| **`PB / ROE`** | 資本密集、循環股或金融股（貼合 **P/B River**） | `BVPS × reasonablePB`（同步檢核 `ROE` 是否支持該 P/B） | 若 `reasonablePB` 遠高於 `ROE / Ke` 常識範圍，須由 `model-audit` 警示 |
| **`DCF`** | 現金流穩定可預測之複利型公司（Core 8–10 年） | 兩階段簡化 FCF 折現（預測期 5 年＋Gordon 終值），扣除淨負債除以股數 | **強制檢查 `discountRate > terminalGrowthRate`**；必附 WACC × g 敏感度表 |
| **`EV/EBITDA`** | 資本支出高、折舊影響 EPS 之製造／基礎設施大廠 | `(EBITDA × reasonableEVEBITDA - netDebt) / sharesOutstanding` | 須統一單位（例如金額皆為億元、股數為億股） |
| **`EV/Sales`** | 高速擴張期、短期毛利波動但營收具代表性之輔助檢核 | `(revenue × reasonableEVSales - netDebt) / sharesOutstanding` | 僅宜作輔助交叉檢核，不建議作為高風險單一主方法 |
| **`Dividend Discount`** | 高配息率、成熟穩定配息標的 | Gordon Growth Model：`DPS × (1 + g) / (requiredReturn - g)` | **強制檢查 `requiredReturn > dividendGrowthRate`** |
| **`NAV`** | 控股、資產股或具明確資產淨值標的 | `(assetValue - liabilities) / sharesOutstanding` | 資產重估須註明依據 |

---

## 3. 必備三大左側交易視角（數學邏輯核心）

1. **安全邊際對照（Margin of Safety）**
   - 依使用者設定之安全邊際（例如 `marginOfSafety = 0.20`），由腳本計算 `buyUnder = base × (1 - marginOfSafety)`，並與 `currentPrice`（附基準日）計算當前折溢價幅度 `currentDiscount`。
   - 明確聲明：`buyUnder` 是投資人自設的「假設邊際參考線」，**不是自動下單點位或買進指令**。
2. **2D 敏感度矩陣（Sensitivity Grid）**
   - 針對主估值法產生 3×3 或 5×5 雙維度矩陣（例如：`Forward EPS` × `合理 P/E`，或 `WACC` × `永續成長率`），直覺呈現「假設稍微下修時，合理區間會下移多少」。
3. **現價反推隱含預期（Reverse Valuation）**
   - 給定當前股價 `currentPrice`，由腳本反推：
     - 若以歷史中位數 P/E 來看，目前股價隱含了多少 **隱含 EPS（Implied EPS）**？
     - 若以目前預估 EPS 來看，目前股價隱含了多少倍 **隱含 P/E（Implied P/E）**？
     - 若採 DCF（固定 WACC 與終端成長率），目前股價反推隱含了未來 5 年多少 **隱含 FCF 年複合成長率（Implied 5Y FCF CAGR）**？
   - 幫助左側投資人一眼看穿「市場是否已把未來 3 年最樂觀的情境全部提前算進股價裡」。
