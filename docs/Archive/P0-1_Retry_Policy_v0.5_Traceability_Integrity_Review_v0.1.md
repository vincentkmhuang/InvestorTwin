# P0-1 Retry Policy｜v0.5 Traceability Integrity Review v0.1

-   核對文件：`P0-1_Retry_Policy_Source_to_Requirement_Traceability_Matrix_v0.5.md`
-   基準來源：
    -   `P0-1_Retry_Policy_Technical_Requirements_and_Engineering_TBD_Register_v0.1.md`
    -   `P0-1_Retry_Policy_Historical_Decision_Recovery_and_Handoff_v0.1.md`
    -   `P0-1_Retry_Policy_Source_Evidence_Register_and_Recovery_Log_v0.3.md`
-   審查性質：追溯完整性與來源一致性審查
-   狀態：WORKING AUDIT --- NOT APPROVED

## 1. 結論

**v0.5 尚未達到 Core SPEC 整合門檻。**

本輪確認 G／E／RP 範圍邊界大致忠實保留來源；TR／TBD 主題索引與 AC
編號也以 Register v0.1 為基準。但 v0.5 仍有跨章節矛盾，主要集中在 Run
Validity / Validation 主題，以及 AC-14、AC-16 的候選 TR。

目前不建議直接把 v0.5 當成 Core SPEC
的完整追溯依據。先修正下列項目，再做一次定稿檢查即可；不需要重新建立整套矩陣。

## 2. 必須修正的追溯錯誤

  -------------------------------------------------------------------------------------------------------------------------------------
  Audit ID       嚴重度         v0.5 位置      問題                                  建議修正
  -------------- -------------- -------------- ------------------------------------- --------------------------------------------------
  TI-01          HIGH           §12.1          TR-031 的 Register 正式內容是「Run    RP-38 改為 `NO-EXPLICIT-TR / NO-MAPPING`。保留
                                RP-38→TR-031   Execution 完成不得推定 Run Validity   Validation Failure 摘要及 UNKNOWN，不得改配
                                               有效」，不是 Validation               TR-031。
                                               Failure。RP-38 的歷史摘要主題是       
                                               Validation                            
                                               Failure。兩者沒有可支持的直接關係。   

  TI-02          HIGH           §3.3、§11.1    RP-33～34 是 Run Metadata             改為 `NO-EXPLICIT-TR / NO-MAPPING`。可在備註保留
                                RP-33～RP-34   Validation；TR-027 只定義 Run         Run Metadata Validation 主題線索，並註明 Register
                                               Validity 與 Execution Status          尚無明確 TR 覆蓋；是否新增需求應另行決策。
                                               分離。兩者不是同一需求。把 TR-027     
                                               列為 PARTIAL-SUPPORT                  
                                               仍會造成錯誤追溯。                    

  TI-03          HIGH           §6 AC-14       AC-14 是 TTL 到期情境，但 §11.4       AC-14 改為
                                               GAP-01 已明確指出 TR-013～TR-015 沒有 `UNMAPPED-AC / REQUIREMENT-COVERAGE-GAP`；TBD-05
                                               TTL 數值、起算點或到期規則。保留      保留工程議題，不代表已有 TR。
                                               TR-013～015 候選會與 Gap 判定矛盾。   

  TI-04          HIGH           §6 AC-16       AC-16 是 `PENDING_VALIDATION`         AC-16 改為
                                               轉換情境；§11.4 GAP-03 已指出 TR-027  `UNMAPPED-AC / REQUIREMENT-COVERAGE-GAP`；TBD-09
                                               只要求 Validity 與 Execution Status   保留 UNKNOWN。
                                               分離，未定義該狀態及轉換。            

  TI-05          MEDIUM         §12.1          §11.1 仍保留                          在 §11.1 RP-38 明確標示「SUPERSEDED；無明確
                                RP-38、§11.1   RP-38→TR-028／TR-029，§12.1 再改配    TR」，並讓 §12.1 只保留 NO-MAPPING，不再指定
                                RP-38          TR-031。即使 §12 覆蓋                 TR-031。
                                               §11，讀者仍會看到兩個不同錯誤映射。   

  TI-06          MEDIUM         §6、§11.3      §11.3 說「其他 AC 關係維持舊表」，但  在權威修正表中明列 AC-14、AC-16
                                AC-14／AC-16   AC-14、AC-16 的舊候選映射已被         的覆蓋修正，避免僅依 Gap 表反向推讀。
                                               GAP-01／GAP-03 否定。                 
  -------------------------------------------------------------------------------------------------------------------------------------

## 3. 可確認通過的部分

### 3.1 G-01～G-12

