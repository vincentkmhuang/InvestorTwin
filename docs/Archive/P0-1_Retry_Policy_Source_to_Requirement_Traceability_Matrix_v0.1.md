# P0-1 Retry Policy｜Source-to-Requirement Traceability Matrix v0.1

-   文件日期：2026-11-08
-   文件性質：來源追溯與需求映射工作底稿
-   狀態：Draft／待原始 Decision History 補齊
-   上游文件：
    1.  `P0-1_Retry_Policy_Historical_Decision_Recovery_and_Handoff_v0.1.md`
    2.  `P0-1_Retry_Policy_Technical_Requirements_and_Engineering_TBD_Register_v0.1.md`
-   **本文件不是正式核准 SPEC，也不是原始決策紀錄的替代品。**

------------------------------------------------------------------------

## 1. 目的

建立從歷史治理決策到工程需求、Engineering TBD
與驗收項目的可追溯關係，避免：

-   將歷史摘要誤認為原始逐項決策。
-   將工程建議誤認為使用者已核准的治理規則。
-   將某個 RP 主題直接推定為某個 G-Rule。
-   在原始決策缺失時自行補出選項、答案、狀態轉換或技術數值。

本矩陣只記錄目前可支持的關聯。未能證明的映射一律標示 `UNVERIFIED` 或
`UNKNOWN`。

## 2. 追溯狀態定義

  --------------------------------------------------------------------------------------------------------------
  狀態                         定義                                                   可否直接作為正式規格依據
  ---------------------------- ------------------------------------------------------ --------------------------
  CONFIRMED-SCOPE              使用者已確認分類或範圍                                 僅限該分類／範圍

  CONFIRMED-DECISION-SUMMARY   歷史摘要可追溯到已確認決策方向，但原始問答未完整恢復   不可單獨取代原始決策紀錄

  SUMMARY-ONLY                 僅有主題或摘要                                         不可

  PARTIAL                      只有部分決策方向可追溯                                 不可直接補齊缺口

  UNKNOWN                      原始定義、答案或必要細節未取得                         不可

  ENGINEERING-TBD              治理方向存在，但技術實作尚待工程提案                   不可自行決定

  UNVERIFIED-MAPPING           可能相關，但來源未證明兩者映射                         不可
  --------------------------------------------------------------------------------------------------------------

## 3. 文件層級與範圍追溯

  -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  來源／分類              已知內容                                                         狀態                         可支持的結論                           不可推論
  ----------------------- ---------------------------------------------------------------- ---------------------------- -------------------------------------- ------------------------------------
  G-01～G-12              使用者確認全部屬於 P0-1 Core SPEC 必須明確定義的治理規則         CONFIRMED-SCOPE              12 條治理規則必須納入 Core SPEC        各 G
                                                                                                                                                               的正式名稱、定義、條文及彼此映射

  E-01～E-09              使用者確認屬於 Engineering TBD                                   CONFIRMED-SCOPE              Core SPEC                              E-01～E-09 個別完整題目與答案
                                                                                                                        定義必要結果與限制；工程提出實作方案   

  RP-41～RP-53            使用者確認屬於 P0-1 Adjacent Governance，不納入 Core SPEC 主體   CONFIRMED-SCOPE              保留其獨立治理定位及必要介面           其完整原始問答、選項及逐項核准內容

  RP-01～RP-53            歷史上曾逐項討論及確認，但目前可取得資料不足以恢復完整原始問答   PARTIAL                      可保留可追溯摘要與來源缺口             不可重新設計或補寫成原始答案

  K-1～K-15、D-01～D-24   其他已確認的 Ledger、Run、Validity、Retry 相關決策摘要           CONFIRMED-DECISION-SUMMARY   作為交叉檢查與相依性線索               不得未經核對便全部歸入某個 G 或 RP
  -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

## 4. G-01～G-12 追溯矩陣

