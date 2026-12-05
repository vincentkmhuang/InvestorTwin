# P0-1 Retry Policy｜Core SPEC v0.1 Assembly Framework

-   文件日期：2026-11-08
-   文件性質：正式 Core SPEC 組裝架構與內容狀態框架
-   版本：v0.1
-   狀態：ASSEMBLY DRAFT／不可作為實作基準
-   上游文件：
    1.  `P0-1_Retry_Policy_Historical_Decision_Recovery_and_Handoff_v0.1.md`
    2.  `P0-1_Retry_Policy_Technical_Requirements_and_Engineering_TBD_Register_v0.1.md`
    3.  `P0-1_Retry_Policy_Source_to_Requirement_Traceability_Matrix_v0.1.md`
    4.  `P0-1_Retry_Policy_Engineering_Design_Proposal_Template_v0.1.md`
    5.  `P0-1_Retry_Policy_Engineering_Review_and_Approval_Checklist_v0.1.md`

> **重要：** 本文件只建立 Core SPEC
> 的章節骨架、內容入口及狀態標記。G-01～G-12
> 原始定義尚未完整恢復，因此不得把本文件視為 P0-1 Core SPEC
> FINAL、核准實作規格或測試基準。

------------------------------------------------------------------------

## 1. 文件目的

本文件定義 P0-1 Retry Policy Core SPEC 的組裝方式，使正式規格可以：

-   明確表達已確認的治理要求。
-   將 G-01～G-12 納入 Core SPEC 主體。
-   將 E-01～E-09 保留為 Engineering TBD。
-   將 RP-41～RP-53 留在 Adjacent Governance，不混入 Core 主體。
-   對每條規格保留來源、決策、工程需求及驗收追溯。
-   不把歷史摘要、工程推論或程式現況冒充使用者已確認的決策。

## 2. 文件狀態與發布閘門

### 2.1 狀態定義

  狀態                        意義                               可否作為實作基準
  --------------------------- ---------------------------------- ------------------
  ASSEMBLY DRAFT              章節架構及內容入口                 否
  SOURCE RECONCILIATION       原始決策與摘要逐項核對中           否
  GOVERNANCE REVIEW           涉及治理語意的條文等待使用者確認   否
  ENGINEERING REVIEW          已確認治理要求，工程設計審查中     否
  SPEC APPROVED               正式規格內容已核准                 依核准範圍
  IMPLEMENTATION AUTHORIZED   已明確授權指定實作工作             僅限授權範圍
  RELEASE APPROVED            測試及發布條件完成並獲授權         僅限核准發布範圍

### 2.2 目前文件狀態

目前只能標記為 `ASSEMBLY DRAFT`。

不得因為已建立五份支援文件，就推定： - G-01～G-12 已完整恢復。 -
RP-01～RP-53 原始逐項決策已全部恢復。 - E-01～E-09 已有完整工程方案。 -
P0-1 Core SPEC 已核准。 - 已取得程式修改、測試、Git 或部署授權。

## 3. 規格條文的證據標記

正式組裝時，每條規格都必須帶有狀態：

  -----------------------------------------------------------------------------------
  標記                    意義                       正式 SPEC 處理方式
  ----------------------- -------------------------- --------------------------------
  CONFIRMED               有可回查的使用者明確確認   可納入，保留來源

  CONFIRMED-SCOPE         僅分類／範圍已確認         只可表達該範圍，不得延伸

  SUMMARY-TRACEABLE       只有歷史摘要可追溯         放入待核對區，不可冒充正式條文

  PARTIAL                 僅部分內容可追溯           明確列出已知與未知

  UNKNOWN                 原始內容不足               不補寫

  ENGINEERING-TBD         技術實作尚待工程提案       列為 TBD，不作已核准要求

  OUT-OF-SCOPE            已確認不屬 Core 主體       移至相鄰治理或參照文件
  -----------------------------------------------------------------------------------

