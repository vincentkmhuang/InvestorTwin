# P0 第二批 Implementation SPEC｜B2–B7 修訂版（DRAFT v2）

- 文件狀態：DRAFT v2 — 待人工審查
- 修訂日期：2026-11-01
- 依據：
  1. `P0-第二批人工決策紀錄-FINAL-B2-B7-完整整合版.md`
  2. Cursor：`P0 第二批 B2–B7 唯讀盤點`（2026-11-01，使用者提供截圖）
- 本文件用途：整合已確認人工決策與本次唯讀盤點的程式現況，形成下一輪工程審查基準。
- 本文件不是程式修改、測試、整合或 Git 操作授權。

---

## 0. 本次修訂摘要

本版將原 SPEC 草案更新為「決策規則 + 現況證據 + 尚待確認事項」三層：

1. 已確認的人工決策仍然有效，不因現有程式與決策衝突而自動改變。
2. Cursor 盤點指出的現況，作為工程證據與差距描述；尚未實測或只能推論者標示 UNKNOWN／推論。
3. 不自行替使用者決定新的 enum 字串、schema 欄位、truth table 細節、P2-065 是否應存在、或 repo 外 harness 的修改範圍。

### 0.1 Cursor 盤點統計

| 分類 | 數量 |
|---|---:|
| READY | 5 |
| GAP | 17 |
| CONFLICT | 14 |
| UNKNOWN | 3 |
| OUT OF SCOPE | 3 |
| 合計 | 42 |

此統計為 Cursor 報告的分類數量，不代表 42 項都需要修改。READY 是現有符合項；OUT OF SCOPE 不屬本批範圍；UNKNOWN 需補證據。

---

## 1. 範圍、角色與基本原則

### 1.1 涵蓋範圍

- B2：Fed waiver 逐項保存與 Parent suite 狀態。
- B3：Child verdict 與執行完整性分離。
- B4：Fed Probe、HTTP 狀態、marker、原始輸出及 event 關聯。
- B5：正式報告識別與日期有效性。
- B6：有效舊報告暫代 rerun。
- B7：path coverage、狀態紀錄與 Exit Code。
- 共用狀態定義、Ledger 資料模型、Parent 彙整及相容性。

### 1.2 角色分工（已確認方向）

- Runner：保留各自執行方式，產生逐項結果。
- Ledger：保存結構化逐項結果與必要證據。
- Parent：依共用規則彙整 suite 狀態與執行完整性。
- Exit Code：依共用狀態與彙整規則產生。
- 共用 helper／狀態模組：提供共同狀態定義、轉換及彙整規則。

不為了狀態統一而全面重寫 Runner。實際要修改的檔案數量，須在 SPEC 定稿與使用者授權後依相依性決定。

### 1.3 證據分類

所有工程描述應區分：
- FACT：Cursor 在指定檔案／行號直接觀察到的程式行為。
- INFERENCE：由程式結構推導但尚未實際執行驗證。
- UNKNOWN：目前證據不足。
- DECISION：使用者已確認的規則。

不得把 INFERENCE 或 UNKNOWN 寫成已驗證 FACT。

---

## 2. 共用狀態模型與彙整

### 2.1 狀態語意（決策已確認；正式 enum 尚待工程審查）

| 語意 | 狀態名稱（暫定） | 定義 |
|---|---|---|
| 成功 | `PASS` | 正常執行且通過 |
| 明確失敗 | `FAIL` | 有明確失敗證據 |
| 原本不預期執行 | `PLANNED` | 計畫上不要求本次執行 |
| 有效舊報告暫代 | `SKIPPED` | 原本預期執行，但以符合完整 contract 的有效舊報告暫代 |
| 資料／驗證不足 | `SKIPPED_INCOMPLETE` | 無法完成必要驗證，不得視為 PASS |
| 執行未完成 | `INCOMPLETE` | timeout、crash、中斷或未產生正式 verdict |
| 合格 waiver | `WAIVED` | 僅適用於符合條件的特定 check item |

