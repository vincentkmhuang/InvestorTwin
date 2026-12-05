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
- 本草稿的受控修訂僅得依明確授權的 P0-1 Correction Plan v1.0 執行；不得因此修改 Framework 原始決策或 Repository 程式碼。不得執行 Runner、PoC、測試、Git 操作、資料遷移或部署。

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
- SR-02：恢復 RP-01～RP-21 原始逐項問題、選項、回答及確認。
- SR-03：恢復 RP-22～RP-30 編號與主題的精確對應；不得依摘要順序推定。
- SR-04：恢復 RP-31（Preflight TTL）及 RP-32（TOCTOU）的原始要求與使用者選擇。
- SR-05：恢復 RP-33～RP-40（Run Metadata、Validation、Run Validity）的原始定義及狀態規則。
- SR-06：恢復 RP-41～RP-53 原始逐項決策；維持 Adjacent Governance，不納入 Core 主體。
- SR-07：恢復 E-01～E-09 原始題目與個別邊界；不得與 TBD-01～TBD-15 自動配對。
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
| G-01 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待核對 | 待定位 | 正式定義 UNKNOWN；索引 SUMMARY-TRACEABLE |
| G-02 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待核對 | 待定位 | 正式定義 UNKNOWN；索引 SUMMARY-TRACEABLE |
| G-03 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待核對 | 待定位 | 正式定義 UNKNOWN；索引 SUMMARY-TRACEABLE |
| G-04 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待核對 | 待定位 | 正式定義 UNKNOWN；索引 SUMMARY-TRACEABLE |
| G-05 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待核對 | 待定位 | 正式定義 UNKNOWN；索引 SUMMARY-TRACEABLE |
| G-06 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待核對 | 待定位 | 正式定義 UNKNOWN；索引 SUMMARY-TRACEABLE |
| G-07 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待核對 | 待定位 | 正式定義 UNKNOWN；索引 SUMMARY-TRACEABLE |
| G-08 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待核對 | 待定位 | 正式定義 UNKNOWN；索引 SUMMARY-TRACEABLE |
| G-09 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待核對 | 待定位 | 正式定義 UNKNOWN；索引 SUMMARY-TRACEABLE |
| G-10 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待核對 | 待定位 | 正式定義 UNKNOWN；索引 SUMMARY-TRACEABLE |
| G-11 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待核對 | 待定位 | 正式定義 UNKNOWN；索引 SUMMARY-TRACEABLE |
| G-12 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待恢復 | 待核對 | 待定位 | 正式定義 UNKNOWN；索引 SUMMARY-TRACEABLE |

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
| G-09 | Preflight-Run Linkage | SUMMARY-TRACEABLE | 僅歷史索引；非正式定義 |
| G-10 | Validity / Execution Separation | SUMMARY-TRACEABLE | 僅歷史索引；非正式定義 |
| G-11 | `runValidity` / `validityIncidentStatus` | SUMMARY-TRACEABLE | 僅歷史索引；非正式定義 |
| G-12 | Audit Fields | SUMMARY-TRACEABLE | 僅歷史索引；非正式定義 |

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

## 3.3 本輪 Governance Understanding Confirmation

以下三項治理理解已由使用者於本輪對話明確確認（確認日期：2026-11-08）。此確認是本次草稿審查的直接使用者確認紀錄，不代表已恢復相應 RP 的原始問題、選項及歷史回答，也不應回填為原始 RP 的 ORIGINAL-DECISION。

| 確認項目 | 使用者確認的治理理解 | 本次確認的效力與限制 |
|---|---|---|
| Check Retry 與 Ledger Write Recovery 的關係 | 共用中央 Policy Registry／版本治理，但錯誤命名空間、Allowlist、Retry Budget 分離 | 本輪治理理解已確認；具體錯誤分類、Budget 數值、流程及實作仍依原始來源與 Engineering Review 核對 |
| Allowlist 管理權限 | Runner 不得自行擴充 Retry 授權；新增或變更須經中央治理及必要的工程審查 | 本輪治理理解已確認；中央治理的具體角色、審查流程、核准權限及介面仍 UNKNOWN |
| Policy Version 與 Bundle | Run 固定版本；已發布版本不可覆寫；修改建立新版本；維持 Bundle 一致性 | 本輪治理理解已確認；版本 ID／Schema、Bundle 組成、發布原子性、Hash canonicalization、保存及回復技術仍待核對或工程設計 |

本節三項確認可作為 Chapter 3 的治理理解確認證據（CONFIRMED，限於本輪明確確認的文字範圍）。不得因此將 RP-01～RP-21 的歷史摘要整體提升為 ORIGINAL-DECISION，也不得據此補造 G-01～G-12 的精確映射。

## 3.4 暫存章節結構（非核准規格）

