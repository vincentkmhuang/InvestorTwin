# P0 第二批｜B2/B3 Implementation SPEC v4

## 人工決策整合版｜供第二輪唯讀工程審查

**版本：** v4\
**狀態：** 人工決策已確認；工程可行性與相容性待第二輪唯讀審查\
**適用範圍：** B2、B3；並納入 B4、B5、B6、B7 的相關資料表達要求\
**實作授權：** 尚未授權

> 本文件整合原資料模型 16 項決策及 Cursor 第一輪審查後 F-1～F-8
> 的補充決策。人工決策已確認，不代表現有 GAP／CONFLICT
> 已解決，也不代表已完成程式設計或授權修改程式。

------------------------------------------------------------------------

## 1. 核心原則

1.  Run 整體判定、Child 子程序執行結果、Check Event
    個別檢查結果分層記錄。
2.  Run 的 `overallStatus` 與 `executionCompleteness` 必須分開。
3.  歷史紀錄採 Append-only；重試或再次檢查不得覆寫先前紀錄。
4.  已確認的 Child `FAIL` 不得被 Suite `INCOMPLETE` 或後續 `PASS` 抹除。
5.  `WAIVED` 必須獨立且可追溯，不得將原始 `FAIL` 改寫成 `PASS`。
6.  `NOT_STARTED`、`PLANNED`、`SKIPPED`、`SKIPPED_INCOMPLETE`
    必須明確區分。
7.  所有狀態與判定須以結構化欄位表達，不得只依賴自由文字。
8.  每筆結果應可追溯至 Run、Child（若適用）、Check
    Event、程式版本、執行環境及證據。
9.  本 SPEC
    是人工決策的整理稿；欄位格式、Schema、相容性及實作方式仍須工程審查。

## 2. 資料層級與關係

### 2.1 Run

一次完整的 Runner 執行紀錄。Run 可包含： - 多筆 Child Items。 - Runner
自己直接執行的 Direct Check Events。 - 多筆 Waived Items。 - 若 Runner
會啟動其他 Runner，Run 之間須可追溯父子執行鏈。

### 2.2 Child

**一個子程序執行就是一筆 Child Item。**

Child 負責記錄該次子程序執行的整體狀態與執行資訊。一次 Child
執行可以產生多個 Check Events。

### 2.3 Check Event

**Check Event 是一個可以獨立判定狀態的最小檢查單位。**

-   一個 Child 可以包含多個 Check Events。
-   一次子程序執行可以產生多個 Check Events。
-   每個 Check Event 有自己的唯一
    `checkEventId`、`checkName`、`checkType`、`source`、`status`、`reason`、`evidence`。
-   同一檢查重試時，`checkName` 可以相同，但每次實際檢查必須產生不同
    `checkEventId`。
-   每次重試都是獨立事件，必須保留每次結果，包括第一次 `FAIL`。
-   Runner 自己直接執行的檢查也建立獨立 Check Event，直接歸屬於
    Run，不必虛構 Child。

### 2.4 Waiver

`waivedItems` 是 Run 層級的獨立集合。每筆 Waiver 必須能精確關聯到同一次
Run、同一個 Child（如屬於 Child）、同一個具體 Check Event。

### 2.5 關係示意

``` text
Root Run
 ├── Direct Check Events
 │    ├── Direct Event 1
 │    └── Direct Event 2
 │
 ├── Child A (一次子程序執行)
 │    ├── Check Event A1
 │    ├── Check Event A2
 │    └── Check Event A3
 │
 ├── Child B (一次子程序執行)
 │    └── Check Event B1
 │
 ├── waivedItems
 │    └── Waiver -> 對應特定 Check Event
 │
 └── Child Runner / Nested Run
      └── 以 parentRunId、rootRunId 追溯執行鏈
```

以上為概念關係圖；實際儲存形式、外鍵／識別欄位及巢狀結構仍待工程審查。

## 3. 識別欄位與事件關聯

### 3.1 識別欄位

-   `runId`：識別一次 Run。
-   `parentRunId`：識別直接上一層 Run。
-   `rootRunId`：識別整個執行鏈最上層 Run。
-   `childId`：識別該次 Run 中的一筆 Child Item。
-   `checkEventId`：識別一次實際檢查事件。

### 3.2 關聯要求

1.  `childItems` 與 `waivedItems` 均為 Run 層級獨立集合。
2.  透過 `runId`、`childId`、`checkEventId` 建立關聯。
3.  Child-level Check Event 應可關聯到其 Run 與 Child。
4.  Run-level Direct Check Event 應直接關聯
    Run，不得為了符合資料模型而虛構 Child。
