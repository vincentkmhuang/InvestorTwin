# P2-MB-F01 — Morning Brief Freshness Integrity
**SPEC 1.2**

| 欄位 | 內容 |
|---|---|
| Status | SPEC 1.2 |
| Version | **1.2**（v1.1 + §10.1 漏跑新鮮度保護） |
| ID | P2-MB-F01 |
| Supersedes | SPEC 1.0（廢除 `HANDOFF_FRESH_MAX_LAG_DAYS=0` 作為 FRESH 唯一判定） |
| Source of Truth | Investor Twin Handbook V2.0 |
| 上位文件 | Handbook Ch.6 Morning Brief & Today Workspace；Ch.10 Canonical Source |
| 觸發 | 2026-09-26 Root Cause Audit：Brief `date=2026-09-26` 但 Executive Top 3 高度接近 09/25；News→Handoff 停在 09/24；News soft-fail 後仍 complete Daily Update |
| Review | SPEC Review（2026-09-26）：lag=0 過嚴；`NO_NEW_NEWS` 須為一等狀態；須拆 pipeline vs content freshness |
| 沿用能力 | `scripts/collect-news.py`；`data/research-candidates-handoff.json`；`scripts/update-morning-brief.ps1`；`scripts/generate-morning-brief.py`；`data/morning-brief.json`；`data/morning-brief-update-status.json`；Evidence runs `expectedAsOf` |
| 本 SPEC 不是 | Handbook 修改、P2-111 重開、Investment Check / Queue / Card 修改、Discovery／NI 重做、News DB、Today 重設計、Brief UI redesign、複雜 scoring、parallel freshness 系統 |
| 本文件交付 | **SPEC 1.1 only**。寫作當下不做 production implementation |

**Subordinate to Investor Twin Handbook V2.0.**  
**Reuse > Modify > Add.**  
**Canonical Brief remains `data/morning-brief.json`.**  
**P2-111 (`6d364af`) is frozen — do not modify.**

---

## 1. Objective

建立 Morning Brief **freshness contract**：

> 「Daily Brief」不只是日期欄位，而必須同時滿足 **pipeline freshness** 與 **content freshness**。

至少檢查並可測試：

| 維度 | 意義 |
|---|---|
| Pipeline freshness | 今日 Daily Update 的 News collect／integrate／publish 是否**誠實執行並可確認結果** |
| Content freshness | Handoff／事件內容相對 `briefDate` 是否仍在允許 **content lag window** 內 |
| Event classification | 今日／近期／背景事件是否被正確使用（不得冒充） |
| Evidence freshness | Evidence run `expectedAsOf` 與 Brief `date` 對齊（既有路徑） |

**Core failure mode to prevent（2026-09-26）：**

```
briefDate = 今日
News/Handoff = 多日前（超過 content lag window）
Executive Top N ≈ 昨日／多日前同一批事件（冒充今日）
Daily Update status = complete / ok（silent）
→ 使用者誤以為這是「今日完整新鮮 Brief」
```

---

## 2. Core Principle

1. **Date ≠ Freshness.** `date`／`briefDate` 單獨不得代表 freshness。  
2. **Pipeline ≠ Content.** 「今天 pipeline 有成功執行」≠「今天內容就是新內容」。  
3. **Age window ≠ Daily fresh.** `MAX_BRIEF_EVENT_AGE_DAYS`（7）只是 candidate eligibility 上限，**不是** freshness 判定。  
4. **No-new-news ≠ Stale ≠ Failure.** 三者必須可測地區分。  
5. **Soft-fail ≠ FRESH.** 不得把 failure／無法確認完整性包裝成 FRESH。  
6. **Timezone-honest.** 台灣 ≈08:00 Brief **可以合法**使用前一美國交易日新聞（見 §5）。  
7. **No second Brief source.** UI 仍只讀 `data/morning-brief.json`。  
8. **No parallel freshness system.** Reuse collect／handoff／evidence／morning-brief 既有狀態。

---

## 3. Scope

