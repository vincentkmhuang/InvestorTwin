# P0-1 Retry Policy｜Core SPEC Draft v0.1

- 文件日期：2026-11-08
- 文件性質：受控組裝草稿（Controlled Assembly Draft）
- 版本：v0.1
- 狀態：**ASSEMBLY DRAFT — NOT APPROVED — NOT AN IMPLEMENTATION BASELINE**
- 核准狀態：未經 Governance Review；未經 Engineering Review；未經 SPEC Approval
- 實作授權：NOT AUTHORIZED

> **文件使用警告**  
> 本文件是依既有 11 章 Assembly Framework 建立的獨立草稿。它將可追溯的範圍決策、歷史摘要、部分支持、未知事項及工程待決項目分層呈現。它不是原始 Decision Register，也不是正式核准 SPEC、測試基準或實作指示。任何 `SUMMARY-TRACEABLE`、`PARTIAL`、`UNKNOWN` 或 `ENGINEERING-TBD` 內容均不得被解讀為已核准的規範性 MUST／MUST NOT。

## 文件依據與使用限制

本草稿主要依據：

1. `P0-1_Retry_Policy_Core_SPEC_Assembly_Framework_v0.1.md`
2. `P0-1_Retry_Policy_Core_SPEC_Assembly_Readiness_Review_v0.1.md`
3. `P0-1_Retry_Policy_Historical_Decision_Recovery_and_Handoff_v0.1.md`
4. `P0-1_Retry_Policy_Technical_Requirements_and_Engineering_TBD_Register_v0.1.md`
5. `P0-1_Retry_Policy_Source_to_Requirement_Traceability_Matrix_v0.7.md`
6. `P0-1_Retry_Policy_Source_Evidence_Register_and_Recovery_Log_v0.3.md`
7. `P0-1_Retry_Policy_Cross-Document_Consistency_Audit_v0.1.md`

使用規則：
- Assembly Framework v0.1 的 11 章結構為本文件唯一章節架構；本草稿不重新設計 Framework。
- Traceability Matrix v0.7 僅作暫時追溯索引；其第 14 節為該矩陣內相關衝突列的權威修正表，但不取代原始決策證據。
- 原始使用者問題、選項、回答及明確確認優先於摘要。未取得原始來源者不得補造。
- K／D 後續決策及 K-12A～K-12G replacement contract 僅能依其來源定位作 CROSS-CHECK，不得回填成 P0-1 原始 RP 決策。
- 不修改既有 Framework、Register、Matrix、Repository 或程式碼；不執行 Runner、PoC、測試、Git 操作、資料遷移或部署。

## 證據標記與規範用語

| 標記 | 意義 | 本草稿處理方式 |
|---|---|---|
| CONFIRMED | 有可回查的使用者明確確認 | 可列為規範性條文候選，仍須保留來源並經 Governance Review |
| CONFIRMED-SCOPE | 僅分類／範圍已確認 | 只表達已確認的分類，不延伸細節 |
| SUMMARY-TRACEABLE | 只有歷史摘要可追溯 | 僅列於摘要／待核對區，不作正式 MUST |
| PARTIAL | 僅部分內容可追溯 | 分開呈現已支持部分及未知部分 |
| UNKNOWN | 原始內容或必要證據不足 | 保留空位，不推測、不補寫 |
| ENGINEERING-TBD | 技術方案尚待工程提出及審查 | 只列結果／限制與待提案事項，不指定方案 |
| OUT-OF-SCOPE | 已確認不屬 Core 主體 | 置於 Adjacent Governance 參照，不複製為 Core 規則 |
| UNVERIFIED / NO-MAPPING | 追溯矩陣無法證明映射 | 不建立確定性關係 |
| CROSS-CHECK | 後續決策僅供一致性檢查 | 不視為原始 P0-1 決策證據 |

`MUST`、`MUST NOT`、`SHOULD`、`TBD`、`UNKNOWN` 的定義沿用 Technical Requirements Register §2.1。除非內容有足夠原始決策支持並經審查，否則本草稿不將摘要敘述轉寫為規範性 MUST／MUST NOT。

---

# Chapter 1｜Purpose & Scope

## 1.1 文件目的

本文件的目的，是建立 P0-1 Retry Policy Core SPEC 的受控草稿，使目前可追溯的治理範圍、歷史摘要、技術需求入口及未知缺口集中呈現，供後續逐章 Governance Review 使用。

本草稿的組裝目的包括：
- 將已確認屬於 P0-1 Core SPEC 的 G-01～G-12 保留於 Core 主體，等待其原始正式定義恢復。
- 將 E-01～E-09 保留為 Engineering TBD 範圍；Core SPEC 僅描述必須達成的結果與限制，不預先指定完整工程實作方案。
- 將 RP-41～RP-53 保留於 P0-1 Adjacent Governance，不納入 Core SPEC 主體。
- 對每項內容保留來源、證據狀態、需求／驗收關聯及尚未解決的追溯缺口。
- 防止歷史摘要、工程推論、後續 K／D 決策或程式現況被誤認為原始使用者決策。

**證據狀態：CONFIRMED-SCOPE**（僅限上述分類與文件組裝目的）。

## 1.2 範圍分類

| 分類 | 定位 | 可確認的範圍 | 限制 |
|---|---|---|---|
| G-01～G-12 | P0-1 Core SPEC | 必須明確定義的治理規則 | 12 條原始正式名稱、定義全文、適用範圍、例外及精確關聯尚未完整恢復；不得以索引名稱代替正式定義 |
| E-01～E-09 | Engineering TBD | Core SPEC 定義必須達成的結果與限制；完整工程方案另行提出及審查 | 九項原始題目及完整個別邊界尚未恢復；不得自行與 TBD-01～TBD-15 配對 |
| RP-41～RP-53 | P0-1 Adjacent Governance | 保留為相鄰治理議題 | 不納入 Core SPEC 主體；原始逐項問答尚未完整恢復 |

**證據狀態：CONFIRMED-SCOPE。** 此分類確認不代表 G、E 或 RP 的原始逐項內容已恢復。

