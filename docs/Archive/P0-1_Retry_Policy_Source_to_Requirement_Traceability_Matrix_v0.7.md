# P0-1 Retry Policy｜Source-to-Requirement Traceability Matrix v0.7

-   文件性質：修正版工作草案（WORKING DRAFT）
-   狀態：未核准、未納入正式 Core SPEC、未修改原始 Library 文件或
    Repository
-   修訂目的：承接 v0.5 Traceability Integrity Review，修正
    RP-31／32／35／36、 TR-027、AC-15／17 的舊表殘留映射；本版以第 14
    節「v0.7 權威修正表」為準，該節對既有表格有衝突處具覆蓋效力。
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

> **歷史表格提示：** 本節保留 v0.3 原始追溯軌跡；與第 11 節 v0.5
> 權威修正表衝突時，以第 11 節為準。

### 3.1 RP-01～RP-21

  -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  Source   Evidence            TR ID     關係              可支持的最窄主張                                                    不可推論／限制
  ID                                                                                                                           
  -------- ------------------- --------- ----------------- ------------------------------------------------------------------- --------------------------------------------------------------------------------------
  RP-01    SUMMARY-TRACEABLE   TR-001,   PARTIAL-SUPPORT   Retry 授權由中央 Allowlist 控制；未列入或未知錯誤不得 Retry；Runner 不代表已決定所有程式介面或錯誤分類實作。
                               TR-002,                     不得擴張權限。                                                      
                               TR-005                                                                                          

  RP-02    SUMMARY-TRACEABLE   TR-001,   PARTIAL-SUPPORT   Allowlist 由中央治理；變更需工程審查並更新 Policy Version。         TR 編號對應是摘要內容的需求整理，不等同 RP-02 原始逐項映射；不可推論審查流程細節。
                               TR-005                                                                                          

  RP-03    SUMMARY-TRACEABLE   TR-003,   DIRECT-SUPPORT    每個可 Retry 錯誤需明確定義最大重試次數及間隔；缺少任一設定即不得   D-11 不得擴大為一般預設值。
                               TR-006                      Retry。D-11 是特例：初次執行之外最多額外 5 次、間隔 500ms。         

  RP-04    SUMMARY-TRACEABLE   TR-007    DIRECT-SUPPORT    Run 開始時固定使用的 Policy Version；同一 Run 中不得切換版本。      不代表已定義版本儲存或發布技術。

  RP-05    SUMMARY-TRACEABLE   TR-008,   PARTIAL-SUPPORT   Policy Version 不可變；歷史版本可回復；修改產生新版本。             不代表已決定版本保留期限或儲存格式。
                               TR-009                                                                                          

  RP-06    SUMMARY-TRACEABLE   TR-010    DIRECT-SUPPORT    Run 記錄 Policy Version ID 與內容 SHA-256。                         SHA-256 canonicalization 與儲存實作仍 TBD。

  RP-07    SUMMARY-TRACEABLE   TR-013,   PARTIAL-SUPPORT   正式 Run 前必須載入並驗證 Policy；檔案缺失、SHA                     不代表已決定完整驗證順序、鎖定策略或所有錯誤欄位。
                               TR-014,                     不符、格式錯誤或解析失敗時阻止正式 Run，且不得 fallback。           
                               TR-015,                                                                                         
                               TR-017,                                                                                         
                               TR-019                                                                                          

  RP-08    SUMMARY-TRACEABLE   TR-016    DIRECT-SUPPORT    Preflight 失敗不建立正式 Run；另建 Preflight Failure                不足以單獨證明 TR-018 的完整欄位內容。
                                                           Record，且排除於 B7 Aggregate。                                     

  RP-09    SUMMARY-TRACEABLE   TR-018    PARTIAL-SUPPORT   Preflight Failure Record 獨立保存且 append-only。                   格式、路徑、備份與完整性細節仍 TBD。

  RP-10    SUMMARY-TRACEABLE   TR-018    PARTIAL-SUPPORT   Preflight Failure Record 使用獨立 `preflightFailureId`，與 `runId`  不足以證明 Record 的全部欄位或 Schema。
                                                           分離。                                                              

  RP-11    SUMMARY-TRACEABLE   TR-019    PARTIAL-SUPPORT   Failure Record 寫入失敗時，不得 fallback、不建立正式 Run；輸出      不代表已決定 stderr 格式或作業系統層級細節。
                                                           stderr 與 non-zero exit，且不得宣稱已保存。                         

  RP-12    SUMMARY-TRACEABLE   TR-020    PARTIAL-SUPPORT   使用 `recordSha256`；不使用 SQLite 作為該 Record                    Hash canonicalization 仍 TBD；不可推論其他資料層全面禁用 SQLite。
                                                           的權威來源，也不視為正式 Ledger。                                   

  RP-13    SUMMARY-TRACEABLE   TR-018    PARTIAL-SUPPORT   `occurredAt` 時間格式線索：UTC、毫秒精度、ISO 8601 `Z`；顯示時使用  不支持 Preflight Failure Record 其他欄位；本列不應被用來證明整個 TR-018。
                                                           Asia/Taipei。                                                       

  RP-14    SUMMARY-TRACEABLE   TR-021,   DIRECT-SUPPORT    Runner 區分 Execution Error 與 Check Verdict；中央 Retry Policy     不代表已定義所有錯誤 Enum。
                               TR-022                      只處理符合條件且尚未產生正式 Verdict 的 Execution Error。           

  RP-15    SUMMARY-TRACEABLE   TR-022,   DIRECT-SUPPORT    Retry Eligibility 取決於是否已產生正式 Verdict，而非 Check          Ledger Recovery 的完整規則另由相關需求描述，不由本列單獨證明。
                               TR-023                      是否開始；明確 FAIL 不可 Retry 覆寫；PASS 後 Ledger                 
                                                           寫入失敗不得重跑 Check。                                            

  RP-16    SUMMARY-TRACEABLE   TR-024,   DIRECT-SUPPORT    Verdict Generated 與 Check Event Persisted 必須區分；Verdict 在     不代表已決定事件 Schema 或寫入交易機制。
                               TR-025                      Check 完成判斷並形成 PASS/FAIL 時成立，不以 Ledger 成功寫入為前提。 

  RP-17    SUMMARY-TRACEABLE   TR-026    DIRECT-SUPPORT    保留既有 Verdict，不重跑 Check；Ledger 寫入持續失敗時形成 Ledger    Ledger Recovery 的具體錯誤分類與預算由其他需求處理。
                                                           Integrity anomaly，Parent 不得 PASS。                               

  RP-18    SUMMARY-TRACEABLE   TR-004    PARTIAL-SUPPORT   Ledger Write Recovery 有中央 Allowlist 與逐錯誤預算。               不支持 TR-026 的 Integrity anomaly 主張；該主張應追溯 RP-17。

  RP-19    SUMMARY-TRACEABLE   TR-004    DIRECT-SUPPORT    Check Retry 與 Ledger Recovery 共用中央 Policy                      不代表兩者必須採用相同的實作模組或執行流程。
                                                           Registry／版本治理，但錯誤分類、Allowlist、預算分離。               

  RP-20    SUMMARY-TRACEABLE   TR-011,   PARTIAL-SUPPORT   Policy 可獨立更新；Registry 發布完整不可變 Bundle；Run              精確的版本組合、發布原子性及讀取實作仍需工程設計；若無原始問答，應保留摘要追溯標記。
                               TR-012                      讀取一致的完整 Bundle，不得混用版本。                               

  RP-21    SUMMARY-TRACEABLE   TR-004    DIRECT-SUPPORT    Check Retry 與 Ledger Recovery                                      不支持 Runner 權限邊界 TR-005；不可由此推論 Runner 的完整權限模型。
                                                           使用分離的錯誤命名空間／Allowlist；同名錯誤可分別分類及設定預算。   
  -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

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