為承接 Framework，本章保留以下審查入口：
1. Registry 治理責任與責任主體 — UNKNOWN。
2. Check Retry Policy 與 Ledger Write Recovery Policy 的關係 — SUMMARY-TRACEABLE；本輪使用者已確認其治理理解，細節仍 UNKNOWN。
3. Allowlist 管理及變更 — SUMMARY-TRACEABLE；本輪使用者已確認權限邊界理解，具體流程仍 UNKNOWN。
4. 錯誤命名空間 — PARTIAL／完整分類 UNKNOWN。
5. Retry Budget — SUMMARY-TRACEABLE／個別錯誤設定待核對。
6. Policy Version ID — SUMMARY-TRACEABLE／Schema UNKNOWN。
7. Policy content hash — SUMMARY-TRACEABLE／canonicalization ENGINEERING-TBD。
8. Immutable version — SUMMARY-TRACEABLE；本輪使用者已確認不可覆寫及修改建立新版本的治理理解，保留與回復細節仍 UNKNOWN。
9. Policy Bundle 發布及一致性 — SUMMARY-TRACEABLE；本輪使用者已確認一致性治理理解，技術契約 UNKNOWN。
10. Run policy pinning — SUMMARY-TRACEABLE；本輪使用者已確認 Run 固定版本的治理理解，實作方式 UNKNOWN。
11. Runner 權限邊界 — SUMMARY-TRACEABLE；本輪使用者已確認 Runner 不得自行擴張授權，介面及相容性 UNKNOWN。

## 3.5 本章限制與待核對事項

- G／RP 精確映射未經原始來源證明，不建立推定關係；本輪三項治理理解確認不等於恢復原始 RP 映射。
- 不將 K-12 replacement contract 回填為原始 P0-1 Retry 規則。
- 不自行決定 Registry 實作、版本發布、Bundle schema、hash canonicalization、資料保留或部署方式。
- TR-006 的原始字串 `CONFIRMED-SUMMARY` 不屬正式 Evidence Status Dictionary；列為 Dictionary Anomaly／未定義非字典標記，保留歷史原文但不賦予 CONFIRMED 或 SUMMARY-TRACEABLE 的證據效力。

## 3.6 本章 Governance Review 結論

**Chapter 3 Governance Understanding Review：PASS（限本輪已確認的治理理解及章節邊界）。** 使用者已確認 3.3 所列三項治理理解。其餘章節審查入口、原始 RP 問答、G／RP 精確映射及工程細節仍依本章各項證據標記保持 SUMMARY-TRACEABLE、PARTIAL、UNKNOWN 或 ENGINEERING-TBD。

本結論不等於 Chapter 3 完整正式規格核准，不構成 Engineering Approval、SPEC Approval 或 Implementation Authorization。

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

## 4.3 本輪 Governance Understanding Confirmation

以下三項治理理解已由使用者於 2026-11-08 明確確認（A、B、C 均為 Yes，無補充）。本確認是本次草稿審查的直接使用者確認紀錄，不代表已恢復相應 RP 的原始問題、選項及歷史回答，也不應回填為原始 RP 的 ORIGINAL-DECISION。

| 確認項目 | 使用者確認的治理理解 | 本次確認的效力與限制 |
|---|---|---|
| A. Preflight Gate | 正式 Run 啟動前必須通過 Preflight；Preflight 失敗不得啟動正式 Run；不得因失敗而 fallback 到舊版或預設 Policy | 本輪治理理解已確認；完整觸發時點、責任主體、成功／失敗分類及退出行為仍須依原始來源核對 |
| B. Failure Record | Preflight Failure Record 與正式 Run 分開；即使 Failure Record 寫入失敗，也不得放行正式 Run | 本輪治理理解已確認；錯誤碼、補寫機制、Parent 行為及 Record schema 仍 UNKNOWN／待工程審查 |
| C. 未決規格邊界 | TTL、TOCTOU、Success Record 是否必要、Record Schema、Hash／Timestamp 細節及 Preflight-Run Linkage 維持 UNKNOWN／ENGINEERING-TBD，不自行補定 | 本輪未決範圍已確認；不構成新增 TR、工程方案或實作授權 |

本節確認僅對上述明確文字範圍有效，不提升歷史摘要的證據等級，不補造 G／RP 精確映射。

## 4.4 Preflight 審查入口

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

## 4.5 明確保留的缺口

- **GAP-01／TBD-05／AC-14：** Preflight TTL 數值、起算點及到期行為沒有明確 TR 覆蓋；UNKNOWN。不得自行指定 TTL。
- **GAP-02／TBD-06／AC-15：** TOCTOU 是歷史主題線索，但 TR-015 是 no-fallback，不能映射為 TOCTOU 要求；UNKNOWN。不得自行指定防護方案。
- **GAP-06／TBD-07：** Preflight success record 是否必要及其欄位尚無明確 TR；UNKNOWN。
- Hash canonicalization、Record schema、儲存、備份及保留方式仍待工程提案或原始決策恢復。

## 4.6 本章限制

本章不得因為存在 Failure Record 的摘要方向，就推定成功紀錄也必須存在；不得以 TBD 主題代替已核准 TR；不得填入 TTL 數值、TOCTOU 解法、錯誤碼、退出碼或資料 Schema。

## 4.7 本章 Governance Review 結論

**Chapter 4 Governance Understanding Review：PASS（限本輪已確認的 A、B、C 三項治理理解及其明確邊界）。** TTL、TOCTOU、Success Record、Record Schema、Hash／Timestamp 細節及 Preflight-Run Linkage 等缺口維持開放。

本結論不等於 Chapter 4 完整正式規格核准，不構成 Engineering Approval、SPEC Approval 或 Implementation Authorization。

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
| Execution 完成 | Run Execution 完成不得推定 Run Validity 有效 | Technical Requirements Register 所列需求主題；TR-031 證據狀態為 PARTIAL，原始決策追溯未完整恢復。此方向可保留，但不得據此宣稱完整有效性判定流程已獲確認 |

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

## 5.6 本輪 Governance Understanding Confirmation

