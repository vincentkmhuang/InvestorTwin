# P0-1 Retry Policy｜Traceability Matrix v0.3 Second Consistency Audit v0.1

-   核對對象：`P0-1_Retry_Policy_Source_to_Requirement_Traceability_Matrix_v0.3.md`
-   基準文件：`P0-1_Retry_Policy_Technical_Requirements_and_Engineering_TBD_Register_v0.1.md`
-   輔助核對：同一 Register 內的 TR、TBD、AC 原始定義；v0.3 自身的
    RP→TR、TR→TBD、TR→AC 三層關係。
-   狀態：WORKING AUDIT --- NOT APPROVED
-   範圍：文件一致性檢查；未修改 Library 原始文件、Repository 或程式碼。

## 1. 結論

v0.3 已比 v0.2 更忠實於 Register 的 TBD／AC
編號，但**仍有幾個跨層追溯錯誤，以及文件版本資訊未更新完整**。不建議直接作為工程交接版。

本輪確認的主要問題：

1.  RP-07 對 TR-017、TR-019 的映射不受 RP-07 主張支持。
2.  RP-16 對 TR-025 的映射過度延伸；「Ledger write recovery 不得重跑
    Check」主要由 RP-15 支持。
3.  RP-31（TTL）映射到 TR-013、TR-014 不成立；這兩列只規定 Preflight
    必須執行及失敗阻止 Run，沒有 TTL 數值或到期語意。
4.  RP-32（TOCTOU）映射到 TR-015 不成立；TR-015 的正式標題是不得
    fallback 到舊版或預設 Policy，並非 TOCTOU。
5.  v0.3 將 TBD-06（TOCTOU）保留為 TR-015
    的條件式候選，仍然造成錯誤暗示；目前應列為
    `NO-EXPLICIT-TR`／需求覆蓋缺口。
6.  AC-02 的 TR-010 關係只能視為部分支持：TR-010 要求 Run 記錄 Policy
    Version ID 與 SHA-256，並未單獨規定 Preflight 必須驗證該
    SHA；驗證阻止 Run 的部分應由 TR-013／TR-014 與原始 RP-07 支持。
7.  AC-15、AC-17 已標 UNVERIFIED，方向正確，但應明確列為 Register
    的需求覆蓋缺口，不應保留可能讓人誤以為已有 TR 的弱映射。
8.  v0.3 文件抬頭的修訂目的仍沿用 v0.2 audit 說明，版本紀錄也未新增
    v0.3，屬文件治理缺漏。

