# P0-1 Retry Policy｜Engineering Review & Approval Checklist v0.1

-   文件日期：2026-11-08
-   文件性質：工程提案審查與核准檢查表
-   狀態：Draft／待實際工程提案填寫
-   上游文件：
    1.  `P0-1_Retry_Policy_Historical_Decision_Recovery_and_Handoff_v0.1.md`
    2.  `P0-1_Retry_Policy_Technical_Requirements_and_Engineering_TBD_Register_v0.1.md`
    3.  `P0-1_Retry_Policy_Source_to_Requirement_Traceability_Matrix_v0.1.md`
    4.  `P0-1_Retry_Policy_Engineering_Design_Proposal_Template_v0.1.md`

> 本文件是審查工具，不是決策本身，不代表任何工程方案已核准或獲得實作授權。

------------------------------------------------------------------------

## 1. 審查基本資料

  -----------------------------------------------------------------------
  欄位                                填寫內容
  ----------------------------------- -----------------------------------
  Review ID                           REV-P0-1-XXX

  Proposal ID                         ENG-P0-1-XXX

  提案名稱／版本                      

  審查日期                            

  提案人／團隊                        

  審查人                              

  涉及 G／RP                          

  涉及 TR／TBD／AC                    

  審查狀態                            Not Started／In Review／Needs
                                      Revision／Governance Decision
                                      Required／Accepted／Rejected
  -----------------------------------------------------------------------

## 2. 審查結果分類

每個檢查項目只能選一個結果：

  結果                  意義
  --------------------- ----------------------------------
  PASS                  有文件及證據支持，符合要求
  FAIL                  與已確認要求衝突，或缺少必要控制
  TBD                   工程資料不足，尚不能判定
  GOVERNANCE REQUIRED   涉及治理語意，必須由使用者決定
  N/A                   經說明後確認不適用

不得把 TBD 或 GOVERNANCE REQUIRED 當成 PASS。

## 3. 來源與追溯審查

  ID       檢查項目                                           結果   證據／問題
  -------- -------------------------------------------------- ------ ------------
  SRC-01   每項技術需求均可追溯至 TR 或已確認決策                    
  SRC-02   G／RP 對應有原始來源支持，而非依主題猜測                  
  SRC-03   原始決策、歷史摘要、工程推論及程式現況有清楚區分          
  SRC-04   UNKNOWN 未被改寫成已決定的規則                            
  SRC-05   SUMMARY-TRACEABLE 未被冒充成原始逐項決策                  
  SRC-06   後續修訂有來源、日期及差異紀錄                            
  SRC-07   K／D 等交叉決策未被未經核對地併入 P0-1 RP                 
  SRC-08   提案中引用的來源可回查                                    

## 4. 治理邊界審查

  ID       檢查項目                                         結果   證據／問題
  -------- ------------------------------------------------ ------ ------------
  GOV-01   G-01～G-12 的 Core SPEC 定位未被弱化                    
  GOV-02   E-01～E-09 仍維持 Engineering TBD 定位                  
  GOV-03   RP-41～RP-53 未被錯誤納入 Core 主體                     
  GOV-04   工程方案未自行創造新的治理權限或例外                    
  GOV-05   所有治理語意變更均標示 Governance Required              
  GOV-06   工程提案 Accepted 未被誤認為使用者治理核准              
  GOV-07   工程提案核准未被誤認為程式修改／測試／部署授權          

## 5. Retry Policy 審查

  ----------------------------------------------------------------------------------------
  ID                檢查項目                           結果              證據／問題
  ----------------- ---------------------------------- ----------------- -----------------
  RET-01            Retryable 類別由中央 Policy 管理                     

  RET-02            Runner 無法自行新增 Retryable 類別                   

  RET-03            未知錯誤預設不可 Retry                               

  RET-04            每個可 Retry 錯誤類別有明確 Budget                   

  RET-05            Budget                                               
                    缺少必要設定時不會自行採用預設值                     

  RET-06            Check Retry 與 Ledger Write                          
                    Recovery 的分類及 Budget 分離                        

  RET-07            D-11 file-lock                                       
                    特定設定未被擴張成通用 Retry 預設                    

  RET-08            Attempt History 與 Item Final                        
                    Judgement 分開保存                                   

  RET-09            每個邏輯預期項目只計算一次 Final                     
                    Judgement                                            

  RET-10            已完成 Check 的明確 FAIL 不會被                      
                    Retry PASS 覆蓋                                      
  ----------------------------------------------------------------------------------------

