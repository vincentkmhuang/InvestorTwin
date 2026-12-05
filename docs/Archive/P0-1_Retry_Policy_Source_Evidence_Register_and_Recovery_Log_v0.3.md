# P0-1 Retry Policy｜Source Evidence Register & Recovery Log v0.3

-   更新日期：2026-11-08
-   文件性質：原始來源清冊、證據定位與恢復工作紀錄
-   狀態：SOURCE RECOVERY IN PROGRESS
-   基礎版本：v0.2
-   本版更新：整合 Historical Decision Recovery & Handoff v0.1 中
    RP-31～RP-53 的可追溯內容、E-01～E-09
    分類邊界，以及歷史來源時間索引。
-   **本版不是原始逐項決策紀錄，也不是正式 P0-1 Core SPEC。**

------------------------------------------------------------------------

## 1. 本版新增的證據來源

本版直接檢查既有文件：

`P0-1_Retry_Policy_Historical_Decision_Recovery_and_Handoff_v0.1.md`

該文件共 437 行。本次讀取其
RP-14～RP-53、禁止補完項目、來源時間索引及交接結論。

證據等級仍為 **S4（歷史摘要／交接文件）**。本次沒有取得新的 S1
原始訊息或完整 S2 原始對話截圖，因此不提升原始決策證據等級。

## 2. G-01～G-12 狀態

沿用 v0.2 的歷史索引，不將索引名稱視為正式定義。

  G ID   歷史索引名稱／主題                         狀態
  ------ ------------------------------------------ -------------------
  G-01   Retry Policy / Ledger Recovery Scope       SUMMARY-TRACEABLE
  G-02   Allowlist                                  SUMMARY-TRACEABLE
  G-03   Retry Budget                               SUMMARY-TRACEABLE
  G-04   Verdict / Persistence                      SUMMARY-TRACEABLE
  G-05   Final Judgement                            SUMMARY-TRACEABLE
  G-06   Policy Bundle                              SUMMARY-TRACEABLE
  G-07   Preflight Gate                             SUMMARY-TRACEABLE
  G-08   Record / Ledger Isolation                  SUMMARY-TRACEABLE
  G-09   Preflight-Run Linkage                      SUMMARY-TRACEABLE
  G-10   Validity / Execution Separation            SUMMARY-TRACEABLE
  G-11   `runValidity` / `validityIncidentStatus`   SUMMARY-TRACEABLE
  G-12   Audit Fields                               SUMMARY-TRACEABLE

原始正式名稱、定義、治理文字、適用範圍、例外、優先順序及 RP
對應仍未完整恢復。

## 3. RP-01～RP-21

沿用 v0.2 逐項摘要，不重複改寫。這 21
項目前只有治理方向摘要，原始問題、完整選項、使用者回答及最終確認尚未逐項定位。

特別限制：D-11 file-lock retry 最多 5 次額外 Retry、間隔
500ms，是特定錯誤規則，不得擴張為通用預設。

## 4. RP-22～RP-30

目前可追溯主題包括 Release Compatibility、Runner 支援／相容性、Policy
Version、SHA-256／Bundle Hash、Preflight、成功／失敗紀錄、Append-only
歷史紀錄及 Hash-Run 關聯。

**不得依主題出現順序推定 RP-22～RP-30 的逐項映射。**
原始問題、選項、使用者回答及確認仍未恢復。

