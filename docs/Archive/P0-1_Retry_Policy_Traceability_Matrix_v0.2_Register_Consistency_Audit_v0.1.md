# P0-1 Retry Policy｜Traceability Matrix v0.2 Register Consistency Audit v0.1

-   文件性質：交叉核對稽核紀錄（WORKING AUDIT）
-   核對對象：`P0-1_Retry_Policy_Source_to_Requirement_Traceability_Matrix_v0.2.md`
-   基準文件：`P0-1_Retry_Policy_Technical_Requirements_and_Engineering_TBD_Register_v0.1.md`
-   狀態：未核准；僅文件核對，未修改原始 Library 文件或 Repository。

## 1. 稽核結論

**v0.2 尚不能作為可靠的 TR→TBD／AC 追溯基準。**

本次以 Technical Requirements Register v0.1 的正式編號及文字核對，發現：

1.  AC-01～AC-17 的多數編號在 v0.2 中被錯配，尤其 AC-01～AC-07 與
    AC-08～AC-17。
2.  TBD-01～TBD-08 的主題在 v0.2 中多處錯配；v0.2 將 Policy
    Registry、Bundle、Runner compatibility、TTL、TOCTOU、Preflight
    Record 等主題混用。
3.  TBD-09～TBD-14 的編號與主題也有錯位，尤其 TBD-10 並非 Run Validity
    Enum，而是 Validation Record。
4.  v0.2 將部分 TR→TBD／AC 寫成具體映射，但 Register
    原文只能支持「驗收情境」或「工程待決主題」的關聯；不能據此推定完整的一對一映射。
5.  本次只核對 Register 內部編號與內容；不重新判定 RP
    原始來源是否已恢復。

因此，v0.2 應保留為已完成的修正草稿，但其第 5 節 TR→TBD／AC
表必須再修正，不能直接送工程交接或當成正式追溯矩陣。

## 2. 基準文件中的正式編號

### 2.1 TBD-01～TBD-08

  ------------------------------------------------------------------------------------------
  TBD                     Register v0.1 正式主題  核對重點
  ----------------------- ----------------------- ------------------------------------------
  TBD-01                  Policy Registry 儲存    權威來源及儲存形式。

  TBD-02                  Policy Bundle 發布      原子發布、版本標記、回滾、讀取一致性。

  TBD-03                  SHA-256                 Canonicalization、欄位排序、換行、編碼。

  TBD-04                  Runner 相容性           支援矩陣、最低版本、升降級、不相容處理。

  TBD-05                  Preflight TTL           數值、起算點、到期條件及例外。

  TBD-06                  TOCTOU 防護             確保 Preflight 與實際使用同一 Bundle。

  TBD-07                  Preflight 成功紀錄      是否需要、欄位及保存位置。

  TBD-08                  Preflight Failure       格式、路徑、備份、保留及完整性驗證。
                          Record                  
  ------------------------------------------------------------------------------------------

### 2.2 TBD-09～TBD-15

  ------------------------------------------------------------------------------------------------
  TBD                                 Register v0.1 正式主題
  ----------------------------------- ------------------------------------------------------------
  TBD-09                              `PENDING_VALIDATION`：狀態所屬實體、進入／離開條件及轉換。

  TBD-10                              Validation Record：定義、欄位、不可變性及與 Run 的關係。

  TBD-11                              Run Validity Enum：完整值、初始值及狀態語意。

  TBD-12                              Validity 狀態轉換：觸發事件、條件、禁止轉換及優先順序。

  TBD-13                              Incident lifecycle：建立、更新、關閉、重開及關聯規則。

  TBD-14                              INVALID 後重新驗證：新 Run 是否可重新取得 VALID，以及與原
                                      Run 的關係。

  TBD-15                              RP-41～RP-53：Adjacent Governance 的完整技術需求及介面。
  ------------------------------------------------------------------------------------------------