目前沒有取得 12 條 G 的原始正式定義及逐條決策問答。

  G ID   原始正式名稱   原始定義   對應 RP   技術需求               狀態
  ------ -------------- ---------- --------- ---------------------- ---------
  G-01   UNKNOWN        UNKNOWN    UNKNOWN   待原始定義恢復後映射   UNKNOWN
  G-02   UNKNOWN        UNKNOWN    UNKNOWN   待原始定義恢復後映射   UNKNOWN
  G-03   UNKNOWN        UNKNOWN    UNKNOWN   待原始定義恢復後映射   UNKNOWN
  G-04   UNKNOWN        UNKNOWN    UNKNOWN   待原始定義恢復後映射   UNKNOWN
  G-05   UNKNOWN        UNKNOWN    UNKNOWN   待原始定義恢復後映射   UNKNOWN
  G-06   UNKNOWN        UNKNOWN    UNKNOWN   待原始定義恢復後映射   UNKNOWN
  G-07   UNKNOWN        UNKNOWN    UNKNOWN   待原始定義恢復後映射   UNKNOWN
  G-08   UNKNOWN        UNKNOWN    UNKNOWN   待原始定義恢復後映射   UNKNOWN
  G-09   UNKNOWN        UNKNOWN    UNKNOWN   待原始定義恢復後映射   UNKNOWN
  G-10   UNKNOWN        UNKNOWN    UNKNOWN   待原始定義恢復後映射   UNKNOWN
  G-11   UNKNOWN        UNKNOWN    UNKNOWN   待原始定義恢復後映射   UNKNOWN
  G-12   UNKNOWN        UNKNOWN    UNKNOWN   待原始定義恢復後映射   UNKNOWN

**重要限制：** 過去曾出現將 G-01～G-12 對應到 Allowlist、Retry
Budget、Policy Bundle、Preflight、Run Validity
等主題的候選映射。由於沒有原始 G
定義可核對，該候選表不列入本矩陣，也不得用來填補 G-01～G-12。

## 5. RP-01～RP-53 逐項來源狀態

### 5.1 RP-01～RP-21

以下是目前可追溯的決策摘要主題，不代表已恢復原始問題、選項與使用者逐項答案。

  ------------------------------------------------------------------------------------------------
  RP                可追溯摘要主題                 主要需求映射             原始問答狀態
  ----------------- ------------------------------ ------------------------ ----------------------
  RP-01             中央 Allowlist；未列入者不得   TR-001、TR-002           原始問題／選項／回答
                    Retry                                                   UNKNOWN

  RP-02             Allowlist 中央治理及變更管理   TR-001、TR-005           原始問題／選項／回答
                                                                            UNKNOWN

  RP-03             各錯誤類別獨立 Retry Budget    TR-003                   原始問題／選項／回答
                                                                            UNKNOWN

  RP-04             Run 啟動時固定 Policy 版本     TR-007                   原始問題／選項／回答
                                                                            UNKNOWN

  RP-05             Policy                         TR-008、TR-009           原始問題／選項／回答
                    版本不可覆寫、歷史內容可回復                            UNKNOWN

  RP-06             Policy Version ID 與 SHA-256   TR-010                   原始問題／選項／回答
                                                                            UNKNOWN

  RP-07             Preflight                      TR-013～TR-015           原始問題／選項／回答
                    驗證；失敗不得啟動正式 Run                              UNKNOWN

  RP-08             Preflight Failure Record       TR-016、TR-018           原始問題／選項／回答
                                                                            UNKNOWN

  RP-09             Preflight Record 儲存及        TR-016、TBD-08           原始問題／選項／回答
                    Append-only 方向                                        UNKNOWN

  RP-10             Preflight Failure Record 獨立  TR-017                   原始問題／選項／回答
                    UUID                                                    UNKNOWN

  RP-11             Failure Record 寫入失敗時      TR-019                   原始問題／選項／回答
                    fail-closed                                             UNKNOWN

  RP-12             Preflight Record               TR-020、TBD-03           原始問題／選項／回答
                    `recordSha256`                                          UNKNOWN

  RP-13             Preflight timestamp 遵循 K-6   TR-018                   原始問題／選項／回答
                                                                            UNKNOWN

  RP-14             Execution Error 與 Check       TR-021、TR-022           原始問題／選項／回答
                    Verdict 分離                                            UNKNOWN

  RP-15             Retry 判斷依正式 Verdict       TR-022、TR-023           原始問題／選項／回答
                    是否產生                                                UNKNOWN

  RP-16             Verdict Generated 與           TR-024                   原始問題／選項／回答
                    Persistence 分離                                        UNKNOWN

  RP-17             Verdict 保留；Ledger Recovery  TR-025、TR-026           原始問題／選項／回答
                    不重跑 Check                                            UNKNOWN

  RP-18             Ledger Write Recovery 獨立     TR-004、TR-026           原始問題／選項／回答
                    Allowlist／Budget                                       UNKNOWN

  RP-19             兩套 Policy 共用               TR-004、TR-012           原始問題／選項／回答
                    Registry，但分類及預算分離                              UNKNOWN

  RP-20             Policy 獨立更新；Registry      TR-011、TR-012、TBD-02   原始問題／選項／回答
                    Bundle 一致發布                                         UNKNOWN

  RP-21             Check 與 Ledger Recovery       TR-004、TR-005           原始問題／選項／回答
                    錯誤命名空間分離                                        UNKNOWN
  ------------------------------------------------------------------------------------------------

