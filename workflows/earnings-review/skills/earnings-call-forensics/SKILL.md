---
name: earnings-call-forensics
version: "1.0"
origin_reference: anthropics/financial-services/plugins/agent-plugins/earnings-reviewer/skills/earnings-analysis/SKILL.md
subordinate_to:
  - docs/Investor Twin Handbook V2.0.md (Ch. 3.6 H4)
  - workflows/earnings-review/agents/earnings-orchestrator.md
data_source_policy: public-only + optional user-provided transcript (D-004)
---

# Skill: `earnings-call-forensics` — 財報拆解與法說會 Q&A 鑑識

## 1. 目標
不只整理「本季營收／EPS 成長多少」，而是像資深法務會計與長期股東一樣，**拆解獲利品質是否惡化、檢核管理層指引是否轉向，並抓出法說會 Q&A 中管理層閃躲或口徑變化的訊號**。

---

## 2. 必查四大維度

### 維度 A｜核心實績與品質差異（Hard Print — `[FACT]`）
收集本季、上一季（QoQ 基準）、去年同期（YoY 基準）與市場預期（若有具名來源則標 `[ESTIMATE]`，無則填 `null`）：
1. **損益表品質**：營收、毛利率（%）、營業利益率（%）、歸屬母公司淨利、稀釋 EPS。
   - 特別檢核：**營收創高但毛利率下滑**（需釐清是新產品試產一次性費用、產品組合改變、匯率影響、還是殺價競爭）。
2. **現金流與資產負債表真實性**：單季 OCF、單季 CapEx（正數）、單季 FCF（`OCF - CapEx`）、帳上現金、負債比、每股淨值（BVPS）、存貨／應收帳款異常變化。

### 維度 B｜指引變化對照（Guidance Revision — `[ESTIMATE]`）
將本季法說給出的下一季／全年／次年量化指引，與上一季法說口徑並列對照：
- 上修（`RAISED`）／維持（`MAINTAINED`）／下修（`LOWERED`）／撤回或不再給數字（`WITHDRAWN`）／未提供（`NOT_GIVEN`）。
- 特別警惕：**「原本有給具體數字（如 Backlog 或毛利率區間），本季突然改口只說質化樂觀」**——這是極重要的一手減分警訊。

### 維度 C｜法說會語氣與 Q&A 閃躲偵測（Call Forensics）
必須先明確標示逐字稿狀態：`[FULL_TRANSCRIPT]`、`[PARTIAL_TRANSCRIPT]` 或 `[NO_TRANSCRIPT]`。
- 若有逐字稿或詳細法說 Q&A 紀要，逐條篩查：
  1. **管理層閃躲的問題（Dodged / Evaded Questions）**：法人追問毛利率底部、特定客戶份額、價格壓力、折舊或交期時，管理層是否答非所問或轉移焦點？
  2. **跨季口徑微調（Tone Shift）**：量產時程是否從「Q3 量產」默默變成「H2 readiness / subject to customer schedules」？
  3. **事實 vs. 願景分離**：把管理層未附訂單金額或簽約承諾的樂觀預測標記為 `[MANAGEMENT_CLAIM]`，絕不混入 `[FACT]`。
- 若為 `[NO_TRANSCRIPT]`：**明確註明「本次僅依公開財報與法說公開摘要查核，無法執行逐字稿級 Q&A 閃躲偵測，建議使用者若取得逐字稿可貼上補驗」**，嚴禁腦補。

### 維度 D｜業務與產品組合拆解（Segment & Mix）
檢核本季是否出現核心成長引擎（例如 AI 液冷佔比、ASIC vs. GPU 比重）的具體定量揭露，並對照 `sector-value-chain` 的 L1–L4 傳導階級是否升級或降級。