## 4. Core SPEC 章節總覽

  -----------------------------------------------------------------------------------------------------------------------
  章節              標題              主要內容                                       目前狀態
  ----------------- ----------------- ---------------------------------------------- ------------------------------------
  1                 Purpose & Scope   目的、範圍、非目標、適用對象                   可建立骨架；細節待 G 定義

  2                 Governance        G-01～G-12 治理規則                            原始定義未完整恢復
                    Principles                                                       

  3                 Central Policy    Policy Registry、Allowlist、版本及 Bundle      摘要可追溯；G／RP 映射待核對
                    Registry                                                         

  4                 Preflight         Preflight Gate、Record、失敗阻止執行           摘要可追溯；TTL／TOCTOU 等未知
                    Governance                                                       

  5                 Run Validity      Run Validity、Validation、Incident 邊界        部分可追溯；完整狀態機未知
                    Governance                                                       

  6                 Retry Execution   錯誤分類、Retry Eligibility、Budget、Verdict   摘要可追溯；原始逐項問答未完整恢復
                    Governance                                                       

  7                 Audit &           Version、Hash、Record、事件追溯                部分摘要可追溯；欄位細節待核對
                    Traceability                                                     

  8                 Error Handling &  Fail-closed、Persistence、Recovery、退出行為   部分摘要可追溯
                    Failure Scenarios                                                

  9                 Acceptance        可驗收的規範性結果                             目前僅有初步情境，不是核准測試規格
                    Criteria                                                         

  10                Engineering TBD   E-01～E-09 工程待決項目                        分類定位已確認；逐項內容待恢復

  11                Decision          G／RP／TR／TBD／AC 的來源映射                  必須隨原始來源恢復更新
                    Traceability                                                     
  -----------------------------------------------------------------------------------------------------------------------

## 5. 各章組裝規則

### Chapter 1 --- Purpose & Scope

必須包含： - P0-1 Retry Policy 的目的。 - 適用系統元件及責任邊界。 -
Core、Engineering TBD、Adjacent Governance 的範圍區分。 - 與其他
P0／K／D 決策的相依性。 - 明確非目標。

目前可放入的已確認範圍： - G-01～G-12 屬 P0-1 Core SPEC。 - E-01～E-09
屬 Engineering TBD。 - RP-41～RP-53 屬 P0-1 Adjacent Governance。

尚不可寫入： - 未恢復的 G-01～G-12 正式定義。 - 未核實的 G 與 RP
精確映射。 - 未經核准的系統元件或部署架構假設。

### Chapter 2 --- Governance Principles

本章應逐條列出 G-01～G-12，每條至少有： - G ID。 - 原始正式名稱。 -
原始定義全文。 - 適用範圍。 - MUST／MUST NOT。 -
例外及優先順序（若原始決策有定義）。 - 關聯 RP。 -
原始對話來源及確認日期。 - 證據狀態。

目前十二條 G
的原始定義未完整恢復。正式內容位置先保留，不得以候選主題名稱代替。

  G ID   原始名稱   正式定義   RP 關聯   狀態
  ------ ---------- ---------- --------- ---------
  G-01   待恢復     待恢復     待核對    UNKNOWN
  G-02   待恢復     待恢復     待核對    UNKNOWN
  G-03   待恢復     待恢復     待核對    UNKNOWN
  G-04   待恢復     待恢復     待核對    UNKNOWN
  G-05   待恢復     待恢復     待核對    UNKNOWN
  G-06   待恢復     待恢復     待核對    UNKNOWN
  G-07   待恢復     待恢復     待核對    UNKNOWN
  G-08   待恢復     待恢復     待核對    UNKNOWN
  G-09   待恢復     待恢復     待核對    UNKNOWN
  G-10   待恢復     待恢復     待核對    UNKNOWN
  G-11   待恢復     待恢復     待核對    UNKNOWN
  G-12   待恢復     待恢復     待核對    UNKNOWN

### Chapter 3 --- Central Policy Registry

建議章節子項： 1. Registry 的治理責任。 2. Check Retry Policy 與 Ledger
Write Recovery Policy 的關係。 3. Allowlist 管理。 4. 錯誤命名空間。 5.
Retry Budget 管理。 6. Policy Version ID。 7. Policy content hash。 8.
Immutable version。 9. Policy Bundle 發布及一致性。 10. Run policy
pinning。 11. Runner 權限邊界。

可追溯的摘要方向包括： - Check Retry 與 Ledger Write Recovery
分開治理。 - 共用中央 Registry，但錯誤分類及 Budget 分離。 - Runner
不得自行擴張 Retry 權限。 - Run 啟動時固定使用的 Policy 版本／Bundle。 -
已發布 Policy 版本不得靜默覆寫。

注意：這些目前多屬 SUMMARY-TRACEABLE。正式條文須核對
RP-01～RP-06、RP-18～RP-21 原始決策，並確認其 G 對應，不得直接推定。

### Chapter 4 --- Preflight Governance

建議章節子項： 1. Preflight 啟動時點。 2. Policy Bundle 載入及驗證。 3.
Preflight 成功條件。 4. Preflight 失敗條件。 5. 正式 Run 啟動 Gate。 6.
Preflight Failure Record。 7. Record ID、時間及 Hash。 8. Failure Record
寫入失敗。 9. TTL。 10. TOCTOU。 11. Preflight 與 Run 關聯。

