# P0-1 Retry Policy｜Source-to-Requirement Traceability Matrix v0.2

-   文件性質：修正版工作草案（WORKING DRAFT）
-   狀態：未核准、未納入正式 Core SPEC、未修改原始 Library 文件或
    Repository
-   修訂目的：依據 `Traceability Matrix Consistency Audit v0.1`
    修正錯誤或過度推論的對應；將來源證據、需求支持程度與工程 TBD
    拆開記錄。
-   使用限制：本矩陣是追溯索引，不是原始決策紀錄，也不構成新的使用者決策。

## 1. 判讀規則

### 1.1 證據層級

  標記                意義
  ------------------- ------------------------------------------------------
  ORIGINAL-DECISION   可追溯至原始問題、選項、使用者回答或明確確認。
  SUMMARY-TRACEABLE   目前僅能由歷史摘要追溯；不得冒充原始逐項決策。
  PARTIAL             摘要只支持需求的一部分，或需求本身仍有未確認範圍。
  CROSS-CHECK         後續 K/D 決策可作一致性參照，不是原始 P0-1 RP 證據。
  UNVERIFIED          現有來源不足以支持該對應或完整主張。
  ENGINEERING-TBD     需求結果或限制已提出，但實作方案仍待工程設計。

### 1.2 關係類型

-   DIRECT-SUPPORT：來源直接支持該需求的核心主張。
-   PARTIAL-SUPPORT：只支持需求的一部分；必須列出未支持部分。
-   CROSS-CHECK：僅供後續決策一致性檢查。
-   UNVERIFIED：不得建立確定性追溯關係。
-   NO-MAPPING：目前沒有足夠證據建立對應。

### 1.3 來源使用原則

1.  原始使用者問題、選項、回答及明確確認優先於後續摘要。
2.  歷史摘要只能作為索引與線索；不能補造原始逐項問答。
3.  K/D 決策是後續交叉檢查資料，不自動取代原始 P0-1 RP。
4.  RP-22～RP-30 不得按編號順序推定逐項主題。
5.  不得把同一群組中的所有 TR、TBD、AC 視為彼此全部相依。
6.  未知內容維持 UNKNOWN；不得以常見工程做法補足。
7.  TR-006 的 `CONFIRMED-SUMMARY` 標記與 Register §2.2
    標籤定義不一致；本版保留來源標記，不自行正規化。

## 2. Source Register

  --------------------------------------------------------------------------------------------------------------------
  Source ID         來源                    證據定位                                使用限制
  ----------------- ----------------------- --------------------------------------- ----------------------------------
  SRC-RP-01-21      RP-01～RP-21            SUMMARY-TRACEABLE；部分細節另有後續 K/D 未取得原始逐項問答前，不標成
                    歷史決策摘要            交叉參照                                ORIGINAL-DECISION。

  SRC-RP-22-30      RP-22～RP-30            PARTIAL / UNVERIFIED                    只保留未編號主題群，不按 RP
                    主題線索摘要                                                    編號建立主題對應。

  SRC-RP-31-40      RP-31～RP-40            SUMMARY-TRACEABLE / PARTIAL             對未提供的
                    歷史決策摘要                                                    TTL、Schema、Enum、Lifecycle
                                                                                    等細節維持 UNKNOWN。

  SRC-RP-41-53      RP-41～RP-53            SUMMARY-TRACEABLE；原始問答未完整恢復   僅作 P0-1 Adjacent
                    歷史決策摘要                                                    Governance，不納入 Core SPEC
                                                                                    主體。

  SRC-K3            K-3 後續決策            CROSS-CHECK                             不視為原始 RP 決策。

  SRC-K4            K-4 後續決策            CROSS-CHECK                             不視為原始 RP 決策。

  SRC-K6            K-6 後續決策            CROSS-CHECK                             不視為原始 RP 決策。

  SRC-K7-K8         K-7、K-8 後續決策       CROSS-CHECK                             不視為原始 RP 決策。

  SRC-K11           K-11 後續決策           CROSS-CHECK                             不視為原始 RP 決策。

  SRC-K12A-G        K-12A～K-12G 重建合約   CROSS-CHECK / REPLACEMENT CONTRACT      是後續重建的替代 Retry 合約，不是
                                                                                    2026-10-28 原始 Sprint Retry
                                                                                    合約。

  SRC-TR-REGISTER   Technical Requirements  需求登錄表                              作為 TR/TBD/AC
                    and Engineering TBD                                             的編號與標題基準；不反向證明 RP
                    Register v0.1                                                   原始決策。

  SRC-MATRIX-V01    Source-to-Requirement   待修正的舊矩陣                          不再作為本版正確映射的權威依據。
                    Traceability Matrix                                             
                    v0.1                                                            
  --------------------------------------------------------------------------------------------------------------------

