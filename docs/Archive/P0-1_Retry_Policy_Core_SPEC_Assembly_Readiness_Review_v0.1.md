# P0-1 Retry Policy｜Core SPEC Assembly Readiness Review v0.1

-   審查日期：2026-11-08
-   審查對象：`P0-1_Retry_Policy_Core_SPEC_Assembly_Framework_v0.1.md`
-   主要依據：
    1.  `P0-1_Retry_Policy_Historical_Decision_Recovery_and_Handoff_v0.1.md`
    2.  `P0-1_Retry_Policy_Technical_Requirements_and_Engineering_TBD_Register_v0.1.md`
    3.  `P0-1_Retry_Policy_Source_to_Requirement_Traceability_Matrix_v0.7.md`
    4.  `P0-1_Retry_Policy_Source_Evidence_Register_and_Recovery_Log_v0.3.md`
-   審查性質：Core SPEC 組裝準備度評估，不是 SPEC 核准
-   狀態：READINESS REVIEW --- NOT APPROVED

## 1. Executive Conclusion

**判定：可以進行「受控的 Core SPEC
草稿組裝」，但不能進入正式規範核准、工程實作基準或測試基準。**

現有 Assembly Framework 的 11
章結構可沿用，不需要重建模板。現有來源足以把部分已知治理方向、技術需求及未知事項放入章節；但不足以把所有內容寫成規範性
MUST／MUST NOT。

最主要阻塞不是章節架構，而是：

1.  G-01～G-12 只有歷史索引及摘要狀態，正式定義尚未恢復。
2.  RP-01～RP-21 多數只有歷史摘要；RP-22～RP-30
    不能逐號映射；RP-31～RP-40 多項細節未知。
3.  E-01～E-09 的分類定位已確認，但九項原始題目及完整結果尚未逐項恢復。
4.  v0.7 Traceability Matrix 是工作底稿，並未使原始證據缺口自動消失。
5.  治理審查、工程方案審查、SPEC 核准及實作授權是不同 Gate，不得合併。

因此，建議採取「章節可先組裝、規範性條文分層標示、未知內容保留空位」的方式，而不是等待所有歷史材料全部恢復才開始整理；也不能因為章節已有內容就將其標為
FINAL。

## 2. Readiness Status by Chapter

  ----------------------------------------------------------------------------------------------------------------------------------------------------------------------
  Chapter        章節           可組裝內容                                           必須保留的限制                                                       判定
  -------------- -------------- ---------------------------------------------------- -------------------------------------------------------------------- --------------
  1              Purpose &      P0-1 目的、Core／Engineering TBD／Adjacent           適用元件、責任邊界及非目標，僅能寫已有來源支持的部分。               READY FOR
                 Scope          Governance 範圍分類。                                                                                                     DRAFT

  2              Governance     建立 G-01～G-12 索引表及每條的證據欄位。             正式名稱、定義全文、適用範圍、例外、優先順序、RP                     BLOCKED FOR
                 Principles                                                          關聯均不得自行補寫。                                                 NORMATIVE TEXT

  3              Central Policy 可整理 Allowlist、中央 Policy 治理、版本不可變、Run  G／RP 精確映射與儲存／發布技術方案未完整核准；不得指定 Registry      DRAFT WITH
                 Registry       pinning、Bundle 一致性等摘要可追溯內容。             實作。                                                               EVIDENCE
                                                                                                                                                          LABELS

  4              Preflight      可整理 Preflight                                     TTL、TOCTOU、成功紀錄、Failure Record 寫入細節等仍有 TBD／GAP。      DRAFT WITH
                 Governance     Gate、缺檔／Hash／格式驗證、失敗阻止正式                                                                                  OPEN GAPS
                                Run、Failure Record 的已知方向。                                                                                          

  5              Run Validity   可整理 Run Validity 與 Execution Status              Enum、轉換、Validation Failure 分類、Validation                      PARTIAL DRAFT
                 Governance     分離、`runValidity`、`validityIncidentStatus`        Record、重新驗證及新舊 Run 關係未知。                                
                                分離、Incident 關閉不自動改寫原始 INVALID。                                                                               

  6              Retry          可整理中央 Allowlist、未知錯誤不                     原始逐項決策未完整恢復；不得把 K-12A～G replacement contract         DRAFT WITH
                 Execution      Retry、Budget／Interval、Check Retry 與 Ledger       當成原始 RP 決策。                                                   SUMMARY LABELS
                 Governance     Recovery 分離、Verdict／Persistence 分界等摘要。                                                                          

  7              Audit &        可列 Policy Version ID、Hash、Preflight Failure      Schema、Hash canonicalization、Record                                PARTIAL DRAFT
                 Traceability   Record、Run／Verdict／Ledger 事件的已知資料語意。    欄位、儲存與原子性等不得自行定案。                                   

  8              Error Handling 可整理 fail-closed、Preflight failure、Failure       各錯誤分類與例外需依來源逐項核對；不能把未知錯誤行為寫成確定結果。   PARTIAL DRAFT
                 & Failure      Record write failure、Verdict 後 Ledger write                                                                             
                 Scenarios      failure 等已知情境。                                                                                                      

  9              Acceptance     可先整理 Register 中已有的 AC-01～AC-17              AC 不等於完整測試案例；AC-14～AC-17 對應缺口不得寫成已核准預期結果。 DRAFT INDEX
                 Criteria       原始情境及目前 TR 覆蓋狀態。                                                                                              ONLY

  10             Engineering    可列 E-01～E-09 分類定位及 TBD-01～TBD-15            E 編號與 TBD 編號是不同分類系統；原始 E                              INDEX ONLY
                 TBD            工程議題索引。                                       題目未恢復前不可建立逐項對應。工程提案尚未審查。                     

  11             Decision       可採用 v0.7 Matrix                                   SUMMARY-TRACEABLE 不得冒充 ORIGINAL-DECISION；矩陣不是原始 Decision  DRAFT INDEX
                 Traceability   作為暫時追溯索引，列出來源、證據層級、關聯與缺口。   Register。                                                           ONLY
  ----------------------------------------------------------------------------------------------------------------------------------------------------------------------

