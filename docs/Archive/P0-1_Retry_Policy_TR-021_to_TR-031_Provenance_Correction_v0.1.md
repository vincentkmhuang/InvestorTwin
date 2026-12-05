# P0-1 Retry Policy｜TR-021～TR-031 Provenance Correction v0.1

**狀態：WORKING DRAFT｜依 Technical Requirements Register v0.1
原文校正；原始 RP 逐項問答仍未恢復。**

## 1. 校正原則

本文件依
`P0-1_Retry_Policy_Technical_Requirements_and_Engineering_TBD_Register_v0.1.md`
第 4.4、4.5 節的 TR 編號、需求文字及來源標記整理。

-   不以摘要補寫原始問題、選項或使用者回答。
-   RP 欄位是內容相符的歷史摘要線索，不宣稱已證明精確的一對一原始映射。
-   K/D 與 K-12 僅作後續交叉參照，不取代 P0-1 原始 RP。
-   `PARTIAL`、`SUMMARY-TRACEABLE` 保持原文件標記，不擅自升級。
-   不補造狀態 Enum、Schema、狀態機、Incident 生命週期或工程實作。

## 2. TR-021～TR-026｜Verdict 與 Persistence

  ---------------------------------------------------------------------------------------------------------------------------------------
  TR             Technical Requirements     原文件標記          歷史 RP 摘要內容對照     K/D／後續契約交叉參照及限制
                 Register v0.1 的需求                                                    
  -------------- -------------------------- ------------------- ------------------------ ------------------------------------------------
  TR-021         Execution Error 與 Check   SUMMARY-TRACEABLE   RP-14：Runner 分開回報   K-12B 是後續 replacement contract
                 Verdict 必須分開表達                           Execution Error 與 Check 的錯誤分類輸入；不可替代 RP-14 原始問答
                                                                Verdict；中央 Retry      
                                                                Policy                   
                                                                只處理尚未產生正式       
                                                                Verdict 的合格執行錯誤   

  TR-022         Retry eligibility          SUMMARY-TRACEABLE   RP-15：依正式 Check      K-12A／B
                 取決於正式 Verdict                             Verdict                  可作後續交叉參照；不可由此自行補出所有錯誤情境
                 是否已產生                                     是否已產生判斷，不是依   
                                                                Check 是否已開始         

  TR-023         已完成 Check 的明確 FAIL   SUMMARY-TRACEABLE   RP-15：正式 FAIL 不得    K-3 D-03 Waiver 是獨立事件並保留原 FAIL；K-12D
                 不得 Retry 覆蓋                                Retry；PASS 後 Ledger    是後續 replacement contract。Waiver、Retry
                                                                寫入失敗不得重跑 Check   不可混為一談
                                                                以掩蓋 Persistence 問題  

  TR-024         Verdict Generated 與 Check SUMMARY-TRACEABLE   RP-16：Check             K-3 D-07 是 Ledger Integrity 與 Parent PASS
                 Event Persisted 必須分離                       完成判斷並形成           的後續規則；不能替代 Verdict 生成定義
                                                                PASS／FAIL 時 Verdict    
                                                                即成立，不以 Check Event 
                                                                是否成功寫入 Ledger      
                                                                為條件                   

  TR-025         Ledger write recovery      SUMMARY-TRACEABLE   RP-15、RP-17：已產生     K-3 D-06／D-07／D-09
                 不得重跑 Check                                 Verdict 後不得重跑       是不同層次的後續決策，僅作相容性檢查
                                                                Check；Ledger write      
                                                                recovery 另行處理        

  TR-026         Ledger                     SUMMARY-TRACEABLE   RP-17：Ledger write      K-3 D-07 支持 Parent 不得 PASS
                 寫入持續失敗時，必須保留                       recovery 仍失敗時記錄    的後續治理方向；anomaly schema、修復及狀態機仍
                 Integrity anomaly                              Ledger Integrity         UNKNOWN
                                                                anomaly，並遵循 Parent   
                                                                不得 PASS                
  ---------------------------------------------------------------------------------------------------------------------------------------

### 2.1 不可混淆的兩個事實

1.  **Verdict Generated**：Check 已完成判斷並形成 PASS／FAIL。
2.  **Check Event Persisted**：相應事件已成功寫入 Ledger。

兩者不能視為同一事件。Ledger 寫入失敗不能反向抹除已形成的
Verdict，也不能成為重跑 Check、改變既有判定的理由。

但事件 Schema、寫入順序、交易邊界及 Ledger Recovery
完整流程，仍不能僅由摘要補齊。

