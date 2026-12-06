# Investor Twin — 現況與已拍板決策總帳（Single Source of Truth）

> **治理位階**：本文件從屬於 [Investor Twin Handbook V2.0](Investor%20Twin%20Handbook%20V2.0.md)，作為跨對話的**唯一現況總帳**。
> 所有已拍板的合作守則、產品決策、階段進度與待辦事項均集中於此；歷史草稿檔（如 `P0-1_*_DRAFT.md`）僅供溯源，不再作為現行工作依據。

- **最後更新**：2026-12-06
- **目前專案階段**：Phase 3 — 全站設計規範與四大頁面模組升級已上線；Anthropic 金融 Agent Skills 六大核心頁面全閉環收官完成（D-013 晨報、D-014 今日工作台、D-015 研究佇列、D-008／D-016 研究卡六技能、D-009／D-010／D-017 投資個案估值＋法說前瞻＋覆盤＋決策總檢、D-018 投資組合確定性體檢與決策歸因覆盤）

---

## 一、已拍板決策總表（Confirmed Decisions — 不重複討論）

| 編號 | 日期 | 決策主題 | 已確認內容 | 狀態 |
|---|---|---|---|---|
| **D-001** | 2026-11-29 | 合作守則 | (1) 技術全權由 AI 負責，溝通以邏輯與決策為主；(2) AI 直接端到端實作並驗證，不再由使用者轉貼 Prompt／截圖；(3) 維護本文件與 `GEMINI.md` 作為單一依據，禁止兜圈子。 | 生效中 |
| **D-002** | 2026-11-29 | Morning Brief 品質基準 | 以使用者的 **每日財經新聞統整指令（Rev A8）** 為體驗與品質標準：六大章節（市場核心摘要、10 項市場資訊表含 `[UNSOURCED]` 護欄、五維度總經＋因果傳導＋我的判讀、台灣前五大新聞、全球前五大新聞、未來一週事件＋🔴🟡🟢 風險燈號）。 | 生效中 |
| **D-003** | 2026-11-29 | Morning Brief 資料留存原則 | Morning Brief 階段**不要求**將大量原始新聞檔留存在 Local Server；僅保留結構化晨報供介面顯示。真正轉入 Research Queue / Research Card / Decision 的證據與結論，才永久沉澱至 Local-first 知識庫。 | 生效中 |
| **D-004** | 2026-11-29 | 新聞來源策略（遵循 Handbook 10.5） | 個人投資者定位，先「**從現有合法來源加強過濾**」開始，暫不擴張付費來源。 | 生效中 |
| **D-005** | 2026-11-29 | AI 語意層授權 | 同意在新聞分類、重要度評分、財經意義摘要、以及對應 Research Cards / Investor DNA 環節導入 AI 模型，取代容易誤判的純關鍵字模板。 | 已核准（階段二已上線） |
| **D-006** | 2026-11-29 | AI 晨報實作方案 | 採用 **方案 A** — 每日 08:00 Windows 排程接入 Gemini API（啟用 Google Search Grounding），依 Rev A8 護欄生成並寫入 `data/morning-brief.json`；金鑰缺失或 API 異常時安全回退本機管線。 | 生效中 |
| **D-007** | 2026-12-05 | GitHub 同步邊界與歷史歸檔 | 嚴格落實 Handbook 10.1／10.2（`Investment Data ≠ Code`）：GitHub 僅同步程式碼、介面、現行規格、Schema／合約與測試；個人研究卡片（`research/`）、個人投資追蹤／假設與每日執行期中間檔一律只留本機不推上 GitHub。散落歷史草稿統一歸檔至 `docs/Archive/`。 | 生效中 |
| **D-008** | 2026-12-05 | Anthropic Market Researcher 整合方案（方案 C） | 採分階段漸進整合（方案 C）：Phase A 先於 `workflows/market-research/` 建立去券商化、對齊 Investor DNA 與四級證據分離的 `agents/` 與 4 個 `skills/*/SKILL.md` 規格書（捨棄 `pptx-author` 移入 Parking Lot）；維持 D-004 免費公開來源邊界與 D-007 隔離邊界（規格書入 GitHub 版控，研究草稿一律落於本機 `research/_drafts/`，經 Human Gate 核准才合併進 `research/<id>/`）。待實戰驗證品質穩定後，Phase B 再評估以同一套規格書掛接本機 Python／Gemini 管線與網頁按鈕。 | 生效中 |
| **D-009** | 2026-12-05 | Anthropic Model Builder 整合方案（方案 C） | 採分階段漸進整合（方案 C）：於 `workflows/model-builder/` 建立對齊 Investment Case 架構之 `valuation-orchestrator.md` 與 3 個核心技能（`financial-quality-bridge`、`multi-method-valuation`、`model-audit`），沿用既有 `dna-valuation-check`、捨棄 `lbo-model`（Parking Lot）；所有數學計算（8 種估值法、安全邊際、2D 敏感度、反推預期與模型稽核）強制由確定性腳本 `scripts/model-builder-engine.py` 執行（禁止 LLM 心算）；草稿落於本機 `research/_model_drafts/`（受 D-007 保護）。Phase A 以雙鴻（3324）進行首次實戰驗證；Phase B 接軌網頁投資個案介面並保留「可選匯出本機 `.xlsx` 試算表」能力。 | 生效中 |
| **D-010** | 2026-12-05 | Anthropic Earnings Reviewer 整合方案（方案 C） | 採分階段漸進整合（方案 C）：於 `workflows/earnings-review/` 建立 1 份主控 `earnings-orchestrator.md` 與 2 份核心技能（`earnings-call-forensics`、`thesis-trigger-check`），100% 直接複用既有 `model-audit` 與 `scripts/model-builder-engine.py`；支援公開來源查核＋使用者可選貼上本機法說逐字稿（無逐字稿標 `[NO_TRANSCRIPT]`，嚴守 D-004）；所有差異計算與估值 Before/After 漂移交由確定性腳本 `scripts/earnings-review-engine.py`；草稿落於本機 `research/_earnings_drafts/`（受 D-007 保護）。Phase A 以雙鴻（3324）2026 Q3 財報與法說進行首次實戰覆盤。 | 生效中 |
| **D-011** | 2026-12-05 | Anthropic Valuation Reviewer 處置決議（方案 A — Parking Lot） | 依 Handbook 11.4 Feature Gate 決議**暫不整合，整組移入 Parking Lot**。理由：其原始架構約 80% 屬私募基金中後台（GP/LP、Waterfall、ASC 820 未上市核算，違反 Handbook 4.5 與個人投資者定位），約 10% 已由既有 `model-audit` 與 `earnings-review` 涵蓋。僅留存兩項概念（跨個案過期估值檢查、Decision History 報酬歸因學習）備查，待未來正式啟動 `💼 投資組合` 頁面與 Phase 4 Parking Lot Review 時再回頭評估。 | Parking Lot（不重複討論） |
| **D-012** | 2026-12-05 | 前端設計系統 V1.0 與市場慣例漲跌色 | 建立 `docs/design-system.md` 與 `style.css` 統一 `:root` Design Tokens（淺灰白工作檯 `#F8FAFC`、純白卡片 `#FFFFFF`、細邊框 `#E2E8F0`、微陰影、等寬數字 `tabular-nums`、跨裝置防溢出與窄螢幕自適應）；市場漲跌色採「**依市場慣例**」原則：台股（`data-market="tw"`）紅漲綠跌，美股／國際指標（`data-market="intl"`）綠漲紅跌，與風險／稽核／證據語意色清楚分離。 | 生效中 |
| **D-013** | 2026-12-06 | Morning Brief 整合 Anthropic 金融 Agent Skills（方案 A — Rev A8+） | 採方案 A，在既有 Rev A8 晨報管線之上導入 3+1 項本土化金融技能規格書（`workflows/morning-brief/skills/`）：`coverage-pulse`（承接 `morning-note`，徹底移除 Trade Ideas）、`catalyst-linker`（承接 `catalyst-calendar`）、`thesis-signal-detector`（承接 `thesis-tracker` 唯讀偵測層，嚴禁自動改寫 Thesis）與條件式 `earnings-preview-trigger`（承接 `earnings-preview`，僅在持股／追蹤個案未來 7 天內有財報／法說／關鍵營收時觸發）。管線唯讀讀取本機 `data/portfolio.json`、`data/investment-cases.json` 與 `data/theses/*.json`，嚴禁干擾台／美前五大頭條排序。 | 生效中 |
| **D-014** | 2026-12-06 | 今日工作台整合 Anthropic 快速查證技能（方案 A — Quick Verify） | 採方案 A，於 `workflows/today-workbench/` 建立 2 份輕量快速查證技能規格書（`investment-check-verifier` 承接 `thesis-tracker` 查證層、`watch-evidence-scanner` 承接 `thesis/catalyst` 靜音追蹤層），搭配零相依腳本 `scripts/run-today-verify-ai.py` 與 `serve.ps1` 按需端點（`/api/today-verify/check`、`/api/today-verify/watch`）。嚴守強制 Human Gate（AI 僅產唯讀草稿於頁內審閱面板，取代原本連環 `window.prompt` 彈窗，須人工確認後才寫入）、四類證據分離、Quiet-by-Default 佐證門檻與零買賣建議／零自動估值紅線。 | 生效中 |
| **D-015** | 2026-12-06 | 研究佇列整合 Anthropic 入列前快篩技能（方案 A — Pre-Queue DNA Screen） | 採方案 A，於 `workflows/research-queue/` 建立 `pre-queue-screen/SKILL.md`（承接 Anthropic `idea-generation` / `/screen`，100% 複用 `workflows/market-research/skills/dna-candidate-filter/SKILL.md`），搭配零相依腳本 `scripts/run-queue-screen-ai.py`、`serve.ps1` `POST /api/queue-screen/run` 與 `js/queue-screen-ui.js`。於入列前執行 30 秒 Investor DNA 4.3／4.5 資格把關（單一公司觸犯 4.5 硬排除強制 `REJECT`）、重複項檢查與 2–3 個核心研究問題定錨，經 Human Gate 確認後才加入佇列並同步帶入初始研究問題。 | 生效中 |
| **D-016** | 2026-12-06 | 研究卡擴充兩項進階選用金融技能（方案 A — 6-Skill Toolbox） | 採方案 A，在不新增頁面與 API 路由的前提下，將既有 `workflows/market-research/` 擴充為「4 項預設核心技能＋2 項進階選用技能」之六技能工具箱：新增 `company-deep-dive`（改造自 Anthropic `/initiate`，深拆單公司商業模式／集中度／10 年資本配置／法說指引兌現度，徹底移除評級與目標價）與 `counter-thesis-audit`（改造自 `/thesis` 反證壓力測試＋PE `dd-checklist` 紅旗審計，專責魔鬼代言人 Bear Case Steelman、技術替代／二供風險、財務治理紅旗與可證偽 `Kill Criteria`）。預設仍只勾選原 4 項核心技能，按需於 Checkpoint 1 勾選啟用並延續本機草稿與 Human Gate 雙重檢查點。 | 生效中 |
| **D-017** | 2026-12-06 | 投資個案補齊「法說事前前瞻＋決策前總檢」雙閉環（方案 A） | 採方案 A，零膨脹嵌入既有投資個案（`#cases`）介面：(1) 於 `workflows/earnings-review/` 新增 `earnings-preview-brief`（改造自 `/earnings-preview`），整合進既有季報覆盤工作流改為「事前前瞻（開獎前）／事後覆盤（開獎後）」雙模式切換，開獎前鎖定既有模型 Base/Buy Under 基準與 Pass/Warning/Kill 門檻防範事後諸葛偏誤；(2) 於 `workflows/model-builder/` 新增 `decision-memo-audit`（改造自 `ic-memo`／`investment-memo`，徹底去券商化），搭配嚴格唯讀腳本 `scripts/run-decision-memo-ai.py`（複用 `model-builder-engine.py` 執行確定性 `model-audit`、安全邊際位階與 >90 天時效把關，強制 `BLOCKED_FIX_MODEL / NEEDS_VERIFICATION / READY_FOR_HUMAN_DECISION` 門檻）與頁內 Human Gate 面板，可一鍵帶入草稿至 Decision / Position Playbook 表單（仍須人工確認儲存）。 | 生效中 |
| **D-018** | 2026-12-06 | 投資組合整合「確定性健康體檢＋按需 AI 深度覆盤」（方案 A — 六頁收官） | 採方案 A，回收 D-011 備查之兩項跨個案概念，於 `workflows/portfolio-review/` 建立兩份規格書：`portfolio-health-drift`（改造自 `portfolio-rebalance`＋跨個案 >90 天過期估值掃描，100% 確定性零 API 成本計算權重偏移 ±5%、單股 ≥25%、單類別 ≥40%、衛星 >40%、未建案持股、model-audit CRITICAL、Thesis 警示與 Buy Under 位階）與 `portfolio-review-brief`（改造自 `client-review`＋`portfolio-monitoring`＋D-011 決策歸因學習，按需唯讀 AI 診斷隱性主題相關性、決策紀律歸因與優先維護清單）。明確排除美式 `tax-loss-harvesting`、401k/IRA/Estate、自動再平衡買賣單與 D-011 私募中後台。 | 生效中 |