## 3. Content Admission Rules

正式組裝時，建議對每段內容採以下分層，不要只用「已完成／未完成」二分法。

  ---------------------------------------------------------------------------------------------------------------
  內容類型                可以放入 Core SPEC 的方式                        不可做的事
  ----------------------- ------------------------------------------------ --------------------------------------
  有原始明確確認          可作為規範性條文候選，保留來源與確認紀錄，等待   不可省略適用範圍或原始例外。
                          Governance Review。                              

  CONFIRMED-SCOPE         只寫已確認的分類／範圍。                         不可延伸成該分類下所有細節均已核准。

  SUMMARY-TRACEABLE       放入「歷史摘要／待原始來源核對」區塊。           不可直接轉成已確認 MUST。

  PARTIAL                 分開列已支持主張與未知部分。                     不可用推論補齊剩餘欄位、狀態或例外。

  UNKNOWN                 保留明確占位與待恢復項目。                       不可填入 AI 推測、工程慣例或程式現況。

  ENGINEERING-TBD         列出需求結果、限制、工程提案需求及核准狀態。     不可在沒有審查下指定技術方案。

  OUT-OF-SCOPE            移至 Adjacent Governance 或參照文件。            不可把 RP-41～RP-53 直接併入 Core
                                                                           主體。
  ---------------------------------------------------------------------------------------------------------------

## 4. Existing Gates --- Current Assessment

依 Assembly Framework 原有 GATE-01～GATE-10，不新增或改寫 Gate
定義，只評估目前狀態：

  ------------------------------------------------------------------------------------------------------------------------------
  Gate              工作              目前判定          理由
  ----------------- ----------------- ----------------- ------------------------------------------------------------------------
  GATE-01           Source Inventory  PARTIAL           已有歷史摘要、Register、Matrix 與 Recovery
                                                        Log；原始逐項問答仍未完整恢復。

  GATE-02           G-01～G-12        NOT PASSED        只有歷史索引／摘要，12 條正式定義未完整恢復。
                    Recovery                            

  GATE-03           RP-01～RP-53      NOT PASSED        RP 原始問題、選項、回答及確認未完整恢復。
                    Recovery                            

  GATE-04           E-01～E-09        NOT PASSED        分類邊界已確認，但九項原始題目及結果尚未完整恢復。
                    Recovery                            

  GATE-05           Traceability      PARTIAL / NOT     v0.7
                    Review            PASSED            已修正多輪錯配，可作工作索引；原始來源缺口仍在，不能視為完整來源追溯。

  GATE-06           Core SPEC         LIMITED DRAFT     可建立非規範性草稿及證據分層，不可標記正式條文完成。
                    Assembly          ONLY              

  GATE-07           Governance Review NOT STARTED       尚未逐條確認所有治理語意及例外。

  GATE-08           Engineering       NOT STARTED       尚無完成審查並獲接受的工程方案。
                    Review                              

  GATE-09           SPEC Approval     NOT STARTED       沒有正式核准。

  GATE-10           Implementation    NOT AUTHORIZED    沒有使用者明確授權指定實作工作。
                    Authorization                       
  ------------------------------------------------------------------------------------------------------------------------------

