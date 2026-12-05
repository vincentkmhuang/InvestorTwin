# P0-1 Retry Policy｜Consistency Remediation Proposal v0.2

-   日期：2026-11-08
-   依據：Cross-Document Consistency Audit v0.1、Consistency Remediation
    Proposal v0.1，以及 TR-001～TR-031 交叉核對
-   性質：文件治理修正提案／不代表已套用
-   狀態：PROPOSED --- NOT APPLIED
-   適用範圍：Technical Requirements Register、Traceability
    Matrix、Source Evidence Register、Core SPEC Assembly Framework
    及相關審查文件

> 本文件只提出文件一致性修正，不新增使用者治理決策，不恢復不存在的原始問答，不核准
> Core SPEC，也不授權程式、測試、Git 或部署操作。

------------------------------------------------------------------------

## 1. 本版目的與處理原則

v0.1 已提出 AUD-01～AUD-03 的修正方向。本版納入後續 TR-001～TR-031
核對所發現的證據標記、來源分層及語意邊界問題，形成單一修正清單，避免分散處理。

共同原則：

1.  原始使用者問題、選項、回答及明確確認，優先於後續摘要。
2.  歷史摘要只能支持其實際記載的方向，不得補出原始問答。
3.  K／D 決策可作交叉檢查，不自動取代 P0-1 RP。
4.  K-12A～K-12G 是後續重建的 replacement contract，不得冒充 2026-10-28
    原始 Sprint contract 或 P0-1 原始 RP 決策。
5.  UNKNOWN、PARTIAL、SUMMARY-ONLY 及 UNVERIFIED-MAPPING
    必須保留其差異。
6.  文件修正不等於治理核准、SPEC 核准或實作授權。

## 2. 修正總表

  ---------------------------------------------------------------------------------------------------------------------------------------------------------
  編號           問題                                       涉及文件／位置           建議處理                                               狀態
  -------------- ------------------------------------------ ------------------------ ------------------------------------------------------ ---------------
  AUD-01／07     TR-006 使用未定義的 `CONFIRMED-SUMMARY`    Technical Requirements   保留原標記，先釐清其意義；不得自行替換或提升證據等級   NEEDS LABEL
                                                            Register v0.1，TR-006                                                           CONFIRMATION

  AUD-02／08     TR-021～TR-026 來源混合風險                Technical Requirements   逐條拆分 P0-1 RP 摘要、K／D 交叉決策、K-12 replacement DOCUMENTATION
                                                            Register、Traceability   contract 及 UNKNOWN                                    CHANGE PROPOSED
                                                            Matrix                                                                          

  AUD-03／09     RP-41 摘要混合 Check Verdict 與 Run        Source Evidence Register 分列兩項摘要線索，不宣稱原始決策關係已核實             WORDING
                 Validity                                   v0.3                                                                            CLARIFICATION

  AUD-10         TR-001～TR-031                             Technical Requirements   增加來源依據與可支持／不可推論欄位；不補造 G／RP 映射  TRACEABILITY
                 的來源及映射證據強度不足以直接作正式規範   Register、Traceability                                                          CLARIFICATION
                                                            Matrix                                                                          

  AUD-04         G-01～G-12 的正式定義與映射保持 UNKNOWN    Traceability             維持原狀                                               PASS --- NO
                                                            Matrix、Core SPEC                                                               CHANGE
                                                            Framework                                                                       

  AUD-05         E-01～E-09 不得直接映射 TBD-01～TBD-15     Technical Requirements   維持原狀                                               PASS --- NO
                                                            Register、Core SPEC                                                             CHANGE
                                                            Framework                                                                       

  AUD-06         RP-41～RP-53 屬 Adjacent Governance        Source Evidence          維持分類；不宣稱逐條原始問答已恢復                     PASS --- SCOPE
                                                            Register、Traceability                                                          ONLY
                                                            Matrix、Core SPEC                                                               
                                                            Framework                                                                       
  ---------------------------------------------------------------------------------------------------------------------------------------------------------

> AUD-07～AUD-10 是後續核對的補充／細化編號；AUD-01～AUD-03
> 原始編號仍保留。此編號關係僅為稽核索引，不是新增治理決策。

## 3. AUD-01／07｜TR-006 證據標記

### 現況

Technical Requirements Register v0.1 的 TR-006 使用
`CONFIRMED-SUMMARY`，但該文件第 2 節的狀態字典未定義此標記。Traceability
Matrix 另有 `CONFIRMED-DECISION-SUMMARY`，但不能因此推定兩者同義。

### 修正提案

-   不直接修改 TR-006。
-   在文件修訂紀錄中標示該欄位為「待確認的非字典標記」。
-   取得標記原意後，才決定是否改為既有狀態或新增明確定義。
-   不得把 D-11 的 file-lock 規則擴張成通用 Retry 預設。

