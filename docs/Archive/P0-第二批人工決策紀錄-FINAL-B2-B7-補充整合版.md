# Investor Twin｜P0 第二批人工決策紀錄 FINAL（B2--B7）

**版本：** 補充決策整合版\
**日期：** 2026-11-01\
**狀態：** 人工決策已確認；程式修改尚未授權。

## 一、治理原則

本文件是 B2--B7 最新人工決策依據。舊版文件保留於 `docs/archive`
供追溯；如有衝突，以本文件為準。本文件不代表程式已完成實作或測試。

未經明確授權，不得修改程式、測試或文件，不得新增／刪除／搬移檔案，不得
stage、commit、push、deploy，也不得清理、reset、stash
或覆蓋既有未提交工作。

## 二、B2｜明確 FAIL 與 Fed waiver

1.  Child suite 已有明確 `FAIL`，parent 不得將整個 child suite 改判為
    `WAIVED`。
2.  Fed waiver 僅適用於符合條件的 Fed 檢查項目。
3.  非 Fed 明確失敗必須維持 `FAIL`。
4.  Fed 外部資料來源中斷本身，不足以豁免整個 suite。

## 三、B3｜Child suite 未正常完成

1.  Timeout、crash、中斷，或未產生有效正式 ledger verdict 即停止，child
    suite 整體記錄 `INCOMPLETE`。
2.  不得將 stdout 內嵌 summary 當成正式最終 verdict。
3.  保留停止原因、child exit code、raw output。
4.  子測試與 suite 執行完整性分層記錄：
    -   已完成子測試保留 `PASS`／`FAIL`。
    -   尚未完成子測試記錄 `INCOMPLETE`。
    -   Child suite 整體記錄 `INCOMPLETE`。
5.  Suite-level `INCOMPLETE` 不得覆蓋已確認的 child `FAIL`；child `FAIL`
    也不得讓未完成的 suite 看似完整。

## 四、B4｜Fed waiver

### 4.1 Marker 與 Probe 必要條件

採用原決策乙＋丁：保留共用 helper；Fed marker 必須出現在指定尾端範圍
`text[-tail:]`，marker 為 `press_all.xml` 或 `federalreserve.gov`。

Fed waiver 資格必須同時滿足： 1. 對應 Fed 資源的 Probe 回應 HTTP 404 或
HTTP 410。 2. 同一 Fed 檢查情境的原始失敗輸出指定尾端範圍出現上述 Fed
marker。 3. 非 Fed FAIL 必須獨立保留，不得被 waiver 掩蓋。

### 4.2 Probe 分類

  Probe 結果                  分類         waiver
  --------------------------- ------------ ---------------------
  HTTP 404                    確認不可用   可進一步檢查 marker
  HTTP 410                    確認不可用   可進一步檢查 marker
  HTTP 500 等其他 HTTP 錯誤   UNKNOWN      不可
  DNS 失敗                    UNKNOWN      不可
  連線逾時                    UNKNOWN      不可
  其他 Probe exception        UNKNOWN      不可
  正常取得資料                可用         不可

Fed Probe 為 UNKNOWN 時，Fed 檢查項目記錄 `SKIPPED incomplete`；不得
waiver。其他非 Fed 明確失敗仍維持 `FAIL`。整體 suite
依其他子測試結果及執行完整性判定。`WAIVED` 不等於 `PASS`。

### 4.3 尚待查證，不得自行猜定

-   `tail` 長度及設定來源；若程式中未定義，列為人工決策缺口。
-   Probe 的 404／410 必須確認是對應 Fed 資源，不可把無關 URL 的
    404／410 與其他輸出中的 Fed marker 拼接。
-   必須區分 `HTTPError` 中的 404／410 與其他 exception。

## 五、B5｜正式報告日期有效性

B5 僅適用於明確定義為正式報告的報告，必須有明確 report type 或 report
contract。一般測試輸出、暫存 JSON、Fixture、中間產物不自動適用。

1.  日期依據為報告內 `briefDate`，不得用檔案修改時間替代。
2.  時區採 `Asia/Taipei`。
3.  只比較日曆日期，不比較時分秒。
4.  今天至往前 14 個日曆日（含第 14 天）有效。
5.  超過 14 日、未來日期、格式錯誤、缺少 `briefDate`，均為
    `SKIPPED incomplete`。

以 2026-11-01 為例：2026-10-18 有效；2026-10-17 過期。

## 六、B6｜舊報告暫代

1.  僅適用於原本預期應執行、但以既有正式報告暫代的情況。
2.  舊報告必須符合 B5，且報告結構與必要欄位有效。
3.  有效舊報告暫代記錄 `SKIPPED`，不得記錄 `PASS`。
4.  缺少 `briefDate`、過期、未來日期或格式錯誤，記錄
    `SKIPPED incomplete`。
5.  原本預期不執行的項目維持既有 `planned` 分類，不得與舊報告暫代混淆。
6.  B5／B6 不自動套用至一般測試輸出、暫存 JSON、Fixture 或中間產物。

## 七、B7｜Path not executed、SKIPPED 與 Exit Code

1.  Fixture 明確預期應執行但實際未執行：`FAIL`。
2.  Fixture 未預期該路徑執行，或資料不足以判定：依情況
    `SKIPPED`／`INCOMPLETE`。
3.  不得將未執行或跳過的項目默默視為 `PASS`。
4.  Path-not-executed 實作歸屬 C2，須獨立追蹤。

  結果                          Exit Code
  --------------------------- -----------
  PASS                                  0
  FAIL                               非 0
  SKIPPED（planned）                    0
  SKIPPED（有效舊報告暫代）             0
  SKIPPED incomplete                 非 0
  INCOMPLETE                         非 0

FAIL 與 SKIPPED incomplete 同時存在時，兩者都必須保留，Exit Code 為非
0。SKIPPED 不得冒充 PASS。

## 八、決策總表

  ---------------------------------------------------------------------------
  項目                                    狀態
  --------------------------------------- -----------------------------------
  B2：FAIL 與 Fed waiver 邊界             已確認

  B3：suite 與 child 結果分層             已確認

  B4：乙＋丁、404／410、marker、UNKNOWN   已確認；tail 長度等實作細節待查

  B5：正式報告、台灣時區、14 日           已確認

  B6：舊報告暫代與 planned 區分           已確認

  B7：path 分類、SKIPPED、Exit Code       已確認；path 實作歸 C2
  ---------------------------------------------------------------------------

**最終聲明：B2--B7 人工決策已確認；程式實作尚未授權。**
