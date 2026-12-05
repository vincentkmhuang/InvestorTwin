# P0 第二批 B2／B3 Implementation SPEC v5
## 人工決策整合版（規格草案）

版本：v5  
依據：v4、B2～B7 已確認決策、F-1～F-8 已確認決策、Cursor 第二輪唯讀審查、H-1～H-4 人工決策  
狀態：規格整理稿；尚未授權程式實作

---

## 0. 本版目的與變更原則

v5 的目的不是推翻 v4，而是補上第二輪審查揭露的實作缺口，讓 Run／Child／Check Event／Waiver 的資料模型可以在現有多層 Runner 呼叫鏈中被完整產生、傳遞、保存及彙總。

本版遵守以下原則：

1. 不覆蓋或刪除既有工作成果；不清理 Git dirty state。
2. 不以 stdout 的有限長度輸出作為跨層傳遞完整 Check Event 的唯一方式。
3. 不因重試成功而抹除先前已確認的 FAIL。
4. WAIVED 只適用於符合條件的特定 Fed Check Event，不得把整個 Child 或 Suite 改成 WAIVED。
5. `PLANNED`、`NOT_STARTED`、`SKIPPED`、`SKIPPED_INCOMPLETE`、`INCOMPLETE` 必須是不同的結構化狀態。
6. 歷史紀錄採 append-only；每一筆紀錄必須可追溯到 Run、Child 或 Check Event。
7. 本規格的定案不等於授權 Cursor 修改程式、執行測試或進行 Git 操作。

## 1. 本次新增且已確認的 H-1～H-4 決策

### H-1｜改造範圍：接受

允許修改 P2-026、P2-027、P2-029，以及為了讓事件完整傳遞所必要的中間層 Runner／bootstrap／collect 程式，例如審查中提及的 P2-035、P2-036、P2-040 等。

範圍判斷原則：

- 不只修改最上層 Runner；若中間層會截斷、丟失或未傳遞事件資料，必須納入必要改造。
- `parentRunId` 定義仍指向直接父層 Run，不得改成最近一個已改造的祖先 Run。
- `rootRunId` 指向整個執行鏈最上層的 Root Run。
- 若中間層尚未建立 Run，應補足 Run 關係及事件傳遞機制，不得扭曲 parent/root 的語意。
- 改造只限於實現本規格所必要的呼叫鏈，不得藉機擴大到無關 Runner 或專案模組。

### H-2｜事件儲存：接受

採用外部 append-only 事件紀錄。stdout 不再是完整 Check Event 的唯一傳遞管道。

要求：

- 每個 Check Event 必須在產生時寫入外部紀錄，並可被其所屬 Run 的彙總流程讀取。
- 多層子程序必須能將事件寫入正確的 Run／事件紀錄範圍。
- 事件紀錄不得因程序正常結束、timeout、crash、interruption 或重試而被覆寫或整批刪除。
- 同一事件不得因重複讀取或彙總而重複計數；需有穩定且唯一的 `checkEventId`。
- stdout 可保留簡短摘要或定位資訊，但不得以截取最後 N 個字元的方式取代完整事件資料。
- 外部紀錄的實際格式、路徑配置、鎖定／併發策略、原子寫入方式、清理與封存政策，列為 v5 尚待完成的工程設計，不在本次決策中自行假定。

### H-3｜重試彙總：接受

每次重試都是獨立事件。第一次 FAIL 必須保留；後續重試 PASS 不得覆蓋第一次 FAIL。

- 第一次執行：建立獨立 Check Event，例如 `checkEventId=E1`，status=FAIL。
- 重試：建立新的 Check Event，例如 `checkEventId=E2`，status=PASS。
- 同一 `checkName` 可以相同，但每次事件的 `checkEventId` 必須不同。
- 依既定 B7 規則，只要目前正式 Run 中存在有效 FAIL，Run 的 `overallStatus` 就是 FAIL。
- 重試 PASS 必須保留，作為後續診斷資訊；但不得把 Run 從 FAIL 改成 PASS。
- 不得把多次執行合併成一筆只保留最後狀態的紀錄。

### H-4｜HTTP 狀態：接受

修改正式資料收集程式，使 HTTP 狀態碼成為結構化事件資料，而非只存在錯誤訊息文字中。

