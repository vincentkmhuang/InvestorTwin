---
name: model-audit
version: "1.0"
origin_reference: anthropics/financial-services/plugins/agent-plugins/model-builder/skills/audit-xls/SKILL.md
subordinate_to:
  - docs/Investor Twin Handbook V2.0.md (Ch. 3.6 H4, Ch. 8.1)
  - workflows/model-builder/agents/valuation-orchestrator.md
deterministic_engine: scripts/model-builder-engine.py
---

# Skill: `model-audit` — 估值模型數學與邏輯獨立稽核

## 1. 目標
繼承 Anthropic `audit-xls` 的核心安全網精神，但從「只查 Excel 公式」升級為「**直接稽核 InvestorTwin 估值草稿與 `data/investment-cases.json` 的數學合理性、單位一致性、假設邊界與證據紀律**」。

> **強制原則**：任何估值草稿在進入 Checkpoint 2（人工審核入庫）前，**必須**通過本稽核；若出現任何 `CRITICAL` 等級錯誤，系統必須明確警告並阻擋直接入庫。

---

## 2. 三級嚴重度定義

- **`CRITICAL`（阻擋級錯誤）**：數學無意義、符號顛倒或嚴重邏輯違規（例如：負本益比算出負股價、`WACC ≤ terminalGrowthRate` 導致分母 ≤ 0、流通股數 ≤ 0、安全邊際超出 `[0, 0.8]` 合理區間）。
- **`WARN`（警示級異常）**：數值雖可計算但高度偏離常識或資料治理不完整（例如：`Bear > Base` 或 `Base > Bull` 順序顛倒、缺少 `asOf` 或 `sourceType`、DCF 終值佔企業總價值 > 85%、P/B 倍數與 ROE 邏輯嚴重背離、不同估值方法算出的 Base 差距超過 2 倍、主方法尚未啟用計算）。
- **`PASS`（通過）**：結構、公式邊界、順序與來源追蹤均符合規範。

---

## 3. 十大必查項目（實作於 `scripts/model-builder-engine.py --mode audit`）

1. **非正值與符號檢查**：`reasonablePE`、`historicalPE*`、`reasonablePB`、`reasonableEVEBITDA`、`reasonableEVSales`、`sharesOutstanding`、`currentPrice` 不可 ≤ 0；計算出的 `bear / base / bull / buyUnder` 不可 < 0。
2. **區間單調性檢查**：若同方法同時有 `bear`、`base`、`bull`，必須滿足 `bear <= base <= bull`（嚴防上下限填反）。
3. **折現分母安全檢查（DCF / DDM）**：
   - DCF 必須滿足 `discountRate > terminalGrowthRate` 且 `discountRate > 0`、`terminalGrowthRate <= 0.05`（超過 5% 永續成長率給 `WARN`，避免超越名目 GDP 假設）。
   - DDM 必須滿足 `requiredReturn > dividendGrowthRate`。
4. **終值權重過高警示（DCF）**：若終值現值佔總企業價值超過 `80%`，發 `WARN`（提醒投資人此 DCF 結果高度受終端假設主導，應以 P/E 或 EV/EBITDA 交叉檢核）。
5. **跨方法一致性檢查**：比較 `primaryMethod`、`secondaryMethod`、`crossCheckMethod` 算出之 `base`；若最大值 / 最小值 > `1.8`，發 `WARN` 要求解釋差異原因。
6. **PB / ROE 邏輯常識檢查**：若同時填寫 `ROE` 與 `reasonablePB`，計算隱含要求報酬 `ROE / reasonablePB`；若過低（如 < 3%）或極端失衡，發 `WARN`。
7. **安全邊際區間檢查**：`marginOfSafety` 必須落於 `[0, 0.75]`；若未設定安全邊際，發 `WARN`。
8. **來源與時效完整度檢查（Handbook H4）**：凡有填寫 `value` 的輸入欄位，必須同時具備合法 `sourceType`（`user | research | external | system`）與 `asOf` 日期；缺漏者發 `WARN`。
9. **Profile 確認檢查**：若 `valuationProfile.userConfirmed !== true`，發 `WARN` 提醒不可寫入 Case-level `base / buyUnder`。
10. **零報牌語言檢查**：掃描說明文字與結論，確保不含買進／賣出／目標價／強烈推薦等違禁詞。