以下三項治理理解已由使用者於 2026-11-08 明確確認（A、B、C 均為 Yes，無補充）。本確認是本次草稿審查的直接使用者確認紀錄，不代表已恢復相應 RP 的原始問題、選項及歷史回答，也不應回填為原始 RP 的 ORIGINAL-DECISION。

| 確認項目 | 使用者確認的治理理解 | 本次確認的效力與限制 |
|---|---|---|
| A. Run Validity 與 Execution Status 分離 | Run Execution Status 和 Run Validity 必須分開表達；Run 執行完成不能因此認定 Run Validity 為 VALID | 本輪治理理解已確認；完整 Enum、初始值、判定條件及狀態轉換仍 UNKNOWN |
| B. Incident 狀態與原始 Run Validity 分離 | `validityIncidentStatus` 不得取代或直接改寫原始 `runValidity`；Incident 關閉不得自動將原始 INVALID 改為 VALID | 本輪治理理解已確認；不代表禁止重新驗證或建立新的有效 Run；重新驗證及新舊 Run 關係仍 UNKNOWN |
| C. 未決規格邊界 | 完整 Enum、初始值、狀態轉換、`PENDING_VALIDATION`、Validation Record、Validation Failure、Incident Lifecycle、重新驗證及新舊 Run 關聯維持 UNKNOWN，不自行建立狀態機或補定規則 | 本輪未決範圍已確認；不構成新增 TR、工程方案或實作授權 |

本節確認僅對上述明確文字範圍有效，不提升 RP-37～RP-40 歷史摘要的證據等級，不補造 G／RP 精確映射。

## 5.7 本章 Governance Review 結論

**Chapter 5 Governance Understanding Review：PASS（限本輪已確認的 A、B、C 三項治理理解及其明確邊界）。** 完整 Enum、狀態機、初始值、轉換條件、Validation Record、Validation Failure、Incident Lifecycle、重新驗證及新舊 Run 關聯等缺口維持開放。

本結論不等於 Chapter 5 完整正式規格核准，不構成 Engineering Approval、SPEC Approval 或 Implementation Authorization。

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


## 6.6 本輪 Governance Understanding Confirmation（2026-11-08）

使用者對 Chapter 6 治理理解確認如下：

- **A｜Execution Error 與正式 Verdict 的界線：YES。** 中央 Retry Policy 只處理尚未產生正式 Verdict 的合格執行錯誤；正式 FAIL 不得被後續 Retry PASS 覆蓋。
- **B｜Retry 權限與 Budget 治理：YES。** Retry 必須受中央 Allowlist、錯誤分類及明確 Budget 約束；未知錯誤不得自行取得 Retry 權限；Runner 不得擴權。Check Retry 與 Ledger Recovery 的分類及 Budget 必須分開。具體錯誤清單、次數與間隔仍未定。
- **C｜Verdict 與 Ledger Recovery 分離：YES。** Verdict 一旦形成即應保留；Ledger 寫入失敗不得重跑 Check 來掩蓋 Persistence 問題。Ledger Recovery 使用獨立政策，不得與 Check Retry 混用；Recovery 失敗後的完整處置維持 UNKNOWN。
- **補充：無。**

本次確認只代表使用者確認上述治理理解與邊界，不提升 RP-01～RP-21 摘要的證據等級，不代表原始逐項問題、選項及回答已恢復；亦不補定錯誤分類、Budget 數值、Retry exhausted 行為、Attempt History schema、Item Final Judgement 定義或 Ledger Recovery 完整流程。

## 6.7 本章 Governance Review 結論

**Chapter 6 Governance Understanding Review：PASS（限本輪已確認的 A、B、C 三項治理理解及其明確邊界）。** Retry Eligibility 細節、Allowlist 條目、逐錯誤 Budget、Attempt History、Item Final Judgement、Retry exhausted 行為及 Ledger Recovery 完整處置仍維持未決。

本結論不等於 Chapter 6 完整正式規格核准，不構成 Engineering Approval、SPEC Approval 或 Implementation Authorization。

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

## 7.5 本輪 Governance Understanding Confirmation

以下三項治理理解已由使用者於 2026-11-08 明確確認（A、B、C 均為 Yes，無補充）。本確認是本次草稿審查的直接使用者確認紀錄，不代表已恢復 RP-06～RP-13 的原始問題、選項及歷史回答，也不將摘要標籤提升為 ORIGINAL-DECISION。

| 確認項目 | 使用者確認的治理理解 | 本次確認的效力與限制 |
|---|---|---|
| A. Run Policy Provenance | 每個正式 Run 必須能追溯其使用的 Policy Version ID 與 Policy content SHA-256；Run 中途不得切換 Policy 版本 | 本輪治理理解已確認；欄位 Schema、Hash canonicalization、計算對象細節及保留期限仍未定 |
| B. Preflight Failure Record 獨立性 | Preflight Failure Record 與正式 Run 分開識別及保存；Preflight 失敗不得建立正式 Run；Failure Record 寫入失敗也不得放行正式 Run，且不得宣稱未成功保存的紀錄已保存 | 本輪治理理解已確認；具體 Schema、儲存、備份、保留及錯誤回報細節仍 UNKNOWN／ENGINEERING-TBD |
| C. 時間規則與工程未知事項分開 | RP-13 的 UTC、毫秒精度、ISO 8601、Z suffix 及顯示轉 Asia/Taipei 可保留；其他無依據的 Schema、Hash、Storage、Retention、Integrity 與跨紀錄關聯維持 UNKNOWN／ENGINEERING-TBD | 本輪未決範圍已確認；不自行補定工程方案或新增需求映射 |

