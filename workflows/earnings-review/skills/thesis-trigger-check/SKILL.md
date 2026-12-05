---
name: thesis-trigger-check
version: "1.0"
origin_reference: anthropics/financial-services/plugins/agent-plugins/earnings-reviewer (model-update + morning-note adapted to Handbook Ch. 8.2/8.3)
subordinate_to:
  - docs/Investor Twin Handbook V2.0.md (Ch. 7.4, Ch. 8.2, Ch. 8.3)
  - workflows/earnings-review/agents/earnings-orchestrator.md
shared_skills:
  - ../../model-builder/skills/model-audit/SKILL.md
deterministic_engine: scripts/earnings-review-engine.py
---

# Skill: `thesis-trigger-check` — 假設壓力測試、估值漂移與決策觸發器

## 1. 目標
將 `earnings-call-forensics` 查出的本季財報與法說證據，直接對撞投資人既有的 **Thesis、Investment Case 與估值模型**，回答最終決策支援問題：
> **「這一季過後，我的投資假設變強了、出現裂縫了，還是被推翻了？我的估值安全邊際移動了多少？現在需不需要啟動正式的決策重審？」**

---

## 2. 必執行三步壓力測試

### Step 1｜逐條壓力測試（Hypothesis & Kill Criteria Matrix）
直接拉取既有 `data/theses/<thesisId>.json` 與 `data/investment-cases.json` 中的每一條條件，逐條給出四值判定與一手證據：
1. **`Thesis.keyIndicators`**（正向驗證指標）：`CONFIRMED` / `ON_TRACK` / `WEAKENING` / `UNKNOWN`
2. **`Thesis.invalidationConditions`**（假設失效條件）：`NOT_TRIGGERED` / `WATCH_WARNING` / `TRIGGERED` / `UNKNOWN`
3. **`InvestmentCase.toBeVerified`**（待驗證清單）：`VERIFIED` / `STILL_OPEN` / `CONTRADICTED`
4. **`InvestmentCase.killCriteria`**（停損／放棄條件）：`NOT_TRIGGERED` / `WATCH_WARNING` / `TRIGGERED`

### Step 2｜確定性模型前後對照（Before vs. After Valuation Drift）
將本季新揭露的一手實績（例如更新後的 `TTM EPS`、`BVPS`、`OCF/FCF` 或參考市價）透過 `scripts/earnings-review-engine.py` 送入既有 `model-builder-engine.py` 重算（**維持原本使用者主觀倍數與安全邊際不擅自偷改**，除非使用者明確指示調整），並輸出對照表：
- 主方法 Base 估值：季報前（Before） vs. 季報後（After）與變動幅度（%）
- 安全邊際參考線 `buyUnder`：Before vs. After
- 現價反推隱含預期（Implied Trailing P/E、Implied EPS）：Before vs. After
- 強制執行既有 10 條 `model-audit` 檢查，確保更新後模型無 `CRITICAL` 錯誤。

### Step 3｜輸出 Sprint 111 四態評估與 Decision Trigger（嚴禁報牌）
由確定性規則結合證據判定：
1. **`assessment`**（對齊 Sprint 111）：`SUPPORTED` / `CHALLENGED` / `CHANGED` / `UNKNOWN`
2. **`decisionTrigger`**（對齊 Handbook 8.2）：
   - 若有任何 `invalidationConditions` 或 `killCriteria` 為 `TRIGGERED` → 強制輸出 **`TRIGGER_DECISION_REVIEW`**
   - 若有 `WATCH_WARNING`、或毛利／現金流品質顯著惡化、或估值 Base 漂移逾 ±15% → 輸出 **`RE_RUN_VALUATION`**
   - 若全數正常支持且無重大警示 → 輸出 **`NO_ACTION_MONITOR`**
3. **明確列出下一季追蹤清單（Next Quarter Watchlist）**：指出下一季財報最關鍵的 2–3 個數字門檻（例如「下一季毛利率是否回到 27% 以上、單季 OCF 是否轉正」）。
