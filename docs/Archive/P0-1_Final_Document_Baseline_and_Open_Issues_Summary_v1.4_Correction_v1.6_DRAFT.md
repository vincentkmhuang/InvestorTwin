# P0-1 Final Document Baseline & Open Issues Summary v1.4

**文件日期：** 2026-11-08  
**文件狀態：** WORKING DRAFT — NOT APPROVED  
**適用範圍：** Investor Twin / P0-1 Retry Policy

---

## 1. 文件目的與定位

本文件彙整目前 P0-1 文件修正工作的受控基準、文件間的權責關係、已完成的修正、尚待原始證據補足的議題，以及後續正式審查順序。

本文件是基準摘要與工作交接文件，不取代任何原始決策紀錄、Core SPEC、Traceability Matrix 或 Provenance 文件；亦不構成任何 Gate 通過、SPEC 核准或實作授權。

## 2. 目前受控文件基準

| # | 文件 | 目前版本／狀態 | 定位 |
|---|---|---|---|
| 1 | P0-1 Core SPEC Draft | Correction v1.6 DRAFT | OI-28 §11.7 修訂草稿；NOT APPROVED |
| 2 | Source-to-Requirement Traceability Matrix | Correction v1.3 | 以修正版 §14 作為目前權威對照表 |
| 3 | TR-001～TR-020 Provenance Correction | Correction v1.0 | TR-001～TR-020 詳細來源沿革 |
| 4 | TR-021～TR-031 Provenance Correction | Correction v1.2 | TR-021～TR-031 詳細來源沿革；§7 為逐項來源分層依據 |
| 5 | TR-001～TR-031 Provenance Register | Correction v1.1 | 共通 Provenance 欄位與兩份分段附錄的索引；§9.2 指向 TR-021～TR-031 Correction v1.2 |
| 6 | GATE-07 Governance Review Rules | v0.1 DRAFT | OI-27 已確認之治理規則基礎；本次獨立審查程序草稿，NOT APPROVED |
| 7 | GATE-07 Review Item Register | v0.2 DRAFT — 已上傳並讀回驗證；v0.3 DRAFT 本地建立、待審閱 | 十一個 Review Work Packages；新增 G-01～G-12 及 AC-14～AC-17 獨立追蹤；正式審查狀態均 NOT REVIEWED |
| 8 | P0-1 Final Document Baseline & Open Issues Summary | v1.4 Correction v1.5 — 已上傳並讀回驗證；本版 v1.6 DRAFT 本地建立、待審閱 | 本摘要自身的受控基準與 Open Issues 狀態；所有修訂均採獨立版本，不覆寫既有檔案 |
| 9 | GATE-07 Entry Criteria Preflight | OI-31 E01／E02／E05 修訂草案 | 入口條件補強追蹤；不代表 Preflight 已重新執行或 GATE-07 已啟動 |

注意：目前基準以本表列示的 Correction 版本為準；較早的同名檔案及原始版本均應保留作為稽核紀錄，不應因本摘要更新而覆寫。Provenance Register Correction v1.0 的 §2 歷史表格效力註記及 §9.1／§9.2 逐項附表規則，均由 Correction v1.1 延續；其 §9.2 已更新指向 TR-021～TR-031 Provenance Correction v1.2。該分段附錄 v1.2 的 §7 為 TR-021～TR-031 現行逐項來源分層依據。

## 3. 文件權責與引用關係

1. **Core SPEC Draft**：目前受控組裝草案，負責呈現 P0-1 規範要求；不是原始 Decision Register，也不是已核准規格。
2. **Traceability Matrix**：修正版 §14 是目前權威的修正後追溯表。舊有且衝突的對照內容應標示為 `SUPERSEDED BY §14`，不可與 §14 並列為現行依據。
3. **TR-001～TR-020 Provenance Correction**：保存 TR-001～TR-020 的詳細來源與證據沿革。
4. **TR-021～TR-031 Provenance Correction**：保存 TR-021～TR-031 的詳細來源與證據沿革。
5. **Provenance Register**：§9 定義共通 Provenance 欄位，並連結上述兩份分段詳細附錄。

