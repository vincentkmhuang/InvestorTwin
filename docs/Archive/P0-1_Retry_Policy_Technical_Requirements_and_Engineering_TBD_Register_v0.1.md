# P0-1 Retry Policy｜Technical Requirements & Engineering TBD Register v0.1

-   文件日期：2026-11-08
-   文件性質：工程技術需求與待決事項登錄表（Engineering Handoff Draft）
-   上游文件：`P0-1_Retry_Policy_Historical_Decision_Recovery_and_Handoff_v0.1.md`
-   狀態：Draft／待原始決策核對及工程審查
-   **本文件不是核准實作規格，不授權修改程式碼、執行測試、Git
    操作或部署。**

------------------------------------------------------------------------

## 1. 文件目的

將目前可追溯的 P0-1 Retry Policy
治理方向，轉換成工程可評估的需求、邊界、驗收問題及 Engineering TBD
清單。

本文件的工作不是替缺失的原始決策補答案，而是讓工程團隊能清楚知道：

-   哪些治理要求不可違反。
-   哪些系統行為必須被支援。
-   哪些技術細節尚未決定。
-   工程方案需要提出哪些證據、測試及風險說明。
-   哪些項目在決策恢復前不得實作或視為已核准。

## 2. 規範性用語與證據標記

### 2.1 規範性用語

  用語       意義
  ---------- --------------------------------------------
  MUST       已有足夠決策依據的必要要求
  MUST NOT   已確認禁止事項
  SHOULD     工程建議方向；仍須審查，不自動成為治理決策
  TBD        尚未決定，須提出方案及取得核准
  UNKNOWN    原始決策或必要證據未取得，不得自行推定

### 2.2 證據標記

  標記                意義
  ------------------- --------------------
  CONFIRMED-SCOPE     分類／範圍已確認
  SUMMARY-TRACEABLE   只有歷史摘要可追溯
  PARTIAL             部分方向可追溯
  UNKNOWN             原始內容不足
  ENGINEERING-TBD     技術方案待工程提出
  NOT-AUTHORIZED      尚未授權執行或修改

本文件的 MUST／MUST NOT
僅用於目前有明確摘要支持的方向；正式工程實作前仍須完成原始決策追溯。不得把
SUMMARY-TRACEABLE 當成完整核准規格。

## 3. 系統邊界與責任分工

### 3.1 Central Policy Registry

目前可追溯的責任方向：

-   管理 Retry Policy 及 Ledger Write Recovery Policy。
-   管理 Allowlist、錯誤分類及 Retry Budget。
-   管理 Policy 版本及不可變版本內容。
-   Run 啟動時取得一致的 Policy Bundle。
-   Runner 不得自行擴大 Retry 權限。

原始治理細節仍待核對；Registry
的儲存格式、發布協定、讀取鎖定及部署方式均屬 TBD。

### 3.2 Runner

目前可追溯的責任方向：

-   回報執行事實、錯誤代碼及必要分類資訊。
-   區分 Execution Error 與 Check Verdict。
-   依中央 Policy 的分類與預算執行 Retry。
-   不得自行新增 Retryable 類別或提高 Retry 次數。
-   不得以 Retry PASS 覆蓋已完成 Check 的明確 FAIL。

Runner
的版本相容策略、最低支援版本、升級／降級策略及能力宣告格式尚未恢復。

### 3.3 Check Execution

目前可追溯的責任方向：

-   Check 完成判斷並形成 PASS／FAIL 時，Verdict 即已產生。
-   Verdict 是否成功寫入 Ledger，是另一個 Persistence 問題。
-   已產生 Verdict 後，不得因 Ledger 寫入失敗而重跑 Check 以改變判定。

### 3.4 Ledger Write Recovery

目前可追溯的責任方向：

