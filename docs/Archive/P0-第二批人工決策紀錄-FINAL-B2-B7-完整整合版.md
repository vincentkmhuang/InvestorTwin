# P0 第二批人工決策紀錄｜B2–B7 最終整合版

- 決策狀態：B2–B7 人工決策已確認
- 日期：2026-11-01
- 用途：作為 P0 第二批 Implementation SPEC 的決策依據
- 重要限制：本文件記錄決策，不代表已授權修改程式碼、執行整合、測試、stage、commit、push 或 deploy。

## 一、共同架構原則

1. B2–B7 使用共用的結構化狀態定義與轉換／彙整規則。
2. Runner 負責依自身既有執行流程產生逐項結果；Ledger 保存結構化結果；Parent 彙整整體狀態；Exit Code 依統一規則產生。
3. 保留各 Runner 的執行方式與既有相容性，不為了狀態統一而全面重寫 Runner。
4. `reason` 用於補充說明，不得取代結構化狀態或逐項結果。
5. `PASS`、`FAIL`、`SKIPPED`、`INCOMPLETE`、`WAIVED` 等狀態不得互相混用；不得以彙整結果掩蓋明確失敗。
6. B2–B7 僅定義預期行為；實際欄位名稱、schema 版本、相容策略及遷移方式須在 Implementation SPEC 中確認，實作前不得自行推定。

## 二、B2｜Fed waiver 與逐項保留

### 已確認決策
1. 若 child suite 已有明確 `FAIL`，Parent 不得將整個 child suite 改成 `WAIVED`。
2. Fed waiver 只適用於符合條件的 Fed check item，不適用整個 suite。
3. 非 Fed failure 必須保留為 `FAIL`。
4. 單純遇到 Fed 外部資料來源 outage，不足以 waiver 整個 suite。
5. 新增獨立結構化 `waivedItems`，保存 Fed waiver 的逐項細節；不可只依賴自由文字 `reason`。
6. Suite 原本的整體 `status` 不得因個別 Fed item waiver 而被改寫，以致非 Fed `FAIL` 消失。

### SPEC 必須定義
- `waivedItems` 的欄位、型別、必要欄位與關聯識別。
- 每個 waiver item 如何關聯到同一個 Fed check event。
- 舊 Ledger／Runner 輸出如何相容；缺少必要資料時不得推定 waiver 合法。

## 三、B3｜Child execution completeness 與逐項結果

### 已確認決策
1. Child suite timeout、crash、被中斷，或在正式 verdict 前停止時，不得把 stdout 中嵌入的 verdict summary 當作最終結果。
2. 此時記錄 `INCOMPLETE`，保留停止原因、child exit code 與 raw output。
3. 只有正常完成且存在有效正式 Ledger verdict，才可解析為最終 verdict。
4. `INCOMPLETE` 不等於 `FAIL`，但也不得視為 PASS。
5. 已存在的明確 failure evidence 不得因 suite incomplete 而消失。
6. Child verdict 與 suite execution completeness 是兩個不同層次。
7. 新增獨立 `childItems` collection，保留每個 child 自己的 verdict；不可只留下 aggregate counts。
8. Suite status 與每個 child item status 分開保存。

### 彙整示意
- Child A：`FAIL`
- Child B：`PASS`
- Child C：`INCOMPLETE`
- Parent suite：`INCOMPLETE`

此示意說明不同層級可同時存在不同狀態，不是最終 schema 範例。

### SPEC 必須定義
- `childItems` 欄位、型別、識別方式及 raw output 保存方式。
- 如何區分 child verdict、child execution completeness 與 parent suite status。
- timeout、crash、中斷、無正式 verdict 等情境的判定規則。

## 四、B4｜Fed availability probe 與 waiver 條件

### 已確認決策
1. 採用共用 helper，不拆成各 Runner 各自實作。
2. 保留各 Runner 原有 tail 長度，不強制統一；每個 Runner 的長度必須明確。
3. Marker 只能從同一 Fed check event 的原始輸出指定 tail 範圍檢查，不可使用摘要、重排或改寫後的文字。
4. 每個 Fed event 必須記錄 Probe URL，並確認該 URL 屬於該 event 正在檢查的 Fed 資源。
5. Waiver 必須綁定同一個 Fed check event 的 failed check item、Probe resource、HTTP result，以及原始輸出中的對應 marker。不可跨測試借用 Probe 結果或 marker。
6. HTTP 404 或 410 可視為資源確認不可用的狀態，但仍須同時符合下列條件才可 waiver：
   - Probe 回應為 HTTP 404 或 410。
   - 同一 event 的原始輸出指定 tail 中，出現 `press_all.xml` 或 `federalreserve.gov` marker。
   - 非 Fed failures 仍保留為 `FAIL`。