## 1.3 Core SPEC 涵蓋內容

本草稿沿用既有 11 章架構：
1. Purpose & Scope
2. Governance Principles
3. Central Policy Registry
4. Preflight Governance
5. Run Validity Governance
6. Retry Execution Governance
7. Audit & Traceability
8. Error Handling & Failure Scenarios
9. Acceptance Criteria
10. Engineering TBD
11. Decision Traceability

各章目前可組裝程度及限制，依 Readiness Review v0.1 的 Chapter Status 判定；章節有內容不代表該內容已核准。

## 1.4 適用系統元件與責任邊界

**UNKNOWN — 原始決策不足。** 現有材料不足以確認所有適用系統元件、程序邊界、服務責任、部署架構及元件間正式責任分配。本草稿不自行指定 Registry、Runner、Parent、Ledger 或其他元件的完整架構責任；只在歷史摘要明確提及時保留其名稱及摘要語意，並標記來源狀態。

## 1.5 相依性與來源邊界

- P0-1 原始 RP 決策與後續 K／D 決策分開追溯。
- K-12A～K-12G 是後續重建的 replacement contract，不是 2026-10-28 原始 Sprint Retry contract。
- TR、TBD、AC 是 Technical Requirements Register 的需求／待決／驗收編號系統，不反向證明原始 RP 已作出相同決策。
- RP-41～RP-53 僅作 Adjacent Governance 參照，不複製進 Core 規則。

**證據狀態：SUMMARY-TRACEABLE／CROSS-CHECK；精確逐項關聯仍待來源核對。**

## 1.6 非目標與未授權事項

本草稿不負責：
- 代替原始 G／RP／E Decision Register。
- 推定或補完缺失的原始問題、選項、回答、確認、例外或優先順序。
- 核准工程架構、技術方案、資料 Schema、Enum、TTL、TOCTOU 防護或 Lifecycle。
- 將初步 AC 清單視為完整測試案例或核准驗收標準。
- 授權程式修改、Runner 執行、PoC、測試、Git 操作、資料遷移或部署。

**證據狀態：CONFIRMED-SCOPE／NOT-AUTHORIZED（依現有文件邊界）。**

## 1.7 本章未決事項

- SR-01：恢復 G-01～G-12 原始正式定義。
- SR-02～SR-06：恢復及核對 RP 原始逐項決策與來源。
- SR-07：恢復 E-01～E-09 原始題目與個別邊界。
- 適用系統元件及責任邊界：UNKNOWN。

---

# Chapter 2｜Governance Principles

## 2.1 本章定位

本章應收錄 G-01～G-12 十二條正式治理規則。本章是 P0-1 Core SPEC 的治理主體；目前原始正式定義未完整恢復，因此先保留逐條正式欄位，不以歷史索引名稱或候選主題取代。

**證據狀態：CONFIRMED-SCOPE（G-01～G-12 屬 Core 範圍）；各條內容 UNKNOWN／SUMMARY-TRACEABLE。**

## 2.2 G-01～G-12 正式條文占位

以下欄位須在原始來源恢復後逐條填入。現階段不得補入規範性定義。

| G ID | 原始正式名稱 | 原始定義全文 | 適用範圍 | MUST／MUST NOT | 例外／優先順序 | RP 關聯 | 原始來源／確認日期 | 狀態 |
|---|---|---|---|---|---|---|---|---|
| G-01 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待核對 | 待定位 | UNKNOWN |
| G-02 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待核對 | 待定位 | UNKNOWN |
| G-03 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待核對 | 待定位 | UNKNOWN |
| G-04 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待核對 | 待定位 | UNKNOWN |
| G-05 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待核對 | 待定位 | UNKNOWN |
| G-06 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待核對 | 待定位 | UNKNOWN |
| G-07 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待核對 | 待定位 | UNKNOWN |
| G-08 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待核對 | 待定位 | UNKNOWN |
| G-09 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待核對 | 待定位 | UNKNOWN |
| G-10 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待核對 | 待定位 | UNKNOWN |
| G-11 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待核對 | 待定位 | UNKNOWN |
| G-12 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待核對 | 待定位 | UNKNOWN |

## 2.3 歷史索引（僅供搜尋，不構成正式定義）

Source Evidence Register v0.3 保留下列歷史索引名稱／主題。它們只用於定位可能的歷史材料，不得直接複製成 G 的正式名稱或定義：

| G ID | 歷史索引名稱／主題 | 證據狀態 | 使用限制 |
|---|---|---|---|
| G-01 | Retry Policy / Ledger Recovery Scope | SUMMARY-TRACEABLE | 非正式定義 |
| G-02 | Allowlist | SUMMARY-TRACEABLE | 非正式定義 |
| G-03 | Retry Budget | SUMMARY-TRACEABLE | 非正式定義 |
| G-04 | Verdict / Persistence | SUMMARY-TRACEABLE | 非正式定義 |
| G-05 | Final Judgement | SUMMARY-TRACEABLE | 非正式定義 |
| G-06 | Policy Bundle | SUMMARY-TRACEABLE | 非正式定義 |
| G-07 | Preflight Gate | SUMMARY-TRACEABLE | 非正式定義 |
| G-08 | Record / Ledger Isolation | SUMMARY-TRACEABLE | 非正式定義 |
| G-09～G-12 | 依 Source Evidence Register 原始索引待核對 | UNKNOWN／待核對 | 本草稿不猜測、不補列候選名稱 |

## 2.4 本章完成條件

本章只有在每條 G 均可回查原始問題／定義、適用範圍、使用者確認、例外（如有）、原始來源位置及修訂歷史，並完成逐條 Governance Review 後，才可考慮將對應內容由 UNKNOWN／SUMMARY-TRACEABLE 提升為正式規範性條文候選。

---

# Chapter 3｜Central Policy Registry

## 3.1 章節目的與範圍

本章整理中央 Policy Registry、Allowlist、Policy Version、Policy Bundle、錯誤命名空間、Retry Budget 及 Run policy pinning 的已知摘要線索。由於多數內容目前僅能由歷史摘要追溯，本章現階段屬 **DRAFT WITH EVIDENCE LABELS**，不是已核准的 Registry 規格。

