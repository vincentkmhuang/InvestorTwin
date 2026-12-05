---
name: financial-quality-bridge
version: "1.0"
origin_reference: anthropics/financial-services/plugins/agent-plugins/model-builder/skills/3-statement-model/SKILL.md
subordinate_to:
  - docs/Investor Twin Handbook V2.0.md
  - workflows/model-builder/agents/valuation-orchestrator.md
data_source_policy: public-only (D-004; no CapIQ/Daloopa assumption)
---

# Skill: `financial-quality-bridge` — 獲利品質與自由現金流橋接

## 1. 目標
取代投行級動輒 500 列的完整三表預測模型，改為專為成長型左側投資人設計的「**三表品質與現金流橋接檢核**」，回答三個最核心的財務真實性問題：
1. **獲利含金量**：帳面淨利（Net Income / EPS）有多少真的轉成營業現金流（OCF）？
2. **擴產與現金消耗**：資本支出（CapEx）有多重？扣除 CapEx 後的自由現金流（FCF）是正數還是靠舉債／增資撐出來？
3. **資產負債表安全邊際**：手頭現金與淨負債（Net Debt）能否撐過產業換代空窗期？

---

## 2. 必查公開欄位（近 3–5 年＋最新季累計，缺漏標 `[UNSOURCED]`）

| 財務維度 | 必查欄位 | 品質檢核指標（由確定性腳本計算） |
|---|---|---|
| **損益品質（IS）** | 營收、毛利／毛利率、營業利益／營益率、稅後淨利、稀釋 EPS | 營收成長 vs. 毛利率趨勢（檢核是規模經濟還是殺價換量） |
| **現金流橋接（CF）** | 營業現金流（OCF）、資本支出（CapEx）、自由現金流（`FCF = OCF - CapEx`）、發放現金股利 | **現金轉換率**（`OCF / Net Income`）與 **FCF 轉換率**（`FCF / Net Income`） |
| **資產負債安全度（BS）** | 現金及約當現金、總計息負債、淨負債（`Total Debt - Cash`）、股東權益、流通在外股數、每股淨值（BVPS）、ROE | 淨現金部位／負債比、高資本支出期間是否有稀釋股本風險（增資／CB 轉換） |

---

## 3. 嚴格防呆規則
1. **單位與口徑統一**：所有金額統一換算為「億元（TWD）」或「百萬美元（USD）」並明確標示；每股指標（EPS / BVPS / DPS）以元計價。禁止千元與億元混用。
2. **正負號紀律（繼承 `audit-xls` 精華）**：
   - `CapEx` 欄位一律以**正數**紀錄支出規模，公式固定為 `FCF = OCF - CapEx`（若外部財報以負數列示投資現金流出，轉換時須明確驗證方向，避免負負得正把 CapEx 變成現金流入！）。
3. **缺項零猜補**：若最新季度尚未揭露完整現金流量表或細項負債，一律填 `null` 並標 `[UNSOURCED]`，不可用去年比例硬推充當 `[FACT]`。

---

## 4. 標準輸出格式
1. **歷史財務品質與現金流橋接表**（附 `asOf`、幣別、單位與來源）
2. **三大財務健康度診斷**（獲利含金量、CapEx 擴張壓力、資產負債表防禦力）
3. **供後續估值使用的基準 `[FACT]` 錨點清單**（最新 TTM / FY EPS、BVPS、ROE、FCF、Net Debt、Shares）