5.  Waiver 必須引用同一事件的識別資訊；不得跨 Run、跨 Child 或跨 Check
    Event 借用證據。
6.  每次實際檢查事件必須有唯一 `checkEventId`；重試也必須產生新 ID。

### 3.3 尚未決定的識別實作細節

以下不屬於已定案事項： - ID 實際格式。 - ID 產生機制。 -
唯一性保證方式。 - 跨程序傳遞與持久化方式。

## 4. Check Event 欄位方向

每個 Check Event 至少需要能表達：

  欄位              人工決策所確認的責任
  ----------------- -------------------------------------------------------
  `runId`           所屬 Run
  `childId`         所屬 Child；Run-level Direct Check Event 不需要此欄位
  `checkEventId`    本次實際檢查事件的唯一識別
  `checkName`       具體檢查項目名稱
  `checkType`       檢查類別
  `source`          檢查來源或依據
  `status`          結構化檢查狀態
  `reason`          狀態原因
  `evidence`        支持狀態的證據或證據位置
  `startedAt`       檢查開始時間
  `completedAt`     檢查完成時間；未完成時允許為 null
  `rawOutput`       原始輸出本身或可追溯的保存位置
  `exitCode`        子程序結束代碼；尚未結束時允許為 null
  `runnerVersion`   當時 Runner 版本或程式識別資訊
  `childVersion`    當時 Child 測試程式版本或程式識別資訊（適用時）

### 4.1 checkName 與 checkType

-   `checkName` 描述具體檢查項目，例如 `FED_PRESS_RELEASE`。
-   `checkType` 描述檢查類別，例如
    `DATA_SOURCE`、`DATA_VALIDATION`、`EXECUTION`。
-   上述 `checkType` 值僅為已討論的示例；完整允許值集合尚未定案。

### 4.2 source

`source` 記錄檢查來源或依據，可以是： - 外部網址。 - 資料來源名稱。 -
程式內的檢查依據。

不要求每個 Check Event 都有外部網址。Fed waiver 所需的實際 Probe URL
必須另外保留，不得只用一般 `source` 代替。

### 4.3 原始輸出與證據

1.  原始輸出必須可追溯。
2.  不得只保存整理後摘要而遺失 waiver 或 INCOMPLETE 判定所需的原始證據。
3.  `evidence` 的具體結構與 `rawOutput` 的保存方式仍待工程審查。

## 5. Child Item 欄位方向

每筆 Child Item 至少需要能表達：

-   `runId`
-   `childId`
-   `sequence`
-   `status`
-   `reason`
-   `startedAt`
-   `completedAt`
-   `rawOutput` 或其可追溯位置
-   `exitCode`
-   `runnerVersion`
-   `childVersion`

規則： 1. 一筆 Child Item 對應一次子程序執行。 2. Child 可包含多個 Check
Events。 3. 每次重試／再次執行均保留獨立紀錄，不覆寫前次紀錄。 4.
`startedAt` 必須記錄。 5. 尚未完成時 `completedAt` 可為 null。 6.
子程序尚未結束時 `exitCode` 可為 null。 7. `sequence` 記錄該次 Run 中
Child 的預定執行順序。

`sequence` 的型別與排序細節尚待工程審查。

## 6. Run 層級欄位方向

每次 Run 至少需要能表達：

-   `runId`
-   `parentRunId`
-   `rootRunId`
-   `triggerType`
-   `startedAt`
-   `completedAt`
-   `overallStatus`
-   `executionCompleteness`
-   `exitCode`
-   `stopReason`
-   `stoppedAtChildId`
-   `environment`
-   `pythonVersion`
-   `workingDirectory`
-   `runnerVersion`

### 6.1 triggerType

-   `MANUAL`：人工手動執行。
-   `SCHEDULED`：排程執行。
-   `AUTOMATED`：由其他程式或 Runner 自動觸發。

### 6.2 stopReason

-   `NORMAL_COMPLETION`：正常完成。
-   `TIMEOUT`：逾時。
-   `CRASH`：程序崩潰。
-   `INTERRUPTED`：人工或外部中斷。
-   `UNKNOWN`：無法確認停止原因。

### 6.3 Run 時間與中斷資訊

1.  Run `startedAt` 必須記錄。
2.  Run 未正常完成或中斷時，`completedAt` 允許為 null。
3.  `stoppedAtChildId` 記錄中斷時最後正在執行或未能完成的
    Child；無法確認時允許為 null。
