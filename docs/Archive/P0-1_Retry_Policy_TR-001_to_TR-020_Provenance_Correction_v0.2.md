# P0-1 Retry Policy｜TR-001～TR-020 Provenance Correction v0.2

**狀態：CORRECTION WORKING DRAFT｜取代 v0.1 中 TR-001～TR-020
的錯置對應，不代表原始 RP 問答已恢復。**

## 1. 修正聲明

前一版 `TR-001_to_TR-031_Provenance_Register_v0.1`
將多個需求主題錯置到不同 TR 編號。經核對原始
`Technical Requirements and Engineering TBD Register v0.1`，本文件重新依該文件的
TR 編號、需求文字及證據標記建立 TR-001～TR-020 對照。

**使用規則：** - 本文件的 TR 編號及需求主題，以 Technical Requirements
Register v0.1 為準。 - RP
欄位僅列出內容相符的歷史摘要線索，不宣稱已證明原始逐項編號映射；原始逐項問答仍未恢復。 -
K/D 欄位是後續決策交叉參照，不回填成 P0-1 原始 RP 決策。 -
`CONFIRMED-SUMMARY` 不是 Technical Requirements Register 2.2
所定義的標記；本文件保留其原始標示並列為標記定義問題，不自行更名。 -
本文件不授權修改原始文件、Core SPEC、程式碼、測試、Git 或部署。

## 2. 原始 TR 編號與需求校正表

  -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  TR             Technical Requirements Register    原文件證據標記                    對應歷史摘要線索（內容對照，非原始編號證明）   K/D 交叉參照與限制
                 v0.1 的需求                                                                                                         
  -------------- ---------------------------------- --------------------------------- ---------------------------------------------- ------------------------------------------------
  TR-001         Retryable 錯誤須由中央 Allowlist   SUMMARY-TRACEABLE                 RP-01：Retry 對象由中央 Allowlist 明列         K-12G 是後續 replacement contract；不取代原始 RP
                 明確列出                                                                                                            

  TR-002         未列入 Allowlist 的錯誤不得        SUMMARY-TRACEABLE                 RP-01：未列入者及未知錯誤預設不可 Retry        K-12B／G 可作後續一致性參照
                 Retry；未知錯誤預設不可 Retry                                                                                       

  TR-003         每種可 Retry                       SUMMARY-TRACEABLE                 RP-03：每種可 Retry                            K-12F 為後續契約；不得混淆 D-11 特例
                 錯誤須有明確最大次數及間隔                                           錯誤需明確最大次數與間隔；缺一即不得 Retry     

  TR-004         Check Retry 與 Ledger Write        SUMMARY-TRACEABLE                 RP-18～RP-21：Ledger Write Recovery 有獨立     K-3 D-07 是 Ledger Integrity
                 Recovery 分開分類及計算預算                                          Allowlist／Budget；兩類 Policy 共用 Registry   後續規則，不是分類／預算本身
                                                                                      但分類及預算分開；錯誤命名空間分離             

  TR-005         Runner 不得自行擴大 Retry          SUMMARY-TRACEABLE                 RP-01、RP-02、RP-18、RP-19 的摘要均含 Runner   K-12G 可作後續交叉參照；不得把 Runner
                 權限或次數                                                           不得自行擴權方向                               實作現況當原始決策

  TR-006         D-11 file-lock 規則獨立：最多 5    CONFIRMED-SUMMARY（原文件標記）   Historical Decision Recovery 摘要明確註明 D-11 **標記異常待釐清**：CONFIRMED-SUMMARY 未列於 TR
                 次額外 Retry、間隔 500ms                                             特定 file-lock 行為，不是所有錯誤的通用預設    Register 2.2 證據標記定義；D-11
                                                                                                                                     是特定規則，不可泛化

  TR-007         Run 啟動時固定 Policy 版本         SUMMARY-TRACEABLE                 RP-04：Run 啟動時固定 Policy version，Run      K-12 不構成此項的原始證據
                                                                                      中途不得切換                                   

  TR-008         已發布 Policy 版本不可覆寫         SUMMARY-TRACEABLE                 RP-05：已發布版本不可覆寫，修改建立新版本      RP-20 的不可變 Bundle 是相關但不同層次

  TR-009         Policy 內容須可依版本回復          SUMMARY-TRACEABLE                 RP-05：版本內容須可完整回復、歷史可追溯        具體保留期限、退役政策 UNKNOWN

  TR-010         Run 記錄 Policy Version ID 與      SUMMARY-TRACEABLE                 RP-06：Run 記錄 Policy Version ID 與內容       Hash canonicalization 及儲存方案不得自行補定
                 SHA-256                                                              SHA-256；儲存實作 TBD                          

  TR-011         Registry 發布及 Run                SUMMARY-TRACEABLE                 RP-20：Registry 發布完整不可變 Bundle；Run     RP-20
                 讀取必須避免混用不一致的 Policy                                      讀取一致完整 Bundle，不混用新舊設定            原始決策關聯仍待核對；不可直接指定原子發布技術
                 Bundle                                                                                                              

  TR-012         Check Retry 與 Ledger Recovery     SUMMARY-TRACEABLE                 RP-19～RP-20：共用 Central Policy              RP-21 的獨立錯誤命名空間與 Allowlist
                 可獨立更新，但共享 Registry                                          Registry／版本治理；兩類 Policy 可獨立更新     是補充線索；不可把共用版本治理解讀為共用預算
                 版本治理                                                                                                            

  TR-013         正式 Run 前必須完成 Policy         SUMMARY-TRACEABLE                 RP-07：正式 Run 前載入並驗證 Policy            完整 Preflight 檢查清單 UNKNOWN
                 Preflight                                                                                                           

  TR-014         Preflight 失敗時不得啟動正式 Run   SUMMARY-TRACEABLE                 RP-07、RP-08：驗證失敗阻擋正式 Run；Preflight  Preflight Failure Record 的細節另見 TR-016～020
                                                                                      失敗不建立正式 Run                             

  TR-015         不得自動 fallback 到舊版或預設     SUMMARY-TRACEABLE                 RP-07、RP-11：不得 fallback 到舊版／預設       不可由此推定所有錯誤處理均禁止任何人工復原
                 Policy                                                               Policy                                         

  TR-016         Preflight Failure Record 與正式    SUMMARY-TRACEABLE                 RP-08、RP-09：Preflight 失敗不建立正式         K-3 D-01 是後續 Ledger 儲存決策，不能直接套用為
                 Run 分開                                                             Run，另建獨立 Record；不進入 B7                Preflight Record 的儲存技術
                                                                                      Aggregate；Record 獨立保存、Append-only        

  TR-017         Preflight Failure Record 使用獨立  SUMMARY-TRACEABLE                 RP-10：`preflightFailureId` 與 `runId` 分離    UUID 產生時點及格式細節 UNKNOWN
                 UUID                                                                                                                

  TR-018         Preflight Failure Record           SUMMARY-TRACEABLE                 RP-09、RP-12 的摘要可支持獨立 Record 與        原始必要欄位、缺值規則及欄位間關係
                 保存失敗原因及可取得的版本／Hash                                     `recordSha256`；RP-06／RP-07 提供 Policy       UNKNOWN；不得自行補 schema
                 資訊                                                                 Version／Hash 相關背景                         

  TR-019         Failure Record                     SUMMARY-TRACEABLE                 RP-11：Record 無法寫入時不得 fallback          K-3 D-06 是 run_end
                 寫入失敗時不得啟動正式 Run；需                                       或啟動正式 Run；stderr、nonzero                寫入失敗，情境不同，不可混為同一規則
                 stderr 及 nonzero exit                                               exit；不得宣稱已保存                           

  TR-020         Preflight Record 有 `recordSha256` SUMMARY-TRACEABLE                 RP-12：每筆 Preflight Failure Record 有        K-3 D-01／D-09 是後續資料層決策，不定義此 Hash
                                                                                      `recordSha256`；canonicalization TBD           的 canonicalization
  -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

