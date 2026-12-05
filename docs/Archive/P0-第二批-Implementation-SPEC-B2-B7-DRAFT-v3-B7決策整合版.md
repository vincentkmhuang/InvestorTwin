# P0 第二批 Implementation SPEC｜B2–B7（DRAFT v3）

- 文件狀態：DRAFT v3 — 待人工審查
- 日期：2026-11-01
- 基礎文件：`P0-第二批-Implementation-SPEC-B2-B7-DRAFT-v2-盤點整合修訂版.md`
- B7 決策依據：`P0-第二批-B7-人工決策紀錄-FINAL.md`
- 本文件不是實作授權。

## 1. v3 修訂說明

本版在 v2 盤點整合規格基礎上，納入使用者已確認的 B7 第一輪 12 項決策。B2–B6 的人工決策、Cursor 盤點證據及待確認事項仍以 v2 原文為準；本版不自行更改 B2–B6。

## 2. B7 共用狀態語意

| 狀態 | 語意 |
|---|---|
| PASS | 本次正式 Run 中，該項正常執行且通過 |
| FAIL | 有明確失敗證據 |
| INCOMPLETE | Child 執行未完成，或未產生正式 verdict |
| SKIPPED_INCOMPLETE | 因資料不足、無效報告或必要驗證未完成而略過 |
| WAIVED | 符合 B2／B4 條件的特定 check item waiver |
| SKIPPED | 以符合 B5／B6 完整 contract 的有效舊報告暫代本次預期 rerun |
| PLANNED | 原本就不預期執行 |

實際 enum 字串、schema 欄位仍待工程審查。不得將 WAIVED、SKIPPED、PLANNED 改寫為 PASS。

## 3. B7 Parent status 與 execution completeness

### 3.1 Parent status

只依本次正式 Run 的逐項結果彙整：

1. 至少一個 FAIL → Parent status = FAIL。
2. 沒有 FAIL，但至少一個 INCOMPLETE 或 SKIPPED_INCOMPLETE → Parent status = INCOMPLETE。
3. 沒有 FAIL、INCOMPLETE、SKIPPED_INCOMPLETE，且其餘項目均為 PASS、合格 WAIVED、有效舊報告 SKIPPED 或合法 PLANNED → Parent status = PASS。
4. FAIL 優先於 INCOMPLETE；兩者仍須分別保存。
5. WAIVED、SKIPPED、PLANNED 不得覆蓋 FAIL 或 INCOMPLETE。
6. 若所有項目均為合格 WAIVED、有效 SKIPPED、PLANNED，實際 PASS 數量為 0，Parent 仍可 PASS；必須揭露實際 PASS count = 0。

### 3.2 Execution completeness

1. 本次 Run 有任何 Child INCOMPLETE 或 SKIPPED_INCOMPLETE → execution completeness = INCOMPLETE。
2. 沒有上述未完成項目，且所有預期項目均有正式結果（包括合法 PLANNED、合格 WAIVED、有效舊報告 SKIPPED）→ COMPLETE。
3. FAIL 本身不代表執行不完整。所有預期項目均已完成並產生正式結果時，可同時為 Parent FAIL + COMPLETE。
4. Parent status 與 execution completeness 是兩個獨立維度。
5. 空集合預設 INCOMPLETE；只有明確規格事先允許空集合，才可另行判定。不得因沒有結果而隱含 PASS。

### 3.3 B7 truth table

| 本次正式 Run 逐項結果 | Parent status | Execution completeness | Exit Code |
|---|---|---|---:|
| 全部 PASS | PASS | COMPLETE | 0 |
| FAIL + PASS，所有預期項目已完成 | FAIL | COMPLETE | 非 0 |
| FAIL + INCOMPLETE | FAIL | INCOMPLETE | 非 0 |
| PASS + INCOMPLETE，無 FAIL | INCOMPLETE | INCOMPLETE | 非 0 |
| PASS + 合格 WAIVED | PASS | COMPLETE | 0 |
| PASS + 有效舊報告 SKIPPED | PASS | COMPLETE | 0 |
| PASS + SKIPPED_INCOMPLETE，無 FAIL | INCOMPLETE | INCOMPLETE | 非 0 |
| FAIL + SKIPPED_INCOMPLETE | FAIL | INCOMPLETE | 非 0 |
| PASS + PLANNED | PASS | COMPLETE | 0 |
| PASS + WAIVED + SKIPPED + PLANNED | PASS | COMPLETE | 0 |
| 只有合格 WAIVED／有效 SKIPPED／PLANNED，實際 PASS=0 | PASS | COMPLETE | 0 |
| FAIL + INCOMPLETE + WAIVED + SKIPPED + PLANNED + PASS | FAIL | INCOMPLETE | 非 0 |
| 空集合，未明確允許 | INCOMPLETE | INCOMPLETE | 非 0 |

以上為已確認代表性情境；未列組合依 3.1、3.2 通用規則判定。

## 4. B7 Exit Code

- Parent PASS 且 completeness COMPLETE → 0。
- Parent FAIL → 非 0。
- Parent INCOMPLETE → 非 0。
- 空集合且未明確允許 → 非 0。
- Exit Code 不取代 Parent status、completeness 或逐項結果。

## 5. B7 統計揭露

