# P0-1 Retry Policy｜Engineering Design Proposal Template v0.1

-   文件日期：2026-11-08
-   文件性質：工程提案模板
-   狀態：Template／待工程團隊填寫
-   適用範圍：P0-1 Core SPEC 所需技術需求與 Engineering TBD
-   前置文件：
    1.  `P0-1_Retry_Policy_Historical_Decision_Recovery_and_Handoff_v0.1.md`
    2.  `P0-1_Retry_Policy_Technical_Requirements_and_Engineering_TBD_Register_v0.1.md`
    3.  `P0-1_Retry_Policy_Source_to_Requirement_Traceability_Matrix_v0.1.md`

> 本文件只提供工程提案格式，不代表任何工程方案已獲採用，也不授權修改程式碼、執行測試、變更
> Git 狀態或部署。

------------------------------------------------------------------------

## 1. 提案基本資料

  ----------------------------------------------------------------------------
  欄位                                填寫內容
  ----------------------------------- ----------------------------------------
  Proposal ID                         ENG-P0-1-XXX

  提案標題                            

  對應 TR ID                          

  對應 TBD ID                         

  對應 G／RP                          僅填有來源證據支持者；否則填 UNKNOWN

  提案版本                            

  提案日期                            

  提案人／團隊                        

  影響模組                            

  依賴項目                            

  狀態                                Draft／Submitted／Under
                                      Review／Accepted／Rejected／Superseded
  ----------------------------------------------------------------------------

## 2. 問題與需求

### 2.1 要解決的問題

-   現況：
-   問題發生條件：
-   可能影響：
-   現有系統證據／檔案／程式位置：

### 2.2 需求來源

  來源類型          ID／位置           原文或可追溯摘要   證據狀態
  ----------------- ------------------ ------------------ ----------------------------------
  治理決策          G／RP                                 Exact／Excerpt／Summary／Unknown
  技術需求          TR                                    Confirmed／Draft
  Engineering TBD   TBD                                   Open／Proposed
  交叉決策          K／D                                  Exact／Summary／Unverified
  現有程式行為      檔案／函式／行號                      Inspected／Not Inspected

不得把 Summary 或 Engineering Proposal 標示成使用者原始決策。

## 3. 工程方案摘要

### 3.1 建議方案

-   方案名稱：
-   核心設計：
-   預期結果：
-   不處理的範圍：

### 3.2 替代方案

  方案        作法   優點   缺點   風險   不採用理由
  ----------- ------ ------ ------ ------ ------------
  A                                       
  B                                       
  C（如有）                               

### 3.3 建議理由

說明選擇建議方案的技術理由，不得以工程便利為由改變已確認的治理規則。

## 4. 架構與資料流

### 4.1 元件責任

  --------------------------------------------------------------------------------------------
  元件               責任           輸入           輸出           不得執行的責任
  ------------------ -------------- -------------- -------------- ----------------------------
  Central Policy                                                  不得讓 Runner
  Registry                                                        自行擴張政策權限

  Preflight                                                       不得在驗證失敗時使用未核准
                                                                  fallback

  Runner                                                          不得覆寫中央 Retry Policy

  Check                                                           不得以 Retry PASS
                                                                  覆寫已完成的正式 FAIL

  Ledger                                                          不得重跑 Check 以掩蓋
  Writer／Recovery                                                persistence failure

  Run／Validity 管理                                              不得混合 Run Validity 與
                                                                  Execution Status
  --------------------------------------------------------------------------------------------

以上為責任檢查欄位；實際責任仍須以已核准 Core SPEC
為準。若有衝突，先提出差異，不得自行改寫治理方向。

### 4.2 流程圖

請附上： - 正常流程。 - Retry 流程。 - 不可 Retry 流程。 - Preflight
失敗流程。 - Persistence／Ledger Recovery 失敗流程。 - Run Validity
異常流程（若適用）。

流程圖必須標出每個決策點的判斷輸入、產生的事件、退出碼及持久化結果。

### 4.3 資料流與信任邊界

  資料／物件          建立者   驗證者   儲存位置   是否可變   生命週期
  ------------------- -------- -------- ---------- ---------- ----------
  Policy Bundle                                               
  Preflight Record                                            
  Run Metadata                                                
  Check Verdict                                               
  Ledger Event                                                
  Validation Record                                           

## 5. 介面、Schema 與版本

### 5.1 介面定義

  ----------------------------------------------------------------------------
  介面／CLI／API   呼叫方      被呼叫方    輸入 Schema 輸出 Schema 錯誤契約
  ---------------- ----------- ----------- ----------- ----------- -----------
                                                                   

  ----------------------------------------------------------------------------

### 5.2 Schema 變更

-   新增欄位：
-   移除欄位：
-   修改欄位：
-   預設值：
-   舊版資料相容策略：
-   外部 Consumer 影響：

不得未經相容性評估便移除既有欄位或改變既有欄位語意。

### 5.3 Policy Bundle 與版本識別

-   Bundle 組成：
-   Version ID 規則：
-   SHA-256 計算對象：
-   Canonicalization：
-   發布原子性：
-   Run pinning：
-   歷史版本回復方式：

