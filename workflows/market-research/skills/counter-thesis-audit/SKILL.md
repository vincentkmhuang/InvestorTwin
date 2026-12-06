---
name: counter-thesis-audit
version: "1.0"
tier: optional
origin_reference: anthropics/financial-services/plugins/vertical-plugins/equity-research/commands/thesis.md + private-equity/skills/dd-checklist/SKILL.md
subordinate_to:
  - docs/Investor Twin Handbook V2.0.md
  - docs/INVESTOR_TWIN_STATUS_AND_DECISIONS.md
  - workflows/market-research/agents/research-orchestrator.md
data_source_policy: public-only (D-004)
---

# Skill: `counter-thesis-audit` — 反方壓力測試／魔鬼代言人審計（選用技能｜D-016）

## 1. 目標與適用時機
本技能整合 Anthropic `equity-research` 的 `/thesis`（反證檢驗邏輯）與 `private-equity` 的 `dd-checklist`（盡職調查紅旗檢核），扮演專屬的**魔鬼代言人（Devil's Advocate / Red Team）**，專門對抗投資研究中最致命的**確認偏誤（Confirmation Bias）**。

- **何時勾選**：
  - 既有 Research Card 已累積偏多論述，在動念把卡片推進到估值案例（Investment Case）或加碼檢視前，強制執行一次反方拷問。
  - 市場共識高度一致看多、股價已大幅反應題材，或既有 Thesis 出現早期雜音，需要系統性檢查「我們可能是錯在哪裡」。
- **核心原則**：不為反對而反對，也不輸出「建議賣出／放空」等操作指令（`Impact ≠ Recommendation`）；而是用可驗證的公開事實、歷史類比與邏輯推演，逼出真正能推翻既有 Thesis 的**可證偽失效條件（Falsifiable Kill Criteria）**。所有關鍵陳述必須標記 `[FACT]` / `[ESTIMATE]` / `[INFERENCE]` / `[UNKNOWN]`，查無公開資料處明示 `[UNSOURCED]`。

---

## 2. 必查五大反方審計維度

### Step 1｜反方最強論述（Bear Case Steelmanning）
刻意站在「這個投資命題在未來 3–5 年會失敗或大幅落空」的立場，建構 **2–3 條最具說服力的反方路徑**（Steelman，而非稻草人）：
- 若既有 Thesis 成立的核心前提是 $A \Rightarrow B \Rightarrow C$，逐一指出哪一個環節最脆弱、最依賴樂觀假設。
- 嚴格區分「已被一手資料證實的反證 `[FACT]`」與「尚未發生但結構上可能出現的推論風險 `[INFERENCE]`」。

### Step 2｜技術替代、規格繞道與商品化風險（Substitution & Commoditization）
針對目標產業與代表公司查核：
1. **技術路線替代**：是否存在替代架構（例如不同封裝／互連／散熱／電源／材料路線）可能繞過現有瓶頸或壓縮單機價值量（BOM Content）？
2. **客戶自研與二供壓力**：下游客戶（如雲端巨頭或系統龍頭）是否正在導入第二／第三供應商，或以自研方案壓低供應鏈毛利率？
3. **紅海化先兆**：競爭對手擴產進度、良率追趕速度、或歷史上同類零組件在滲透率跨越早期後是否出現毛利率結構性下滑。

### Step 3｜景氣反轉與訂單下修壓力測試（Order-Cut & Downcycle Stress）
1. **產能利用率與折舊槓桿**：若終端需求或客戶 CapEx 放緩 15%–30%，目前大幅擴張的資本支出與折舊費用是否會反噬獲利？
2. **歷史下修先例**：回顧過去 5–10 年同公司或同產業在景氣反轉時的營收跌幅、毛利率谷底與庫存調整期長短（若無歷史資料則標 `[UNSOURCED]`）。
3. **題材與實質落差（L1–L3 過度外推檢核）**：檢查市場或既有卡片是否誤把「送樣認證／小量試產／客戶口頭展望」外推為「確定放量營收」。

### Step 4｜財務與治理紅旗快檢（Accounting & Governance Red Flags）
以公開財報與重訊逐項掃描（查無異常標「未見明顯紅旗 `[FACT]`」，查不到標 `[UNSOURCED]`）：
1. **獲利與現金流背離**：營業現金流（OCF）是否連續多季／多年顯著低於稅後淨利？
2. **營運資金異常膨脹**：應收帳款或存貨增速是否顯著高於營收增速、庫存天數異常拉長？
3. **融資與稀釋壓力**：是否頻繁辦理現增、可轉債或高槓桿舉債擴產？
4. **管理層說法反覆**：過去法說會承諾的量產時程或毛利目標是否多次遞延卻缺乏透明交代？

### Step 5｜可證偽失效條件與 Thesis 衝擊定性（Falsifiable Kill Criteria）
將反方審計收斂回既有 `thesis.invalidationConditions` 與 `thesis-assessment.draft.json`：
1. 列出 **3–5 條具體、可公開驗證的 Kill Criteria**（每條必須寫清楚：具體追蹤指標｜公開查核來源｜觸發門檻｜目前狀態）。
2. 中性判定本次反證對既有 Thesis 的衝擊屬於 `SUPPORTED / CHALLENGED / CHANGED / UNKNOWN` 哪一類，並附理由（交由人類於 Checkpoint 2 審核，不自動改寫正式 Thesis）。

---

## 3. 禁止事項（Constitutional Guardrails）
- **嚴禁**輸出賣出、減碼、放空建議或下跌目標價（`Impact ≠ Recommendation`）。
- **嚴禁**引用未經查證的匿名論壇謠言或空頭口水作為 `[FACT]`；若僅為市場疑慮，必須明示來源性質或歸類為 `[INFERENCE]`／`[UNKNOWN]`。

---

## 4. 標準輸出格式（整合於 `research-brief.md` 延伸章節）
1. **反方最強論述（Bear Case Steelman，2–3 條）**（核心假設脆弱點｜反證類型｜來源與 `asOf`）
2. **技術替代、二供與景氣下修壓力檢核表**（風險因子｜傳導機制｜歷史先例或目前佐證｜驗證狀態）
3. **財務與治理紅旗掃描表**（檢核項｜最新公開數據或現象｜判定｜來源，缺漏標 `[UNSOURCED]`）
4. **可證偽 Kill Criteria 清單**（追蹤指標｜公開來源｜失效觸發條件｜目前狀態）
