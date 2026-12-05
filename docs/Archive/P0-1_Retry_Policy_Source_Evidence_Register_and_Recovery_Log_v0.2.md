# P0-1 Retry Policy｜Source Evidence Register & Recovery Log v0.2

-   更新日期：2026-11-08
-   文件性質：原始來源清冊、證據定位與恢復工作紀錄
-   狀態：SOURCE RECOVERY IN PROGRESS
-   本版更新：重新檢索文件庫後，從 Historical Decision Recovery &
    Handoff v0.1 取回 G-01～G-12 歷史索引及 RP-01～RP-21 摘要。
-   **本版仍不是原始逐項決策紀錄，也不是正式 Core SPEC。**

------------------------------------------------------------------------

## 1. 本次來源核查結果

重新檢索文件庫後，找到：

`P0-1_Retry_Policy_Historical_Decision_Recovery_and_Handoff_v0.1.md`

該文件包含： - G-01～G-12 的歷史索引名稱。 - RP-01～RP-21
的較完整治理摘要。 - RP-22～RP-30
的主題線索，但明確指出不可按摘要順序自行建立逐項映射。 - RP-31～RP-40
的技術主題摘要及 UNKNOWN 缺口。

證據層級：S4（歷史摘要）。這是重要進展，但不是 S1 原始訊息，也不是完整
S2 原始截圖擷取。

## 2. G-01～G-12 歷史索引（已從文件取回）

  ---------------------------------------------------------------------------------------
  G ID              歷史索引名稱／主題         文件記載狀態           本版判定
  ----------------- -------------------------- ---------------------- -------------------
  G-01              Retry Policy / Ledger      部分分類與摘要可追溯   SUMMARY-TRACEABLE
                    Recovery Scope                                    

  G-02              Allowlist                  僅摘要可追溯           SUMMARY-TRACEABLE

  G-03              Retry Budget               僅摘要可追溯           SUMMARY-TRACEABLE

  G-04              Verdict / Persistence      僅摘要可追溯           SUMMARY-TRACEABLE

  G-05              Final Judgement            僅摘要可追溯           SUMMARY-TRACEABLE

  G-06              Policy Bundle              僅摘要可追溯           SUMMARY-TRACEABLE

  G-07              Preflight Gate             僅摘要可追溯           SUMMARY-TRACEABLE

  G-08              Record / Ledger Isolation  僅摘要可追溯           SUMMARY-TRACEABLE

  G-09              Preflight-Run Linkage      僅摘要可追溯           SUMMARY-TRACEABLE

  G-10              Validity / Execution       僅摘要可追溯           SUMMARY-TRACEABLE
                    Separation                                        

  G-11              `runValidity` /            僅摘要可追溯           SUMMARY-TRACEABLE
                    `validityIncidentStatus`                          

  G-12              Audit Fields               僅摘要可追溯           SUMMARY-TRACEABLE
  ---------------------------------------------------------------------------------------

**重要：** 上表是歷史索引名稱，不是 G-01～G-12
的原始正式定義。原始治理文字、適用範圍、例外、優先順序及完整 RP
對應仍待原始來源核對。

## 3. RP-01～RP-21 摘要恢復狀態

以下逐項摘要已從歷史交接文件取回。它們可作為需求盤點依據，但不得冒充原始問題、選項及使用者逐字回答。

### RP-01～RP-03：Allowlist 與 Retry Budget

  ---------------------------------------------------------------------------------------------------
  RP                      目前可追溯摘要                                 尚未恢復
  ----------------------- ---------------------------------------------- ----------------------------
  RP-01                   Retry 對象由中央 Allowlist 明列；未列入者不得  原始問題、選項、使用者回答
                          Retry；未知錯誤預設不可 Retry；Runner          
                          不得自行擴權                                   

  RP-02                   Allowlist                                      原始問題、選項、使用者回答
                          由中央管理；新增或變更錯誤類別須經工程審查及   
                          Policy 版本更新；Runner 不得動態擴充           

  RP-03                   每種可 Retry 錯誤須明確設定最大 Retry          原始問題、選項、使用者回答
                          次數及間隔；缺少任一設定即不得 Retry           
  ---------------------------------------------------------------------------------------------------

特別限制：D-11 的 file-lock retry 為最多 5 次（不含初次嘗試）、間隔
500ms，是特定錯誤行為，不是所有錯誤的通用預設值。

### RP-04～RP-07：Policy 版本與 Preflight

  -----------------------------------------------------------------------------------------------------------------
  RP                      目前可追溯摘要                                               尚未恢復
  ----------------------- ------------------------------------------------------------ ----------------------------
  RP-04                   每個 Run 啟動時固定 Policy 版本；Run                         原始問題、選項、使用者回答
                          中途不得切換；更新只影響新 Run                               

  RP-05                   Policy                                                       原始問題、選項、使用者回答
                          版本內容須可完整回復；已發布版本不可覆寫，修改應建立新版本   

  RP-06                   Run 記錄 Policy Version ID 與內容 SHA-256；具體儲存實作待定  原始問題、選項、使用者回答

  RP-07                   正式 Run 前必須成功載入並驗證 Policy；缺檔、SHA              原始問題、選項、使用者回答
                          不符、格式錯誤或解析失敗時不得啟動；不得自動 fallback        
                          到舊版或預設 Policy                                          
  -----------------------------------------------------------------------------------------------------------------