### 2.3 AC-01～AC-17

  --------------------------------------------------------------------------
  AC                      Register v0.1           預期結果方向
                          正式驗收情境            
  ----------------------- ----------------------- --------------------------
  AC-01                   Policy 缺檔             正式 Run 不啟動；不得
                                                  fallback。

  AC-02                   Policy SHA 不符         正式 Run 不啟動。

  AC-03                   Policy 格式／解析錯誤   正式 Run 不啟動。

  AC-04                   錯誤不在 Allowlist      不 Retry。

  AC-05                   未知錯誤                預設不可 Retry。

  AC-06                   可 Retry 錯誤缺少       不 Retry。
                          Budget                  

  AC-07                   Runner 嘗試擴大 Retry   中央 Policy 不允許。
                          權限                    

  AC-08                   Check 已產生 FAIL       不得 Retry 覆蓋。

  AC-09                   Check Verdict 已產生但  不重跑 Check；進入獨立
                          Ledger write 失敗       Persistence Recovery。

  AC-10                   Ledger Recovery 耗盡    保留 Integrity
                                                  anomaly；Parent 不得
                                                  PASS。

  AC-11                   Preflight Failure       不啟動正式
                          Record 寫入失敗         Run；stderr；nonzero
                                                  exit。

  AC-12                   Incident 關閉           不得自動改寫原始
                                                  `runValidity`。

  AC-13                   INVALID 嘗試直接轉      禁止直接／自動轉換。
                          VALID                   

  AC-14                   TTL 到期                預期行為待 TTL
                                                  原始決策恢復。

  AC-15                   TOCTOU 條件發生         預期行為待原始決策恢復。

  AC-16                   `PENDING_VALIDATION`    狀態規則待恢復。
                          轉換                    

  AC-17                   Validation Record 缺失  處理規則待恢復。
  --------------------------------------------------------------------------