-   v0.5 沒有自行建立 G↔RP／TR 對應。
-   G-01～G-12 保留為 Core SPEC 必須明確定義的治理分類。
-   G 名稱仍以歷史索引呈現，沒有冒充原始正式條文。
-   仍須注意：G-01～G-12
    的正式定義、逐條治理文字、適用範圍、例外、優先順序及完整 RP
    對應均未恢復。不能把「矩陣未造映射」解讀成 G 規則已完整追溯。

### 3.2 E-01～E-09

-   v0.5 明確將 E-01～E-09 與 Register 的 TBD-01～TBD-15 分開。
-   保留 Core SPEC 定義結果與限制、不指定完整工程實作方案的邊界。
-   沒有自行創造 E 編號與 TBD 編號的映射。

### 3.3 RP 範圍

-   RP-01～RP-21 以歷史摘要作逐列追溯，並標示
    SUMMARY-TRACEABLE；應持續避免把摘要誤稱原始逐項決策。
-   RP-22～RP-30 不依序號推定逐項主題，處理正確。
-   RP-31／RP-32 在第 11 節已覆蓋舊表錯配：TTL 與 TOCTOU 均沒有明確
    TR；TR-015 是 no-fallback。
-   RP-35／RP-36 已標示無明確 TR。
-   RP-37～RP-40 的大方向可保留，但 RP-38 必須依 TI-01 修正。
-   RP-41～RP-53 保留 Adjacent Governance，不納入 Core SPEC
    主體，符合來源範圍。

### 3.4 TR、TBD、AC 編號

-   TR-001～TR-031 的編號與主題依 Register v0.1。
-   TBD-01～TBD-15 的主題索引依 Register v0.1。
-   AC-01～AC-17 的情境依 Register v0.1。
-   TBD 與 AC 沒有互相替代；未有明確 TR 覆蓋者應維持 UNMAPPED／GAP。
-   §11／§12
    權威修正表已處理多項前版錯配，但舊表仍須清楚標示為已被覆蓋的歷史表格。

## 4. 建議修正後的追溯結果

  ----------------------------------------------------------------------------
  來源／驗收項目          建議最終關係            備註
  ----------------------- ----------------------- ----------------------------
  RP-33～RP-34            NO-EXPLICIT-TR          Run Metadata Validation
                                                  主題線索；現有 TR-027
                                                  不足以支持。

  RP-38                   NO-EXPLICIT-TR          Validation Failure
                                                  主題線索；TR-028／029／031
                                                  均不得硬配。

  AC-14                   UNMAPPED-AC             TTL 到期；GAP-01。

  AC-16                   UNMAPPED-AC             PENDING_VALIDATION
                                                  轉換；GAP-03。

  AC-15                   UNMAPPED-AC             TOCTOU；GAP-02。

  AC-17                   UNMAPPED-AC             Validation Record
                                                  缺失；GAP-04。
  ----------------------------------------------------------------------------

上述 NO-MAPPING 不等於該主題不重要，也不代表不得提出新需求；只表示現有
Register 沒有可證明的 TR 對應。若要新增
TR，必須另行走需求決策與核准程序，不得由矩陣作者直接補入。

## 5. 整體整合判定

  檢查面向               判定
  ---------------------- ----------------------------------------
  G-01～G-12 治理範圍    通過範圍保留；正式定義仍待恢復
  E-01～E-09 分類邊界    通過
  RP-01～RP-21           大致通過；保留摘要證據層級
  RP-22～RP-30           通過不逐號推定
  RP-31～RP-40           未通過；需修正 RP-33～34、RP-38
  RP-41～RP-53           通過範圍隔離；原始逐項決策仍缺
  TR-001～TR-031         編號基準正確；仍有局部追溯邊界錯誤
  TBD-01～TBD-15         主題索引正確；須維持與 E-01～E-09 分離
  AC-01～AC-17           未通過；AC-14、AC-16 仍有錯誤候選映射
  Core SPEC 整合準備度   NOT READY

## 6. 下一個最小修正工作

建議只建立 v0.6，處理 TI-01～TI-06：

1.  RP-38 改為 NO-MAPPING，不映射 TR-031。
2.  RP-33～RP-34 改為 NO-MAPPING，不映射 TR-027。
3.  AC-14、AC-16 改為 UNMAPPED-AC。
4.  將上述修正同步寫入權威修正表，不只留在稽核報告。
5.  更新核准前檢查清單，逐項驗證 GAP-01～04 與 AC-14～17 一致。
6.  保留 G/E/RP 範圍邊界，不增加任何推定 G↔RP／TR 映射。

**最終狀態：v0.5
通過部分結構與範圍檢查，但未通過追溯完整性審查；暫不建議整合 Core
SPEC。**

本次僅檢查文件與建立稽核報告，未修改 Register、Core SPEC、程式碼或
Repository。
