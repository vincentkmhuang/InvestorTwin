# P0-1 Retry Policy｜Traceability Matrix Consistency Audit v0.1

**狀態：AUDIT WORKING DRAFT｜不修改原始 Traceability Matrix｜不構成 SPEC
核准**

## 1. 稽核範圍

核對
`P0-1_Retry_Policy_Source_to_Requirement_Traceability_Matrix_v0.1.md`
與： -
`P0-1_Retry_Policy_Technical_Requirements_and_Engineering_TBD_Register_v0.1.md` -
`P0-1_Retry_Policy_Historical_Decision_Recovery_and_Handoff_v0.1.md` -
TR-001～TR-020 Provenance Correction v0.2 - TR-021～TR-031 Provenance
Correction v0.1

本稽核只檢查矩陣內部對照是否符合上述來源，不推定原始 RP 問答已恢復。

## 2. 稽核結論

**Traceability Matrix v0.1 不宜直接作為正式追溯基準。**
文件本身已明確說明未證實的映射應標示 UNVERIFIED／UNKNOWN，但其第 5、6
節仍存在部分對照需要回到 Technical Requirements Register 原文重新核對。

## 3. 具體發現

  -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  Audit ID       位置              發現                                                                           風險                               建議處理
  -------------- ----------------- ------------------------------------------------------------------------------ ---------------------------------- --------------------------------------------------------
  TM-01          §5.1 RP-01～RP-21 RP-02 的變更治理線索映射 TR-001、TR-005；TR-001 是 Allowlist 明列、TR-005 是   讀者可能誤認 RP-02                 保留候選關聯並加註「摘要內容對照；原始問答 UNKNOWN」
                                   Runner                                                                         原始決策已逐字支持兩條 TR          
                                   不得擴權。這是可理解的內容關聯，但應明示是摘要內容對照，不是原始逐項決策映射                                      

  TM-02          §5.1 RP-08        RP-08 映射 TR-016、TR-018；TR-016 是 Record 與正式 Run 分離，TR-018            把「獨立 Record」摘要擴張為欄位    RP-08 僅支持 TR-016；TR-018 標示部分關聯，欄位要求需
                                   是失敗原因及可取得版本／Hash 資訊。RP-08 摘要明確支持獨立 Record／不建立正式   Schema 的來源                      RP-09／RP-12 等摘要或原始來源另證
                                   Run，但未必支持 TR-018 的完整欄位內容                                                                             

  TM-03          §5.1 RP-13        RP-13 映射 TR-018；其摘要內容是 `occurredAt` 時間格式，並非 TR-018             需求主題不相符                     將 RP-13 對應時間欄位需求（如原 Register
                                   的失敗原因／版本／Hash 資訊                                                                                       中可定位的時間欄位）；不得用來支持 TR-018

  TM-04          §5.1 RP-18        RP-18 映射 TR-004、TR-026。RP-18 摘要支持 Ledger Write Recovery 中央           把 Allowlist／Budget 規則誤作      RP-18 保留 TR-004 的內容關聯；TR-026 改由 RP-17 摘要支持
                                   Allowlist／Budget；TR-004 的分類及預算分離關聯合理，但 TR-026 的 Integrity     Integrity anomaly 來源             
                                   anomaly 主要由 RP-17 支持，RP-18 不足以支持 anomaly 結論                                                          

  TM-05          §5.1 RP-21        RP-21 映射 TR-004、TR-005。RP-21 摘要是兩種 Policy 使用不同錯誤命名空間與      把命名空間規則等同 Runner 權限規則 RP-21 主要關聯 TR-004；TR-005
                                   Allowlist；可支持分類分離，但 Runner 不得擴權的 TR-005 應由                                                       另列多個來源線索並保留摘要限制
                                   RP-01／RP-02／RP-18／RP-19 等摘要支持，不應只靠 RP-21                                                             

  TM-06          §5.2 RP-22～RP-30 矩陣為 RP-22～RP-30 指派了逐項主題／TBD 關聯，但 Historical Decision Recovery  可能將主題索引誤認為逐項來源映射   將逐項 RP 編號欄位改為 UNKNOWN／UNVERIFIED；保留一組不帶
                                   明確說明不能依摘要順序推定各主題與 RP 編號的精確對應                                                              RP 編號的主題集合及其候選 TBD

  TM-07          §5.3 RP-31～RP-40 RP-38 在矩陣中寫成「Run Validity 狀態管理」，但歷史摘要對 RP-38 的線索是       主題錯置及可能混淆 TR-031          RP-38 主題改回 Validation Failure；TR-031 維持
                                   Validation Failure；TR-031 是「不得因 Run Execution 完成而推定 Run Validity    的來源支持                         PARTIAL，不能升級
                                   有效」，原 Register 標記 PARTIAL                                                                                  

  TM-08          §5.3 RP-39        RP-39 描述 `runValidity` 與 `validityIncidentStatus` 分離；矩陣關聯            可能被當成完整欄位 Schema 已確認   保留內容關聯，明示只支持分離方向；欄位、Enum、生命週期
                                   TR-028／TR-029 是合理候選，但須保留 RP-39 原始問答 UNKNOWN                                                        UNKNOWN

  TM-09          §5.3 RP-40        RP-40 禁止因 Incident 關閉自動將 INVALID 改為 VALID；這支持                    語意被過度擴張                     保留 TR-030 關聯及原有限定；重新驗證、新 Run 關係維持
                                   TR-030。不得擴張為永久禁止重新驗證                                                                                UNKNOWN

  TM-10          §6 TR→TBD／AC     多個群組級映射（例如 TR-001～006 對 TBD-01／04、TR-013～020 對                 工程可能誤把群組對照當成每一 TR    拆成逐條候選關聯；沒有來源支持者標
                                   TBD-03／07／08）未逐條列出依據；同一群組內各 TR 的性質不同                     的直接 TBD 依賴                    UNVERIFIED，不把群組映射當成核准關係

  TM-11          §6 TR-013～TR-020 將整組 Preflight 映射至 TBD-03、TBD-07、TBD-08，無法清楚說明每一 TR            過度廣泛映射                       至少把 TBD-03 限定到涉及 SHA-256 的 TR-010／TR-020；其他
                                   為何需要每一 TBD；TBD-03 是 Hash canonicalization，主要與 TR-010／TR-020                                          TBD 逐項核對
                                   相關，不宜套用到全部 Preflight                                                                                    

  TM-12          §6 TR-021～TR-026 將整組 Verdict／Persistence 映射 TBD-01、TBD-08，矩陣未證明兩個 TBD            跨領域錯誤映射                     移除 TBD-08 對 TR-021～026 的群組式關聯；TBD-01
                                   對六條需求均適用；TBD-08 是 Preflight Failure Record                                                              也須逐項證明，否則 UNVERIFIED

  TM-13          §6 TR-027～TR-031 群組映射 TBD-09～TBD-14 大致涵蓋 Run Validity 主題，但不能理解成每條 TR        映射粒度不足                       逐項建立 TR-027～TR-031 與 TBD-09～14
                                   同時依賴全部 TBD                                                                                                  的候選關聯；未證實部分標 UNVERIFIED

  TM-14          §7 K/D            K/D 列表定位為「可能相關的工程主題」，整體方向正確；但若在其他章節將其當作 RP  後續文件引用時可能混層             每一 K/D 參照都標示為後續決策交叉檢查，不是 P0-1
                 cross-reference   原始決策依據，會違反文件本身的來源邊界                                                                            原始來源

  TM-15          §2 evidence       Matrix 定義 `CONFIRMED-DECISION-SUMMARY`，Technical Requirements Register 使用 跨文件證據標籤不一致               保留各文件原標記；建立明確對照前不得自動轉換或更名
                 labels            `SUMMARY-TRACEABLE`，且 TR-006 有未定義的 `CONFIRMED-SUMMARY`                                                     
  -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