> **歷史表格提示：** 本節 RP-33～RP-34、RP-38 的舊映射已由第 13
> 節撤銷；不得使用舊表中的 TR-027／TR-028／TR-029 對應。

  -------------------------------------------------------------------------------------------------------------------
  Source ID      Evidence   TR ID     關係              可支持的最窄主張           不可推論／限制
  -------------- ---------- --------- ----------------- -------------------------- ----------------------------------
  RP-31          PARTIAL    TR-013,   PARTIAL-SUPPORT   Preflight TTL              TTL 數值、起算點、到期處理均
                            TR-014                      是需處理的議題。           UNKNOWN。

  RP-32          PARTIAL    TR-015    PARTIAL-SUPPORT   必須確保經驗證的 Bundle    Locking、revalidation、atomicity
                                                        與正式 Run 實際使用的      等方案 UNKNOWN。
                                                        Bundle 一致（TOCTOU）。    

  RP-33～RP-34   PARTIAL    TR-027    SUPERSEDED        Run Metadata Validation 不 本列映射已撤銷；現有 TR-027
                                                        是需求主題。               足以支持此需求。

  RP-35          PARTIAL    TR-027    PARTIAL-SUPPORT   `PENDING_VALIDATION`       Entity ownership、進入／離開條件
                                                        是狀態線索。               UNKNOWN。

  RP-36          PARTIAL    TR-027    PARTIAL-SUPPORT   存在 Validation Record     Schema、不可變性與 Lifecycle
                                                        的需求線索。               UNKNOWN。

  RP-37          PARTIAL    TR-027,   PARTIAL-SUPPORT   Run Validity 與 Execution  完整 Enum 與狀態轉換 UNKNOWN。
                            TR-028                      Status 必須區分；保留      
                                                        `runValidity`。            

  RP-38          PARTIAL    TR-028,   SUPERSEDED        主題為 Validation          本列映射已撤銷；依第 13 節，無明確
                            TR-029                      Failure。 Failure          TR 對應。 Failure；需處理
                                                        分類及例外。               Validation Incident 要求細節
                                                                                   UNKNOWN。

  RP-39          PARTIAL    TR-029    PARTIAL-SUPPORT   `validityIncidentStatus`   不足以支持完整 Schema、Enum 或
                                                        與原始 `runValidity`       Lifecycle。
                                                        分離。                     

  RP-40          PARTIAL    TR-030    DIRECT-SUPPORT    Incident closure           不代表永久禁止
                                                        不得自動將原始 INVALID     revalidation，也不代表新 Run 與舊
                                                        改成 VALID。               Run 的完整關係已定義。
  -------------------------------------------------------------------------------------------------------------------

### 3.4 RP-41～RP-53：Adjacent Governance

  -----------------------------------------------------------------------------------------------------------------------------------------------------------------------
  Source ID      Evidence            TR ID 關係         可支持的最窄主張               不可推論／限制
  -------------- ------------------- ----- ------------ ------------------------------ ----------------------------------------------------------------------------------
  RP-41          SUMMARY-TRACEABLE   ---   NO-MAPPING   Check 不自動重新判定；Incident 屬 P0-1 Adjacent Governance；Core SPEC 用語須分清 Check Verdict 與 Run Validity。
                                                        closure 不自動改變原始         
                                                        Check／Run Validity。          

  RP-42～RP-53   SUMMARY-TRACEABLE / ---   NO-MAPPING   主題摘要涵蓋 Run Validity      原始問題、選項及使用者逐項回答尚未完整恢復；不得將摘要當作逐項原始決策。此群維持
                 UNVERIFIED                             Incident、Incident             P0-1 Adjacent Governance，不納入 Core SPEC 主體。
                                                        closure、new                   
                                                        evidence、Incident             
                                                        relationship、Incident         
                                                        Linkage、Linkage failure       
                                                        record、Correction             
                                                        Event、Correction              
                                                        Chain、depth/cycle/integrity   
                                                        anomaly。                      
  -----------------------------------------------------------------------------------------------------------------------------------------------------------------------

## 4. K/D 後續決策交叉檢查

  ---------------------------------------------------------------------------------------------------------------------------
  Cross-check   後續決策摘要         可交叉檢查的 TR                    關係與限制
  ID                                                                    
  ------------- -------------------- ---------------------------------- -----------------------------------------------------
  K-3 D-01      JSONL                TR-024～TR-026（視具體資料範圍）   CROSS-CHECK；不得反向視為原始 RP 決策。
                為權威資料；SQLite                                      
                為可重建索引                                            

  K-3 D-03      Waiver 為獨立        TR-023～TR-026（有限範圍）         CROSS-CHECK；Waiver 規則不等於 Retry 規則。
                Event，保留原始 FAIL                                    

  K-3 D-06      `run_end` 寫入失敗   TR-026（有限範圍）                 CROSS-CHECK；不可推廣為所有寫入失敗的完整處理規則。
                -\> non-zero exit                                       

  K-3 D-07      Ledger Integrity 非  TR-026                             CROSS-CHECK；與 RP-17 摘要方向一致，不取代 RP-17。
                OK -\> Parent 不得                                      
                PASS                                                    

  K-3 D-09      每個 Event fsync     ---                                CROSS-CHECK；屬後續持久化決策，非本矩陣 TR
                                                                        的直接證據。

  K-3 D-11      File-lock            TR-003, TR-006                     CROSS-CHECK；特例不得變成一般 Retry 預設值。
                特例：最多額外 5                                        
                次、500ms                                               

  K-3 D-16      Restart 建立新       ---                                CROSS-CHECK；不得推定為原始 Retry Policy 決策。
                Run，並以                                               
                previousRunId 關聯                                      

  K-4           Run、Child、Check    TR-021～TR-026（有限範圍）         CROSS-CHECK；不取代原始 RP 摘要。
                Event、Waiver Event                                     
                分離                                                    

  K-6           UTC 毫秒精度 ISO     TR-018（僅時間欄位）               CROSS-CHECK；不能支持 TR-018 其他欄位。
                8601 Z；顯示                                            
                Asia/Taipei                                             

  K-7           無 runId 的 legacy   TR-027～TR-031（有限範圍）         CROSS-CHECK；不構成完整 Validity Schema。
                report 不推定                                           
                validity                                                

  K-8           每個 Run 獨立        ---                                CROSS-CHECK；不自動對應 Retry TR。
                Aggregate                                               

  K-11          External consumer    TR-007～TR-012（有限範圍）         CROSS-CHECK；需依原始範圍確認，不能視為原始 RP 決策。
                compatibility                                           

  K-12A～G      後續重建的替代 Retry TR-021～TR-026（有限範圍）         REPLACEMENT CONTRACT / CROSS-CHECK；不是 2026-10-28
                合約                                                    原始 Sprint Retry 合約，不得回填成原始 RP 證據。
  ---------------------------------------------------------------------------------------------------------------------------