## 5. RP-31～RP-40：Preflight 與 Run Validity

  ----------------------------------------------------------------------------------------------------------------------------
  RP                         可追溯方向                     尚未恢復／不得推定
  -------------------------- ------------------------------ ------------------------------------------------------------------
  RP-31 Preflight TTL        Preflight 結果可能有有效期限   TTL 數值、起算點、到期判定、到期處理、環境變更處理

  RP-32 TOCTOU               Preflight 驗證的 Bundle        鎖定／固定方式、再次驗證時點、原子化要求、失敗處理
                             必須與正式 Run 實際使用的      
                             Bundle 一致                    

  RP-33～34 Run              曾討論 Metadata                必要欄位、驗證條件、時機、失敗分類及恢復方式
  Metadata／Pre-Run          驗證及驗證失敗阻止執行的方向   
  Validation                                                

  RP-35 `PENDING_VALIDATION` 該狀態曾被提出，涉及           所屬實體、進入／離開條件、成功／失敗／未完成／逾時及重新驗證轉換
                             Preflight、Run Validity        
                             及驗證結果                     

  RP-36 Validation Record    曾討論 Validation Record 及    定義、必要欄位、不可變性、與 Run Validity／Incident 的關係
                             Preflight／Run 驗證紀錄關係    

  RP-37 Run Validity         Run Validity 與 Execution      完整 Enum、初始值、VALID／INVALID 判定條件及狀態轉換
                             Status 分離                    

  RP-38 Validation Failure   Validation failure 納入 Run    完整分類、是否全部導致 INVALID、補正例外及 Incident 要求
                             Validity 治理                  

  RP-39 `runValidity` 與     兩者分離；前者保存 Run         完整 Enum、Incident 建立／關閉條件、多次 Incident 規則及欄位關係
  `validityIncidentStatus`   本身有效性判定，後者表達後續   
                             Incident 處理狀態              

  RP-40 INVALID → VALID      Incident 關閉不得自動將原始    合法重新驗證流程、新 Run 有效性及新舊 Run 關係
                             INVALID 改為 VALID；保留原始   
                             `runValidity`                  
  ----------------------------------------------------------------------------------------------------------------------------

**RP-40 的界線必須保留：**禁止因 Incident 關閉而直接／自動 INVALID →
VALID，不得擴張成永遠不允許重新驗證，或永遠不能建立新的有效 Run。

## 6. RP-41～RP-53：Adjacent Governance

### 6.1 範圍分類

RP-41～RP-53 已確認屬於 **P0-1 Adjacent Governance**，不納入 P0-1 Core
SPEC 主體。這不代表不重要、不需治理或可以刪除。

### 6.2 可追溯主題索引

  -----------------------------------------------------------------------------------
  RP                      歷史摘要主題             原始問答狀態
  ----------------------- ------------------------ ----------------------------------
  RP-41                   Check                    摘要可追溯，原始問題／選項未恢復
                          不自動改判；Incident     
                          關閉不自動改變原始       
                          Check／Run Validity      

  RP-42                   Run Validity Incident    UNKNOWN
                          建立與處理範圍           

  RP-43                   Incident                 UNKNOWN
                          關閉條件及關閉紀錄       

  RP-44                   已關閉 Incident          UNKNOWN
                          後續出現新證據時的處理   

  RP-45                   Incident 關係類型        UNKNOWN

  RP-46                   Incident Linkage         UNKNOWN
                          權威紀錄與欄位           

  RP-47                   Linkage                  UNKNOWN
                          方向性、循環限制及驗證   

  RP-48                   Linkage 建立失敗時的     UNKNOWN
                          Failure Record           

  RP-49                   Linkage                  UNKNOWN
                          不直接刪除或覆寫，使用   
                          Correction Event         

  RP-50                   Correction Event         UNKNOWN
                          欄位及不可變性           

  RP-51                   Correction               UNKNOWN
                          前置驗證與併發控制       

  RP-52                   Correction Chain         UNKNOWN
                          後續修正及歷史保留       

  RP-53                   Correction Chain         UNKNOWN
                          深度、循環及完整性異常   
  -----------------------------------------------------------------------------------

以上 RP-42～RP-53
只作為來源定位線索，不代表已恢復原始問題、完整選項或使用者逐項回答。不得把主題索引中的欄位、關係類型或流程直接宣稱為正式決策。

## 7. E-01～E-09：Engineering TBD

已確認的分類邊界：