注意：
- Cursor 盤點顯示現有 Ledger 支援 `PASS / FAIL / WAIVED / SKIPPED`，其中 `SKIPPED` 以額外欄位區分 planned 與 incomplete；沒有獨立 `INCOMPLETE` 或「暫代」狀態。
- Cursor 盤點也指出各 Runner 有自行定義的 `record()`，未見共用 enum。
- 上表是目標語意，不宣稱現有程式已使用這些 enum 字串。
- 正式 enum 字串、舊狀態轉換及序列化相容方式仍待人工審查，不得由實作者自行決定。

### 2.2 分層保存要求（決策已確認）

Ledger／輸出資料須能分別保存：
1. check item 的逐項狀態；
2. `waivedItems`：每筆 Fed waiver 的證據；
3. `childItems`：每個 child 的 verdict 與執行完整性；
4. suite-level status；
5. suite execution completeness；
6. Exit Code 與其依據。

不得只靠 aggregate counts 或自由文字 `reason` 取代逐項資料。

### 2.3 truth table（已確認原則，完整表格待審）

已確認：
- FAIL 不得被 WAIVED、SKIPPED 或 PLANNED 蓋掉。
- INCOMPLETE 不等於 FAIL，但不可視為成功。
- SKIPPED_INCOMPLETE 不可視為 PASS。
- FAIL 與 SKIPPED_INCOMPLETE 同時存在時，兩者都保留，Exit Code 非 0。
- WAIVED 只影響符合條件的單一 check item。
- suite verdict 與 suite execution completeness 分開保存。

**待人工確認：** 完整混合狀態的 parent suite truth table，包含多個 child 同時有 PASS／FAIL／INCOMPLETE／PLANNED／SKIPPED／WAIVED 時的所有組合與優先序。不得僅以單一計數條件推定。

---

## 3. B2／B4 — Fed waiver 與 waivedItems

### 3.1 已確認決策

1. Waiver 只作用於符合條件的 Fed check item。
2. 非 Fed FAIL 必須保留。
3. 若 child suite 已有明確 FAIL，Parent 不得將整個 child suite 改為 WAIVED。
4. Fed 外部資料來源 outage 不足以 waiver 整個 suite。
5. 新增獨立結構化 `waivedItems`，不只寫在自由文字 `reason`。
6. 每筆 waiver 必須關聯到同一個 Fed check event。

### 3.2 Cursor 盤點現況（FACT，依其截圖報告）

- `tests/regression_verdict.py` 中存在 `live_fed_waiver`、`probe_fed_feed` 等 helper；盤點指出目前 waiver 條件與新規則不完全一致。
- 盤點指出現有 waiver 判定可能將 suite 層級改為 WAIVED。
- 盤點指出 P2-055 `extra` 路徑另有 waiver 判斷，可能不經共用 `live_fed_waiver`。
- 盤點指出現有 item 欄位主要為 `name`、`status`、`reason` 等，沒有逐項 `waivedItems`。
- 盤點指出某些相同名稱檢查可能將其他測試輸出的 Fed marker 當作自己的 marker；此為需按 event 重新核對的衝突風險。

### 3.3 規格要求

每筆 `waivedItems` 至少需能追溯：
- check event ID／穩定識別；
- 原始 failed check item；
- Fed resource 識別；
- Probe URL；
- Probe HTTP status；
- 原始輸出來源與指定 tail 長度；
- marker 命中結果及原始文字證據；
- waiver 判定結果與原因。

上述為必要資訊清單，不是已定案的最終 JSON 欄位名稱。

### 3.4 `extra` 路徑

P2-055 `extra` 的獨立 waiver 路徑必須納入 B2／B4 規格範圍。它不得繞過共同 waiver 條件，也不得在未符合 B4 條件時回傳 WAIVED。

**待人工確認：** `extra` 應直接改用共用 helper，或保留呼叫介面但由共用規則驗證。此為實作介面選擇，尚未定案。

---

## 4. B4 — Fed Probe 判定與同一 event 證據鏈

### 4.1 已確認 waiver 條件