本節確認僅對上述明確文字範圍有效，不提升 RP-06～RP-13 歷史摘要的證據等級，不補造 G／RP 精確映射。

## 7.6 本章 Governance Review 結論

**Chapter 7 Governance Understanding Review：PASS（限本輪已確認的 A、B、C 三項治理理解及其明確邊界）。** Hash canonicalization、Record schema、儲存、Retention、備份、Integrity verification、時間來源及跨紀錄關聯等缺口維持開放。

本結論不等於 Chapter 7 完整正式規格核准，不構成 Engineering Approval、SPEC Approval 或 Implementation Authorization。

---

# Chapter 8｜Error Handling & Failure Scenarios

## 8.1 章節目的與範圍

本章建立失敗情境的審查索引，集中呈現已知摘要方向與未知行為。現階段為 **PARTIAL DRAFT**；未有原始依據的結果不填入。

## 8.2 情境清單與證據狀態

| 情境 | 已知摘要／目前狀態 | Retry 行為 | 正式 Run 行為 | 紀錄／退出行為 | 證據限制 |
|---|---|---|---|---|---|
| Policy missing | 有待核對的 Preflight／Policy 載入失敗情境 | UNKNOWN；不得自行補寫 | 若造成必要 Preflight failure，不得啟動正式 Run | UNKNOWN | 原始錯誤分類、Retry 結果及紀錄／退出行為待恢復 |
| Policy malformed | 有待核對的 Preflight 情境 | UNKNOWN | 若造成必要 Preflight failure，不得啟動正式 Run | UNKNOWN | 不得推定具體錯誤碼、Retry 次數或 fallback |
| Policy SHA mismatch | 有 Hash／Preflight 相關 AC 線索 | UNKNOWN | 若造成必要 Preflight failure，不得啟動正式 Run | UNKNOWN | AC-02 僅部分關聯；TR-010 metadata 不等於 Hash 驗證／拒絕行為 |
| Unknown error | 摘要方向為未知錯誤不得自行取得 Retry 權限 | 不得自行取得 Retry 權限 | UNKNOWN | UNKNOWN | SUMMARY-TRACEABLE |
| Allowlist miss | 中央 Allowlist 治理方向可追溯 | 未列入項目不得自行取得 Retry 權限 | UNKNOWN | UNKNOWN | SUMMARY-TRACEABLE |
| Retry Budget missing | Budget 必要設定有摘要方向 | 具體 Retry 結果 UNKNOWN；不得補預設值 | UNKNOWN | UNKNOWN | 不推定錯誤分類或退出行為 |
| Retry exhausted | 列為 Framework 情境 | UNKNOWN | UNKNOWN | UNKNOWN | 不補退出碼、Parent 影響或紀錄格式 |
| Check Verdict FAIL | 已完成 Check 的明確 FAIL 不得被 Retry PASS 覆蓋之摘要方向 | 不得以後續 Retry PASS 覆寫既有 FAIL | UNKNOWN | UNKNOWN | SUMMARY-TRACEABLE；Run 後續狀態不推定 |
| Verdict generated, Ledger write failed | Verdict／Persistence 分離方向可追溯 | 不得重跑 Check；Ledger Recovery 獨立處理 | UNKNOWN | Recovery／紀錄細節 UNKNOWN | RP-15 僅部分支持不得重跑 Check |
| Ledger Recovery exhausted | 列為 Framework 情境 | UNKNOWN | UNKNOWN | UNKNOWN | 不補 Recovery 次數或退出行為 |
| Preflight Failure Record write failed | 摘要方向：仍不得啟動正式 Run；回報錯誤及 nonzero exit | UNKNOWN | 不得啟動正式 Run | 具體錯誤／退出碼 UNKNOWN | SUMMARY-TRACEABLE |
| TOCTOU detected | 歷史主題線索；GAP-02 | UNKNOWN | UNKNOWN | UNKNOWN | TR-015 no-fallback 不支持 TOCTOU |
| Validation incomplete | Validation／PENDING_VALIDATION 有歷史線索 | UNKNOWN | UNKNOWN | UNKNOWN | GAP-03／04；不得補狀態機 |
| Run Validity anomaly | Run Validity 分離方向部分可追溯 | UNKNOWN | UNKNOWN | UNKNOWN | Enum、Incident lifecycle UNKNOWN |
| Incident closed, original Run remains INVALID | Incident closure 不自動恢復 INVALID 的摘要方向 | UNKNOWN | Incident closure 不自動將原始 INVALID 改為 VALID；其他處置 UNKNOWN | UNKNOWN | RP-40／TR-030 局部支持；不代表永久禁止重新驗證或新 Run |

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

## 8.4 本輪 Governance Understanding Confirmation（2026-11-08）

使用者確認：A=YES、B=YES、C=YES；補充：無。