> **歷史表格提示：** 本節保留前版追溯內容；與第 11 節 v0.5
> 權威修正表衝突時，以第 11 節為準。

## 5. TR → Engineering TBD：依 Register 正式主題重新追溯

> **歷史表格提示：** 本節保留舊版追溯軌跡；TR-015、TR-027 等列若與第
> 12、14 節衝突，以權威修正表為準。

> TBD 編號與主題以 Technical Requirements and Engineering TBD Register
> v0.1 為準。以下是需求主題關聯，不代表該 TBD 已完整解決該
> TR。沒有明確依據者標示 `NO-EXPLICIT-TBD` 或 `UNVERIFIED`。

### 5.1 TBD 正式主題索引

  TBD ID   Register v0.1 正式主題
  -------- ----------------------------------
  TBD-01   Policy Registry 儲存
  TBD-02   Policy Bundle 發布
  TBD-03   SHA-256 canonicalization
  TBD-04   Runner 相容性
  TBD-05   Preflight TTL
  TBD-06   TOCTOU 防護
  TBD-07   Preflight 成功紀錄
  TBD-08   Preflight Failure Record
  TBD-09   `PENDING_VALIDATION` 狀態
  TBD-10   Validation Record
  TBD-11   Run Validity Enum
  TBD-12   Validity 狀態轉換
  TBD-13   Incident lifecycle
  TBD-14   INVALID 後重新驗證
  TBD-15   RP-41～RP-53 Adjacent Governance

### 5.2 TR → TBD 對應

  ------------------------------------------------------------------------------------------------------------------------
  TR ID    TBD ID               關係              最窄可支持的關聯／限制
  -------- -------------------- ----------------- ------------------------------------------------------------------------
  TR-001   NO-EXPLICIT-TBD      UNVERIFIED        中央 Allowlist 治理已是需求；TBD-01 是 Registry 儲存，不等於 Allowlist
                                                  治理方案。

  TR-002   NO-EXPLICIT-TBD      UNVERIFIED        未列入／未知錯誤不得 Retry；Register TBD
                                                  清單未明確列出此錯誤分類規則的獨立工程 TBD。

  TR-003   NO-EXPLICIT-TBD      UNVERIFIED        每錯誤 Retry Budget／Interval；不可因其屬 Policy 就直接指定 TBD-01。

  TR-004   TBD-01（候選）       PARTIAL-SUPPORT   中央 Registry 儲存可能涉及兩類
                                                  Policy，但兩類錯誤分類及預算分離不是儲存議題本身；具體關係待工程拆解。

  TR-005   TBD-04（候選）       PARTIAL-SUPPORT   Runner 不得擴大 Retry 權限；Runner 相容性可能涉及 Runner 能力邊界，但
                                                  Register 未證明兩者等同。

  TR-006   NO-EXPLICIT-TBD      UNVERIFIED        D-11 file-lock 特例的預算與間隔；TBD 清單未明確列出此特例的工程設計。

  TR-007   TBD-02（候選）       PARTIAL-SUPPORT   Run 固定 Policy Version 與 Bundle 發布版本可能相關；不可推定 TBD-02
                                                  已涵蓋 Run pinning 全部規則。

  TR-008   TBD-02（候選）       PARTIAL-SUPPORT   Policy Version immutable 與 Bundle
                                                  發布治理可能相關；完整版本不可變機制仍需核對。

  TR-009   TBD-02（候選）       PARTIAL-SUPPORT   歷史版本回復可能涉及 Bundle 發布／回滾；保留期限與復原機制不可推定。

  TR-010   TBD-03               PARTIAL-SUPPORT   Policy content SHA-256；canonicalization 是直接相關工程 TBD。

  TR-011   TBD-01,              PARTIAL-SUPPORT   Registry 儲存及完整 Bundle
           TBD-02（候選）                         發布均可能涉及；不得把此候選關係視為已確認的逐列分工。

  TR-012   TBD-01,              PARTIAL-SUPPORT   獨立更新、共享 Registry governance 與完整 Bundle 一致性可能涉及上述
           TBD-02（候選）                         TBD；不對應 Runner 相容性 TBD-04。

  TR-013   TBD-05（僅 TTL       PARTIAL-SUPPORT   Preflight 前置要求本身不等於 TTL；只有有效期限／到期行為涉及 TBD-05。
           子議題）                               

  TR-014   TBD-05（僅 TTL       PARTIAL-SUPPORT   Policy load/validation failure 阻止 Run；只有 TTL 到期判定涉及 TBD-05。
           子議題）                               

  TR-015   TBD-06（若此 TR 涵蓋 UNVERIFIED        v0.2 對 TR-015 的 RP 摘要同時涉及 Preflight no-fallback；TOCTOU
           TOCTOU）                               應獨立追溯，不能因同屬 Preflight 就視為已覆蓋。

  TR-016   TBD-08               PARTIAL-SUPPORT   Preflight Failure Record 的建立／獨立性涉及 TBD-08；但 TR-016
                                                  的「不建立正式 Run／排除 B7」不等於 Record 完整實作。

  TR-017   NO-EXPLICIT-TBD      UNVERIFIED        No-fallback 是行為要求；Register TBD 清單沒有可直接等同的專屬 TBD。

  TR-018   TBD-08               PARTIAL-SUPPORT   Preflight Failure Record 欄位與保存方式涉及 TBD-08；RP-13/K-6
                                                  只補充時間欄位線索，不證明完整 Schema。

  TR-019   TBD-08               PARTIAL-SUPPORT   Failure Record 寫入失敗處理與 Record 可靠性相關；不得錯配到
                                                  TBD-07（成功紀錄）。

  TR-020   TBD-03,              PARTIAL-SUPPORT   `recordSha256` canonicalization 涉及 TBD-03；Record 完整性可能涉及
           TBD-08（候選）                         TBD-08。TBD-06 TOCTOU 不適用於此列。

  TR-021   NO-EXPLICIT-TBD      UNVERIFIED        Execution Error 與 Check Verdict 分離是語意／分類要求；Register TBD
                                                  未明確列出專屬 TBD。

  TR-022   NO-EXPLICIT-TBD      UNVERIFIED        Retry Eligibility 依正式 Verdict 是否產生；不可硬配 Policy Registry 儲存
                                                  TBD-01。

  TR-023   NO-EXPLICIT-TBD      UNVERIFIED        明確 FAIL 不可被 Retry 覆寫；Register TBD 清單未列出專屬 TBD。

  TR-024   NO-EXPLICIT-TBD      UNVERIFIED        Verdict Generated 與 Event Persisted 分離；Register 未提供明確獨立
                                                  Persistence TBD。

  TR-025   NO-EXPLICIT-TBD      UNVERIFIED        Verdict 成立不依賴 Ledger 寫入成功；不可套用 Preflight Failure Record
                                                  TBD-08。

  TR-026   NO-EXPLICIT-TBD      UNVERIFIED        Ledger Recovery 耗盡與 Integrity anomaly；TBD-01、TBD-08
                                                  均非此需求的明確對應。

  TR-027   TBD-09,              PARTIAL-SUPPORT   只有 `PENDING_VALIDATION` 子議題涉及 TBD-09；Validation Record
           TBD-10（局部候選）                     子議題涉及 TBD-10。不可將整列 Run Metadata Validation 等同其中任一 TBD。

  TR-028   TBD-11, TBD-12       PARTIAL-SUPPORT   `runValidity` 的值域涉及 TBD-11；狀態轉換涉及 TBD-12。

  TR-029   TBD-13（候選）       PARTIAL-SUPPORT   `validityIncidentStatus` 與 Incident lifecycle 可能相關；完整狀態模型仍
                                                  UNKNOWN。

  TR-030   TBD-13,              PARTIAL-SUPPORT   Incident closure 不自動恢復 INVALID 涉及 TBD-13；是否可重新驗證及新 Run
           TBD-14（分開處理）                     關係涉及 TBD-14，尚未定案。

  TR-031   NO-EXPLICIT-TBD      UNVERIFIED        Run 完成不代表 Run Validity；不可只因位於 Validity 區段就配對 Incident
                                                  lifecycle 或 revalidation TBD。
  ------------------------------------------------------------------------------------------------------------------------

