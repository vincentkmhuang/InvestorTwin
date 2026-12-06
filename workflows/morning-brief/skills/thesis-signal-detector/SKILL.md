---
name: thesis-signal-detector
description: 改編自 Anthropic thesis-tracker（僅保留 Detect 偵測層）。將過去 48 小時證實事件比對本機 Thesis 與 Kill Criteria，發出待人工驗證之訊號提示，嚴禁自動修改 Thesis 狀態。
---

# Thesis Signal Detector（假設與 Kill Criteria 輕量預警）

## 憲法紅線
- **只偵測、不裁決、不寫檔**：本技能永遠不得修改 `data/theses/*.json` 或 `data/investment-cases.json` 內的 `status`、`conviction` 或 `decision`。
- **證據分級誠實**：任何「可能支持／挑戰／觸及 Kill Criteria」的判讀，本質皆為 `INFERENCE`（推論），須明確提醒由投資人於今日工作台或季報覆盤人工查證。

## 比對邏輯
1. 逐一檢視本機 `data/theses/*.json`（核心假設、失效條件）與 `data/investment-cases.json`（`killCriteria`、`toBeVerified`）。
2. 若過去 48 小時經主流權威來源證實的事件，明顯涉及上述任一條件，於 `today3Things[]` 中標註：
   - `signalType`: `"kill_criteria_alert"`（疑似觸及 Kill Criteria 警戒線）或 `"thesis_signal"`（顯著支持或挑戰核心假設）
   - `thesisSignal`: `"KILL_WATCH"` | `"CHALLENGING"` | `"SUPPORTING"` | `"INFO"`
   - `thesisId`: 對應既有 `Thesis ID`
   - `nextAction`: 指引下一步人工查核動作（例如「啟動 Earnings Reviewer 季報覆盤」或「建立 Investment Check 查證」）。
3. 若無實質新證據，保持安靜，不得製造焦慮性假警報。
