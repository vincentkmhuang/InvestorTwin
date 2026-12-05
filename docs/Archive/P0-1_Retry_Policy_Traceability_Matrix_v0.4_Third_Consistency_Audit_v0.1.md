# P0-1 Retry Policy｜Traceability Matrix v0.4 Third Consistency Audit v0.1

-   核對對象：`P0-1_Retry_Policy_Source_to_Requirement_Traceability_Matrix_v0.4.md`
-   基準文件：`P0-1_Retry_Policy_Technical_Requirements_and_Engineering_TBD_Register_v0.1.md`
-   核對範圍：v0.4
    全文結構、版本紀錄、舊表與權威修正表的衝突、RP→TR／TR→TBD／AC→TR
    三層一致性。
-   狀態：WORKING AUDIT --- NOT APPROVED
-   限制：本次僅文件審查，未修改正式 Register、Core SPEC 或 Repository。

## 1. 稽核結論

v0.4 的方向正確：新增權威修正表，並明確聲明第 10
節優先於前面舊表。但**v0.4 仍不宜作為交接版本**，原因有：

1.  版本紀錄表的 v0.2、v0.3、v0.4 變更內容被合併在 v0.2
    同一列，無法辨識各版本實際變更。
2.  新增 GAP 區段後，文件出現兩個 `## 6`，章節編號重複。
3.  RP-38 在第 10.1 節仍映射
    TR-028／TR-029，與已確認的歷史摘要線索「Validation Failure；TR-031
    維持 PARTIAL」不一致。
4.  第 10.1 節將 RP-15→TR-025 標為 DIRECT-SUPPORT，可能超過 RP-15
    已知摘要主張；TR-025 的最窄支持應與 RP-17／RP-16 的
    Verdict/Persistence 分工一起核對，不能只用「PASS 後 Ledger write
    failure 不重跑 Check」概括整列需求。
5.  第 10.2 節仍把 TR-027 與 TBD-09／TBD-10 列為
    `POTENTIAL-RELATED`，但第 10.4 節 GAP-03／GAP-04 已指出 Register
    沒有明確 TR
    覆蓋；這兩處應明確區分「主題線索」與「需求追溯」，避免再次形成映射暗示。
6.  第 10 節是權威修正表，但第 3、5、6
    節保留的舊錯誤表仍容易被讀者複製使用；若維持歷史軌跡，需在每個相關章節開頭加上醒目失效聲明，或將舊表移至附錄。