## 3. RP → TR Traceability

### 3.1 RP-01～RP-21

  ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  Source ID   Evidence            TR ID       關係              可支持的最窄主張                                                    不可推論／限制
  ----------- ------------------- ----------- ----------------- ------------------------------------------------------------------- --------------------------------------------------------------------------------------
  RP-01       SUMMARY-TRACEABLE   TR-001,     PARTIAL-SUPPORT   Retry 授權由中央 Allowlist 控制；未列入或未知錯誤不得 Retry；Runner 不代表已決定所有程式介面或錯誤分類實作。
                                  TR-002,                       不得擴張權限。                                                      
                                  TR-005                                                                                            

  RP-02       SUMMARY-TRACEABLE   TR-001,     PARTIAL-SUPPORT   Allowlist 由中央治理；變更需工程審查並更新 Policy Version。         TR 編號對應是摘要內容的需求整理，不等同 RP-02 原始逐項映射；不可推論審查流程細節。
                                  TR-005                                                                                            

  RP-03       SUMMARY-TRACEABLE   TR-003,     DIRECT-SUPPORT    每個可 Retry 錯誤需明確定義最大重試次數及間隔；缺少任一設定即不得   D-11 不得擴大為一般預設值。
                                  TR-006                        Retry。D-11 是特例：初次執行之外最多額外 5 次、間隔 500ms。         

  RP-04       SUMMARY-TRACEABLE   TR-007      DIRECT-SUPPORT    Run 開始時固定使用的 Policy Version；同一 Run 中不得切換版本。      不代表已定義版本儲存或發布技術。

  RP-05       SUMMARY-TRACEABLE   TR-008,     PARTIAL-SUPPORT   Policy Version 不可變；歷史版本可回復；修改產生新版本。             不代表已決定版本保留期限或儲存格式。
                                  TR-009                                                                                            

  RP-06       SUMMARY-TRACEABLE   TR-010      DIRECT-SUPPORT    Run 記錄 Policy Version ID 與內容 SHA-256。                         SHA-256 canonicalization 與儲存實作仍 TBD。

  RP-07       SUMMARY-TRACEABLE   TR-013,     PARTIAL-SUPPORT   正式 Run 前必須載入並驗證 Policy；檔案缺失、SHA                     不代表已決定完整驗證順序、鎖定策略或所有錯誤欄位。
                                  TR-014,                       不符、格式錯誤或解析失敗時阻止正式 Run，且不得 fallback。           
                                  TR-015,                                                                                           
                                  TR-017,                                                                                           
                                  TR-019                                                                                            

  RP-08       SUMMARY-TRACEABLE   TR-016      DIRECT-SUPPORT    Preflight 失敗不建立正式 Run；另建 Preflight Failure                不足以單獨證明 TR-018 的完整欄位內容。
                                                                Record，且排除於 B7 Aggregate。                                     

  RP-09       SUMMARY-TRACEABLE   TR-018      PARTIAL-SUPPORT   Preflight Failure Record 獨立保存且 append-only。                   格式、路徑、備份與完整性細節仍 TBD。

  RP-10       SUMMARY-TRACEABLE   TR-018      PARTIAL-SUPPORT   Preflight Failure Record 使用獨立 `preflightFailureId`，與 `runId`  不足以證明 Record 的全部欄位或 Schema。
                                                                分離。                                                              

  RP-11       SUMMARY-TRACEABLE   TR-019      PARTIAL-SUPPORT   Failure Record 寫入失敗時，不得 fallback、不建立正式 Run；輸出      不代表已決定 stderr 格式或作業系統層級細節。
                                                                stderr 與 non-zero exit，且不得宣稱已保存。                         

  RP-12       SUMMARY-TRACEABLE   TR-020      PARTIAL-SUPPORT   使用 `recordSha256`；不使用 SQLite 作為該 Record                    Hash canonicalization 仍 TBD；不可推論其他資料層全面禁用 SQLite。
                                                                的權威來源，也不視為正式 Ledger。                                   

  RP-13       SUMMARY-TRACEABLE   TR-018      PARTIAL-SUPPORT   `occurredAt` 時間格式線索：UTC、毫秒精度、ISO 8601 `Z`；顯示時使用  不支持 Preflight Failure Record 其他欄位；本列不應被用來證明整個 TR-018。
                                                                Asia/Taipei。                                                       

  RP-14       SUMMARY-TRACEABLE   TR-021,     DIRECT-SUPPORT    Runner 區分 Execution Error 與 Check Verdict；中央 Retry Policy     不代表已定義所有錯誤 Enum。
                                  TR-022                        只處理符合條件且尚未產生正式 Verdict 的 Execution Error。           

  RP-15       SUMMARY-TRACEABLE   TR-022,     DIRECT-SUPPORT    Retry Eligibility 取決於是否已產生正式 Verdict，而非 Check          Ledger Recovery 的完整規則另由相關需求描述，不由本列單獨證明。
                                  TR-023                        是否開始；明確 FAIL 不可 Retry 覆寫；PASS 後 Ledger                 
                                                                寫入失敗不得重跑 Check。                                            

  RP-16       SUMMARY-TRACEABLE   TR-024,     DIRECT-SUPPORT    Verdict Generated 與 Check Event Persisted 必須區分；Verdict 在     不代表已決定事件 Schema 或寫入交易機制。
                                  TR-025                        Check 完成判斷並形成 PASS/FAIL 時成立，不以 Ledger 成功寫入為前提。 

  RP-17       SUMMARY-TRACEABLE   TR-026      DIRECT-SUPPORT    保留既有 Verdict，不重跑 Check；Ledger 寫入持續失敗時形成 Ledger    Ledger Recovery 的具體錯誤分類與預算由其他需求處理。
                                                                Integrity anomaly，Parent 不得 PASS。                               

  RP-18       SUMMARY-TRACEABLE   TR-004      PARTIAL-SUPPORT   Ledger Write Recovery 有中央 Allowlist 與逐錯誤預算。               不支持 TR-026 的 Integrity anomaly 主張；該主張應追溯 RP-17。

  RP-19       SUMMARY-TRACEABLE   TR-004      DIRECT-SUPPORT    Check Retry 與 Ledger Recovery 共用中央 Policy                      不代表兩者必須採用相同的實作模組或執行流程。
                                                                Registry／版本治理，但錯誤分類、Allowlist、預算分離。               

  RP-20       SUMMARY-TRACEABLE   TR-011,     PARTIAL-SUPPORT   Policy 可獨立更新；Registry 發布完整不可變 Bundle；Run              精確的版本組合、發布原子性及讀取實作仍需工程設計；若無原始問答，應保留摘要追溯標記。
                                  TR-012                        讀取一致的完整 Bundle，不得混用版本。                               

  RP-21       SUMMARY-TRACEABLE   TR-004      DIRECT-SUPPORT    Check Retry 與 Ledger Recovery                                      不支持 Runner 權限邊界 TR-005；不可由此推論 Runner 的完整權限模型。
                                                                使用分離的錯誤命名空間／Allowlist；同名錯誤可分別分類及設定預算。   
  ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