-   E-01～E-09 屬於 Engineering TBD。
-   Core SPEC 應定義必須達成的結果與限制，不指定完整工程實作方案。
-   各 E 項目的原始題目、個別治理限制及工程方案仍待逐項來源核對。
-   不得把其他文件的 TBD-01～TBD-15 直接等同
    E-01～E-09；目前沒有經原始來源確認的映射。

  E ID   原始題目   治理限制   工程方案   狀態
  ------ ---------- ---------- ---------- ------
  E-01   未恢復     待核對     TBD        Open
  E-02   未恢復     待核對     TBD        Open
  E-03   未恢復     待核對     TBD        Open
  E-04   未恢復     待核對     TBD        Open
  E-05   未恢復     待核對     TBD        Open
  E-06   未恢復     待核對     TBD        Open
  E-07   未恢復     待核對     TBD        Open
  E-08   未恢復     待核對     TBD        Open
  E-09   未恢復     待核對     TBD        Open

## 8. 歷史來源時間索引

下列時間來自 Historical Decision Recovery & Handoff v0.1
的歷史來源索引。它們是定位線索，不等同原始訊息已取得。

  -------------------------------------------------------------------------------------------------------------------
  日期／時間        來源／討論           可支持內容                                限制
  ----------------- -------------------- ----------------------------------------- ----------------------------------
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

  2026-11-08        Investor Twin        補充歷史摘要、缺口與分類線索              搜尋截圖／摘要不等於完整原始對話
                    對話搜尋結果與截圖                                             
  -------------------------------------------------------------------------------------------------------------------

## 9. 不可混用的來源與決策

1.  K-12A～K-12G 是後來重建的 Retry replacement contract，不是
    2026-10-28 原始 Sprint Retry contract。
2.  K3-K4 Integration Report 是後續 Run／Ledger／Execution Completeness
    工程設計，不能取代 P0-1 RP 原始決策。
3.  P0 第二批 B2～B7 決策文件屬於另一批工作，不是 P0-1 Retry Policy
    原始決策。
4.  Investor Twin Handbook 可支持文件層級與治理原則，不等於 G／RP
    逐項原始決策。
5.  程式碼、Cursor、工程工具的實際行為不是使用者原始治理決策。
6.  工程建議或 AI 摘要不得改寫成使用者已確認的治理決策。

## 10. 本輪搜尋／檢查結論

本輪已檢查文件庫中既有的 Historical Decision Recovery & Handoff
v0.1、Source Evidence Register v0.2、Traceability Matrix v0.1 及 Core
SPEC Assembly Framework v0.1。

本輪新增的是既有 S4 歷史摘要的整理與交叉核對，**沒有找到新的 G／RP
原始問答來源**。因此：

-   不提升 G-01～G-12 的原始證據等級。
-   不提升 RP-01～RP-53 的原始問答恢復狀態。
-   不宣稱 E-01～E-09 原始題目已恢復。
-   不建立未經原始證據支持的 G／RP 映射。
-   不要求使用者重做已完成的搜尋程序。

## 11. 後續處理原則

1.  保留目前已找到的來源及摘要，不再重複搜尋同一批資料。
2.  只有出現新的原始對話、原始截圖或可回查來源時，才更新相應項目的證據等級。
3.  若未來原始來源確實無法取得，將個別標記 NOT
    LOCATED；不得以摘要補成原始決策。
4.  G-01～G-12、E-01～E-09、RP-01～RP-53
    的正式範圍分類維持既有確認結果。
5.  本文件不授權修改 Core SPEC、程式碼、測試、Git 或部署。

## 12. 版本紀錄

  ------------------------------------------------------------------------------------------------------
  版本                    日期                    更新
  ----------------------- ----------------------- ------------------------------------------------------
  v0.1                    2026-11-08              建立來源清冊及恢復欄位

  v0.2                    2026-11-08              取回 G-01～G-12 歷史索引及 RP-01～RP-21 摘要

  v0.3                    2026-11-08              整合 RP-31～RP-53 摘要、E-01～E-09
                                                  分類邊界及歷史來源時間索引；標示本輪未找到新原始問答
  ------------------------------------------------------------------------------------------------------

**目前狀態：SOURCE RECOVERY IN PROGRESS。**