| ID | 範圍 |
|---|---|
| A | News／collect status（pipeline） |
| B | Handoff content freshness（`handoffAsOf` + lag window） |
| C | Generator freshness protection + event classification |
| D | Daily Update orchestration |
| E | Canonical `freshness` 欄位 |
| F | UI 最小 freshness 呈現（不 redesign） |
| G | Acceptance／regression |

不處理：P2-111、Investment Check、Queue、Card、Discovery／NI 重做、Handbook、Today 重設計、Brief UI redesign。

---

## 4. Repair candidate locations（implementation 時）

| 檔案 | 職責 |
|---|---|
| `scripts/collect-news.py` | 暴露可測 pipeline 結果：成功 publish、`skipped_no_new_news`、failure；不得因 soft-fail 假裝 freshness 已更新 |
| `scripts/update-morning-brief.ps1` | Pipeline + content gate；依 §7 寫 status；禁止 STALE／INCOMPLETE silent complete-as-fresh |
| `scripts/generate-morning-brief.py` | Content lag、event 分層、canonical `freshness`；禁止用 `MAX_BRIEF_EVENT_AGE_DAYS` 冒充今日事件 |
| `data/morning-brief.json` | 唯一 canonical；寫入 `freshness` |
| `js/data-engine.js`（最小） | 讀 canonical freshness；STALE／INCOMPLETE 最小 banner（不 redesign） |

---

## 5. Timezone and market timing

Investor Twin Morning Brief 典型於 **台灣時間約 08:00** 發布。

因此：

- **允許** Brief 使用**前一美國交易日**收盤後／隔夜已可取得的新聞與事件作為「今日窗內」內容。  
- **禁止**要求 `briefDate == max(news.publishedTime)` 的 calendar-date equality 才算 FRESH。  
- Fed／EIA／BLS 等官方發布時點造成的合法跨日，由 **content lag window（§8）** 吸收，不另建 scoring。

`handoffAsOf` 必須以**可驗證 timestamp／既有 canonical 欄位**計算（§8.2），不是「檔案感覺新」。

---

## 6. Pipeline freshness vs content freshness

| 軸 | 問題 | 例子 |
|---|---|---|
| **Pipeline freshness** | 今日 collect／integrate／publish 是否正常跑完並留下可確認結果？ | 成功 replace-handoff；或明確 `skipped_no_new_news`；或 failure |
| **Content freshness** | Handoff／事件內容相對 `briefDate` 的 lag 是否 ≤ window？ | `briefDate - handoffAsOf ≤ HANDOFF_CONTENT_MAX_LAG_DAYS` |

**關鍵：**

- Pipeline 成功 + content 在窗內 → 可支持 **FRESH** 或 **NO_NEW_NEWS**  
- Pipeline 成功確認無新 News + content 在窗內 → **NO_NEW_NEWS**（不是 STALE）  
- Content 超窗（無論今日有無跑 collect）→ **STALE**（若本應更新）  
- Pipeline failure／無法確認完整性 → **INCOMPLETE**

---

## 7. Freshness contract（四狀態）

Canonical `freshness.status` **只允許**：

`FRESH` | `NO_NEW_NEWS` | `STALE` | `INCOMPLETE`

### 7.1 `FRESH`

| 項目 | 定義 |
|---|---|
| 意義 | 有足夠新的資料支撐「今日完整 Brief」 |
| 條件（全部） | (1) **Pipeline 正常**（今日 News 路徑成功結束：成功 publish／replace **或** 等價成功完成且非 failure）；(2) **Content** 在 freshness window 內（§8）；(3) **Evidence** 可支撐今日 Brief（`expectedAsOf`／Brief `date` 對齊既有規則）；(4) **今日 Executive** 不得只是用舊事件（近期／背景）填滿冒充「今日新」— 今日主槽僅用「今日事件」，否則主槽誠實為空／僅標非今日，且 status 不得因此假 FRESH |
| Daily Update | 正常 publish；`ok` 可為成功 complete；保留 `freshness.status=FRESH` |
| UI | 正常呈現；可不顯示 freshness 標籤 |

### 7.2 `NO_NEW_NEWS`