- **A｜Fail-closed 與不得自行 fallback：CONFIRMED。** Policy 無法載入或通過必要 Preflight 時，不得啟動正式 Run；不得使用舊版或預設 Policy。Preflight Failure Record 寫入失敗，也不得放行正式 Run。
- **B｜Retry 與 Verdict／Persistence 邊界：CONFIRMED。** Unknown Error、Allowlist Miss 不得自行取得 Retry 權限；正式 FAIL 不得被 Retry PASS 覆蓋；Verdict 形成後 Ledger 寫入失敗，不得重跑 Check。Check Retry 與 Ledger Recovery 維持獨立政策。
- **C｜未知失敗情境維持 UNKNOWN：CONFIRMED。** Retry Budget Missing、Retry Exhausted、Ledger Recovery Exhausted、TOCTOU、Validation Incomplete、Run Validity Anomaly 等，沒有充分治理依據的處置不得自行補定。

本次確認只確認上述治理理解與邊界，不提升歷史 RP 摘要的證據等級，不補定各情境的完整 Retry、Run、Record、Exit Code、Parent 或狀態轉換規則。

## 8.5 本章 Governance Review 結論

**Chapter 8 Governance Understanding Review：PASS（限本輪已確認的 A、B、C 三項治理理解及其明確邊界）。** 各失敗情境的觸發條件、錯誤分類、Retry 次數與間隔、紀錄 Schema、Exit Code、Parent 行為及未決狀態處理，仍依來源證據分別維持 UNKNOWN／PARTIAL／ENGINEERING-TBD。

本結論不等於 Chapter 8 完整正式規格核准，不構成 Engineering Approval、SPEC Approval 或 Implementation Authorization。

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

## 9.5 本輪 Governance Understanding Confirmation

以下三項治理理解已由使用者於 2026-11-08 明確確認（A、B、C 均為 Yes，無補充）。此確認是本次草稿審查的直接使用者確認紀錄，不代表已恢復相應 RP 的原始問題、選項及歷史回答，也不應回填為原始 RP 的 ORIGINAL-DECISION。

| 確認項目 | 使用者確認的治理理解 | 本次確認的效力與限制 |
|---|---|---|
| A. AC 必須建立在已核准需求之上 | 正式 Acceptance Criteria 必須能追溯至已核准的 G／RP／TR 或其他明確核准需求；不能只因為存在測試情境，就將其視為已核准規格 | 本輪治理理解已確認；原始需求及逐項 AC 的證據狀態仍依 9.3 與 Matrix v0.7 保留 |
| B. AC 必須可測量、可觀察、可追溯 | 正式 AC 必須具有明確測試前提、觸發條件、預期結果、可查證證據及測試結果狀態，並保留與需求、來源及 SPEC 版本的關聯 | 本輪治理理解已確認；測試層級、環境及個別測試案例仍須依已核准需求與 Engineering Review 正式化 |
| C. UNKNOWN 不得被補成測試預期結果 | 對 AC-14～AC-17 等缺少明確需求支持的項目，保留 UNMAPPED-AC／UNKNOWN；不得自行新增 TR、推定使用者決策或填入假定的預期結果 | 本輪治理理解已確認；GAP-01～GAP-04 及其他覆蓋缺口維持未解，不因本次確認而視為已補足 |

本節三項確認可作為 Chapter 9 的治理理解確認證據（CONFIRMED，限於本輪明確確認的文字範圍）。不得因此將 AC-01～AC-17 整體提升為已核准測試案例，也不得將歷史摘要或候選 TR 映射提升為 ORIGINAL-DECISION。

## 9.6 本章 Governance Review 結論

**Chapter 9 Governance Understanding Review：PASS（限本輪已確認的治理理解及章節邊界）。** AC-01～AC-13 的個別追溯狀態仍依 Matrix v0.7 保留 PARTIAL-SUPPORT／DIRECT-SUPPORT；AC-14～AC-17 維持 UNMAPPED-AC／UNKNOWN。正式驗收標準仍須完成來源恢復、需求核准、可測條件及 Engineering Review。

本結論不等於 Chapter 9 完整正式驗收規格核准，不構成 Engineering Approval、SPEC Approval 或 Implementation Authorization。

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

## 10.5 本章 Governance Understanding Confirmation

**確認日期：2026-11-08（Asia/Taipei）**  
**使用者確認：A／B／C 全部 YES；補充：無。**

| 項目 | 已確認的治理理解 | 證據狀態 |
|---|---|---|
| A｜Core SPEC 與 Engineering Design 分工 | Core SPEC 定義必須達成的結果與限制；不預先指定資料結構、程式架構、演算法或完整實作方案。 | CONFIRMED（限本輪確認文字） |
| B｜工程方案審查 | 工程團隊提出方案時，應說明設計、替代方案、風險、失敗情境、驗證方式及回復／相容性影響；經 Engineering Review 後才能核准。TBD 或尚未審查的方案不得視為 PASS。 | CONFIRMED（限本輪確認文字） |
| C｜E 與 TBD 編號獨立 | E-01～E-09 與 TBD-01～TBD-15 不得自行配對、合併或重新分類。缺少原始證據者維持 UNKNOWN；工程提案不得冒充原始使用者決策。 | CONFIRMED（限本輪確認文字） |

## 10.6 本章 Governance Review 結論

**Chapter 10 Governance Understanding Review：PASS（限本輪已確認的治理理解及章節邊界）。** E-01～E-09 的個別原始題目、Core 必須達成的個別結果／限制及其與其他需求的精確關聯仍未恢復；TBD-01～TBD-15 仍獨立管理，不建立未經證明的映射。