**Gate 判讀：** GATE-06 可進行受控草稿整理，不代表 GATE-02～GATE-05
已通過，也不允許跳過 GATE-07～GATE-10。

## 5. Required Source Gaps Before Normative Approval

  ---------------------------------------------------------------------------------------------------------------
  Gap ID            缺少的來源／決策                 影響章節          未恢復前處理
  ----------------- -------------------------------- ----------------- ------------------------------------------
  SR-01             G-01～G-12 正式定義及逐條確認    Ch.2，並影響      保留 G
                                                     Ch.3～8           索引；不得把摘要名稱改寫成正式治理條文。

  SR-02             RP-01～RP-21                     Ch.3、4、6～9     摘要可作背景索引，標 SUMMARY-TRACEABLE。
                    原始逐項問題、選項、回答、確認                     

  SR-03             RP-22～RP-30 編號與主題精確對應  Ch.3、6、7        不逐號分配主題，不補出決策。

  SR-04             RP-31 TTL、RP-32 TOCTOU 原始要求 Ch.4、7、8、9     保留 UNKNOWN／GAP，不指定 TTL 或防護方案。

  SR-05             RP-33～RP-40 Validation／Run     Ch.5、7～9        不補欄位、Enum、狀態轉換、Incident
                    Validity 原始定義                                  lifecycle。

  SR-06             RP-41～RP-53 原始逐項決策        Adjacent          不納入 Core 主體；摘要保留為索引。
                                                     Governance        
                                                     參照文件          

  SR-07             E-01～E-09 原始題目與決策邊界    Ch.10             只保留分類定位；不與 TBD-01～15 自動配對。

  SR-08             AC-14～AC-17 對應的正式需求／TR  Ch.9              保留 UNMAPPED-AC／Requirement Coverage
                                                                       Gap。
  ---------------------------------------------------------------------------------------------------------------

## 6. Assembly Recommendation

建議下一步不是再改 Traceability Matrix，也不是重建 11 章
Framework，而是建立一份**受控 Core SPEC Draft**，遵循以下原則：

1.  沿用現有 11 章架構。
2.  只把來源有明確支持的內容放進相應章節。
3.  每條內容附上來源 ID、證據標記及狀態。
4.  SUMMARY-TRACEABLE、PARTIAL、UNKNOWN、ENGINEERING-TBD
    各自獨立標示，不混寫成規範性條文。
5.  Chapter 2 的 G-01～G-12 保留完整占位，不以歷史索引名稱代替正式定義。
6.  Chapter 10 將 E-01～E-09 與 TBD-01～TBD-15 分列。
7.  RP-41～RP-53 只在 Chapter 1／6 的必要邊界說明及 Adjacent Governance
    參照中提及，不複製進 Core 規則。
8.  文件封面及頁首明確標示
    `ASSEMBLY DRAFT — NOT APPROVED — NOT AN IMPLEMENTATION BASELINE`。

這份 Draft
的目的，是讓已知內容與未知缺口在同一份規格文件中可見、可審查；不是把缺口「填滿」。

## 7. Authorization Boundary

本次審查與後續建議均不構成下列授權：

-   修改既有正式 Core SPEC 或 Technical Requirements Register。
-   修改 Repository 或工作目錄中的程式碼。
-   執行 Runner、PoC、測試或資料遷移。
-   執行 Git add／commit／push／reset／checkout／clean。
-   部署或改變服務狀態。
-   移動、刪除或覆寫既有檔案。

## 8. Final Decision

**Core SPEC Assembly Readiness：LIMITED DRAFT ONLY。**

現有 11 章 Framework 可沿用；v0.7 Traceability Matrix
可作暫時追溯索引。可以進行受控草稿組裝，但不得宣稱原始決策已完整恢復、不得把摘要轉成正式治理條文、不得核准為實作基準。

下一個最合理工作是建立獨立的
`P0-1_Retry_Policy_Core_SPEC_Draft_v0.1.md`，不覆寫 Assembly Framework
v0.1，也不更動 Register／Matrix 原件。草稿完成後再由使用者逐章
Governance Review。