- HTTP 404 與 410 均屬於 B4 所定義的 Fed 資源確認不可用狀態。
- 其他 HTTP 狀態、DNS failure、timeout、連線錯誤及例外，不能推定為 Fed 資源不可用；應依 B4 規則記錄為 UNKNOWN／SKIPPED_INCOMPLETE。
- 每一個 Fed Probe 必須記錄其實際 Probe URL，並確認 URL 確實屬於該次檢查的 Fed 資源。
- 404／410、Probe URL、原始輸出 tail marker 必須屬於同一個具體 Check Event，不得跨事件借用。
- 原始 Fed 檢查輸出指定 tail 範圍內，仍須包含 `press_all.xml` 或 `federalreserve.gov` marker，才可能符合 waiver 條件。
- Fed waiver 只作用於該 Fed Check Event；同一 Child／Suite 的非 Fed FAIL 必須保留。
- 若 Probe 顯示資源可用，原始 Fed FAIL 不得因此被解除。
- 各 Runner 保留現有 tail 長度，不統一改成同一數值；必須明確記錄使用的 tail 長度及原始輸出來源。

---

## 2. 四層資料模型

### 2.1 Run

Run 是一次正式的頂層執行單位，包含其直接／間接子 Run、Child Items、Direct Check Events、Waiver Events 與最終彙總。

必要欄位：

- `runId`
- `parentRunId`：直接父層 Run；Root Run 為 null
- `rootRunId`：整個執行鏈最上層 Run
- `startedAt`
- `completedAt`：尚未完成時為 null
- `triggerType`：MANUAL／SCHEDULED／AUTOMATED
- `environment`：作業系統及版本
- `pythonVersion`
- `workingDirectory`
- `runnerVersion`
- `overallStatus`
- `executionCompleteness`
- `exitCode`
- `stopReason`：NORMAL_COMPLETION／TIMEOUT／CRASH／INTERRUPTED／UNKNOWN
- `stoppedAtChildId`：若可識別則填入，否則 null

`parentRunId` 與 `rootRunId` 的空值／缺失規則仍需在 v5 工程設計中補明；不得以猜測補值。

### 2.2 Child Item

一個子程序執行 = 一筆 Child Item。Child 表示該子程序整體執行狀態；一個 Child 可包含多個 Check Events。

必要欄位：

- `runId`
- `childId`
- `sequence`
- `childName` 或可辨識的子程序識別資訊
- `startedAt`
- `completedAt`：尚未完成時為 null
- `exitCode`：程序尚未結束時為 null
- `status`
- `reason`
- `evidence`
- `runnerVersion`
- `childVersion`
- `rawOutput` 或可追溯的原始輸出位置

一個 subprocess execution 對應一個 Child Item。不得因同一子程序內有多個檢查，就建立多筆 Child；也不得把多個子程序合併成一筆 Child。

### 2.3 Check Event

Check Event 是最小、可獨立判定的檢查單位。一個 Child 可包含多個 Check Events。Runner 自己執行的直接檢查，則直接掛在 Run，不建立虛構 Child。

必要欄位：

- `runId`
- `childId`：Direct Check Event 可為 null
- `checkEventId`：每次實際檢查事件唯一；重試必須建立新 ID
- `checkName`
- `checkType`
- `source`
- `startedAt`
- `completedAt`：尚未完成時為 null
- `status`
- `reason`
- `evidence`
- `exitCode`：若該事件有對應程序 exit code，則記錄；否則依欄位契約明確表示不適用
- `rawOutput` 或可追溯的原始輸出位置
- `runnerVersion`
- `childVersion`：Direct Check Event 可依契約表示不適用

Fed 事件另須記錄 Probe URL、Probe HTTP status、marker 檢查範圍／結果及其原始輸出來源，確保 waiver 可追溯至同一事件。

### 2.4 Waiver Event

Waiver 是獨立紀錄，不是覆蓋原始 Check Event 的狀態。

至少保留：

- 對應的 `runId`
- 對應的 `checkEventId`
- waiver 原因與規則
- Probe URL、HTTP status
- marker 證據及原始輸出 tail 範圍
- waiver 判定時間及判定來源

原始 FAIL 必須保留。若符合 B4，只能額外建立對應的 WAIVED 紀錄／判定，不得把整個 Child 或 Suite 改成 WAIVED。

---

## 3. Check Event 的產生與跨層傳遞

### 3.1 stdout 的角色

- stdout 不得作為完整 Check Event 的唯一傳遞方式。
- 不得依賴 stdout 最後一行 verdict 或最後 N 個字元來重建完整事件。
- stdout 可輸出摘要、事件 ID、外部紀錄位置或除錯訊息。
- 各層 Runner／bootstrap／collect 必須能讀取或寫入同一執行鏈可識別的外部事件紀錄。