## 3.2 可追溯的歷史摘要方向

以下僅為 Matrix v0.7 可支持的最窄主張或 Framework 所列摘要方向：

| 主題 | 目前可保留的摘要 | 證據／關係 | 不得推論 |
|---|---|---|---|
| 中央 Allowlist | Retry 授權由中央 Allowlist 治理；未列入或未知錯誤不得因 Runner 自行擴張而取得 Retry 權限 | RP-01／RP-02 SUMMARY-TRACEABLE；與 TR-001／TR-002／TR-005 的追溯關係依 Matrix v0.7 各列限制 | 不得推定完整 Registry API、儲存方式、管理介面或 Runner 實作 |
| Retry Budget | 可 Retry 錯誤需有明確最大次數及間隔；缺少必要設定時的具體規範仍須依原始 RP 及 TR 逐項核對 | RP-03 SUMMARY-TRACEABLE；TR-003／TR-006 的支持範圍以 Matrix v0.7 為準 | 不得把個別摘要特例擴張成一般預設值；不得自行補其他錯誤預算 |
| Policy Version | Run 使用的 Policy Version 有固定／版本一致性方向 | RP-04 SUMMARY-TRACEABLE | 不代表版本儲存、發布、保留或回復技術已定案 |
| Immutable Version | Policy Version 不可靜默覆寫；歷史版本及修改產生新版本的方向可追溯 | RP-05 SUMMARY-TRACEABLE | 不代表版本保留期限、資料格式、部署或回復機制已核准 |
| Policy Hash | Run 記錄 Policy Version ID 與內容 SHA-256 的方向可追溯 | RP-06 SUMMARY-TRACEABLE | Hash canonicalization、欄位 Schema 及儲存實作仍待確認／工程設計 |
| Policy Bundle | 共用中央 Registry、Bundle 一致性及 Run pinning 有摘要線索 | SUMMARY-TRACEABLE | G／RP 精確映射及完整 Bundle 發布契約未核實 |
| Check Retry 與 Ledger Recovery | 兩類 Recovery 的分類／Budget 分離有歷史摘要方向 | SUMMARY-TRACEABLE／PARTIAL | 不得將其具體錯誤分類、Budget、流程細節補成正式條文 |
| Runner 權限邊界 | Runner 不得自行擴張 Retry 權限 | SUMMARY-TRACEABLE | 不代表已決定所有程式介面、錯誤分類或版本相容性 |

## 3.3 暫存章節結構（非核准規格）

為承接 Framework，本章保留以下審查入口：
1. Registry 治理責任與責任主體 — UNKNOWN。
2. Check Retry Policy 與 Ledger Write Recovery Policy 的關係 — SUMMARY-TRACEABLE／細節 UNKNOWN。
3. Allowlist 管理及變更 — SUMMARY-TRACEABLE／流程細節 UNKNOWN。
4. 錯誤命名空間 — PARTIAL／完整分類 UNKNOWN。
5. Retry Budget — SUMMARY-TRACEABLE／個別錯誤設定待核對。
6. Policy Version ID — SUMMARY-TRACEABLE／Schema UNKNOWN。
7. Policy content hash — SUMMARY-TRACEABLE／canonicalization ENGINEERING-TBD。
8. Immutable version — SUMMARY-TRACEABLE／保留與回復細節 UNKNOWN。
9. Policy Bundle 發布及一致性 — SUMMARY-TRACEABLE／技術契約 UNKNOWN。
10. Run policy pinning — SUMMARY-TRACEABLE／實作方式 UNKNOWN。
11. Runner 權限邊界 — SUMMARY-TRACEABLE／介面及相容性 UNKNOWN。

## 3.4 本章限制與待核對事項

- G／RP 精確映射未經原始來源證明，不建立推定關係。
- 不將 K-12 replacement contract 回填為原始 P0-1 Retry 規則。
- 不自行決定 Registry 實作、版本發布、Bundle schema、hash canonicalization、資料保留或部署方式。
- TR-006 的 `CONFIRMED-SUMMARY` 與 Register §2.2 標籤清單不一致；Matrix v0.7 保留原標籤，待來源治理確認，不在本草稿正規化。

---

# Chapter 4｜Preflight Governance

## 4.1 章節目的與範圍

本章整理 Preflight Gate、Policy Bundle 載入／驗證、正式 Run 啟動前檢查、Preflight Failure Record 及相關未知事項。現階段為 **DRAFT WITH OPEN GAPS**。

## 4.2 可追溯的歷史摘要方向

| 主題 | 可保留的摘要方向 | 證據狀態 | 未知／不可推論 |
|---|---|---|---|
| Preflight Gate | 正式 Run 啟動前存在 Preflight 檢查 Gate 的方向 | SUMMARY-TRACEABLE | 完整觸發時點、執行責任及成功條件未知 |
| Preflight failure | Preflight 失敗不得啟動正式 Run | SUMMARY-TRACEABLE | 所有失敗分類、例外及退出行為需原始來源支持 |
| No fallback | 不得在失敗時 fallback 到舊版或預設 Policy 的方向 | SUMMARY-TRACEABLE | 不得擴大到來源未支持的其他 fallback 類型 |
| Failure Record | Preflight Failure Record 與正式 Run 分開的方向 | SUMMARY-TRACEABLE | Schema、必填欄位、ID 產生、儲存及保留方式未知 |
| Failure Record write failure | Failure Record 寫入失敗仍不得啟動正式 Run，並回報錯誤及 nonzero exit 的摘要方向 | SUMMARY-TRACEABLE | 具體錯誤碼、重試／補寫機制及 Parent 影響未確認 |
| Hash／timestamp | `recordSha256` 與 timestamp 有摘要方向 | SUMMARY-TRACEABLE | canonicalization、時間來源、時區、精度及驗證方法未知 |

## 4.3 Preflight 審查入口