---

## 二、既有資產快照

- **核心研究卡片（`research/`）**：`cpo`、`fau`、`glass-bridge`、`hbm`、`ai-liquid-cooling`
- **既有合法來源（`data/news/sources.json`）**：10 個固定官方／公開來源（CNA 財經、金管會、證交所 OpenAPI、MOPS 重訊、Fed、NVIDIA、BLS CPI/EmpSit、EIA Today/Press）＋ `web-discovery-daily`（Bing News RSS，不存全文）。
- **核心管線**：`scripts/update-morning-brief.ps1` → `collect-evidence.py` → `collect-news.py` → `integrate-news-event-evaluation.py` → `generate-morning-brief.py` → `data/morning-brief.json`。

---

## 三、階段進度追蹤

### 階段一：立刻止血＋既有來源過濾強化（已完成並驗證 — 2026-11-29）
- [x] 建立 `GEMINI.md` 工作區常駐規則與本現況總帳
- [x] 修正 `integrate` 因外部新聞標題含 `buy`/`sell`/分析師字眼導致整條每日管線崩潰（`exitCode: 2`）的問題：於 `collect-news.py` 加入單篇隔離機制，並於 `collect-web-discovery.py` 加強報牌／農場文攔截
- [x] 強化現有來源雜訊過濾：修正 `short sales`／`sell-off`／`buyback`／`買回庫藏股`／`禁空令` 誤判；將聯準會非貨幣政策行政公告（大學生比賽、個別前員工裁罰等）降權為 `Other (1★)`，避免污染全球前五大
- [x] 強化 `collect-evidence.py` 網路請求自動重試（最多 3 次、退避等待），降低 FRED／Stooq／TWSE 單次逾時導致市場溫度變 `UNKNOWN` 的機率
- [x] 完成既有回歸測試與今日（2026-11-29）真實新聞批次端到端驗證（79 則全數順利通過 `integrate`，產生 58 筆評估、3 則報牌文於 Discovery 階段攔截、台股禁空令真實新聞完整保留）

