# P0-1 Retry Policy｜Historical Decision Recovery & Handoff v0.1

-   整理日期：2026-11-08
-   文件性質：歷史決策恢復與交接工作底稿
-   **本文件不是 P0-1 Core SPEC，也不是完整的最終決策紀錄。**
-   原始問題、選項、使用者回答未恢復者，一律標示為摘要、部分可追溯或
    UNKNOWN，不自行補寫。

------------------------------------------------------------------------

## 0. 文件目的與使用原則

已搜尋多個 Investor Twin
歷史對話串、摘要及相關文件，但目前仍未取得足以逐項重建 RP-01～RP-53
的完整原始決策紀錄。本文件先集中保存目前可追溯的內容，避免反覆搜尋、重述及重新詢問已經討論過的決策。

原則：

1.  原始使用者問題、選項、回答及明確確認，優先於後續摘要。
2.  歷史摘要可作索引，不可冒充原始逐項決策。
3.  工程現況、程式碼或工程建議，不得反向改寫治理決策。
4.  原始資料不足時保留 UNKNOWN，不推測、不補選項、不重新設計。
5.  本文件僅供追蹤與交接，不授權修改 SPEC、程式碼、測試、Git 或部署。

## 1. P0-1 治理範圍：已確認分類

  --------------------------------------------------------------------------------------------------
  分類                    定位                    已確認內容
  ----------------------- ----------------------- --------------------------------------------------
  G-01～G-12              P0-1 Core SPEC          必須明確定義的治理規則

  E-01～E-09              Engineering TBD         Core SPEC
                                                  定義必須達成的結果與限制，不指定完整工程實作方案

  RP-41～RP-53            P0-1 Adjacent           保留為相鄰治理，不納入 P0-1 Core SPEC 核心範圍
                          Governance              
  --------------------------------------------------------------------------------------------------

限制： - G-01～G-12 的分類定位已確認，不代表每一條原始正式定義已恢復。 -
E-01～E-09 的定位已確認，不代表工程細節已完整恢復。 - RP-41～RP-53
不納入 Core SPEC，不代表不重要或可以刪除。 - K3-K4 的 E-01～E-16
是其他階段工程議題，不得與 P0-1 E-01～E-09 混用。

## 2. 證據等級

  -----------------------------------------------------------------------------------------------------
  標記                    定義                                           使用方式
  ----------------------- ---------------------------------------------- ------------------------------
  CONFIRMED               有明確使用者確認紀錄支持                       可作為決策依據，仍須保留來源

  SUMMARY-TRACEABLE       有歷史摘要，但原始問題／選項／回答未完整恢復   僅作索引，不直接當正式條文

  PARTIAL                 只有部分方向或部分項目獲支持                   不得推廣到完整規則

  UNKNOWN                 資料不足，不能判定                             保留未知，不自行補完

  ENGINEERING-TBD         治理結果或限制已知，實作方式待工程提出         工程不得改變治理方向

  OUT-OF-SCOPE            已確認不屬於 P0-1 Core                         不納入 Core
                                                                         主體，必要介面另行說明
  -----------------------------------------------------------------------------------------------------

決策資料層級： - L1：原始決策（問題、選項、使用者回答、明確確認）。 -
L2：使用者後續明確修訂或再次確認。 - L3：AI 歷史摘要。 -
L4：工程現況／程式碼／實際執行結果。 - L3、L4 不得取代 L1。

## 3. G-01～G-12 索引（不是原始正式定義）

以下名稱是目前可見的歷史索引，不能直接當成最終 SPEC 條文。

  編號   目前索引名稱／主題                     狀態
  ------ -------------------------------------- ----------------------
  G-01   Retry Policy / Ledger Recovery Scope   部分分類與摘要可追溯
  G-02   Allowlist                              僅摘要可追溯
  G-03   Retry Budget                           僅摘要可追溯
  G-04   Verdict / Persistence                  僅摘要可追溯
  G-05   Final Judgement                        僅摘要可追溯
  G-06   Policy Bundle                          僅摘要可追溯
  G-07   Preflight Gate                         僅摘要可追溯
  G-08   Record / Ledger Isolation              僅摘要可追溯
  G-09   Preflight-Run Linkage                  僅摘要可追溯
  G-10   Validity / Execution Separation        僅摘要可追溯
  G-11   runValidity / validityIncidentStatus   僅摘要可追溯
  G-12   Audit Fields                           僅摘要可追溯