任何追溯關係都必須有來源證據支持。不得僅依編號接近、主題相似或文件排列位置推定 G、RP、TR、TBD、AC 之間的對應。

## 4. 已完成的主要修正

### 4.1 Provenance 與標籤
- TR-006 的 `CONFIRMED-SUMMARY` 保留為歷史原始字串，分類為 Dictionary Anomaly；不得將它當成正式 Evidence Label。
- 原始 RP 問答尚未找回的項目維持 `UNKNOWN`，不得以歷史摘要補寫成原始決策。
- 歷史 RP 摘要、K/D 交叉引用，以及 K-12 replacement contract 已分開處理。
- K-12A～K-12G 是後續替代契約，只能作為交叉檢查材料，不得回填或取代 P0-1 原始 RP 決策。

### 4.2 RP-41～RP-53 的相鄰治理邊界
- RP-41 的兩項線索已拆開：Check 不會自動重新判定；Incident closure 不會自動改變原始 Run Validity。
- RP-41～RP-53 維持 P0-1 Adjacent Governance，不納入 Core SPEC 主體。

### 4.3 Core SPEC 結構與治理
- Chapter 8 已區分 Retry 與正式 Run；未能由原始證據確認的 Retry 行為維持 `UNKNOWN`。
- 必要 Preflight failure 會阻止正式 Run。
- Chapter 11 的順序已固定。
- Governance Understanding PASS 與正式 GATE-07 PASS 已明確區分。
- GATE-09 的歷史狀態與目前受控草案狀態分開記錄：原始 Core SPEC Draft v0.1、Framework v0.1、Readiness Review v0.1 均記錄 GATE-09 `NOT STARTED`；使用者後續明確選擇 A，將目前受控 Core SPEC 狀態統一標示為 `NOT APPROVED`。這不代表 SPEC Approval 已開始或通過，歷史原件保持不變。

### 4.4 Traceability Matrix
- 舊有衝突對照標示為 `SUPERSEDED BY §14`。
- §14 為目前權威修正版。
- AC-14～AC-17 維持 `UNMAPPED-AC`，不得推定對應。
- §14.4 最後一項 checklist 仍未勾選，不得宣稱追溯檢查已全部完成。
- OI-11 使用者裁定已落實：RP-37 僅保留對 TR-027 的 PARTIAL-SUPPORT，不再建立 RP-37 → TR-028 個別映射；TR-028 的 RP-31～RP-36 僅作主題群組歷史參照。

### 4.5 OI-11／OI-12 文件一致性整理
- OI-11 的兩項使用者裁定（移除 RP-37 → TR-028 個別映射；修正 Core SPEC 對 TR-031 的描述）已分別反映於 Matrix Correction v1.3 與 Core SPEC Correction v1.5。這兩項是 2026-11-08 的新裁定，不是找回的原始 P0-1 RP 問答或原始證據。
- OI-12 交叉核對確認 Matrix v1.3、Core SPEC v1.5、TR-021～TR-031 Provenance Correction v1.0 與 Technical Requirements Register v0.1 在 RP-37／TR-028、RP-38～RP-40、TR-031 證據邊界上未發現新的衝突。
- Provenance Register Correction v1.0 §2 已加入歷史表格效力註記；§9.1／§9.2 的逐項附表為現行依據。原始歷史表格保留，不刪除、不提升其證據效力。
- 上述整理不改變任何 TR 證據狀態、不補造原始 RP 問答、不關閉仍缺少原始證據的 Open Issues，也不改變任何 Gate 狀態。

