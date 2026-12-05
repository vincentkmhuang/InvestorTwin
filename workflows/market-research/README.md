# Investor Twin — Market Research Workflow Specifications (Phase A)

> **治理位階**：本目錄從屬於 [Investor Twin Handbook V2.0](../../docs/Investor%20Twin%20Handbook%20V2.0.md) 與 [現況與已拍板決策總帳](../../docs/INVESTOR_TWIN_STATUS_AND_DECISIONS.md)（決策 **D-008**）。
> **定位**：將 Anthropic `anthropics/financial-services` 的 `Market Researcher` 規格書思想（純 Markdown SOP＋模組化技能）本土化改造，對齊 InvestorTwin 憲法（H1–H5）、Investor DNA 與 Local-first 資料治理。

---

## 一、核心設計原則（不可違反的紅線）

1. **Decision Support ≠ Analyst Report（Handbook H1 / 1.3）**
   - 本工作流不是賣方券商報告生成器，不輸出買賣建議、目標價或操作指令（`Impact ≠ Recommendation`）。
   - 所有研究結果必須收斂回 InvestorTwin 的核心單位：**Research Card、Thesis 與可追溯 Evidence**。
2. **Human Gate 與兩段式檢查點（Handbook 3.2 / Ch.7）**
   - 只針對已通過人類判斷、進入研究流程的主題或既有 Research Card 啟動，不自動全市場建卡。
   - **Checkpoint 1（範圍與大綱核准）**：在展開深挖之前，先確認研究範圍、核心問題、公司樣本清單與技能組合，經人類拍板後再蒐證。
   - **Checkpoint 2（草稿審核入庫）**：所有產出先寫入本機草稿區 `research/_drafts/<cardId>-<YYYYMMDD>/`；**嚴禁自動覆寫** `research/<id>/`、`data/theses/`、`data/research-queue.json` 或 `data/investment-checks.json`。經人類審核通過才正式合併。
3. **四級證據分離（Handbook H4 / 10.4）**
   - 每項關鍵數據與主張必須明確標註：`FACT`（可驗證一手事實）、`ESTIMATE`（官方指引或外部估計）、`INFERENCE`（邏輯推論）、`UNKNOWN`（查無可靠來源）。
   - 缺漏數據一律標記 `[UNSOURCED]` 或 `UNKNOWN`，**嚴禁猜補或以媒體轉述替代一手公告**。
   - 嚴格防呆：**上游龍頭技術／量產訊號 ≠ 台廠已取得訂單或實質營收指引**。
4. **資料來源邊界（決策 D-004 / Handbook 10.5）**
   - 僅使用合法公開來源（官方 IR、法說會逐字稿、MOPS 重訊／財報、證交所 OpenAPI、主管機關公告、權威公開資訊與 AI 搜尋查核），不假設 CapIQ / FactSet 等機構付費資料庫。
5. **資料治理分離（決策 D-007 / Handbook 10.1–10.2）**
   - `workflows/market-research/` 內的 Markdown 規格書屬於 **Spec / Code**，納入 GitHub 版控。
   - 執行產生的草稿包一律落於 `research/_drafts/`（已受 `.gitignore` 的 `research/` 規則保護），屬於個人研究資料，**僅留本機不上傳 GitHub**。

---

## 二、目錄架構與模組分工

```text
workflows/market-research/
├── README.md                                  # 本說明文件
├── agents/
│   ├── research-orchestrator.md               # 主控工作流（改造自 market-researcher.md）
│   └── card-synthesizer.md                    # 卡片與假設彙整器（改造自 note-writer）
└── skills/
    ├── sector-value-chain/SKILL.md            # 產業總覽與台美供應鏈傳導（改造自 sector-overview）
    ├── competitive-moat/SKILL.md              # 競爭格局與護城河分析（改造自 competitive-analysis）
    ├── dna-valuation-check/SKILL.md           # Investor DNA 基本面與估值檢核（改造自 comps-analysis）
    └── dna-candidate-filter/SKILL.md          # Investor DNA 資格篩選器（改造自 idea-generation）
```

> **已捨棄模組（Parking Lot）**：`pptx-author`（投行簡報產生器）依 Handbook 11.4 Feature Gate 決議不納入。

---

## 三、兩階段落地路線（方案 C）

- **Phase A（現行）**：互動式執行模式。使用者指定既有 Research Card（例如 `cpo`、`hbm`、`fau`、`glass-bridge`）或新主題後，由 AI 嚴格依 `agents/research-orchestrator.md` 與對應 `skills/*/SKILL.md` 逐步執行，產出本機草稿包供人類審核入庫。
- **Phase B（驗證後評估）**：確認規格書產出品質穩定符合 Investor DNA 後，直接將本目錄同一套 Markdown 規格書掛接至本機 Python + Gemini API 管線（延續 D-006 架構）與網頁介面按鈕，**零重工沿用規格**。