1. Preflight 啟動時點與觸發條件 — UNKNOWN。
2. Policy Bundle 載入及驗證 — SUMMARY-TRACEABLE／細節 UNKNOWN。
3. Preflight 成功條件 — PARTIAL／尚有成功紀錄需求缺口。
4. Preflight 失敗條件 — PARTIAL。
5. 正式 Run 啟動 Gate — SUMMARY-TRACEABLE。
6. Preflight Failure Record — SUMMARY-TRACEABLE／Schema UNKNOWN。
7. Record ID、timestamp、Hash — PARTIAL／欄位及演算法細節 UNKNOWN。
8. Failure Record 寫入失敗 — SUMMARY-TRACEABLE／操作細節 UNKNOWN。
9. TTL — UNKNOWN／Engineering TBD。
10. TOCTOU — UNKNOWN／Engineering TBD。
11. Preflight 與 Run 關聯 — PARTIAL／關聯模型 UNKNOWN。

## 4.4 明確保留的缺口

- **GAP-01／TBD-05／AC-14：** Preflight TTL 數值、起算點及到期行為沒有明確 TR 覆蓋；UNKNOWN。不得自行指定 TTL。
- **GAP-02／TBD-06／AC-15：** TOCTOU 是歷史主題線索，但 TR-015 是 no-fallback，不能映射為 TOCTOU 要求；UNKNOWN。不得自行指定防護方案。
- **GAP-06／TBD-07：** Preflight success record 是否必要及其欄位尚無明確 TR；UNKNOWN。
- Hash canonicalization、Record schema、儲存、備份及保留方式仍待工程提案或原始決策恢復。

## 4.5 本章限制

本章不得因為存在 Failure Record 的摘要方向，就推定成功紀錄也必須存在；不得以 TBD 主題代替已核准 TR；不得填入 TTL 數值、TOCTOU 解法、錯誤碼、退出碼或資料 Schema。

---

# Chapter 5｜Run Validity Governance

## 5.1 章節目的與範圍

本章整理 Run Validity、Execution Status、Validation、Validity Incident 及相關紀錄的可追溯方向。現階段屬 **PARTIAL DRAFT**，完整狀態模型尚未恢復。

## 5.2 可追溯方向

| 主題 | 可保留的最窄摘要 | 證據狀態／來源限制 |
|---|---|---|
| 狀態分離 | Run Validity 與 Execution Status 分開表達 | RP-37 摘要線索；TR-027 支持分離方向，不代表完整狀態機 |
| 原始有效性欄位 | 保留 `runValidity` 的方向 | SUMMARY-TRACEABLE／PARTIAL；Enum、初始值及轉換未知 |
| Incident 狀態 | 另設 `validityIncidentStatus`，與原始 `runValidity` 分離的方向 | RP-39／TR-029 局部支持；不代表完整 Schema／Enum／Lifecycle |
| Incident closure | Incident closure 不得自動將原始 INVALID 改成 VALID | RP-40／TR-030 的可追溯方向；重新驗證及新 Run 關係仍 UNKNOWN |
| Execution 完成 | Run Execution 完成不得推定 Run Validity 有效 | TR-031 的正式需求主題；其原始決策追溯仍須依 Matrix 限制 |

## 5.3 狀態與驗證審查入口

1. Execution Status 與 Run Validity 分離 — SUMMARY-TRACEABLE／TR-027。
2. `runValidity` — PARTIAL；完整 Enum／初始值／轉換 UNKNOWN。
3. `validityIncidentStatus` — PARTIAL；完整 Schema／Enum UNKNOWN。
4. Validation Record — UNKNOWN；需求及缺失行為未有明確 TR。
5. `PENDING_VALIDATION` — UNKNOWN；狀態所屬實體及轉換條件未定。
6. Validation failure — UNKNOWN；RP-38 不得映射 TR-028、TR-029 或 TR-031。
7. Incident lifecycle — UNKNOWN。
8. INVALID 後重新驗證 — UNKNOWN。
9. 新舊 Run 關聯 — UNKNOWN。
10. Audit requirements — PARTIAL；必要欄位及證據要求待核對。

## 5.4 明確保留的缺口

- **GAP-03／TBD-09／AC-16：** `PENDING_VALIDATION` 的狀態所屬實體及轉換需求未被 TR-027 覆蓋；UNKNOWN。
- **GAP-04／TBD-10／AC-17：** Validation Record 需求及缺失行為沒有明確 TR；UNKNOWN。
- RP-33～RP-34 的 Run Metadata Validation 主題不得映射至 TR-027。
- RP-38 的 Validation Failure 主題沒有明確 TR 支持；不得硬配 TR-028／029／031。
- RP-39 僅有 `validityIncidentStatus` 與 `runValidity` 分離的局部支持。
- RP-40 僅支持 Incident closure 不自動恢復 INVALID；不得推論完整 revalidation 流程。

## 5.5 本章限制

不得補寫完整 Enum、狀態機、初始值、狀態轉換、Validation Record schema、Incident 建立／關閉條件、重新驗證流程或新舊 Run 關聯。所有上述內容維持 UNKNOWN，直到原始決策或核准需求可回查。

---

# Chapter 6｜Retry Execution Governance

## 6.1 章節目的與範圍

本章整理 Retry Execution 的治理摘要，包括錯誤分類、Retry Eligibility、Allowlist、Budget、Attempt History、Verdict、Persistence 與 Ledger Recovery 的邊界。現階段為 **DRAFT WITH SUMMARY LABELS**。

## 6.2 可追溯的歷史摘要方向