### 4.6 OI-13～OI-16 來源邊界與文件一致性修正
- OI-13 已完成 Source Recovery Closure & Evidence Boundary：原始 P0-1 對話來源恢復狀態為 `SOURCE RECOVERY EXHAUSTED / UNAVAILABLE`。此結論表示既有來源恢復工作已耗盡／不可取得，不表示原始 RP、G、E 定義已恢復，也不將 UNKNOWN 升級為已確認。
- OI-14 完成 Consistency Remediation Proposal v0.2 與相關稽核項目檢視；AUD-01 的 TR-006 Dictionary Anomaly containment 已完成；AUD-02 等來源分層／相鄰治理項目仍保留 PARTIAL 或 UNKNOWN 邊界，不宣稱全數通過。
- OI-15 已完成 TR-021～TR-031 Provenance Correction v1.1：§3 標示歷史對照效力，§6 指定 §7 為逐項來源分層依據；TR-027 僅保留 RP-37 PARTIAL-SUPPORT，TR-028 僅保留 RP-31～RP-36 群組歷史參照、不建立個別映射。
- OI-16 已完成兩份獨立文件修正並讀回驗證：TR-021～TR-031 Provenance Correction v1.2 修正 TR-028 需求文字、RP-38 NO-MAPPING 及 TR-029／TR-031 的來源邊界；Provenance Register Correction v1.1 §9.2 更新至上述 v1.2 文件。TR-029 維持 PARTIAL，RP-39 僅支持欄位分離的 PARTIAL-SUPPORT；TR-031 維持 PARTIAL，不主張個別 RP 映射；RP-40 僅支持 TR-030。


### 4.7 OI-18～OI-30｜GATE-07 審查準備與規則確認
- OI-18 完成正式 Governance Review 前置盤點，結論為 PRE-FLIGHT CONDITIONAL／NOT READY；未啟動 GATE-07。
- OI-19：使用者確認原始來源不可恢復不自動阻止整體 Governance Review，但 UNKNOWN 不得升格為 CONFIRMED。
- OI-20：使用者確認 GATE-07 Review Scope 設計。
- OI-21：提出十一個 Review Work Packages，當時為提案；後續納入 OI-27 確認稿基礎。
- OI-22～OI-24：完成 G-01～G-12 及 Ch.3～11 有限治理理解盤點、整體缺口分類；不代表正式 GATE-07 審查。
- OI-25～OI-26：形成 GATE-07 Entry Criteria、審查分類、結果判定及必要項目防規避規則提案。
- OI-27：使用者確認 GATE-07 Review Rules v0.1 作為後續正式審查的治理規則基礎。
- OI-28：依確認的文件修訂清單製作四份獨立修訂草稿；四份文件已上傳 Library 並逐份讀回驗證，Library 自動採用 duplicate-safe `(1)` 檔名，未覆蓋既有文件。
- OI-29：完成 G07-E01～E07 Entry Criteria Preflight；結論 CONDITIONAL／NOT READY。E01、E02、E06 需補強；E03、E04、E05、E07 具備可用基礎；未啟動 GATE-07。
- OI-30：Review Item Register v0.2、Baseline Summary v1.4 及 Baseline Summary Correction v1.0～v1.5 均已上傳 Library 並讀回驗證；Correction v1.5 已修正 §7 的上傳前工作指示。OI-30 僅涵蓋原文件版本／狀態文字校正，於本版記錄為 CLOSED（文件校正範圍）；不代表原始來源缺口、Preflight 缺口或正式 GATE-07 已結案。所有舊版均保留，不覆寫。
- 上述確認均屬目前工作階段的治理確認，不恢復原始 P0-1 RP／G／E 決策，不提升歷史摘要或 UNKNOWN 的證據等級。

## 5. Open Issues 狀態總表

本表區分「來源恢復工作是否已結束」與「原始決策內容是否已恢復」。來源恢復耗盡不等於原始要求已確認，也不自動關閉治理／追溯缺口。