| 項目 | 定義 |
|---|---|
| 意義 | Collector **正常**，並**明確確認**沒有新 News |
| 條件（全部） | (1) Pipeline 結果為明確 no-new（既有 `skipped_no_new_news` 或等價成功確認）；(2) **不是** failure／不是無法確認的 soft-fail；(3) Handoff／content **仍在** freshness window 內；(4) Evidence OK |
| 禁止 | 視為 failure；視為 **STALE**；silent 改標 **FRESH** 而不保留 no-new 語意（若實作把 NO_NEW_NEWS 寫在 `freshness.status`，即以此為準；`newsPipelineStatus` 可同時保留細碼） |
| Daily Update | **可以正常 publish**，但必須保留狀態（canonical + update-status） |
| UI | **可用最小提示**（一句即可；不 redesign） |

### 7.3 `STALE`

| 項目 | 定義 |
|---|---|
| 意義 | 本來應更新，但 News／Handoff **已超過** freshness window |
| 條件 | Content lag **大於** `HANDOFF_CONTENT_MAX_LAG_DAYS`（典型：handoff 未成功刷新且內容過舊）；含 soft-fail／skip 後仍沿用超窗 handoff |
| **Reproduction（必須）** | `briefDate=2026-09-26` + `handoffAsOf=2026-09-24` → **STALE**（lag=2 > 1） |
| Daily Update | **不得** silent complete-as-fresh |
| Generator | 可寫 canonical，但 `freshness.status=STALE`；舊事件不得冒充今日新事件 |
| UI | **必須**最小 banner／status |

### 7.4 `INCOMPLETE`

| 項目 | 定義 |
|---|---|
| 意義 | Collector／integrate／publish **failure**，或無法確認資料完整性 |
| 條件 | Failure；或 soft-fail 導致無法確認 pipeline／handoff 完整性；Evidence 硬缺口（無 valued／缺 expectedAsOf 等）；`skipped_insufficient_news` 等使核心敘事無法誠實組裝 |
| 禁止 | 偽裝成 **FRESH** |
| Daily Update | **不得** silent complete-as-fresh |
| UI | **必須**最小 banner／status |

### 7.5 Canonical freshness shape（最小）

```json
{
  "date": "2026-09-26",
  "freshness": {
    "status": "FRESH|NO_NEW_NEWS|STALE|INCOMPLETE",
    "briefDate": "2026-09-26",
    "evidenceAsOf": "2026-09-26",
    "handoffAsOf": "2026-09-24",
    "contentLagDays": 2,
    "newsPipelineStatus": "ok|skipped_no_new_news|failed|soft_fail_unconfirmed|…",
    "notes": ["optional machine-stable codes"]
  }
}
```

規則：

- `date` 可等於 Evidence 日  
- **`freshness.status` 才是 freshness 真值**  
- Acceptance 不得只檢查 `date` 就判 FRESH  

---

## 8. Content freshness window

### 8.1 常數

| 常數 | 值 | 意義 |
|---|---|---|
| `HANDOFF_CONTENT_MAX_LAG_DAYS` | **1** | Content freshness window 上限（日） |

**廢除（v1.0）：**  
`HANDOFF_FRESH_MAX_LAG_DAYS = 0` 作為「`briefDate == handoffAsOf` 才算 FRESH」的唯一判定。  
**v1.1 不得再使用該規則作為 FRESH 唯一條件。**

### 8.2 計算方式（契約）

這**不是** calendar-date equality 口號，必須可測：

1. 定義單一 **`handoffAsOf`**（implementation 固定一種並寫進 tests），優先順序建議：  
   - handoff／publish 綁定的 canonical as-of；或  
   - handoff 內可驗證的最新新聞／事件日（published／when 等既有欄位的 max，規則固定）  
2. 以 **calendar day in the Brief 使用的日期語意**（與 `briefDate` 同一日曆約定）計算：  
   `contentLagDays = briefDate - handoffAsOf`（日差）  
3. **Content OK（在窗內）** 當且僅當：  
   `contentLagDays ≤ HANDOFF_CONTENT_MAX_LAG_DAYS`（即 ≤ 1）  