本結論不等於九項 Engineering TBD 已解決，不構成 Engineering Approval、SPEC Approval 或 Implementation Authorization。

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
8. TR-006 原始標記 `CONFIRMED-SUMMARY` 不在正式 Evidence Status Dictionary 中；它是未定義的非字典標記（Dictionary Anomaly），僅保留為歷史原文，不賦予 CONFIRMED 或 SUMMARY-TRACEABLE 的證據效力，不自行正規化。

## 11.4 已知來源範圍與狀態

| Source ID／來源 | 目前證據狀態 | 可用範圍 | 使用限制 |
|---|---|---|---|
| G-01～G-12 | SUMMARY-TRACEABLE／UNKNOWN | 已確認分類屬 Core；有歷史索引 | 原始正式定義未完整恢復；不建立 G-RP 推定映射 |
| RP-01～RP-21 | 多數 SUMMARY-TRACEABLE | 可作歷史摘要索引及最窄支持主張 | 未取得原始逐項問答前，不標 ORIGINAL-DECISION |
| RP-22～RP-30 | PARTIAL／UNVERIFIED | 僅保留未編號主題群 | 不逐號分配主題 |
| RP-31～RP-40 | SUMMARY-TRACEABLE／PARTIAL／UNKNOWN | 僅保留已支持的最窄摘要 | TTL、TOCTOU、Validation、Enum、Lifecycle 等細節依 Matrix v0.7 限制 |
| RP-41～RP-53 | SUMMARY-TRACEABLE | Adjacent Governance 範圍索引；RP-41 保留兩項獨立線索：① Check 不自動重新判定；② Incident closure 不自動改變原始 Run Validity | 不納入 Core 主體；原始 RP-41 問答未恢復，兩項線索的原始關係、適用範圍及優先順序 UNKNOWN |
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
| AUD-01 | TR-006 `CONFIRMED-SUMMARY` 非字典標記 | Ch.11 | 保留原始字串；標記為 Dictionary Anomaly，不賦予正式證據效力 |
| AUD-02 | TR-021～TR-026 來源需區分原始 RP 與 K-12 replacement contract | Ch.6、7、11 | 逐條標明來源層級，不以 K-12 回填 RP |
| AUD-03 | RP-41 有兩項獨立摘要線索：Check 不自動重新判定；Incident closure 不自動改變原始 Run Validity | Adjacent Governance 參照 | 分開記錄；原始 RP-41 問答未恢復，不推定兩項線索的適用範圍、優先順序或永久禁止重新驗證 |

## 11.6 本章結論

目前追溯關係只能支持本草稿所標示的最窄主張。任何未恢復的原始決策、未驗證映射或工程待決事項，均須維持其原狀。後續更新應新增可回查的來源及修訂紀錄，不得為了讓矩陣或章節看似完整而降低證據標準。

## 11.7 GATE-07 Governance Review — Entry Criteria & Source-Unavailable Handling（OI-19／OI-27）

**Chapter-level review 與正式 Gate 的區分（CF-26）：** Chapter 1～11 的 Governance Understanding Reviews 均已在各自明確確認的範圍內取得 PASS。這些章節級審查不構成正式 GATE-07 Governance Review。章節級 PASS 不代表完整章節核准，也不構成 SPEC Approval。

GATE-07 可在部分原始來源已確認不可恢復或來源恢復工作已耗盡的情況下啟動；不要求所有原始來源均已恢復。啟動前必須建立並可供審查：受控文件基準、證據分類、Source-Unavailable Register、追溯邊界、Open Issues、審查範圍及審查判定標準。此項規則是 OI-19／OI-27 的目前治理確認，不代表恢復任何原始 P0-1 決策。

來源不可恢復不自動阻止整體 Governance Review，但不得因此將 UNKNOWN、UNVERIFIED、SUMMARY-TRACEABLE 或 INFERENCE 升格為 CONFIRMED 或 ORIGINAL-DECISION。來源不可恢復項目可以審查其證據邊界及影響範圍；未恢復的實質內容不得視為已確認。若必要治理要求缺少判斷所需資訊，該項目必須維持 BLOCKED。

必要治理要求不得僅因來源不可恢復而取消、降級或移出必要要求集合。任一必要治理項目仍為 BLOCKED 或 NOT REVIEWED，整體 GATE-07 不得取得 PASS 或 PASS-WITH-OPEN-ISSUES。SOURCE-UNAVAILABLE 是來源可取得性狀態，不是 PASS、BLOCKED 或豁免必要要求的替代分類。

GATE-07 的啟動與審查結果必須分開判斷。GATE-07 啟動不代表任何項目已通過；正式審查應依經核准並納入受控基準的 GATE-07 Governance Review Rules 及 Review Item Register 執行；草稿文件本身不得視為已核准審查程序。GATE-07 結果不構成 Engineering Approval、SPEC Approval 或 Implementation Authorization。

本節僅記錄目前工作階段已確認的治理原則及其適用範圍，不提升任何歷史摘要或未恢復內容的證據等級。

使用者明確確認本章 A、B、C 三項治理理解均同意，無補充。