### 3.2 RP-22～RP-30：不建立逐號映射

  -----------------------------------------------------------------------------------------------------------------------------------------
  Source ID                      Evidence     TR ID            關係         可支持的最窄主張                         不可推論／限制
  ------------------------------ ------------ ---------------- ------------ ---------------------------------------- ----------------------
  RP-22～RP-30（未編號主題群）   PARTIAL /    TR-007～TR-020   NO-MAPPING   現有摘要僅保留以下主題線索：Release      不得依 RP-22～RP-30
                                 UNVERIFIED   中可能相關項目                compatibility、Runner                    的數字順序，推定每一
                                                                            support/compatibility、Policy Version    RP 對應某一主題或
                                                                            identity、SHA-256/Bundle Hash、central   TR。逐項對應維持
                                                                            Preflight、成功／失敗紀錄、append-only   UNVERIFIED。
                                                                            history、Hash/Run linkage。              

  -----------------------------------------------------------------------------------------------------------------------------------------

### 3.3 RP-31～RP-40

  --------------------------------------------------------------------------------------------------------------------------
  Source ID      Evidence    TR ID       關係              可支持的最窄主張           不可推論／限制
  -------------- ----------- ----------- ----------------- -------------------------- --------------------------------------
  RP-31          PARTIAL     TR-013,     PARTIAL-SUPPORT   Preflight TTL              TTL 數值、起算點、到期處理均 UNKNOWN。
                             TR-014                        是需處理的議題。           

  RP-32          PARTIAL     TR-015      PARTIAL-SUPPORT   必須確保經驗證的 Bundle    Locking、revalidation、atomicity
                                                           與正式 Run 實際使用的      等方案 UNKNOWN。
                                                           Bundle 一致（TOCTOU）。    

  RP-33～RP-34   PARTIAL     TR-027      PARTIAL-SUPPORT   Run Metadata Validation    必填欄位、驗證條件、失敗行為 UNKNOWN。
                                                           是需求主題。               

  RP-35          PARTIAL     TR-027      PARTIAL-SUPPORT   `PENDING_VALIDATION`       Entity ownership、進入／離開條件
                                                           是狀態線索。               UNKNOWN。

  RP-36          PARTIAL     TR-027      PARTIAL-SUPPORT   存在 Validation Record     Schema、不可變性與 Lifecycle UNKNOWN。
                                                           的需求線索。               

  RP-37          PARTIAL     TR-027,     PARTIAL-SUPPORT   Run Validity 與 Execution  完整 Enum 與狀態轉換 UNKNOWN。
                             TR-028                        Status 必須區分；保留      
                                                           `runValidity`。            

  RP-38          PARTIAL     TR-028,     PARTIAL-SUPPORT   主題應為 Validation        不得沿用舊矩陣錯誤主題；分類、例外及
                             TR-029                        Failure；需處理 Validation Incident 要求細節 UNKNOWN。
                                                           Failure 分類及例外。       

  RP-39          PARTIAL     TR-029      PARTIAL-SUPPORT   `validityIncidentStatus`   不足以支持完整 Schema、Enum 或
                                                           與原始 `runValidity`       Lifecycle。
                                                           分離。                     

  RP-40          PARTIAL     TR-030      DIRECT-SUPPORT    Incident closure           不代表永久禁止
                                                           不得自動將原始 INVALID     revalidation，也不代表新 Run 與舊 Run
                                                           改成 VALID。               的完整關係已定義。
  --------------------------------------------------------------------------------------------------------------------------

