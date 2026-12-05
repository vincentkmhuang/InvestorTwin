# P0 第二批 Implementation SPEC｜B2–B7（審查草案）

- 文件狀態：DRAFT — 待人工審查
- 日期：2026-11-01
- 規格依據：`P0 第二批人工決策紀錄｜B2–B7 最終整合版`
- 本文件不是實作授權。

## 0. 目的與範圍

本 SPEC 將 B2–B7 人工決策轉成可供工程審查的行為規格。只涵蓋：
- Fed waiver 的逐項保存與條件判定（B2、B4）
- Child verdict 與 execution completeness 分離（B3）
- 正式報告識別、日期有效性及舊報告暫代（B5、B6）
- Path coverage、結構化狀態與 Exit Code（B7）
- 共用狀態定義、彙整及相容性原則

不包含未經確認的 C1–C12 實作細節，也不授權全面重寫 Runner。

## 1. 核心資料模型要求

### 1.1 共用狀態字典

至少須能表達以下語意，正式 enum 字串可在 schema review 時確認：

| 語意 | 建議狀態 | 定義 |
|---|---|---|
| 成功 | `PASS` | 已正常執行並通過 |
| 明確失敗 | `FAIL` | 有明確失敗證據 |
| 原本不預期執行 | `PLANNED` | 此項目依計畫不執行 |
| 有效舊報告暫代 | `SKIPPED` | 本次預期執行，但以符合 contract 的有效舊報告暫代 |
| 無法完整驗證 | `SKIPPED_INCOMPLETE` | 因資料或驗證條件不足而略過，不能視為通過 |
| 執行未完成 | `INCOMPLETE` | timeout、crash、中斷或未產生正式 verdict |
| 符合 waiver | `WAIVED` | 僅適用於通過明確 waiver 條件的特定 check item |

注意：表格是語意要求，不代表既有程式 enum 已採用這些字串。實作前需盤點既有狀態、consumer 與序列化格式。

### 1.2 分層資料

- Check item：保存單項驗證狀態與原因。
- `waivedItems`：保存每一個 waiver item 及其 event 關聯證據。
- `childItems`：保存每個 child 的獨立 verdict、執行完整性及必要輸出資訊。
- Suite：保存 parent suite 的整體狀態與執行完整性。
- `report_contract`：集中定義正式報告類型、必要欄位、結構、型別與有效性規則。

不得只用 aggregate counts 或自由文字 `reason` 取代逐項資料。

## 2. B2／B4 — Fed waiver 規格

一筆 waiver 必須可追溯至同一個 Fed check event，至少能驗證：
1. 原始 failed check item。
2. 該 event 正在檢查的 Fed resource。
3. 該 event 使用的 Probe URL，且 URL 與 Fed resource 相符。
4. Probe HTTP result。
5. 該 event 原始輸出的指定 tail 長度與原文。
6. Marker 是否在該原始輸出的指定 tail 範圍內。
7. 非 Fed failures 是否完整保留。

Waiver eligibility 必須同時滿足：
- Probe HTTP status 是 404 或 410；
- 同一 event 原始輸出的指定 tail 包含 `press_all.xml` 或 `federalreserve.gov`；
- Probe URL 指向同一 Fed resource；
- event 關聯完整；
- 不得因此改寫或抹除非 Fed FAIL。

Probe 其他結果：
- 200／可用：原 Fed FAIL 保留 FAIL。
- 500、DNS failure、connection timeout、其他 exception 或無法確認：Fed check item 記 `SKIPPED_INCOMPLETE`，不得 waiver。
- 404／410 但 marker 缺漏、URL 不符或原始輸出不足：不得 waiver。

Tail：
- 每個 Runner 保留現有 tail 長度。
- SPEC 定稿前盤點各 Runner 的實際數值並列出。
- Marker 僅可從該 event 原始輸出的指定 tail 檢查。
- 不得跨 event 借用 Probe 結果或 marker。
- 不得用摘要或重排後文字代替原始輸出。