| 項目 | 已確認的治理理解 | 證據狀態 |
|---|---|---|
| A｜來源與證據分級 | 原始使用者決策優先於歷史摘要；摘要、推論、後續 K／D 決策及工程提案不得冒充原始 P0-1 決策。證據不足時必須保留相應證據狀態。 | CONFIRMED（限本輪確認文字） |
| B｜追溯關係必須有依據 | G、RP、TR、TBD、AC 及工程審查紀錄之間，只能建立有來源支持的映射。無法確認時標示 UNKNOWN／UNVERIFIED／NO-MAPPING，不為了完整性強行配對。 | CONFIRMED（限本輪確認文字） |
| C｜版本與核准狀態分開管理 | 每項正式規格必須保留版本、來源、修訂及核准狀態。Governance Review PASS 不等於 Engineering Approval、SPEC Approval 或 Implementation Authorization。 | CONFIRMED（限本輪確認文字） |

## 11.8 本章 Governance Review 結論

**Chapter 11 Governance Understanding Review：PASS（限本輪已確認的治理理解及章節邊界）。** 本次確認不提升任何 SUMMARY-TRACEABLE、PARTIAL、UNKNOWN 或 UNVERIFIED 內容的證據等級，不補造原始決策，也不將 Matrix v0.7 轉為原始 Decision Register。

本結論不等於所有追溯缺口已解決，不構成 Engineering Approval、SPEC Approval 或 Implementation Authorization。

---

# 文件狀態、審查閘門與變更紀錄

## A. 目前文件狀態

**ASSEMBLY DRAFT — NOT APPROVED — NOT AN IMPLEMENTATION BASELINE**

本文件不得作為正式規範、工程實作基準、測試基準或發布依據。

## B. 既有 Gate 狀態（Gate 定義沿用 Framework／Readiness Review；GATE-09 狀態依使用者既有確認基準）

| Gate | 工作 | 目前判定 | 說明 |
|---|---|---|---|
| GATE-01 | Source Inventory | PARTIAL | 已有歷史摘要、Register、Matrix、Recovery Log；原始逐項問答未完整恢復 |
| GATE-02 | G-01～G-12 Recovery | NOT PASSED | 12 條正式定義未完整恢復 |
| GATE-03 | RP-01～RP-53 Recovery | NOT PASSED | 原始問題、選項、回答及確認未完整恢復 |
| GATE-04 | E-01～E-09 Recovery | NOT PASSED | 分類邊界已確認，原始題目及結果未完整恢復 |
| GATE-05 | Traceability Review | PARTIAL／NOT PASSED | Matrix v0.7 可作暫時索引，原始來源缺口仍在 |
| GATE-06 | Core SPEC Assembly | LIMITED DRAFT ONLY | 本文件為受控草稿，不代表正式條文完成 |
| GATE-07 | Governance Review | NOT STARTED | Chapter 1～11 的 Understanding Review PASS 僅限各章確認範圍，不等於正式 Gate；仍待必要原始來源恢復、追溯性核對及正式條文審查條件滿足 |
| GATE-08 | Engineering Review | NOT STARTED | 尚無完成審查並獲接受的工程方案 |
| GATE-09 | SPEC Approval | NOT APPROVED | 尚未取得正式 SPEC 核准；此狀態沿用使用者已確認的現行治理基準，不代表 SPEC Approval 已啟動或通過 |

| GATE-10 | Implementation Authorization | NOT AUTHORIZED | 尚未取得指定實作工作的明確授權 |
**GATE-09 歷史來源狀態說明：** 原始 `Core SPEC Draft v0.1`、`Core SPEC Assembly Framework v0.1` 及 `Core SPEC Assembly Readiness Review v0.1` 的歷史內容均記載 GATE-09 為 `NOT STARTED`。上述文字僅保留為各來源文件當時的歷史紀錄，不代表本受控草稿的現行狀態；依使用者後續明確選擇 A，本受控草稿的現行 GATE-09 統一記載為 `NOT APPROVED`。此整理不回寫、不覆寫或改動任何原始來源文件，也不表示 SPEC Approval 已啟動或通過。

GATE-06 可進行受控草稿組裝，不代表 GATE-02～GATE-05 已通過，也不允許跳過 GATE-07～GATE-10。

## C. 授權邊界

本草稿建立及審查不構成以下授權：
- 修改本 Correction Plan v1.0 未列入的 Framework、Technical Requirements Register、Traceability Matrix 或其他原始 Library 文件。
- 修改 Repository 或工作目錄中的程式碼。
- 執行 Runner、PoC、測試或資料遷移。
- 執行 Git add／commit／push／reset／checkout／clean。
- 部署或改變服務狀態。
- 移動、刪除或覆寫既有檔案。

## D. 版本紀錄