### RP-08～RP-13：Preflight Failure Record

  ------------------------------------------------------------------------------------------------------------------
  RP                      目前可追溯摘要                                                尚未恢復
  ----------------------- ------------------------------------------------------------- ----------------------------
  RP-08                   Policy Preflight 失敗時不建立正式 Run；建立獨立 Preflight     原始問題、選項、使用者回答
                          Failure Record，不進入 B7 Aggregate                           

  RP-09                   Preflight Record                                              原始問題、選項、使用者回答
                          獨立儲存、Append-only；格式、路徑、備份及完整性驗證方式待定   

  RP-10                   使用 UUID；欄位 `preflightFailureId`，與 `runId` 區分         原始問題、選項、使用者回答

  RP-11                   Failure Record 無法寫入時，不得使用預設 Policy 或啟動正式     原始問題、選項、使用者回答
                          Run；寫 stderr 並回傳 nonzero Exit Code；不得宣稱已保存       

  RP-12                   每筆 Preflight Failure Record 有 `recordSha256`；不要求       原始問題、選項、使用者回答
                          SQLite，也不屬於正式 Ledger；Hash canonicalization 待定       

  RP-13                   `occurredAt` 遵循 K-6：UTC、毫秒精度、ISO 8601、Z             原始問題、選項、使用者回答
                          suffix；顯示時轉 Asia/Taipei                                  
  ------------------------------------------------------------------------------------------------------------------

### RP-14～RP-17：Execution Error、Verdict 與 Persistence

  --------------------------------------------------------------------------------------
  RP                      目前可追溯摘要                    尚未恢復
  ----------------------- --------------------------------- ----------------------------
  RP-14                   Runner 分開回報 Execution Error   原始問題、選項、使用者回答
                          與 Check Verdict；中央 Retry      
                          Policy 只處理尚未產生正式 Verdict 
                          的合格執行錯誤                    

  RP-15                   Retry 判斷依正式 Check Verdict    原始問題、選項、使用者回答
                          是否已產生，不是 Check            
                          是否已開始；正式 FAIL 不得        
                          Retry；PASS 後 Ledger             
                          寫入失敗不得重跑 Check 以掩蓋     
                          Persistence 問題                  

  RP-16                   Verdict 在 Check 完成判斷並形成   原始問題、選項、使用者回答
                          PASS／FAIL 時即成立，不以 Check   
                          Event 是否成功寫入 Ledger         
                          為條件；區分 Verdict Generated 與 
                          Check Event Persisted             

  RP-17                   已產生 Verdict 必須保留，不得重跑 原始問題、選項、使用者回答
                          Check；可依獨立寫入錯誤政策重試   
                          Ledger write；仍失敗時記錄 Ledger 
                          Integrity anomaly，並遵循 Parent  
                          不得 PASS 的規則                  
  --------------------------------------------------------------------------------------

### RP-18～RP-21：Ledger Write Recovery 與 Policy Registry

  --------------------------------------------------------------------------------------------------------------------------
  RP                      目前可追溯摘要                                                        尚未恢復
  ----------------------- --------------------------------------------------------------------- ----------------------------
  RP-18                   Ledger Write Recovery 使用中央                                        原始問題、選項、使用者回答
                          Allowlist；僅明列錯誤可重試；每種錯誤需有獨立最大次數與間隔；Runner   
                          不得擴權                                                              

  RP-19                   Check Retry Policy 與 Ledger Write Recovery Policy 共用 Central       原始問題、選項、使用者回答
                          Policy Registry 與版本治理，但錯誤分類、Allowlist、Retry Budget 分開  

  RP-20                   兩種 Policy 可獨立更新；Registry 發布必須是完整不可變 Bundle；Run     原始問題、選項、使用者回答
                          讀取一致完整 Bundle，不混用新舊設定。原始決策關聯待核對               

  RP-21                   Check Retry 與 Ledger Write Recovery 使用不同錯誤命名空間及           原始問題、選項、使用者回答
                          Allowlist；同名錯誤亦須獨立分類及設定預算                             
  --------------------------------------------------------------------------------------------------------------------------

**整體狀態：** RP-01～RP-21 的治理方向摘要已恢復；原始逐項決策仍未恢復。

## 4. RP-22～RP-30：目前仍不可逐項對應

