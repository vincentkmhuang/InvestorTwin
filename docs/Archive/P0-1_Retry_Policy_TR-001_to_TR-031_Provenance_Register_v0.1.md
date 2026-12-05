# P0-1 Retry Policy｜TR-001～TR-031 Source Provenance Register v0.1

**文件狀態：WORKING DRAFT｜待來源逐項核對｜不得視為正式 SPEC
或已核准工程設計**

## 1. 文件目的與使用限制

本文件將 Technical Requirements Register v0.1 中 TR-001～TR-031
的要求，按目前可恢復的歷史 RP 摘要、K/D
決策交叉參照及未確認事項，整理成來源邊界紀錄。

本文件的目的不是補寫原始決策，也不是把後續工程決策回填成早期 P0-1
的原始選擇。凡無法確認原始 RP
問題、選項、使用者回答或明確確認紀錄者，均保留為「原始逐項來源
UNKNOWN」。

### 證據分類

-   **歷史 RP
    摘要線索**：可用於追蹤可能相關的歷史主題，但不等於原始問答或逐項決策證據。
-   **K/D
    交叉參照**：後續決策可用於檢查相容性；除非來源明確，不能視為原始
    P0-1 決策。
-   **K-12 替代契約**：後續重新建立的 Retry 契約，與 2026-10-28 Sprint
    Retry 原始契約不可混為一談。
-   **UNKNOWN**：現有資料不足以確認原始來源、精確語義、欄位、狀態轉移或例外。

## 2. TR-001～TR-006｜Retry Policy 基礎治理

  -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  TR             目前需求主題／可恢復內容   可追溯的歷史摘要線索                                                   K/D 交叉參照                                     原始來源與限制
  -------------- -------------------------- ---------------------------------------------------------------------- ------------------------------------------------ -----------------------------------------------------------------
  TR-001         Retry Policy               RP-01 摘要：Allowlist 集中管理；未列入或未知錯誤不得重試；Runner       K-12G：中央 Retry authority；屬後續替代契約      原始 RP 問題、選項及回答 UNKNOWN；不可據摘要補寫完整權限模型
                 的集中治理範圍             不得自行擴充                                                                                                            

  TR-002         Retry Allowlist 的變更治理 RP-02 摘要：Allowlist 由中央治理；變更需工程審查並更新 Policy version  K-12G 僅能作後續交叉參照                         審查角色、核准流程、緊急變更與回滾細節 UNKNOWN

  TR-003         Retry Budget 必須明確定義  RP-03                                                                  K-3 D-11：file-lock 特定例外，最多額外 5         原始 RP-03 完整問答 UNKNOWN；初次嘗試是否計入
                                            摘要：每個可重試錯誤需明確設定最大重試次數及間隔；缺少任一者即不重試   次、間隔 500ms；不可泛化為所有錯誤預設           budget、其他退避策略 UNKNOWN

  TR-004         Run 固定使用啟動時的       RP-04 摘要：Run 開始時固定 Policy version，不在 Run 中途切換           K-12 後續契約不得自動替代此來源                  精確 pinning 時點、讀取失敗行為及版本識別細節仍需原文確認
                 Policy version                                                                                                                                     

  TR-005         Policy version             RP-05 摘要：版本不可變、歷史可回溯，修改產生新版本                     RP-20 摘要：Policy 可獨立更新、完整不可變 Bundle 版本生命週期、保留期限、退役規則 UNKNOWN
                 不可變且保留歷史                                                                                                                                   

  TR-006         Run 記錄 Policy Version ID RP-06 摘要：Run 記錄 Policy Version ID 及內容 SHA-256；儲存實作 TBD    RP-20 摘要涉及完整                               **狀態標籤待確認**：Technical Requirements Register 使用
                 與內容 SHA-256                                                                                    Bundle／一致讀取，但不得推定其雜湊欄位完全相同   `CONFIRMED-SUMMARY`，但該標籤未在其分類定義中出現；不得自行改為
                                                                                                                                                                    `SUMMARY-TRACEABLE` 或 `CONFIRMED`
  -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