## 4. 特別需要保留的正確邊界

1.  G-01～G-12：使用者確認的是納入 Core SPEC
    的範圍，不代表已取得正式名稱、定義或 G↔RP↔TR 映射。
2.  E-01～E-09：Engineering TBD 分類已確認，但不得將其直接映射至
    TBD-01～TBD-15。
3.  RP-41～RP-53：Adjacent Governance
    範圍已確認；原始逐項問題、選項、回答仍未恢復。
4.  RP-22～RP-30：只有主題集合，不可按序號推定每個 RP 的確切主題。
5.  RP-31～RP-40：可保留摘要方向，但不得補造 TTL、TOCTOU 實作、狀態
    Enum、Validation Record Schema 或 Incident lifecycle。
6.  K-12A～G：是後續 replacement contract，不是 2026-10-28 原始 Sprint
    Retry contract 的恢復。
7.  TR-006：`CONFIRMED-SUMMARY` 維持待釐清，不自行更名。

## 5. 建議的矩陣修訂方式

不建議直接在 v0.1 上局部改字後稱為 FINAL。建議建立 v0.2，採用以下欄位：

  ----------------------------------------------------------------------------
  欄位                                用途
  ----------------------------------- ----------------------------------------
  Source ID                           G／RP／K／D

  Source type                         原始決策／歷史摘要／後續決策／工程提案

  Source evidence level               原文件標記，不自動轉換

  TR ID                               需求編號

  Relationship                        Direct summary support／Partial
                                      support／Cross-check／Unverified

  Supported statement                 該來源實際支持的最窄主張

  Unsupported inference               不得從該來源推導的內容

  Original source locator             原始對話或訊息位置；未知則 UNKNOWN

  Notes                               需要後續核對的問題
  ----------------------------------------------------------------------------

## 6. 結論與下一步

-   Traceability Matrix v0.1 的追溯原則正確，但若干 RP↔TR 與 TR↔TBD／AC
    對照需要修正。
-   優先修正 TM-02、TM-03、TM-04、TM-06、TM-07、TM-10～TM-13。
-   不建立任何 G-01～G-12 的候選正式映射。
-   下一版矩陣應採逐項關聯、來源類型分層及最窄主張原則。

**本稽核不修改原始矩陣，也不構成任何治理決策或工程實作授權。**