-   與 Check Retry 分開治理。
-   使用獨立錯誤分類、Allowlist 及 Retry Budget。
-   可處理符合政策的 Ledger 寫入錯誤。
-   不得重新執行 Check 或改變既有 Verdict。
-   若無法保存，必須保留 Ledger Integrity 異常，並遵守 Parent 不得 PASS
    的既有原則。

## 4. 可追溯的技術需求

以下需求是工程評估起點，不等於原始逐項決策已完整恢復。

### 4.1 Retry Policy 與錯誤分類

  -----------------------------------------------------------------------------------------------------
  ID                需求                         來源狀態            工程驗收問題
  ----------------- ---------------------------- ------------------- ----------------------------------
  TR-001            Retryable 錯誤須由中央       SUMMARY-TRACEABLE   如何確保 Runner 無法自行擴充？
                    Allowlist 明確列出                               

  TR-002            未列入 Allowlist 的錯誤不得  SUMMARY-TRACEABLE   未知錯誤如何記錄及呈現？
                    Retry；未知錯誤預設不可                          
                    Retry                                            

  TR-003            每種可 Retry                 SUMMARY-TRACEABLE   缺少設定時如何 fail closed？
                    錯誤須有明確最大次數及間隔                       

  TR-004            Check Retry 與 Ledger Write  SUMMARY-TRACEABLE   如何防止跨 Policy 誤用預算？
                    Recovery 分開分類及計算預算                      

  TR-005            Runner 不得自行擴大 Retry    SUMMARY-TRACEABLE   如何測試 Runner 權限邊界？
                    權限或次數                                       

  TR-006            D-11 file-lock               CONFIRMED-SUMMARY   實際適用錯誤碼及呼叫位置仍須核對
                    規則維持獨立：最多 5 次額外                      
                    Retry、間隔 500ms                                
  -----------------------------------------------------------------------------------------------------

### 4.2 Policy 版本與 Bundle

  -----------------------------------------------------------------------------------------------
  ID                需求                       來源狀態            工程驗收問題
  ----------------- -------------------------- ------------------- ------------------------------
  TR-007            Run 啟動時固定 Policy 版本 SUMMARY-TRACEABLE   Run Metadata 如何記錄版本？

  TR-008            已發布 Policy 版本不可覆寫 SUMMARY-TRACEABLE   如何防止檔案或資料庫層覆寫？

  TR-009            Policy 內容須可依版本回復  SUMMARY-TRACEABLE   歷史版本如何保存及讀取？

  TR-010            Run 記錄 Policy Version ID SUMMARY-TRACEABLE   Canonicalization 與 Hash
                    與 SHA-256                                     計算規則為何？

  TR-011            Registry 發布及 Run        SUMMARY-TRACEABLE   如何確保讀取到完整一致的
                    讀取必須避免混用不一致的                       Bundle？
                    Policy Bundle                                  

  TR-012            Check Retry 與 Ledger      SUMMARY-TRACEABLE   如何處理 Bundle 版本相容性？
                    Recovery                                       
                    可獨立更新，但共享                             
                    Registry 版本治理                              
  -----------------------------------------------------------------------------------------------

### 4.3 Preflight

  ---------------------------------------------------------------------------------------------------------
  ID                需求                               來源狀態            工程驗收問題
  ----------------- ---------------------------------- ------------------- --------------------------------
  TR-013            正式 Run 前必須完成 Policy         SUMMARY-TRACEABLE   Preflight 的完整檢查項目是什麼？
                    Preflight                                              

  TR-014            Preflight 失敗時不得啟動正式 Run   SUMMARY-TRACEABLE   如何確保失敗路徑不會進入
                                                                           Runner？

  TR-015            不得自動 fallback 到舊版或預設     SUMMARY-TRACEABLE   如何驗證無 fallback？
                    Policy                                                 

  TR-016            Preflight Failure Record 與正式    SUMMARY-TRACEABLE   儲存位置、格式及查詢介面為何？
                    Run 分開                                               

  TR-017            Preflight Failure Record 使用獨立  SUMMARY-TRACEABLE   ID 產生與唯一性如何驗證？
                    UUID                                                   

  TR-018            Preflight Failure Record           SUMMARY-TRACEABLE   必要欄位與缺值規則為何？
                    保存失敗原因及可取得的版本／Hash                       
                    資訊                                                   

  TR-019            Failure Record                     SUMMARY-TRACEABLE   如何測試記錄本身寫入失敗？
                    寫入失敗時不得啟動正式 Run；需                         
                    stderr 及 nonzero exit                                 

  TR-020            Preflight Record 有 `recordSha256` SUMMARY-TRACEABLE   Canonicalization 規則仍 TBD
  ---------------------------------------------------------------------------------------------------------