| 主題 | 可保留的摘要方向 | 證據狀態 | 限制 |
|---|---|---|---|
| Execution Error 與 Check Verdict | Execution Error 與 Check Verdict 是不同概念／處理層次 | SUMMARY-TRACEABLE | 不得將 Verdict 當成可重試錯誤；完整分類仍待原始來源 |
| Retry Eligibility | Retry 權限與中央 Allowlist 及錯誤分類相關 | SUMMARY-TRACEABLE | 未知錯誤不得由工程推論取得 Retry 權限；細節依 RP 原文恢復 |
| Retry Budget | 可 Retry 錯誤需有明確次數及間隔的摘要方向 | RP-03 SUMMARY-TRACEABLE | 不得擴張個別特例為通用預設 |
| Attempt History | Retry attempt／歷史紀錄有摘要方向 | PARTIAL／需核對 | 欄位、保存、順序與一致性未知 |
| Final Judgement | Item Final Judgement 有歷史索引線索 | SUMMARY-TRACEABLE | 正式定義、計算規則及與 Verdict 的關係 UNKNOWN |
| Check Verdict boundary | 已完成 Check 的明確 FAIL 不得被 Retry PASS 覆蓋的摘要方向 | SUMMARY-TRACEABLE | 原始 RP 與例外尚待恢復 |
| Verdict／Persistence | Verdict Generated 與 Check Event Persisted 分離的摘要方向 | SUMMARY-TRACEABLE／PARTIAL | 具體交易及寫入語意未知 |
| Ledger Write Recovery | Ledger write failure 後的 Recovery 不得重跑 Check 的摘要方向 | RP-15 對 TR-025 僅 PARTIAL-SUPPORT | 不得推論完整 Recovery 流程、錯誤分類、Budget 或 Integrity anomaly |
| 分類與預算隔離 | Check Retry 與 Ledger Recovery 使用獨立分類及預算的摘要方向 | SUMMARY-TRACEABLE | 具體分類及預算值未知 |
| Runner enforcement | Runner 不得擴張 Retry 權限 | SUMMARY-TRACEABLE | 不代表介面、錯誤類型或執行架構已定案 |

## 6.3 Retry Execution 審查入口

1. Execution Error 與 Check Verdict — SUMMARY-TRACEABLE。
2. Retry Eligibility — SUMMARY-TRACEABLE／精確條件 UNKNOWN。
3. Allowlist 判斷 — SUMMARY-TRACEABLE。
4. Unknown Error — 摘要方向為不得自行取得 Retry 權限；細節待原始決策核對。
5. Per-error Retry Budget — SUMMARY-TRACEABLE／逐錯誤參數待核對。
6. Retry Attempt History — PARTIAL。
7. Item Final Judgement — SUMMARY-TRACEABLE／定義 UNKNOWN。
8. Check Verdict boundary — SUMMARY-TRACEABLE。
9. Ledger Write Recovery — PARTIAL。
10. Retry exhausted — UNKNOWN／具體結果及退出行為待核對。
11. Runner enforcement — SUMMARY-TRACEABLE／實作細節 UNKNOWN。

## 6.4 K-12 replacement contract 的來源隔離

K-12A～K-12G 是後續重建的 replacement contract，可作 CROSS-CHECK 或獨立替代合約參照；它不是 2026-10-28 原始 Sprint Retry contract 的恢復版本，也不是原始 P0-1 RP 的替代證據。不得將 K-12 的內容回填為 P0-1 原始治理決策。

## 6.5 本章限制

- RP-01～RP-21 多數只有 SUMMARY-TRACEABLE；不得假裝已取得原始逐項問答。
- RP-22～RP-30 不得按編號順序推定主題。
- 不得自行補出錯誤分類、Retry 次數、間隔、狀態轉換、Verdict 規則或 Ledger Recovery 方案。
- 不得把 Check Retry 與 Ledger Recovery 合併為同一類 Retry。

---

# Chapter 7｜Audit & Traceability

## 7.1 章節目的與範圍

本章整理 Policy Version、Hash、Registry／Bundle provenance、Preflight Failure Record、Run metadata、Validation Record、Error／Attempt History、Verdict provenance、Incident provenance 及時間資訊的追溯入口。現階段為 **PARTIAL DRAFT**。

## 7.2 可追溯方向

| 主題 | 可保留內容 | 證據狀態 | 未知事項 |
|---|---|---|---|
| Policy Version ID | Run 記錄 Policy Version ID 的方向 | SUMMARY-TRACEABLE（RP-06／TR-010） | 欄位 schema、來源定位及保留期限 |
| Policy SHA-256 | Run 記錄 Policy content SHA-256 的方向 | SUMMARY-TRACEABLE（RP-06／TR-010） | canonicalization、序列化及驗證流程 |
| Policy／Bundle provenance | Run 與固定 Policy Version／Bundle 關聯的摘要方向 | SUMMARY-TRACEABLE | Bundle schema、發布及 pinning 細節 |
| Preflight Failure Record | Preflight failure 的獨立紀錄方向 | SUMMARY-TRACEABLE | Schema、ID、時間、Hash、儲存及保留 |
| Run Metadata | Run metadata validation 有歷史主題線索 | PARTIAL／UNKNOWN | RP-33～34 無明確 TR 映射，不得以 TR-027 代替 |
| Validation Record | 有歷史主題線索 | UNKNOWN | 缺少明確 TR 及缺失行為 |
| Error／Attempt History | 有歷史摘要方向 | PARTIAL | 欄位、順序、完整性及持久化細節 |
| Verdict provenance | Verdict 與 persistence 分界有摘要方向 | PARTIAL | 具體 schema、原子性及事件關聯 |
| Incident provenance | `validityIncidentStatus` 與原始 validity 分離的局部方向 | PARTIAL | Incident schema、lifecycle、audit 欄位 |
| Time／timezone | timestamp 有摘要線索 | PARTIAL | 時區、精度、時鐘來源及排序規則 UNKNOWN |

## 7.3 追溯資料欄位審查入口

本章暫列下列待核對欄位類別，不代表已核准 schema：
- Policy Version ID 與 Policy SHA-256。
- Registry／Bundle provenance。
- Preflight Failure Record。
- Run metadata。
- Validation Record。
- Error／Retry Attempt History。
- Verdict provenance。
- Incident provenance。
- Timestamp 與 timezone。

## 7.4 工程待決及限制

Hash canonicalization、Record schema、儲存位置、原子性、Retention、備份、Integrity verification、時間來源及跨紀錄關聯均不得在本草稿自行定案。相關方案須依 Engineering TBD 流程提出並審查。

---