可追溯的摘要方向： - Preflight 失敗不得啟動正式 Run。 - 不得 fallback
到舊版或預設 Policy。 - Preflight Failure Record 與正式 Run 分開。 -
Failure Record 寫入失敗仍不得啟動正式 Run，並回報錯誤及 nonzero exit。 -
`recordSha256` 及 timestamp 有摘要方向。

必須保留 UNKNOWN： - TTL 數值、起算點及到期規則。 - TOCTOU
完整防護設計。 - Preflight 成功紀錄是否必要及其 Schema。 - Hash
canonicalization。 - Preflight Record 儲存、備份與保留方式。

### Chapter 5 --- Run Validity Governance

建議章節子項： 1. Execution Status 與 Run Validity 分離。 2.
`runValidity`。 3. `validityIncidentStatus`。 4. Validation Record。 5.
`PENDING_VALIDATION`。 6. Validation failure。 7. Incident lifecycle。
8. INVALID 後重新驗證。 9. 新舊 Run 關聯。 10. Audit requirements。

目前可追溯方向： - Run Validity 與 Execution Status 分開。 - 保留原始
`runValidity`。 - 另設 `validityIncidentStatus`。 - Incident
關閉不得自動恢復原始 INVALID。 - 不得因 Run 完成而推定有效。

必須保留 UNKNOWN： - 完整 Enum、初始值及狀態轉換。 -
`PENDING_VALIDATION` 的所屬實體及轉換條件。 - Validation Record Schema
與生命週期。 - Incident 建立／關閉條件。 - 是否存在重新驗證流程，以及新
Run 與舊 Run 的關係。

### Chapter 6 --- Retry Execution Governance

建議章節子項： 1. Execution Error 與 Check Verdict。 2. Retry
Eligibility。 3. Allowlist 判斷。 4. Unknown Error。 5. Per-error Retry
Budget。 6. Retry Attempt History。 7. Item Final Judgement。 8. Check
Verdict boundary。 9. Ledger Write Recovery。 10. Retry exhausted。 11.
Runner enforcement。

可追溯摘要方向： - Execution Error 與 Check Verdict 分開。 - Retry
判斷依正式 Verdict 是否產生。 - 已完成 Check 的明確 FAIL 不得被 Retry
PASS 覆蓋。 - Verdict Generated 與 Check Event Persisted 分離。 - Ledger
Write Recovery 不得重跑 Check。 - Check Retry 與 Ledger Recovery
使用獨立分類及預算。

K-12A～K-12G 是後續 replacement contract，不是原始 2026-10-28 Sprint
Retry contract 的復原。正式章節必須明確標示此來源差異。

### Chapter 7 --- Audit & Traceability

建議章節子項： 1. Policy Version ID。 2. Policy SHA-256。 3.
Registry／Bundle provenance。 4. Preflight Failure Record。 5. Run
Metadata。 6. Validation Record。 7. Error／Attempt History。 8. Verdict
provenance。 9. Incident provenance。 10. 時間及時區。

目前只能寫入有摘要支持的追溯方向。必要欄位、Canonicalization、Retention、Storage、Integrity
verification 等未決細節列 TBD。

### Chapter 8 --- Error Handling & Failure Scenarios

至少建立以下情境章節： - Policy missing。 - Policy malformed。 - Policy
SHA mismatch。 - Unknown error。 - Allowlist miss。 - Retry Budget
missing。 - Retry exhausted。 - Check Verdict FAIL。 - Verdict generated
but Ledger write failed。 - Ledger Recovery exhausted。 - Preflight
Failure Record write failed。 - TOCTOU detected。 - Validation
incomplete。 - Run Validity anomaly。 - Incident closed while original
Run remains INVALID。

每個情境必須包含： - 觸發條件。 - 已核准的判斷規則。 - 是否允許
Retry。 - 是否允許啟動／繼續 Run。 - 是否產生紀錄。 - 退出碼及對 Parent
的影響（若有原始依據）。 - 來源及驗收測試。

沒有原始依據的結果不得自行填入。

### Chapter 9 --- Acceptance Criteria

目前 AC-01～AC-17 是初步驗收議題清單，不是正式核准的完整驗收標準。

正式 AC 必須： - 連結已核准的 G／RP。 - 有明確 Given／When／Then
或等價可測條件。 - 指定可觀察結果。 - 指定資料／事件證據。 -
指定測試層級及環境。 - 區分 Not Run、Pass、Fail、Blocked。 - UNKNOWN
項目不得有假定預期結果。

### Chapter 10 --- Engineering TBD

E-01～E-09 的分類定位已確認，但目前尚未恢復逐項原始題目及完整內容。