4. **Content STALE risk** 當：  
   `contentLagDays > 1`  

**邊界（acceptance 必測）：**

| lag | 例子 | Content |
|---|---|---|
| 0 | briefDate=09/26，handoffAsOf=09/26 | 在窗內 |
| 1 | briefDate=09/26，handoffAsOf=09/25 | 在窗內（合法跨美日前日） |
| 2 | briefDate=09/26，handoffAsOf=09/24 | **超窗** → STALE 路徑 |

### 8.3 與 pipeline 組合（決策表精簡）

| Pipeline | Content | `freshness.status` |
|---|---|---|
| 成功且有新內容／正常完成 | lag ≤ 1 | **FRESH** |
| 成功且 `skipped_no_new_news` | lag ≤ 1 | **NO_NEW_NEWS** |
| 任意（含 skip／soft-fail 後沿用舊 handoff） | lag > 1 | **STALE** |
| Failure／無法確認完整性 | （次要） | **INCOMPLETE** |

---

## 9. Event classification

`MAX_BRIEF_EVENT_AGE_DAYS = 7`：**candidate eligibility 上限 only**。  
**不是** freshness 判定；**不得**讓 age≤7 自動變成「今日事件」。

| 類別 | 定義 | Executive | Global / Taiwan | Today |
|---|---|---|---|---|
| **今日事件** | 事件／支撐新聞日落在 Brief **content freshness window** 內（相對 `briefDate`，lag ≤ `HANDOFF_CONTENT_MAX_LAG_DAYS`） | 可作主事件／Top「今日」 | 可作主條 | 可作「今日值得注意」主事件 |
| **近期事件** | 超過今日 window，但 event age ≤ `MAX_BRIEF_EVENT_AGE_DAYS`（7） | 可作**背景／延伸**；**不得**冒充今日新 Top | 可列，須可區分非今日 | **不得**作為「今日值得注意」主事件冒充今日 |
| **背景事件** | 更舊的歷史脈絡／context | 可作 context | 可作 context | **不得**成為 Today 主事件 |

**Executive 特別規則：**  
FRESH Brief 的 Executive 今日主槽 **不得**只靠近期／背景事件填滿來假裝今日有新事。

---

## 10. UI（最小必要，不 redesign）

| `freshness.status` | UI |
|---|---|
| **FRESH** | 正常；可不顯示 freshness |
| **NO_NEW_NEWS** | **可用**最小提示（一句／小字） |
| **STALE** | **必須**最小 banner／status |
| **INCOMPLETE** | **必須**最小 banner／status |

規則：

- Brief **內容**與 canonical freshness 只讀 `data/morning-brief.json` 的 `freshness`  
- 為偵測漏跑／更新失敗（§10.1），UI **另可唯讀** `data/morning-brief-update-status.json` 與 `scripts/morning-brief-task.definition.json`；兩者只用於 pipeline 軸警示，**不是**第二 Brief source，不提供 Brief 內容  
- 不新增第二 Brief source  
- 不重做版面／資訊架構  

### 10.1 漏跑新鮮度保護（v1.2）

Canonical `freshness` 只在 Daily Update 實際執行時寫入。排程漏跑、lock、未捕捉例外時沒有任何程序更新 Brief，canonical 仍保留上一次的 `FRESH`。因此 UI 須再判斷 pipeline 軸：

1. **`morning-brief-update-status.json` = 最近一次更新嘗試的結果**，不代表今日 Brief 已更新；檔案缺漏時視為無紀錄，不作為成功證據。  
2. **應有 Brief 日期（expectedBriefDate）** 由 `scripts/morning-brief-task.definition.json` 推導，不得直接使用目前日期：  
   - `deadline(D) = D 日 trigger.at（trigger.expectedTimeZoneId 時區）+ settings.executionTimeLimitMinutes`  
   - 取 `deadline(D) ≤ now` 的最近一日 D；`expectedBriefDate` = D 日 trigger 時點的 UTC 日曆日（與 Evidence capture 日期語意一致）  
   - definition 讀取失敗時，使用與 definition 同值且受 drift test 保護的內建常數  