## 3. TR-007～TR-012｜Policy Bundle 與 Preflight

  ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  TR             目前需求主題／可恢復內容   可追溯的歷史摘要線索                                        K/D 交叉參照                               原始來源與限制
  -------------- -------------------------- ----------------------------------------------------------- ------------------------------------------ --------------------------------
  TR-007         Policy Bundle              RP-20 摘要：Registry 發布完整不可變 Bundle；Run             後續 K-12 為替代 Retry                     Bundle
                 載入與版本一致性           讀取一致完整 Bundle，不得混用版本                           契約，不是此要求的原始證據                 結構、原子發布方式及版本組成
                                                                                                                                                   UNKNOWN

  TR-008         Preflight 必須先載入並驗證 RP-07 摘要：缺檔、SHA                                       K/D 交叉參照目前不足以確認相同完整範圍     原始錯誤分類、回應碼及驗證順序
                 Policy                     mismatch、格式錯誤、解析失敗時阻擋正式 Run，不得 fallback                                              UNKNOWN

  TR-009         Preflight 失敗不得建立正式 RP-08 摘要：Preflight failure 不建立正式 Run，另建          K-3 D-01 JSONL authority／SQLite           B7 Aggregate 定義及所有排除條件
                 Run                        Preflight Failure Record，且排除於 B7 Aggregate             rebuildable index                          UNKNOWN
                                                                                                        是後續資料架構參照，不可直接視為原始決策   

  TR-010         Preflight Failure Record   RP-09                                                       K-3 D-01 可作後續交叉參照                  Record
                 獨立保存                   摘要：獨立保存、append-only；格式、路徑、備份與完整性細節                                              schema、儲存媒介、備份策略
                                            TBD                                                                                                    UNKNOWN

  TR-011         Preflight Failure Record   RP-10 摘要：使用 UUID `preflightFailureId`，與 `runId` 分離 無可確認的直接 K/D 對應                    UUID
                 使用獨立識別碼                                                                                                                    格式細節、產生時點及唯一性驗證
                                                                                                                                                   UNKNOWN

  TR-012         Preflight Failure Record   RP-11 摘要：寫入失敗不得 fallback、不得建立正式 Run；stderr K-3 D-06 是 run_end write failure nonzero  stderr 格式、重試與告警細節
                 寫入失敗時的處理           告警及 nonzero exit；不得宣稱已保存                         exit，情境不同，不可視為同一規則           UNKNOWN
  ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

## 4. TR-013～TR-020｜Record、Hash 與時間欄位

  -----------------------------------------------------------------------------------------------------------------------------------------------------------------------
  TR             目前需求主題／可恢復內容   可追溯的歷史摘要線索                     K/D 交叉參照                                原始來源與限制
  -------------- -------------------------- ---------------------------------------- ------------------------------------------- ----------------------------------------
  TR-013         Preflight Failure Record   RP-12 摘要：`recordSha256`；不使用       K-3 D-01 僅為後續資料架構參照               Hash
                 的 Hash 欄位               SQLite；不是正式                                                                     輸入範圍、canonicalization、驗證時機
                                            Ledger；canonicalization TBD                                                         UNKNOWN

  TR-014         Preflight Failure Record   RP-13 摘要：`occurredAt` 使用            K-6：同一時間格式／顯示時區規則的後續決策   原始欄位完整 schema UNKNOWN
                 的時間欄位                 UTC、毫秒精度、ISO 8601 `Z`；顯示時轉                                                
                                            Asia/Taipei                                                                          

  TR-015         Record 與正式 Run／Ledger  RP-08～RP-12                             K-3 D-01 可作後續架構交叉參照               不得推定具體資料庫、檔案目錄或交易機制
                 的隔離                     摘要共同提供部分線索：Preflight Failure                                              
                                            Record 獨立於正式 Run 與正式 Ledger                                                  

  TR-016         Record 的                  RP-09 摘要：Preflight Record append-only K-3 D-01 JSONL authority 是後續決策         是否所有相關 Record 均採相同 append-only
                 append-only／歷史保留                                                                                           規則 UNKNOWN

  TR-017         Hash 與 Record 完整性      RP-12                                    K-3 D-09 每個 event fsync                   防竄改、重算、鏈結或簽章要求 UNKNOWN
                                            摘要：`recordSha256`，canonicalization   是後續決策，不能代替 Hash 規則              
                                            尚未定義                                                                             

  TR-018         正式 Run 與 Preflight      RP-10 摘要：`preflightFailureId` 與      K-3 D-16 Restart creates new                不得推定 Preflight Failure Record
                 Record 的識別關係          `runId` 分離；RP-08 摘要：失敗不建立正式 Run／previousRunId 是不同情境               必須關聯某個正式 Run
                                            Run                                                                                  

  TR-019         Record 的持久化與失敗處理  RP-09、RP-11                             K-3 D-06、D-09                              重試、備援、修復流程 UNKNOWN
                                            摘要：獨立保存；寫入失敗時不得           是後續相關但不同事件的交叉參照              
                                            fallback，stderr + nonzero exit                                                      

  TR-020         Policy／Record             RP-06、RP-12、RP-20 摘要提供 Version     K-3 D-01、D-09 為後續資料層決策             各 Hash 的對象、相互關係與完整追溯鏈
                 的版本與完整性追蹤         ID、SHA-256、recordSha256、完整 Bundle                                               UNKNOWN
                                            的部分線索                                                                           
  -----------------------------------------------------------------------------------------------------------------------------------------------------------------------