### 3.2 外部事件紀錄設計（待工程定案）

v5 必須在實作前明確選定並記錄：

1. 儲存格式：例如 JSONL 或其他可 append 的結構化格式。
2. 路徑配置：如何以 `rootRunId`／`runId` 區分不同執行。
3. 子程序取得寫入位置的方式：由環境變數、明確參數或其他機制傳遞。
4. 多程序併發寫入的安全策略。
5. 單筆事件寫入的原子性及損毀復原策略。
6. 重複事件的識別與去重原則。
7. Run 結束後的封存、保留及清理政策。
8. timeout／crash／interruption 時如何保留已寫入紀錄，並將未完成事件標為 INCOMPLETE。
9. 測試隔離方式：測試事件資料不得混入正式報告或正式 Run 紀錄。

以上是設計要求，不代表已選定 JSONL、特定路徑或特定鎖定技術。

---

## 4. 狀態與彙總規則

### 4.1 狀態必須分開保存

不得把以下狀態混為一談：

- `PASS`
- `FAIL`
- `WAIVED`
- `PLANNED`
- `NOT_STARTED`
- `SKIPPED`
- `SKIPPED_INCOMPLETE`
- `INCOMPLETE`

其中 `PLANNED` 與 `NOT_STARTED` 的區別：

- `PLANNED`：原本就不預期本次執行。
- `NOT_STARTED`：原本預期本次執行，但截至 Run 結束時尚未開始。
- 預期執行卻未執行，不得重新標記為 PLANNED。

### 4.2 B7 exit code 與狀態規則

| 狀態／條件 | Run 結果 | Exit code |
|---|---|---:|
| PASS | PASS | 0 |
| FAIL | FAIL | 非 0 |
| PLANNED（原本不預期執行） | 不單獨造成失敗 | 0 |
| SKIPPED（符合 B5／B6 的有效舊報告替代） | 不單獨造成失敗；不得當成 PASS | 0 |
| SKIPPED_INCOMPLETE | INCOMPLETE（若同時有 FAIL，overallStatus 仍為 FAIL） | 非 0 |
| INCOMPLETE | INCOMPLETE（若同時有 FAIL，overallStatus 仍為 FAIL） | 非 0 |
| NOT_STARTED（原本預期執行但未開始） | 不得視為 PASS；依正式 Run 完整性規則判為 INCOMPLETE | 非 0 |

### 4.3 已確認的 B7 組合情境

1. FAIL + INCOMPLETE：overallStatus=FAIL；executionCompleteness=INCOMPLETE；exit nonzero。
2. 無 FAIL，但 Child INCOMPLETE：overallStatus=INCOMPLETE；completeness=INCOMPLETE；exit nonzero。
3. PASS + 有效 WAIVED：overallStatus=PASS；completeness=COMPLETE；exit 0；WAIVED 仍明確保留。
4. PASS + 有效舊報告 SKIPPED：overallStatus=PASS；completeness=COMPLETE；exit 0；保留 SKIPPED、來源報告、日期及 contract 驗證，不得稱為本次測試 PASS。
5. PASS + SKIPPED_INCOMPLETE：overallStatus=INCOMPLETE；completeness=INCOMPLETE；exit nonzero。
6. FAIL + SKIPPED_INCOMPLETE：overallStatus=FAIL；completeness=INCOMPLETE；exit nonzero；兩者都保留。
7. PASS + PLANNED：overallStatus=PASS；completeness=COMPLETE；exit 0；保留 PLANNED 原因。
8. PASS + WAIVED + SKIPPED + PLANNED：overallStatus=PASS；completeness=COMPLETE；exit 0；保留各自狀態。
9. 只有有效 WAIVED、有效 SKIPPED、PLANNED，沒有實際 PASS：overallStatus=PASS；completeness=COMPLETE；exit 0，但必須揭露實際 PASS 數量為 0。
10. FAIL、INCOMPLETE、WAIVED、SKIPPED、PLANNED、PASS 混合：overallStatus=FAIL；completeness=INCOMPLETE；exit nonzero；所有狀態都保留。
11. `childItems` 為空：預設 overallStatus=INCOMPLETE、completeness=INCOMPLETE、exit nonzero。只有明確定義並授權的 empty-set exception 才能例外。
12. Run history 保留所有 Run；Parent 只彙總目前正式 Run；較新的 PASS 不覆蓋舊 Run 的 FAIL，舊 Run 的 FAIL 也不限制新 Run。所有結果必須可依 Run ID 及 Child／Check Event 身分追溯。