### 5.2 RP-22～RP-30

目前僅能恢復主題與部分方向；逐項原始問答尚未取得。

  ----------------------------------------------------------------------------------------
  RP                可追溯主題              可連結需求／TBD              狀態
  ----------------- ----------------------- ---------------------------- -----------------
  RP-22             Release Compatibility   TBD-04                       SUMMARY-ONLY

  RP-23             Release                 TBD-04                       SUMMARY-ONLY
                    Compatibility／Runner                                
                    支援範圍                                             

  RP-24             Runner 相關治理         TBD-04                       SUMMARY-ONLY

  RP-25             Runner 相關治理         TBD-04                       SUMMARY-ONLY

  RP-26             Policy 版本相關         TR-007～TR-010；TBD-01～03   SUMMARY-ONLY

  RP-27             Policy 版本／Preflight  TBD-01～03、TBD-07           SUMMARY-ONLY
                    相關                                                 

  RP-28             Preflight／紀錄關聯     TBD-07、TBD-08               SUMMARY-ONLY

  RP-29             Preflight／紀錄關聯     TBD-08                       SUMMARY-ONLY

  RP-30             Preflight／紀錄關聯     TBD-08                       SUMMARY-ONLY
  ----------------------------------------------------------------------------------------

不得只憑主題將上述項目定義成已核准的 Release Compatibility、Runner
Version、Policy Version 或 Preflight 規格。

### 5.3 RP-31～RP-40

  --------------------------------------------------------------------------------------------------------------------------
  RP                可追溯主題                 已知方向                             仍未知／不可推定
  ----------------- -------------------------- ------------------------------------ ----------------------------------------
  RP-31             Preflight TTL              Preflight 有效期限曾被討論           TTL 數值、起算點、到期條件、例外

  RP-32             TOCTOU                     Preflight                            正式防護方案、鎖定／驗證方式、失敗處理
                                               與實際執行之間存在一致性風險         

  RP-33             Run Metadata 驗證          Run Metadata 驗證曾被討論            必要欄位、驗證時機、失敗行為

  RP-34             Pre-Run Validation         驗證失敗阻止執行的方向曾被摘要提及   完整驗證條件及其與 Preflight 的關係

  RP-35             `PENDING_VALIDATION`       該狀態曾被討論                       所屬實體、進入／離開條件、轉換規則

  RP-36             Validation Record          Validation Record 曾被討論           定義、欄位、不可變性、保存及關聯

  RP-37             Run Validity 與 Execution  兩個維度不得混為一談的方向可追溯     完整狀態模型、Enum、轉換與優先順序
                    Status 分離                                                     

  RP-38             Run Validity 狀態管理      與 Run Validity 有關的主題可追溯     原始問題、選項、答案及完整規則

  RP-39             `runValidity` 與           保留原始 Run Validity，另設 Incident Enum、Incident lifecycle、完整欄位與關係
                    `validityIncidentStatus`   衍生狀態                             
                    分離                                                            

  RP-40             INVALID → VALID            不得因 Incident 關閉自動恢復原始 Run 是否存在重新驗證流程、新 Run
                                               Validity                             關係及完整狀態機
  --------------------------------------------------------------------------------------------------------------------------

RP-31～RP-40 的詳細技術內容均應視為
PARTIAL／UNKNOWN；不得將摘要圖表或推論補成正式狀態機。

### 5.4 RP-41～RP-53

