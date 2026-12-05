---
name: sector-value-chain
version: "1.0"
origin_reference: anthropics/financial-services/plugins/vertical-plugins/equity-research/skills/sector-overview/SKILL.md
subordinate_to:
  - docs/Investor Twin Handbook V2.0.md
  - workflows/market-research/agents/research-orchestrator.md
data_source_policy: public-only (D-004)
---

# Skill: `sector-value-chain` — 產業總覽與台美供應鏈傳導檢核

## 1. 目標
建立一個主題或產業的結構化全貌，並回答 InvestorTwin 最核心的產業問題：
> **「這個趨勢是真的在發生，還是停在展會題材？如果是真的，利潤池與實質營收到底會落在美股源頭還是台股供應鏈的哪一段？」**

---

## 2. 必查維度與執行步驟

### Step 1｜市場規模與結構（Market Size & Structure）
- 釐清產業定義、細分市場與目標市場規模（TAM / SAM）及歷史／預估成長率（CAGR）。
- **證據紀律**：
  - 凡引用研調機構或公司法說的市場規模預估，一律標為 `[ESTIMATE]` 並註明機構／公司與發布年份。
  - 若公開來源無可靠數字，明確標註 `[UNKNOWN]` / `[UNSOURCED]`，不可用模糊詞彙混充。

### Step 2｜核心驅動因子與「Why Now?」
- 拆解促使這個產業現在出現轉折的 2–4 個結構性驅動因子（例如：算力瓶頸、功耗上限、政策法規、資本支出周期、技術世代交替）。
- 同時列出 **2–3 個主要逆風／延後風險（Headwinds & Bottlenecks）**，直接對照既有 Thesis 的 `invalidationConditions`。

### Step 3｜價值鏈拆解（Value Chain & Profit Pool）
- 將產業由上游至下游拆成 4–6 個關鍵環節（如：關鍵材料／IP → 核心晶片／元件 → 封裝測試／模組 → 系統組裝 → 終端雲端／品牌客戶）。
- 標註每一環節的：
  1. 技術瓶頸或產能約束在哪裡？
  2. 議價能力與毛利結構特徵（高壁壘利潤池 vs. 低毛利紅海代工）。

### Step 4｜美股源頭 → 台股供應鏈實質傳導檢核（InvestorTwin 專屬護欄）
建立「**訊號傳導分級表**」，嚴格區分四種狀態，**禁止把前兩階當成後兩階**：

| 傳導階段 | 定義 | 可採信的一手證據類型 | 常見誤判防呆 |
|---|---|---|---|
| **L1 題材點名** | 媒體或市場將公司歸類為概念股 | 媒體報導（非 FACT） | ❌ 不可視為訂單或業務暴露 |
| **L2 技術／客戶驗證** | 送樣、試產、工程樣品或客戶認證中 | 公司官方 IR、法說會原文、正式新聞稿 | ⚠️ 驗證 ≠ 量產出貨；時程仍受客戶牽制 |
| **L3 明確量產／產能擴張** | 董事會通過資本支出、量產爬坡公告 | MOPS 重訊、官方財報／法說會 | ⚠️ 上游龍頭量產 ≠ 單一台廠已有明確份額 |
| **L4 實質營收／訂單指引** | 財報揭露該業務分項營收、或官方給出具體營收佔比／金額指引 | 經會計師核閱財報、官方正式指引 | ✅ 唯一可直接證實「轉化為台廠業績」的階級 |

---

## 3. 標準輸出格式
1. **產業結構與驅動摘要**（附 `[FACT]` / `[ESTIMATE]` / `[INFERENCE]` / `[UNKNOWN]` 標籤）
2. **價值鏈與利潤池表格**
3. **台美供應鏈傳導分級表**（逐家公司標註 L1–L4、一手依據與 `asOf` 日期）
4. **對既有 Thesis 的衝擊判斷**（支持、挑戰、或證據不足）