### 3.4 RP-41～RP-53：Adjacent Governance

  -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  Source ID      Evidence            TR ID       關係         可支持的最窄主張               不可推論／限制
  -------------- ------------------- ----------- ------------ ------------------------------ ----------------------------------------------------------------------------------
  RP-41          SUMMARY-TRACEABLE   ---         NO-MAPPING   Check 不自動重新判定；Incident 屬 P0-1 Adjacent Governance；Core SPEC 用語須分清 Check Verdict 與 Run Validity。
                                                              closure 不自動改變原始         
                                                              Check／Run Validity。          

  RP-42～RP-53   SUMMARY-TRACEABLE / ---         NO-MAPPING   主題摘要涵蓋 Run Validity      原始問題、選項及使用者逐項回答尚未完整恢復；不得將摘要當作逐項原始決策。此群維持
                 UNVERIFIED                                   Incident、Incident             P0-1 Adjacent Governance，不納入 Core SPEC 主體。
                                                              closure、new                   
                                                              evidence、Incident             
                                                              relationship、Incident         
                                                              Linkage、Linkage failure       
                                                              record、Correction             
                                                              Event、Correction              
                                                              Chain、depth/cycle/integrity   
                                                              anomaly。                      
  -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------

## 4. K/D 後續決策交叉檢查

  -------------------------------------------------------------------------------------------------------------------------------
  Cross-check ID    後續決策摘要         可交叉檢查的 TR                    關係與限制
  ----------------- -------------------- ---------------------------------- -----------------------------------------------------
  K-3 D-01          JSONL                TR-024～TR-026（視具體資料範圍）   CROSS-CHECK；不得反向視為原始 RP 決策。
                    為權威資料；SQLite                                      
                    為可重建索引                                            

  K-3 D-03          Waiver 為獨立        TR-023～TR-026（有限範圍）         CROSS-CHECK；Waiver 規則不等於 Retry 規則。
                    Event，保留原始 FAIL                                    

  K-3 D-06          `run_end` 寫入失敗   TR-026（有限範圍）                 CROSS-CHECK；不可推廣為所有寫入失敗的完整處理規則。
                    -\> non-zero exit                                       

  K-3 D-07          Ledger Integrity 非  TR-026                             CROSS-CHECK；與 RP-17 摘要方向一致，不取代 RP-17。
                    OK -\> Parent 不得                                      
                    PASS                                                    

  K-3 D-09          每個 Event fsync     ---                                CROSS-CHECK；屬後續持久化決策，非本矩陣 TR
                                                                            的直接證據。

  K-3 D-11          File-lock            TR-003, TR-006                     CROSS-CHECK；特例不得變成一般 Retry 預設值。
                    特例：最多額外 5                                        
                    次、500ms                                               

  K-3 D-16          Restart 建立新       ---                                CROSS-CHECK；不得推定為原始 Retry Policy 決策。
                    Run，並以                                               
                    previousRunId 關聯                                      

  K-4               Run、Child、Check    TR-021～TR-026（有限範圍）         CROSS-CHECK；不取代原始 RP 摘要。
                    Event、Waiver Event                                     
                    分離                                                    

  K-6               UTC 毫秒精度 ISO     TR-018（僅時間欄位）               CROSS-CHECK；不能支持 TR-018 其他欄位。
                    8601 Z；顯示                                            
                    Asia/Taipei                                             

  K-7               無 runId 的 legacy   TR-027～TR-031（有限範圍）         CROSS-CHECK；不構成完整 Validity Schema。
                    report 不推定                                           
                    validity                                                

  K-8               每個 Run 獨立        ---                                CROSS-CHECK；不自動對應 Retry TR。
                    Aggregate                                               

  K-11              External consumer    TR-007～TR-012（有限範圍）         CROSS-CHECK；需依原始範圍確認，不能視為原始 RP 決策。
                    compatibility                                           

  K-12A～G          後續重建的替代 Retry TR-021～TR-026（有限範圍）         REPLACEMENT CONTRACT / CROSS-CHECK；不是 2026-10-28
                    合約                                                    原始 Sprint Retry 合約，不得回填成原始 RP 證據。
  -------------------------------------------------------------------------------------------------------------------------------