### 不可推論

不得僅因 D-11 曾有明確決策，就將 TR-006 全部內容提升為原始 P0-1 RP
已完整確認；其適用錯誤碼、呼叫位置及技術落地仍須核對。

## 4. AUD-02／08｜TR-021～TR-026 逐條來源分層

### 4.1 必須新增的欄位

Technical Requirements Register 中 TR-021～TR-026 應逐條增加：

  --------------------------------------------------------------------------
  欄位                                記錄要求
  ----------------------------------- --------------------------------------
  P0-1 原始來源                       RP ID、原始對話位置；未取得則 UNKNOWN

  歷史摘要來源                        摘要文件名稱、摘要內容及證據等級

  K／D 交叉參照                       只列有依據的相關決策，並說明支持範圍

  K-12 交叉參照                       明確標示 replacement
                                      contract，不得當成 P0-1 原始來源

  可支持範圍                          每一來源實際支持的最小命題

  不可推論範圍                        不得從該來源延伸的治理語意或技術細節

  當前證據狀態                        SUMMARY-TRACEABLE／PARTIAL／UNKNOWN
                                      等，不得合併成籠統的 CONFIRMED
  --------------------------------------------------------------------------

### 4.2 逐條來源盤點

  -------------------------------------------------------------------------------------------------------------------------------------------------------
  TR          需求主題             P0-1 RP        K／D 交叉參照線索                      K-12 replacement contract   目前限制
                                   摘要線索                                              關聯                        
  ----------- -------------------- -------------- -------------------------------------- --------------------------- ------------------------------------
  TR-021      Execution Error 與   RP-14 摘要     需逐條核對 K／D 原文；不得僅依主題認定 有概念重疊，須獨立標示      原始 RP 問題／選項／回答 UNKNOWN
              Check Verdict 分離                                                                                     

  TR-022      Retry eligibility    RP-14、RP-15   K／D 交叉來源待核對                    有概念重疊，須獨立標示      不得將 K-12 語意回填成 RP 原文
              依正式 Verdict       摘要                                                                              
              是否產生                                                                                               

  TR-023      已完成 Check 的明確  RP-15 摘要     K-3 D-03 保留原始 FAIL                 K-12D 有明確 replacement    三種來源分別記錄，不合併為同一決策
              FAIL 不得被 Retry                   是交叉核對線索，但不自動等同 Retry     contract 方向               
              覆蓋                                規則                                                               

  TR-024      Verdict Generated 與 RP-16 摘要     K／D 交叉來源待核對                    K-12 可能涉及 Item Final    Persistence
              Check Event                                                                Judgement，但不得推定等同   資料模型及原始問答未完整恢復
              Persisted 分離                                                                                         

  TR-025      Ledger Recovery      RP-17 摘要     K-3 D-06／D-07                         K-12 replacement contract   Recovery
              不得重跑 Check                      可作失敗處理交叉檢查，適用範圍須分開   不可取代 RP                 觸發條件及完整錯誤分類仍需來源

  TR-026      Ledger               RP-17、RP-18   K-3 D-07 是 Parent 不得 PASS           K-12 不可單獨作此 P0-1      Anomaly schema、後續處理與原始 RP
              寫入持續失敗須保留   摘要           的交叉核對線索                         條文來源                    細節 UNKNOWN
              Integrity anomaly                                                                                      
  -------------------------------------------------------------------------------------------------------------------------------------------------------

### 4.3 來源使用規則

1.  P0-1 原始 RP 是恢復 P0-1 決策的主要依據。
2.  K／D 只在其原始決策實際涵蓋的範圍內作交叉檢查。
3.  K-12A～G 必須獨立標示為後續 replacement contract。
4.  若某個 TR 的某一命題只有 K-12 支持，應標示「K-12
    交叉參照」，不得標示為 P0-1 RP 已確認。
5.  同一 TR 有多個來源時，必須逐來源說明各自支持哪一部分。
6.  不得因結論相似就合併來源或提高證據等級。

## 5. AUD-03／09｜RP-41 摘要語意分層

### 建議在 Source Evidence Register 中分列

-   `RP-41 / 摘要線索 A：Check 不自動改判。`
-   `RP-41 / 摘要線索 B：Incident 關閉不自動改變原始 Run Validity。`

第二項仍是歷史摘要線索。取得 RP-41 原始問答前，不得宣稱兩個線索在原始
RP-41 中的精確關係、適用條件或優先順序已核實。

不得將 Check Verdict、Run Validity、Execution Status 合併成同一狀態。

## 6. AUD-10｜TR-001～TR-031 的追溯欄位與使用限制

### 6.1 全體 TR 的共同追溯要求

建議 Technical Requirements Register 為每一條 TR
增加「來源依據／可支持範圍／不可推論範圍」欄位。不是每條 TR
都需要相同來源數量，也不得為了填滿欄位而猜測 RP 或 G 對應。

