# Investor Twin — Market Research Workflow Specifications (Phase A + Phase B + D-016)

> **治理位階**：本目錄從屬於 [Investor Twin Handbook V2.0](../../docs/Investor%20Twin%20Handbook%20V2.0.md) 與 [現況與已拍板決策總帳](../../docs/INVESTOR_TWIN_STATUS_AND_DECISIONS.md)（決策 **D-008**、**D-016**）。
> **定位**：將 Anthropic `anthropics/financial-services` 的 `Market Researcher`（及 `equity-research` `/initiate`、`/thesis`、`private-equity` `dd-checklist`）規格書思想（純 Markdown SOP＋模組化技能）本土化改造，對齊 InvestorTwin 憲法（H1–H5）、Investor DNA 與 Local-first 資料治理。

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
    ├── sector-value-chain/SKILL.md            # [預設] 產業總覽與台美供應鏈傳導（改造自 sector-overview）
    ├── competitive-moat/SKILL.md              # [預設] 競爭格局與護城河分析（改造自 competitive-analysis）
    ├── dna-valuation-check/SKILL.md           # [預設] Investor DNA 基本面與估值檢核（改造自 comps-analysis）
    ├── dna-candidate-filter/SKILL.md          # [預設] Investor DNA 資格篩選器（改造自 idea-generation）
    ├── company-deep-dive/SKILL.md             # [選用｜D-016] 單公司商業模式與長期體質深拆（改造自 /initiate，去除評級與目標價）
    └── counter-thesis-audit/SKILL.md          # [選用｜D-016] 反方壓力測試／魔鬼代言人審計（改造自 /thesis 反證 + dd-checklist）
```

> **已捨棄模組（Parking Lot）**：`pptx-author`（投行簡報產生器）依 Handbook 11.4 Feature Gate 決議不納入。

---

## 三、兩階段落地路線（方案 C｜均已完成）

- **Phase A（已完成）**：建立本目錄的純 Markdown 規格書與互動式執行 SOP，產出本機草稿包供人類審核入庫。
- **Phase B（已完成）**：`scripts/run-market-research-ai.py`、`serve.ps1`（`/api/market-research/*`）與 `js/market-research-ui.js` 直接動態讀取本目錄同一套 Markdown 規格書。
- **D-016 擴充（已完成）**：新增 2 個進階**選用技能**（`company-deep-dive` 與 `counter-thesis-audit`）；預設仍只勾選原本 4 個核心技能，避免一般產業研究過度冗長，需要單公司深拆或反方魔鬼代言人壓力測試時再於 Checkpoint 1 勾選啟用。