## 5. TR → Engineering TBD / Acceptance Criteria：逐列關係

> 下表只列目前能合理建立的窄範圍候選關係。凡缺乏明確證據者標為
> UNVERIFIED；不得把同一群組內的所有 TR 與 TBD/AC 全部視為相依。

  ---------------------------------------------------------------------------------------------------------
  TR ID          TBD 關係       AC 關係        關係類型          說明／限制
  -------------- -------------- -------------- ----------------- ------------------------------------------
  TR-001         TBD-01         AC-01          PARTIAL-SUPPORT   中央 Allowlist
                                                                 治理結果；具體實作仍待工程設計。

  TR-002         TBD-01         AC-01          PARTIAL-SUPPORT   未列入／未知錯誤不得
                                                                 Retry；錯誤分類細節仍需明確化。

  TR-003         TBD-01         AC-01          PARTIAL-SUPPORT   每錯誤預算與間隔；D-11 特例不可一般化。

  TR-004         TBD-01         AC-01          PARTIAL-SUPPORT   Check Retry 與 Ledger Recovery
                                                                 分類及預算分離；不可混為單一預算。

  TR-005         UNVERIFIED     UNVERIFIED     UNVERIFIED        Runner authority boundary 的具體 TBD/AC
                                                                 對應尚無足夠逐列證據。

  TR-006         TBD-01         AC-01          PARTIAL-SUPPORT   D-11 file-lock 特例；TR-006 的來源
                                                                 Evidence Label `CONFIRMED-SUMMARY` 與
                                                                 Register §2.2 定義不一致，保留待釐清。

  TR-007         TBD-02         AC-02          PARTIAL-SUPPORT   Run 固定 Policy
                                                                 Version；不得推定完整版本選擇實作。

  TR-008         TBD-02         AC-02          PARTIAL-SUPPORT   Policy Version immutable。

  TR-009         TBD-02         AC-02          PARTIAL-SUPPORT   歷史版本可回復；保留期限等未知。

  TR-010         TBD-03         AC-03          PARTIAL-SUPPORT   Run 記錄 Policy Version ID 與
                                                                 SHA-256；Hash canonicalization
                                                                 僅限本需求相關範圍。

  TR-011         TBD-02, TBD-04 AC-02, AC-04   PARTIAL-SUPPORT   Policy 獨立更新與完整 Bundle 治理；兩項
                                                                 TBD 的具體責任仍需逐項核對。

  TR-012         TBD-04         AC-04          PARTIAL-SUPPORT   Run 讀取一致完整
                                                                 Bundle，不得混版；不推定發布原子性實作。

  TR-013         TBD-05         AC-05          PARTIAL-SUPPORT   Preflight 必須先於正式 Run。

  TR-014         TBD-05         AC-05          PARTIAL-SUPPORT   Preflight 驗證失敗阻止正式
                                                                 Run；詳細錯誤條件依需求登錄表。

  TR-015         TBD-05         AC-05          PARTIAL-SUPPORT   TOCTOU 要求；具體 locking/revalidation
                                                                 方案 UNKNOWN。

  TR-016         TBD-06         AC-06          PARTIAL-SUPPORT   Preflight 失敗不建立正式 Run，另建獨立
                                                                 Record。

  TR-017         TBD-05         AC-05          PARTIAL-SUPPORT   Preflight 不得
                                                                 fallback；不得擴大為未列明的 fallback
                                                                 禁止範圍。

  TR-018         TBD-06         AC-06          PARTIAL-SUPPORT   Record 欄位與獨立識別；時間格式可由
                                                                 RP-13/K-6
                                                                 交叉支持，但其他欄位仍需各自證據。

  TR-019         TBD-07         AC-07          PARTIAL-SUPPORT   Record
                                                                 寫入失敗的安全處理；不得聲稱已保存。

  TR-020         TBD-03, TBD-06 AC-03, AC-06   PARTIAL-SUPPORT   `recordSha256` 與 Record
                                                                 完整性；canonicalization 尚未決定。

  TR-021         TBD-01         AC-08          PARTIAL-SUPPORT   Execution Error 與 Check Verdict
                                                                 的區分；若 TBD-01
                                                                 不涵蓋此分類，需修正對應。

  TR-022         TBD-01         AC-08          PARTIAL-SUPPORT   Retry Eligibility 以正式 Verdict
                                                                 是否產生為準。

  TR-023         TBD-01         AC-09          PARTIAL-SUPPORT   明確 FAIL 不得被 Retry 覆寫。

  TR-024         UNVERIFIED     AC-10          PARTIAL-SUPPORT   Verdict Generated 與 Event Persisted
                                                                 分離；具體持久化設計不在此推定。

  TR-025         UNVERIFIED     AC-10          PARTIAL-SUPPORT   Verdict 成立不以 Ledger 寫入成功為前提。

  TR-026         TBD-01         AC-11          PARTIAL-SUPPORT   Ledger Recovery 與 Integrity
                                                                 anomaly；不得把 Preflight Failure Record
                                                                 TBD-08 套用至本列。

  TR-027         TBD-09         UNVERIFIED     PARTIAL-SUPPORT   Run Metadata Validation
                                                                 主題；詳細欄位與規則 UNKNOWN。

  TR-028         TBD-10         UNVERIFIED     PARTIAL-SUPPORT   Run Validity 與 Execution Status
                                                                 分離；完整 Enum/transition UNKNOWN。

  TR-029         TBD-11         UNVERIFIED     PARTIAL-SUPPORT   `validityIncidentStatus` 分離；完整
                                                                 Incident 狀態模型 UNKNOWN。

  TR-030         TBD-12         UNVERIFIED     PARTIAL-SUPPORT   Incident closure 不自動恢復原始
                                                                 INVALID；revalidation/new Run 關係
                                                                 UNKNOWN。

  TR-031         TBD-13, TBD-14 UNVERIFIED     UNVERIFIED        TR-031 原始狀態為 PARTIAL；不可升格為
                                                                 SUMMARY-TRACEABLE，也不可推定 TBD-13/14
                                                                 已完整覆蓋。
  ---------------------------------------------------------------------------------------------------------