以下條件必須同時成立：
1. Probe HTTP status 為 404 或 410。
2. 同一 Fed check event 的原始輸出指定 tail 中，包含 `press_all.xml` 或 `federalreserve.gov` marker。
3. Probe URL 確實屬於該 event 正在檢查的 Fed resource。
4. failed check item、Probe、URL、marker、原始輸出可證明屬於同一 event。
5. 不得因此抹除非 Fed FAIL。

### 4.2 Probe 其他結果

| Probe 結果 | Fed item 處理 |
|---|---|
| HTTP 404 + 同 event marker + matching URL | 可符合 waiver 條件 |
| HTTP 410 + 同 event marker + matching URL | 可符合 waiver 條件 |
| HTTP 404／410，但 marker 缺漏 | 不得 waiver |
| HTTP 404／410，但 URL 不符 | 不得 waiver |
| HTTP 200／資源可用 | 原始 Fed FAIL 保留 FAIL |
| HTTP 500、DNS failure、timeout、其他 exception、無法確認 | `SKIPPED_INCOMPLETE`，不得 waiver |
| 原始輸出不足或無法關聯 event | 不得 waiver；依可用證據記錄 incomplete／unknown |

HTTPError 404／410 必須與其他 HTTPError、一般 exception 明確區分。

### 4.3 Cursor 盤點現況（FACT／風險）

- 盤點指出現有 `probe_fed_feed` 只在成功回應時取得狀態；404／410 未形成明確結構化區分。
- 盤點指出其他例外可能被一律視為「不可用」，造成 500、DNS failure、timeout 誤判。
- 盤點指出 marker 檢查目前可能在完整輸出中執行，不受指定 tail 限制。
- 盤點指出同一 Runner 多個測試可能共用一次 Probe 結果。
- 盤點指出 stdout + stderr 及 Ledger 轉換後輸出，未必能還原同一 event 的原始輸出。

### 4.4 Tail 長度

保留各 Runner 現有 tail 長度，不統一。Cursor 盤點列出的值如下：

| Runner | 盤點列出的 tail／補充 |
|---|---|
| `tests/p2-050-key-events-calendar.py` | 800 |
| `tests/p2-053-taiwan-discovery-elevation.py` | 800 |
| `tests/p2-055-taiwan-query-quality.py` | 600；盤點指出 extra 自行判斷 |
| `tests/p2-058-evidence-promotion.py` | 700 |
| `tests/p2-061-novel-discovery-linking.py` | 600；另有 P2-060 500 不截尾的說明 |
| `tests/p2-064-market-region-classification.py` | 400；timeout 180 |
| `tests/p2-066-first-enable-readiness.py` | 350；timeout 120／200／200 |

以上為 Cursor 截圖所列盤點值，定稿前仍須以原始程式碼再核對，尤其 P2-061 的 500／600 差異與 P2-055 extra 路徑。不得擅自將其視為統一規格。

### 4.5 資源對應

Cursor 盤點指出 P2-026 的 live Fed 檢查與 `DEFAULT_FEED_URL` 有既有關聯；此 URL 可作為該資源 mapping 的候選依據。P2-027／P2-029 的同名檢查仍有事件識別疑慮。

**待確認：**
- 各 Runner 每個 Fed event 的實際 Probe URL／resource mapping。
- event ID 如何產生與傳遞。
- timeout 時原始輸出能保存多少、保存在哪一層。
- 200 回應但缺少預期 item 時的分類；Cursor 報告指出目前程式對這種情況尚有待確認。

---

## 5. B3 — Child verdict 與 execution completeness

### 5.1 已確認決策

1. Child timeout、crash、中斷或正式 verdict 前停止：記錄 `INCOMPLETE`。
2. 保存停止原因、child exit code、raw output。
3. 不得將 stdout 內嵌 verdict summary 當成最終 verdict。
4. 只有正常完成且有有效正式 Ledger verdict，才可視為 final verdict。
5. 明確 FAIL 不得因 suite incomplete 而消失。
6. 新增 `childItems`，逐一保存每個 child verdict；suite status 與 child status 分開。