## 3. v0.2 的明確錯配

  ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  Audit ID          v0.2 目前寫法                           Register 原文                                                         判定／修正方向
  ----------------- --------------------------------------- --------------------------------------------------------------------- --------------------------------------------------
  REG-01            TR-001～TR-004、TR-006 對應 TBD-01      TBD-01 是 Policy Registry 儲存                                        錯配。TBD-01 不應被當成 Allowlist、Retry Budget
                                                                                                                                  的通用實作 TBD。這些 TR 可列為 Registry
                                                                                                                                  可能涉及的需求，但目前無直接逐列證據。

  REG-02            TR-007～TR-009 對應 TBD-02              TBD-02 是 Policy Bundle 發布                                          部分錯配。版本不可變及歷史回復與 Bundle
                                                                                                                                  治理可能相關，但不可把 TBD-02
                                                                                                                                  當成一般版本儲存／回復方案的完整依據；需標候選或
                                                                                                                                  UNVERIFIED。

  REG-03            TR-011 同時對應 TBD-02、TBD-04          TBD-04 是 Runner 相容性                                               錯配／未證實。TR-011 是 Registry 發布與 Run
                                                                                                                                  讀取完整一致 Bundle，不等於 Runner 相容性。TBD-04
                                                                                                                                  應另核對 Runner 版本支援需求。

  REG-04            TR-012 對應 TBD-04                      TBD-04 是 Runner 相容性                                               錯配。TR-012 是 Check Retry 與 Ledger Recovery
                                                                                                                                  獨立更新但共享 Registry 版本治理；與 Runner
                                                                                                                                  相容性沒有直接等價關係。

  REG-05            TR-013、TR-014、TR-017 對應 TBD-05      TBD-05 是 Preflight TTL                                               錯配。一般 Preflight、失敗阻止 Run、獨立 UUID
                                                                                                                                  並不等於 TTL。只有 TTL 到期行為可直接連到
                                                                                                                                  TBD-05／AC-14。

  REG-06            TR-015 對應 TBD-05                      TR-015 是不得 fallback；TBD-05 是 TTL，TBD-06 才是 TOCTOU             錯配。不得 fallback 應以 TR-015
                                                                                                                                  自身要求追溯；TOCTOU 應對應
                                                                                                                                  TBD-06／AC-15，不能因為都屬 Preflight 就混用。

  REG-07            TR-016、TR-018 對應 TBD-06              TBD-06 是 TOCTOU                                                      錯配。Preflight Failure Record 的獨立性及欄位不是
                                                                                                                                  TOCTOU 防護。

  REG-08            TR-019 對應 TBD-07                      TBD-07 是 Preflight 成功紀錄                                          錯配。TR-019 是 Failure Record 寫入失敗；應與
                                                                                                                                  TBD-08 的 Failure Record
                                                                                                                                  可靠性議題核對，而非成功紀錄。

  REG-09            TR-020 對應 TBD-03、TBD-06              TBD-03 是 SHA-256；TBD-06 是 TOCTOU                                   部分錯配。`recordSha256` 可連到 TBD-03；不應連到
                                                                                                                                  TOCTOU TBD-06。TBD-08 的 Record
                                                                                                                                  完整性亦可能相關，但需標明是候選關係。

  REG-10            TR-021、TR-022、TR-023 對應 TBD-01      TBD-01 是 Policy Registry 儲存                                        未證實。Execution Error、Verdict、Retry
                                                                                                                                  Eligibility、FAIL 不覆寫是行為／語意需求；Register
                                                                                                                                  沒有說 TBD-01 是這些需求的專屬實作方案。

  REG-11            TR-024、TR-025 使用 UNVERIFIED TBD      Register 有 Check Event persistence 與 Ledger recovery 的需求方向，但 保留 UNVERIFIED 是正確的；不得為了填滿表格而硬配
                                                            TBD 清單未提供明確獨立 Persistence TBD                                TBD-01 或 TBD-08。

  REG-12            TR-026 對應 TBD-01                      TBD-01 是 Policy Registry 儲存                                        錯配／未證實。Ledger Integrity anomaly 不是 Policy
                                                                                                                                  Registry 儲存問題。維持 TBD 未定或另列待新增 TBD
                                                                                                                                  的治理問題，不自行新增編號。

  REG-13            TR-027 對應 TBD-09                      TBD-09 是 `PENDING_VALIDATION`                                        需限縮。TR-027 是 Run Validity 與 Execution Status
                                                                                                                                  分離；只有其中 `PENDING_VALIDATION` 線索可連到
                                                                                                                                  TBD-09，不能把整列等同 TBD-09。

  REG-14            TR-028 對應 TBD-10                      TBD-10 是 Validation Record                                           錯配。TR-028 是保留 `runValidity`；Run Validity
                                                                                                                                  Enum 是 TBD-11，狀態轉換是 TBD-12。

  REG-15            TR-029 對應 TBD-11                      TBD-11 是 Run Validity Enum                                           錯配。TR-029 是 `validityIncidentStatus`；Incident
                                                                                                                                  lifecycle 應核對 TBD-13。

  REG-16            TR-030 對應 TBD-12                      TBD-12 是 Validity 狀態轉換                                           不完整／錯配。TR-030 是 Incident closure
                                                                                                                                  不自動恢復 INVALID；直接相關的 TBD 主題應優先核對
                                                                                                                                  TBD-13；重新驗證未知部分才涉及 TBD-14。

  REG-17            TR-031 對應 TBD-13、TBD-14              TBD-13 是 Incident lifecycle；TBD-14 是 INVALID 後重新驗證            未證實。TR-031 是 Run 完成不代表
                                                                                                                                  Validity；不可因為都在 Validity 區段就對應
                                                                                                                                  Incident lifecycle 或 revalidation。維持
                                                                                                                                  UNVERIFIED。

  REG-18            v0.2 AC-01 用於 Allowlist；AC-02 用於   Register AC-01～AC-07 依序是 Policy 缺檔、SHA                         全部編號錯置。必須以 Register 原始 AC
                    Policy Version；AC-03 用於 SHA；AC-04   不符、格式／解析錯誤、不在 Allowlist、未知錯誤、缺少 Budget、Runner   編號重建，不可保留 v0.2 現有編號。
                    用於 Bundle；AC-05 用於                 權限擴大                                                              
                    Preflight；AC-06 用於 Preflight                                                                               
                    Record；AC-07 用於 Record write failure                                                                       

  REG-19            v0.2 AC-08～AC-11 用於                  Register AC-08～AC-11 依序是 FAIL 不覆寫、Verdict 產生但 Ledger write AC-08 部分對；AC-09～AC-11
                    FAIL、Verdict、Persistence、Integrity   失敗、Recovery 耗盡、Failure Record 寫入失敗                          的情境被錯位或拆分錯誤，需按原文重建。

  REG-20            v0.2 AC-12～AC-17 未逐項照 Register     Register AC-12～AC-17 依序是 Incident                                 必須照原始 AC 編號與情境重建；不得將 AC-12～17
                                                            closure、INVALID→VALID、TTL、TOCTOU、PENDING_VALIDATION、Validation   重新分配到其他 TR。
                                                            Record missing                                                        
  ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

## 4. 建議的修正原則

### 4.1 AC 對應

1.  AC ID 必須逐字保留 Register v0.1 的原始驗收情境，不可依 TR
    順序重新編號。
2.  每個 AC 可以對應一個或多個
    TR，但每個關係都要說明「直接驗證哪個需求」。
3.  如果 AC 只是驗證某個失敗情境，而 TR 的需求範圍更大，應標
    `PARTIAL-SUPPORT`。
4.  AC-14～AC-17 是 UNKNOWN 驗收議題，不能寫成已核准預期結果。

### 4.2 TBD 對應