7. HTTP 404／410 單獨存在不足以 waiver。
8. Probe UNKNOWN（例如 HTTP 500、DNS failure、connection timeout 或其他例外）代表無法確認，不代表資源不可用；Fed check item 記為 `SKIPPED incomplete`，不得 waiver。
9. Probe 可用時，原本 Fed `FAIL` 仍是 `FAIL`；Probe 可用不會抹除原始 failure。
10. Marker 不在指定 tail、原始輸出不足、URL 不屬於該 Fed resource，或 event 關聯不完整時，不得 waiver。
11. HTTP 404／410 與其他 HTTP error／例外必須明確區分；不得用廣泛 exception handling 將所有錯誤當成 unavailable。
12. 保留每個 Runner 目前既有 tail 長度；SPEC 應列明各 Runner 的現值，若證據不足則先標示待確認，不得自行選定數字。

## 五、B5｜正式報告日期與有效性

### 已確認決策
1. 使用正式報告的 `briefDate` 作為主要日期與有效性依據；不得 fallback 到檔案 mtime。
2. 缺少 `briefDate`：`SKIPPED incomplete`。
3. 有效期限為 14 個日曆日，含當日與第 14 天；年齡大於 14 天視為過期。
4. 過期：`SKIPPED incomplete`，不是 `FAIL`。
5. 日期時區固定 `Asia/Taipei`；只比較日曆日期，不比較時分秒。
6. 未來日期、格式錯誤或無效日期：`SKIPPED incomplete`。
7. 以 2026-11-01 為例：2026-10-18 有效；2026-10-17 過期。
8. B5/B6 只適用於明確定義的正式報告；不得自動套用到測試輸出、暫存 JSON、fixture 或中間產物。
9. 僅包含 `briefDate` 不代表它就是正式報告；正式報告必須由 report type 或 report contract 明確登記。
10. 採用中央共用 `report_contract`：集中定義正式報告類型、必要欄位、結構、型別及有效性規則；Runner 引用共用 contract，不各自定義一套。

## 六、B6｜有效舊報告暫代 rerun

### 已確認決策
1. 有效舊報告可暫時替代 rerun，但結果必須記為 `SKIPPED`，絕不可記為 `PASS`。
2. 必須符合 B5：正式報告已登記、`briefDate` 在 14 日有效期內，且通過完整 `report_contract` 驗證。
3. 正式報告類型未登記、必要欄位缺漏、結構或型別錯誤、日期缺漏／過期／未來／格式錯誤，均記為 `SKIPPED incomplete`。
4. `PLANNED` 表示該測試原本就不預期執行，保留既有 planned 分類。
5. 舊報告暫代表示測試原本預期執行，但本次以有效舊報告代替，記為 `SKIPPED`。
6. 完整 `report_contract` 驗證是必要條件；不得只檢查 `briefDate`。

## 七、B7｜Path coverage、狀態與 Exit Code

### 已確認決策
1. Fixture 預期執行但實際未執行的 path：`FAIL`。
2. 原本不預期執行：`PLANNED`。
3. 因資料不足或無法完成驗證：依原因記為 `SKIPPED incomplete` 或 `INCOMPLETE`；不得偽裝成 PASS。
4. Path-not-executed 的實作歸屬 C2，與 B7 決策分開追蹤。
5. `record()` 若目前只支援 PASS／FAIL，後續需擴充以支援已確認的結構化狀態。
6. `planned`、`SKIPPED`、`SKIPPED incomplete` 必須是可辨識的結構化狀態，不得只靠自由文字 `reason` 區分。
7. 共用狀態定義與轉換／彙整規則，供 Runner、Ledger、Parent 與 Exit Code 共用；保留各 Runner 執行方式及相容性，不全面重寫 Runner。

### Exit Code 規則
| 狀態／情況 | Exit Code |
|---|---:|
| PASS | 0 |
| FAIL | 非 0 |
| PLANNED | 0 |
| SKIPPED（有效舊報告暫代） | 0，但不得視為 PASS |
| SKIPPED incomplete | 非 0 |
| INCOMPLETE | 非 0 |
| FAIL 與 SKIPPED incomplete 同時存在 | 非 0，且兩者均須保留 |
| WAIVED | 依整體結果判定；不得掩蓋其他 FAIL／INCOMPLETE |

## 八、尚待 SPEC 明確化的項目

以下不是已授權實作的內容，須在 Implementation SPEC 中提出可驗證規格：
1. B2 `waivedItems` 的正式欄位 schema。
2. B3 `childItems` 的正式欄位 schema。
3. B7 狀態 enum、轉換規則、彙整優先序與向下相容策略。
4. `report_contract` 的正式報告登記方式、必要欄位、型別與驗證介面。
5. 各 Runner 目前實際使用的 tail 長度與原始輸出來源。
6. 既有 Ledger／Runner 輸出如何相容，不得遺失歷史 verdict。
7. C1–C12 與 B2–B7 的對應矩陣、實作歸屬及驗收條件。

## 九、授權邊界

本文件只確認人工決策。尚未授權：
- 修改任何程式碼或正式資料。
- 修改正式 Ledger、Morning Brief、handoff、calendar 或 report。
- 執行整合、測試、stage、commit、push 或 deploy。
- 清理、reset、stash 或覆蓋既有 dirty work。

下一步應先依本決策產出完整、可審查的 Implementation SPEC；待使用者審查及明確授權後，才可進入實作。