## 5. TR-021～TR-026｜Verdict 與 Persistence

  ------------------------------------------------------------------------------------------------------------------------------------
  TR             目前需求主題／可恢復內容   可追溯的歷史摘要線索           K/D 交叉參照             原始來源與限制
  -------------- -------------------------- ------------------------------ ------------------------ ----------------------------------
  TR-021         Execution Error 與 Check   RP-14 摘要：Runner 區分        K-12A／B 為後續替代契約  原始 RP 問答
                 Verdict 必須區分           Execution Error 與 Check                                UNKNOWN；錯誤分類全集及定義
                                            Verdict；中央 Retry Policy                              UNKNOWN
                                            只處理符合條件且尚未產生正式                            
                                            Verdict 的 Execution Error                              

  TR-022         Retry eligibility 依正式   RP-15 摘要：依是否已產生正式   K-12B                    「正式
                 Verdict 是否存在判定       Verdict 判斷，不以 Check       可作後續契約交叉參照     Verdict」的完整生成條件仍需以
                                            是否開始作為依據                                        RP-16 摘要及原始來源核對

  TR-023         已完成 Check FAIL 不得由   RP-15 摘要：明確 FAIL 不得     K-3 D-03 Waiver          Waiver 與 Retry 是不同機制；不得把
                 Retry 覆寫                 Retry                          獨立事件並保留原         Waiver 當成 Retry 覆寫
                                                                           FAIL；K-12D              
                                                                           為後續替代契約           

  TR-024         Verdict Generated 與 Check RP-16 摘要：Check              K-3 D-07 Ledger          Event schema、寫入順序及交易邊界
                 Event Persisted 分離       完成判斷並形成 PASS／FAIL      Integrity not OK 時      UNKNOWN
                                            時即產生 Verdict；不以 Ledger  Parent cannot            
                                            是否成功保存為條件             PASS，是後續相容性參照   

  TR-025         Ledger Recovery            RP-15、RP-17 摘要：PASS 後     K-3 D-06、D-07、D-09     Ledger Recovery
                 不得藉重新執行 Check 修復  Ledger 寫入失敗不得重跑        可作後續相容性參照       的完整流程與錯誤分類不可由此推定
                                            Check；保留原                                           
                                            Verdict，另行處理 Ledger write                          
                                            recovery                                                

  TR-026         持續 Ledger 寫入失敗須保留 RP-17 摘要：持續失敗形成       K-3 D-07 後續決策；K-12C 原始 RP 問答 UNKNOWN；不得推定
                 Integrity anomaly          Ledger Integrity               是後續替代契約中的       anomaly 的完整狀態機或修復條件
                                            anomaly，Parent 不得 PASS      Parent Aggregate 規則    
  ------------------------------------------------------------------------------------------------------------------------------------