### 4.4 Child 與 Run 完整性分層

- Child verdict 與 Run execution completeness 分開記錄。
- Child A=FAIL、Child B=PASS、Child C=INCOMPLETE，則 A=FAIL、B=PASS、C=INCOMPLETE；Run 的 executionCompleteness=INCOMPLETE，overallStatus=FAIL。
- Run 層級 INCOMPLETE 不得覆蓋已確認的 Child FAIL。
- Child FAIL 也不得讓未完成的 Run 看起來已完整執行。

---

## 5. B2／B3／B4 規則

### B2｜FAIL 與 WAIVED

1. Child suite 已有明確 FAIL，Parent 不得把整個 Child suite 改成 WAIVED。
2. Fed waiver 只適用符合條件的 Fed Check Event。
3. 非 Fed FAIL 必須保留。
4. Fed 外部資料源 outage 本身不足以 waiver 整個 suite。
5. Waiver 必須是獨立、可追溯的紀錄，不可取代原始 FAIL。

### B3｜未完成執行

1. Child suite timeout、crash、interruption，或在正式 verdict 前停止時，不得將 stdout 中嵌入的 verdict summary 當成最終結果。
2. 記錄 INCOMPLETE、停止原因、Child exit code、原始輸出及已完成的 Check Events。
3. 只有正常完成且存在有效正式 Ledger verdict，才可視為最終 verdict。
4. INCOMPLETE 不是 FAIL，但不能視為 PASS；明確 FAIL 不得被抹除。
5. 未開始的 Child 與原本不預期執行的 Child 必須分別記錄 NOT_STARTED 與 PLANNED。

### B4｜Fed waiver

waiver 必須同時符合：

1. Probe HTTP status 為 404 或 410。
2. 同一 Fed Check Event 的原始輸出指定 tail 範圍內包含 `press_all.xml` 或 `federalreserve.gov`。
3. Probe URL 確認屬於該事件所檢查的 Fed 資源。
4. 原始失敗、Probe 結果及 marker 可追溯至同一事件。
5. 非 Fed failures 保持 FAIL。
6. Probe UNKNOWN（HTTP 500、DNS failure、timeout、其他 exception 等）不得 waiver；Fed check item 記錄為 SKIPPED_INCOMPLETE。
7. 若 Probe 顯示資源可用，原始 Fed FAIL 保持 FAIL。
8. 404／410 例外必須與其他 HTTPError／exception 分開處理。
9. 保留各 Runner 原有 tail 長度；不得為了方便而統一 tail。
10. marker 必須從原始輸出指定 tail 範圍判斷，不得用無法追溯的重新格式化摘要代替。

---

## 6. B5／B6 正式報告契約

### B5｜報告日期

- 僅適用於明確註冊的正式報告類型，不適用於一般測試輸出、暫存 JSON、fixture 或中間產物。
- 以 `report_contract` 集中定義正式報告類型、必填欄位、結構及有效性規則。
- 以報告內的 `briefDate` 作為主要日期；不得使用檔案 mtime fallback。
- 時區採 `Asia/Taipei`。
- 以日曆日期比較，不比較時間。
- 今天至 14 個日曆日前（含第 14 天）有效；超過 14 天為 expired。
- 未來日期、缺少 briefDate、格式錯誤、結構無效，均為 SKIPPED_INCOMPLETE。
- 例：2026-11-01 當日，2026-10-18 有效；2026-10-17 過期。

### B6｜舊報告替代

- 原本預期執行，但以有效舊報告替代本次執行：記錄 SKIPPED，不得記為 PASS。
- 原本不預期執行：維持 PLANNED。
- 舊報告必須符合：
  1. 已註冊的正式報告類型；
  2. 完整通過共享 `report_contract` 驗證；
  3. 所有必填欄位及型別／結構正確；
  4. `briefDate` 符合 B5 的 14 日 Asia/Taipei 有效期間。
- 任一條件不符合，記錄 SKIPPED_INCOMPLETE。
- 舊報告必須能追溯其來源 Run／產生資訊；歷史報告沒有 ID 時，不得假造 Run ID 或宣稱已完成追溯。

---

## 7. 欄位擁有層級與重複欄位治理

