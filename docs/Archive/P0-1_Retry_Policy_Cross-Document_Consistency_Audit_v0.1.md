# P0-1 Retry Policy｜Cross-Document Consistency Audit v0.1

-   日期：2026-11-08
-   審查範圍：Source Evidence Register v0.3、Technical Requirements &
    Engineering TBD Register v0.1、Source-to-Requirement Traceability
    Matrix v0.1、Core SPEC Assembly Framework v0.1
-   性質：文件一致性檢查；不是治理決策、SPEC 核准或工程授權
-   結論：**可繼續維持文件組裝準備，但不可進入正式 Core SPEC
    定案或實作。**

------------------------------------------------------------------------

## 1. 審查摘要

四份文件在核心範圍分類上相容：

-   G-01～G-12：P0-1 Core SPEC 必須明確定義的治理規則。
-   E-01～E-09：Engineering TBD；Core SPEC
    定義結果與限制，不預先指定完整工程方案。
-   RP-41～RP-53：P0-1 Adjacent Governance，不納入 Core SPEC 主體。
-   原始逐項決策未恢復者，維持 SUMMARY-TRACEABLE、PARTIAL 或
    UNKNOWN，不得補寫。

目前沒有證據支持將 G-01～G-12、RP-01～RP-53 或 E-01～E-09
標記為原始決策恢復完成。

## 2. 發現事項

### AUD-01｜證據狀態用語不一致

-   文件：Technical Requirements & Engineering TBD Register v0.1
-   位置：TR-006
-   現況：TR-006 使用 `CONFIRMED-SUMMARY`。
-   問題：該文件第 2 節定義的狀態標記包含
    `CONFIRMED-SCOPE`、`SUMMARY-TRACEABLE`、`PARTIAL`、`UNKNOWN`、`ENGINEERING-TBD`、`NOT-AUTHORIZED`，但沒有定義
    `CONFIRMED-SUMMARY`。
-   影響：讀者無法確定它是否等同 SUMMARY-TRACEABLE，或代表較高證據等級。
-   建議處理：在不改變 D-11
    原始規則內容的前提下，先確認這是標籤筆誤還是刻意區分；確認前不要自行替換或提升證據等級。
-   狀態：DOCUMENT CONSISTENCY ISSUE。

### AUD-02｜K-12 replacement contract 與 P0-1 原始 RP 的來源邊界需要逐條標示

-   文件：Technical Requirements Register v0.1、Traceability Matrix v0.1
-   位置：TR-021～TR-026、Traceability Matrix 第 6 節及 K-12
    交叉決策索引。
-   現況：技術需求涉及 Execution Error、Verdict、Persistence、Ledger
    Recovery；文件同時提醒 K-12A～K-12G 是後來重建的 replacement
    contract，不是 2026-10-28 原始 Sprint contract。
-   問題：若工程或 SPEC 讀者只看 TR 編號，可能將 P0-1 RP 摘要與 K-12
    replacement contract 的支持來源混為一談。
-   建議處理：後續每條 TR 增加「來源依據」欄位，明確分開 RP 摘要、K／D
    決策、K-12 replacement contract；沒有原始來源支持的治理語意不得由
    K-12 回填成 P0-1 原始決策。
-   狀態：TRACEABILITY CLARIFICATION REQUIRED。

### AUD-03｜RP-41 摘要的 Check 與 Run Validity 語意應分開呈現

-   文件：Source Evidence Register v0.3
-   位置：RP-41 表格列。
-   現況：該列將「Check 不自動改判」及「Incident 關閉不自動改變原始
    Check／Run Validity」放在同一摘要句。
-   問題：Check Verdict 與 Run Validity
    是不同層次；若合併成一句，可能讓讀者誤以為 RP-41
    的原始主題已同時完整涵蓋兩種狀態。
-   建議處理：保留原始摘要中的兩個方向，但在未取得 RP-41
    原文前，分列為「Check 不自動改判（摘要）」與「runValidity
    保留原始結果（摘要線索）」；不宣稱兩者的正式關係已核實。
-   狀態：WORDING PRECISION REQUIRED。

### AUD-04｜Traceability Matrix 的 G 對應仍應保持 UNKNOWN

-   文件：Traceability Matrix v0.1、Core SPEC Assembly Framework v0.1
-   現況：矩陣明確將 G-01～G-12 的正式名稱、定義、RP 關聯列為
    UNKNOWN；Core SPEC Framework 也要求先恢復 G
    原始定義，不得以候選主題名稱代替。
-   判定：此處一致，無需改動。
-   狀態：PASS。

### AUD-05｜E-01～E-09 與 TBD-01～TBD-15 不得直接映射

-   文件：Technical Requirements Register v0.1、Core SPEC Assembly
    Framework v0.1
-   現況：兩份文件均明確禁止將 TBD-01～TBD-15 直接等同 E-01～E-09。
-   判定：此處一致，無需改動。
-   狀態：PASS。

### AUD-06｜RP-41～RP-53 的 Adjacent Governance 定位一致

-   文件：Source Evidence Register v0.3、Traceability Matrix v0.1、Core
    SPEC Assembly Framework v0.1
-   現況：三份文件均將 RP-41～RP-53 排除於 Core SPEC
    主體之外，並保留其治理重要性。
-   判定：範圍分類一致；RP-42～RP-53 原始逐項問答仍未恢復。
-   狀態：PASS（僅限範圍分類）。

## 3. Core SPEC 目前可用與不可用的內容

### 可用於組裝框架

1.  文件目的與範圍分類。
2.  G／E／RP 三類的治理範圍界線。
3.  證據標記與 UNKNOWN 保留原則。
4.  章節骨架及正式核准閘門。
5.  工程提案與審查流程的文件模板。

### 不可升格為正式規範性條文

1.  G-01～G-12 的正式定義及彼此關係。
2.  RP-01～RP-53 尚未恢復的原始問題、選項、回答及確認。
3.  RP-22～RP-30 的逐項精確映射。
4.  RP-31～RP-40 的完整 TTL、TOCTOU、Validation、Enum 及狀態轉換。
5.  E-01～E-09 的原始題目及個別治理邊界。
6.  任何僅由 K-12 replacement contract、K／D 其他決策或工程現況推導出的
    P0-1 原始治理條文。

## 4. 建議修正順序

  優先序   工作                             原則
  -------- -------------------------------- -----------------------------------------
  P0       AUD-01 證據標籤確認              先釐清詞彙，不自行更動原始決策
  P0       AUD-02 TR-021～TR-026 來源拆分   避免 K-12 與原始 RP 混源
  P1       AUD-03 RP-41 用語分層            避免 Check Verdict 與 Run Validity 混淆
  P1       保持 AUD-04～AUD-06 現況         這三項目前一致，不需為了更新而更新

## 5. 本次核對結論

本次是文件間一致性審查，沒有取得新的原始 G／RP／E
對話，因此不提升任何原始決策證據等級。

目前最需要處理的不是增加更多內容，而是避免三種來源混淆：

1.  歷史摘要與原始決策。
2.  P0-1 原始 RP 與 K-12 replacement contract。
3.  Check Verdict 與 Run Validity。

在這三項邊界清楚前，Core SPEC 維持 ASSEMBLY
DRAFT；不授權修改程式碼、執行測試、Git 操作或部署。