## 3. TR-027～TR-031｜Run Validity

  ------------------------------------------------------------------------------------------------------------------------------------------
  TR             Technical Requirements     原文件標記          歷史 RP 摘要內容對照              K/D／後續契約交叉參照及限制
                 Register v0.1 的需求                                                             
  -------------- -------------------------- ------------------- --------------------------------- ------------------------------------------
  TR-027         Run Validity 與 Execution  PARTIAL             RP-37：Run Validity 與 Execution  K-7 legacy report 無 runId 不得推定
                 Status 分開                                    Status 是不同維度；Run Validity   validity，是後續相容性參照；完整
                                                                表達有效性，Execution Status      Enum／初始值 UNKNOWN
                                                                表達執行狀態／結果                

  TR-028         保留原始 `runValidity`     PARTIAL             RP-39～RP-40 摘要提及保留原始     欄位
                                                                `runValidity`，Incident           Schema、初始值、更新來源及可否重新驗證仍
                                                                狀態不得反向改寫原始 Run Validity UNKNOWN

  TR-029         另設                       PARTIAL             RP-39：`validityIncidentStatus`   完整 Enum、生命週期、Incident 與 Run
                 `validityIncidentStatus`                       與 `runValidity`                  關聯及多次 Incident 規則 UNKNOWN
                                                                分離；前者表達後續有效性 Incident 
                                                                的處理狀態                        

  TR-030         Incident                   SUMMARY-TRACEABLE   RP-40：不得因 Incident            不代表永遠禁止重新驗證，也不代表新 Run
                 關閉不得自動把原始 INVALID                     關閉而自動恢復原始 Run            永遠不能取得 VALID；RP-40
                 改為 VALID                                     Validity；原始 `runValidity`      對這些問題明確保留 UNKNOWN
                                                                必須保留                          

  TR-031         不得因 Run Execution       PARTIAL             RP-37／RP-38 摘要方向：Run        K-7 是後續相容性參照；完整 Validation
                 完成而推定 Run Validity                        Validity 與 Execution Status      Failure 分類及有效性判定流程 UNKNOWN
                 有效                                           分離；不能只因 Run                
                                                                執行完成就推定有效                
  ------------------------------------------------------------------------------------------------------------------------------------------

## 4. Run Validity 的語意邊界

以下三個維度必須分開：

-   **Execution Status**：Run 的執行狀態／結果。
-   **Run Validity**：Run 是否符合有效性要求。
-   **Ledger Integrity**：事件紀錄的完整性／一致性。

目前可以保留的方向： - Run 完成不等於 Run Validity 自動有效。 -
`runValidity` 與 `validityIncidentStatus` 不得合併成單一欄位。 -
Incident closure 不得自動把原始 INVALID 改成 VALID。 -
禁止自動／直接恢復，不可擴張解讀為永遠禁止重新驗證或建立新的有效 Run。

目前仍 UNKNOWN： - Run Validity 完整 Enum、初始值及每一狀態語意。 -
Validation Failure 完整分類、例外及是否必須建立 Incident。 -
`PENDING_VALIDATION` 所屬實體及進出條件。 - Validation Record
欄位、不可變性及與 Run 的關係。 - Incident 建立、更新、關閉、重開及多
Incident 規則。 - INVALID 後重新驗證流程及新舊 Run 關係。

## 5. 工程 TBD 邊界

Technical Requirements Register v0.1 第 5 節的相關 TBD 不可由本次 TR
對照自行補完：

  ----------------------------------------------------------------------------------------
  TBD                     主題                    目前仍待決事項
  ----------------------- ----------------------- ----------------------------------------
  TBD-09                  `PENDING_VALIDATION`    狀態所屬實體、進入／離開條件及轉換

  TBD-10                  Validation Record       定義、欄位、不可變性及與 Run 的關係

  TBD-11                  Run Validity Enum       完整值、初始值及每個狀態的語意

  TBD-12                  Validity 狀態轉換       觸發事件、轉換條件、禁止轉換及優先順序

  TBD-13                  Incident lifecycle      建立、更新、關閉、重新開啟及關聯規則

  TBD-14                  INVALID 後重新驗證      新 Run 是否可重新取得 VALID，以及與原
                                                  Run 的關係
  ----------------------------------------------------------------------------------------

不得將 TBD-09～TBD-14 直接改寫成已核准的技術方案，也不得把它們與 P0-1
E-01～E-09 建立未經證實的編號映射。

## 6. v0.1 Provenance Register 的修正要求

上一份 `TR-001_to_TR-031_Provenance_Register_v0.1` 對 TR-021～TR-031
的部分描述，也不能直接沿用為精確原文映射。使用本文件時： -
TR-021～TR-026 以本文件第 2 節為準。 - TR-027～TR-031 以本文件第 3
節為準。 - RP-41 的 Check 不自動重判線索屬 Adjacent
Governance；不得拿它替代 TR-027～TR-031 的 Run Validity 條目。 - TR-031
的原始標記是 `PARTIAL`，不得因 RP-37／RP-38 有摘要方向而升級成
`SUMMARY-TRACEABLE`。

## 7. 結論

本文件完成 TR-021～TR-031
的原文編號、需求文字、來源標記與歷史摘要線索校正。它沒有恢復原始 RP
問答，也沒有補齊 Run Validity 狀態機或工程 TBD。後續應以 TR-001～TR-020
Provenance Correction v0.2 與本文件共同取代先前 v0.1 Provenance Register
中相應的錯置對照。
