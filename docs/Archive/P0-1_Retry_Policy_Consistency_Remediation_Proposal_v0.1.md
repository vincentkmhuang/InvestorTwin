# P0-1 Retry Policy｜Consistency Remediation Proposal v0.1

-   日期：2026-11-08
-   依據：Cross-Document Consistency Audit v0.1
-   性質：文件修正建議；未經確認，不修改原始文件
-   狀態：PROPOSED --- NOT APPLIED

------------------------------------------------------------------------

## 1. 本文件目的

將 AUD-01～AUD-03
轉成可執行的文件整理步驟，避免同一問題反覆討論。本文不新增治理決策、不補寫原始
RP 問答、不授權程式或 SPEC 實作。

## 2. AUD-01｜`CONFIRMED-SUMMARY` 標籤

### 現況

Technical Requirements Register v0.1 的 TR-006 使用
`CONFIRMED-SUMMARY`，但該文件第 2 節沒有定義此標籤。

### 建議處理

建議將 TR-006 的來源狀態統一為
`SUMMARY-TRACEABLE`，但在正式修改前，應先確認 `CONFIRMED-SUMMARY`
是否只是編輯時誤植。

### 不得做的事

-   不得將 TR-006 提升為 `CONFIRMED`。
-   不得因 D-11 曾有明確決策，就推論所有相關技術細節都已確認。
-   不得將 D-11 的 file-lock retry 次數及間隔擴張為通用 Retry Policy。

### 狀態

`PROPOSED — NEEDS LABEL CONFIRMATION`

## 3. AUD-02｜TR-021～TR-026 的來源分層

### 現況

TR-021～TR-026 涉及 Execution Error、Check Verdict、Retry
Eligibility、Verdict Persistence、Ledger Write Recovery 及 Integrity
anomaly。現有文件同時引用 P0-1 RP 摘要與 K-12 replacement
contract，存在來源混淆風險。

### 建議文件處理

在 Technical Requirements Register 每一條 TR 增加下列欄位：

  欄位            用途
  --------------- -------------------------------------------
  P0-1 原始來源   RP ID、原始對話位置；未取得時標示 UNKNOWN
  歷史摘要來源    摘要文件及證據等級
  交叉參照        K／D 決策或 K-12 replacement contract
  可支持範圍      該來源實際支持的內容
  不可推論範圍    不得由該來源延伸的內容

### 來源使用規則

1.  P0-1 原始 RP 是恢復 P0-1 原始治理決策的主要依據。
2.  K／D 決策可作為相依性與一致性檢查，不自動取代 RP。
3.  K-12A～K-12G 必須標示為後續 replacement contract。
4.  若某條 TR 的內容只有 K-12 支持，應標示為 K-12 交叉參照，不得標成
    P0-1 RP 已確認。
5.  若同一需求有多個來源，必須分別說明各來源支持哪一部分，不可合併成一個未分層的「已確認」。

### 狀態

`PROPOSED — DOCUMENTATION CHANGE ONLY`

## 4. AUD-03｜RP-41 摘要語意分層

### 現況

目前摘要將 Check 不自動改判及 Incident 關閉不自動改變原始 Check／Run
Validity 放在同一列，容易混淆 Check Verdict 與 Run Validity。

### 建議呈現

在 Source Evidence Register 中分開記錄：

-   `RP-41 / 摘要線索 A：Check 不自動改判。`
-   `RP-41 / 摘要線索 B：Incident 關閉不自動改變原始 Run Validity。`

第二項在取得原始來源前，只作為歷史摘要線索；不得推論兩者在 RP-41
原始決策中的精確關係。

### 狀態

`PROPOSED — WORDING CLARIFICATION`

## 5. 不需修改的項目

以下內容經交叉核對一致，維持原狀：

  項目            維持內容
  --------------- ----------------------------------------------------
  G-01～G-12      屬 P0-1 Core SPEC，原始定義尚待恢復
  E-01～E-09      屬 Engineering TBD；Core SPEC 定義結果與限制
  RP-41～RP-53    屬 P0-1 Adjacent Governance，不納入 Core SPEC 主體
  G 與 RP 映射    未有原始證據者維持 UNKNOWN／UNVERIFIED
  E 與 TBD 編號   不得將 E-01～E-09 直接映射為 TBD-01～TBD-15

## 6. 建議執行順序

1.  先確認 AUD-01 標籤是否為誤植。
2.  在 TR-021～TR-026 增加來源分層欄位。
3.  在 RP-41 摘要中分開 Check 與 Run Validity 語意。
4.  對照 Traceability Matrix，確認所有更新仍保留 UNKNOWN／UNVERIFIED。
5.  更新文件版本紀錄，保留舊版，不覆寫歷史版本。

## 7. 本次未執行事項

本提案沒有修改： - Technical Requirements Register v0.1 -
Source-to-Requirement Traceability Matrix v0.1 - Source Evidence
Register v0.3 - Core SPEC Assembly Framework v0.1 -
Repository、程式碼、測試、Git 或部署狀態

**結論：三項修正方向已具體化，但尚未套用至原始文件。AUD-01
的標籤意義尤其不應由整理者自行定案。**