### 4.4 Verdict 與 Persistence

  ---------------------------------------------------------------------------------------------
  ID                需求                       來源狀態            工程驗收問題
  ----------------- -------------------------- ------------------- ----------------------------
  TR-021            Execution Error 與 Check   SUMMARY-TRACEABLE   資料模型及 Runner API
                    Verdict 必須分開表達                           如何表達？

  TR-022            Retry eligibility          SUMMARY-TRACEABLE   如何處理 Check
                    取決於正式 Verdict                             已開始但尚未形成 Verdict？
                    是否已產生                                     

  TR-023            已完成 Check 的明確 FAIL   SUMMARY-TRACEABLE   如何防止後續 PASS 覆蓋？
                    不得 Retry 覆蓋                                

  TR-024            Verdict Generated 與 Check SUMMARY-TRACEABLE   如何保存兩個不同事實？
                    Event Persisted 必須分離                       

  TR-025            Ledger write recovery      SUMMARY-TRACEABLE   如何防止 Recovery
                    不得重跑 Check                                 路徑重新呼叫 Check？

  TR-026            Ledger                     SUMMARY-TRACEABLE   Anomaly
                    寫入持續失敗時，必須保留                       的資料模型及後續處理為何？
                    Integrity anomaly                              
  ---------------------------------------------------------------------------------------------

### 4.5 Run Validity

  -------------------------------------------------------------------------------------------------
  ID                需求／方向                 來源狀態            工程驗收問題
  ----------------- -------------------------- ------------------- --------------------------------
  TR-027            Run Validity 與 Execution  PARTIAL             完整欄位與 Enum 為何？
                    Status 分開                                    

  TR-028            保留原始 `runValidity`     PARTIAL             Schema、初始值及更新來源為何？

  TR-029            另設                       PARTIAL             Enum、Incident
                    `validityIncidentStatus`                       生命週期及欄位關係為何？

  TR-030            Incident                   SUMMARY-TRACEABLE   如何確保狀態不可被間接改寫？
                    關閉不得自動把原始 INVALID                     
                    改為 VALID                                     

  TR-031            不得因 Run Execution       PARTIAL             Validity
                    完成而推定 Run Validity                        判定事件與執行狀態如何隔離？
                    有效                                           
  -------------------------------------------------------------------------------------------------

## 5. Engineering TBD Register