| ID | 議題 | 目前狀態／處理原則 |
|---|---|---|
| OI-01 | RP-01～RP-53 原始問題、選項、回答與明確確認紀錄 | SOURCE RECOVERY EXHAUSTED / UNAVAILABLE；未恢復部分仍 UNKNOWN。不得再把重複搜尋列為前置條件，也不得以摘要補寫原始問答。 |
| OI-02 | G-01～G-12 正式定義 | 原始正式定義未恢復；索引僅 SUMMARY-TRACEABLE。維持 UNKNOWN，正式定義仍是治理缺口。 |
| OI-03 | E-01～E-09 原始問題、選項、回答與確認紀錄 | 原始來源未恢復；不得自行映射至 Engineering TBD-01～15。維持 UNKNOWN。 |
| OI-04 | 正式 Traceability Review | PARTIAL／NOT PASSED；尚未完成正式逐項 G／RP／TR／TBD／AC 追溯審查。 |
| OI-05 | AC-14～AC-17 原始要求與映射 | OPEN；維持 UNMAPPED-AC／GAP，不推定其對應。 |
| OI-06 | Technical Requirements Register v0.1 的來源與工程 TBD 邊界 | 已建立 Engineering Handoff Draft；原始決策驗證與正式 Engineering Review 仍待完成，不是核准實作規格。 |
| OI-07～OI-09 | RP-31～RP-40 歷史摘要、TR 對照及未知邊界 | 已完成部分來源分層／文件校正；原始 RP Q/A 仍 UNKNOWN。不得補造 TTL、TOCTOU、Validation Schema、Enum 或狀態機。 |
| OI-10 | Core SPEC、Provenance 與 Matrix 的歷史映射／文字一致性 | 已完成部分修正；不得把 OI-11 新裁定當成原始 RP 決策，仍須在正式 Traceability Review 中審查。 |
| OI-11 | RP-37 → TR-028 個別映射及 TR-031 Core SPEC 文字 | CLOSED — 使用者新裁定已落實於 Matrix v1.3、Core SPEC v1.5；不是原始 RP 問答恢復。 |
| OI-12 | Provenance Register 歷史表格效力與跨文件一致性 | CLOSED — Register v1.0 §2 歷史效力註記完成；後續由 Register v1.1 延續。 |
| OI-13 | Source Recovery Closure & Evidence Boundary | CLOSED — SOURCE RECOVERY EXHAUSTED / UNAVAILABLE；不代表原始內容恢復或證據缺口消失。 |
| OI-14 | Consistency Remediation Proposal v0.2 與稽核項目檢視 | REVIEW COMPLETED；部分項目已 containment，部分仍 PARTIAL／UNKNOWN；不代表正式 Traceability Review PASS。 |
| OI-15 | TR-021～TR-031 Provenance v1.0 內部歷史對照與逐項來源衝突 | CLOSED — Correction v1.1 已建立、上傳及讀回驗證。 |
| OI-16 | RP-38 NO-MAPPING、TR-028 需求文字及 Provenance Register §9.2 版本連結 | CLOSED — Provenance Correction v1.2 與 Register v1.1 已建立、上傳及讀回驗證。 |
| OI-17 | Baseline Summary 版本索引、Open Issues 狀態及後續工作順序 | 本版完成修正並讀回驗證後 CLOSED；原 v1.0／v1.1 保留。 |
| OI-18 | GATE-07 正式審查前置盤點 | PRE-FLIGHT CONDITIONAL／NOT READY；未啟動正式 Gate。 |
| OI-19 | Source-Unavailable Handling 原則 | USER CONFIRMED：來源不可恢復不自動阻止整體 Governance Review；UNKNOWN 不得升格為 CONFIRMED。 |
| OI-20 | GATE-07 Review Scope | USER CONFIRMED；依已確認範圍執行正式審查準備。 |
| OI-21 | GATE-07 Review Item Register | 已整合進 OI-27 確認基礎；OI-28 上傳 v0.1；OI-30 另建立 v0.2 DRAFT，尚未核准。 |
| OI-22 | G-01～G-12 逐項審查盤點 | 十二項正式定義仍 UNKNOWN；必要治理內容不得因來源不可恢復而豁免。 |
| OI-23 | Chapter 3～11 已確認治理主張一致性盤點 | 有限治理理解可供正式審查；不等於完整章節核准或 GATE-07 PASS。 |
| OI-24 | GATE-07 整體缺口盤點 | 已識別必要阻塞、有限審查及來源不可恢復處理需求；未啟動 Gate。 |
| OI-25 | GATE-07 審查規則提案 | 已由 OI-27 整合確認；原提案版本不單獨作為核准文件。 |
| OI-26 | 必要項目不可因來源缺失而豁免 | 已納入 OI-27 確認規則基礎；必要項目 BLOCKED／NOT REVIEWED 時整體不得 PASS。 |
| OI-27 | GATE-07 Review Rules v0.1 | USER CONFIRMED 作為後續正式審查治理規則基礎；OI-28 已上傳並讀回驗證；文件狀態仍為 REVIEW DRAFT — NOT APPROVED。 |
| OI-28 | 受控文件修訂清單及草稿製作 | CLOSED — 四份獨立草稿已上傳 Library 並逐份讀回驗證；因同名檔案存在，Library 自動建立 `(1)` 副本，未覆蓋既有版本。 |
| OI-29 | GATE-07 Entry Criteria Preflight | CONDITIONAL／NOT READY — E01、E02、E06 需補強；E03、E04、E05、E07 具備可用基礎；GATE-07 未啟動。 |
| OI-30 | Review Item Register 與 Baseline Summary 原文件一致性校正 | CLOSED（文件校正範圍）— Review Item Register v0.2、Baseline Summary v1.4 及 Correction v1.0～v1.5 均已上傳並讀回驗證；Correction v1.5 修正 §7 過時工作指示。此結案僅涵蓋原文件版本／狀態文字校正，不代表 E01／E02／E05 Preflight 缺口已解決，也不代表 GATE-07 已啟動或通過。 |
| OI-31 | GATE-07 Preflight E01／E02／E05 補強 | OPEN — 依使用者確認的修訂方案建立 Register v0.3 與 Baseline Summary v1.6 草稿；待審閱及另行授權上傳後，重新執行 E01～E07 Preflight。此議題不啟動 GATE-07。 |

