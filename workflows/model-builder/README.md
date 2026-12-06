# Investor Twin — Model Builder Workflow Specifications (Phase A + Phase B + D-017)

> **治理位階**：本目錄從屬於 [Investor Twin Handbook V2.0](../../docs/Investor%20Twin%20Handbook%20V2.0.md) 與 [現況與已拍板決策總帳](../../docs/INVESTOR_TWIN_STATUS_AND_DECISIONS.md)（決策 **D-009**、**D-017**）。
> **定位**：將 Anthropic `anthropics/financial-services` 的 `Model Builder`（及 `ic-memo`／`investment-memo` 決策前審查框架）規格書思想（假設與事實分離、動態計算、獨立模型稽核、敏感度分析、決策前紀律總檢）本土化改造，對齊 InvestorTwin 的 **Investment Case 估值與決策架構**、左側交易安全邊際思維與確定性數學計算原則。

---

## 一、核心設計原則（不可違反的紅線）

1. **確定性數學計算，禁止 LLM 心算**
   - AI 僅負責蒐集公開一手 `[FACT]` 財務數據、整理合理 `[ASSUMPTION]` 區間說明與撰寫文字判讀；**所有估值公式、折現計算、安全邊際（`buyUnder`）、2D 敏感度矩陣、反推隱含預期（Reverse Valuation）與模型稽核，一律交由確定性腳本 `scripts/model-builder-engine.py` 執行**。
2. **區間與反推 > 單點目標價（Handbook H1 / H4 / 4.1）**
   - 嚴禁輸出「單一目標價」或任何買賣建議（`Impact ≠ Recommendation`）。
   - 必須呈現 **Bear / Base / Bull 估值區間**、**安全邊際（Margin of Safety）對照**、**2D 敏感度矩陣**，以及**現價反推隱含預期（Reverse Valuation）**，協助左側交易投資人判斷「市場現在定價了多少樂觀預期」。
3. **事實與假設嚴格分離（`[FACT]` vs. `[ASSUMPTION]`）**
   - 歷史財報數字必須附 `asOf` 日期與公開來源（遵循 **D-004**，不假設 CapIQ / Daloopa 付費介面）；查不到一律標 `[UNSOURCED]`，**嚴禁為了配平模型而猜補數字**。
   - 所有前瞻成長率、合理倍數、折現率（WACC）與安全邊際一律標為 `[ASSUMPTION]`，最終主權歸投資人所有（Human Owns Decisions）。
4. **兩段式檢查點與資料治理隔離（D-007）**
   - **Checkpoint 1**：核准估值檔案設定（`valuationProfile`：公司類型、Primary / Secondary / Cross-check 估值方法與關鍵假設範圍）。
   - **Checkpoint 2**：所有模型產出先寫入本機草稿區 `research/_model_drafts/<caseId>-<YYYYMMDD>/`（受 `.gitignore` 的 `research/` 規則保護，不上傳 GitHub），且必須先通過 `model-audit` 稽核，經人類明確核准才寫入 `data/investment-cases.json`。

---

## 二、目錄架構與模組分工

```text
workflows/model-builder/
├── README.md                                        # 本說明文件
├── agents/
│   └── valuation-orchestrator.md                    # 建模總控規格書（改造自 model-builder.md）
└── skills/
    ├── financial-quality-bridge/SKILL.md            # 獲利品質與自由現金流橋接（改造自 3-statement-model）
    ├── multi-method-valuation/SKILL.md              # 多重估值、敏感度與反推預期（改造自 dcf-model）
    ├── model-audit/SKILL.md                         # 模型數學與邏輯獨立稽核（改造自 audit-xls）
    └── decision-memo-audit/SKILL.md                 # [D-017] 決策前總檢、事前驗屍與左側 Playbook 量化體檢（唯讀，改造自 ic-memo）
```

> **沿用與捨棄清單**：
> - **直接沿用（零重複）**：同業估值比較直接沿用 [dna-valuation-check/SKILL.md](../market-research/skills/dna-valuation-check/SKILL.md)。
> - **已捨棄（Parking Lot）**：`lbo-model`（私募槓桿收購模型）依 Handbook 11.4 Feature Gate 不納入。

---

## 三、兩階段落地路線（方案 C）

- **Phase A（現行）**：建立本目錄 Markdown 規格書＋確定性計算與稽核引擎 `scripts/model-builder-engine.py`，以真實標的（**雙鴻 3324**）跑通完整實戰驗證。
- **Phase B（驗證後啟動）**：補齊前端 `js/workflow-engine.js` 其餘估值法、掛接 Gemini AI 管線與「📋 投資個案」網頁 Human Gate 介面，並保留**可選匯出本機 `.xlsx` 試算表**能力（落於 `research/_model_drafts/`，僅留本機不上傳 GitHub）。