## 2. 發現事項

  -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  Audit ID       嚴重度         v0.3 位置／寫法              問題                                                       修正方向
  -------------- -------------- ---------------------------- ---------------------------------------------------------- ---------------------------------------------------------
  V3-01          HIGH           §3.1 RP-07 →                 RP-07 是 Policy Preflight                                  RP-07 限縮至 TR-013、TR-014、TR-015；TR-017 應由
                                TR-013、014、015、017、019   載入／驗證、缺檔／SHA／格式／解析失敗阻止正式 Run、不得    RP-10；TR-019 應由 RP-11。
                                                             fallback。它不支持 Failure Record UUID（TR-017）或 Failure 
                                                             Record 寫入失敗處理（TR-019）。                            

  V3-02          HIGH           §3.1 RP-16 → TR-024、TR-025  RP-16 支持 Verdict Generated 與 Check Event Persisted      RP-16 限縮至 TR-024；TR-025 改由 RP-15 支持，RP-16
                                                             分離，以及 Verdict 形成不以 Ledger 寫入成功為前提。TR-025  可列為背景交叉支持但不得標直接支持。
                                                             的「Ledger write recovery 不得重跑 Check」主要是 RP-15     
                                                             的明確摘要主張。                                           

  V3-03          HIGH           §3.3 RP-31 → TR-013、TR-014  RP-31 的主題是 Preflight TTL；TR-013／014 沒有 TTL         RP-31 對 TR-013／014 改為 NO-MAPPING；TTL 保留
                                                             數值、起算點、到期條件或例外。                             TBD-05／AC-14，並標示目前缺少明確 TR。

  V3-04          HIGH           §3.3 RP-32 → TR-015          RP-32 是 TOCTOU，TR-015 是 no-fallback。兩者不是同一需求。 移除 RP-32→TR-015；TOCTOU 應標 `NO-EXPLICIT-TR`，不得把
                                                                                                                        TR-015 當作 TOCTOU 需求。

  V3-05          HIGH           §5.2 TR-015 → TBD-06（若此   TR-015 原文是「不得自動 fallback 到舊版或預設              TR-015→TBD-06 改為 NO-EXPLICIT-TBD；TOCTOU 留在
                                TR 涵蓋 TOCTOU）             Policy」，並無 TOCTOU                                      TBD-06，並標示缺少明確 TR。
                                                             語意。條件式映射仍可能在後續交接中被誤讀成既有追溯。       

  V3-06          MEDIUM         §6 AC-02 → TR-010、TR-014    TR-010 是 Run 記錄 Policy Version ID 與 SHA-256；AC-02 是  AC-02 以 TR-013／TR-014 作阻止 Run 的驗收主體；TR-010
                                                             Preflight Policy SHA 不符時阻止 Run。TR-010 不等於 SHA     僅列為 Hash metadata 的輔助關聯，並標 PARTIAL。
                                                             驗證／拒絕行為。                                           

  V3-07          MEDIUM         §6 AC-15 → TR-015（候選）    AC-15 是 TOCTOU；TR-015 是 no-fallback。這個候選關係即使標 移除 TR-015 候選；標
                                                             UNVERIFIED 仍會造成錯誤暗示。                              `UNMAPPED-AC / REQUIREMENT-COVERAGE-GAP`。

  V3-08          MEDIUM         §6 AC-17 → TR-027（候選）    AC-17 是 Validation Record 缺失；TR-027 是 Run Validity 與 移除 TR-027 候選；標
                                                             Execution Status 分離。TBD-10 有 Validation Record         `UNMAPPED-AC / REQUIREMENT-COVERAGE-GAP`，並記錄 TBD-10
                                                             主題，但 Register 的 TR 表沒有明確的 Validation Record     尚缺明確 TR。
                                                             缺失需求。                                                 

  V3-09          MEDIUM         §5.2 TR-027 → TBD-09、TBD-10 TR-027 的原文是 Run Validity 與 Execution Status           不應把兩個 TBD 映射成 TR-027 的已知子需求；改列
                                                             分開；TBD-09 是 `PENDING_VALIDATION` 狀態、TBD-10 是       `POTENTIAL-RELATED / UNVERIFIED`，並標明 Register
                                                             Validation Record。這兩個子議題來自 RP-35／RP-36，但       缺少獨立 TR。
                                                             TR-027 本身沒有明列這些內容。                              

  V3-10          MEDIUM         §5.2 TR-028 → TBD-11、TBD-12 TR-028 只寫「保留原始 `runValidity`」；TBD-11 Enum 與      保留為工程議題候選，但關係標
                                                             TBD-12 狀態轉換是合理待決議題，但不是 TR-028               PARTIAL／UNVERIFIED；不得聲稱 TR-028 已覆蓋完整 Enum
                                                             原文已完整要求的內容。                                     與轉換規則。

  V3-11          MEDIUM         §5.2 TR-029 → TBD-13         TR-029 要求另設 `validityIncidentStatus`；TBD-13 是完整    保留候選關係，但明確標示「只涉及狀態欄位分離；Lifecycle
                                                             Incident lifecycle。欄位分離不代表完整 lifecycle 已被      需求未完整映射」。
                                                             TR-029 覆蓋。                                              

  V3-12          MEDIUM         §5.2 TR-030 → TBD-13、TBD-14 TR-030 只規定 Incident 關閉不得自動把 INVALID 改成         TBD-13 可列局部關聯；TBD-14 應標 `UNVERIFIED`，不得視為
                                                             VALID；重新驗證及新 Run 關係仍 UNKNOWN。                   TR-030 已涵蓋重新驗證需求。

  V3-13          LOW            文件抬頭修訂目的             仍寫「依據 Traceability Matrix Consistency Audit v0.1      更新為 v0.3 實際修訂目的。
                                                             修正」，與 v0.3 實際依 Register consistency audit 重建     
                                                             TBD／AC 不符。                                             

  V3-14          LOW            §9 版本紀錄                  版本紀錄未列 v0.3；文件標題為 v0.3，但變更歷史停在 v0.2。  增加 v0.3 記錄，並簡述 TBD／AC 重建。

  V3-15          LOW            §1.1 Evidence labels         v0.3 定義 ORIGINAL-DECISION 等通用標籤，但 TR Register     加註「矩陣關係／來源分級」與「Register Evidence
                                                             原始 Evidence Label                                        Label」為不同分類系統；不得用本矩陣標籤覆寫 Register
                                                             集合不同。若不說明，讀者可能誤以為兩者是同一套正式標籤。   原標籤。
  -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