本次 Run 至少分別揭露：實際 PASS、FAIL、INCOMPLETE、SKIPPED_INCOMPLETE、WAIVED、有效舊報告 SKIPPED、PLANNED 數量、預期項目數、本次產生正式結果的項目數。不得將 WAIVED、SKIPPED、PLANNED 計入實際 PASS。若 Parent=PASS 但實際 PASS count=0，必須明確顯示。

## 6. B7 Run history

1. Ledger 保留所有 Run 的歷史逐項結果。
2. 新 Run 不覆蓋或刪除舊 Run 的結果。
3. Parent 只彙整本次正式 Run 所屬的 Child 結果。
4. 舊 Run 的 FAIL 不自動限制新 Run 的 Parent status。
5. 每筆結果必須能歸屬 Run ID、Child identity、執行時間。
6. 不得將不同 Run 的 Child 結果混入同一 Parent 彙整。

Run ID 格式、產生方式、唯一性、Child identity、時間欄位及 Ledger schema 尚未定案。

## 7. B7 空集合

空集合預設 Parent INCOMPLETE、completeness INCOMPLETE、Exit Code 非 0。只有 SPEC 明確宣告允許空集合的 Suite 才可例外。允許空集合的宣告方式及結果尚待工程規格定義與人工審查。

## 8. B7 與 B2–B6 的連動

- B2/B4 確保 WAIVED 只出現在合格 Fed check item，且不隱藏其他 FAIL。
- B3 正確產生 Child INCOMPLETE，並保存 child-level verdict。
- B5/B6 區分有效舊報告 SKIPPED 與 SKIPPED_INCOMPLETE。
- B7 不得自行重新解釋或放寬上述狀態資格。

## 9. B7 最低驗收案例

1. 全部 PASS → Parent PASS／COMPLETE／Exit 0。
2. FAIL + PASS，所有預期項目完成 → Parent FAIL／COMPLETE／Exit 非 0。
3. FAIL + INCOMPLETE → Parent FAIL／INCOMPLETE／Exit 非 0。
4. PASS + INCOMPLETE → Parent INCOMPLETE／INCOMPLETE／Exit 非 0。
5. PASS + 合格 WAIVED → Parent PASS／COMPLETE；WAIVED 獨立保存。
6. PASS + 有效舊報告 SKIPPED → Parent PASS／COMPLETE；SKIPPED 獨立保存並可追溯報告。
7. PASS + SKIPPED_INCOMPLETE → Parent INCOMPLETE／INCOMPLETE／Exit 非 0。
8. FAIL + SKIPPED_INCOMPLETE → Parent FAIL／INCOMPLETE／Exit 非 0。
9. PASS + PLANNED → Parent PASS／COMPLETE；PLANNED 保留原因。
10. WAIVED + SKIPPED + PLANNED，實際 PASS=0 → Parent PASS／COMPLETE，並顯示 PASS count=0。
11. FAIL + INCOMPLETE + WAIVED + SKIPPED + PLANNED + PASS → Parent FAIL／INCOMPLETE；所有狀態與數量保留。
12. 空集合且未明確允許 → Parent INCOMPLETE／INCOMPLETE／Exit 非 0。
13. 明確允許空集合 → 依該 Suite 明確 contract 判定，不可由通用預設猜測。
14. Run 001 Child A FAIL、Run 002 Child A PASS → 兩筆歷史均保留；Run 002 Parent 只依 Run 002 彙整。
15. 舊 Run 的 FAIL 不得污染新 Run 的 Parent。
16. Parent PASS 且實際 PASS=0 → 必須揭露 PASS count=0，不得把 WAIVED／SKIPPED／PLANNED 計入 PASS。

## 10. 尚待人工／工程審查

1. 正式 enum 字串與狀態序列化格式。
2. Parent status、execution completeness、Exit Code 的正式 schema 欄位。
3. Run ID 產生與唯一性。
4. Child identity 與同一 Run 內去重規則。
5. 明確允許空集合的 Suite registry／contract。
6. 歷史 Ledger schema 相容及遷移策略。
7. repo 外 harness 如何讀取新增的 Parent status 與 completeness。
8. 舊版 verdict line 是否需保持不變及如何映射新欄位。

## 11. B2–B6 基礎規格沿用說明

B2–B6 的人工決策、Cursor 盤點 FACT／GAP／CONFLICT／UNKNOWN、Fed tail 清單、report_contract 缺口、P2-055 extra 路徑、P2-065 UNKNOWN、repo 外 harness 相容性等，仍以 `P0-第二批-Implementation-SPEC-B2-B7-DRAFT-v2-盤點整合修訂版.md` 為基礎文件。

本 v3 是 v2 的 B7 決策增補版，不應刪除 v2 中任何 B2–B6 待確認事項或證據索引。若要形成單一完整文件，後續須合併 v2 全文與本版 B7 章節，並核對章節編號及重複內容。

## 12. 授權邊界

本文件仍為 DRAFT v3。未取得使用者明確授權前，不得修改程式碼、Ledger、正式資料、Morning Brief、handoff、calendar、report；不得執行整合或寫入性測試；不得 stage、commit、push、deploy；不得 reset、stash、clean、覆蓋既有 dirty work；不得修改 repo 外 harness。