## 2. 發現事項

  --------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  Audit ID       嚴重度         位置           問題                                                                 修正方向
  -------------- -------------- -------------- -------------------------------------------------------------------- --------------------------------------------------------
  V4-01          HIGH           §9 版本紀錄    v0.2、v0.3、v0.4 的內容被擠進 v0.2 一列，沒有獨立版本列。            重建版本表：v0.1、v0.2、v0.3、v0.4
                                                                                                                    各自一列，分別說明變更。

  V4-02          MEDIUM         §6、§7         新增「Register 需求覆蓋缺口」後，原 G／E／RP 範圍邊界仍標為          將後續章節依序重新編號；更新內文交叉引用。
                                               `## 6`，造成章節編號重複。                                           

  V4-03          HIGH           §10.1 RP-38    RP-38 仍對應 TR-028、TR-029，但歷史摘要只確認主題為 Validation       不得保留 TR-028／TR-029 確定映射。建議改為
                                               Failure，並特別要求 TR-031 維持 PARTIAL。                            TR-031（PARTIAL／SUMMARY-TRACEABLE），並明確限制只支持
                                                                                                                    Validation Failure 主題線索；若 Register TR-031
                                                                                                                    的原文未涵蓋此主張，則改列 NO-MAPPING
                                                                                                                    並將衝突留待來源核對。

  V4-04          HIGH           §10.1          RP-15 摘要支持「Verdict 產生後不得重跑 Check」及明確 FAIL            將 RP-15→TR-025 改為
                                RP-15→TR-025   不得覆寫；TR-025 的完整需求若還包含 Ledger Recovery                  PARTIAL-SUPPORT；將可支持的最窄主張限定為「Ledger write
                                               的其他條件，RP-15 不能單獨直接支持整列。                             failure 不得重跑 Check」，其餘 Persistence
                                                                                                                    行為不得由此推論。

  V4-05          MEDIUM         §10.2 TR-027   TBD-09／TBD-10 仍以 `POTENTIAL-RELATED` 列在 TR-027                  TR-027→TBD-09／TBD-10 改列
                                               下，容易被理解成有追溯關係。                                         `NO-MAPPING`；在備註中說明這些只是 RP-35／RP-36
                                                                                                                    主題線索，Register 缺少明確 TR（GAP-03／04）。

  V4-06          MEDIUM         §3、§5、§6 與  舊表中仍存在已被 §10                                                 在 §3、§5、§6 標題下加註「歷史表格；與 §10 衝突時以 §10
                                §10            覆蓋的錯誤／弱映射；雖有總體優先聲明，局部閱讀或複製時仍可能誤用。   為準」，或將舊表移至 Appendix（Historical Superseded
                                                                                                                    Tables）。

  V4-07          LOW            §10.6          核准檢查未要求版本紀錄與章節編號完成結構修正，也未要求 RP-38、TR-027 增加 V4-01～V4-06 對應的核准檢查項目。
                                核准前檢查     TBD 關係完成核對。                                                   
  --------------------------------------------------------------------------------------------------------------------------------------------------------------------------

## 3. 可保留的修正

以下 v0.4 修正方向可保留：

-   RP-07 限縮為 TR-013／TR-014／TR-015，不再支持 TR-017、TR-019。
-   RP-16 限縮為 TR-024；TR-025 的 Ledger recovery 不重跑 Check 不再由
    RP-16 單獨支持。
-   RP-31 TTL 不再映射一般 Preflight TR。
-   RP-32 TOCTOU 不再映射 TR-015 no-fallback。
-   AC-15、AC-17 維持需求覆蓋缺口，不硬配既有 TR。
-   GAP-01～GAP-06 保留為 Register 覆蓋缺口，不自動新增 TR。
-   矩陣分類與 Register §2.2 Evidence Label 分層；TR-006
    `CONFIRMED-SUMMARY` 保留原文。
-   K/D 僅作 CROSS-CHECK；K-12A～G 仍是後續替代合約，不是原始 Sprint
    Retry 合約。

## 4. 建議 v0.5 修正範圍

建議建立
`P0-1_Retry_Policy_Source_to_Requirement_Traceability_Matrix_v0.5.md`，只處理以下事項：

1.  重建版本紀錄表，明確分列 v0.1～v0.5。
2.  修正重複章節編號與所有章節引用。
3.  修正 RP-38 的 TR 關係；優先回到歷史摘要對 TR-031 的 PARTIAL
    線索，不得自行擴張成 TR-028／029。
4.  RP-15→TR-025 限縮為 PARTIAL-SUPPORT。
5.  TR-027→TBD-09／TBD-10 改為 NO-MAPPING；保留 GAP-03／04。
6.  將第 3、5、6 節舊表清楚標為 superseded，或移至歷史附錄，避免與第 10
    節並存造成誤用。
7.  核准前檢查納入以上修正項目。

## 5. 最終判定

**v0.4 是有效的修正工作底稿，但尚未通過第三輪一致性稽核。**

本輪沒有發現需要推翻 v0.4 全部內容的理由；應以針對性修正建立
v0.5。特別是 RP-38 的 TR
對應，應遵循「摘要只支持多少，就只記錄多少」原則。若原始 Register
與歷史摘要不能直接互相支持，應保留衝突，不得由矩陣作者自行裁定。

**文件狀態：WORKING AUDIT --- NOT APPROVED**