下列項目目前不得由工程自行決定後直接寫入正式 SPEC。

  -----------------------------------------------------------------------------------------------------------------
  TBD ID            主題                 必須釐清的問題                                   狀態
  ----------------- -------------------- ------------------------------------------------ -------------------------
  TBD-01            Policy Registry 儲存 檔案、資料庫或其他形式？權威來源在哪裡？         UNKNOWN

  TBD-02            Policy Bundle 發布   原子發布、版本標記、回滾與讀取一致性如何實現？   UNKNOWN

  TBD-03            SHA-256              Canonicalization、欄位排序、換行及編碼規則？     UNKNOWN

  TBD-04            Runner 相容性        支援矩陣、最低版本、升級與不相容處理？           UNKNOWN

  TBD-05            Preflight TTL        數值、起算點、到期條件及例外？                   UNKNOWN；不得自行填數值

  TBD-06            TOCTOU 防護          如何確保 Preflight 與實際使用同一                UNKNOWN
                                         Bundle？是否需再次驗證？                         

  TBD-07            Preflight 成功紀錄   成功紀錄是否必要、欄位及保存位置？               UNKNOWN

  TBD-08            Preflight Failure    格式、路徑、備份、保留及完整性驗證？             UNKNOWN
                    Record                                                                

  TBD-09            PENDING_VALIDATION   狀態所屬實體、進入／離開條件及轉換？             UNKNOWN

  TBD-10            Validation Record    定義、欄位、不可變性及與 Run 的關係？            UNKNOWN

  TBD-11            Run Validity Enum    完整值、初始值及每個狀態的語意？                 UNKNOWN

  TBD-12            Validity 狀態轉換    觸發事件、轉換條件、禁止轉換及優先順序？         UNKNOWN

  TBD-13            Incident lifecycle   建立、更新、關閉、重新開啟及關聯規則？           UNKNOWN

  TBD-14            INVALID 後重新驗證   新 Run 是否可重新取得 VALID？與原 Run 的關係？   UNKNOWN

  TBD-15            RP-41～RP-53         Adjacent Governance 的完整技術需求及介面         原始決策待恢復
  -----------------------------------------------------------------------------------------------------------------

## 6. 必須保留的資料與語意邊界

### 6.1 Retry Attempt 與 Item Final Judgement

依 K-12 replacement contract 的摘要：

-   Attempt History 與 Item Final Judgement 分開保存。
-   每個邏輯預期項目只計一次。
-   不得用最後一次 Attempt 直接覆蓋整個項目的歷史。
-   Retry PASS 不得覆蓋已完成 Check 的明確 FAIL。
-   可重試執行錯誤耗盡預算且沒有正式 Verdict 時，Item Final Judgement 為
    INCOMPLETE。

注意：K-12 是後續 replacement contract，不是已恢復的 2026-10-28 原始
Sprint contract。

### 6.2 Run Validity 與 Incident

目前可保留的方向：

-   `runValidity` 與 `validityIncidentStatus` 是不同欄位／維度。
-   Incident 的處理狀態不得反向改寫原始 Run Validity。
-   Incident 關閉不得自動恢復原始 INVALID。
-   不得推論為永遠禁止任何新 Run 或重新驗證；此部分仍 UNKNOWN。

### 6.3 Execution Status、Run Validity、Ledger Integrity

三者不得混為單一狀態： - Execution Status：Run 的執行狀態／結果。 - Run
Validity：Run 是否符合有效性要求。 - Ledger
Integrity：事件紀錄的完整性／一致性。

完整 Schema、Enum、聚合規則及優先順序仍須依原始決策恢復結果確認。

## 7. 工程方案提交要求

工程團隊對每一個 TBD 提案時，至少應提供：

1.  問題與需求 ID。
2.  對應治理依據及證據等級。
3.  建議方案與至少一個可行替代方案（若存在）。
4.  資料模型、欄位、事件及狀態轉換。
5.  失敗模式與 fail-closed 行為。
6.  相容性、遷移及回復策略。
7.  測試案例及可觀察的驗收結果。
8.  安全性、資料完整性及併發風險。
9.  尚未解決的假設。
10. 需要使用者決策的事項。

工程方案只能解決實作方式；凡涉及治理語意、權限、狀態轉換、例外或範圍變更，必須回到使用者確認。

