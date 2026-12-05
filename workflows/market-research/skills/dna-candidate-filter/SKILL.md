---
name: dna-candidate-filter
version: "1.0"
origin_reference: anthropics/financial-services/plugins/agent-plugins/market-researcher/skills/idea-generation/SKILL.md
subordinate_to:
  - docs/Investor Twin Handbook V2.0.md (Ch. 4.1-4.5)
  - workflows/market-research/agents/research-orchestrator.md
data_source_policy: public-only (D-004)
---

# Skill: `dna-candidate-filter` — Investor DNA 資格篩選器（非推薦名單）

## 1. 目標
徹底改造 Anthropic 原本偏向賣方薦股與空頭篩選的 `idea-generation`，改為嚴格執行 **Investor Twin Handbook Chapter 4（Investor DNA）** 的資格過濾器：
> **不回答「該買哪一檔」，只回答「這個產業中，哪些公司符合我的投資憲法與基本面硬門檻、哪些公司直接觸犯排除條款、以及留下來的公司還有哪些關鍵問題尚未被證實？」**

---

## 2. Investor DNA 硬性過濾規則（Handbook 4.1–4.5）

### 2.1 絕對排除紅線（Hard Exclusions — 觸犯即踢出投資候選池）
逐家檢核以下四條規則，任何一條成立即標為 **`EXCLUDED`**（仍可作為產業供應鏈「觀察指標公司」，但不可列為個人投資候選標的）：
1. **興櫃／未上市新興股票**（只限正式上市／上櫃與成熟美股市場）。
2. **沒有實際營收的公司**。
3. **沒有實際營收的新藥／生技公司**。
4. **KY 股票**（**唯二已知例外：`臻鼎-KY`、`中租-KY`**；其餘 KY 股一律排除）。

> 註：嚴禁納入放空（Short）名單或短線當沖／題材炒作標的。

### 2.2 分級基本面硬門檻（Handbook 4.3 — 台股核心標準）
針對未觸犯排除紅線的公司，依資本額級距逐項核對：

| 規模分級 | 資本額條件 | 上市年資 | 連續獲利門檻 | 連續股利門檻 |
|---|---|---|---|---|
| **Large Cap（大型股）** | ≥ 300 億元 | ≥ 20 年 | 連續 15 年 EPS ≥ 1 元 | 連續 15 年股利 ≥ 1 元 |
| **Mid Cap（中型股）** | 100 – 300 億元 | ≥ 12 年 | 連續 10 年 EPS ≥ 2 元 | 連續 10 年股利 ≥ 1.5 元 |
| **Small Cap（小型股）** | < 100 億元 | ≥ 8 年 | 連續 6 年 EPS ≥ 3 元 | 連續 6 年股利 ≥ 2 元 |

> **美股標的處理原則（Handbook 4.1）**：台股為主、美股為輔；美股公司不硬套新台幣資本額與台股配息年資格式，但仍須符合「具實質營收、成長型長期競爭力、Core（8–10 年）／Satellite（3–5 年）定位清楚」，並明確標示為「美股輔助／供應鏈源頭觀察」。

### 2.3 嚴謹判定狀態（三值邏輯，禁止糊弄過關）
每一條門檻條件只允許三種判定結果：
- `PASS`：有公開一手資料明確證實符合條件。
- `FAIL`：有公開一手資料明確證實不符合條件（註明具體缺口，例如「近年度虧損，不符連續 6 年 EPS ≥ 3 元」）。
- `UNVERIFIED`：目前公開搜尋無法取得完整多年期序列（例如僅查到近 3 年，缺前 7 年），不可直接判為 `PASS`。

---

## 3. 輸出分類與嚴格禁令

將本次研究樣本公司清楚歸入三大類（**禁止排序推薦「第一名必買」**）：

1. **A 類｜符合 DNA 資格之觀察名單（DNA-Qualified Watchlist）**
   - 必須列明：規模分級、Core/Satellite 潛在定位、已驗證 `PASS` 項目、以及**尚未被證實的 1–2 個核心研究問題（Open Research Questions）**與**失效條件（Kill Criteria）**。
2. **B 類｜產業關鍵但未達 DNA 門檻／資料待補（Supply-Chain Signal Only / Pending Verification）**
   - 例如：處於關鍵供應鏈位置（如光通訊核心驗證廠），但近期仍虧損或上市年資／連續 EPS 尚未達標，或多年期資料 `UNVERIFIED`。
   - 角色定位：留作**產業領先訊號觀測站**，明確標註「為何目前不符合基本面硬門檻」。
3. **C 類｜觸犯排除條款（Excluded）**
   - 明確列出觸犯哪一條 Handbook 4.5 排除規則。

### 嚴格禁令
- ❌ 不可出現買進、逢低布局、加碼、目標價、潛在上漲空間、勝率高等報牌語氣。
- ❌ 不可因「題材很熱」就放寬 Handbook 4.3 / 4.5 門檻；若要打破原則，只能提醒使用者「此標的未符現行 DNA，若要例外納入須由人類明確拍板」。