### 5.1 TBD 範圍特別限制

-   TBD-03 Hash canonicalization：目前僅能窄化到 TR-010 與 TR-020 的
    Hash 相關需求；不得套用至所有 TR-013～TR-020。
-   TBD-08 Preflight Failure Record：只應在其定義範圍內對應 Preflight
    Failure Record 相關 TR；不得套用至 TR-021～TR-026 的
    Verdict/Persistence。
-   TBD-09～TBD-14：與 TR-027～TR-031 的逐列關係仍需核對 Register
    原文；本矩陣將未獲充分支持者保留為候選或 UNVERIFIED。
-   TBD-01：雖可能涵蓋 Retry Policy 核心實作，但不能因此自動宣稱所有
    Retry/Runner/Ledger TR 均由 TBD-01 完整解決。
-   E-01～E-09 是使用者確認的 Engineering TBD 分類；不得與技術登錄表
    TBD-01～TBD-15 混為同一編號系統。

## 6. G / E / RP 範圍邊界

  -----------------------------------------------------------------------------------------------------
  類別                    已確認範圍                           本矩陣處理方式
  ----------------------- ------------------------------------ ----------------------------------------
  G-01～G-12              P0-1 Core SPEC                       本矩陣不補造 G↔RP/TR
                          必須明確定義的治理規則               對應；缺少逐條來源時標 UNVERIFIED。

  E-01～E-09              Engineering TBD；Core SPEC           保留為獨立分類，不與 TBD-01～TBD-15
                          定義結果與限制，不指定完整實作方案   混用。

  RP-01～RP-40            Retry Policy 及其直接相關歷史需求    依第 3 節逐列追溯。

  RP-41～RP-53            P0-1 Adjacent Governance             不納入 Core SPEC
                                                               主體；原始問答缺失處保留摘要追溯狀態。
  -----------------------------------------------------------------------------------------------------