**Open Issue 管理原則：** 已結案的文件校正只關閉該項校正工作，不會自動關閉底層原始證據缺口、正式審查或工程待決事項。`SOURCE RECOVERY EXHAUSTED / UNAVAILABLE` 是來源可取得性結論，不是內容正確性或規格核准結論。

## 6. Gate 狀態

| Gate | 項目 | 目前狀態 |
|---|---|---|
| GATE-07 | Governance Review | NOT STARTED |
| GATE-08 | Engineering Review | NOT STARTED |
| GATE-09 | SPEC Approval | NOT APPROVED |
| GATE-10 | Implementation Authorization | NOT AUTHORIZED |

**重要區分：**
- Governance Understanding Review PASS 不等於完整章節核准。
- Governance Understanding Review PASS 不等於正式 GATE-07 PASS。
- GATE-07 PASS 不等於 Engineering Approval。
- Engineering Review 或 GATE-08 PASS 不等於 SPEC Approval。
- GATE-09 核准不會自動構成 GATE-10 實作授權。

## 7. 後續工作順序

1. 本次依 OI-31 已確認的修訂方案，建立 GATE-07 Review Item Register v0.3 DRAFT 與 Baseline Summary v1.6 DRAFT；兩份文件均為獨立草稿，尚待使用者審閱及另行授權上傳。
2. Review Item Register v0.3 將 G-01～G-12 拆為十二個獨立必要追蹤項目，正式定義維持 UNKNOWN；AC-14～AC-17 拆為四個獨立覆蓋缺口追蹤項目，維持 UNMAPPED-AC；E-01～E-09 與 TBD-01～TBD-15 不建立自動映射。
3. Baseline Summary v1.6 將 OI-30 限定為原文件一致性校正並記錄 CLOSED；E01、E02、E05 另由 OI-31 OPEN 管理。這不代表 Preflight 已重新執行。
4. 兩份草稿完成審閱並經另行授權上傳、讀回驗證後，依最新受控文件基準重新執行 GATE-07 E01～E07 Preflight，逐項記錄證據、缺口及結果。
5. GATE-07 僅在另行取得明確啟動確認後開始正式 Governance Review；Preflight READY 不會自動啟動 Gate。
6. 完成 GATE-08 Engineering Review；工程方案須另行提出並審查。
7. 進入 GATE-09 SPEC Approval；未正式核准前，Core SPEC 持續維持 NOT APPROVED。
8. GATE-10 僅能在另行取得明確實作授權後進行。