4.  `environment` 記錄作業系統及版本。
5.  `pythonVersion` 記錄 Python 版本。
6.  `workingDirectory` 記錄執行時工作目錄。
7.  `runnerVersion` 記錄當時 Runner 版本或程式識別資訊。

### 6.4 Run 執行鏈

-   `parentRunId` 記錄直接上一層 Run。
-   `rootRunId` 記錄整個執行鏈最上層 Run。
-   根 Run 的欄位空值／自我指向規則，以及非巢狀 Run
    的表示方式，尚待工程審查，不得自行假設。

## 7. Waived Items 與 B4 Fed waiver

`waivedItems` 為 Run 層級獨立集合。每筆 Waiver 必須透過
`runId`、`childId`（適用時）、`checkEventId` 精確連結到原始檢查事件。

### 7.1 Fed waiver 條件

必須同時符合：

1.  Probe HTTP status 為 `404` 或 `410`。
2.  同一事件原始輸出的指定 tail 範圍內包含 `press_all.xml` 或
    `federalreserve.gov`。
3.  Probe URL 確實屬於該 Fed 檢查資源。
4.  Probe UNKNOWN（例如 HTTP 500、DNS failure、timeout
    或其他例外）不構成 waiver。
5.  非 Fed failure 必須維持 FAIL，不得被 waiver 隱藏。
6.  Probe 顯示資源可用時，原始 Fed failure 仍維持 FAIL。
7.  每筆 waiver 必須保存同一事件的 Probe URL、HTTP
    status、原始輸出標記及可追溯證據。
8.  各 Runner 保留既有 tail 長度，不強制統一；必須明確記錄實際採用的
    tail 範圍／設定。
9.  Waiver 只適用於符合條件的 Fed 檢查項目，不得豁免整個 Child suite
    或其他檢查。
10. HTTP 404／410 例外必須與其他 HTTPError／例外區分處理。

### 7.2 Waiver 的結果保存

-   `WAIVED` 必須作為獨立、結構化紀錄保留。
-   原始 FAIL 不得被改寫成 PASS。
-   Waiver 不得只以自由文字 `reason` 表示。
-   Waiver 與原始 Check Event 的關聯不得跨事件借用。

## 8. 狀態與 B2／B3／B7 規則

### 8.1 狀態必須明確區分

至少須能表達：

-   `PASS`
-   `FAIL`
-   `INCOMPLETE`
-   `WAIVED`
-   `SKIPPED`
-   `SKIPPED_INCOMPLETE`
-   `PLANNED`
-   `NOT_STARTED`

不得將這些狀態互相替代。特別是： -
`NOT_STARTED`：原本預期執行，但尚未開始。 -
`PLANNED`：依原始計畫，本來就不預期執行。 - `SKIPPED`：符合 B6
的有效舊報告替代執行，不能當成 PASS。 -
`SKIPPED_INCOMPLETE`：舊報告缺漏、過期、未來日期或無效等不符合替代條件。 -
預期執行卻未執行，不得重新分類為 `PLANNED`。

### 8.2 B2：Waiver 不得覆蓋 Child FAIL

1.  Child suite 已有明確 FAIL 時，Parent 不得把整個 Child suite 改成
    WAIVED。
2.  Fed waiver 只適用於符合條件的 Fed check item。
3.  非 Fed failure 必須維持 FAIL。
4.  Fed 外部資料來源中斷本身不足以豁免整個 suite。
5.  Run／Child 的整體狀態必須保留其他檢查結果。

### 8.3 B3：未正常完成不得採用輸出中摘要作最終 verdict

1.  Child timeout、crash、interrupted 或未正式完成時，stdout 內嵌
    verdict summary 不得視為最終結果。
2.  記錄 `INCOMPLETE`、停止原因、Child exit code（可取得時）及原始輸出。
3.  只有正常完成且具有有效正式 ledger verdict，才可解析為最終結果。
4.  `INCOMPLETE` 不等於 FAIL，但不得視為 PASS。
5.  明確 failure evidence 不得被抹除。

### 8.4 B7：Run 判定與執行完整性分開