### 階段二：導入 AI 語意層，對齊 Rev A8 標準（方案 A 已實作與離線驗證完成 — 2026-11-29，待填入 Gemini API Key 啟用即時連線）
- [x] **決策 D-006（2026-11-29）**：確認採用 **方案 A** — 現有 08:00 Windows 排程接入 Gemini API（預設 `gemini-2.5-flash`，啟用 Google Search Grounding），先經既有來源過濾，再依 Rev A8 護欄與六大步驟生成並直接寫入 `data/morning-brief.json`；未設金鑰或 API 異常時自動安全退回本機既有管線。
- [x] 建立 `scripts/generate-morning-brief-ai.py`（零外部套件相依，採兩段式呼叫：第一段即時搜尋＋查核，第二段嚴格 JSON 抽取；內建 `[UNSOURCED]` 護欄、不報牌安全過濾、自動對照 4 張研究卡 `cpo`/`fau`/`glass-bridge`/`hbm` 與 `investor-watch.json`）
- [x] 升級 Morning Brief 網頁介面（`index.html`、`js/data-engine.js`、`style.css`）：完整支援 Rev A8 標章、10 項市場表（含 `[UNSOURCED]` 高亮）、五維度總經條列、【因果傳導速覽】、【我的判讀】、台灣／全球前五大（附研究卡直達按鈕）、未來一週 🔴🟡🟢 風險燈號與觀察提醒（100% 向下相容舊版 `revA2`）
- [x] 接線至每日排程 `scripts/update-morning-brief.ps1`，並新增本機設定與單次測試工具 `scripts/set-gemini-key.ps1`、`scripts/run-morning-brief-ai.ps1`；於 `.gitignore` 加入 `.env` / `.env.local` 防止金鑰外洩
- [x] 完成離線端到端驗證（缺金鑰安全回退碼 10、完整 Rev A8 結構／`[UNSOURCED]`／研究卡驗證／不報牌過濾／風險燈號全數通過、PowerShell 語法零錯誤）
- [x] **首次即時連線驗證通過（2026-11-29）**：採用 `gemini-3.8-flash`（Google 已對新金鑰淘汰 `gemini-2.5-flash`），成功產出完整今日 Rev A8 晨報（10 項市場表全數補齊無空白、五維度總經＋因果鏈＋我的判讀、台股前五大、全球前五大、未來一週 🔴🟡 風險燈號，並自動對應研究卡）
- [x] **網頁渲染修復與內容護欄升級（2026-12-01 → 2026-12-05 瀏覽器實測通過）**：修復 `js/data-engine.js` 呼叫 `renderRevA2` 傳錯參數導致 Rev A8 六大區塊空白的錯誤、在 Rev A8 模式隱藏冗餘舊卡片與 `UNKNOWN` 雜訊、收緊 `generate-morning-brief-ai.py` 時效性／未來事件日期過濾／Investor Watch 未證實疑問隔離護欄；實際於瀏覽器驗證 `http://localhost:8765/` 零 JS 錯誤、六大區塊與 10 項市場表全數正常顯示，且每日 08:00 排程已連續穩定自動產出至 `2026-12-05`。
- [x] **專案差異整理與 GitHub 同步治理（2026-12-05）**：清空 `tmp/` 測試暫存、將 39 份歷史草稿（`P0-*`、`GATE-07`、舊版 `.docx`）歸檔至 `docs/Archive/`、更新 `.gitignore` 將個人研究卡片／投資追蹤與每日執行期檔案改為僅留本機（本機資料完整無損），並完成分批提交與 GitHub 同步。