## 8. 初步驗收矩陣（待正式決策補齊）

  ---------------------------------------------------------------------------------
  AC ID             驗收情境             預期結果方向             完整性
  ----------------- -------------------- ------------------------ -----------------
  AC-01             Policy 缺檔          正式 Run 不啟動；不得    摘要可追溯
                                         fallback                 

  AC-02             Policy SHA 不符      正式 Run 不啟動          摘要可追溯

  AC-03             Policy               正式 Run 不啟動          摘要可追溯
                    格式／解析錯誤                                

  AC-04             錯誤不在 Allowlist   不 Retry                 摘要可追溯

  AC-05             未知錯誤             預設不可 Retry           摘要可追溯

  AC-06             可 Retry 錯誤缺少    不 Retry                 摘要可追溯
                    Budget                                        

  AC-07             Runner 嘗試擴大      中央 Policy 不允許       摘要可追溯
                    Retry 權限                                    

  AC-08             Check 已產生 FAIL    不得 Retry 覆蓋          摘要可追溯

  AC-09             Check Verdict        不重跑 Check；進入獨立   摘要可追溯
                    已產生但 Ledger      Persistence Recovery     
                    write 失敗                                    

  AC-10             Ledger Recovery 耗盡 保留 Integrity           摘要可追溯
                                         anomaly；Parent 不得     
                                         PASS                     

  AC-11             Preflight Failure    不啟動正式               摘要可追溯
                    Record 寫入失敗      Run；stderr；nonzero     
                                         exit                     

  AC-12             Incident 關閉        不得自動改寫原始         摘要可追溯
                                         `runValidity`            

  AC-13             INVALID 嘗試直接轉   禁止直接／自動轉換       摘要可追溯
                    VALID                                         

  AC-14             TTL 到期             預期行為待 TTL           UNKNOWN
                                         原始決策恢復             

  AC-15             TOCTOU 條件發生      預期行為待原始決策恢復   UNKNOWN

  AC-16             PENDING_VALIDATION   狀態規則待恢復           UNKNOWN
                    轉換                                          

  AC-17             Validation Record    處理規則待恢復           UNKNOWN
                    缺失                                          
  ---------------------------------------------------------------------------------

本表是驗收議題清單，不是完整測試規格。不得將 UNKNOWN
項目轉成已核准的預期結果。

## 9. 文件依賴與追溯關係

建議文件鏈：

1.  `Historical Decision Recovery & Handoff`：歷史資料、決策狀態及來源缺口。
2.  `Technical Requirements & Engineering TBD Register`（本文件）：技術需求、工程待決事項與初步驗收問題。
3.  `P0-1 Core SPEC`：只有在原始決策恢復及治理核准後才建立正式版。
4.  `Implementation Design`：依正式 SPEC 提出技術設計。
5.  `Test Plan & Evidence`：依核准規格建立測試及證據。
6.  `Implementation / Release Record`：記錄實際修改、審查、測試及發布。

下游文件不得反向取代上游決策。

## 10. 未授權事項與工作限制

本文件不構成下列工作的授權：

-   修改 Repository、SPEC 或其他專案檔案。
-   修改程式碼或設定。
-   執行 Runner、PoC 或正式測試。
-   Git add／commit／push／reset／checkout／clean。
-   刪除、搬移或清理任何既有檔案或資料。
-   部署或改變服務狀態。

任何後續實作前，仍須取得明確授權，並依既有工作區保護規則保留 Git dirty
state 與 PoC 資料。

## 11. 工程交接結論

工程團隊現在可以： - 理解已知 Retry Policy 的責任分工與資料語意。 -
評估中央 Registry、Runner、Preflight、Verdict、Ledger Recovery
的技術影響。 - 對 TBD 提出方案、風險及驗收方法。 -
指出需要使用者決策的治理問題。

工程團隊現在不可以： - 將摘要當成完整原始決策。 - 自行填入
TTL、Enum、狀態轉換、TOCTOU 防護或 Incident lifecycle。 -
以工程實作反向宣稱使用者已確認。 - 將本文件視為正式 Core SPEC
或直接開始實作。

**下一個必要關卡：完成原始決策追溯，並由使用者確認涉及治理語意的
TBD；之後才可將核准內容轉入正式 P0-1 Core SPEC。**