### 5.3 TBD 對應邊界

-   TBD-01 是 Policy Registry 儲存，不是所有 Retry 行為的通用 TBD。
-   TBD-02 是 Policy Bundle 發布，不自動涵蓋所有版本
    pinning、歷史回復與更新治理細節。
-   TBD-03 僅處理 SHA-256 canonicalization；可涉及 TR-010 與 TR-020 的
    Hash 部分。
-   TBD-04 是 Runner 相容性，不等於 Runner 權限治理。
-   TBD-05 是 Preflight TTL，不等於所有 Preflight 驗證。
-   TBD-06 是 TOCTOU 防護，不等於 Preflight Failure Record。
-   TBD-07 是 Preflight 成功紀錄；不得用來支持 Failure Record 寫入失敗。
-   TBD-08 是 Preflight Failure Record；不得套用到 TR-021～TR-026 的
    Verdict/Persistence。
-   TBD-09～TBD-14 必須依正式主題逐項核對，不得按 TR 編號順序配對。
-   TBD-15 對應 RP-41～RP-53 Adjacent Governance，不得混入 RP-01～RP-40
    Core Retry 主體。
-   若需求沒有明確工程 TBD，使用 `NO-EXPLICIT-TBD`；不自行新增 TBD
    編號。

> **歷史表格提示：** 本節保留前版追溯內容；與第 11 節 v0.5
> 權威修正表衝突時，以第 11 節為準。

## 6. TR → Acceptance Criteria：依 Register 原始 AC 編號追溯

> **歷史表格提示：** AC-14、AC-16 的舊候選 TR 已由第 13 節撤銷，應視為
> UNMAPPED-AC。

> AC ID 與情境以 Technical Requirements and Engineering TBD Register
> v0.1 為準。下表是候選追溯，不代表所有 AC
> 都已具備完整、已核准的驗收條件。

  ------------------------------------------------------------------------------------------------------------------------------------------
  AC ID   Register v0.1          優先候選 TR      關係              限制／待確認
          原始驗收情境                                              
  ------- ---------------------- ---------------- ----------------- ------------------------------------------------------------------------
  AC-01   Policy 缺檔            TR-013, TR-014   PARTIAL-SUPPORT   驗證缺檔阻止正式 Run；不得擴張成所有 Preflight failure 情境。

  AC-02   Policy SHA 不符        TR-010, TR-014   PARTIAL-SUPPORT   TR-010 是 Run 記錄 Policy ID/Hash；TR-014 是 Preflight
                                                                    驗證。兩者角色不同，驗收需明確分開。

  AC-03   Policy 格式／解析錯誤  TR-014           PARTIAL-SUPPORT   驗證格式／解析錯誤阻止正式 Run。

  AC-04   錯誤不在 Allowlist     TR-001, TR-002   PARTIAL-SUPPORT   驗證非 Allowlist 錯誤不 Retry。

  AC-05   未知錯誤               TR-002           DIRECT-SUPPORT    未知錯誤預設不可 Retry。

  AC-06   可 Retry 錯誤缺少      TR-003           DIRECT-SUPPORT    缺少明確 Retry Budget 時不得 Retry。
          Budget                                                    

  AC-07   Runner 嘗試擴大 Retry  TR-005           DIRECT-SUPPORT    Runner 不得擴張中央 Policy 授權。
          權限                                                      

  AC-08   Check 已產生 FAIL      TR-023           DIRECT-SUPPORT    不得 Retry 覆寫明確 FAIL。

  AC-09   Check Verdict 已產生但 TR-024, TR-025   PARTIAL-SUPPORT   不重跑 Check，進入獨立 Persistence Recovery；具體 Recovery 行為需與
          Ledger write 失敗                                         TR-026 分開驗證。

  AC-10   Ledger Recovery 耗盡   TR-026           DIRECT-SUPPORT    保留 Integrity anomaly；Parent 不得 PASS。

  AC-11   Preflight Failure      TR-019           DIRECT-SUPPORT    不啟動正式 Run；stderr；nonzero exit；不得宣稱已保存。
          Record 寫入失敗                                           

  AC-12   Incident 關閉          TR-030           PARTIAL-SUPPORT   不得自動改寫原始 `runValidity`；不代表已定義完整 Incident lifecycle。

  AC-13   INVALID 嘗試直接轉     TR-028,          PARTIAL-SUPPORT   驗證禁止直接／自動轉換；不得擴大成永久禁止一切重新驗證。
          VALID                  TR-030（候選）                     

  AC-14   TTL 到期               無明確 TR        UNMAPPED-AC       TTL
                                                                    數值、起算點、到期行為未定；須先恢復明確需求，不可寫成已核准預期結果。

  AC-15   TOCTOU 條件發生        無明確 TR        UNMAPPED-AC       TBD-06 有 TOCTOU 主題，但無明確 TR；GAP-02。

  AC-16   `PENDING_VALIDATION`   無明確 TR        UNMAPPED-AC       狀態進入／離開條件未恢復；不可自行指定合法轉換。
          轉換                                                      

  AC-17   Validation Record 缺失 無明確 TR        UNMAPPED-AC       TBD-10 有 Validation Record 主題，但無明確 TR 覆蓋缺失情境；GAP-04。
  ------------------------------------------------------------------------------------------------------------------------------------------