## 3. Register 內部覆蓋缺口（不等於矩陣錯誤）

下列是 Register 本身的需求覆蓋問題；矩陣應如實呈現，不應自行補出新 TR：

  ---------------------------------------------------------------------------------------------------------------------------
  Gap ID            Register 主題                 現有 TR 覆蓋       現況
  ----------------- ----------------------------- ------------------ --------------------------------------------------------
  GAP-01            TBD-05 Preflight TTL／AC-14   TR-013～TR-015     沒有明確 TTL TR；UNKNOWN。
                    TTL 到期                      僅涵蓋             
                                                  Preflight、阻止    
                                                  Run、no-fallback   

  GAP-02            TBD-06 TOCTOU／AC-15          TR-015 是          沒有明確 TOCTOU TR；UNKNOWN。
                                                  no-fallback        

  GAP-03            TBD-09                        TR-027 只寫 Run    缺少狀態所屬實體及轉換需求；UNKNOWN。
                    `PENDING_VALIDATION`／AC-16   Validity 與        
                                                  Execution Status   
                                                  分離               

  GAP-04            TBD-10 Validation             TR-027～TR-031     缺少明確 TR；UNKNOWN。
                    Record／AC-17                 沒有明確寫出       
                                                  Validation Record  
                                                  缺失行為           

  GAP-05            TBD-04 Runner compatibility   TR-005 是 Runner   權限邊界不等於版本相容性；相容矩陣、最低版本等仍無明確
                                                  不得擴大 Retry     TR。
                                                  權限               

  GAP-06            TBD-07 Preflight success      TR-013～TR-020     是否需要成功紀錄及其欄位，尚無明確 TR。
                    record                        主要是 Preflight   
                                                  與 Failure Record  
  ---------------------------------------------------------------------------------------------------------------------------

## 4. Evidence Label 分層提醒

Register §2.2 定義的正式 Evidence Label 為：

-   `CONFIRMED-SCOPE`
-   `SUMMARY-TRACEABLE`
-   `PARTIAL`
-   `UNKNOWN`
-   `ENGINEERING-TBD`
-   `NOT-AUTHORIZED`

矩陣 v0.3 使用的 `ORIGINAL-DECISION`、`CROSS-CHECK`、`UNVERIFIED`
等，是矩陣內的來源／關係分類，並非 Register §2.2 的原始 Evidence Label。

尤其 TR-006 在 Register 中仍是 `CONFIRMED-SUMMARY`，這個字串不在 §2.2
清單內。應保留原文並列為標籤治理問題，不得自行改成
`SUMMARY-TRACEABLE`，也不得因矩陣採用另一套分類而覆蓋。

## 5. 下一版修正建議

下一版建議命名：

`P0-1_Retry_Policy_Source_to_Requirement_Traceability_Matrix_v0.4.md`

只需做針對性修正，不必推翻 v0.3：

1.  修正 RP-07、RP-16、RP-31、RP-32 的 RP→TR 錯配。
2.  移除 TR-015→TBD-06 的條件式映射；將 TOCTOU 標示為無明確 TR。
3.  修正 AC-02 的驗證範圍，移除 AC-15→TR-015、AC-17→TR-027 的弱映射。
4.  對 TBD-09～TBD-14 相關 TR 關係加上「只支持局部子議題」的限制。
5.  加入 GAP-01～GAP-06，明確區分矩陣錯誤與 Register 自身缺少需求覆蓋。
6.  更新文件修訂目的及版本紀錄。
7.  清楚區分矩陣來源分類與 Register Evidence Label。

## 6. 最終判定

**v0.3 的 AC 編號已依 Register 原文恢復，TBD 主題也大致對齊；但 RP→TR
與跨層追溯仍有錯配，且 Register 本身存在
TTL、TOCTOU、PENDING_VALIDATION、Validation Record 等需求覆蓋缺口。**

建議以 v0.3 為底稿建立 v0.4 針對性修正版。不得把本稽核列出的 GAP
自動轉成新的使用者決策或新增 TR；應保留為待治理／工程確認事項。

**文件狀態：WORKING AUDIT --- NOT APPROVED**