## 8. 未經另行授權不得執行的事項

本文件建立與目前文件修正工作，不包含下列授權：
- 修改或新增程式碼。
- 執行或修改 Runner、PoC、測試。
- Git commit、push、branch 或其他版本控制操作。
- Migration、資料轉換或資料庫結構變更。
- 部署、發布或變更服務狀態。
- 任何實作工作。

上述事項均須另行取得明確授權。

## 9. 基準結論

目前可確認的是：Core SPEC Correction v1.6、Matrix Correction v1.3、TR Provenance Correction v1.0／v1.2、Provenance Register Correction v1.1、Technical Requirements Register v0.1、GATE-07 Rules v0.1、Review Item Register v0.2 及 Baseline Summary v1.4 Correction v1.5 均已有對應的 Library 文件紀錄；其中 Baseline Summary Correction v1.5 已完成上傳及讀回驗證。OI-30 的原文件版本／狀態文字校正工作已完成，於本版限定為 CLOSED（文件校正範圍）。OI-31 則追蹤 GATE-07 Preflight 的 E01、E02、E05 補強；Review Item Register v0.3 與 Baseline Summary v1.6 目前是本地獨立草稿，尚未上傳 Library。原始來源恢復工作仍為 `SOURCE RECOVERY EXHAUSTED / UNAVAILABLE`；未恢復的原始 RP／G／E 內容維持 UNKNOWN。G-01～G-12 正式定義仍 UNKNOWN，AC-14～AC-17 仍 UNMAPPED-AC。正式 Governance Review 尚未開始，SPEC 尚未核准，實作尚未授權。

因此，本文件僅作為 **P0-1 文件基準與待解議題摘要（Working Draft）**，不得被解讀為 P0-1 Core SPEC 的核准版本、正式 Gate 結果或實作啟動指令。

---

**文件狀態：WORKING DRAFT — NOT APPROVED**  
**版本：v1.4 Correction v1.6 DRAFT**

**修訂紀錄（v1.2｜2026-11-08）：** 依 OI-17 更新五份受控文件版本索引（TR-021～TR-031 Provenance Correction v1.2、Provenance Register Correction v1.1）；補記 OI-13～OI-16 的來源邊界、文件校正與驗證結果；將 Open Issues 擴充至 OI-01～OI-17，區分來源恢復耗盡、底層 UNKNOWN、文件校正結案及正式審查未完成；調整後續工作順序，不再把重複來源搜尋列為前置工作。未更動原始證據、TR 證據分級、Gate 狀態或實作授權；原 v1.0／v1.1 文件保留不覆寫。  


**修訂紀錄（v1.3｜OI-28 草稿）：** 更新 Core SPEC 基準至 Correction v1.6 DRAFT；新增 GATE-07 Governance Review Rules v0.1 與 Review Item Register v0.1 草稿索引；補記 OI-18～OI-28 的治理確認、審查準備及草稿製作狀態；更新後續工作順序，明確要求先由使用者審閱草稿、取得上傳授權後才可上傳及讀回驗證。未修改原始證據、追溯映射、TR／Provenance 文件或任何 Gate 狀態；本文件仍為 WORKING DRAFT — NOT APPROVED。


**修訂紀錄（v1.4｜OI-30 草稿）：** 更新 GATE-07 Review Item Register 基準至 v0.2 DRAFT；記錄 OI-28 四份文件已上傳及讀回驗證；新增 OI-29 Entry Criteria Preflight 結果及 OI-30 修訂工作狀態；更新後續工作順序，將兩份新草稿審閱及另行上傳授權列為下一步。未修改原始證據、追溯映射、TR／Provenance 文件或任何 Gate 狀態；本文件仍為 WORKING DRAFT — NOT APPROVED。


