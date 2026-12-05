# P0 第二批｜B7 人工決策紀錄 FINAL

- 狀態：B7 第一輪人工決策完成
- 日期：2026-11-01
- 範圍：Parent aggregation、execution completeness、Exit Code、Run history
- 本文件定義行為語意；不代表 Ledger JSON schema、enum 字串、API 或程式修改已獲核准。

## 1. 核心分層

Parent 必須分開保存：
1. `Parent status`：反映本次正式 Run 已確認的結果。
2. `Execution completeness`：反映本次正式 Run 是否完整執行及驗證。

兩者不可合併，也不可互相覆蓋。

## 2. Parent status 判定

只依本次正式 Run 的逐項結果彙整：

1. 至少一個明確 `FAIL` → Parent status = `FAIL`。
2. 沒有 `FAIL`，但有 `INCOMPLETE` 或 `SKIPPED_INCOMPLETE` → Parent status = `INCOMPLETE`。
3. 沒有上述三種狀態，其餘項目均為 `PASS`、合格 `WAIVED`、有效舊報告 `SKIPPED` 或合法 `PLANNED` → Parent status = `PASS`。
4. `WAIVED`、`SKIPPED`、`PLANNED` 不得改寫成 `PASS`；逐項狀態必須保留。
5. 只有合格 `WAIVED`、有效 `SKIPPED`、`PLANNED`，沒有任何實際 `PASS` 時，Parent 仍可為 `PASS`，但必須揭露實際 PASS 數量為 0。
6. 不合格 waiver 或無效舊報告不得套用 PASS 規則。

## 3. Execution completeness

1. 本次 Run 有任何 Child `INCOMPLETE` 或 `SKIPPED_INCOMPLETE` → `INCOMPLETE`。
2. 沒有上述未完成項目，且所有預期項目均有正式結果（包括合法 `PLANNED`、合格 `WAIVED`、有效舊報告 `SKIPPED`）→ `COMPLETE`。
3. `FAIL` 本身不代表執行不完整。若所有預期項目均已完成並產生正式結果，即使有 FAIL，completeness 仍可為 `COMPLETE`。
4. 因此允許 `FAIL + COMPLETE` 及 `FAIL + INCOMPLETE`。
5. 空集合預設 `INCOMPLETE`。只有明確規格事先允許空集合時，才可另行判定；不得因沒有結果而隱含 PASS。

## 4. 已確認情境

| 本次 Run 逐項結果 | Parent status | Completeness | Exit Code |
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

## 5. 狀態不得混淆

- `FAIL`：有明確失敗證據。
- `INCOMPLETE`：Child 執行未完成，例如 timeout、crash、中斷或未產生正式 verdict。
- `SKIPPED_INCOMPLETE`：資料不足、報告無效或必要驗證未完成；不可視為成功。
- `WAIVED`：僅限符合 B2／B4 規則的特定 check item。
- `SKIPPED`：僅指以符合 B5／B6 完整 contract 的有效舊報告暫代本次預期 rerun。
- `PLANNED`：原本就不預期執行。
- 原本預期執行卻沒有執行，不得事後改成 PLANNED；依 B7 path coverage 規則應為 FAIL。
- WAIVED、SKIPPED、PLANNED 可以與 Parent PASS 並存，但自身狀態不得改寫。

## 6. Exit Code

- Parent PASS 且 completeness COMPLETE：0。
- Parent FAIL：非 0。
- Parent INCOMPLETE：非 0。
- 空集合且未明確允許：非 0。
- Exit Code 不取代 Parent status、completeness 或逐項狀態。

## 7. 統計揭露

至少分別呈現本次正式 Run 的：
- 實際 PASS 數量；
- FAIL、INCOMPLETE、SKIPPED_INCOMPLETE 數量；
- WAIVED、有效舊報告 SKIPPED、PLANNED 數量；
- 預期項目數與本次產生正式結果的項目數。

WAIVED、SKIPPED、PLANNED 不得計入實際 PASS。若 Parent=PASS 但實際 PASS=0，必須明確揭露。

## 8. Run history

1. Ledger 保留每次 Run 的歷史結果。
2. 新 Run 不覆蓋或刪除舊 Run 的逐項紀錄。
3. Parent 只彙整本次正式 Run 所屬的 Child 結果。
4. 舊 Run 的 FAIL 不自動限制新 Run 的 Parent status。
5. 每筆結果必須可歸屬 Run ID、Child identity、執行時間。
6. 不得將不同 Run 的 Child 結果混入同一 Parent 彙整。

## 9. 尚未定案的工程細節

Ledger JSON 欄位、型別、schema version、Run ID 格式及產生方式、Child identity 唯一性、空集合允許方式、舊 Ledger 遷移、API／`record()` 介面，均尚未定案，不得由實作者自行推定。

## 10. 授權邊界

本文件只記錄人工決策。未經使用者明確授權，不得修改程式碼、Ledger、正式資料、測試、Git 狀態或 repo 外 harness。