`overallStatus` 與 `executionCompleteness` 必須分開記錄。

  ----------------------------------------------------------------------------------------------------------------------------------------
  情況                                               overallStatus     executionCompleteness   exit code
  -------------------------------------------------- ----------------- ----------------------- -------------------------------------------
  全部完成且通過                                     PASS              COMPLETE                0

  有 FAIL，但全部執行完成                            FAIL              COMPLETE                nonzero

  沒有 FAIL，但有 Child INCOMPLETE                   INCOMPLETE        INCOMPLETE              nonzero

  有 FAIL，也有 Child INCOMPLETE                     FAIL              INCOMPLETE              nonzero

  PASS + valid WAIVED                                PASS              COMPLETE                0

  PASS + valid old-report SKIPPED                    PASS              COMPLETE                0

  PASS + SKIPPED_INCOMPLETE                          INCOMPLETE        INCOMPLETE              nonzero

  FAIL + SKIPPED_INCOMPLETE                          FAIL              INCOMPLETE              nonzero

  PASS + PLANNED                                     PASS              COMPLETE                0

  只有 valid WAIVED、valid                           PASS              COMPLETE                0；須明確揭露實際 PASS 數為 0
  SKIPPED、PLANNED，沒有實際 PASS                                                              

  混合                                               FAIL              INCOMPLETE              nonzero
  FAIL、INCOMPLETE、WAIVED、SKIPPED、PLANNED、PASS                                             

  childItems 為空                                    INCOMPLETE        INCOMPLETE              nonzero；除非有明確定義且授權的空集合例外
  ----------------------------------------------------------------------------------------------------------------------------------------

補充規則： 1. Child-level verdict 與 Suite execution completeness
分開記錄。 2. Suite-level INCOMPLETE 不得覆蓋已確認 Child FAIL。 3.
Child FAIL 不得讓未完整執行的 Suite 看起來完整。 4. 後續 PASS
不得覆蓋先前 Run 的 FAIL；Run history 必須保留每次 Run。 5. Parent
只彙總當前正式 Run；舊 Run 的 FAIL 不限制新 Run。 6. 結果必須可歸屬於
Run ID 與 Child identity（及適用的 Check Event）。 7. `PASS` → exit
0；`FAIL` → nonzero；`PLANNED` → 0；有效舊報告替代的 `SKIPPED` →
0；`SKIPPED_INCOMPLETE`、`INCOMPLETE` → nonzero。 8. FAIL 與
SKIPPED_INCOMPLETE 可以同時存在，兩者均須保留，exit nonzero。 9.
空集合不得默認 PASS。

## 9. B5／B6 正式報告與舊報告替代

### 9.1 B5 日期規則

1.  以報告 `briefDate`
    作為報告內容日期與有效性依據，不以檔案修改時間替代。
2.  缺少 `briefDate` → `SKIPPED_INCOMPLETE`。
3.  時區採 `Asia/Taipei`。
4.  只比較日曆日期，不比較時間。
5.  今天至往前 14 個日曆日（含第 14 日）有效；超過 14 日即過期。
6.  未來日期或無效日期格式 → `SKIPPED_INCOMPLETE`。
7.  缺少 `briefDate` 不得 fallback 到 mtime。
8.  B5／B6 只適用於明確定義的正式報告，不適用於一般測試輸出、暫存
    JSON、fixture 或中間產物。
9.  正式報告須由明確的 report type／report contract 註冊識別；僅有
    `briefDate` 不足以成為正式報告。
10. 正式報告類型、必要欄位及有效性規則由共享 `report_contract`
    集中管理；Runner 參照共享 contract。

### 9.2 B6 舊報告替代

舊報告可暫時替代原本預期執行的報告，但必須記為 `SKIPPED`，不得記為
PASS。

必須同時符合： 1. 報告類型已註冊為正式報告。 2. 完整通過共享
`report_contract` 驗證，包括必要欄位、結構及型別。 3. `briefDate` 符合
B5 的 14 日 Asia/Taipei 日曆日期有效窗口。

任何條件不符 → `SKIPPED_INCOMPLETE`。

`planned` 是原本就不預期執行；`SKIPPED`
是原本預期執行但以有效舊報告替代，兩者不可混用。

## 10. Append-only 與歷史保存

1.  Run、Child、Check Event 的每次執行／檢查紀錄均須保留。
2.  重試產生新事件，不覆寫舊事件。
3.  後續 PASS 不得抹除先前 FAIL。
4.  Waiver 應新增獨立紀錄並連結原始 Check Event，不得覆寫原始事件。
5.  報告檔案若目前採覆寫方式，第二輪審查須評估與 Append-only
    的衝突及相容方案。
6.  歷史 Run 不得被新 Run 的結果覆蓋。