### 階段三：Market Research 工作流整合（方案 C — 2026-12-05 完成 Phase A 實戰驗證與 Phase B 上線）
- [x] **決策 D-008（2026-12-05）**：拍板採用方案 C，將 Anthropic `Market Researcher` 規格書思想本土化整合進 InvestorTwin（捨棄 `pptx-author`，維持 D-004 公開來源與 D-007 本機草稿隔離）。
- [x] **Phase A 規格書建立完成（2026-12-05）**：於 `workflows/market-research/` 建立 `README.md`、兩份 `agents/` 規格書（`research-orchestrator.md`、`card-synthesizer.md`）與四份改造後 `skills/*/SKILL.md`（`sector-value-chain`、`competitive-moat`、`dna-valuation-check`、`dna-candidate-filter`），並通過規格與憲法護欄測試 `tests/p2-112-market-research-workflow-specs.py`。
- [x] **Phase A 首次實戰驗證與正式入庫（2026-12-05）**：以「AI 伺服器水冷（`ai-liquid-cooling`）」走完 Checkpoint 1 大綱核准 → 公開來源四技能蒐證 → `research/_drafts/ai-liquid-cooling-20261205/` 草稿包 → Checkpoint 2 人工拍板，正式建卡入庫 `research/ai-liquid-cooling/`、加入 `data/research-queue.json`、同步更新 `data/theses/ai-thermal.json`（`under_review/low` → `active/medium`、`linkedResearch` 掛接）並重建 `data/knowledge-index.json`（通過 `tests/015-thesis-layer.ps1` 全 10 項檢核）。
- [x] **Phase B 本機 AI 管線與網頁 Human Gate 介面落地（2026-12-05）**：建立零外部套件相依的 `scripts/run-market-research-ai.py`（動態讀取同一套 `workflows/market-research/` Markdown 規格書，支援 `list-drafts` / `outline` / `run` / `approve`，內建缺金鑰安全回退碼 10、零報牌過濾與舊結論歷史保留），於 `serve.ps1` 掛接 `/api/market-research/*` 四個端點，並於研究卡頁面新增 `js/market-research-ui.js` 三步 Human Gate 操作介面；通過端到端測試 `tests/p2-113-market-research-phase-b.py`。

### 階段四：Model Builder 估值建模與稽核整合（方案 C — 2026-12-05 完成 Phase A 實戰驗證與 Phase B 上線）
- [x] **決策 D-009（2026-12-05）**：拍板採用方案 C，建立 `workflows/model-builder/`（保留 3 核心技能、沿用 `dna-valuation-check`、捨棄 `lbo-model`）、確定性計算與稽核引擎 `scripts/model-builder-engine.py`，Phase A 以雙鴻（3324）實戰驗證，Phase B 保留可選本機 `.xlsx` 匯出能力。
- [x] **Phase A 規格書、確定性引擎與雙鴻（3324）實戰入庫（2026-12-05）**：建立 `workflows/model-builder/` 5 份規格書、`scripts/model-builder-engine.py`（全 8 種估值法、財務品質橋接、2D 敏感度矩陣、二分法反推 DCF 隱含成長率、10 條獨立 `model-audit` 規則），通過 `tests/p2-114-model-builder-phase-a.py`；以雙鴻（3324）走完 Checkpoint 1 → 公開財報查核 → 確定性引擎計算與稽核 → Checkpoint 2 拍板，正式入庫 `data/investment-cases.json`（`3324-ai-liquid-cooling`）並掛接 `data/theses/ai-thermal.json`（`linkedDecision`）。
- [x] **Phase B 管線、動態公式 `.xlsx` 匯出器與網頁介面落地（2026-12-05）**：建立零外部套件相依的 `scripts/export-valuation-xlsx.py`（純 OOXML 4 工作表＋藍字輸入／黑字動態公式）與 `scripts/run-model-builder-ai.py`（支援 `list-drafts` / `audit-cases` / `outline` / `run` / `export-xlsx` / `approve`，CRITICAL 稽核錯誤強制阻擋入庫），升級 `js/workflow-engine.js` 補齊全部 8 種估值法計算，於 `serve.ps1` 掛接 `/api/model-builder/*` 端點與 `.xlsx` 下載，並於投資個案頁面新增 `js/model-builder-ui.js`；通過 `tests/p2-115-model-builder-phase-b.py` 與既有回歸測試。

