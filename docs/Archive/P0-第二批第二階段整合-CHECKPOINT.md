# P0 第二批第二階段整合 CHECKPOINT

- **狀態**：整合驗收通過；等待後續人工決策
- **驗收日期**：2026-10-31
- **正式 repo**：`C:\\InvestorTwin`
- **HEAD**：`6d364af7f9410ea5b580daff3d054d0323fed30d`
- **整合範圍**：僅兩個已核准檔案

## 1. 結論

P0 第二批第二階段整合已完成。本次僅將隔離副本中已驗收的兩個檔案覆蓋回正式 repo。整合後：

- 兩個檔案的 SHA-256 與第一階段驗收版本一致。
- 語法檢查通過；原有契約及三個 `regressions.check` 呼叫未改變。
- Harness **153/153 通過**。
- 七支 Runner 的逐項結果與第一階段驗收結果一致。
- 正式 repo 的 Git 狀態與整合前基準相同。
- 正式資料及其他程式檔案沒有額外變動。
- 沒有 stage、commit、push 或 deploy。

**本檢查點只確認本次核准的兩檔整合及驗收，不代表所有 P0 待決項目均已解決。**

## 2. 本次整合的兩個正式檔案

| 檔案 | 整合前 SHA-256 | 整合後 SHA-256 |
|---|---|---|
| `tests/regression_verdict.py` | `FAF75A2181528124C71735FC9A848C472A3531DA39365919D5374E465EC53FE` | `0865226359F4A6DDDD170D1328C76B54506E47D4FD6DD9794D8FA9C3652DC2B3` |
| `tests/p2-055-taiwan-query-quality.py` | `A3F5A2AA9CBEC640D4BA272B17B086218CF11929C839AF894EFC4BA02C8C124B` | `A4C08F636F2CCF91DAE0E00651636C071EB5B3054EBE8213CB60A77C37246A66` |

- 覆蓋後 SHA-256 與隔離副本已驗收來源一致。
- 換行格式維持 LF，沒有 BOM。
- 原始版本已另行備份，可用 SHA-256 核對。

## 3. 測試與驗收結果

### 3.1 Harness

- **153/153 通過**，Harness exit code `0`。
- 舊版與新版逐項結果一致；唯一允許的文字差異為 A2 原因文字更清楚。
- 沒有殘留程序。

### 3.2 七支 Runner 比對

| Runner | exit code（舊／新） | 新版結果 |
|---|---:|---|
| P2-050 | 1／1 | PASS=2、FAIL=5 |
| P2-053 | 1／1 | PASS=1、FAIL=4 |
| P2-055 | 1／1 | PASS=1、FAIL=2 |
| P2-058 | 1／1 | PASS=2、FAIL=3 |
| P2-061 | 2／2 | 因日期漂移中止 |
| P2-064 | 2／2 | 因日期漂移中止 |
| P2-066 | 1／1 | FAIL=2、SKIPPED=4（planned=3、incomplete=1） |

逐項狀態及原因文字與第一階段驗收結果相同。P2-061、P2-064 的日期漂移中止是既有狀況；P2-066 的 FAIL／SKIPPED 狀態保留，沒有被轉成 PASS。

### 3.3 特別驗證

- 子 suite 有 planned SKIPPED 時，父 suite 能記錄 planned 狀態。
- 子 suite exit 0 不會掩蓋 planned SKIPPED。
- 原有 Fed 豁免契約、探測、失敗項目名稱解析及 verdict 解析保持相容。
- FAIL 不會被 WAIVED 覆蓋；本次未擴大豁免條件。
- 原有 exit code 規則未改變。

## 4. Git 與正式資料完整性

整合前後比對結果：