### 6.1 AC 追溯使用規則

1.  AC 編號及情境不得重新排序或重新命名。
2.  一個 AC 可以驗證多個 TR 的局部主張，但必須清楚標示每個 TR
    的驗證範圍。
3.  AC-14～AC-17 的未定義行為保持
    UNKNOWN；不得把測試情境寫成已核准規格。
4.  若 AC 沒有明確 TR 覆蓋，應標示 `UNMAPPED-AC` 或
    `REQUIREMENT-COVERAGE-GAP`，不得硬配既有 TR。
5.  TBD 是工程待決主題，AC 是驗收情境；兩者不可互相替代。

## 7. G / E / RP 範圍邊界

  --------------------------------------------------------------------------------------------
  類別           已確認範圍                           本矩陣處理方式
  -------------- ------------------------------------ ----------------------------------------
  G-01～G-12     P0-1 Core SPEC                       本矩陣不補造 G↔RP/TR
                 必須明確定義的治理規則               對應；缺少逐條來源時標 UNVERIFIED。

  E-01～E-09     Engineering TBD；Core SPEC           保留為獨立分類，不與 TBD-01～TBD-15
                 定義結果與限制，不指定完整實作方案   混用。

  RP-01～RP-40   Retry Policy 及其直接相關歷史需求    依第 3 節逐列追溯。

  RP-41～RP-53   P0-1 Adjacent Governance             不納入 Core SPEC
                                                      主體；原始問答缺失處保留摘要追溯狀態。
  --------------------------------------------------------------------------------------------

## 8. 未解事項與後續處理

  -------------------------------------------------------------------------------
  Issue   未解事項                       目前處理
  ------- ------------------------------ ----------------------------------------
  TM-01   RP-02                          已標明為摘要支持，不當作原始逐項映射。
          原始映射與摘要需求映射的層級   

  TM-02   RP-08 對 TR-018 的過度支持     已限縮至 TR-016；TR-018 由 RP-09/10/13
                                         分別提供有限支持。

  TM-03   RP-13 時間格式與 TR-018        已標為 PARTIAL-SUPPORT，只支持時間欄位。
          完整欄位                       

  TM-04   RP-18 對 TR-026 的錯配         已移除；TR-026 改由 RP-17 摘要支持。

  TM-05   RP-21 對 TR-005 的錯配         已移除；RP-21 僅支持 TR-004
                                         的錯誤命名空間／Allowlist 分離。

  TM-06   RP-22～RP-30 逐號映射          不再逐號映射；保留未編號主題群。

  TM-07   RP-38 主題錯誤                 更正為 Validation Failure；細節仍
                                         PARTIAL/UNKNOWN。

  TM-08   RP-39 支持範圍                 限縮為兩個欄位／概念分離，不宣稱完整
                                         Schema/Enum/Lifecycle。

  TM-09   RP-40 對 revalidation 的推論   限縮為 Incident closure 不自動恢復
                                         INVALID。

  TM-10   TR→TBD/AC 群組對應過粗         改為逐列候選關係；未支持處標
                                         UNVERIFIED。

  TM-11   TBD-03 範圍過廣                限縮 Hash canonicalization 至
                                         TR-010/TR-020。

  TM-12   TBD-08 誤套用                  不再對應 TR-021～TR-026。
          Verdict/Persistence            

  TM-13   TR-027～TR-031 與 TBD-09～14   改列逐項候選關係並保留 UNVERIFIED。

  TM-14   K/D 與原始 RP 混層             K/D 全部標為 CROSS-CHECK。

  TM-15   Evidence Label 不一致          保留 TR-006 `CONFIRMED-SUMMARY`
                                         原標籤；待來源治理決定，不自行正規化。

  v0.6    依 Traceabilit AC-14、AC-16；  y Integrity Review 修正
                                         RP-33～34、RP-38、 仍發現舊表殘留映射。

  v0.7    依最終交叉稽核 AC-15／17 舊表  修正 RP-31／32／35／36、TR-015／027、
                                         殘留映射，並更新權威修正表與版本引用。
  -------------------------------------------------------------------------------

## 9. 核准前檢查清單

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

## 10. 版本紀錄

  ----------------------------------------------------------------------
  版本                    變更
  ----------------------- ----------------------------------------------
  v0.1                    原始 Source-to-Requirement Traceability
                          Matrix；後續發現多項錯配及群組映射過度推論。

  v0.2                    依第一輪 Consistency Audit 修正 RP→TR
                          關係、取消 RP-22～RP-30 逐號推定、修正 RP-38
                          主題，並將 TR→TBD／AC 改為逐列追溯。

  v0.3                    依 Technical Requirements Register v0.1 重建
                          TBD-01～TBD-15 與 AC-01～AC-17
                          的正式編號／主題關係。

  v0.4                    依第二輪稽核修正 RP-07／RP-16／RP-31／RP-32
                          映射、移除 TOCTOU 錯配、修正
                          AC-02／AC-15／AC-17，並登錄 GAP-01～GAP-06。

  v0.5                    依第三輪稽核修正版本紀錄與章節編號；限縮
                          RP-38、RP-15 及 TR-027
                          的追溯關係；標示舊表失效範圍。

  v0.6                    依 Traceability Integrity Review 修正
                          RP-33～34、RP-38、AC-14、AC-16
                          的錯誤映射；仍發現舊表殘留映射.

  v0.7                    依最終交叉稽核修正
                          RP-31／32／35／36、TR-015／027、AC-15／17
                          舊表殘留映射，並更新權威修正表與版本引用.
  ----------------------------------------------------------------------

## 11. v0.4 權威修正表（歷史修正，供稽核追溯）