## 7. 未解事項與後續處理

  -----------------------------------------------------------------------------------------------
  Issue                   未解事項                       目前處理
  ----------------------- ------------------------------ ----------------------------------------
  TM-01                   RP-02                          已標明為摘要支持，不當作原始逐項映射。
                          原始映射與摘要需求映射的層級   

  TM-02                   RP-08 對 TR-018 的過度支持     已限縮至 TR-016；TR-018 由 RP-09/10/13
                                                         分別提供有限支持。

  TM-03                   RP-13 時間格式與 TR-018        已標為 PARTIAL-SUPPORT，只支持時間欄位。
                          完整欄位                       

  TM-04                   RP-18 對 TR-026 的錯配         已移除；TR-026 改由 RP-17 摘要支持。

  TM-05                   RP-21 對 TR-005 的錯配         已移除；RP-21 僅支持 TR-004
                                                         的錯誤命名空間／Allowlist 分離。

  TM-06                   RP-22～RP-30 逐號映射          不再逐號映射；保留未編號主題群。

  TM-07                   RP-38 主題錯誤                 更正為 Validation Failure；細節仍
                                                         PARTIAL/UNKNOWN。

  TM-08                   RP-39 支持範圍                 限縮為兩個欄位／概念分離，不宣稱完整
                                                         Schema/Enum/Lifecycle。

  TM-09                   RP-40 對 revalidation 的推論   限縮為 Incident closure 不自動恢復
                                                         INVALID。

  TM-10                   TR→TBD/AC 群組對應過粗         改為逐列候選關係；未支持處標
                                                         UNVERIFIED。

  TM-11                   TBD-03 範圍過廣                限縮 Hash canonicalization 至
                                                         TR-010/TR-020。

  TM-12                   TBD-08 誤套用                  不再對應 TR-021～TR-026。
                          Verdict/Persistence            

  TM-13                   TR-027～TR-031 與 TBD-09～14   改列逐項候選關係並保留 UNVERIFIED。

  TM-14                   K/D 與原始 RP 混層             K/D 全部標為 CROSS-CHECK。

  TM-15                   Evidence Label 不一致          保留 TR-006 `CONFIRMED-SUMMARY`
                                                         原標籤；待來源治理決定，不自行正規化。
  -----------------------------------------------------------------------------------------------