1.  TBD 主題名稱及編號以 Register v0.1 為唯一基準。
2.  需求「可能涉及」某 TBD，不代表該 TBD 已完整涵蓋該 TR。
3.  TBD-01～TBD-08 應按其正式主題重新核對；不可把 Policy
    Registry、Bundle、Runner、TTL、TOCTOU、Preflight Records
    混成一個泛用 Preflight TBD。
4.  TBD-09～TBD-14 必須按正式主題而非 TR 編號順序配對。
5.  若 Register 沒有涵蓋某項 TR 的技術實作問題，標示
    `NO-EXPLICIT-TBD`，不要自行創造 TBD 編號。

### 4.3 TR 對應 AC 的候選方向

下表是依 Register AC 原文可建立的初步候選關係，不是已核准的一對一映射：

  ----------------------------------------------------------------------------------------------
  AC                      優先候選 TR              關係限制
  ----------------------- ------------------------ ---------------------------------------------
  AC-01                   TR-013, TR-014           Policy 缺檔時阻止正式
                                                   Run；需避免擴張到未列情境。

  AC-02                   TR-014                   SHA 不符時阻止正式 Run；TR-010 是版本 Hash
                                                   記錄要求，不等於 Preflight 驗證本身。

  AC-03                   TR-014                   格式／解析錯誤時阻止正式 Run。

  AC-04                   TR-001, TR-002           不在 Allowlist 不 Retry。

  AC-05                   TR-002                   未知錯誤預設不可 Retry。

  AC-06                   TR-003                   缺少 Retry Budget 不 Retry。

  AC-07                   TR-005                   Runner 不得擴大 Retry 權限。

  AC-08                   TR-023                   明確 FAIL 不得被 Retry 覆蓋。

  AC-09                   TR-024, TR-025           Verdict 已產生但 Ledger 寫入失敗，不重跑
                                                   Check，進入獨立 Persistence Recovery。

  AC-10                   TR-026                   Recovery 耗盡後保留 Integrity anomaly，Parent
                                                   不得 PASS。

  AC-11                   TR-019                   Failure Record 寫入失敗時不啟動正式
                                                   Run，stderr、nonzero exit。

  AC-12                   TR-030                   Incident closure 不自動改寫原始
                                                   `runValidity`。

  AC-13                   TR-028, TR-030           僅驗證禁止直接／自動
                                                   INVALID→VALID；不得擴大成禁止一切重新驗證。

  AC-14                   TR-013～TR-015（候選）   僅涉及 TTL 到期行為；具體 TR
                                                   關係待需求定義確認。

  AC-15                   TR-015（候選）           TOCTOU 是 Bundle 驗證與使用一致性；若 TR-015
                                                   僅表達 no-fallback，需另補明確 TR
                                                   需求或標無直接 TR。

  AC-16                   TR-027（局部）           只驗證 `PENDING_VALIDATION` 狀態規則；TR-027
                                                   整體範圍更廣。

  AC-17                   TR-027（候選）           Validation Record 缺失處理；Register 未在
                                                   TR-027～031 中明確列出獨立 Validation Record
                                                   需求，需確認是否缺少 TR。
  ----------------------------------------------------------------------------------------------

## 5. 下一版修正要求

建議下一份文件命名：

`P0-1_Retry_Policy_Source_to_Requirement_Traceability_Matrix_v0.3.md`

修正範圍：

-   保留 v0.2 已完成的 RP→TR 修正，不回退舊矩陣錯配。
-   重建第 5 節 TR→TBD 關係，依 TBD 正式主題重新判斷；不足處標
    `NO-EXPLICIT-TBD` 或 `UNVERIFIED`。
-   完整重建 TR→AC 關係，AC 編號與情境必須與 Register 一致。
-   對 AC-14～AC-17 保留 UNKNOWN，不得偽造已核准驗收結果。
-   若 AC-15 TOCTOU 或 AC-17 Validation Record 缺少明確 TR，應標示
    Register 的需求覆蓋缺口，不要硬塞入既有 TR。
-   保留 TR-006 `CONFIRMED-SUMMARY` 標籤差異，不自行正規化。
-   保留 K/D 為 CROSS-CHECK、K-12 為 replacement contract 的定位。
-   不修改原始 Library 文件、Core SPEC、Repository 或程式碼。

## 6. 最終判定

**v0.2 的 RP→TR 修正可作為下一版基礎；TR→TBD／AC 部分需重建。**

本次最重要的結論不是增加更多對應，而是恢復 Register
原始編號語意，並承認部分 TR 尚沒有明確 TBD 或 AC
覆蓋。這些缺口應留在文件中，交由後續治理／工程審查處理，不可用猜測補齊。

**文件狀態：WORKING AUDIT --- NOT APPROVED**