### 6.2 各組需求的證據邊界

  --------------------------------------------------------------------------------------------------------------------
  TR 範圍           現有標記／方向                      可作的工作                  不可作的工作
  ----------------- ----------------------------------- --------------------------- ----------------------------------
  TR-001～006       以 SUMMARY-TRACEABLE 為主；TR-006   作為                        不得補出原始 RP 問答；D-11
                    標記待釐清                          Allowlist、Budget、Runner   不得擴張為通用預設
                                                        權限工程盤點線索            

  TR-007～012       SUMMARY-TRACEABLE                   盤點 Policy                 不得自行指定 Registry
                                                        版本、Hash、Bundle          儲存、Canonicalization、發布協定
                                                        一致性需求                  

  TR-013～020       SUMMARY-TRACEABLE                   盤點 Preflight 與 Failure   不得自行指定 TTL、TOCTOU
                                                        Record 必要結果             方案或成功紀錄政策

  TR-021～026       SUMMARY-TRACEABLE，但來源分層待補   盤點 Verdict 與 Persistence 不得將 K-12 replacement contract
                                                        邊界                        當成 P0-1 原始 RP

  TR-027～031       PARTIAL／SUMMARY-TRACEABLE          保留 Run Validity 與        不得補出完整
                                                        Incident                    Enum、狀態機、重新驗證流程
                                                        分離方向的可追溯線索        
  --------------------------------------------------------------------------------------------------------------------

### 6.3 G／RP 映射限制

-   G-01～G-12 正式名稱、定義、RP 對應及技術需求映射仍 UNKNOWN。
-   RP-01～RP-21 摘要映射只作來源索引，不代表原始問答已恢復。
-   RP-22～RP-30 不得依主題猜出精確需求映射。
-   RP-31～RP-40 的 TTL、TOCTOU、Validation 及狀態機細節維持
    PARTIAL／UNKNOWN。
-   E-01～E-09 不得直接映射 TBD-01～TBD-15。

## 7. 不需修改的既有結論

以下項目經原 Cross-Document Audit v0.1 核對後維持：

1.  G-01～G-12 全部屬於 P0-1 Core SPEC
    必須明確定義的治理規則範圍；個別原始定義仍待恢復。
2.  E-01～E-09 屬 Engineering TBD；Core SPEC
    定義必要結果與限制，不預先指定完整工程方案。
3.  RP-41～RP-53 屬 P0-1 Adjacent Governance，不納入 Core SPEC 主體。
4.  G／RP 未有原始證據支持的映射維持 UNKNOWN／UNVERIFIED。
5.  K／D 與 RP 的交叉引用不能自動轉成正式映射。

## 8. 建議文件修訂順序

  -----------------------------------------------------------------------------------
  順序                    工作                       完成條件
  ----------------------- -------------------------- --------------------------------
  1                       統一 Evidence Status       `CONFIRMED-SUMMARY`
                          Dictionary                 意義已確認；未確認前保留原標記
                          的定義與使用規則           

  2                       為 TR-021～TR-026          RP、K／D、K-12、UNKNOWN
                          增加逐條來源分層           的支持範圍各自清楚

  3                       修正 RP-41 摘要呈現        Check 與 Run Validity
                                                     分列，保留摘要等級

  4                       為 TR-001～TR-031          不虛構 G／RP 映射、不升級證據
                          增加可支持／不可推論邊界   

  5                       對照 Traceability Matrix   三份文件用語一致，差異可追溯
                          與 Source Evidence         
                          Register                   

  6                       更新版本紀錄               保留 v0.1，不覆寫歷史底稿
  -----------------------------------------------------------------------------------

## 9. 尚未執行與核准事項

本提案尚未：

-   修改 Technical Requirements Register v0.1。
-   修改 Traceability Matrix v0.1。
-   修改 Source Evidence Register v0.3。
-   修改 Core SPEC Assembly Framework v0.1。
-   確認 `CONFIRMED-SUMMARY` 的原始意義。
-   恢復 G-01～G-12、RP-01～RP-53、E-01～E-09 的完整原始問答。
-   核准任何新增或變更的治理條文。
-   修改 Repository、程式碼、測試、Git 狀態或部署。

## 10. 本版結論

AUD-01～AUD-03 的原修正方向保留；AUD-07～AUD-10
納入後續核對發現，形成更完整的文件治理修正清單。AUD-04～AUD-06 維持
PASS（僅限範圍分類與文件一致性）。

**v0.2 仍為 PROPOSED --- NOT APPLIED。**
在標籤意義未釐清、來源分層未完成前，不應將 Technical Requirements
Register 或 Traceability Matrix 升格為正式核准規格。Core SPEC 維持
ASSEMBLY DRAFT。