### 階段五：Earnings Reviewer 季報覆盤與決策觸發器整合（方案 C — 2026-12-05 完成 Phase A 實戰驗證與 Phase B 上線）
- [x] **決策 D-010（2026-12-05）**：拍板採用方案 C，建立精簡複用版 `workflows/earnings-review/`（1 Agent + 2 Skills，100% 複用既有 `model-audit` 與 `model-builder-engine.py`），支援公開來源＋可選貼上法說逐字稿，Phase A 以雙鴻（3324）2026 Q3 財報與法說實戰驗證。
- [x] **Phase A 規格書、確定性引擎與雙鴻（3324）2026 Q3 實戰入庫（2026-12-05）**：建立 `workflows/earnings-review/` 4 份規格書、`scripts/earnings-review-engine.py`（QoQ / YoY / bps 差異、單季 FCF 轉換率、估值 Before vs. After 漂移與三級 Decision Trigger）並通過 `tests/p2-116-earnings-review-phase-a.py`；完成雙鴻 2026 Q3 季報與法說壓力測試（判定 `CHALLENGED` / `RE_RUN_VALUATION`），經 Checkpoint 2 拍板追加至 `research/ai-liquid-cooling/` 並微調 `3324-ai-liquid-cooling` TTM EPS（`44.72` / Base `804.96`）。
- [x] **Phase B 管線與網頁 Human Gate 覆盤介面落地（2026-12-05）**：建立零外部套件相依的 `scripts/run-earnings-review-ai.py`（動態讀取 `workflows/earnings-review/` 規格書，支援公開來源與可選貼上法說逐字稿文字，強制經 `earnings-review-engine.py` 計算與 `CRITICAL` 稽核阻擋），於 `serve.ps1` 掛接 `/api/earnings-review/*` 四個端點，並於「📋 投資個案」頁面新增 `js/earnings-review-ui.js`；通過 `tests/p2-117-earnings-review-phase-b.py` 與全套回歸測試。

### 階段六：Phase 3 UI / UX — 統一設計規範與全站介面基礎升級（2026-12-05）
- [x] **決策 D-012（2026-12-05）**：建立 `docs/design-system.md` 作為單一前端設計規範，並定案市場漲跌色採「依市場慣例」（台股紅漲綠跌、美股／國際綠漲紅跌）。
- [x] **全站 CSS 變數統一與基礎版面升級（2026-12-05）**：重構 `style.css` 將所有頁面與三大工作流模組全面收斂至 `:root` 69 個 `--it-*` Design Tokens（`:root` 之外零硬編碼色碼）、全站數值強制 `tabular-nums`、補齊直屏窄螢幕（`@media (max-width: 768px)`）防溢位自適應並完整保留既有橫屏契約；微調 `js/data-engine.js` 與 `index.html` 使 Morning Brief 10 項市場表數值欄右對齊並依市場慣例上色；通過 `tests/p2-118-design-system-audit.py` 與全套回歸測試。
- [x] **頁面模組 1 — Morning Brief 與今日工作檯（Daily Workbench）介面升級（2026-12-05）**：
  - **Morning Brief（`#brief`）**：將「今日重點摘要」升級為置頂高層次主視覺卡（自動將 `台灣焦點` / `全球焦點` 拆為雙欄焦點卡，並內建直達「前往今日工作台 →」「檢視研究佇列」與區塊快速跳轉列）；將 `Today's 3 Things` 提昇至主摘要正下方以卡片網格呈現；移除重複的巢狀副標與多餘裝飾說明，新聞與後續事件卡改為排序徽章＋日期標籤＋簡潔「摘要／影響／關注點」標籤結構。
  - **今日工作檯（`#today`）**：新增置頂「今日待辦與追蹤總覽」4 格 KPI 狀態卡（投資意義變化／Investor Watch／Investment Check／Research Queue，支援一鍵跳轉與動態下一步提示）；`Investor Watch` 與 `Investment Check` 改為結構化卡片（頂部狀態與 `UNKNOWN` 徽章、雙欄中繼資訊網格，並自動過濾與主題完全重複的原始文字）；`Research Queue` 改為帶來源徽章的卡片網格。
  - **驗證**：新增並通過 `tests/p2-119-brief-today-workbench-audit.py`（連同 `p2-106`、`p2-110`、`p2-112`–`p2-118`、`015-thesis-layer.ps1` 全數 PASS，全站維持 `:root` 外零硬編碼色碼）。