# Chapter 8｜Error Handling & Failure Scenarios

## 8.1 章節目的與範圍

本章建立失敗情境的審查索引，集中呈現已知摘要方向與未知行為。現階段為 **PARTIAL DRAFT**；未有原始依據的結果不填入。

## 8.2 情境清單與證據狀態

| 情境 | 已知摘要／目前狀態 | Retry／Run 行為 | 紀錄／退出行為 | 證據限制 |
|---|---|---|---|---|
| Policy missing | 有待核對的 Preflight／Policy 載入失敗情境 | UNKNOWN；不得自行補寫 | UNKNOWN | 原始錯誤分類與結果待恢復 |
| Policy malformed | 有待核對的 Preflight 情境 | UNKNOWN | UNKNOWN | 不得推定具體錯誤碼或 fallback |
| Policy SHA mismatch | 有 Hash／Preflight 相關 AC 線索 | AC-02 僅部分關聯；正式預期結果須依來源確認 | UNKNOWN | TR-010 metadata 不等於 Hash 驗證／拒絕行為 |
| Unknown error | 摘要方向為未知錯誤不得自行取得 Retry 權限 | 不得由工程推論擴張 Retry 權限 | 其他行為 UNKNOWN | SUMMARY-TRACEABLE |
| Allowlist miss | 中央 Allowlist 治理方向可追溯 | 未列入項目不得自行取得 Retry 權限 | 其他行為 UNKNOWN | SUMMARY-TRACEABLE |
| Retry Budget missing | Budget 必要設定有摘要方向 | 缺少設定時具體結果需依原始決策核對 | UNKNOWN | 不補預設值 |
| Retry exhausted | 列為 Framework 情境 | UNKNOWN | UNKNOWN | 不補退出碼、Parent 影響或紀錄格式 |
| Check Verdict FAIL | 已完成 Check 的明確 FAIL 不得被 Retry PASS 覆蓋之摘要方向 | 不得以後續 Retry PASS 覆寫既有 FAIL 的摘要方向 | 細節待原始來源核對 | SUMMARY-TRACEABLE |
| Verdict generated, Ledger write failed | Verdict／Persistence 分離方向可追溯 | RP-15 僅部分支持不得重跑 Check | Recovery 細節 UNKNOWN | 不推論完整 Ledger Recovery |
| Ledger Recovery exhausted | 列為 Framework 情境 | UNKNOWN | UNKNOWN | 不補 Recovery 次數或退出行為 |
| Preflight Failure Record write failed | 摘要方向：仍不得啟動正式 Run；回報錯誤及 nonzero exit | 不得啟動正式 Run | 具體錯誤／退出碼 UNKNOWN | SUMMARY-TRACEABLE |
| TOCTOU detected | 歷史主題線索；GAP-02 | UNKNOWN | UNKNOWN | TR-015 no-fallback 不支持 TOCTOU |
| Validation incomplete | Validation／PENDING_VALIDATION 有歷史線索 | UNKNOWN | UNKNOWN | GAP-03／04；不得補狀態機 |
| Run Validity anomaly | Run Validity 分離方向部分可追溯 | UNKNOWN | UNKNOWN | Enum、Incident lifecycle UNKNOWN |
| Incident closed, original Run remains INVALID | Incident closure 不自動恢復 INVALID 的摘要方向 | 不得推定自動變 VALID | 其他行為 UNKNOWN | RP-40／TR-030 局部支持 |

## 8.3 每個情境的正式化要求

未來每個情境至少需要有來源支持的：
- 觸發條件。
- 已確認的判斷規則。
- 是否允許 Retry。
- 是否允許啟動／繼續 Run。
- 是否產生紀錄及其內容。
- 退出碼及對 Parent 的影響（僅在原始決策有定義時）。
- 對應 G／RP、TR、AC 及來源位置。

目前缺少依據的欄位維持 UNKNOWN，不得以一般工程慣例填補。

---

# Chapter 9｜Acceptance Criteria

## 9.1 章節目的與狀態

本章整理 Technical Requirements Register 中 AC-01～AC-17 的驗收議題入口及已知覆蓋限制。現階段為 **DRAFT INDEX ONLY**，不是核准測試規格或完整測試案例。

## 9.2 驗收標準正式化原則

正式 AC 必須在來源及治理決策足夠後，具備：
- 對應已核准的 G／RP 或其他明確核准需求。
- 明確 Given／When／Then 或等價可測條件。
- 可觀察的預期結果及證據。
- 測試層級與環境。
- Not Run、Pass、Fail、Blocked 等執行狀態區分。
- 與 TR、TBD、來源及 SPEC 版本的追溯關係。

UNKNOWN 項目不得填入假定預期結果。

## 9.3 AC-01～AC-17 索引

AC-01～AC-17 的正式標題、原始情境、逐項 TR 關係及驗收預期，應以 Technical Requirements Register v0.1 及 Traceability Matrix v0.7 的對應列為核對來源。本草稿不重建未在可用來源中完整呈現的情境文字，也不將 AC 編號推定為已核准測試。

| AC 範圍／識別 | 目前可確認的狀態 | 處理方式 |
|---|---|---|
| AC-01～AC-13 | Register 已建立初步驗收議題；個別正式預期仍須逐列核對 | 保留 Register 原文及 Matrix 追溯狀態，不在本草稿擴寫 |
| AC-14 | TTL 到期 | UNMAPPED-AC／GAP-01；TBD-05 有主題但沒有明確 TR，預期結果 UNKNOWN |
| AC-15 | TOCTOU 條件發生 | UNMAPPED-AC／GAP-02；TR-015 是 no-fallback，不得映射 TOCTOU |
| AC-16 | `PENDING_VALIDATION` 轉換 | UNMAPPED-AC／GAP-03；TR-027 未定義此狀態或轉換 |
| AC-17 | Validation Record 缺失 | UNMAPPED-AC／GAP-04；現有 TR 未明確涵蓋 Record 缺失情境 |

## 9.4 驗收覆蓋缺口