### 5.2 Cursor 盤點現況

- `child_verdict` 目前會從 stdout 取最後一行 verdict，未能確認該行是否為 child 正式 verdict。
- `run_child` timeout 時可能記錄 `SKIPPED incomplete`，但盤點指出原始輸出與 exit code 保存不足。
- 非 Ledger 子測試的結果判定方式仍需明確規格。
- 現有資料主要保存 child 數量及 planned 清單，未保存每個 child 的逐項結果。
- 部分失敗資訊只放在 `reason` 或受長度限制的文字中。

### 5.3 規格要求

每個 `childItems` 至少能表達：
- child 識別方式；
- 正式 verdict（若存在）；
- execution completeness；
- child exit code（若已取得）；
- 停止原因；
- raw output 的保存位置／保存上限；
- 是否屬於原本預期執行的子測試；
- 若未完成，未完成原因及是否已有可確認的 FAIL evidence。

此為必要資訊清單，不是已定案 JSON 欄位名稱。

### 5.4 狀態示意

Child A = FAIL、Child B = PASS、Child C = INCOMPLETE 時：
- 三筆 child 結果均保留；
- Parent suite completeness = INCOMPLETE；
- Parent suite status 不得宣稱全部通過；
- Child A 的 FAIL 不得被 C 的 INCOMPLETE 覆蓋。

### 5.5 待確認

- 「正式 verdict」的唯一辨識來源：正式 Ledger record、Runner 輸出檔，或其他正式介面。
- 非 Ledger child test 的結果如何納入相同模型。
- raw output 保存上限、截斷方式與儲存位置。
- crash 是否能取得 exit code；無法取得時如何表示 UNKNOWN。

---

## 6. B5／B6 — 正式報告 registry、report_contract 與日期

### 6.1 已確認決策

1. B5/B6 只適用明確登記的正式報告。
2. 僅有 `briefDate` 不足以認定為正式報告。
3. 使用中央共用 `report_contract`，集中定義 report type、required fields、結構、型別及日期規則。
4. 使用 `briefDate`，不以 mtime fallback。
5. 時區 `Asia/Taipei`，只比較日曆日期。
6. 今天至 14 個日曆日前（含第 14 天）有效；更早、未來、缺漏、格式錯誤或無效日期均為 `SKIPPED_INCOMPLETE`。
7. 有效舊報告暫代預期 rerun：`SKIPPED`，不是 PASS。
8. 原本不預期執行：`PLANNED`，不可與舊報告暫代混淆。

### 6.2 Cursor 盤點現況

- 現有 `RegressionLedger.report_contract` 主要是逐次檢查檔案存在、JSON／頂層物件、`ok`、`fails` 等，沒有正式 report type registry。
- Cursor 在 `scripts/` 搜尋 `reportType`、`report_type`、`REPORT_TYPES`、`report_contract`，未找到正式報告類型登記。
- 盤點列出目前被讀取的報告輸出包含 P2-056、P2-059、P2-062；P2-065 的產出程式尚未找到。
- 盤點指出目前 report contract 沒有中央 required fields／型別規格。
- 盤點指出日期工具 `scripts/morning-brief-handoff-freshness.py` 使用 UTC 的 `parse_day`／`utc_today`；部分測試輸出亦使用 UTC 日期。
- 盤點指出部分輸出有 `briefDate` 缺漏或使用其他日期欄位；不能直接假設所有現有產物都可當正式報告。

### 6.3 正式報告 registry

SPEC 定稿前，必須由人工確認正式報告清單。對每一種正式報告，至少定義：
- report type identifier；
- 正式產出來源／producer；
- required fields；
- 欄位型別與結構；
- `briefDate` 格式；
- 日期有效性規則；
- contract version（若需要）。

未登記的 JSON、temp JSON、fixture、測試輸出或中間產物，不得因為格式合法或含有 `briefDate` 就當成正式報告。

### 6.4 P2-065

Cursor 尚未找到 P2-065 的產出程式，且搜尋可能受到 repo 內路徑或工具搜尋範圍限制。