Cursor 指出部分欄位可能同時出現在 Check Event、Child 或 Run，例如 `exitCode`、`rawOutput`、`runnerVersion`、`childVersion`。

v5 必須建立欄位唯一擁有層級及複製規則：

- Run 層欄位描述整次 Run 的執行環境、觸發方式、開始／結束及整體結果。
- Child 層欄位描述單一子程序的執行狀態與輸出。
- Check Event 層欄位描述單一檢查事件的判定證據。
- 同一欄位若為了方便查詢而在多層重複保存，必須定義來源欄位、複製時點及一致性規則。
- 不得出現兩個層級都能獨立修改、卻沒有優先來源的同名欄位。
- 原始輸出可依資料量採 inline 或外部檔案參照，但必須保留可追溯位置及完整性驗證方式。

目前尚未定案每一欄位的唯一 owner；需在實作前完成欄位矩陣。

---

## 8. checkName 命名空間

- `checkName` 是檢查項目的穩定識別名稱，不等同 `checkEventId`。
- 同一檢查的重試可以使用相同 `checkName`，但必須使用不同 `checkEventId`。
- `checkName` 必須能區分資料來源、檢查目的或具體檢查項目，避免 NVIDIA／BLS 等不同來源事件因共用名稱或 marker 而混淆。
- v5 必須建立命名規則及既有名稱遷移對照表。
- `FED_PRESS_RELEASE` 是 v4 範例名稱；在命名規則正式定案前，不應假定它已是最終唯一命名。
- 需決定採全域唯一名稱，或採 namespace + name 的組合；未決定前，實作不得自行建立互不相容的命名方式。

---

## 9. 時間與時區

- 報告有效性日期判斷使用 `Asia/Taipei` 日曆日。
- Run／Child／Check Event 的時間戳需保留明確時區或採一致的標準時間格式，並在輸出中可判讀。
- UTC 儲存是否作為內部標準、顯示時轉換 Asia/Taipei，需在 v5 工程設計中明確定案。
- 不得混用無時區的 naive datetime，或把 UTC 日期直接當成台北日期進行 B5 判斷。

---

## 10. 相容性與歷史紀錄遷移

第二輪審查指出目前部分舊報告以檔案模式 `w` 覆寫，且歷史資料未必有 Run ID。

v5 必須定義：

1. 新格式啟用後，如何保留既有報告的「最新一份」讀取相容性。
2. append-only 歷史紀錄如何與舊報告檔案共存。
3. 沒有 Run ID 的舊報告是否只可作為 legacy input，而不可作為 B6 有效替代。
4. 若允許舊報告替代，必須如何記錄其 legacy provenance；不得補造不存在的歷史 Run ID。
5. 新舊格式轉換是否需要明確版本欄位及遷移工具。

在上述規則定案前，不得直接將舊報告當成符合新契約的正式歷史 Run。

---

## 11. 既有 verdict 格式相容性

- 目前 helper 透過既有 verdict line 格式解析結果。
- 遷移期間必須維持既有格式相容，避免新舊 Runner 混用造成上層解析失效。
- 新增結構化事件資料時，不得未經相容性設計就更改既有 verdict line 格式。
- 正式 verdict 必須與 stdout 摘要、debug 訊息、timeout 輸出區分。
- 測試須覆蓋新舊 Runner 混用、正常完成、timeout、crash 及中斷情境。

---

## 12. 第二輪審查指出的非本次範圍

依 Cursor 第二輪審查：

- K-9：OUT OF SCOPE，涉及 C1／C2 路徑覆蓋問題。
- K-10：OUT OF SCOPE，涉及 C 組本地 Fed 重試。

除非後續人工另行授權，不納入本次 v5 的改造範圍。

---

## 13. v5 尚待人工決策／工程定案清單

以下項目不可由 Cursor 自行推定。

### 13.1 外部事件儲存
- 儲存格式及版本欄位。
- 每個 Run 的事件檔案／目錄配置。
- 子程序取得事件儲存位置的傳遞方式。
- 多程序併發寫入及原子性。
- 事件紀錄封存、保留及清理政策。
- 損毀復原、重複寫入與去重策略。

### 13.2 欄位擁有層級
- 逐欄位指定唯一 owner：Run／Child／Check Event／Waiver。
- 定義必要複製欄位及來源優先順序。
- 定義 `exitCode` 對 Direct Check Event 的適用方式。
- 定義 `rawOutput` inline 或外部參照的規則。