- [x] **頁面模組 2 — 研究佇列（Research Queue）與研究卡片（Research Cards）介面升級（2026-12-05）**：
  - **統一清單卡片與標籤系統**：`#queueList` 與 `#cardList` 統一採用相同卡片圓角、內距與網格排版（`buildResearchListCard`），每張卡片固定顯示標的代號深色標籤（自動取自關聯投資個案，如 `3324`）、研究／結論狀態語意標籤（`supported` / `uncertain` / `研究中`）、來源標籤、兩行核心摘要與產業膠囊標籤，並同步升級 `Research Candidates` 與 `Opportunity Radar` 為一致卡片語彙。
  - **可掃描研究卡詳情（核心論點摘要 + 關鍵指標）**：重構 `WorkflowEngine.renderResearch`，改為「頂部標題與標籤列（含可直達投資個案的標的代號按鈕）→ 4 格關鍵指標列（結論狀態 / Integrity Gate / 連結 Thesis / 來源與筆記數量）→ 核心摘要與 Investment Thesis 雙欄 → 結構化 Q1/Q2/Q3 研究結論與正反證據對照 → 橫向 `Research → Thesis → Case → Decision` 追溯鏈」；長篇研究筆記自動抽取主題標籤並以兩行預覽＋單鍵展開折疊，次要區塊（來源／時間軸／結論歷史／Evidence Intake）與編輯表單改為折疊抽屜，大幅縮減單卡捲動長度並完整保留所有既有功能與 DOM 合約。
  - **驗證**：新增並通過 `tests/p2-120-queue-and-research-cards-audit.py`（連同 `p2-106`、`p2-110`、`p2-112`–`p2-119`、`015-thesis-layer.ps1` 全 12 項檢核 PASS）。
- [x] **頁面模組 3 — 投資案估值（Investment Case Valuation）介面升級（2026-12-06）**：
  - **投資個案清單卡片（`#caseList`）**：升級為統一卡片網格，直接顯示標的代號、主估值方法、狀態標籤與三欄迷你估值條（現價 / Base / Buy Under，全套用 `tabular-nums`）。
  - **頂部關鍵估值指標卡與情境對照表**：重構 `WorkflowEngine.renderInvestmentCase`，將原本埋在最底部的估值結果置頂為 4 格摘要指標卡（現價與折溢價、目標價 Bear/Base/Bull 區間＋視覺定位條、安全邊際與 Buy Under 內聯調整、現價隱含 TTM P/E / Forward P/E / P/B 位階），下方緊接橫向防溢位「多方法情境估值對照表（Scenario Matrix）」，所有數值右對齊且強制等寬。
  - **分區對齊計算明細與假設條件**：`Valuation Profile` 改為 4 欄配置卡；估值輸入拆為「已選用主／次／交叉驗證方法（預設展開、表格對齊參數／輸入／來源／日期／儲存）」與「其他 5 種備用方法（折疊抽屜）」並移除行內硬編碼警語色碼；Thesis / Working Notes、Investment Decision 與 Position Playbook 同步收斂為對齊卡片與可折疊編輯抽屜。
  - **驗證**：新增並通過 `tests/p2-121-investment-case-valuation-audit.py`（連同 `p2-106`、`p2-110`、`p2-112`–`p2-120`、`015-thesis-layer.ps1` 全 13 項檢核 PASS，全站維持 `:root` 外零硬編碼色碼）。
- [x] **頁面模組 4 — 投資組合檢視（Portfolio Review）落地與窄螢幕保護（2026-12-06）**：
  - **本機私密資料接口（Local-first）**：於 `serve.ps1` 新增 `GET / POST /api/portfolio`（寫入本機 `data/portfolio.json`，並同步列入 `.gitignore` 嚴防外洩），支援人工新增／編輯／刪除持股與一鍵帶入既有 Investment Cases（絕不捏造假持股，不輸出買賣指令）。
  - **核心／衛星視覺分群與頂部總覽**：建立 `js/portfolio-ui.js`，頂部提供 4 格總覽 KPI（總持股市值、Core 8–10 年／Satellite 3–5 年雙色配置條、依市場慣例著色之未實現損益與報酬率、投資個案覆蓋率）；支援「核心／衛星分組（預設）」「僅看核心」「僅看衛星」「依產業類別分組」四種檢視模式，並附帶「追蹤中投資個案（尚未列入持股）」對照表。
  - **固定表頭＋首欄固定＋窄螢幕橫向捲動保護**：持股明細表以 `<colgroup>` 精準分配 10 欄比例並強制 `table-layout: fixed`、`tabular-nums` 右對齊、`position: sticky` 固定表頭與首欄（標的／代號），外層包覆平滑觸控捲動容器與窄螢幕滑動提示，確保透過手機或縮小視窗經 Tailscale 連線檢視時零跑版。
  - **驗證**：新增並通過 `tests/p2-122-portfolio-review-audit.py`（含 `serve.ps1` PowerShell AST 零語法錯誤檢查，連同 `p2-106`、`p2-110`、`p2-112`–`p2-121`、`015-thesis-layer.ps1` 全 14 項檢核 PASS）。