**校正紀錄（v1.4 Correction v1.0｜2026-11-13）：** 依 OI-30 兩份文件實際上傳及讀回結果，修正本文件標題與受控基準索引；將 Review Item Register v0.2、Baseline Summary v1.4 狀態更新為已上傳並讀回驗證；記錄 Baseline Summary v1.4 讀回後發現的內部標題及狀態文字不一致，並將本份獨立校正版列為待審閱／待另行授權上傳。調整 OI-30 狀態、基準結論及後續工作順序。保留已上傳的 Baseline Summary v1.4 原檔，不覆寫；未改變任何原始證據、追溯映射或 Gate 狀態。

**校正紀錄（v1.4 Correction v1.1｜2026-11-13）：** 依 Correction v1.0 上傳後的讀回結果，再次修正 OI-30 與 §9 中將校正版描述為「尚未上傳／待上傳」的狀態文字；明確記錄 Correction v1.0 已上傳並讀回，Correction v1.1 為本次待審閱及另行授權上傳的獨立草稿。同步更新受控文件索引、後續工作順序及基準結論。所有既有版本均保留、不覆寫；未改變原始證據、追溯映射或任何 Gate 狀態。

**校正紀錄（v1.4 Correction v1.2｜2026-11-13）：** 依 Correction v1.1 實際上傳及讀回結果，修正 OI-30 與 §9 中將 Correction v1.1 描述為「尚未上傳／待上傳」的狀態文字；明確記錄 Correction v1.1 已上傳並讀回，Correction v1.2 為本次待審閱及另行授權上傳的獨立草稿。同步更新受控文件索引、後續工作順序及基準結論。所有既有版本均保留、不覆寫；未改變原始證據、追溯映射或任何 Gate 狀態。


**校正紀錄（v1.4 Correction v1.3｜2026-11-13）：** 依 Correction v1.2 實際上傳及讀回結果，修正 OI-30 與 §9 的版本沿革敘述；Correction v1.3 獨立建立並上傳讀回。


**校正紀錄（v1.4 Correction v1.4｜2026-11-13）：** 修正前一版末尾版本欄仍標示 Correction v1.2 的錯誤；將 Correction v1.3 已上傳並讀回的事實反映至受控文件索引、OI-30、§7 與 §9；將本版自身的上傳狀態改由 Library 檔案紀錄判定，避免文件內容在上傳後立即變成過時的自我狀態敘述。所有既有版本均保留、不覆寫；未改變原始證據、追溯映射或任何 Gate 狀態。


**校正紀錄（v1.4 Correction v1.5｜2026-11-13）：** 依 Correction v1.4 上傳及讀回結果，修正 §7 中已過時的「待審閱／待另行授權上傳」工作指示，改列已完成上傳後的文件一致性確認、GATE-07 E01～E07 Preflight 及後續 Gate 順序；更新 OI-30 文件內容校正狀態為 IN PROGRESS，待本草稿經使用者審閱、另行授權上傳及讀回驗證後再結案；此工作不代表正式 GATE-07 審查、SPEC 核准或實作授權。所有既有版本均保留、不覆寫；本版自身上傳／讀回狀態以 Library 檔案紀錄為準。


**修訂紀錄（v1.4 Correction v1.6｜OI-31）：** 依使用者確認的修訂方案，更新 Review Item Register 受控基準狀態及 OI-30 結案範圍；將 OI-30 限定為原文件一致性校正，另新增 OI-31 追蹤 E01／E02／E05 Preflight 補強。更新受控文件索引、§4.7、Open Issues、§7 後續工作順序及 §9 基準結論。此版本為本地獨立 DRAFT，尚未上傳 Library；未改變任何原始證據、追溯映射、Gate 狀態或實作授權。
