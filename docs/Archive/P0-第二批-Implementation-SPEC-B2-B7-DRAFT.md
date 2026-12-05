# Investor Twin｜P0 第二批 Implementation SPEC（B2--B7）

**狀態：** Draft for read-only review\
**依據：** `P0-第二批人工決策紀錄-FINAL-B2-B7-補充整合版.md`\
**日期：** 2026-11-01\
**實作授權：** 未授權。本文件不構成修改程式的許可。

## 1. 目的與範圍

將 B2--B7 已確認的人工決策轉成可實作、可驗收的規格。此版只供唯讀對照目前
repository。實際檔案、函式、資料結構、行號與 Runner 影響，必須由 Cursor
查證，不得推測。

涵蓋 B2 FAIL／Fed waiver、B3 child suite 中斷、B4 Fed Probe、B5
正式報告日期、B6 舊報告暫代、B7 path not executed／SKIPPED／Exit Code。

## 2. 共通狀態語意

  ----------------------------------------------------------------------------------------
  狀態                    語意                                     限制
  ----------------------- ---------------------------------------- -----------------------
  PASS                    該項驗證成功                             不得由 SKIPPED 推導

  FAIL                    有明確失敗證據                           不得被 INCOMPLETE 或
                                                                   waiver 隱藏

  SKIPPED                 本次未執行且原因可分類                   不得視為 PASS

  SKIPPED incomplete      因資料／驗證條件不足，無法完成有效驗證   不得視為 PASS 或 waiver

  INCOMPLETE              執行流程未完整完成                       不得視為 PASS

  WAIVED                  僅在明確符合 Fed waiver 條件時使用       不等於
                                                                   PASS，不得抹除其他 FAIL
  ----------------------------------------------------------------------------------------

若現有資料模型無法同時保存 child verdict 與 suite
execution-completeness，先提出最小必要資料模型差異，不得自行改變介面。

## 3. B2｜FAIL 與 Fed waiver

### 規格

1.  Fed waiver 僅限 Fed 檢查項目。
2.  非 Fed 明確 FAIL 必須保留。
3.  不得因 Fed 項目符合 waiver 條件，把整個 child suite 的非 Fed FAIL
    改為 WAIVED。
4.  Fed 外部來源中斷本身不得豁免整個 suite。

### 驗收案例

-   B2-T1：Fed 符合 waiver 條件、無其他 FAIL → 只對 Fed 項目套用
    waiver；不得把 WAIVED 標成 PASS。
-   B2-T2：Fed 符合 waiver 條件且另有非 Fed FAIL → 非 Fed FAIL 保留。
-   B2-T3：只有 Fed 外部來源中斷、未滿足 B4 全部條件 → 不得 waiver。
-   B2-T4：child suite 已有明確 FAIL → parent 不得將整個 child suite
    改判 WAIVED。

## 4. B3｜Child suite 未完整完成

### 規格

1.  Timeout、crash、中斷，或未產生有效正式 ledger verdict 即停止，suite
    記錄 INCOMPLETE。
2.  stdout 內嵌 summary 不得當作正式最終 verdict。
3.  保留停止原因、child exit code、raw output。
4.  子測試與 suite 完整性分層：已完成子測試保留
    PASS／FAIL；未完成子測試記錄 INCOMPLETE；suite 整體記錄 INCOMPLETE。
5.  suite INCOMPLETE 不得覆蓋 child FAIL；child FAIL 也不得使 suite
    看似完整。

### 驗收案例

-   B3-T1：child A=FAIL、B=PASS、C 未完成且 suite timeout →
    A=FAIL、B=PASS、C=INCOMPLETE、suite=INCOMPLETE。
-   B3-T2：suite crash 且沒有有效正式 ledger verdict →
    suite=INCOMPLETE；stdout summary 不得升格為正式結果。
-   B3-T3：正常完成且正式 ledger verdict 有效 → 才可解析最終 suite
    verdict。

## 5. B4｜Fed waiver 與 Probe

### 規格

Waiver 資格必須同時滿足： 1. Probe 對應的 Fed 資源回應 HTTP 404 或 HTTP
410。 2. 同一 Fed 檢查情境的原始失敗輸出指定尾端 `text[-tail:]` 出現
`press_all.xml` 或 `federalreserve.gov`。 3. 非 Fed FAIL 必須獨立保留。

Probe 分類： - HTTP 404／410：確認不可用，可再檢查 marker。 - HTTP 500
等其他 HTTP 錯誤：UNKNOWN。 - DNS 失敗、連線逾時、其他
exception：UNKNOWN。 - 正常取得資料：可用，不符合 waiver 條件。 - Fed
UNKNOWN：Fed 檢查項目記錄 SKIPPED incomplete；不得 waiver。

### 驗收案例

-   B4-T1：HTTP 404 + 同一 Fed 情境尾端含 `press_all.xml` → Fed 項目具
    waiver 資格。
-   B4-T2：HTTP 410 + 同一 Fed 情境尾端含 `federalreserve.gov` → Fed
    項目具 waiver 資格。
-   B4-T3：HTTP 404／410，但尾端沒有 Fed marker → 不得 waiver。
-   B4-T4：HTTP 500 → Fed 項目 SKIPPED incomplete。
-   B4-T5：DNS failure／timeout → Fed 項目 SKIPPED incomplete。
-   B4-T6：Probe exception 不得被當成 Fed unavailable。
-   B4-T7：Fed 符合 waiver 條件但同時存在非 Fed FAIL → 非 Fed FAIL
    保留。

