---
name: portfolio-review-brief
version: "1.0"
execution: on-demand-read-only-ai
origin_reference: anthropics/financial-services/plugins/vertical-plugins/wealth-management/skills/client-review/SKILL.md + private-equity/portfolio-monitoring + D-011 decision attribution
subordinate_to:
  - docs/Investor Twin Handbook V2.0.md
  - docs/INVESTOR_TWIN_STATUS_AND_DECISIONS.md
data_source_policy: public-only + local-read-only (D-004, D-007)
writes_canonical_data: false
read_only_execution: true
---

# Skill: `portfolio-review-brief` — 投組隱性相關性與決策紀律覆盤（D-018）

## 1. 目標與適用時機
本技能整合 Anthropic `wealth-management` `client-review`、`private-equity` `portfolio-monitoring` 與 **D-011 備查概念 2（Decision History 報酬歸因學習）**，作為個人長期投資人的定期（週／月／季）投組深度覆盤夥伴。

- **嚴格分工**：所有權重、損益、集中度、過期天數與估值位階**一律由確定性腳本先算完並鎖定**；AI 不重算任何數字，專注做「跨持股隱性風險診斷」與「決策紀律歸因覆盤」。
- **嚴格唯讀**：本技能執行時絕不修改 `data/portfolio.json`、`data/investment-cases.json`、`data/theses/*.json` 或 `research/<id>/`。

---

## 2. 四大深度覆盤維度

### Step 1｜全投組脈絡總覽（Executive Summary）
依據確定性健康報告，用 2–3 句繁體中文摘要目前投組結構（Core/Satellite 比例、個案覆蓋率、主要健康警示與安全邊際分布），嚴格標示 `[FACT]` 與 `[INFERENCE]`。

### Step 2｜隱性主題與供應鏈相關性診斷（Hidden Concentration Audit）
檢查帳面看似分散的持股（及追蹤中 Pipeline 個案），是否實質高度暴露於**同一條總經因子、單一產業資本支出循環（如 AI 伺服器 CapEx）、單一美股龍頭客戶、或單一匯率／關稅風險**：
- 列出 1–3 條具體隱性相關性（附受影響標的清單與推論依據 `[INFERENCE]`，若持股數不足以判定則誠實標示 `[UNKNOWN]`）。

### Step 3｜決策紀律歸因學習（Decision History Attribution — D-011 備查收斂）
逐一檢視已連結 Investment Case 的持股（對照未實現報酬率、現價相對 `Base / Buy Under / Bull` 位階、原寫下的 `Investment Decision` 與連結 `Thesis.status`）：
- 協助投資人區分四種歸因型態（僅作覆盤學習，不做買賣指令）：
  1. **基本面與假設同步兌現**（Thesis `active/confirmed` 且估值支撐獲利）
  2. **估值擴張領先基本面**（現價已高於 `Base` 或 `Bull`，需留意安全邊際收斂）
  3. **左側等待或正常震盪**（帳面承壓但 Thesis 仍未失效、現價接近或低於 `Buy Under`）
  4. **假設鬆動或缺乏紀錄**（Thesis `challenged/invalidated`、估值過期 >90 天、或尚未建立 `Investment Decision`）

### Step 4｜優先維護與研究行動清單（Priority Maintenance Actions）
依風險急迫度列出 **1–3 項「研究／估值維護動作」**（例如：「優先重跑 X 個案估值（已過期 110 天）」、「補建 Y 持股之 Investment Case」、「檢視 Z 個案的 `challenged` 失效條件」）。

---

## 3. 禁止事項（Constitutional Guardrails）
- **嚴禁**輸出買進、賣出、加碼、減碼、停損、停利或再平衡下單建議（`Impact ≠ Recommendation`）。
- **嚴禁**猜補未提供之持股成本、股價或財報數據；缺漏處一律標示 `[UNSOURCED]`／`[UNKNOWN]`。
- **嚴禁**輸出美式稅損收割或美國退休帳戶規則。
