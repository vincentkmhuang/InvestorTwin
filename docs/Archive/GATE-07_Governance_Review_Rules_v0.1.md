# GATE-07 Governance Review Rules v0.1

**文件狀態：** REVIEW DRAFT — NOT APPROVED  
**治理基礎：** OI-19（核心原則確認）、OI-20（審查範圍確認）、OI-27（GATE-07 Review Rules v0.1 確認）  
**適用範圍：** P0-1 Retry Policy Core SPEC Governance Review  
**重要限制：** 本文件定義審查程序，不構成 GATE-07 啟動、審查結果、SPEC Approval 或實作授權。

---

## 1. Purpose & Authority

本文件定義 P0-1 Core SPEC 的 GATE-07 Governance Review 入口條件、證據分類、審查範圍、逐項審查程序、結果判定及必要治理要求的處理方式。

本文件依 OI-19、OI-20、OI-27 已確認的治理決策編製。它不取代 Core SPEC，不恢復原始 P0-1 RP／G／E 問答，也不改變任何原始證據狀態。

## 2. Governance Review Principles

1. 可回查的原始使用者決策優先於歷史摘要。
2. 歷史摘要、推論、後續 K／D 決策及工程提案不得冒充原始 P0-1 決策。
3. 原始來源不可恢復，不自動阻止整體 Governance Review。
4. UNKNOWN、UNVERIFIED、SUMMARY-TRACEABLE 或 INFERENCE 不得因來源不可恢復、審查啟動或文件修訂而升格為 CONFIRMED 或 ORIGINAL-DECISION。
5. 必要治理要求不得因來源缺失而豁免、降級或移出必要要求集合。
6. 審查啟動與審查通過是不同判斷；允許啟動不代表允許通過。
7. Governance Review、Engineering Review、SPEC Approval 與 Implementation Authorization 必須分開管理。

## 3. Evidence Classification

每項審查主張必須記錄證據類型及支持範圍。下列類型描述證據來源性質，不自動代表審查結果：

| Evidence Type | 定義 | 使用限制 |
|---|---|---|
| ORIGINAL-DECISION | 可回查原始使用者問題、選項、回答或明確確認 | 必須保留原始來源位置；不得僅依摘要標示 |
| CURRENT-USER-CONFIRMATION | 本工作階段使用者明確確認的治理理解或新裁定 | 僅支持明確確認文字及其範圍；不得回填為歷史 ORIGINAL-DECISION |
| SUMMARY-TRACEABLE | 可追溯的歷史摘要線索 | 僅支持摘要所能支持的最窄主張 |
| INFERENCE | 分析推論 | 不得作為已確認治理要求或原始決策 |
| UNKNOWN | 缺少足夠證據 | 保持未知，不自行補定 |
| ENGINEERING-PROPOSAL | 尚待審查的工程方案或建議 | 不得視為已核准要求或實作方案 |

證據類型可與來源可取得性及審查結果並列記錄。不得把 SOURCE-UNAVAILABLE 當作證據類型或審查結果。

## 4. Review Scope Classification

| 分類 | 定義 | 審查處理 |
|---|---|---|
| IN SCOPE | 屬本次 Core SPEC 正式審查範圍 | 依本規則進行審查 |
| LIMITED SCOPE | 僅部分主張有充分證據或已確認範圍 | 僅審查有證據支持部分；其餘明確排除或列為缺口 |
| SOURCE-UNAVAILABLE | 原始來源已確認不可取得或來源恢復工作已耗盡 | 記錄來源狀態、證據邊界及影響；不確認未恢復內容 |
| BLOCKED | 必要資訊不足，無法判斷必要要求是否符合 | 保留阻塞；不得以推論補足 |
| OUT OF SCOPE | 不屬本次 Core SPEC 審查範圍 | 不納入本次審查，必要時保留交叉參照 |

SOURCE-UNAVAILABLE 是來源可取得性狀態，可與 LIMITED SCOPE 或 BLOCKED 同時存在。它不會自動產生 PASS，也不會自動豁免必要要求。

## 5. GATE-07 Entry Criteria

GATE-07 可在原始來源部分不可恢復的情況下啟動。啟動前須建立下列七項入口資料：

| ID | Entry Criterion | 必要內容 |
|---|---|---|
| G07-E01 | Controlled Baseline | 列明受控文件名稱、版本、狀態及本次審查基準 |
| G07-E02 | Evidence Classification | 各主張具備證據類型、證據狀態及支持範圍 |
| G07-E03 | Source-Unavailable Register | 記錄不可恢復來源、已完成的恢復工作、影響範圍及限制 |
| G07-E04 | Traceability Boundary | 區分已知映射、未映射及禁止推定的關係 |
| G07-E05 | Open Issues Register | 記錄未解事項、影響章節、必要性及阻塞程度 |
| G07-E06 | Review Scope | 明確指定 IN SCOPE、LIMITED SCOPE、BLOCKED、OUT OF SCOPE |
| G07-E07 | Review Criteria | 每個審查項目具備可判斷的條件及結果定義 |

七項入口資料必須已建立並可供審查。這不要求所有原始來源恢復，也不要求所有 BLOCKED 項目在啟動前解除。入口條件成立只代表可以啟動審查，不代表任何項目已通過。

## 6. Review Item Assessment Procedure

每個 Review Item 必須使用一致的七項紀錄：

1. **Claim：** 正在審查的治理主張及其識別碼。
2. **Source：** 來源類型、位置、可取得性及版本。
3. **Evidence：** 證據支持的內容、不支持的內容及證據狀態。
4. **Scope：** 適用範圍、排除範圍及必要性。
5. **Conflict：** 與 Core SPEC、Matrix、Provenance、已確認決策或其他要求的衝突。
6. **Gap：** 未解事項、影響範圍、依賴關係及阻塞判斷。
7. **Result：** 項目審查結果及理由。