## 3. B3 — Child verdict 與執行完整性

Child timeout、crash、中斷或正式 verdict 前停止：
- Child execution state = `INCOMPLETE`。
- 保存停止原因、child exit code、raw output。
- 不得解析 stdout 內的摘要作為最終 verdict。

只有正常完成且有有效正式 Ledger verdict，才可視為 final verdict。

`childItems` 必須逐一保存 child 結果。Suite aggregate 不得覆蓋 child 原始 verdict。若一個 child FAIL、另一個 PASS、第三個 INCOMPLETE，三個結果都必須保留；parent suite 的整體狀態依共用彙整規則判定，且不得把 INCOMPLETE 當 PASS。

## 4. B5／B6 — report_contract

### 4.1 正式報告識別
- 正式報告必須明確登記 report type 或 report contract。
- 僅有 `briefDate` 不足以認定為正式報告。
- 測試輸出、temp JSON、fixtures、中間產物不自動套用 B5/B6。

### 4.2 共用 contract
中央 `report_contract` 應定義：
- 正式報告 type registry；
- 各 type 的 required fields；
- 欄位結構與型別；
- `briefDate` 格式與日期有效性；
- contract version／相容性（具體設計待盤點）。

Runner 引用共用 contract，不各自複製定義。

### 4.3 日期有效性
- 時區：`Asia/Taipei`。
- 只比較日曆日期。
- 使用 `briefDate`，不 fallback 到檔案 mtime。
- 今天至 14 個日曆日前（含第 14 天）有效。
- 大於 14 天：過期。
- 未來日期、缺漏、格式錯誤、無效日期：無效。
- 無效或過期均記 `SKIPPED_INCOMPLETE`，不記 FAIL。
- 例：基準日 2026-11-01，2026-10-18 有效，2026-10-17 過期。

### 4.4 舊報告暫代
- 有效舊報告替代預期 rerun：`SKIPPED`，不可 `PASS`。
- 必須通過正式 report type、required fields、structure、types、briefDate 全部 contract validation。
- 任一驗證失敗：`SKIPPED_INCOMPLETE`。
- 原本不預期執行：`PLANNED`，不可與舊報告暫代混淆。

## 5. B7 — Path coverage

- Fixture 預期執行而實際未執行：`FAIL`。
- 原本不預期執行：`PLANNED`。
- 資料不足／無法完成驗證：`SKIPPED_INCOMPLETE` 或 `INCOMPLETE`，依實際原因分類。
- Path-not-executed 的具體實作歸屬 C2；B7 定義驗收語意，不代替 C2 的實作規劃。
- `record()` 等紀錄介面須能保存所有共用狀態，不得只支援 PASS／FAIL。

## 6. 共用彙整與 Exit Code

共用狀態規則須由 Runner、Ledger、Parent、Exit Code 共用；各 Runner 可保留不同執行流程。

最低要求：
- `FAIL` 不得被 `WAIVED`、`SKIPPED` 或 `PLANNED` 蓋掉。
- `INCOMPLETE` 不等於 FAIL，但不能視為成功。
- `SKIPPED_INCOMPLETE` 不得視為 PASS。
- 同時存在 FAIL 與 SKIPPED_INCOMPLETE 時，兩者都保留，Exit Code 非 0。
- `WAIVED` 只影響符合條件的單一 check item；suite 結果仍需反映其他 child/check 狀態。

Exit Code：
| 狀態／情況 | Exit Code |
|---|---:|
| PASS | 0 |
| FAIL | 非 0 |
| PLANNED | 0 |
| SKIPPED（有效舊報告） | 0，但不是 PASS |
| SKIPPED_INCOMPLETE | 非 0 |
| INCOMPLETE | 非 0 |
| FAIL 與 SKIPPED_INCOMPLETE 並存 | 非 0，保留兩者 |
| WAIVED | 依其他項目及 suite completeness 決定 |

