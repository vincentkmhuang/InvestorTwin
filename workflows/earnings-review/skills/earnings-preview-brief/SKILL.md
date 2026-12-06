---
name: earnings-preview-brief
version: "1.0"
mode: pre-earnings
origin_reference: anthropics/financial-services/plugins/vertical-plugins/equity-research/commands/earnings-preview.md
subordinate_to:
  - docs/Investor Twin Handbook V2.0.md
  - docs/INVESTOR_TWIN_STATUS_AND_DECISIONS.md
  - workflows/earnings-review/agents/earnings-orchestrator.md
data_source_policy: public-only (D-004)
writes_canonical_data: false
draft_output_dir: research/_earnings_drafts/{caseId}-{period}-preview-{YYYYMMDD}/
---

# Skill: `earnings-preview-brief` — 財報／法說「事前」前瞻與開獎門檻鎖定（D-017）

## 1. 目標與反偏誤使命
本技能將 Anthropic `equity-research` 的 `/earnings-preview` 改造為 Investor Twin 的 **開獎前戰情錨定 SOP**，直接嵌入既有季報覆盤（D-010）作為「**事前模式（Pre-Earnings）**」。

- **核心價值**：在財報數字與法說會公布**之前**，先將「本機既有 Model Builder 的 Bear / Base / Bull 假設」、「既有 Thesis 驗證指標與失效條件」與「公開上季指引／市場預期」並列，白紙黑字鎖定 **開獎對照門檻（Pass / Warning / Kill Thresholds）**，徹底防止開獎後的**事後諸葛偏誤（Hindsight Bias）**。
- **開獎後銜接**：待財報公布，即可直接切回「事後覆盤（Post-Earnings）」模式（D-010）逐條對答案。

---

## 2. 不可違反的憲法與資料護欄
1. **Impact ≠ Recommendation**：嚴禁預測財報後股價漲跌方向，嚴禁輸出「法說前卡位買進／減碼／避險放空」或目標價等操作指令。
2. **四級證據分離（Handbook H4）**：所有關鍵陳述必須明確標示 `[FACT]`（公司已公告月營收／上季財報與官方指引）、`[ESTIMATE]`（公開市場預期或公司區間指引）、`[INFERENCE]`（邏輯推演）或 `[UNKNOWN]` / `[UNSOURCED]`（查無可靠公開數據）。
3. **禁止模型心算**：本機個案的既有 `Base / Bear / Bull / Buy Under` 與 `methodInputs` 參數一律由程式從 `data/investment-cases.json` 確定性讀入，AI 不得篡改或自行估算數值。
4. **D-004 公開來源邊界與 D-007 本機隔離**：僅採免費合法公開來源（MOPS 月營收、上季法說官方指引、公司官網 IR、新聞公告），不依賴 CapIQ／FactSet 等付費資料庫；草稿只寫入 `research/_earnings_drafts/`，經 Human Gate 才選擇性追加研究卡筆記。

---

## 3. 五步驟事前前瞻流程

### Step 1｜鎖定既有模型基準（Model Baseline Anchor）
由本機程式讀入並原樣呈現目標 Investment Case 的：
- `valuationProfile`（主／次／交叉估值法）
- 目前模型輸入參數（如 `referenceEPS`、`forwardEPS`、`reasonablePE`、成長率與安全邊際）
- 現價 vs. `Bear / Base / Bull / Buy Under` 位階與最新 `toBeVerified`、`killCriteria`、`Thesis.invalidationConditions`。

### Step 2｜對照已公開線索與上季指引（Public Run-Rate & Prior Guidance）
查詢免費公開一手來源：
- 本季已公告之 **單月營收合計（MOPS 月營收 `[FACT]`）** 與季增／年增趨勢（若尚未全數公布則標明已揭露月份與 `[UNKNOWN]`）。
- 上一季法說會官方給予本季的營收、毛利率、產能利用率或 CapEx 指引（`[ESTIMATE]`，附日期與來源；查無則標 `[UNSOURCED]`）。
- 近期供應鏈或同業法說揭露之關鍵驗證線索。

### Step 3｜白紙黑字鎖定開獎門檻表（Pre-Earnings Checklist）
建立 **3–6 條事前鎖定的量化／可驗證指標**，每條必須明確定義三檔開獎結果：
- **過關區間（`passThreshold` → 傾向 `SUPPORTED`）**：達標代表原 Thesis 正常兌現。
- **警戒區間（`warningThreshold` → 傾向 `RE_RUN_VALUATION`）**：需重檢模型假設或毛利／現金流品質。
- **失效警戒（`killThreshold` → 傾向 `TRIGGER_DECISION_REVIEW`）**：直接對齊既有 `killCriteria` 或 `invalidationConditions`。

### Step 4｜法說會管理層必聽 Q&A 清單（Management Watchlist）
針對既有 `toBeVerified` 與前次法說疑點，列出 **3–5 個關鍵必聽問題**，標明「想確認的實質證據為何」以及「要提防哪種含糊／閃躲說法」。

### Step 5｜產出本機草稿供 Human Gate 審閱
輸出 `earnings-preview.md`、`preview.draft.json` 與 `updates-patch.draft.json` 至 `research/_earnings_drafts/<caseId>-<period>-preview-<YYYYMMDD>/`。未經人工核准，絕不寫入正式研究卡或投資個案。