G-01～G-12 原始定義、逐條治理文字、適用範圍、例外、優先順序及完整 RP
對應關係仍待原始來源核對。

## 4. RP-01～RP-21：第一組 Retry Policy 歷史摘要

本節是已保留的摘要方向，不代表原始逐項問題、選項及使用者回答已恢復。

### RP-01～RP-03：Allowlist 與 Retry Budget

-   **RP-01**：Retry 對象由中央 Allowlist 明確列出；未列入者不得
    Retry；未知錯誤預設不可 Retry；Runner 不得自行擴張權限。
-   **RP-02**：Allowlist 由中央管理；新增或變更錯誤類別須經工程審查及
    Policy 版本更新；Runner 不得動態擴充。
-   **RP-03**：每種可 Retry 錯誤須明確設定最大 Retry
    次數及間隔；缺少任一設定即不得 Retry。

特別限制：D-11 的 file-lock retry 為最多 5 次（不含初次嘗試）、間隔
500ms，是特定錯誤行為，不是所有錯誤的通用預設值。

### RP-04～RP-07：Policy 版本與 Preflight

-   **RP-04**：每個 Run 啟動時固定 Policy 版本；Run
    中途不得切換；更新只影響新 Run。
-   **RP-05**：Policy
    版本內容須可完整回復；已發布版本不可覆寫，修改應建立新版本。
-   **RP-06**：Run 記錄 Policy Version ID 與內容
    SHA-256；具體儲存實作待定。
-   **RP-07**：正式 Run 前必須成功載入並驗證 Policy；缺檔、SHA
    不符、格式錯誤或解析失敗時，正式 Run 不得啟動；不得自動 fallback
    到舊版或預設 Policy。

### RP-08～RP-13：Preflight Failure Record

-   **RP-08**：Policy Preflight 失敗時不建立正式 Run；建立獨立 Preflight
    Failure Record，不進入 B7 Aggregate。
-   **RP-09**：Preflight Record
    獨立儲存、Append-only；格式、路徑、備份及完整性驗證方式待定。
-   **RP-10**：使用 UUID；欄位 `preflightFailureId`，與 `runId` 區分。
-   **RP-11**：Preflight Failure Record 無法寫入時，不得使用預設 Policy
    或啟動正式 Run；寫 stderr 並回傳 nonzero Exit Code；不得宣稱已保存。
-   **RP-12**：每筆 Preflight Failure Record 有 `recordSha256`；不要求
    SQLite，也不屬於正式 Ledger；Hash canonicalization 待定。
-   **RP-13**：`occurredAt` 依 K-6：UTC、毫秒精度、ISO 8601、Z
    suffix；顯示時轉 Asia/Taipei。

### RP-14～RP-17：Execution Error、Verdict 與 Persistence

-   **RP-14**：Runner 分開回報 Execution Error 與 Check Verdict；中央
    Retry Policy 只處理尚未產生正式 Verdict 的合格執行錯誤。
-   **RP-15**：Retry 判斷依據是正式 Check Verdict 是否已產生，不是 Check
    是否已開始；正式 FAIL 不得 Retry；PASS 後 Ledger 寫入失敗不得重跑
    Check 以掩蓋 Persistence 問題。
-   **RP-16**：Verdict 在 Check 完成判斷並形成 PASS/FAIL 時即成立，不以
    Check Event 是否成功寫入 Ledger 為條件；區分 Verdict Generated 與
    Check Event Persisted。
-   **RP-17**：已產生的 Verdict 必須保留，不得重跑
    Check；可依獨立寫入錯誤政策重試 Ledger write；仍失敗時記錄 Ledger
    Integrity anomaly，並遵循 Parent 不得 PASS 的規則。

### RP-18～RP-21：Ledger Write Recovery 與 Policy Registry

-   **RP-18**：Ledger Write Recovery 使用中央
    Allowlist；僅明列錯誤可重試；每種錯誤需有獨立最大次數與間隔；Runner
    不得擴權。