正式彙整優先序、混合狀態的完整 truth table，須在實作前補齊並經使用者審查，不得由實作者自行推定。

## 7. 相容性與遷移

實作前須盤點：
- 現有 Runner status 值與輸出格式；
- Ledger schema 及所有讀取端；
- `record()` 呼叫點；
- Parent aggregate 與 Exit Code consumer；
- report_contract 現況及所有 formal report producers；
- 各 Runner Fed Probe URL、tail 長度、raw output 可得性。

相容性要求：
- 不得讓舊格式被靜默誤判為 PASS 或 WAIVED。
- 不得丟失歷史 verdict、reason、raw output 或 child-level evidence。
- 若舊資料不足以套用新規則，應明確標示 incomplete／unknown，並提出遷移策略。
- 不得為了共用狀態而全面重寫 Runner。

## 8. 驗收測試矩陣（最低要求）

1. Fed Probe 404 + 同 event marker + matching URL → 該 Fed item 可 WAIVED。
2. Fed Probe 410 + 同 event marker + matching URL → 該 Fed item 可 WAIVED。
3. 404／410 但無 marker → 不可 WAIVED。
4. 404／410 但 URL 不屬於同一 Fed resource → 不可 WAIVED。
5. 500／DNS／timeout／exception → `SKIPPED_INCOMPLETE`，不得 WAIVED。
6. Probe 可用但原 Fed check FAIL → 保留 FAIL。
7. 非 Fed FAIL 與 Fed waiver 並存 → 非 Fed FAIL 保留。
8. 不同 event 的 marker／Probe 不得互相借用。
9. Child timeout 且 stdout 有 summary → 不得解析為 final verdict；保存 INCOMPLETE 與 raw output。
10. Child A FAIL、B PASS、C INCOMPLETE → 三筆 childItems 全保留。
11. briefDate 正好 14 日前 → 有效。
12. briefDate 15 日前 → `SKIPPED_INCOMPLETE`。
13. briefDate 未來／缺漏／格式錯誤 → `SKIPPED_INCOMPLETE`。
14. 未登記 report type 即使有 briefDate → 不可視為 formal report。
15. required field 缺漏／型別錯誤／結構錯誤 → contract validation fail，舊報告暫代記 `SKIPPED_INCOMPLETE`。
16. 有效舊報告暫代 → `SKIPPED`，Exit Code 0，但不可 PASS。
17. 原本不預期執行 → `PLANNED`，與 SKIPPED 有別。
18. Fixture 預期執行但 path 未執行 → FAIL。
19. FAIL 與 SKIPPED_INCOMPLETE 同時存在 → 兩者均保留，Exit Code 非 0。
20. 舊 Ledger／Runner 格式 → 不得靜默升格 PASS／WAIVED，並驗證相容策略。

## 9. SPEC 定稿前待補資料

1. 各 Runner 的 Fed tail 長度實際值。
2. 每個 Fed event 的 Probe URL 與 resource mapping。
3. 既有 Ledger schema、讀取端及 `record()` 呼叫點。
4. 目前 report_contract 的實際實作與 formal report type 清單。
5. B7 混合狀態的完整 aggregation truth table。
6. B2 `waivedItems`、B3 `childItems` 的具體 schema 欄位與版本策略。
7. C1–C12 與 B2–B7 的對應關係、實作歸屬及驗收條件。

## 10. 授權界線

此文件是審查草案。未取得使用者明確授權前，不得：
- 修改程式碼、Ledger、正式資料、Morning Brief、handoff、calendar 或 report；
- 執行整合或任何寫入性測試；
- stage、commit、push、deploy；
- reset、stash、clean、覆蓋或清理既有 dirty work。

建議下一步：先由 Cursor 只讀盤點第 9 節待補資料，回報證據與實際欄位，不修改任何檔案；再依盤點結果修訂 SPEC，交由使用者審查。