不得因某一主張取得有限範圍 PASS，就推定同章其他主張通過。每一必要治理要求須可獨立辨識及追蹤。

## 7. Review Result Definitions

### 7.1 Item-level results

| Result | 定義 |
|---|---|
| PASS | 審查範圍內所有必要要求均有充分證據且符合 |
| PASS-WITH-OPEN-ISSUES | 審查範圍內必要要求均已符合；剩餘開放事項已界定且不影響必要要求 |
| BLOCKED | 缺少必要資訊，無法判斷符合性 |
| FAIL | 有充分證據證明必要要求不符合 |
| NOT REVIEWED | 尚未進行正式審查 |

### 7.2 Overall GATE-07 results

| Result | 定義 |
|---|---|
| PASS | 全部必要治理要求均已審查並通過，沒有未解的必要阻塞 |
| PASS-WITH-OPEN-ISSUES | 全部必要治理要求均已審查並通過；剩餘問題已界定且不影響任何必要要求 |
| BLOCKED | 任一必要治理要求仍為 BLOCKED 或 NOT REVIEWED，因而無法完成整體判定 |
| FAIL | 有充分證據證明至少一項必要治理要求不符合 |
| NOT REVIEWED | 尚未完成足以形成整體審查判定的工作 |

PASS-WITH-OPEN-ISSUES 不得用來容納仍 BLOCKED 或 NOT REVIEWED 的必要治理要求。若同時存在已確認 FAIL 與 BLOCKED，應記錄 FAIL 及其他阻塞；整體結果不得標示為通過。

## 8. Overall Gate Decision Rules

1. 先判斷每項必要治理要求，再彙總整體結果。
2. 必要治理要求的集合須由 Core SPEC 範圍、已確認的治理要求及審查範圍建立；不得因來源缺失而縮小集合。
3. 任一必要項目 BLOCKED 或 NOT REVIEWED，整體不得 PASS 或 PASS-WITH-OPEN-ISSUES。
4. 任一必要項目 FAIL，整體不得 PASS 或 PASS-WITH-OPEN-ISSUES。
5. 非必要且不影響必要要求的開放事項，得在已界定的情況下列入 PASS-WITH-OPEN-ISSUES。
6. SOURCE-UNAVAILABLE 本身不自動決定整體結果；須評估其對必要治理要求的影響。若必要內容仍未知且無法判斷，該必要項目保持 BLOCKED。

## 9. Mandatory Governance Requirements

必要治理要求不得因下列原因被取消、降級或排除：
- 原始來源不可恢復；
- 歷史摘要不足；
- 審查時間或資源限制；
- 同章其他項目已通過；
- 後續工程方案看似能補足缺口；
- 為取得整體 PASS 而重新定義審查範圍。

必要性如需變更，必須有明確、可追溯且經適當治理程序確認的依據；不得由審查執行者自行豁免。

## 10. Source-Unavailable Handling

### 10.1 Required record

每個 SOURCE-UNAVAILABLE 項目至少記錄：來源識別、原預期內容、已執行的來源恢復工作及結論、可用替代證據、未恢復內容、影響章節、必要性、可審查範圍及禁止推論事項。

### 10.2 Review treatment

- 可以審查來源不可恢復的事實、已知證據邊界及其治理處理方式。
- 不可以確認未恢復的實質內容。
- 不得將 UNKNOWN、UNVERIFIED、SUMMARY-TRACEABLE 或 INFERENCE 升格為 CONFIRMED 或 ORIGINAL-DECISION。
- 若缺失內容是判斷必要要求符合性的前提，該項目保持 BLOCKED。
- 若影響可清楚界定，其他有證據支持的必要要求可獨立進行審查。

## 11. Open Issues & Blocker Management

每項 Open Issue 應記錄 ID、描述、證據狀態、影響章節、必要性、阻塞範圍、負責處理階段及解除條件。文件校正工作結案不代表底層來源缺口、治理審查或工程待決事項自動結案。

## 12. Approval Boundary & Gate Separation

- Governance Understanding Review PASS 不等於正式 GATE-07 PASS。
- GATE-07 PASS 不等於 Engineering Approval 或 GATE-08 PASS。
- GATE-08 PASS 不等於 SPEC Approval 或 GATE-09 核准。
- GATE-09 核准不等於 GATE-10 Implementation Authorization。
- 本文件及其審查程序不授權程式碼、Runner、PoC、測試、Git、Migration、部署或任何實作。

## 13. Review Records & Change History

正式審查紀錄須保留審查基準版本、Review Item ID、審查者、日期、證據引用、七項檢查內容、項目結果、整體結果、Open Issues、異議及修訂歷史。審查程序變更須保留版本與變更理由，不得覆寫歷史審查紀錄。

## Appendix A｜Confirmed Governance Basis

- OI-19：原始來源不可恢復不自動阻止整體 Governance Review；UNKNOWN 不得升格為 CONFIRMED。使用者已明確確認。
- OI-20：GATE-07 Review Scope 設計已由使用者確認。
- OI-27：GATE-07 Review Rules v0.1 已由使用者確認，作為後續正式審查治理規則基礎。

本附錄記錄目前工作階段的治理確認，不宣稱恢復任何原始 P0-1 RP／G／E 決策。

---

**文件狀態：REVIEW DRAFT — NOT APPROVED**  
**版本：v0.1**  
**GATE-07：NOT STARTED**