若原始決策未指定細節，必須標記為待核准選項，不得直接寫成既定規格。

## 6. 錯誤分類與 Retry 行為

  --------------------------------------------------------------------------------------------------
  錯誤代碼   發生階段   是否屬      是否已有正式   是否允許     最大次數 間隔    超限結果   Policy
                        Execution   Verdict        Retry                                    來源
                        Error                                                               
  ---------- ---------- ----------- -------------- ---------- ---------- ------- ---------- --------
                                                                                            

  --------------------------------------------------------------------------------------------------

必須另外說明： - 未知錯誤的處理方式。 - Retry Budget
缺漏時的處理方式。 - Runner 與 Central Policy 的權限邊界。 - Attempt
History 如何保存。 - 如何確保每個邏輯 Item 只計入一次 Final
Judgement。 - Check Verdict 已產生但 Ledger 寫入失敗時如何處理。 - Check
Retry 與 Ledger Write Recovery 如何隔離。

不得把 D-11 的檔案鎖定政策（最多 5 次額外 Retry、間隔 500ms）擴張為通用
Retry 預設值。

## 7. Preflight／TOCTOU／Validation 設計

### 7.1 Preflight

-   驗證項目：
-   驗證順序：
-   成功結果：
-   失敗結果：
-   Failure Record：
-   Failure Record 寫入失敗處理：

### 7.2 TTL

以下欄位必須先提出候選方案，並標示需要誰核准：

  待決項目                   候選方案   影響   核准者   狀態
  -------------------------- ---------- ------ -------- ------
  TTL 數值                                              Open
  TTL 起算點                                            Open
  到期判定                                              Open
  到期後是否重新 Preflight                              Open
  例外情況                                              Open

不得自行填入 5 分鐘、10 分鐘或其他數值作為正式決定。

### 7.3 TOCTOU 防護

-   Check 與 Use 的對象：
-   如何識別同一 Bundle：
-   Version ID 驗證：
-   SHA-256 驗證：
-   如何避免驗證後內容被替換：
-   是否要求執行前再次驗證：
-   驗證失敗時是否阻止執行：
-   原子性／鎖定策略：
-   仍存在的競態風險：

不得只寫「使用同一 Bundle」而未說明如何證明 Check 與 Use
使用的是同一份內容。

### 7.4 PENDING_VALIDATION／Validation Record

-   `PENDING_VALIDATION` 所屬實體：
-   進入條件：
-   離開條件：
-   成功轉換：
-   失敗轉換：
-   未完成／逾時處理：
-   Validation Record 必要欄位：
-   保存及不可變性：
-   與 Preflight、Run Validity 的關係：

以上皆為待原始決策核對及治理確認項目，不得由工程提案直接定案。

## 8. Run Validity 與 Incident

### 8.1 雙維度分離

提案必須分別定義：

  維度                       要回答的問題                  提案內容
  -------------------------- ----------------------------- ----------
  Execution Status           Run 執行結果如何？            
  Run Validity               該 Run 是否符合有效性要求？   
  `runValidity`              原始 Run 有效性判定           
  `validityIncidentStatus`   後續有效性 Incident 狀態      

### 8.2 已知不可違反的方向

-   保留原始 `runValidity`。
-   另設 `validityIncidentStatus` 表示衍生的未解異常。
-   Incident 關閉不代表原始 Run Validity 自動恢復。
-   不得直接將原始 `INVALID` 改成 `VALID`。
-   不得因 Incident 關閉而自動重跑 Check。

### 8.3 尚待核准的細節

-   完整 Enum：
-   初始值：
-   各狀態進入／離開條件：
-   Incident 建立條件：
-   Incident 關閉條件：
-   多個 Incident 的處理：
-   新 Run 與舊 Run 的關係：
-   新 Validation Record 的適用方式：
-   是否存在重新驗證及其授權：
-   Audit Record：

不得把「禁止自動 INVALID →
VALID」擴張成「永遠不可能重新驗證」，除非原始決策明確支持。

## 9. 持久化、完整性與復原

-   權威資料來源：
-   Append-only 要求：
-   寫入原子性：
-   fsync／durability：
-   雜湊與完整性檢查：
-   部分寫入處理：
-   Crash recovery：
-   重啟後狀態：
-   備份及還原：
-   Integrity anomaly：
-   無法寫入錯誤紀錄時的退出行為：

需明確區分 Policy Registry、Preflight Record、Validation Record、Run
Ledger
的責任與儲存，不得因為它們都需要追溯性便假設必須共用同一儲存實作。

## 10. 相容性、安全性與營運

### 10.1 相容性

-   舊 Runner：
-   新 Runner：
-   舊 Policy Bundle：
-   舊 Run Metadata：
-   外部 Consumer：
-   升級／回復路徑：

### 10.2 安全性

-   Policy 修改權限：
-   Bundle 發布權限：
-   SHA 驗證信任邊界：
-   本機檔案權限：
-   Secret／API Key 處理：
-   Audit trail：

### 10.3 營運