| 版本 | 日期 | 變更 | 狀態 |
|---|---|---|---|
| v0.1 | 2026-11-08 | 依既有 11 章 Framework 建立獨立受控草稿；整理可支持摘要、保留 G／E 占位、列出未知及追溯缺口 | ASSEMBLY DRAFT — NOT APPROVED |
| v0.1 Governance Review update | 2026-11-08 | 依使用者確認修正 Chapter 1.7 的 SR-02～SR-06 細分；修正 Chapter 2.2／2.3 的 G-09～G-12 歷史索引狀態呈現，不改寫原始正式定義 | ASSEMBLY DRAFT — NOT APPROVED |
| v0.1 Governance Review update | 2026-11-08 | 記錄 Chapter 6 A／B／C 治理理解確認（YES）；保留原始 RP 證據缺口與未決工程細節 | ASSEMBLY DRAFT — NOT APPROVED |
| v0.1 Governance Review update | 2026-11-08 | 記錄 Chapter 7 A／B／C 治理理解確認（YES）；保留 RP-06～RP-13 原始問答證據缺口及未決工程細節 | ASSEMBLY DRAFT — NOT APPROVED |
| v0.1 Governance Review update | 2026-11-08 | 記錄 Chapter 8 A／B／C 治理理解確認（YES）；保留各失敗情境的來源證據缺口及未知處置 | ASSEMBLY DRAFT — NOT APPROVED |
| v0.1 Governance Review update | 2026-11-08 | 記錄 Chapter 9 A／B／C 治理理解確認（YES）；AC-01～AC-13 維持各自追溯狀態，AC-14～AC-17 維持 UNMAPPED-AC／UNKNOWN；不將初步 AC 清單升格為核准測試規格 | ASSEMBLY DRAFT — NOT APPROVED |
| v0.1 Correction Plan v1.0 execution | 2026-11-08 | 依已授權 Correction Plan v1.0 修正 Chapter 8 Retry／正式 Run 欄位、Chapter 11 順序與 Gate 區分、RP-41 線索分離、TR-006 Dictionary Anomaly 呈現及 Chapter 8／9 分隔線；不改變 Gate 狀態 | ASSEMBLY DRAFT — NOT APPROVED |
| v0.1 Cross-Document Consistency correction | 2026-11-08 | 依使用者選擇 A，將 GATE-09 SPEC Approval 狀態統一為 NOT APPROVED；GATE-07／08／10 維持原狀，不代表審查啟動、核准或實作授權 | ASSEMBLY DRAFT — NOT APPROVED |
| v0.1 Cross-Document Consistency clarification | 2026-11-08 | 明確標示 Framework／Readiness Review 中 GATE-09 NOT STARTED 為原始歷史記錄；本受控草稿依使用者既有確認基準採 NOT APPROVED，不回寫或改動來源文件 | ASSEMBLY DRAFT — NOT APPROVED |
| v0.1 Cross-Document Consistency clarification v1.3 | 2026-11-08 | 補充原始 Core SPEC Draft v0.1、Framework v0.1 與 Readiness Review v0.1 均曾記載 GATE-09 NOT STARTED；明確區分歷史來源記錄與依使用者選擇 A 確認的現行 NOT APPROVED，不改動任何原始來源文件 | ASSEMBLY DRAFT — NOT APPROVED |
| v0.1 Cross-Document Consistency formatting v1.4 | 2026-11-08 | 修正 v1.3 新增之 GATE-09 歷史來源說明位置，確保 Gate 狀態表完整且歷史說明位於表格之後；不改變任何 Gate 狀態或治理內容 | ASSEMBLY DRAFT — NOT APPROVED |
| v0.1 Governance Review update | 2026-11-08 | 記錄 Chapter 10 A／B／C 治理理解確認（YES）；E-01～E-09 個別原始題目及邊界仍為 UNKNOWN，與 TBD-01～TBD-15 維持獨立，不建立未經證明的映射 | ASSEMBLY DRAFT — NOT APPROVED |
| v0.1 Governance Review update | 2026-11-08 | 記錄 Chapter 11 A／B／C 治理理解確認（YES）；保留來源證據分級、未驗證映射及原始決策恢復缺口 | ASSEMBLY DRAFT — NOT APPROVED |

| v0.1 Cross-Document Consistency correction v1.5 | 2026-11-08 | 依 OI-11 使用者裁定，將 Chapter 5.2 的 TR-031 定位由「正式需求主題」修正為 Technical Requirements Register 所列需求主題，明確標示 PARTIAL 與原始決策追溯未完整恢復；不提升證據等級、不補寫完整有效性判定流程、不改變 Gate 狀態 | ASSEMBLY DRAFT — NOT APPROVED |
| v0.1 GATE-07 Source-Unavailable Governance correction v1.6 | 2026-11-13 | 依 OI-19／OI-27 已確認原則修訂 §11.7：原始來源不可恢復不自動阻止 GATE-07 啟動；UNKNOWN 不得升格；必要項目不得因來源缺失豁免；必要項目 BLOCKED／NOT REVIEWED 時整體不得 PASS 或 PASS-WITH-OPEN-ISSUES；不改變 Gate 狀態 | ASSEMBLY DRAFT — NOT APPROVED |

## E. 後續審查建議

1. 先審閱 Chapter 1 的目的、範圍及邊界是否忠實反映已確認分類。
2. Chapter 2 的 G-01～G-12 原始條文在沒有新的、可驗證原始證據前維持 UNKNOWN，不要求以推測補齊。
3. Chapter 3～9 逐章核對摘要主張及 Matrix v0.7 的最窄支持範圍。
4. Chapter 10 保持 E-01～E-09 與 TBD-01～TBD-15 分開。
5. Chapter 11 持續更新來源與證據狀態；不得把索引當成原始決策。
6. 所有章節完成 Governance Review 後，才進入 Engineering Review、SPEC Approval 及另行授權的實作階段。



---

**Correction v1.6 修訂紀錄（OI-28 草稿）：** 僅修訂 §11.7 的 GATE-07 Entry Criteria 與 Source-Unavailable Handling，落實 OI-19 核心原則及 OI-27 已確認的審查規則基礎；明確規定必要治理要求不得因來源缺失而豁免，必要項目 BLOCKED／NOT REVIEWED 時整體不得 PASS 或 PASS-WITH-OPEN-ISSUES。未修改其他章節的實質治理主張、原始證據、追溯映射或 Gate 狀態。此版本為獨立修訂草稿，NOT APPROVED。
