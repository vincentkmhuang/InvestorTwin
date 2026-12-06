---
name: decision-memo-audit
version: "1.0"
layer: pre-decision-gate
origin_reference: anthropics/financial-services/plugins/vertical-plugins/private-equity/skills/ic-memo/SKILL.md + equity-research/investment-memo
subordinate_to:
  - docs/Investor Twin Handbook V2.0.md
  - docs/INVESTOR_TWIN_STATUS_AND_DECISIONS.md
  - workflows/model-builder/agents/valuation-orchestrator.md
data_source_policy: public-only (D-004)
writes_canonical_data: false
read_only_execution: true
---

# Skill: `decision-memo-audit` — 投資決策前總檢與左側分批劇本審查（D-017）

## 1. 目標與產品憲法定位
本技能將 Anthropic `ic-memo`／`investment-memo` 改造為個人投資人專用的 **Pre-Decision Memo（決策前紀律總檢）**，徹底去機構推銷化與去券商化，服務於 Investor Twin 的最後一哩路：**`Valuation → Investment Decision → Position Playbook`（Handbook Ch. 8）**。

- **嚴守 Human Owns Decisions**：AI **絕不替你決定「買進／加碼／賣出／減碼」**，而是扮演冷靜的投資委員會稽核夥伴，在你正式按下「儲存 Investment Decision／Position Playbook」之前，先做一次全盤邏輯、數學稽核、風險事前驗屍與劇本量化體檢。
- **嚴守唯讀原則**：本技能執行時**絕不直接修改** `data/investment-cases.json`、`data/theses/*.json` 或 `research/<id>/`；所有建議草稿一律呈現於頁內 Human Gate 審閱面板，必須由使用者審閱、選擇套用至表單並再次人工確認後才寫入。

---

## 2. 確定性前置把關（Deterministic Readiness Gate — 禁止 LLM 覆寫）
在 AI 撰寫任何文字前，確定性腳本 `scripts/run-decision-memo-ai.py`（複用 `scripts/model-builder-engine.py`）必先完成以下數學與治理檢查：
1. **模型稽核門檻（`model-audit`）**：重跑 10 條確定性稽核規則；若 `criticalCount > 0` 或 `valuationProfile.userConfirmed != true`，強制標記 `readinessStatus = "BLOCKED_FIX_MODEL"`（AI 不得覆寫放行）。
2. **左側安全邊際位階（Margin of Safety Check）**：確定性計算現價相對於 `Bear / Base / Bull / Buy Under` 的精確折溢價比例（`BELOW_BUY_UNDER` / `NEAR_BUY_UNDER_10PCT` / `ABOVE_BUY_UNDER` / `UNPRICED`）。
3. **估值時效性檢查（Staleness Check）**：檢查估值 `updatedAt` 距今是否超過 **90 天**（超過則標記 `STALE_VALUATION` 警示，提醒先重跑 Model Builder 或季報覆盤）。
4. **Playbook 量化完整度掃描**：檢查 `targetPosition`、`initialPosition`、`entryTriggers`、`monitoringItems`、`killCriteria` 與 `toBeVerified` 是否缺漏或過於模糊。

---

## 3. 五大總檢輸出維度

### Step 1｜一頁式決策前脈絡收斂（Executive Synthesis）
串聯單一個案的完整證據鏈：`Research Card 結論 → Thesis 狀態與信心度 → Model Builder 安全邊際區間 → 最近一次季報覆盤判定`（無資料處標 `[UNKNOWN]`／`[UNSOURCED]`）。

### Step 2｜事前驗屍（Pre-Mortem Risk Audit）
強迫思考：「**假設兩年後這筆投資虧損超過 30%，事後回頭看最可能是哪 2–3 個原因造成？**」
- 每條風險必須註明證據等級（`[FACT]` / `[INFERENCE]` / `[UNKNOWN]`）與對應的早期預警指標。

### Step 3｜左側分批劇本與 Kill Criteria 量化體檢（Playbook Audit）
逐項檢查現有（或擬定中）的 `Position Playbook`：
- 分批進場觸發條件（`entryTriggers`）是否與 `buyUnder`／基本面里程碑對齊，而非模糊情緒字眼？
- 失效與出場警戒條件（`killCriteria`）是否具備可公開查證的量化門檻？
- 尚未驗證之 `toBeVerified` 項目中，哪些屬於「決策前必先釐清」、哪些屬於「建倉後持續追蹤」？

### Step 4｜中性條件式草稿建議（Non-Prescriptive Drafts）
提供「供人工編輯參考」的結構化草稿：
- **`draftDecision`**：以條件式、客觀紀律語氣整理（例如：「維持觀察清單，待現價回落至 Buy Under 區間且確認毛利率回穩後再行評估」），**嚴禁出現「建議買進／強力推薦／逢低承接／建議賣出／目標價」等報牌字眼（`Impact ≠ Recommendation`）**。
- **`draftPlaybook`**：整理具量化門檻的 `entryTriggers` 與綁定研究卡之 `monitoringItems` 草案。

### Step 5｜頁內 Human Gate 審閱與手動套用
呈現於投資個案詳情區的決策總檢面板，使用者可選擇「套用草稿至 Decision 表單」或「套用草稿至 Playbook 表單」，微調後仍須通過原本的「確定儲存」人工確認彈窗才會寫入本機檔案。