GAP-01～GAP-06 是 Register 的需求覆蓋缺口，不代表已核准新增需求。不得自行新增 TR、補出使用者決策或替 UNKNOWN 寫入預期結果。

---

# Chapter 10｜Engineering TBD

## 10.1 章節目的與邊界

E-01～E-09 的分類定位已確認為 Engineering TBD。Core SPEC 應定義必須達成的結果與限制；工程團隊另行提出方案、風險、驗證方法，經 Engineering Review 後才可核准。九項原始題目及個別邊界目前尚未完整恢復。

**證據狀態：CONFIRMED-SCOPE；個別內容 UNKNOWN。**

## 10.2 E-01～E-09 占位

| E ID | 原始題目 | Core 必須達成的結果／限制 | 工程方案 | 風險 | 驗證方式 | 核准狀態 |
|---|---|---|---|---|---|---|
| E-01 | 待恢復 | 待原始來源確認 | TBD | TBD | TBD | Open |
| E-02 | 待恢復 | 待原始來源確認 | TBD | TBD | TBD | Open |
| E-03 | 待恢復 | 待原始來源確認 | TBD | TBD | TBD | Open |
| E-04 | 待恢復 | 待原始來源確認 | TBD | TBD | TBD | Open |
| E-05 | 待恢復 | 待原始來源確認 | TBD | TBD | TBD | Open |
| E-06 | 待恢復 | 待原始來源確認 | TBD | TBD | TBD | Open |
| E-07 | 待恢復 | 待原始來源確認 | TBD | TBD | TBD | Open |
| E-08 | 待恢復 | 待原始來源確認 | TBD | TBD | TBD | Open |
| E-09 | 待恢復 | 待原始來源確認 | TBD | TBD | TBD | Open |

## 10.3 TBD-01～TBD-15 獨立登錄

TBD-01～TBD-15 是 Technical Requirements Register 的另一套工程待決編號。它們不得直接等同、合併或按編號／主題相似度配對至 E-01～E-09。兩套編號之間若要建立關係，必須有原始來源或經核准的明確映射。

| TBD ID | 處理原則 |
|---|---|
| TBD-01～TBD-15 | 依 Technical Requirements Register v0.1 原始項目分開管理；本草稿不重建或重編其題目，不與 E 編號建立未經證明的映射 |

## 10.4 Engineering Review 要求

每項工程提案應依既有 Engineering Design Proposal Template 及 Engineering Review and Approval Checklist 管理；本草稿不自行選定實作方案。工程提案至少需回應其對應治理限制、替代方案、風險、失敗情境、驗證方式及回復／相容性影響，實際必填欄位以既有模板為準。

---

# Chapter 11｜Decision Traceability

## 11.1 章節目的

本章確保 Core SPEC 每項內容可追溯至其來源、證據狀態、需求、待決事項、驗收項目及審查版本。Traceability Matrix v0.7 是暫時追溯索引，不是原始 Decision Register，也不代表原始證據缺口已消失。

## 11.2 每條規格的追溯欄位

正式條文候選至少應保留：
- Core Clause ID／章節位置。
- G ID（若有明確來源關係）。
- RP ID（若有明確來源關係）。
- 原始對話串、日期時間及訊息／截圖位置。
- 原始問題、選項、使用者回答及最終確認（如已恢復）。
- 證據狀態與支持範圍。
- TR ID、E ID／TBD ID、AC ID（只建立有來源支持的映射）。
- 工程提案 ID、Engineering Review ID、Governance Review ID。
- SPEC 版本、修訂歷史及核准狀態。

未能取得來源者明確標示 UNKNOWN／UNVERIFIED／NO-MAPPING，不得留下看似完整但無法回查的引用。

## 11.3 來源使用層級

1. 原始使用者問題、選項、回答及明確確認優先於後續摘要。
2. 歷史摘要只作索引及線索，不補造原始逐項問答。
3. K／D 後續決策只作 CROSS-CHECK，不自動取代原始 P0-1 RP。
4. RP-22～RP-30 不按編號順序推定逐項主題。
5. 不得將同一群組中的 TR、TBD、AC 視為彼此全部相依。
6. UNKNOWN 維持 UNKNOWN，不以工程慣例補足。
7. Matrix v0.7 第 14 節為矩陣內相關舊映射的權威修正表；仍不能取代原始決策。
8. TR-006 `CONFIRMED-SUMMARY` 不在 Register §2.2 定義的 Evidence Label 清單中；保留來源原標記，待治理確認，不自行正規化。

## 11.4 已知來源範圍與狀態

| Source ID／來源 | 目前證據狀態 | 可用範圍 | 使用限制 |
|---|---|---|---|
| G-01～G-12 | SUMMARY-TRACEABLE／UNKNOWN | 已確認分類屬 Core；有歷史索引 | 原始正式定義未完整恢復；不建立 G-RP 推定映射 |
| RP-01～RP-21 | 多數 SUMMARY-TRACEABLE | 可作歷史摘要索引及最窄支持主張 | 未取得原始逐項問答前，不標 ORIGINAL-DECISION |
| RP-22～RP-30 | PARTIAL／UNVERIFIED | 僅保留未編號主題群 | 不逐號分配主題 |
| RP-31～RP-40 | SUMMARY-TRACEABLE／PARTIAL／UNKNOWN | 僅保留已支持的最窄摘要 | TTL、TOCTOU、Validation、Enum、Lifecycle 等細節依 Matrix v0.7 限制 |
| RP-41～RP-53 | SUMMARY-TRACEABLE | Adjacent Governance 範圍索引 | 不納入 Core 主體；原始問答未完整恢復 |
| E-01～E-09 | CONFIRMED-SCOPE／UNKNOWN | Engineering TBD 分類已確認 | 原始題目與個別內容未恢復 |
| TR-001～TR-031 | Register requirement entries | 作為需求登錄編號與標題基準 | 不反向證明原始 RP 決策；逐項支持以 Matrix v0.7 為準 |
| TBD-01～TBD-15 | Engineering TBD Register | 作為工程待決項目索引 | 不與 E-01～E-09 自動映射 |
| AC-01～AC-17 | Acceptance Criteria index | 作為初步驗收議題索引 | 不是核准測試案例；AC-14～AC-17 有明確覆蓋缺口 |
| K／D decisions | CROSS-CHECK | 後續一致性參照 | 不取代 P0-1 原始 RP |
| K-12A～K-12G | CROSS-CHECK／REPLACEMENT CONTRACT | 後續替代 Retry 合約參照 | 不是原始 2026-10-28 Sprint Retry contract |