本節是 v0.4 本次修訂的正式勘誤。若第 3～6 節的舊表列與本節不同，
**一律以本節為準**。舊表保留是為了讓修訂軌跡可稽核，不代表舊映射仍有效。

### 11.1 RP → TR 權威修正

  ------------------------------------------------------------------------------------------
  Source         v0.4 TR 關係             關係              可支持範圍與限制
  -------------- ------------------------ ----------------- --------------------------------
  RP-07          TR-013、TR-014、TR-015   PARTIAL-SUPPORT   支持正式 Run 前載入／驗證
                                                            Policy、Preflight 失敗阻止
                                                            Run、不得 fallback。**不支持**
                                                            TR-017 的獨立 UUID，也不支持
                                                            TR-019 的 Failure Record
                                                            寫入失敗處理。

  RP-10          TR-017                   PARTIAL-SUPPORT   支持獨立
                                                            `preflightFailureId`，與 `runId`
                                                            分離；不支持完整 Record Schema。

  RP-11          TR-019                   PARTIAL-SUPPORT   支持 Failure Record
                                                            寫入失敗時不得啟動正式
                                                            Run、stderr、non-zero
                                                            exit，且不得宣稱已保存。

  RP-15          TR-022、TR-023、TR-025   DIRECT-SUPPORT    支持 Retry eligibility
                                                            取決於正式 Verdict
                                                            是否已產生、明確 FAIL
                                                            不得覆寫，以及 PASS 後 Ledger
                                                            write failure 不得重跑 Check。

  RP-16          TR-024                   DIRECT-SUPPORT    支持 Verdict Generated 與 Check
                                                            Event Persisted 分離，以及
                                                            Verdict 形成不以 Ledger
                                                            成功寫入為前提；不單獨支持
                                                            Recovery 不重跑 Check。

  RP-31          無明確 TR                NO-MAPPING        主題為 Preflight
                                                            TTL；TR-013／014 沒有 TTL
                                                            數值、起算點、到期條件或例外。

  RP-32          無明確 TR                NO-MAPPING        主題為 TOCTOU；不得映射至
                                                            TR-015，因 TR-015 是
                                                            no-fallback。

  RP-33～RP-34   無明確 TR                NO-MAPPING        Run Metadata Validation
                                                            是歷史主題線索； TR-027 僅定義
                                                            Run Validity 與 Execution Status
                                                            分離，不能支持 Metadata
                                                            Validation。

  RP-35          無明確 TR                NO-MAPPING        `PENDING_VALIDATION`
                                                            是狀態線索；TR-027 僅要求 Run
                                                            Validity 與 Execution Status
                                                            分離，沒有明列該狀態。

  RP-36          無明確 TR                NO-MAPPING        Validation Record
                                                            是摘要線索；現有 TR
                                                            未明確定義其需求與缺失行為。

  RP-37          TR-027、TR-028           PARTIAL-SUPPORT   支持 Run Validity 與 Execution
                                                            Status 分離及保留
                                                            `runValidity`；完整 Enum／轉換
                                                            UNKNOWN。

  RP-38          無明確 TR                NO-MAPPING        主題為 Validation Failure；現有
                                                            TR-027～ TR-031
                                                            均無法明確支持其分類、例外與
                                                            Incident 要求。不得硬配
                                                            TR-028／029／031。

  RP-39          TR-029（局部）           PARTIAL-SUPPORT   只支持 `validityIncidentStatus`
                                                            與原始 `runValidity`
                                                            分離，不支持完整
                                                            Schema／Enum／Lifecycle。

  RP-40          TR-030                   DIRECT-SUPPORT    Incident closure 不得自動將原始
                                                            INVALID 改成 VALID；重新驗證與新
                                                            Run 關係仍 UNKNOWN。
  ------------------------------------------------------------------------------------------

### 11.2 TR → TBD 權威修正

  ------------------------------------------------------------------------------------------------------------------
  TR                         v0.4 TBD 關係            關係                限制
  -------------------------- ------------------------ ------------------- ------------------------------------------
  TR-015                     NO-EXPLICIT-TBD          NO-MAPPING          TR-015 是 no-fallback；不得映射
                                                                          TBD-06（TOCTOU）。

  TR-027                     TBD-09／TBD-10           POTENTIAL-RELATED / TR-027 原文只要求 Run Validity 與
                             僅為主題線索             UNVERIFIED          Execution Status
                                                                          分離；`PENDING_VALIDATION` 與 Validation
                                                                          Record 並非其明列子需求。

  TR-028                     TBD-11／TBD-12           PARTIAL /           保留 `runValidity` 與
                                                      UNVERIFIED          Enum／狀態轉換議題有關，但 TR-028
                                                                          未完整規定值域、初始值或轉換規則。

  TR-029                     TBD-13（局部）           PARTIAL-SUPPORT     只涉及另設
                                                                          `validityIncidentStatus`；不代表完整
                                                                          Incident lifecycle 已被覆蓋。

  TR-030                     TBD-13（局部）；TBD-14   PARTIAL-SUPPORT     Incident closure 不自動恢復
                             未驗證                                       INVALID；重新驗證及新 Run 關係仍 UNKNOWN。

  其他沒有明確需求對應的列   NO-EXPLICIT-TBD          NO-MAPPING          不得因同屬某一章節或編號相鄰而建立映射。
  ------------------------------------------------------------------------------------------------------------------

### 11.3 AC → TR 權威修正

  ------------------------------------------------------------------------------------------------
  AC           v0.4 TR 關係             關係                       限制
  ------------ ------------------------ -------------------------- -------------------------------
  AC-02 Policy TR-013、TR-014；TR-010   PARTIAL-SUPPORT            TR-013／014 支持 Preflight
  SHA 不符     僅為 Hash metadata                                  驗證及失敗阻止 Run；TR-010 記錄
               輔助參照                                            Run 的 Policy Version
                                                                   ID／SHA-256，不等於 SHA
                                                                   驗證／拒絕行為。

  AC-15 TOCTOU UNMAPPED-AC              REQUIREMENT-COVERAGE-GAP   TBD-06 有 TOCTOU
  條件發生                                                         主題，但沒有明確 TR；TR-015 是
                                                                   no-fallback，不可作候選映射。

  AC-17        UNMAPPED-AC              REQUIREMENT-COVERAGE-GAP   TBD-10 有 Validation Record
  Validation                                                       主題，但 TR-027～TR-031
  Record 缺失                                                      沒有明確涵蓋 Record
                                                                   缺失情境；不得以 TR-027 代替。
  ------------------------------------------------------------------------------------------------

其他 AC 關係維持 v0.3 原表，除非後續稽核提出有來源支持的修正。