## 6. Policy Registry、版本與 Bundle 審查

  ID       檢查項目                                    結果   證據／問題
  -------- ------------------------------------------- ------ ------------
  POL-01   Policy 版本不可被靜默覆寫                          
  POL-02   Run 可追溯其使用的 Policy Version ID               
  POL-03   SHA-256 計算對象及方式有明確定義                   
  POL-04   Bundle 發布及讀取一致性有可驗證設計                
  POL-05   Check Retry 與 Ledger Recovery 可獨立治理          
  POL-06   未經核准不會 fallback 到舊版或預設 Policy          
  POL-07   歷史版本可依核准要求回查                           
  POL-08   Runner 相容性及外部 Consumer 影響已分析            

若 SHA canonicalization、Bundle 原子發布或相容性政策尚未決定，應標記 TBD
或 Governance Required，不得直接通過。

## 7. Preflight 審查

  ID       檢查項目                                            結果   證據／問題
  -------- --------------------------------------------------- ------ ------------
  PRE-01   正式 Run 啟動前執行必要 Preflight                          
  PRE-02   Preflight 失敗時正式 Run 不會啟動                          
  PRE-03   不會在 Preflight 失敗時使用未核准 fallback                 
  PRE-04   Failure Record 與正式 Run 身分清楚區分                     
  PRE-05   Failure Record 寫入失敗時仍維持 fail-closed                
  PRE-06   Failure Record 的欄位、Hash、時間及儲存方式有依據          
  PRE-07   成功紀錄是否必要及其格式已釐清                             
  PRE-08   TTL 數值、起算點、到期條件有原始決策或使用者核准           
  PRE-09   TOCTOU 防護可證明 Preflight 與實際使用同一 Bundle          
  PRE-10   未經核准不會自行補入 TTL 或 TOCTOU 規則                    

PRE-08 或 PRE-09 若尚無治理決定，應為 GOVERNANCE REQUIRED／TBD，不可
PASS。

## 8. Verdict 與 Ledger Persistence 審查

  ID       檢查項目                                             結果   證據／問題
  -------- ---------------------------------------------------- ------ ------------
  VER-01   Execution Error 與 Check Verdict 明確分離                   
  VER-02   Retry 判斷依正式 Verdict 是否已產生                         
  VER-03   Verdict Generated 與 Check Event Persisted 分離             
  VER-04   Verdict 已產生後，Ledger Recovery 不會重跑 Check            
  VER-05   Ledger Write Recovery 使用獨立錯誤分類與 Budget             
  VER-06   Persistence 失敗不會改寫原始 Verdict                        
  VER-07   Ledger Integrity anomaly 有可追溯紀錄                       
  VER-08   Parent PASS 的限制與既有 Ledger Integrity 決策一致          

## 9. Run Validity 與 Incident 審查

  ----------------------------------------------------------------------------------
  ID                檢查項目                     結果              證據／問題
  ----------------- ---------------------------- ----------------- -----------------
  VAL-01            Execution Status 與 Run                        
                    Validity 分離                                  

  VAL-02            原始 `runValidity`                             
                    有獨立保存方式                                 

  VAL-03            `validityIncidentStatus`                       
                    與原始 Run Validity 分離                       

  VAL-04            Incident                                       
                    關閉不會自動恢復原始 INVALID                   

  VAL-05            不會因 Run 執行完成就推定                      
                    Run Validity 為 VALID                          

  VAL-06            `PENDING_VALIDATION`                           
                    的定位及狀態轉換有核准來源                     

  VAL-07            Validation Record 的 Schema                    
                    及生命週期有核准來源                           

  VAL-08            Run Validity Enum                              
                    及轉換條件有核准來源                           

  VAL-09            新 Run 與舊 Run 的 Validity                    
                    關係有明確規則                                 

  VAL-10            未經核准不會將禁止自動                         
                    INVALID→VALID                                  
                    擴張成全面禁止重新驗證                         
  ----------------------------------------------------------------------------------

## 10. 資料、安全、相容性及營運審查

  ID       檢查項目                                結果   證據／問題
  -------- --------------------------------------- ------ ------------
  OPS-01   權威資料來源及各紀錄儲存責任清楚               
  OPS-02   Append-only／不可變要求有具體保護方式          
  OPS-03   部分寫入、Crash、重啟及復原情境已分析          
  OPS-04   時間、時區及精度遵循適用決策                   
  OPS-05   外部 Consumer 相容性已盤點                     
  OPS-06   權限、Policy 修改及發布權限已定義              
  OPS-07   日誌、監控、告警及人工介入方式已說明           
  OPS-08   備份、還原及完整性異常處理已說明               