### 階段七：Morning Brief 金融專精技能升級（方案 A — Rev A8+，2026-12-06 完成落地與驗收）
- [x] **決策 D-013（2026-12-06）**：拍板採用方案 A，建立 `workflows/morning-brief/`（`README.md`＋4 份 `SKILL.md`：`coverage-pulse`、`catalyst-linker`、`thesis-signal-detector`、`earnings-preview-trigger`），嚴守 Detect ≠ Decide、Impact ≠ Recommendation 與本機檔案唯讀邊界。
- [x] **升級 AI 晨報管線（`scripts/generate-morning-brief-ai.py`）**：新增唯讀載入器自動讀入本機 `data/portfolio.json`（若有）、`data/investment-cases.json`、`data/theses/*.json` 與 `workflows/morning-brief/skills/*/SKILL.md`；內建決定性後置護欄（強制過濾幻覺 ID、強制 7 日條件前瞻門檻、強制 Kill Criteria 訊號標記 `evidenceClass: "INFERENCE"`、全欄位報牌詞彙淨化與 `todayFingerprint` 去重鍵），100% 向下相容既有每日 08:00 排程。
- [x] **升級 Morning Brief 前端渲染（`js/data-engine.js`、`style.css`、`index.html`）**：`Today's 3 Things` 支援標的代號、假設訊號／Kill Criteria 警示徽章與「檢視投資個案／開啟研究卡」直達鍵；「後續應注意事項」支援標的標籤、假設檢驗點（`檢驗假設`）與 7 日內條件式「📋 財報／法說前瞻必看指標」區塊。
- [x] **驗證**：新增並通過端到端離線驗收 `tests/p2-123-morning-brief-financial-skills.py`（連同 `p2-110`、`p2-112`–`p2-122` 與 `015-thesis-layer.ps1` 全 14 項檢核 PASS，且唯讀檔案雜湊零變動）。

### 階段八：今日工作台 AI 快速查證工作流（方案 A — D-014，2026-12-06 完成落地與驗收）
- [x] **決策 D-014（2026-12-06）**：拍板採用方案 A，補齊 `Morning Brief → 今日工作台快速查證 → 研究卡 → 投資個案 → 投資組合` 之最後一塊 AI 輔助拼圖；建立 `workflows/today-workbench/`（`README.md`、`investment-check-verifier/SKILL.md`、`watch-evidence-scanner/SKILL.md`）。
- [x] **本機唯讀查證引擎與 API（`scripts/run-today-verify-ai.py`、`serve.ps1`）**：動態讀取 `SKILL.md` 與本機關聯研究卡／Thesis／投資個案，採兩段式 Gemini 公開搜尋＋結構化抽取（缺金鑰安全回退碼 10）；內建保守判定護欄（無 FACT/ESTIMATE 強制回落 `UNKNOWN`）、Watch 雙重佐證靜音門檻（無實質事實與來源強制 `KEEP_QUIET`）與嚴格去買賣建議淨化器；於 `serve.ps1` 掛接 `/api/today-verify/check`、`/api/today-verify/watch` 及 `POST /api/investor-watch` `updateVerification` 動作。
- [x] **今日工作台頁內 Human Gate 審閱面板（`js/investment-check.js`、`js/investor-watch.js`、`style.css`、`index.html`）**：`Investment Check` 新增「🤖 AI 查證草稿」按鈕並以頁內四類證據＋可編輯 Assessment 審閱面板全面取代連環 `window.prompt`；`Investor Watch` 新增「🔍 AI 查核新證據」按鈕，呈現靜音／新證據候選摘要與一鍵寫入驗證備註／升級 Check 按鈕。
- [x] **驗證**：新增並通過端到端離線驗收 `tests/p2-124-today-workbench-ai-verify.py`（連同 `p2-110`、`p2-112`–`p2-123` 與 `015-thesis-layer.ps1` 全 15 項檢核 PASS，且唯讀資料檔零變動、`serve.ps1` 語法零錯誤、`:root` 外零硬編碼色碼）。

### 階段九：研究佇列 DNA 入列前快篩（方案 A — D-015，2026-12-06 完成收官落地與驗收）
- [x] **決策 D-015（2026-12-06）**：拍板採用方案 A，建立 `workflows/research-queue/`（`README.md`、`skills/pre-queue-screen/SKILL.md`，100% 複用 `dna-candidate-filter`），完成 Anthropic 金融 Agent Skills 於 Investor Twin 全循環之最後一塊拼圖。
- [x] **本機唯讀快篩引擎與 API（`scripts/run-queue-screen-ai.py`、`serve.ps1`）**：支援單一公司與產業主題雙模式，動態併讀 `pre-queue-screen` 與 `dna-candidate-filter` 規格書；內建決定性護欄（單一公司觸犯 Handbook 4.5 硬排除強制回傳 `REJECT`、本機既有研究卡／佇列重複比對、四類證據分離、去買賣建議淨化與缺金鑰安全回退碼 10）；於 `serve.ps1` 掛接 `POST /api/queue-screen/run`。
- [x] **研究佇列頁內快篩審閱卡（`js/queue-screen-ui.js`、`index.html`、`app.js`、`style.css`）**：於研究佇列頂部新增「🧪 DNA 入列快篩」按鈕（保留原本「直接加入佇列」），展開頁內審閱卡呈現 `ADMIT / BORDERLINE / REJECT` 判定、候選標的 DNA 標記、四類證據與可編輯之研究卡標題／slug／核心研究問題；唯有使用者點選「確認加入佇列（並帶入研究問題）」才正式寫入。
- [x] **驗證**：新增並通過端到端離線驗收 `tests/p2-125-research-queue-prescreen.py`（連同 `p2-110`、`p2-112`–`p2-124` 與 `015-thesis-layer.ps1` 全 16 項檢核 PASS，且 `data/research-queue.json` 唯讀雜湊零變動、`serve.ps1` 語法零錯誤、`:root` 外零硬編碼色碼）。