-   日誌與監控：
-   告警條件：
-   失敗診斷資訊：
-   人工介入程序：
-   災難復原：
-   支援與維護責任：

## 11. 測試與驗收計畫

  Test ID   對應 TR／AC   前置條件   操作   預期結果   證據位置   狀態
  --------- ------------- ---------- ------ ---------- ---------- ---------
                                                                  Not Run

測試至少涵蓋： - Allowlist 命中與未命中。 - Unknown error。 - Retry
Budget 缺漏與耗盡。 - Policy Bundle 版本／SHA 不一致。 - Preflight
成功與失敗。 - Failure Record 寫入失敗。 - Verdict 已產生但 persistence
失敗。 - Ledger Recovery 成功與失敗。 - TOCTOU 內容變更。 - Run Validity
與 Execution Status 分離。 - Incident 關閉後原始 Run Validity 保留。 -
舊版 Consumer 相容性。

測試未實際執行前，狀態必須保持 `Not Run`，不得以設計推演宣稱通過。

## 12. 風險與未決問題

  -----------------------------------------------------------------------------------------------
  Risk／Question   問題     影響     發生可能性   緩解方案   是否涉及治理決策   負責人   狀態
  ID                                                                                     
  ---------------- -------- -------- ------------ ---------- ------------------ -------- --------
                                                             Yes／No                     Open

  -----------------------------------------------------------------------------------------------

若問題涉及治理語意，工程團隊只能提出選項與影響分析，必須交由使用者確認。

## 13. 對治理決策的影響檢查

請逐項回答：

1.  是否改變任何已確認的 G／RP／K／D 決策？
2.  是否新增使用者尚未確認的治理規則？
3.  是否將 UNKNOWN 當成已決定？
4.  是否把 Engineering TBD 誤列為已核准規格？
5.  是否改變 `runValidity`、`validityIncidentStatus` 或 Incident
    的既定分工？
6.  是否允許原始 INVALID 自動轉為 VALID？
7.  是否允許已完成的 Check 被 Retry 改判？
8.  是否允許 Runner 擴張中央 Policy 權限？
9.  是否影響外部 Consumer 或既有資料？
10. 是否需要新增使用者決策？

任何一題回答「是」時，必須列出差異及待核准事項；不得自行實作。

## 14. 審查與核准紀錄

  審查項目         審查人   日期   結果      意見／條件
  ---------------- -------- ------ --------- ------------
  需求追溯                         Pending   
  架構審查                         Pending   
  相容性審查                       Pending   
  安全性審查                       Pending   
  測試計畫審查                     Pending   
  使用者治理確認                   Pending   

### 核准狀態定義

-   `Draft`：工程草稿。
-   `Submitted`：已提交審查。
-   `Accepted`：工程方案獲接受；不代表已授權實作。
-   `Governance Approval Required`：涉及治理決策，等待使用者確認。
-   `Rejected`：不採用。
-   `Superseded`：已被新版取代。

**工程方案 Accepted 不等於程式修改授權。** 實作、測試、Git
操作及部署仍須依專案另行授權。

## 15. 提案提交檢查表

-   [ ] 每項需求均有來源 ID 或明確標示 UNKNOWN。
-   [ ] 沒有把摘要冒充原始決策。
-   [ ] 沒有自行補出 G／RP 對應。
-   [ ] 所有 TBD 均提出候選方案及取捨。
-   [ ] 所有狀態轉換均有明確定義或標示待核准。
-   [ ] 所有錯誤均說明 Retry eligibility、budget 及結果。
-   [ ] 已評估資料相容性與外部 Consumer。
-   [ ] 已提出測試案例及可驗證證據。
-   [ ] 已揭露風險、未知及治理影響。
-   [ ] 未宣稱未執行的測試已通過。
-   [ ] 未將提案接受誤認為實作授權。

------------------------------------------------------------------------

## 附錄 A：提案與決策分層

  層級   文件／內容                                 可否作為使用者治理決策
  ------ ------------------------------------------ ------------------------
  L1     原始對話問題、選項、使用者回答、最終確認   可以，需可追溯
  L2     後續修訂及正式決策紀錄                     可以，需保留修訂歷史
  L3     AI 摘要、需求映射、技術分析                不可取代 L1／L2
  L4     工程提案、程式實際行為                     不可自行改變治理決策

## 附錄 B：目前不可自行決定的重點

-   G-01～G-12 的個別原始定義與正式條文。
-   RP-01～RP-53 尚未恢復的原始問題、選項與使用者回答。
-   Preflight TTL 數值、起算點與到期處理。
-   TOCTOU 的完整防護方案。
-   `PENDING_VALIDATION` 的所屬實體與狀態轉換。
-   Validation Record 的完整 Schema 與生命週期。
-   `runValidity` 與 `validityIncidentStatus` 的完整 Enum／狀態機。
-   INVALID 後是否存在重新驗證、新 Run 的有效性及其關係。
-   所有尚未核准的工程實作細節。

**本模板的用途是讓工程團隊提出可審查、可追溯的方案；不是授權工程團隊替使用者完成治理決策。**