## 11. 測試與證據審查

  ID       檢查項目                             結果   證據／問題
  -------- ------------------------------------ ------ ------------
  TST-01   每項已核准需求都有對應測試案例              
  TST-02   正常、失敗、邊界及併發情境均有涵蓋          
  TST-03   測試預期結果來自已核准需求                  
  TST-04   未執行測試明確標示 Not Run                  
  TST-05   測試結果附有可回查證據                      
  TST-06   測試未通過時有缺陷及處置紀錄                
  TST-07   沒有以設計推演宣稱測試通過                  

## 12. 治理決策升級清單

只要提案觸及以下事項，就必須先列出選項及影響，交由使用者確認：

-   Retry 權限、錯誤分類、次數、間隔及例外。
-   Policy Bundle 版本治理及 fallback。
-   Preflight 成功／失敗的治理效果。
-   TTL、TOCTOU 的規範性要求。
-   `PENDING_VALIDATION` 的正式語意。
-   Validation Record 的必要性及保存規則。
-   Run Validity Enum、狀態轉換及重新驗證。
-   Incident 建立、關閉及其對原始 Run Validity 的影響。
-   任何會改變已確認 G／RP／K／D 決策的內容。

  --------------------------------------------------------------------------------
  Decision   問題       選項       工程影響   風險       使用者決定   日期／來源
  Request ID                                                          
  ---------- ---------- ---------- ---------- ---------- ------------ ------------
                                                         Pending      

  --------------------------------------------------------------------------------

## 13. 審查結論與核准閘門

### 13.1 審查結論

-   [ ] Accepted --- 技術提案可進入下一階段設計
-   [ ] Accepted with Conditions --- 列明必須完成的條件
-   [ ] Needs Revision --- 退回修改
-   [ ] Governance Decision Required --- 等待使用者決策
-   [ ] Rejected --- 不採用

### 13.2 必要條件

  條件 ID   必須完成事項   負責人   截止／追蹤日期   狀態
  --------- -------------- -------- ---------------- ------
                                                     Open

### 13.3 不可混淆的核准層級

  ---------------------------------------------------------------------------------
  核准層級                代表意義                       不代表
  ----------------------- ------------------------------ --------------------------
  Engineering Review      工程提案通過技術審查           不代表治理決策核准
  Accepted                                               

  Governance Approved     使用者確認涉及治理語意的決策   不代表程式修改授權

  SPEC Approved           正式規格內容核准               不代表已完成實作或測試

  Implementation          明確授權開始指定實作工作       不代表測試通過或可部署
  Authorized                                             

  Test Accepted           指定測試及證據符合要求         不代表自動取得部署授權

  Deployment Authorized   明確授權部署                   不代表後續營運監控已完成
  ---------------------------------------------------------------------------------

## 14. 審查完成檢查表

-   [ ] 來源可追溯，沒有虛構原始決策。
-   [ ] 所有 UNKNOWN／TBD 均如實保留。
-   [ ] 沒有未經核准的治理規則或例外。
-   [ ] G／RP 對應有原始證據支持。
-   [ ] Retry、Preflight、Verdict、Persistence 邊界通過審查。
-   [ ] Run Validity 與 Incident 邊界通過審查。
-   [ ] 資料完整性、安全性及相容性風險已揭露。
-   [ ] 測試計畫可驗證，未執行項目沒有標成通過。
-   [ ] 所有需使用者決定事項已獨立列出。
-   [ ] 審查接受、治理核准、SPEC 核准、實作授權及部署授權彼此分離。

------------------------------------------------------------------------

## 15. 使用規則

1.  每份工程提案各自建立一份審查紀錄，不把多個提案的結果混在一起。
2.  每個 FAIL 必須指出衝突條文或缺少的控制。
3.  每個 TBD 必須指出還缺少什麼證據。
4.  每個 GOVERNANCE REQUIRED 必須形成獨立 Decision Request。
5.  審查通過不代表原始決策缺口已自動補齊。
6.  新決策必須記錄原始問題、選項、使用者回答、確認結果及日期。
7.  未取得明確授權前，不得修改程式碼、SPEC、Git 狀態或部署。

**本 Checklist
的目的是建立可重複、可稽核的工程審查閘門，防止工程提案越權取代治理決策。**