### 待唯讀查證，不得自行決定

1.  `tail` 長度由哪個常數／參數定義？若不存在，列為人工決策缺口。
2.  Probe 是否能識別 404／410 URL 確實對應 Fed 資源？
3.  `HTTPError` 捕捉流程是否區分 404／410 與其他 exception？
4.  marker 與 Probe 結果是否來自同一 Runner／同一 Fed 檢查事件？
5.  四個 Runner 是否共用同一 helper，實際呼叫路徑為何？

## 6. B5｜正式報告日期

### 適用範圍

只適用於由 report type 或 report contract
明確定義的正式報告。一般測試輸出、暫存
JSON、Fixture、中間產物不自動適用。

### 規格

1.  日期來源只使用報告內 `briefDate`。
2.  時區 `Asia/Taipei`，只比較日曆日期。
3.  今日至往前 14 個日曆日（含第 14 天）有效。
4.  超過 14 日、未來日期、格式錯誤、缺少日期 → `SKIPPED incomplete`。
5.  不得用檔案修改時間替代 `briefDate`。

### 驗收案例

-   B5-T1：今日日期 → 有效。
-   B5-T2：第 14 個日曆日前 → 有效。
-   B5-T3：第 15 個日曆日前 → SKIPPED incomplete。
-   B5-T4：未來日期 → SKIPPED incomplete。
-   B5-T5：格式錯誤或缺少 briefDate → SKIPPED incomplete。
-   B5-T6：非正式報告 fixture／中間 JSON → 不得套用 B5。

## 7. B6｜舊報告暫代

### 規格

1.  僅當本次原本預期執行，但以既有正式報告暫代時適用。
2.  舊報告須符合 B5，且結構及必要欄位有效。
3.  有效舊報告暫代 → SKIPPED，不得 PASS。
4.  缺少 briefDate、過期、未來日期或格式錯誤 → SKIPPED incomplete。
5.  原本 planned → 維持 planned，不得與舊報告暫代混淆。

### 驗收案例

-   B6-T1：原本應執行，使用有效舊報告 → SKIPPED。
-   B6-T2：舊報告缺少 briefDate／過期 → SKIPPED incomplete。
-   B6-T3：原本 planned → 維持 planned。
-   B6-T4：有效舊報告暫代不得產生 PASS。

### 待唯讀查證

-   正式報告類型及 contract 的明確識別方式。
-   報告結構與必要欄位由哪個 schema／validator 定義。
-   哪些 Runner／報告流程實際適用 B5／B6。

## 8. B7｜Path not executed、SKIPPED 與 Exit Code

### 規格

1.  Fixture 明確預期執行但實際未執行 → FAIL。
2.  Fixture 未預期執行或資料不足 → 依情況 SKIPPED／INCOMPLETE。
3.  planned、有效舊報告暫代、SKIPPED incomplete 必須可區分。
4.  Exit Code：PASS=0；FAIL=非 0；SKIPPED planned=0；SKIPPED
    有效舊報告暫代=0；SKIPPED incomplete=非 0；INCOMPLETE=非 0。
5.  FAIL 與 SKIPPED incomplete 同時存在，兩者都保留，Exit Code 非 0。
6.  B7 path-not-executed 實作歸屬 C2；本 SPEC 不代表 C2 已完成。

### 驗收案例

-   B7-T1：fixture 預期 path 執行但未執行 → FAIL、exit nonzero。
-   B7-T2：fixture 不預期 path 執行 → planned／SKIPPED planned、exit 0。
-   B7-T3：有效舊報告暫代 → SKIPPED、exit 0。
-   B7-T4：資料不足無法驗證 → SKIPPED incomplete、exit nonzero。
-   B7-T5：FAIL 與 SKIPPED incomplete 並存 → 保留兩者、exit nonzero。
-   B7-T6：SKIPPED 不得被彙總成 PASS。

## 9. Cursor 唯讀對照清單

請逐項回報實際檔案、函式、行號、目前行為、與 SPEC 差異： 1. B2 waiver
scope 與非 Fed FAIL 保留。 2. B3 child verdict 與 suite completeness
是否能分層保存。 3. B4 共用 helper、四個 Runner 呼叫路徑、tail
長度、Probe URL、HTTPError handling。 4. B5／B6 正式 report
type／contract、briefDate parser、必要欄位 validator、實際適用流程。 5.
B7 record schema 是否支援 SKIPPED、planned、incomplete 及 exit
code；並確認 C2 邊界。

每項標記： - READY：決策與現有架構足夠明確。 -
GAP：方向已定，但實作細節或程式資訊不足。 -
CONFLICT：現有程式／文件與決策衝突。 - OUT OF SCOPE：不屬於本批範圍。

## 10. 唯讀限制

-   不修改任何程式、測試或文件。
-   不新增、刪除、搬移檔案。
-   不執行測試或 Runner。
-   不 stage、commit、push、deploy。
-   不清理、reset、stash 或覆蓋既有工作。
-   不自行補作人工決策。
-   不把推測寫成已確認事實。

**本 SPEC 是審閱草案，不構成程式修改授權。**