使用者已確認這一組屬於 P0-1 Adjacent Governance，不納入 P0-1 Core SPEC
主體。此分類不等於每一條的原始問答均已恢復。

  --------------------------------------------------------------------------------------
  RP                目前可追溯狀態      原始問答          工程處理
  ----------------- ------------------- ----------------- ------------------------------
  RP-41             摘要可追溯：Check   未完整恢復        保留摘要；不得擴寫成完整條文
                    不自動改判                            

  RP-42             Adjacent Governance UNKNOWN           待原始決策恢復
                    分類已確認                            

  RP-43             Adjacent Governance UNKNOWN           待原始決策恢復
                    分類已確認                            

  RP-44             Adjacent Governance UNKNOWN           待原始決策恢復
                    分類已確認                            

  RP-45             Adjacent Governance UNKNOWN           待原始決策恢復
                    分類已確認                            

  RP-46             Adjacent Governance UNKNOWN           待原始決策恢復
                    分類已確認                            

  RP-47             Adjacent Governance UNKNOWN           待原始決策恢復
                    分類已確認                            

  RP-48             Adjacent Governance UNKNOWN           待原始決策恢復
                    分類已確認                            

  RP-49             Adjacent Governance UNKNOWN           待原始決策恢復
                    分類已確認                            

  RP-50             Adjacent Governance UNKNOWN           待原始決策恢復
                    分類已確認                            

  RP-51             Adjacent Governance UNKNOWN           待原始決策恢復
                    分類已確認                            

  RP-52             Adjacent Governance UNKNOWN           待原始決策恢復
                    分類已確認                            

  RP-53             Adjacent Governance UNKNOWN           待原始決策恢復
                    分類已確認                            
  --------------------------------------------------------------------------------------

注意：目前記憶中存在 RP-42～RP-53
的較詳細摘要，但本矩陣不把這些摘要視為已取得原始問題、選項及逐項答案。若要將摘要轉成工程需求，必須先核對其來源及使用者確認紀錄。

## 6. 技術需求到 TBD／驗收項目的映射

此處只呈現工程工作底稿的追溯關係，不代表所有需求都已獲正式核准。

  ----------------------------------------------------------------------------------------
  技術需求               關聯 TBD                 初步驗收項目          追溯限制
  ---------------------- ------------------------ --------------------- ------------------
  TR-001～TR-006         TBD-01、TBD-04           AC-04～AC-07          RP 原始問答未恢復
  Allowlist／Budget                                                     

  TR-007～TR-012 Policy  TBD-01～TBD-04           AC-02、AC-03          RP-22～30 細節不足
  版本／Bundle                                                          

  TR-013～TR-020         TBD-03、TBD-07、TBD-08   AC-01～AC-03、AC-11   TTL／TOCTOU
  Preflight                                                             不可補寫

  TR-021～TR-026         TBD-01、TBD-08           AC-08～AC-10          須與 K-12
  Verdict／Persistence                                                  replacement
                                                                        contract 及 Ledger
                                                                        決策核對

  TR-027～TR-031 Run     TBD-09～TBD-14           AC-12～AC-17          RP-31～40
  Validity                                                              原始狀態機未恢復
  ----------------------------------------------------------------------------------------

## 7. 交叉決策依賴索引

下列 K／D 決策可作為核對線索，但不能自動替代 RP 原始決策。

  -------------------------------------------------------------------------------------------------
  決策              已知方向                          可能相關的工程主題   使用限制
  ----------------- --------------------------------- -------------------- ------------------------
  K-1               NOT_STARTED、Path                 Run／Child／Check    不可混成單一狀態
                    Coverage、executionCompleteness   結果                 
                    分層                                                   

  K-3 D-01          JSONL 為權威事件來源；SQLite      Ledger persistence   不代表 Retry Policy
                    為可重建索引                                           Registry
                                                                           必須使用相同儲存技術

  K-3 D-03          Waiver 獨立事件；原始 FAIL 保留   Verdict／Waiver      不可擴大 Waiver 權限

  K-3 D-06          run_end 寫入失敗，強制 nonzero    Persistence failure  不等於所有錯誤採相同
                    exit                                                   Retry 規則

  K-3 D-07          Ledger Integrity 非 OK，Parent    Ledger Recovery      不得以 Retry 成功掩蓋
                    不得 PASS                                              Integrity 問題

  K-3 D-09          每個事件 fsync                    Ledger write         不等於 Policy Registry
                                                      durability           的發布方案

  K-3 D-11          File-lock 最多 5 次額外           特定檔案鎖定錯誤     不是所有 Retry
                    Retry、500ms                                           的通用預設

  K-3 D-16          Restart 建立新 Run，previousRunId Run restart          不代表可沿用舊 Preflight
                    關聯                                                   

  K-4               Run、Child、Check Event、Waiver   資料模型             不得合併事件實體
                    Event 分離                                             

  K-6               UTC、毫秒精度、Asia/Taipei 顯示   Timestamp            不得用檔案 mtime
                                                                           代替事件時間

  K-7               Legacy report 無 runId            Run provenance       不得虛構 runId
                    不可推定有效                                           

  K-8               每個 Run 獨立聚合                 Run aggregation      不得跨 Run 合併 B7 結果

  K-11              外部 consumer 相容性需保留        API／Schema          不可逕自移除欄位
                                                      compatibility        

  K-12A～G          Retry replacement contract        Retry semantics      是新重建合約，不是 10/28
                                                                           原始 Sprint 合約

  K-15              Waiver 只適用符合條件的 Fed Check Waiver authority     不可讓額外合約自行產生
                    Event                                                  Waiver 權限
  -------------------------------------------------------------------------------------------------