## 11. 待工程確認事項（未取得人工定案）

下列事項僅供 Cursor 分析與提出建議，不得自行替使用者定案或實作：

1.  `runId`、`parentRunId`、`rootRunId`、`childId`、`checkEventId`
    的實際格式及產生機制。
2.  `runnerVersion`、`childVersion` 採 Git commit、檔案 Hash
    或其他方式。
3.  `rawOutput` 採內嵌或外部檔案保存。
4.  `evidence` 的具體結構。
5.  `checkType` 完整允許值集合。
6.  `source` 的型別及多來源表示方式。
7.  `sequence` 的型別與排序規則。
8.  同一 Child 多個 Check Events 的最終彙總方式。
9.  同一檢查重試後，Child／Run verdict 的聚合方式；不得違反已確認 B7
    規則。
10. `waivedItems` 與原始 Check Event 的關聯儲存方式。
11. Schema 版本、舊資料遷移及向後相容策略。
12. 現有 Runner、Helper、測試、正式報告如何接入新模型。
13. Run-level Direct Check Events 與 Child-level Check Events 如何在既有
    Ledger 表達。
14. 巢狀 Run 的 root／parent 欄位空值規則。
15. 原始輸出保存期限、檔案大小及效能限制。
16. Append-only 與現有 JSON／報告覆寫方式的相容性。
17. 現有 Runner 是否能提供每個獨立 Check Event 的結構化輸出。

## 12. 第二輪 Cursor 唯讀審查任務

### 12.1 審查目標

請對照目前實際程式碼與本 SPEC，檢查：

1.  Run、Child、Check Event、Waiver 四層資料關係是否能落地。
2.  Child-level 與 Run-level Direct Check Events 是否都能表達。
3.  一個 Child 多個 Check Events 是否能表達。
4.  重試是否能產生獨立 Check Event 並保留第一次 FAIL。
5.  `checkName`、`checkType`、`source`
    是否有對應現有資料或需新增的能力。
6.  `parentRunId`、`rootRunId` 是否能追溯多層 Runner 執行鏈。
7.  B2～B7 規則是否均可由資料模型及現有 Runner 表達。
8.  現有 `record()`、Ledger、共享
    Helper、Runner、正式報告及歷史資料的相容性。
9.  第一輪所有 GAP／CONFLICT
    是否仍存在；哪些因人工決策已釐清、哪些仍是程式缺口。
10. P2-026、P2-027、P2-029 是否需要輸出結構化 Check
    Events；請只提出證據與建議，不修改。

### 12.2 證據要求

每一項發現必須提供： -
分類：`READY`／`GAP`／`CONFLICT`／`UNKNOWN`／`OUT OF SCOPE`。 - 對應本
SPEC 章節。 - 現有程式檔案路徑及行號。 - 實際程式證據與目前行為。 - 與
SPEC 的差異。 - 影響範圍。 - 建議處理方向（只建議，不執行）。

沒有足夠證據時標示
`UNKNOWN`，不得猜測。請區分「人工決策已解決的定義問題」與「現有程式尚未具備的實作能力」。

### 12.3 交付格式

請直接在 Cursor 回覆，不建立或修改報告檔案。

A. 審查總覽（READY／GAP／CONFLICT／UNKNOWN／OUT OF SCOPE 數量）\
B. 四層資料模型完整性\
C. F-1～F-8 決策落地檢查\
D. B2～B7 規則覆蓋檢查\
E. 第一輪 GAP／CONFLICT 逐項追蹤\
F. Runner、Helper、Ledger、報告與歷史資料相容性\
G. 重大風險排序\
H. 尚待人工決策事項\
I. 建議下一步\
J. 唯讀限制遵守聲明

## 13. 嚴格唯讀限制

本次第二輪只允許閱讀及分析。禁止：

-   修改程式碼、JSON、設定、文件或報告。
-   新增、刪除、搬移或重新命名檔案。
-   執行會改變正式資料的測試或程序。
-   Git stage、commit、push。
-   部署。
-   清理、重置、stash 或覆蓋既有工作目錄變更。
-   自行修改本 SPEC。
-   自行替使用者決定尚未定案的工程細節。
-   將審查建議直接轉成程式修改。

目前 Git 工作目錄已有大量既存未提交及未追蹤內容，全部必須保留。

**本階段只有唯讀審查權，沒有修改權或實作授權。Cursor
必須明確回報是否完全遵守限制，以及是否有任何檔案或 Git 狀態被改動。**