### 11.4 Register 需求覆蓋缺口（GAP-01～GAP-06）

  ---------------------------------------------------------------------------------------------------------------------
  Gap ID   Register 主題                 現有 TR 覆蓋          判定
  -------- ----------------------------- --------------------- --------------------------------------------------------
  GAP-01   TBD-05 Preflight TTL／AC-14   TR-013～TR-015 僅涵蓋 沒有明確 TTL TR；UNKNOWN。
                                         Preflight、失敗阻止   
                                         Run、no-fallback      

  GAP-02   TBD-06 TOCTOU／AC-15          TR-015 是 no-fallback 沒有明確 TOCTOU TR；UNKNOWN。

  GAP-03   TBD-09                        TR-027 僅要求 Run     缺少狀態所屬實體及轉換需求；UNKNOWN。
           `PENDING_VALIDATION`／AC-16   Validity 與 Execution 
                                         Status 分離           

  GAP-04   TBD-10 Validation             TR-027～TR-031        缺少明確 TR；UNKNOWN。
           Record／AC-17                 沒有明確寫出          
                                         Validation Record     
                                         缺失行為              

  GAP-05   TBD-04 Runner compatibility   TR-005 是 Runner      權限邊界不等於版本相容性；缺少相容矩陣／最低版本等明確
                                         不得擴大 Retry 權限   TR。

  GAP-06   TBD-07 Preflight success      TR-013～TR-020        是否需要成功紀錄及其欄位，尚無明確 TR。
           record                        主要涵蓋 Preflight 與 
                                         Failure Record        
  ---------------------------------------------------------------------------------------------------------------------

GAP-01～GAP-06 是 Register 的需求覆蓋缺口，不代表已核准新增需求。
不得自行新增 TR、補出使用者決策或替 UNKNOWN 寫入預期結果。

### 11.5 Evidence Label 分層

Technical Requirements Register §2.2 的正式 Evidence Label 為：
`CONFIRMED-SCOPE`、`SUMMARY-TRACEABLE`、`PARTIAL`、`UNKNOWN`、
`ENGINEERING-TBD`、`NOT-AUTHORIZED`。

本矩陣的 `ORIGINAL-DECISION`、`CROSS-CHECK`、`UNVERIFIED` 等是矩陣
自己的來源／關係分類，不得用來覆寫 Register 原標籤。TR-006 的
`CONFIRMED-SUMMARY` 不在 Register §2.2 清單內；保留原文並列為標籤
治理問題，不自行正規化。

### 11.6 本版核准前檢查

-   [ ] RP-07／RP-16／RP-31／RP-32 的支持範圍已依 10.1 修正。
-   [ ] TR-015 不再映射至 TBD-06。
-   [ ] AC-02／AC-15／AC-17 已依 10.3 限縮。
-   [ ] GAP-01～GAP-06 均維持待確認，不自動轉成新 TR 或新決策。
-   [ ] G-01～G-12 與 RP／TR
    的正式映射仍未獲原始逐項證據前，不建立推定關係。
-   [ ] TR-006 `CONFIRMED-SUMMARY` 標籤問題仍待來源治理確認。
-   [ ] 本矩陣仍是追溯草案，不代表使用者已核准需求或工程方案。

## 12. v0.5 權威修正表（歷史修正；由 v0.6 第 13 節進一步覆蓋）

本節為 v0.5 歷史修正紀錄，僅供版本追溯；本節與 v0.6 第 13 節衝突時，
以第 13 節為準。

### 12.1 RP-38 → TR 修正

  ----------------------------------------------------------------------
  Source   v0.5 TR 關係     關係        支持範圍與限制
  -------- ---------------- ----------- --------------------------------
  RP-38    NO-EXPLICIT-TR N O-MAPPING   史摘要主題為 Validation
                            歷          Failure；Register 的
                                        TR-027～TR-031
                                        均沒有明確支持此分類、例外及
                                        Incident 要求。TR-031 正式主題是
                                        Run Execution 完成不得推定 Run
                                        Validity 有效，並非 Validation
                                        Failure。

  ----------------------------------------------------------------------

### 12.2 RP-15 → TR-025 支持範圍修正

  ----------------------------------------------------------------------------------------------------
  Source   v0.5 TR 關係     關係              支持範圍與限制
  -------- ---------------- ----------------- --------------------------------------------------------
  RP-15    TR-025（局部）   PARTIAL-SUPPORT   僅支持「Verdict 已產生後，Ledger write failure 不得重跑
                                              Check」這一主張；不得由 RP-15 推論完整 Ledger Recovery
                                              流程、錯誤分類、Budget 或 Integrity anomaly。其他
                                              Persistence 要求應分別追溯
                                              RP-16／RP-17／RP-18／RP-19，並以各列最窄支持範圍為準。

  ----------------------------------------------------------------------------------------------------

### 12.3 TR-027 → TBD-09／TBD-10 修正

  --------------------------------------------------------------------------------
  TR       v0.5 TBD 關係     關係         限制
  -------- ----------------- ------------ ----------------------------------------
  TR-027   NO-EXPLICIT-TBD   NO-MAPPING   TR-027 只要求 Run Validity 與 Execution
                                          Status
                                          分離。`PENDING_VALIDATION`（TBD-09）與
                                          Validation Record（TBD-10）是
                                          RP-35／RP-36 的摘要主題線索，不是 TR-027
                                          明列需求。GAP-03／GAP-04 維持開放。

  --------------------------------------------------------------------------------

### 12.4 Register 需求覆蓋缺口維持

GAP-01～GAP-06 全數保留。不得因 v0.5 修正矩陣而將任何 Gap 自動轉成新
TR、 使用者決策或已核准驗收結果。

### 12.5 v0.5 核准前檢查補充

-   [ ] 版本紀錄 v0.1～v0.5 各自獨立列示。
-   [ ] 章節編號唯一且內文引用一致。
-   [ ] RP-38 不再確定映射至 TR-028／TR-029；TR-031 僅保留
    PARTIAL／UNVERIFIED 線索。
-   [ ] RP-15→TR-025 僅標 PARTIAL-SUPPORT。
-   [ ] TR-027 不再映射 TBD-09／TBD-10；GAP-03／GAP-04 保持開放。
-   [ ] 第 3、5、6 節均已標示歷史表格與第 11、12
    節權威修正表的優先關係。
-   [ ] 本矩陣仍未被視為正式核准 SPEC 或實作授權。

## 13. v0.6 權威修正表（覆蓋前述舊表中衝突的列）

本節依 v0.5 Traceability Integrity Review 修正 TI-01～TI-06。
本節優先於第 3、6、11、12 節中任何相衝突的歷史列。

### 13.1 RP-33～RP-34 → TR

  -------------------------------------------------------------------------------------
  Source         v0.6 TR 關係     關係         最窄支持範圍與限制
  -------------- ---------------- ------------ ----------------------------------------
  RP-33～RP-34   NO-EXPLICIT-TR   NO-MAPPING   歷史主題為 Run Metadata
                                               Validation。TR-027 正式要求是 Run
                                               Validity 與 Execution Status
                                               分離，不能支持 Metadata
                                               欄位、驗證條件或失敗處理。相關細節維持
                                               UNKNOWN。

  -------------------------------------------------------------------------------------