可追溯主題線索： - Policy 發布相容性（Release Compatibility）。 - Runner
對 Policy 的支援及相容規則。 - Policy 版本識別。 - SHA-256／Policy
Bundle Hash。 - 中央 Preflight。 - 成功紀錄與失敗紀錄。 - Append-only
歷史紀錄。 - Hash 與 Run 的關聯。

**不得依上述主題出現順序，推定 RP-22、RP-23 等逐項對應。**
原始問題、選項及使用者回答仍待恢復。

## 5. RP-31～RP-40：主題及缺口

  ------------------------------------------------------------------------------------------------------------------------
  RP                主題                       可追溯方向             仍未知
  ----------------- -------------------------- ---------------------- ----------------------------------------------------
  RP-31             Preflight TTL              Preflight              TTL 數值、起算點、到期判定、到期後處理、環境變更處理
                                               結果可能有有效期限     

  RP-32             TOCTOU                     Preflight 驗證的       鎖定／固定方式、再次驗證時點、原子化要求、失敗處理
                                               Bundle 必須與正式 Run  
                                               實際使用的 Bundle 一致 

  RP-33～34         Run Metadata Validation    曾討論 Run Metadata    必要欄位、驗證條件、失敗處理
                                               驗證                   

  RP-35             `PENDING_VALIDATION`       該狀態曾被討論         所屬實體、進入／離開條件、狀態轉換

  RP-36             Validation Record          曾討論 Validation      Schema、不可變性、與 Run 關係
                                               Record                 

  RP-37             Run Validity               與 Execution Status    完整 Enum、初始值及狀態轉換
                                               分離的方向             

  RP-38             Validation Failure         Validation Failure     分類、例外及 Incident 要求
                                               主題曾被討論           

  RP-39             `validityIncidentStatus`   與原始 `runValidity`   Enum、Incident lifecycle、欄位關係
                                               分離的方向             

  RP-40             INVALID → VALID            Incident               合法重新驗證流程及新 Run 與原 Run 關係
                                               關閉不得自動恢復原始   
                                               INVALID                
  ------------------------------------------------------------------------------------------------------------------------

不得自行指定 TTL 數值、狀態 Enum、轉換條件、Incident lifecycle 或 TOCTOU
實作方案。

## 6. 本次更新對七份既有文件的影響

  -----------------------------------------------------------------------
  文件                                必要更新
  ----------------------------------- -----------------------------------
  Historical Decision Recovery v0.1   保留原版；後續另發 v0.2，補入 G
                                      索引及 RP-01～21 摘要的來源定位

  Technical Requirements Register     可補上 G-01～G-12
  v0.1                                歷史索引，但不得把索引當正式定義

  Traceability Matrix v0.1            G-01～G-12
                                      可填歷史索引名稱；RP-01～21
                                      可填摘要映射，狀態仍為
                                      SUMMARY-TRACEABLE

  Engineering Proposal Template v0.1  無需改變模板

  Engineering Review Checklist v0.1   無需改變核准閘門

  Core SPEC Assembly Framework v0.1   Chapter 2 可放入 G
                                      索引表，但正式條文仍保持
                                      UNKNOWN／待恢復

  Source Evidence Register v0.1       本文件為其 v0.2 更新版
  -----------------------------------------------------------------------

## 7. 下一步恢復順序

1.  **G-01～G-12：** 先把本版索引與原始 G
    討論逐條比對，恢復正式名稱及定義。
2.  **RP-01～RP-21：**
    以本版摘要作為搜尋索引，逐項找回原始問題、選項、回答及最後確認。
3.  **RP-22～RP-30：** 找回原文後才建立逐項主題對應。
4.  **RP-31～RP-40：** 優先找回 TTL、TOCTOU、Validation、Run Validity
    的原始狀態規則。
5.  **E-01～E-09：** 找回原始題目，確認哪些結果由 SPEC
    規範、哪些交由工程提案。

## 8. 不可變更的證據規則

-   本版新增的 G 名稱只是歷史索引，不是正式條文。
-   RP 摘要不是原始逐項決策。
-   不得由摘要主題順序推定 RP-22～RP-30 的逐項映射。
-   不得把 K-12 replacement contract 說成 2026-10-28 原始 Sprint Retry
    contract。
-   不得把 K3-K4 文件當成 P0-1 RP 原始決策來源。
-   不得把工程提案或程式現況反向改寫成使用者治理決策。

## 9. 版本紀錄

  ------------------------------------------------------------------------
  版本                    日期                    更新
  ----------------------- ----------------------- ------------------------
  v0.1                    2026-11-08              建立來源清冊及恢復欄位

  v0.2                    2026-11-08              從 Historical Decision
                                                  Recovery & Handoff v0.1
                                                  取回 G-01～G-12
                                                  歷史索引及 RP-01～RP-21
                                                  摘要；明確保留 S4
                                                  證據等級
  ------------------------------------------------------------------------

**目前狀態：SOURCE RECOVERY IN PROGRESS。**
