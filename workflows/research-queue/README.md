# Research Queue Pre-Screen Workflow（方案 A｜D-015）

> 本工作流為 Investor Twin「📥 研究佇列（Research Queue）」之入列前資格把關規格書，改編自 Anthropic `financial-services-plugins`（`equity-research`：`idea-generation` / `/screen`），並 100% 複用既有 [dna-candidate-filter](../../workflows/market-research/skills/dna-candidate-filter/SKILL.md) 與 [Investor Twin Handbook V2.0](../../docs/Investor%20Twin%20Handbook%20V2.0.md) 4.3／4.5 規則。

## 1. 憲法邊界（不可逾越）
- **入列把關（Admission Gate），非深度研究、非買賣建議**：只回答「這個主題／公司是否值得投入數小時做深度研究？該先問哪 2–3 個可證偽的核心問題？」；`ADMIT / BORDERLINE / REJECT` 僅代表**是否值得列入研究佇列**，絕非買賣建議（`Impact ≠ Recommendation`）。
- **強制複用 Investor DNA 4.3 / 4.5**：凡單一公司觸犯 Handbook 4.5 硬排除條款（無營收、興櫃／未上市、無營收新藥生技、一般 KY 股〔例外：臻鼎-KY、中租-KY〕），程式層強制判定 `REJECT`，幫投資人省下研究時間。
- **強制 Human Gate（唯讀快篩）**：AI 快篩絕不自動寫入 `data/research-queue.json` 或自動建卡；唯有投資人審閱快篩結果、微調研究問題並點選「確認加入佇列」後才正式寫入。

## 2. 技能與執行管線
- 技能規格書：[skills/pre-queue-screen/SKILL.md](skills/pre-queue-screen/SKILL.md)（動態併讀 `workflows/market-research/skills/dna-candidate-filter/SKILL.md`）
- 本機執行器：[scripts/run-queue-screen-ai.py](../../scripts/run-queue-screen-ai.py)
- 伺服器端點：`POST /api/queue-screen/run`（[serve.ps1](../../serve.ps1)）