## 11.5 開放追溯缺口

| Gap ID | 缺口 | 影響章節 | 目前處理 |
|---|---|---|---|
| SR-01 | G-01～G-12 原始正式定義及逐條確認 | Ch.2，並影響 Ch.3～8 | 保留占位，不將摘要名稱升格為正式條文 |
| SR-02 | RP-01～RP-21 原始逐項問題、選項、回答、確認 | Ch.3、4、6～9 | 摘要保留 SUMMARY-TRACEABLE |
| SR-03 | RP-22～RP-30 編號與主題精確對應 | Ch.3、6、7 | 不逐號分配主題 |
| SR-04 | RP-31 TTL、RP-32 TOCTOU 原始要求 | Ch.4、7、8、9 | UNKNOWN／GAP；不指定 TTL 或防護方案 |
| SR-05 | RP-33～RP-40 Validation／Run Validity 原始定義 | Ch.5、7～9 | 不補欄位、Enum、狀態轉換或 Incident lifecycle |
| SR-06 | RP-41～RP-53 原始逐項決策 | Adjacent Governance 參照 | 不納入 Core 主體 |
| SR-07 | E-01～E-09 原始題目與決策邊界 | Ch.10 | 只保留分類定位；不與 TBD-01～15 自動配對 |
| SR-08 | AC-14～AC-17 對應的正式需求／TR | Ch.9 | 保留 UNMAPPED-AC／Requirement Coverage Gap |
| AUD-01 | TR-006 `CONFIRMED-SUMMARY` 標籤定義不一致 | Ch.11 | 保留原文，待確認，不自行正規化 |
| AUD-02 | TR-021～TR-026 來源需區分原始 RP 與 K-12 replacement contract | Ch.6、7、11 | 逐條標明來源層級，不以 K-12 回填 RP |
| AUD-03 | RP-41 Check 與 Run Validity 語意需分開 | Adjacent Governance 參照 | 不混成單一已核實規則 |

## 11.6 本章結論

目前追溯關係只能支持本草稿所標示的最窄主張。任何未恢復的原始決策、未驗證映射或工程待決事項，均須維持其原狀。後續更新應新增可回查的來源及修訂紀錄，不得為了讓矩陣或章節看似完整而降低證據標準。

---

# 文件狀態、審查閘門與變更紀錄

## A. 目前文件狀態

**ASSEMBLY DRAFT — NOT APPROVED — NOT AN IMPLEMENTATION BASELINE**

本文件不得作為正式規範、工程實作基準、測試基準或發布依據。

## B. 既有 Gate 狀態（沿用 Framework／Readiness Review，不新增或改寫 Gate）

| Gate | 工作 | 目前判定 | 說明 |
|---|---|---|---|
| GATE-01 | Source Inventory | PARTIAL | 已有歷史摘要、Register、Matrix、Recovery Log；原始逐項問答未完整恢復 |
| GATE-02 | G-01～G-12 Recovery | NOT PASSED | 12 條正式定義未完整恢復 |
| GATE-03 | RP-01～RP-53 Recovery | NOT PASSED | 原始問題、選項、回答及確認未完整恢復 |
| GATE-04 | E-01～E-09 Recovery | NOT PASSED | 分類邊界已確認，原始題目及結果未完整恢復 |
| GATE-05 | Traceability Review | PARTIAL／NOT PASSED | Matrix v0.7 可作暫時索引，原始來源缺口仍在 |
| GATE-06 | Core SPEC Assembly | LIMITED DRAFT ONLY | 本文件為受控草稿，不代表正式條文完成 |
| GATE-07 | Governance Review | NOT STARTED | 尚未逐條確認治理語意及例外 |
| GATE-08 | Engineering Review | NOT STARTED | 尚無完成審查並獲接受的工程方案 |
| GATE-09 | SPEC Approval | NOT STARTED | 尚無正式核准 |
| GATE-10 | Implementation Authorization | NOT AUTHORIZED | 尚未取得指定實作工作的明確授權 |

GATE-06 可進行受控草稿組裝，不代表 GATE-02～GATE-05 已通過，也不允許跳過 GATE-07～GATE-10。

## C. 授權邊界

本草稿建立及審查不構成以下授權：
- 修改既有正式 Core SPEC、Framework、Technical Requirements Register、Traceability Matrix 或其他原始 Library 文件。
- 修改 Repository 或工作目錄中的程式碼。
- 執行 Runner、PoC、測試或資料遷移。
- 執行 Git add／commit／push／reset／checkout／clean。
- 部署或改變服務狀態。
- 移動、刪除或覆寫既有檔案。

## D. 版本紀錄

| 版本 | 日期 | 變更 | 狀態 |
|---|---|---|---|
| v0.1 | 2026-11-08 | 依既有 11 章 Framework 建立獨立受控草稿；整理可支持摘要、保留 G／E 占位、列出未知及追溯缺口 | ASSEMBLY DRAFT — NOT APPROVED |

## E. 後續審查建議

1. 先審閱 Chapter 1 的目的、範圍及邊界是否忠實反映已確認分類。
2. Chapter 2 的 G-01～G-12 原始條文在來源恢復前維持空位，不要求以推測補齊。
3. Chapter 3～9 逐章核對摘要主張及 Matrix v0.7 的最窄支持範圍。
4. Chapter 10 保持 E-01～E-09 與 TBD-01～TBD-15 分開。
5. Chapter 11 持續更新來源與證據狀態；不得把索引當成原始決策。
6. 所有章節完成 Governance Review 後，才進入 Engineering Review、SPEC Approval 及另行授權的實作階段。