因此目前狀態為 `UNKNOWN`，不得推定：
- P2-065 不存在；
- P2-065 已完成；
- P2-065 一定需要納入正式報告 registry。

須由人工確認其預期角色與來源，或安排一次明確範圍的唯讀搜尋。

### 6.5 日期來源與「今天」

Cursor 盤點顯示目前部分工具以 UTC 為基準，與已確認的 Asia/Taipei 決策不一致。

SPEC 要求：
- 日期有效性比較以 Asia/Taipei 當地日曆日為準。
- `briefDate` 必須使用明確格式；格式字串需在 registry 定義。
- 測試中「今天」的指定方式必須可重現，不得依執行機器 UTC 日期造成跨日不一致。
- 報告產出端如何生成 `briefDate` 屬實作範圍，需在 registry 確認後另行安排，不在本文件自行假定修改方式。

---

## 7. B7 — Path coverage、record() 與 Exit Code

### 7.1 已確認決策

- Fixture 預期執行但實際未執行：FAIL。
- 原本不預期執行：PLANNED。
- 有效舊報告暫代：SKIPPED。
- 資料不足／無法驗證：SKIPPED_INCOMPLETE。
- 執行未完成：INCOMPLETE。
- Path-not-executed 實作歸屬 C2，與 B7 分開追蹤。
- 共用狀態定義與轉換規則供 Runner、Ledger、Parent、Exit Code 共用。
- 保留 Runner 執行方式與既有相容性，不全面重寫。

### 7.2 Cursor 盤點現況

- 7 支 Ledger Runner 各自定義 `record()`，簽名主要為 `record(name, ok, detail)`，多以 PASS／FAIL 字串處理。
- 共用 helper 的 `record()`／Ledger 狀態支援 `PASS / FAIL / WAIVED / SKIPPED`；planned 與 incomplete 以額外欄位區分，沒有獨立 `INCOMPLETE`。
- suite 狀態目前主要由計數與 `ok = fails == 0 and incomplete == 0` 等條件決定，缺少完整 truth table。
- Exit Code 已有部分 FAIL／INCOMPLETE 區分，但新增狀態尚未有完整規則。
- repo 外 harness／腳本可能讀取 `REGRESSION_VERDICT` 行或 Ledger JSON；Cursor 無法確認所有 repo 外 consumer 的實際相容性。

### 7.3 Exit Code 規則（已確認）

| 狀態／情況 | Exit Code |
|---|---:|
| PASS | 0 |
| FAIL | 非 0 |
| PLANNED | 0 |
| SKIPPED（有效舊報告暫代） | 0，但不是 PASS |
| SKIPPED_INCOMPLETE | 非 0 |
| INCOMPLETE | 非 0 |
| FAIL 與 SKIPPED_INCOMPLETE 同時存在 | 非 0，且兩者都保留 |
| WAIVED | 依其他項目及 suite completeness 判定，不得掩蓋 FAIL／INCOMPLETE |

### 7.4 `record()` 最小相容方向

Cursor 建議以最小擴充方式處理 7 支 Runner 的 `record()`，避免全面重寫。此方向符合保留 Runner 流程的決策，但具體 API 尚待人工審查。

可能的相容原則：
- 保留既有 `record(name, ok, detail)` 呼叫形式；
- 以可選參數或明確的新增介面承載新狀態；
- 舊呼叫未提供新欄位時，不得自行推定為 WAIVED、PLANNED 或 SKIPPED；
- 先定義共用狀態與 Ledger schema，再決定 API。

這是候選相容方向，不是已核准 API。

---

## 8. 重要相容性與既有格式風險

### 8.1 `REGRESSION_VERDICT` 行格式

Cursor 指出現有 harness 可能依賴 `REGRESSION_VERDICT`／verdict line 的既有格式，且行尾 regex 對格式有假設。

要求：
- 未經完整 consumer 盤點，不得改變既有 verdict line 格式。
- 新增結構化資料優先另以 JSON／Ledger 欄位輸出。
- 若確需擴充 verdict line，必須先列出所有讀取端與回歸驗收方式。