### 階段十：研究卡進階選用金融技能擴充（方案 A — D-016，2026-12-06 完成落地與驗收）
- [x] **決策 D-016（2026-12-06）**：拍板採用方案 A，沿用既有研究卡 AI 工作流（`run-market-research-ai.py`、`/api/market-research/*`、`js/market-research-ui.js`），零膨脹擴充 2 項按需勾選技能：`company-deep-dive`（單公司商業模式與長期體質深拆，去評級／去目標價）與 `counter-thesis-audit`（魔鬼代言人反方壓力測試、財務治理紅旗與可證偽 `Kill Criteria`）。
- [x] **規格書與主控對齊**：於 `workflows/market-research/skills/` 建立 `company-deep-dive/SKILL.md` 與 `counter-thesis-audit/SKILL.md`，同步更新 `workflows/market-research/README.md` 與 `agents/research-orchestrator.md`（完整保留原本 4 項核心技能之 YAML frontmatter 預設契約）。
- [x] **執行器與前端介面接入**：於 `scripts/run-market-research-ai.py` 區分 `DEFAULT_SKILLS`（4 項預設）與 `OPTIONAL_SKILLS`（2 項選用），僅於勾選時動態掛載對應規格書與延伸報告章節，並擴充賣方評級淨化詞庫；於 `js/market-research-ui.js`、`style.css`、`index.html` 新增兩枚預設不勾選之虛線選用核取晶片。
- [x] **驗證**：新增並通過端到端驗收 `tests/p2-126-market-research-optional-skills.py`（連同 `p2-110`、`p2-112`–`p2-125` 與 `015-thesis-layer.ps1` 全 17 項檢核 PASS，`:root` 外零硬編碼色碼，且未核准前不寫入正式研究卡）。

### 階段十一：投資個案「法說事前前瞻＋決策前總檢」雙閉環（方案 A — D-017，2026-12-06 完成落地與驗收）
- [x] **決策 D-017（2026-12-06）**：拍板採用方案 A，在不增加頁面大區塊的前提下，補齊單一投資個案「建模 → 事前鎖門檻 → 事後對答案 → 決策前紀律總檢」最後兩段閉環。
- [x] **法說事前前瞻模式（`earnings-preview-brief`）**：建立 `workflows/earnings-review/skills/earnings-preview-brief/SKILL.md`，擴充 `scripts/run-earnings-review-ai.py`（`--mode preview`、確定性讀算 `model-builder-engine.py` 鎖定 Base / Buy Under 基準、僅寫入本機 `research/_earnings_drafts/<id>-preview-<date>/`），於 `serve.ps1` 掛接 `POST /api/earnings-review/preview`，並於 `js/earnings-review-ui.js` 新增「事後覆盤／法說前瞻」雙模式切換。
- [x] **決策前總檢與 Playbook 審查（`decision-memo-audit`）**：建立 `workflows/model-builder/skills/decision-memo-audit/SKILL.md` 與嚴格唯讀腳本 `scripts/run-decision-memo-ai.py`（複用 `model-builder-engine.py` 強制執行確定性 `model-audit`、Buy Under 位階、>90 天估值時效與 Playbook 完整度把關，AI 不得覆寫 `BLOCKED_FIX_MODEL` 判定），於 `serve.ps1` 掛接 `POST /api/decision-memo/run`，並透過 `js/decision-memo-ui.js` 與 `js/workflow-engine.js` 於投資個案詳情區內嵌「📝 產出決策前總檢草稿」頁內 Human Gate 面板（支援人工審閱後預填至 Decision / Playbook 表單，不自動寫入）。
- [x] **驗證**：新增並通過端到端驗收 `tests/p2-127-investment-cases-preview-and-memo.py`（連同 `p2-110`、`p2-112`–`p2-126` 與 `015-thesis-layer.ps1` 全 18 項檢核 PASS，且 `serve.ps1` AST 零語法錯誤、唯讀資料雜湊零變動、`:root` 外零硬編碼色碼）。

### 階段十二：投資組合「確定性健康體檢＋按需 AI 深度覆盤」（方案 A — D-018，2026-12-06 六頁全循環收官）
- [x] **決策 D-018（2026-12-06）**：拍板採用方案 A，完成 Investor Twin 六大核心頁面之 Anthropic 金融技能最後一塊拼圖，同步回收 D-011 備查之「跨個案過期估值檢查」與「Decision History 歸因學習」。
- [x] **規格書與明確邊界**：於 `workflows/portfolio-review/` 建立 `README.md`、`skills/portfolio-health-drift/SKILL.md` 與 `skills/portfolio-review-brief/SKILL.md`，明確排除美式稅損收割、退休／信託規劃、自動再平衡下單與 D-011 私募中後台。
- [x] **確定性引擎、唯讀 AI 覆盤與 API**：建立零相依嚴格唯讀腳本 `scripts/run-portfolio-review-ai.py`（`--mode health` 零 API 成本秒算權重偏移、集中度、未建案、>90 天過期估值、`model-audit` 與 Buy Under 位階；`--mode review` 鎖定確定性數據執行隱性相關性與決策歸因覆盤並強制去買賣／再平衡詞彙）；於 `serve.ps1` 掛接 `GET /api/portfolio/health` 與 `POST /api/portfolio/review`。
- [x] **投資組合介面整合**：升級 `js/portfolio-ui.js`、`style.css` 與 `index.html`，於總覽區下方自動呈現常駐「🩺 投組健康、偏移與估值時效體檢」卡（含 6 項統計指標、附直達個案按鈕之警示列）與按需「🧠 AI 投組深度覆盤」頁內唯讀面板。
- [x] **驗證**：新增並通過端到端驗收 `tests/p2-128-portfolio-health-and-review.py`（連同 `p2-110`、`p2-112`–`p2-127` 與 `015-thesis-layer.ps1` 全 19 項檢核 PASS，並於真實本機資料實測正確抓出 `3363-glass-bridge` 113 天過期估值與 2 項 `model-audit` CRITICAL、`serve.ps1` 語法零錯誤、`:root` 外零硬編碼色碼）。