-   **RP-19**：Check Retry Policy 與 Ledger Write Recovery Policy 共用
    Central Policy Registry 與版本治理，但錯誤分類、Allowlist、Retry
    Budget 分開。
-   **RP-20**：兩種 Policy 可獨立更新；Registry 發布必須是完整不可變
    Bundle；Run 讀取一致完整 Bundle，不混用新舊設定。曾有 Incomplete
    主題摘要，原始決策關聯待核對。
-   **RP-21**：Check Retry 與 Ledger Write Recovery
    使用不同錯誤命名空間及 Allowlist；同名錯誤亦須獨立分類及設定預算。

**整體限制：** RP-01～RP-21
目前可保留治理方向摘要，不能宣稱原始逐項決策已恢復。

## 5. RP-22～RP-30：Policy、Runner 與發布相容性

目前可追溯的主題線索： - Policy 發布相容性（Release Compatibility）。 -
Runner 對 Policy 的支援及相容規則。 - Policy 版本識別。 -
SHA-256／Policy Bundle Hash。 - 中央 Preflight。 -
成功紀錄與失敗紀錄。 - Append-only 歷史紀錄。 - Hash 與 Run 的關聯。

目前不能可靠地把上述主題逐項指定到 RP-22、RP-23......RP-30
的完整決策。各項原始問題、選項及使用者回答均待恢復。不可因摘要順序而自行建立
RP 對應。

## 6. RP-31～RP-40：Preflight 與 Run Validity

這一組有較多技術主題摘要，但原始決策及狀態轉換仍有重大缺口。

### RP-31：Preflight TTL

可追溯：Preflight 結果可能有有效期限。 UNKNOWN：TTL
數值、起算點、到期判定、到期後處理、環境變更處理、是否需重新 Preflight。
**不得自行指定 5 分鐘、10 分鐘或任何 TTL 數值。**

### RP-32：TOCTOU

TOCTOU = Time-of-Check to Time-of-Use。可追溯問題是 Preflight 檢查與正式
Run 使用之間，Policy Bundle 可能發生變化。 可保留方向：Preflight 驗證的
Bundle 必須與正式 Run 實際使用的 Bundle 一致。
UNKNOWN：鎖定／固定方式、再次驗證時點、原子化要求、失敗處理及重新驗證條件。不得把某個工程方案宣稱為已確認決策。

### RP-33～RP-34：Run Metadata Validation

摘要提及 Run Metadata、Policy Version／Bundle
驗證，以及驗證失敗阻止執行的方向。 UNKNOWN：必要欄位、Version ID 與
SHA-256 完整驗證規則、驗證時點、失敗分類、例外與恢復方式。

### RP-35：PENDING_VALIDATION

可追溯：此狀態曾被提出，涉及 Preflight、Run Validity 及驗證結果。
UNKNOWN：它是 Run 狀態、Validation Record
狀態或其他維度；進入／離開條件；成功、失敗、未完成、逾時及重新驗證的轉換規則。
**不得自行把 PENDING_VALIDATION 定義成正式 Run Validity Enum
或補出狀態轉換。**

### RP-36：Validation Record

可追溯：曾討論 Validation Record，以及 Preflight 與 Run 的驗證紀錄關係。
UNKNOWN：定義、必要欄位、不可變性、是否須先保存才能啟動 Run、與
Preflight／Run Validity／validityIncidentStatus 的關係。 不得將其他
Ledger 設計的欄位直接套用至 RP-36。

### RP-37：Run Validity 與 Execution Status 分離

可追溯方向：Run Validity 與 Execution Status 必須分開。Execution Status
描述 Run 執行結果／狀態；Run Validity 描述 Run 是否符合有效性要求。
UNKNOWN：完整 Enum、初始值、VALID／INVALID
判定條件、更新事件來源、重新驗證及狀態轉換優先順序。

### RP-38：Validation Failure

可追溯方向：Validation failure 必須納入 Run Validity 治理；不得只因 Run
執行完成就推定有效。 UNKNOWN：完整分類、是否所有 Validation failure
都導致 INVALID、可否補正、是否建立 Incident、其他狀態及例外。

