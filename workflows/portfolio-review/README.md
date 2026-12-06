# Investor Twin — Portfolio Review Workflow Specifications (D-018)

> **治理位階**：本目錄從屬於 [Investor Twin Handbook V2.0](../../docs/Investor%20Twin%20Handbook%20V2.0.md) 與 [現況與已拍板決策總帳](../../docs/INVESTOR_TWIN_STATUS_AND_DECISIONS.md)（決策 **D-011** 備查收斂、**D-018**）。
> **定位**：將 Anthropic `wealth-management`（`portfolio-rebalance`、`client-review`）與 `private-equity`（`portfolio-monitoring`）之核心紀律本土化改造，對齊 InvestorTwin 的 **Core（8–10 年）／Satellite（3–5 年）** 投資組合架構，完成六大頁面全循環收官。

---

## 一、核心設計原則（不可違反的紅線）

1. **確定性數學優先，零 API 成本常駐體檢**
   - 所有權重、權重偏移（`actual - target`）、單一持股／類別集中度、Core/Satellite 比例、未實現損益歸因、90 天估值時效掃描與 `model-audit` 狀態，**一律由確定性腳本 `scripts/run-portfolio-review-ai.py --mode health` 計算（禁止 LLM 心算）**，每次開啟投資組合頁面即可零成本秒算呈現。
2. **嚴格唯讀與本機隱私隔離（D-007）**
   - `data/portfolio.json` 屬本機私密持股帳本（已列入 `.gitignore`），**絕不透過本工作流修改或上傳 GitHub**。
   - 無論確定性體檢（`health`）或按需 AI 深度覆盤（`review`），均為 **100% 唯讀**。
3. **Impact ≠ Recommendation（嚴禁自動再平衡買賣單）**
   - 嚴禁輸出「賣出 X 張 A 股轉買 Y 張 B 股」「建議減碼／加碼／停損」等操作指令。
   - 只呈現客觀偏移事實、隱性相關性風險、決策歸因學習與「本週優先重檢哪一檔研究／估值」的維護清單。
4. **四級證據分離與公開來源邊界（D-004 / Handbook H4）**
   - 所有關鍵推論必須明確標記 `[FACT]` / `[ESTIMATE]` / `[INFERENCE]` / `[UNKNOWN]`，缺漏數據標示 `[UNSOURCED]`，不依賴付費機構資料庫。

---

## 二、目錄架構與模組分工

```text
workflows/portfolio-review/
├── README.md                                        # 本說明文件
└── skills/
    ├── portfolio-health-drift/SKILL.md              # [確定性秒算] 權重偏移、集中度、未建案與 >90 天過期估值掃描
    └── portfolio-review-brief/SKILL.md              # [按需 AI 唯讀] 隱性主題相關性、決策紀律歸因與優先維護清單
```

> **明確排除（不納入 Investor Twin）**：
> - 美式稅務與財富傳承技能（`tax-loss-harvesting`、401k／IRA／Estate／Trust）— 不適用台灣個人投資人。
> - 自動再平衡下單指令 — 違反 `Human Owns Decisions`。
> - 私募中後台 `Valuation Reviewer`（GP/LP、Waterfall、ASC 820）— 依 **D-011** 續留 Parking Lot。