## 8. 核准前檢查清單

-   [ ] 確認 RP-01～RP-21 的摘要是否可由原始對話逐項回溯；未回溯前維持
    SUMMARY-TRACEABLE。
-   [ ] 逐列核對 Technical Requirements Register 中 TBD-01～TBD-15 與
    AC-01～AC-17 的正式定義，特別是 TBD-09～TBD-14。
-   [ ] 確認 TR-006 `CONFIRMED-SUMMARY` 是否為合法 Evidence Label，或屬
    Register 標籤定義遺漏。
-   [ ] 確認 TR-024～TR-026 是否需要獨立 Persistence TBD，而非沿用
    TBD-01。
-   [ ] 確認 RP-20 對 TR-011/TR-012 的摘要支持是否足夠。
-   [ ] 確認 G-01～G-12 與 TR/RP
    的正式追溯關係；未有原始證據前不建立映射。
-   [ ] 確認本矩陣僅作追溯草案，不代表使用者已核准需求或工程方案。

## 9. 版本紀錄

  --------------------------------------------------------------------------------
  版本                                變更
  ----------------------------------- --------------------------------------------
  v0.1                                原始 Source-to-Requirement Traceability
                                      Matrix；已發現多項錯配及群組映射過度推論。

  v0.2                                依 Consistency Audit v0.1 修正 RP→TR
                                      關係、取消 RP-22～RP-30 逐號推定、修正 RP-38
                                      主題、拆分 TR→TBD/AC
                                      逐列關係、保留未知與證據標籤不一致。
  --------------------------------------------------------------------------------

**文件狀態：WORKING DRAFT --- NOT APPROVED**