### RP-39：runValidity 與 validityIncidentStatus 分離

可追溯方向： - 保留原始 `runValidity`。 - 另設
`validityIncidentStatus`。 - 兩者不得合併成單一狀態欄位。 -
`runValidity` 保存 Run 本身有效性判定；`validityIncidentStatus`
表示後續有效性事件／Incident 的處理狀態。

UNKNOWN：兩個欄位完整 Enum、Incident 建立與關閉條件、多次 Incident
規則、Incident 與 Run ID 關聯、是否允許修改原始 Run Validity。

### RP-40：INVALID → VALID

可保留的明確治理方向： - 不允許因 Incident 關閉而自動恢復原始 Run
Validity。 - 原始 `runValidity` 必須保留。 - Incident 處理狀態由獨立
`validityIncidentStatus` 表達。 - 不得因 Incident 關閉就將原始 INVALID
改為 VALID。

UNKNOWN：是否存在合法重新驗證流程、新 Run 是否能取得 VALID、新舊 Run
關係、Validation Record 重建規則。 **目前確認的是禁止直接／自動 INVALID
→ VALID，不得擴張成永遠不允許任何重新驗證，或永遠不能建立新的有效
Run。**

## 7. RP-41～RP-53：Adjacent Governance

### 7.1 範圍定位

RP-41～RP-53 屬於 P0-1 Adjacent Governance，不納入 P0-1 Core SPEC
主體。這不代表不重要、不需治理或可以刪除。

### 7.2 摘要索引

-   **RP-41**：不自動改判 Check；Incident 關閉不會自動改判原始
    Check；`runValidity`
    保留原始結果。此為摘要可追溯，原始問題／選項未恢復。
-   **RP-42～RP-53**：歷史摘要曾整理 Incident
    建立、關閉、關聯、Linkage、Correction
    Event、鏈結完整性等主題；各項原始問題、選項、使用者回答及完整逐項確認未恢復。

主題線索（僅供定位，不代表逐項原始決策已恢復）： - RP-42：Run Validity
Incident 建立與處理範圍。 - RP-43：Incident 關閉條件及關閉紀錄。 -
RP-44：已關閉 Incident 後續出現新證據時的處理。 - RP-45：Incident
關係類型。 - RP-46：Incident Linkage 權威紀錄與欄位。 - RP-47：Linkage
方向性、循環限制及驗證。 - RP-48：Linkage 建立失敗時的 Failure
Record。 - RP-49：Linkage 不直接刪除或覆寫，使用 Correction Event。 -
RP-50：Correction Event 欄位及不可變性。 - RP-51：Correction
前置驗證與併發控制。 - RP-52：Correction Chain 後續修正及歷史保留。 -
RP-53：Correction Chain 深度、循環及完整性異常。

不得把上述主題摘要中的欄位、關係類型或流程，宣稱為已恢復的原始選項及使用者回答。

## 8. 其他可參照決策（不可混成 P0-1 原始 RP）

### 8.1 K-12 Retry Replacement Contract

原 2026-10-28 Sprint Retry contract 未能恢復。後來建立的 K-12A～K-12G
是使用者重新確認的 replacement contract，不是原始合約復原。

-   K-12A：不允許任何 Retry PASS 自動覆蓋先前
    FAIL；區分暫時性執行錯誤與已完成測試 Verdict。
-   K-12B：定義共同錯誤類別；Runner 回報錯誤類型及
    Retryable；未知錯誤預設不可 Retry。
-   K-12C：Parent 對每個邏輯項目使用一個 Item Final Judgement；Attempt
    History 獨立保存；每個預期項目只計一次。
-   K-12D：已完成 Check 的明確 FAIL 不可被後續 Retry PASS
    覆蓋；不得為取得 PASS 而重試已完成的測試 FAIL。
-   K-12E：可重試執行錯誤耗盡次數且沒有正式 Verdict 時，Item Final
    Judgement = INCOMPLETE；Parent 依 B7 規則處理。
-   K-12F：一般 Retry 次數與間隔依錯誤類型及 Runner 明確設定；Runner
    不得自行擴張；未配置上限者不自動 Retry。
