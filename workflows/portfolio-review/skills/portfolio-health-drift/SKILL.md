---
name: portfolio-health-drift
version: "1.0"
execution: deterministic-only
origin_reference: anthropics/financial-services/plugins/vertical-plugins/wealth-management/skills/portfolio-rebalance/SKILL.md + D-011 cross-case staleness
subordinate_to:
  - docs/Investor Twin Handbook V2.0.md
  - docs/INVESTOR_TWIN_STATUS_AND_DECISIONS.md
data_source_policy: local-read-only (D-004, D-007)
writes_canonical_data: false
---

# Skill: `portfolio-health-drift` — 投組配置偏移、集中度與跨個案估值時效體檢（D-018）

## 1. 目標
以 **100% 確定性數學規則（零 LLM 心算、零 API 消耗）** 掃描本機 `data/portfolio.json`、`data/investment-cases.json` 與 `data/theses/*.json`，在投資人打開「💼 投資組合」時即時呈現全投組的客觀風險與治理狀態。

---

## 2. 六大確定性體檢規則

1. **權重偏移檢核（`WEIGHT_DRIFT`）**
   - 針對有設定 `targetWeightPct` 的持股，計算 `driftPct = actualWeightPct - targetWeightPct`。
   - 門檻：`|driftPct| >= 5.0%` 標記為 `WARN`（僅提醒已顯著偏離原定上限，**嚴禁輸出買賣張數指令**）。
2. **單一持股與單一類別集中度（`SINGLE_HOLDING_CONCENTRATION` / `CATEGORY_CONCENTRATION`）**
   - 單一持股佔總市值 `>= 25.0%` → 標記集中度警示。
   - 單一 `category` 佔總市值 `>= 40.0%` → 標記產業／主題過度集中警示。
   - Core（8–10 年）vs. Satellite（3–5 年）：若 `satellitePct > 40.0%` → 提示衛星部位偏高（`HIGH_SATELLITE_RATIO`）。
3. **投資個案覆蓋度（`UNCOVERED_HOLDING`）**
   - 掃描已持有部位中尚未連結至任何 `Investment Case` 的標的（提醒補建研究與估值基準，避免裸奔持股）。
4. **跨個案過期估值掃描（`STALE_VALUATION` — 回收自 D-011 備查概念 1）**
   - 掃描全部持股關聯個案與追蹤中 Pipeline 個案之最新估值日期（`origin.updatedAt` 與 `methodInputs.*.asOf`）。
   - 距今超過 **90 天** → 標記 `STALE_VALUATION`，提醒重跑 Model Builder 或季報覆盤。
5. **模型稽核與 Thesis 健康度（`MODEL_AUDIT_CRITICAL` / `THESIS_ALERT`）**
   - 對每個關聯個案呼叫 `scripts/model-builder-engine.py`（`compute_full_model`），若 `audit.criticalCount > 0` 立即標記 `HIGH`。
   - 若關聯之 `Thesis.status` 為 `challenged` 或 `invalidated`，立即標記 `HIGH` 並列出失效條件摘要。
6. **全投組與 Pipeline 安全邊際分布（Left-Side Margin of Safety Map）**
   - 對照每檔個案的 `currentPrice` vs. `buyUnder` 與 `bull`，分類為 `BELOW_BUY_UNDER`、`NEAR_BUY_UNDER_10PCT`、`BETWEEN_BUY_UNDER_AND_BULL`、`ABOVE_BULL` 或 `UNPRICED`，協助左側投資人一眼掌握安全邊際分布。

---

## 3. 禁止事項
- **嚴禁**輸出買進／賣出／加碼／減碼或自動再平衡下單指令（`Impact ≠ Recommendation`）。
- **嚴禁**修改 `data/portfolio.json` 或任何個案檔案；本技能為純唯讀計算。
- 查無現價、目標權重或估值數據時，一律標示 `null` / `[UNSOURCED]`，不得猜補。