正式表格應為：

  E ID   原始題目   治理限制   工程方案   風險   驗證方式   核准狀態
  ------ ---------- ---------- ---------- ------ ---------- ----------
  E-01   待恢復     待核對     TBD        TBD    TBD        Open
  E-02   待恢復     待核對     TBD        TBD    TBD        Open
  E-03   待恢復     待核對     TBD        TBD    TBD        Open
  E-04   待恢復     待核對     TBD        TBD    TBD        Open
  E-05   待恢復     待核對     TBD        TBD    TBD        Open
  E-06   待恢復     待核對     TBD        TBD    TBD        Open
  E-07   待恢復     待核對     TBD        TBD    TBD        Open
  E-08   待恢復     待核對     TBD        TBD    TBD        Open
  E-09   待恢復     待核對     TBD        TBD    TBD        Open

不得把目前技術需求文件的 TBD-01～TBD-15 直接等同
E-01～E-09；兩組編號目前沒有經原始來源確認的映射。

### Chapter 11 --- Decision Traceability

每條正式規格至少連結： - G ID。 - RP ID。 - 原始對話來源。 -
原始問題及選項。 - 使用者回答。 - 最終確認。 - 後續修訂。 - TR ID。 -
E／TBD ID。 - AC ID。 - 工程提案 ID。 - Review ID。 - SPEC 版本。

無法取得來源者必須明確標示，不得留下看似完整但無法回查的引用。

## 6. Adjacent Governance 文件邊界

RP-41～RP-53 不放入 Core SPEC 主體。

建議以獨立文件管理：
`P0-1_Retry_Policy_Adjacent_Governance_Reference.md`

Core SPEC 只在必要處引用其介面或相依性，不複製整套 Adjacent Governance
規則。

## 7. 核准與組裝流程

  ---------------------------------------------------------------------------------------------------
  Gate              工作              通過條件                           目前狀態
  ----------------- ----------------- ---------------------------------- ----------------------------
  GATE-01           Source Inventory  已搜尋來源及檔案索引               部分完成；原始逐項問答仍缺

  GATE-02           G-01～G-12        12 條原始定義可回查                未完成
                    Recovery                                             

  GATE-03           RP-01～RP-53      原始問題、選項、回答及確認可回查   未完成
                    Recovery                                             

  GATE-04           E-01～E-09        9 項原始 Engineering TBD 可回查    未完成
                    Recovery                                             

  GATE-05           Traceability      G／RP／TR／TBD／AC 關聯有來源      未完成
                    Review                                               

  GATE-06           Core SPEC         只有確認內容進入規範性條文         未開始
                    Assembly                                             

  GATE-07           Governance Review 使用者確認所有治理語意及例外       未開始

  GATE-08           Engineering       工程方案及驗收方法通過審查         未開始
                    Review                                               

  GATE-09           SPEC Approval     正式版本核准                       未開始

  GATE-10           Implementation    使用者明確授權指定實作範圍         未取得
                    Authorization                                        
  ---------------------------------------------------------------------------------------------------

不得跳過 Gate-02～Gate-05，直接將目前草稿標成 FINAL。

## 8. 文件版本與變更紀錄

  ----------------------------------------------------------------------------------------
  版本              日期              變更                               狀態
  ----------------- ----------------- ---------------------------------- -----------------
  v0.1              2026-11-08        建立 Core SPEC                     Assembly Draft
                                      章節組裝架構、證據標記及發布閘門   

  ----------------------------------------------------------------------------------------

## 9. 目前未完成事項

1.  恢復 G-01～G-12 原始正式定義。
2.  恢復 RP-01～RP-53 原始問題、選項、使用者回答及最終確認。
3.  恢復 E-01～E-09 原始題目及邊界。
4.  核對 RP-22～RP-40 的完整編號與原始內容。
5.  完成 G／RP／TR／TBD／AC 的來源支持映射。
6.  確認所有需要使用者決策的治理事項。
7.  在來源及治理審查完成後，才組裝正式 Core SPEC 條文。

## 10. 結論

本文件已建立 P0-1 Retry Policy Core SPEC
的章節架構與組裝規則，但尚未建立可供實作的正式規範內容。

目前最重要的工作不是增加更多推論章節，而是將已搜尋到的歷史對話與截圖，轉成可定位、可核對、可引用的原始決策證據。只有在
G／RP／E 原始決策及追溯關係恢復後，才應把對應內容升級為正式規範性條文。

**本文件維持 ASSEMBLY DRAFT。不得視為 P0-1 Core SPEC FINAL、不得直接作為
Runner 實作依據，也不授權任何程式修改、測試、Git 操作或部署。**