-   K-12G：中央 Retry Policy 定義錯誤類別、Retryable、次數及間隔；Runner
    回報事實與必要分類輸入，不得自行擴權。

D-11 file-lock retry 仍是獨立規則，不是所有 Retry 的通用預設值。

### 8.2 Ledger／Run／Check 相關摘要

-   JSONL 是唯一權威事件來源；SQLite 僅為可重建索引。
-   Run、Child Item、Check Event、Waiver Event 是不同實體。
-   Check Event 屬於實際執行 Check 的 Run。
-   Child Item 不放單一 `checkEventId`，因一個 Child 可能有多個 Check
    Events。
-   Check Event retry 產生新 ID，保留歷史。
-   `retryOfChildId` 與 `retryOfCheckEventId` 是不同關係。
-   `ledgerIntegrity` 獨立於 `overallStatus` 及
    `executionCompleteness`；若非 OK，Parent 不得 PASS。
-   Check 與 Child 統計分開，不可直接相加。
-   Parent Aggregate 只計算直接擁有的 Child；後代 Run
    數量可另行揭露，但不納入 Parent 自身 B7 Aggregate。
-   Run 內部時間採 UTC、毫秒精度；顯示採 Asia/Taipei。
-   `run_end` 寫入失敗時，強制 nonzero exit code。
-   不可因 Run 執行完成就推定有效性成立。

以上屬於其他決策摘要，適用範圍仍須回到各自原始決策核對。

## 9. 明確禁止自行補完的項目

1.  G-01～G-12 每一條原始正式定義及完整治理條文。
2.  RP-01～RP-53
    每項原始問題、完整選項、使用者逐字回答、確認日期及後續修訂。
3.  RP-22～RP-30 每個主題與 RP 編號的精確對應。
4.  RP-31 TTL 數值、起算點、到期及例外規則。
5.  RP-32 TOCTOU 完整防護要求及原始選擇。
6.  RP-33～RP-34 Run Metadata 必要欄位、驗證條件與失敗處理。
7.  RP-35 `PENDING_VALIDATION` 正式定位及狀態轉換。
8.  RP-36 Validation Record 定義、欄位、不可變性及與 Run 的關係。
9.  RP-37 Run Validity 完整 Enum、初始值及狀態轉換。
10. RP-38 Validation Failure 完整分類、例外及 Incident 要求。
11. RP-39 `validityIncidentStatus` 完整 Enum、Incident
    生命週期及欄位關係。
12. RP-40 合法重新驗證流程及新 Run 與原 Run 關係。
13. RP-41～RP-53 完整原始逐項決策。
14. 不得自行指定 TTL、狀態 Enum、轉換條件、Incident 生命週期或 TOCTOU
    實作方案。
15. 不得把工程建議、程式碼現況或 AI 摘要改寫成使用者已確認的治理決策。

## 10. 後續追蹤清單

  ---------------------------------------------------------------------------------------------------------------------------
  優先順序                工作                           完成條件
  ----------------------- ------------------------------ --------------------------------------------------------------------
  P0                      保存本文件為共同歷史工作底稿   納入專案文件管理並保留版本

  P1                      取得 2026-09-25 G-01～G-12     每一條 G 有原始定義、範圍及確認紀錄
                          原始討論                       

  P1                      取得 2026-11-04 RP-01～RP-21   每項恢復原始問題、選項、回答及確認
                          原始對話                       

  P1                      取得 RP-22～RP-30 原始討論     逐項編號與問題／選項／回答正確對應

  P1                      取得 RP-31～RP-40 原始討論     恢復 TTL、TOCTOU、PENDING_VALIDATION、Validation Record、Run
                                                         Validity 決策

  P2                      取得 RP-41～RP-53 原始討論     恢復逐項原始問題、選項、回答及確認

  P2                      核對 K-12 replacement contract 清楚區分 replacement 與 P0-1 原始決策
                          與 RP 邊界                     

  P3                      建立正式 RP Decision Register  每項包含來源、日期、原始問題、選項、回答、確認結果、修訂及證據等級

  P4                      Source Reconciliation          每條 Core 條文均可追溯至已確認治理決策
                          完成後建立 Core SPEC           
  ---------------------------------------------------------------------------------------------------------------------------