### 13.3 NOT_STARTED
- 明確定義哪些預期 Child 必須在 Run 開始時建立清單。
- 定義未開始 Child 的 `startedAt`、`completedAt`、`exitCode`。
- 定義 Run 在 timeout／crash／interruption 時，如何區分 NOT_STARTED 與 INCOMPLETE。
- 確認 NOT_STARTED 對應的 overallStatus、executionCompleteness、exitCode。

### 13.4 checkName
- 全域唯一或 namespace + name。
- 命名格式、大小寫、版本及遷移規則。
- `FED_PRESS_RELEASE` 與現有 `record()` 名稱的對照。
- 如何避免不同來源共用名稱或 marker。

### 13.5 時間
- 內部儲存是否統一 UTC。
- `Asia/Taipei` 的轉換時點及 B5 日期計算方式。
- 所有時間欄位的序列化格式。

### 13.6 歷史報告
- 無 ID 的舊報告是否一律不可作為 B6 替代。
- 如何保留舊格式「最新一份」讀取介面。
- 新舊報告格式共存與遷移策略。

### 13.7 正式 Run 定義
- 「目前正式 Run」的選取依據。
- 同一時間多個 Run 的歸屬與彙總邊界。
- 子 Run 的結果如何回報父 Run，且不重複計數。

---

## 14. 實作前驗證關卡

在任何正式程式修改前，先完成隔離環境可行性驗證：

1. 驗證多層呼叫鏈是否能完整傳遞 `rootRunId`、`parentRunId`、`runId` 及外部事件紀錄位置。
2. 驗證 P2-026／027／029 的 Fed 檢查能產生結構化 Check Events。
3. 驗證中間層不再因 stdout tail 截斷而丟失事件。
4. 驗證同一 Run 中多個子程序、多個 Check Events 及重試事件可正確關聯。
5. 驗證 timeout／crash／interruption 後，已寫入事件仍保留，未完成事件標示正確。
6. 驗證原始輸出保真度，包含 Windows 中文輸出及 encoding 行為。
7. 驗證新舊 verdict 格式相容。
8. 驗證 B2／B3／B4／B7 的代表性情境。
9. 驗證正式報告契約與 B5／B6，不讓測試 fixture 或暫存 JSON 被誤判為正式報告。
10. 驗證所有測試均在隔離環境進行，不污染正式資料與既有工作目錄。

隔離驗證通過後，仍需人工確認改造範圍及整合步驟，才可進入正式 repo。

---

## 15. Cursor 工作限制與授權邊界

### 目前授權
- 可依本 SPEC 進行唯讀檢查、列出檔案與呼叫鏈、提出設計方案。
- 可產出欄位矩陣、事件儲存設計選項、測試案例及風險清單。

### 尚未授權
- 修改、新增、刪除、搬移或重新命名任何檔案。
- 執行測試或執行任何 Runner。
- 建立、覆寫或清理正式／暫存資料。
- Git stage、commit、push、reset、stash、clean 或其他會改變 Git 狀態的操作。
- 正式 repo 整合、部署或改變服務狀態。

### 必須遵守
- 保留現有 dirty state，不得 reset、stash、clean 或覆寫無關工作。
- repo 外 harness 僅能唯讀檢查；不得假定其內容可直接修改。
- 若 Shell 無法啟動或無法確認 Git 狀態，必須如實回報，不得宣稱已驗證。
- 每次工作需明確區分：已確認事實、推論、未知、建議及待人工決策。

---

## 16. 本版狀態摘要

### 已定案
- v4 已確認的 Run／Child／Check Event／Waiver 基本模型。
- B2～B7 規則及 12 個 B7 邊界情境。
- F-1～F-8 決策。
- H-1～H-4 決策。
- 外部 append-only 事件紀錄方向。
- stdout 不再作為完整事件唯一傳遞方式。
- 每次重試建立獨立 Check Event；先前 FAIL 不得被後續 PASS 覆蓋。
- HTTP 404／410 與其他 UNKNOWN 情況分開處理，Fed waiver 必須同事件可追溯。

### 尚待定案
- 外部事件儲存的具體技術設計。
- 欄位 owner 矩陣。
- NOT_STARTED 完整狀態與 exit code。
- checkName 命名空間。
- 時間戳內部儲存標準。
- 無 ID 歷史報告的 B6 相容政策。
- 正式 Run 選取及多 Run 彙總邊界。

### 專案狀態
本文件是規格整理稿，不是實作授權。完成尚待決策清單並經人工確認後，才可形成可執行的最終 Implementation SPEC。