## 3. 重要的來源限制

### 3.1 TR-001～TR-005 與 RP-01～RP-03、RP-18～RP-21

上表的 RP 編號是按摘要內容做的可追溯對照，不表示已找到原始 RP
問題、選項及逐項回答。尤其 TR-004 同時涉及 Check Retry 與 Ledger Write
Recovery 的分類／預算分離，不能簡化成只有某一條 RP 摘要。

### 3.2 TR-006 與 D-11

D-11 file-lock 規則是特定錯誤行為：最多 5 次額外
Retry（不含初次嘗試）、間隔 500ms。不可將其當作所有錯誤的通用 Retry
Budget。原 Technical Requirements Register 將 TR-006 標示為
`CONFIRMED-SUMMARY`，但該標記未列入該文件的證據標記表。此為文件內部標記一致性問題，尚未獲得使用者澄清前，不更名、不升降級。

### 3.3 TR-007～TR-012 與 RP-04～RP-06、RP-19～RP-20

-   TR-007 對應 Run 啟動時固定 Policy 版本的摘要方向。
-   TR-008／009
    分別表達已發布版本不可覆寫、歷史內容可依版本回復；不可合併成單一技術實作決定。
-   TR-010 是 Run Metadata 記錄 Policy Version ID 與 SHA-256；Hash
    計算及儲存實作仍 TBD。
-   TR-011 是 Bundle 發布與讀取一致性。
-   TR-012 是兩種 Policy 可獨立更新，但共享 Registry
    版本治理；不代表共享錯誤分類或 Retry Budget。

### 3.4 TR-013～TR-020 與 RP-07～RP-13

RP-07～RP-13 的摘要可支持 Preflight 阻擋、不得 fallback、獨立 Failure
Record、獨立識別碼、寫入失敗處理、Hash 及時間欄位等方向。惟 TR-018 在
Technical Requirements Register
中提出的必要欄位集合，不能只靠摘要推定完整 schema；仍須保留 UNKNOWN。

## 4. v0.1 錯置對照的處理

`P0-1_Retry_Policy_TR-001_to_TR-031_Provenance_Register_v0.1.md` 的
TR-001～TR-020 不應再被引用為正確 TR 編號對照。尤其： - 不得把
TR-001～TR-006 解讀成 Policy version、Preflight、Record 或 Hash
的需求組。 - 不得把 TR-007～TR-020 依 v0.1 的錯置內容當成正式需求。 -
TR-021～TR-031 亦應在後續獨立核對時回到原 Technical Requirements
Register 原文，不應因本次修正而推定已驗證。

## 5. 後續核對次序

1.  以本文件校正 TR-001～TR-020 的編號與需求文字。
2.  另行核對 TR-021～TR-031，逐字依 Technical Requirements Register
    原文建立對照。
3.  將 RP 對照維持為「摘要內容對照」，直到原始 RP 問答可定位。
4.  TR-006 `CONFIRMED-SUMMARY` 標記維持待確認，不阻塞其他來源校正。
5.  完成以上工作後，再對 Source-to-Requirement Traceability Matrix 的
    TR／TBD／AC 關聯進行一致性稽核。

**結論：** 本版修正 TR-001～TR-020 的編號及主題錯置，沒有宣稱恢復原始 RP
問答，也沒有核准任何工程實作。