## 11. 正式 Decision Register 建議欄位

  欄位                   說明
  ---------------------- -------------------------------------------------
  `decisionId`           G-xx 或 RP-xx
  `originalTopic`        原始討論主題，不自行改寫
  `sourceConversation`   原始對話串名稱
  `sourceDateTime`       原始討論日期與時間
  `originalQuestion`     原始問題全文
  `options`              當時提供的完整選項
  `userResponse`         使用者原始回答
  `confirmedDecision`    最終確認結果
  `scope`                Core SPEC／Engineering TBD／Adjacent Governance
  `evidenceLevel`        CONFIRMED／SUMMARY-TRACEABLE／PARTIAL／UNKNOWN
  `revisionHistory`      後續修訂與重新確認
  `sourceLocator`        原始對話位置、訊息或截圖索引
  `notes`                尚待釐清事項，不混入正式決策

## 12. 歷史來源索引與限制

  -----------------------------------------------------------------------------------------------------------------
  日期／時間        來源／討論           可支持內容                                限制
  ----------------- -------------------- ----------------------------------------- --------------------------------
  2026-09-25        P0-1 分類決策        G／E／RP 範圍分類                         未取得完整 G 原始定義

  2026-11-04 14:07  Run Validity 討論    `runValidity`、`validityIncidentStatus`   未取得完整原始問題及所有回答
                                         分離方向                                  

  2026-11-04 14:08  RP-41～RP-53         Adjacent Governance 分類及部分摘要        未取得逐項原始問答
                    後續摘要                                                       

  2026-11-04 14:19  RP-14～RP-20         一組決策摘要                              原始問題、選項及逐項回答未恢復

  2026-11-04 14:35  RP-01～RP-21         第一批決策摘要                            不能替代逐項原始決策

  2026-11-04 14:36  RP-01～RP-53         全體 Retry Policy 摘要                    原始問題、選項及回答缺失

  2026-11-05        Source               指出原始問答缺口                          不是原始決策來源
                    Reconciliation                                                 

  2026-11-07        P0-1 歷史資料整理    RP-22～RP-40 主題摘要、Validity 部分方向  不足以還原原始問答

  2026-11-08        Investor Twin        補充歷史摘要、缺口與分類線索              截圖摘要不等於完整原始對話
                    對話搜尋結果與截圖                                             
  -----------------------------------------------------------------------------------------------------------------

不可混用的文件： - `K3-K4-Integration-Report.md`：後續
Run／Ledger／Execution Completeness 工程設計，不能取代 P0-1 RP
原始決策。 - P0 第二批 B2～B7 決策文件：屬於另一批工作，不是 P0-1 Retry
Policy 原始決策。 - Investor Twin
Handbook：可支持文件層級與治理原則，不等於 G／RP 逐項原始決策。 -
Cursor、程式碼及工程工具的實際行為：不是使用者原始治理決策。

## 13. 交接結論

目前可以交接： 1. P0-1
治理範圍分類：G-01～G-12、E-01～E-09、RP-41～RP-53。 2. RP-01～RP-21
歷史摘要方向。 3. RP-22～RP-30 主題索引。 4. RP-31～RP-40
技術主題、部分治理方向及未知項目。 5. RP-41～RP-53 Adjacent Governance
定位及部分摘要。 6. `runValidity` 與 `validityIncidentStatus` 分離，以及
Incident 關閉不得自動恢復原始 Run Validity 的方向。 7.
目前禁止自行補完的治理與工程細節。

目前不能宣稱已完成： - G-01～G-12 原始定義完整恢復。 - RP-01～RP-53
原始問題、選項、使用者回答及最終確認完整恢復。 - RP-22～RP-40
全部技術治理決策完整確認。 - P0-1 Core SPEC 正式定案。

**後續原則：先保存已搜尋成果與歷史決策，不再無止境逐項重問；只有取得新的原始證據時，才更新對應條目及證據等級。完成
Source Reconciliation 前，不得將本文件改名為 P0-1 Retry Policy
FINAL，也不得據此直接授權工程實作。**