3. **今日合理執行期限前不得警告漏跑**（期限前 expectedBriefDate 仍是前一日）。  
4. 顯示判定優先序（先符合者為準）：

| 順序 | 條件 | 顯示 status | reason |
|---|---|---|---|
| 1 | Brief 無法讀取 | `INCOMPLETE` | `brief_unavailable` |
| 2 | `updateStatus.ok === false` | status 檔 `freshness.status` 若為 `STALE`／`INCOMPLETE` 則沿用，否則 `INCOMPLETE` | `update_failed:<stage>` |
| 3 | `brief.date < expectedBriefDate` | `INCOMPLETE` | `update_not_run` |
| 4 | canonical `freshness` 缺漏或非四狀態 | `INCOMPLETE` | `freshness_missing` |
| 5 | 其他 | canonical `freshness.status` | 對應 status |

5. 成功的 update-status **不得**覆蓋 canonical `STALE`／`INCOMPLETE`；舊的 `ok=true`／`FRESH` **不得**掩蓋 `ok=false`。  
6. `NO_NEW_NEWS` **只**來自 canonical（generator 明確確認無新新聞）；漏跑、lock、例外、collect failure 不得顯示為 `NO_NEW_NEWS`。  
7. 保留舊 Brief 內容；banner 須顯示目前 Brief 日期、應有日期與原因。  
8. `update-morning-brief.ps1` 未捕捉例外須寫入 `ok=false`、`stage=exception` 的 status（lock 忙碌 exit 4 維持不寫 status，由第 3 列兜底）。

---

## 11. Daily Update publish 行為

| Status | Publish |
|---|---|
| **FRESH** | 正常 publish |
| **NO_NEW_NEWS** | 可以正常 publish，**必須保留狀態** |
| **STALE** | 可寫入 canonical（誠實），但 **不得** silent complete-as-fresh |
| **INCOMPLETE** | **不得** silent complete-as-fresh |

`data/morning-brief-update-status.json` 必須可機讀對應 freshness（欄位名可微调，語意固定）。

---

## 12. Acceptance Tests

至少包含（isolated temp root；不得覆蓋使用者 dirty production data）：

| # | Case | Expected |
|---|---|---|
| 1 | **lag=0** content | 可支持 FRESH（pipeline 正常時） |
| 2 | **lag=1** content | 可支持 FRESH 或 NO_NEW_NEWS（在窗內；非自動 STALE） |
| 3 | **lag=2** content | **STALE**（超窗） |
| 4 | **NO_NEW_NEWS** | collector 正常 + 無新 News + lag≤1 → status=`NO_NEW_NEWS`；≠ STALE；≠ failure |
| 5 | **STALE** | 超窗 handoff；不得 silent complete-as-fresh |
| 6 | **INCOMPLETE** | collector／integrate／publish failure → 不得伪装 FRESH；不得 silent complete-as-fresh |
| 7 | Brief date ≠ freshness | `date=今日` + stale handoff → 不得因 date 判 FRESH |
| 8 | **09/26 reproduction** | `briefDate=2026-09-26` + `handoffAsOf=2026-09-24` → **STALE** |
| 9 | `MAX_BRIEF_EVENT_AGE_DAYS=7` | age≤7 的舊事件**不得**自動成為「今日事件」 |
| 10 | Event 分層行為 | 今日／近期／背景在 Executive、Global、Taiwan、Today 符合 §9 |
| 11 | UI 最小 freshness | STALE／INCOMPLETE 有最小 banner／status；仍只讀 canonical |
| 12 | Canonical freshness 欄位 | §7.5 寫入 `data/morning-brief.json` |
| 13 | P2-105／P2-106 regression | PASS |
| 14 | P2-111 regression | 不改 P2-111 檔；acceptance 仍 PASS |
| 15 | 漏跑（§10.1） | 期限後 `brief.date < expectedBriefDate` → `INCOMPLETE`／`update_not_run`；期限前不警告 |
| 16 | 舊成功 status 未覆蓋（§10.1） | status 檔仍為上一次成功、今日排程尚未執行 → 期限後 `update_not_run`，不得顯示 FRESH |
| 17 | 失敗優先（§10.1） | `ok=false` 不被舊 FRESH 掩蓋；成功 status 不覆蓋 canonical STALE／INCOMPLETE；不得變成 NO_NEW_NEWS |