### 8.2 Ledger JSON

- `waivedItems`、`childItems` 優先採附加欄位方式。
- 不得刪除或重新命名既有欄位。
- 必須盤點所有讀取端對未知欄位的容忍度。
- 新欄位不得使舊 consumer 誤判 PASS／FAIL／WAIVED。

### 8.3 repo 外 harness

Cursor 報告列出 repo 外可能讀取 verdict／Ledger 的工具，但未完成相容性驗證。

目前標記 `UNKNOWN`。定稿前需列出：
- consumer 名稱與版本；
- 讀取格式；
- 對未知欄位的處理方式；
- 是否依賴固定 verdict line；
- 回歸驗收方法。

未經使用者明確授權，不修改 repo 外檔案。

---

## 9. 本次盤點發現的重點差距清單

以下是本版必須處理的主要 GAP／CONFLICT，不代表每項都已決定修改方式：

| ID | 範圍 | 盤點發現 | SPEC 要求 |
|---|---|---|---|
| A-2 | B2/B4 | P2-055 `extra` 有獨立 waiver 路徑 | 不得繞過共同 Fed waiver 條件 |
| A-3/A-5 | B2/B4 | waiver 條件與 suite 層級處理有衝突 | 只 waiver 單一合格 Fed item |
| A-4 | B2 | 無逐項 `waivedItems` | 新增結構化逐項紀錄 |
| B-1/B-2 | B3 | stdout 最後一行可能被當正式 verdict；timeout 資料保存不足 | 正式 verdict 判定、INCOMPLETE、保留 exit code/raw output |
| B-5/B-6 | B3 | 沒有完整 child-level 結果 | 新增 `childItems` |
| C-3/C-4 | B4 | Probe 例外分類與結構化狀態不足 | 404／410／UNKNOWN 明確區分 |
| C-5/C-6/C-7 | B4 | marker 範圍、原始輸出與 event 關聯不足 | 同 event、指定 tail、原始輸出證據鏈 |
| C-9 | B4 | 重試判斷可能使用共用 404 特徵 | 重試條件須明確定義，不得借用不相干 event 證據 |
| D-1/D-2/D-3 | B5/B6 | 無正式報告 registry；任意 JSON 可能被視為有效報告 | 中央 registry 與 contract |
| D-4/D-5 | B5 | required fields 與日期規則不足；UTC 與 Asia/Taipei 不一致 | 正式欄位、briefDate、Asia/Taipei |
| D-7/D-8 | B6 | 不存在／無效檔案的判定與 planned 混淆 | SKIPPED_INCOMPLETE、PLANNED、SKIPPED 分開 |
| D-10 | B6 | P2-065 producer 未找到 | UNKNOWN，待人工確認 |
| E-1/E-2 | B7 | Runner record API 與 Ledger 狀態不一致 | 共用狀態語意與相容擴充 |
| E-4 | B7 | suite aggregation 缺完整 truth table，extra 可能回傳 WAIVED | 完整彙整規則 |
| F-1/F-3 | 共用架構 | Runner／Ledger／Parent／Exit Code 各自判斷，無共用 enum | 共用狀態與轉換規則 |
| F-2/F-4 | 相容性 | repo 外 harness 讀取格式未完整盤點 | 先盤點 consumer，再做相容性驗收 |

---

## 10. UNKNOWN 與待人工確認事項

下列事項不得由實作者自行推定：

1. **正式 verdict 的唯一來源**：正式 Ledger record 是否為唯一權威來源？非 Ledger child 如何處理？
2. **正式報告 registry 清單**：P2-056、P2-059、P2-062 是否都屬正式報告？P2-065 是否應存在及由何處產出？
3. **B2 `extra` API**：改用共用 helper，或保留入口但共用判定？
4. **B3 raw output**：保存位置、上限、截斷方式。
5. **B4 event ID**：如何定義與傳遞同一 event 識別。
6. **B4 HTTP 200 但缺 item**：如何分類。
7. **B4 tail 現值**：需再以原始程式碼確認，尤其 P2-061 500／600 與 P2-055 extra。
8. **B7 完整 truth table**：所有混合狀態下的 parent suite status 與 completeness。
9. **enum 與 schema**：正式字串、欄位名稱、版本及舊資料轉換。
10. **repo 外 harness**：所有 consumer、固定格式依賴及相容性。
11. **P2-065**：Cursor 未找到 producer，不能據此認定不存在。
12. **C1/C2 路徑覆蓋**：本次標記 OUT OF SCOPE，依原規劃另行處理。