- HEAD 維持 `6d364af7f9410ea5b580daff3d054d0323fed30d`。
- 分支維持 `main...origin/main [ahead 3]`。
- Git status 共 5,237 項，整合前後逐項相同。
- staged：0；unstaged：36；untracked：5,201。
- 基準中 3,034 個追蹤檔案的內容 hash 沒有差異或遺失。
- 六支 Runner 與 P2-054 的 SHA 沒有變動。
- 六個正式資料檔案及 lock 狀態與基準相同；lock 不存在。
- `data/`、`scripts/`、`research/`、`tmp/` 沒有額外檔案修改。
- 10/31 21:02 基準之後，`tests/` 僅有本次核准的兩個檔案改變。

本次沒有執行 stage、commit、push、deploy，也沒有清理、還原或 stash 其他檔案。

## 5. 備份與證據位置

**整合前備份：**

`C:\\InvestorTwin-evidence-20261029\\10-batch2-stage2-integration-20261031\\before\\`

包含兩個正式檔案的原始版本及 SHA-256、整合前 Git status、HEAD 與正式資料 snapshot。

**本次整合證據：**

`C:\\InvestorTwin-evidence-20261029\\10-batch2-stage2-integration-20261031\\`

包含 `README.md`、`MANIFEST-SHA256.txt`，以及整合前後檔案、測試輸出、Runner 比對與 Git／正式資料完整性證據。

**隔離副本：**

- 整合用：`C:\\InvestorTwin-iso-b2s2-20261031\\integ\\InvestorTwin`
- 對照用：`C:\\InvestorTwin-iso-b2s2-20261031\\ctrl\\InvestorTwin`

## 6. 尚未解決／待決策事項

以下項目不納入本次兩檔整合，不得視為已完成。

### 6.1 B 組

| 項目 | 主題 | 狀態 |
|---|---|---|
| B2 | 上層不得把子測試已判定的 FAIL 改為 WAIVED | 待補證據／決策 |
| B3 | 子測試中止時，不採用輸出中夾帶的矛盾判定行 | 待補證據／決策 |
| B4 | Fed 豁免條件的四個選項 | 待人工決策；若改契約，須同步評估四支 Runner |
| B5 | 舊報告有效期限及過期判定 | 待人工決策 |
| B6 | 暫時接受有效的舊報告替代查重 | 已確認採用；不需改程式 |
| B7 | 「路徑沒有被執行」的判定原則 | 已確認採用；實作在 C2，不需本次改程式 |

### 6.2 C 組獨立立項

C1–C12 均不屬於本次整合範圍，須依決策表另行處理。已知主題包括：

- P2-061／064 日期漂移及測試資料日期。
- P2-066 Discovery 開關斷言與 FAIL 原因。
- 各 Runner 的 Fed 條件差異。
- P2-050／053 報告檔及固定輸出文字。
- 外部來源失敗判定。
- P2-061 中 P2-004 項目的原因文字。
- 真實 Fed 中斷時的豁免驗證。
- 正式 Daily Update 10/28–10/30 失敗，需另立項處理。

C 組項目不得因本次驗收通過而自動納入下一次修改。

## 7. 下一階段建議順序

1. 先完成 B2–B5 的人工決策，逐項確定契約，不先改程式。
2. B6、B7 維持已確認採用的原則，不需重複開發。
3. C 組依各自範圍補齊證據、測試及決策，再獨立立項。
4. 每次只處理已核准範圍；超出本次兩檔的修改必須另行核准、隔離實作與驗收。

## 8. 本檢查點的邊界

- 本檢查點記錄的是 **2026-10-31 P0 第二批第二階段整合驗收**。
- 不代表 B2–B5 已決定。
- 不代表 C1–C12 已解決。
- 不代表 P2-061／064 日期漂移、P2-066 Discovery 斷言或 Daily Update 失敗已修復。
- 不授權其他檔案修改、stage、commit、push 或 deploy。
- 後續工作應以本檢查點及其證據資料夾作為本階段驗收依據。

---

**結案判定：本次核准的兩檔整合通過；P0 第二批第二階段檢查點建立。後續待 B 組決策及 C 組獨立立項。**