### 13.2 RP-38 → TR

  ----------------------------------------------------------------------------
  Source    v0.6 TR 關係     關係         最窄支持範圍與限制
  --------- ---------------- ------------ ------------------------------------
  RP-38     NO-EXPLICIT-TR   NO-MAPPING   歷史摘要主題為 Validation
                                          Failure。TR-027～TR-031
                                          均無明確條文支持其完整分類、例外或
                                          Incident 要求。尤其 TR-031 是「Run
                                          Execution 完成不得推定 Run Validity
                                          有效」，不是 Validation
                                          Failure。不得映射 TR-028、TR-029 或
                                          TR-031。

  ----------------------------------------------------------------------------

### 13.3 AC-14、AC-16 → TR

  -------------------------------------------------------------------------------------------------------------------
  AC      Register 原始情境      v0.6 TR 關係     關係                       對應缺口
  ------- ---------------------- ---------------- -------------------------- ----------------------------------------
  AC-14   TTL 到期               NO-EXPLICIT-TR   UNMAPPED-AC /              TBD-05 是 Preflight TTL 工程議題，但現有
                                                  REQUIREMENT-COVERAGE-GAP   TR-013～TR-015 未定義 TTL
                                                                             數值、起算點、到期條件或例外；GAP-01。

  AC-16   `PENDING_VALIDATION`   NO-EXPLICIT-TR   UNMAPPED-AC /              TBD-09 是狀態議題，但 TR-027 僅要求 Run
          轉換                                    REQUIREMENT-COVERAGE-GAP   Validity 與 Execution Status
                                                                             分離，未定義此狀態及其轉換；GAP-03。
  -------------------------------------------------------------------------------------------------------------------

### 13.4 既有缺口一致性

-   GAP-01 與 AC-14 維持一致；不得把 TBD-05 當成已有 TR。
-   GAP-02 與 AC-15 維持一致；不得把 TR-015 no-fallback 當成 TOCTOU
    要求。
-   GAP-03 與 AC-16 維持一致；不得把 TR-027 當成 `PENDING_VALIDATION`
    狀態規格。
-   GAP-04 與 AC-17 維持一致；不得把 TBD-10 當成已有 Validation Record
    缺失處理 TR。
-   RP-33～RP-34、RP-38 的主題線索不得自動轉成需求或新增 TR。

### 13.5 v0.6 核准前檢查補充

-   [ ] RP-33～RP-34 不再映射 TR-027。
-   [ ] RP-38 不映射 TR-028、TR-029 或 TR-031。
-   [ ] TR-031 的正式主題維持「Run Execution 完成不得推定 Run Validity
    有效」。
-   [ ] AC-14 明確列為 UNMAPPED-AC，且與 GAP-01 一致。
-   [ ] AC-16 明確列為 UNMAPPED-AC，且與 GAP-03 一致。
-   [ ] 第 3、6、11、12 節中已被覆蓋的列均明確標示 SUPERSEDED
    或以本節為準。
-   [ ] 不因本次矩陣修正而新增 TR、使用者決策或已核准驗收結果。

## 14. v0.7 權威修正表（覆蓋前述舊表中衝突的列）

本節處理 v0.6 最終交叉稽核發現的舊表殘留映射。本節優先於第 3、5、6、
11、12、13 節中任何相衝突的舊列。

### 14.1 RP → TR

  --------------------------------------------------------------------------------
  Source      v0.7 TR 關係     關係         最窄支持範圍與限制
  ----------- ---------------- ------------ --------------------------------------
  RP-31       NO-EXPLICIT-TR   NO-MAPPING   Preflight TTL
                                            是歷史主題線索；TR-013／014 未定義 TTL
                                            數值、起算點或到期行為。GAP-01。

  RP-32       NO-EXPLICIT-TR   NO-MAPPING   TOCTOU 是歷史主題線索；TR-015 是
                                            no-fallback，不能支持 TOCTOU。GAP-02。

  RP-35       NO-EXPLICIT-TR   NO-MAPPING   `PENDING_VALIDATION`
                                            是歷史狀態線索；TR-027
                                            未明列該狀態或其轉換。GAP-03。

  RP-36       NO-EXPLICIT-TR   NO-MAPPING   Validation Record 是歷史主題線索；現有
                                            TR
                                            未明確定義該需求及缺失行為。GAP-04。
  --------------------------------------------------------------------------------

### 14.2 TR → TBD

  ------------------------------------------------------------------------
  TR             v0.7 TBD 關係     關係           限制
  -------------- ----------------- -------------- ------------------------
  TR-015         NO-EXPLICIT-TBD   NO-MAPPING     TR-015 是
                                                  no-fallback；TBD-06 是
                                                  TOCTOU，不能互相映射。

  TR-027         NO-EXPLICIT-TBD   NO-MAPPING     TR-027 僅要求 Run
                                                  Validity 與 Execution
                                                  Status 分離；TBD-09／10
                                                  是 RP-35／36
                                                  的歷史主題線索，不是
                                                  TR-027 明列需求。
  ------------------------------------------------------------------------

### 14.3 AC → TR

  -----------------------------------------------------------------------
  AC              v0.7 TR 關係     關係            對應缺口
  --------------- ---------------- --------------- ----------------------
  AC-14           NO-EXPLICIT-TR   UNMAPPED-AC     TTL 到期；GAP-01。

  AC-15           NO-EXPLICIT-TR   UNMAPPED-AC     TOCTOU；GAP-02。

  AC-16           NO-EXPLICIT-TR   UNMAPPED-AC     `PENDING_VALIDATION`
                                                   轉換；GAP-03。

  AC-17           NO-EXPLICIT-TR   UNMAPPED-AC     Validation Record
                                                   缺失；GAP-04。
  -----------------------------------------------------------------------

### 14.4 核准前檢查補充

-   [ ] 第 3.3 節 RP-31／32／35／36 不再保留舊 TR 映射。
-   [ ] 第 5.2 節 TR-015 不再映射 TBD-06。
-   [ ] 第 5.2 節 TR-027 不再映射 TBD-09／TBD-10。
-   [ ] 第 6 節 AC-14～AC-17 均與 GAP-01～GAP-04 一致。
-   [ ] 第 11～13 節歷史修正表與本節 v0.7 權威修正表的優先關係清楚。
-   [ ] 文件抬頭與版本紀錄均指向 v0.7。
-   [ ] 本矩陣仍為工作草案，不構成使用者核准或實作授權。

**文件狀態：WORKING DRAFT --- NOT APPROVED**