---

## 13. Non-goals

- 不修改 P2-111（frozen `6d364af`）  
- 不修改 Investment Check／Queue／Card  
- 不重做 Discovery／News Intelligence／News DB  
- 不重做 Today；不 redesign Morning Brief UI  
- 不修改 Handbook  
- 不增加複雜 scoring  
- 不新增 parallel freshness 系統  
- 不恢復 v1.0 的 lag=0 唯一 FRESH 判定  

---

## 14. Implementation rule

**Reuse > Modify > Add.**

優先 reuse：

- News collect status  
- Handoff publish／replace／既有 payload 日期欄位  
- Evidence `expectedAsOf`  
- `data/morning-brief.json`  
- `data/morning-brief-update-status.json`  
- 既有 Daily Update pipeline  

---

## 15. Required implementation order（尚未開始）

1. Collect／handoff：pipeline 狀態 + 可測 `handoffAsOf`  
2. Content lag window（=1）+ 四狀態判定  
3. `update-morning-brief.ps1` gate（禁止 silent complete-as-fresh）  
4. Generator：event 分層 + canonical `freshness`  
5. UI 最小 banner（STALE／INCOMPLETE）  
6. Acceptance（含 lag 0／1／2 與 09/26）  
7. Regression：P2-105／P2-106／P2-111  

---

## 16. Safety

| 規則 | 說明 |
|---|---|
| Dirty working tree | 不得 reset／clean／stash／checkout；不得覆蓋無關 dirty 檔 |
| 本文件階段 | **不修改** production code、`data/*.json`、Handbook、P2-111、Today、Discovery／NI |
| Commit | 本階段不要求 commit |

---

## 17. Consistency notes

### Handbook

Ch.6「今天值得注意」+ Ch.10 單一 canonical → 本 SPEC 強化誠實 freshness，不改 Brief／Today 哲學。**一致。**

### P2-111

Frozen `6d364af`；本 SPEC 不碰 Investment Check loop。**邊界一致。**

### v1.0 → v1.1 changelog

| 變更 | 內容 |
|---|---|
| 廢除 | `HANDOFF_FRESH_MAX_LAG_DAYS=0` 作為 FRESH 唯一判定 |
| 新增 | 四狀態：`FRESH`／`NO_NEW_NEWS`／`STALE`／`INCOMPLETE` |
| 新增 | `HANDOFF_CONTENT_MAX_LAG_DAYS=1` + 可驗證 `handoffAsOf` |
| 新增 | Pipeline vs content 雙軸 |
| 新增 | 今日／近期／背景事件分層與 section 用途 |
| 明確 | 台灣 08:00 可合法用前一美股日新聞 |
| 明確 | UI／Daily Update 各狀態行為 |
| 擴充 | Acceptance：lag 0／1／2、四狀態、09/26、event 分層、UI、regression |

### v1.1 → v1.2 changelog

| 變更 | 內容 |
|---|---|
| 新增 | §10.1 漏跑新鮮度保護：expectedBriefDate 由 task definition 推導；顯示判定優先序 |
| 明確 | §10 UI 可唯讀 update-status 與 task definition，只用於 pipeline 軸警示；仍無第二 Brief source |
| 新增 | update script 未捕捉例外寫入 `stage=exception` status |
| 擴充 | Acceptance 15–17 |

---

## Document control

| 項目 | 值 |
|---|---|
| Path | `docs/P2-MB-F01 Morning Brief Freshness Integrity SPEC.md` |
| Version | **1.2** |
| Status | SPEC 1.2 — documentation only |
| Next | Step 2 implementation（§15；需另指令才開始） |
| Frozen sibling | P2-111 CHECKPOINT／commit `6d364af` |