---

## 11. 建議實作相依順序（非授權）

1. 人工決策與 SPEC 補完：狀態語意、truth table、formal report registry、event 關聯。
2. 共用狀態定義與 Ledger schema：先定 enum、欄位、相容策略。
3. B4 Probe 分類：HTTPError 404／410 與 UNKNOWN 分開，保存 event evidence。
4. B3 child execution：正式 verdict 辨識、INCOMPLETE、childItems。
5. B2 waiver：逐項 waivedItems，並納入 P2-055 extra 路徑。
6. B5/B6 report_contract：正式 registry、required fields、briefDate、舊報告暫代。
7. B7 record()／Parent／Exit Code：按共用狀態及 truth table 擴充。
8. repo 外 harness 相容性驗收：列為最後驗收，不在未授權下修改。
9. C1/C2 path coverage：依其原有範圍與優先序另行處理。

此順序是相依性建議，並非已批准的工程計畫。

---

## 12. 驗收條件（最低要求）

### B2/B4
- Fed 404 + 同 event marker + matching URL 才可 waiver。
- Fed 410 + 同 event marker + matching URL 才可 waiver。
- 404／410 缺 marker 或 URL 不符，不得 waiver。
- 500／DNS／timeout／exception 為 UNKNOWN／SKIPPED_INCOMPLETE，不得 waiver。
- Probe 可用但原始 check FAIL，仍保留 FAIL。
- 非 Fed FAIL 與 Fed waiver 並存時，非 Fed FAIL 保留。
- 不同 event 不得互相借用 Probe、marker 或原始輸出。
- P2-055 `extra` 必須遵循同一規則。

### B3
- timeout／crash／中斷時，stdout summary 不得成為正式 verdict。
- 保存 child exit code（若可取得）、停止原因與 raw output。
- childItems 逐項保存 child 結果。
- child FAIL 不得被 suite INCOMPLETE 覆蓋。
- suite completeness 與 suite verdict 分開。

### B5/B6
- 未登記 report type 即使有 briefDate，也不得視為正式報告。
- required fields、結構、型別任一不符，contract validation 不通過。
- briefDate 以 Asia/Taipei 日曆日計算；第 14 天有效，第 15 天過期。
- 未來／缺漏／格式錯誤日期均為 SKIPPED_INCOMPLETE。
- 有效舊報告暫代為 SKIPPED，不是 PASS。
- PLANNED 與 SKIPPED 不得混淆。

### B7／共用架構
- 各狀態以結構化資料保存。
- FAIL + SKIPPED_INCOMPLETE 並存時，兩者保留且 Exit Code 非 0。
- INCOMPLETE 不得視為 PASS。
- PLANNED 與有效舊報告 SKIPPED 的 Exit Code 可為 0，但報告必須保留各自狀態。
- 舊 verdict line 格式不得在未盤點 consumer 前變更。
- 舊 Ledger consumer 不得因新增欄位而誤判結果。

---

## 13. 授權邊界

本 SPEC v2 仍為 DRAFT。未取得使用者明確授權前，不得：
- 修改程式碼、Ledger、正式資料、Morning Brief、handoff、calendar 或 report；
- 執行整合或任何寫入性測試；
- stage、commit、push、deploy；
- reset、stash、clean、覆蓋或清理既有 dirty work；
- 修改 repo 外 harness 或其他外部檔案。

**下一個合理步驟：** 使用者審查本版中的 UNKNOWN／待人工確認事項與完整 truth table；確認後再定稿 SPEC。SPEC 定稿後，才另外討論實作授權與批次範圍。
