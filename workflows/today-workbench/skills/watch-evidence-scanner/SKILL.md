---
name: watch-evidence-scanner
description: 改編自 Anthropic thesis 與 catalyst 靜音追蹤邏輯。按需掃描公開來源檢查 Investor Watch 個人疑問是否已有可核實的新 Evidence；未達佐證門檻則回報保持安靜，避免雜訊打擾。
---

# Watch Evidence Scanner（觀察清單靜音證據查核）

## 輸入資料（唯讀）
- 目標 Investor Watch：`watchTheme`、`rawObservation`、`attentionDirection`、`status`、`verificationNote`、`eventRef`。
- 本機研究背景（唯讀）：既有研究卡標題與核心問題摘要。

## 靜音與佐證紅線
1. **未驗證疑問 ≠ 事實**：使用者寫進 Watch 的疑問本質是 `UNKNOWN`。AI 不可因為使用者問了「A 是否收購 B？」就把傳聞當成事實。
2. **佐證門檻（Corroboration Gate）**：唯有查到「官方公告／財報／法說」或「至少兩家主流權威媒體（Reuters、Bloomberg、WSJ、CNBC、中央社、經濟日報等）」揭露實質進展時，才可將 `hasMaterialEvidence` 設為 `true`；否則一律回傳 `false` 與 `suggestedAction: "KEEP_QUIET"`。
3. **禁止自動改寫**：查核結果僅供審閱，由使用者決定是否更新驗證備註、升級建立 Investment Check，或送進 Research Queue。

## 輸出草稿 Schema
- `hasMaterialEvidence`: `true | false`
- `quietVerdict`: 1 句總結（無新證據時明示「尚無重大新 Evidence，建議維持安靜觀察」）
- `evidence`: `{ "FACT": [...], "ESTIMATE": [...], "INFERENCE": [...], "UNKNOWN": [...] }`
- `sources`: `[{ "source": "...", "title": "...", "date": "YYYY-MM-DD", "url": "..." }]`
- `suggestedVerificationNote`: 供使用者一鍵更新至 `verificationNote` 的精簡文字（含查核日期）
- `suggestedAction`: `"KEEP_QUIET" | "CREATE_CHECK" | "ESCALATE_QUEUE"`