## 6. TR-027～TR-031｜Run Validity 與 Incident

  ------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  TR             目前需求主題／可恢復內容   可追溯的歷史摘要線索                           K/D 交叉參照                 原始來源與限制
  -------------- -------------------------- ---------------------------------------------- ---------------------------- --------------------------------------------------
  TR-027         Run Validity 與 Execution  RP-37 摘要：Run Validity 與 Execution Status   K-7 legacy report 無 runId   完整 Enum、轉移條件及判定權責 UNKNOWN
                 Status 分離                是不同維度                                     不得推定                     
                                                                                           validity；屬後續相容性參照   

  TR-028         Validation／Preflight 與   RP-31～RP-36 摘要線索涉及 Preflight            K/D 對應尚未核實             不可由主題線索推定 TTL 值、驗證時點、Record schema
                 Run 的關聯                 TTL、TOCTOU、Run Metadata                                                   或狀態轉移
                                            Validation、`PENDING_VALIDATION`、Validation                                
                                            Record                                                                      

  TR-029         Validation Failure         RP-38 摘要：Validation Failure 分類、例外及    無可確認的直接對應           分類清單、例外條件及 Incident 必要性 UNKNOWN
                 的分類與處理               Incident 要求尚未完整恢復                                                   

  TR-030         `validityIncidentStatus`   RP-39 摘要：兩者為不同欄位／維度               無可確認的直接對應           Enum、生命週期、所有權與轉移規則 UNKNOWN
                 與原始 `runValidity` 分離                                                                              

  TR-031         Incident closure           RP-40 摘要：Incident closure 不應自動將原始    RP-41 摘要另有 Check         只支持「不得因 Incident closure
                 不得自動恢復原始 INVALID   INVALID 恢復為 VALID                           不自動重判線索，但不得與 Run 自動恢復」；不代表永久禁止重新驗證或建立新的有效
                                                                                           Validity 混為一談            Run
  ------------------------------------------------------------------------------------------------------------------------------------------------------------------------

## 7. 必須維持的來源邊界

1.  RP
    摘要不是原始問答；除非找到原始問題、選項、使用者回答或明確確認，不得將摘要標成
    `CONFIRMED`。
2.  K/D 決策是後續交叉參照，不得回填成原始 P0-1 RP 決策。
3.  K-12A～G 是後續重新建立的替代 Retry 契約，不是 2026-10-28 Sprint
    Retry 原始契約的復原版本。
4.  RP-31～RP-40 目前多為摘要線索，不能據此補齊狀態機、欄位
    schema、TTL、TOCTOU 實作或例外。
5.  TR-006 的 `CONFIRMED-SUMMARY` 標籤仍待確認；本文件不自行更名。
6.  G-01～G-12 與 TR-001～TR-031 的正式映射尚未確認；本文件不建立任何
    G-ID 映射。
7.  本文件不構成 Core SPEC 正式條文、Engineering Design、Implementation
    Baseline 或程式修改授權。

## 8. 後續核對優先序

  -----------------------------------------------------------------------------------------------------------
  優先序                  核對事項                         完成條件
  ----------------------- -------------------------------- --------------------------------------------------
  P0                      找回 RP-01～RP-21                每項具備原始來源位置、原文及使用者回答／確認狀態
                          原始逐項問答或可定位的原始對話   

  P0                      釐清 TR-006 證據標籤             確認 `CONFIRMED-SUMMARY`
                                                           是刻意定義或編輯錯字；未確認前維持原樣

  P1                      釐清 TR-021～TR-026 的 RP 摘要與 每項分開標示原始 P0-1、後續 K/D、K-12 替代契約
                          K/D 交叉參照                     

  P1                      釐清 TR-027～TR-031 的狀態與     不補造 Enum／狀態機；每個已確認轉移均有原始來源
                          Incident 邊界                    

  P2                      建立正式 G-ID 對應               只有在 G-01～G-12 正式定義與 TR 條文均核實後才建立
  -----------------------------------------------------------------------------------------------------------

**結論：** 本 Register 是來源溯源工作底稿。它提高了 TR-001～TR-031
的可追溯性與不確定性可見度，但沒有把摘要升級成原始決策，也沒有填補尚未找到的原始問答。