## 8. 來源恢復待辦

  -------------------------------------------------------------------------------------------------------
  優先序            待恢復來源        目的                                   完成條件
  ----------------- ----------------- -------------------------------------- ----------------------------
  P0                2026-09-25        恢復 G 正式名稱、定義、治理條文        12
                    G-01～G-12                                               條逐條可定位原文與確認結果
                    原始討論                                                 

  P0                RP-01～RP-21      恢復問題、選項、使用者回答及最終結果   21 條逐項可追溯
                    原始逐項對話                                             

  P0                RP-22～RP-30      恢復                                   9 條逐項可追溯
                    原始逐項對話      Release／Runner／Policy／Preflight     
                                      決策                                   

  P0                RP-31～RP-40      恢復 TTL、TOCTOU、Validation、Run      10 條逐項可追溯
                    原始逐項對話      Validity                               

  P1                RP-41～RP-53      恢復 Adjacent Governance 原始決策      13 條逐項可追溯
                    原始逐項對話                                             

  P1                E-01～E-09        恢復各 Engineering TBD 題目            9 條逐項可追溯
                    原始定義                                                 

  P1                K／D 與 RP／G     確認決策依賴及優先順序                 每條映射有原始來源支持
                    的原始交叉引用                                           
  -------------------------------------------------------------------------------------------------------

## 9. 決策恢復紀錄格式

每一條 G／RP 恢復時，應保存以下欄位：

  欄位                 說明
  -------------------- -------------------------------------
  decisionId           G-xx 或 RP-xx
  sourceConversation   原始對話串名稱
  sourceDateTime       原始討論日期及時間（若可得）
  originalQuestion     原始問題全文
  originalOptions      原始選項全文
  userAnswer           使用者原始回答
  finalDecision        最終確認內容
  laterRevision        後續修訂及時間
  currentStatus        Confirmed／Revised／Open／Unknown
  relatedDecisions     有原始依據的關聯決策
  sourceEvidence       可回查的訊息、截圖或檔案位置
  recoveryConfidence   Exact／Excerpt／Summary／Unverified

不得以 AI 重述取代 `originalQuestion`、`originalOptions` 或
`userAnswer`。

## 10. 文件使用規則

1.  本矩陣是追溯工具，不是新的治理決策。
2.  `UNVERIFIED-MAPPING` 不得轉成正式關聯。
3.  `UNKNOWN`
    不得被改寫為「尚未決定」；前者可能是決策曾發生但原文未取得。
4.  `SUMMARY-ONLY` 不等於原始問答已恢復。
5.  工程可對 TBD 提案，但不得自行決定治理語意。
6.  任何新確認或修訂必須記錄來源、日期、原文及版本差異。
7.  原始決策、後續摘要、工程提案、實際程式行為必須分層保存。

## 11. 目前結論

目前可確定： - G-01～G-12 必須納入 P0-1 Core SPEC 的治理規則範圍。 -
E-01～E-09 屬 Engineering TBD。 - RP-41～RP-53 屬 P0-1 Adjacent
Governance。 - 部分 RP 技術方向已有摘要可追溯，可作為工程盤點線索。 -
Run Validity 與 Incident 狀態分離、禁止 Incident 關閉自動恢復原始
INVALID，是目前可保留的決策方向。

目前不能確定： - G-01～G-12 的原始正式名稱、逐條定義及 RP 對應。 -
RP-01～RP-53 的完整原始問題、選項、使用者回答及逐項最終確認。 -
RP-31～RP-40 的完整狀態機及工程細節。 - E-01～E-09 的逐項原始定義。 -
技術需求與 G／RP 的完整正式映射。

**因此，本文件可用於追蹤及工程討論，但不可作為 P0-1 Retry Policy FINAL
或正式實作授權。**
