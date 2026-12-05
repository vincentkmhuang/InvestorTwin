# P2-MB-F01 — Morning Brief Freshness Integrity
**CHECKPOINT**

| 欄位 | 內容 |
|---|---|
| Status | **PASS**（Step 2A / 2A.1 / 2B / 2C） |
| Checkpoint date | 2026-09-26 |
| SPEC | `docs/P2-MB-F01 Morning Brief Freshness Integrity SPEC.md`（v1.1） |
| Commit | **未 commit**（本 checkpoint 僅凍結已驗證結果；working tree 仍 dirty） |
| Upstream freeze | P2-111 `6d364af` — 本 track 未修改 |

**Subordinate to Investor Twin Handbook V2.0.**  
**This checkpoint summarizes verified P2-MB-F01 Steps 2A→2C.**  
**It does not add rules, reopen Handbook / P2-111 / UI, or advance to UI banner / next phase.**

---

## 1. Objective

建立 Morning Brief **freshness contract**：

> 「Daily Brief」不只是日期欄位，而必須同時滿足 **pipeline freshness** 與 **content freshness**。

防止核心失敗模式：`briefDate` 已是今天，但內容主要是過期 handoff，Executive Top N 冒充「今日最新」。

---

## 2. Original 2026-09-26 reproduction

| 觀察 | 值 |
|---|---|
| Brief `date` | `2026-09-26` |
| Executive Top 3 | 高度接近 09/25 Brief（同批事件冒充今日） |
| News → Handoff | 內容停在約 `2026-09-24`（`handoffAsOf` ≈ 09/24） |
| Daily Update | News soft-fail 後仍可 complete-as-ok；Evidence `expectedAsOf` 支撐日期前進 |

**症狀：** 使用者看到「今天的 Brief」，實際主敘事是多日前 handoff。

---

## 3. Root Cause

1. **Date ≠ Freshness** — Evidence / Brief `date` 可前進，不代表 handoff 內容新鮮。  
2. **Pipeline ≠ Content** — News soft-fail / skip 後沿用舊 handoff，仍可能 silent complete。  
3. **Age window ≠ Today** — `MAX_BRIEF_EVENT_AGE_DAYS=7` 被當成「可進今日主槽」，讓 2～7 日前事件進入 Executive / Today。  
4. **無 content lag gate** — Daily Update 缺少以 `handoffAsOf` vs `briefDate` 的 freshness 閘門。  
5. **Generator 無 event 分層** — 未區分今日／近期／背景；briefDate 更新即可重用舊 Top 3。

---

## 4. Architecture / data flow

```
collect-news.py
  → pipeline status (ok | reuse | skipped_no_new_news | failed | …)
  → publish / replace handoff (research-candidates-handoff.json)
       ╰─ handoffAsOf stamped (Step 2A)

update-morning-brief.ps1
  → Evidence date (briefDate)
  → Freshness Gate (Step 2B): classify via morning-brief-handoff-freshness.py
       ├─ allowGenerate (FRESH | NO_NEW_NEWS) → generate
       └─ block (STALE exit 5 | INCOMPLETE exit 6); canonical Brief 不刪不改

generate-morning-brief.py (Step 2C)
  → reuse classify_handoff_freshness（不重算另一套）
  → eventClass: today | recent | background
  → Executive / Today：僅 today-class
  → Global / Taiwan：可含 recent（標 eventClass）
  → stamp canonical freshness on morning-brief.json
```

**Reuse > Modify > Add.** 單一 freshness 模組：`scripts/morning-brief-handoff-freshness.py`。

---

## 5. Freshness contract

Canonical 真值：`data/morning-brief.json` → `freshness.status`（非 `date`  alone）。

| Status | 意義 | Daily Update | Generator |
|---|---|---|---|
| **FRESH** | Pipeline 正常完成 + content lag ≤ 1 | 可 generate / complete | 正常寫 Brief + stamp FRESH |
| **NO_NEW_NEWS** | `skipped_no_new_news` + lag ≤ 1 | 可 generate；**必須保留狀態** | 可寫 Brief；**不得偽裝 FRESH** |
| **STALE** | content lag > 1（含 09/26 vs 09/24） | **block generate**（exit 5）；canonical 保留 | 若直呼：stamp STALE；Exec/Today 不冒充今日 |
| **INCOMPLETE** | pipeline failure／無法確認完整性 | **block generate**（exit 6）；canonical 保留 | 若直呼：stamp INCOMPLETE；不得偽裝 FRESH |

---

## 6. `HANDOFF_CONTENT_MAX_LAG_DAYS = 1`

| lag | 例 | Content |
|---|---|---|
| 0 | briefDate=09/26，handoffAsOf=09/26 | 在窗內 |
| 1 | briefDate=09/26，handoffAsOf=09/25 | 在窗內（合法跨美日前日／TW≈08:00） |
| 2 | briefDate=09/26，handoffAsOf=09/24 | **超窗 → STALE** |

SPEC v1.1 廢除 v1.0「`briefDate == handoffAsOf` 才 FRESH」的唯一判定。

---

## 7. Future-event contamination bug 與修正（Step 2A.1）

| 項目 | 內容 |
|---|---|
| Bug | `handoffAsOf = max(所有 timestamps)` 時，**未來日曆／未來事件**（`when > briefDate`）會抬高 asOf，讓實際過期 news 被判成窗內 FRESH |
| 修正 | `compute_handoff_as_of(handoff, brief_date=…)`：**news 一律計入**；**events 僅當 event day ≤ briefDate**；未來事件仍可留在 handoff／calendar，但不參與 freshness asOf |
| 驗證 | isolated fixtures + `tests/p2-mb-f01-2a1-future-event-audit.py` → **PASS** |

---

## 8. `handoffAsOf` 定義

可驗證 content as-of（非檔案 mtime／「感覺新」）：

1. 取 handoff 內 news 的 `publishedTime` / `publishedAt` / `asOf`  
2. 取 events 的 `when` / `eventDate` / `asOf`，且 **day ≤ briefDate**  
3. `handoffAsOf = max(上述日期)`（ISO `YYYY-MM-DD`）  
4. `contentLagDays = briefDate − handoffAsOf`（日曆日差）

Publish 路徑可 stamp `handoffAsOf` 欄位（additive）；判定仍以 Step 2A 計算為準。

---

## 9. Today / Recent / Background event classification

`MAX_BRIEF_EVENT_AGE_DAYS = 7` = **candidate eligibility only**（不是「今日」）。

| 類別 | 定義 | Executive | Global / Taiwan | Today |
|---|---|---|---|---|
| **今日（today）** | age ≤ `HANDOFF_CONTENT_MAX_LAG_DAYS`（1） | 可作今日主槽 Top | 可作主條 | 可作「今日值得注意」 |
| **近期（recent）** | 超窗且 age ≤ 7 | 不得冒充今日 Top | 可列，須標 `eventClass` | **不得**冒充今日主事件 |
| **背景（background）** | 更舊 | 不得冒充今日 Top | 可作 context | **不得**成 Today 主事件 |

---

## 10. Executive stale Top 3 修正

- Executive 仍由 **Global∪Taiwan finals** 衍生（P2-105 不變）。  
- Step 2C：**僅 `eventClass == today` 可進 Exec 今日主槽**。  
- briefDate 前進、handoff 仍為 2+ 日前 → Exec 主槽誠實為空；**不得**用近期／背景填滿假裝今日有新 Top 3。  
- 09/26 reproduction（isolated）：`date=2026-09-26` + `handoffAsOf=2026-09-24` → `STALE` + `executiveEvents=[]`。

---

## 11. Step 2A results

| 項目 | 結果 |
|---|---|
| 模組 | `scripts/morning-brief-handoff-freshness.py` |
| 能力 | `compute_handoff_as_of`、`content_lag_days`、`classify_handoff_freshness`、CLI、`allowGenerate` |
| Publish / collect 整合 | handoff stamp；collect 可附 `handoffFreshness` |
| Tests | `tests/p2-mb-f01-handoff-freshness.py` |
| Verdict | **PASS** |

---

## 12. Step 2A.1 results

| 項目 | 結果 |
|---|---|
| 修復 | 未來事件不得污染 `handoffAsOf` |
| Fixtures | `tests/fixtures/p2-mb-f01-2a1-*.json` |
| Audit | `tests/p2-mb-f01-2a1-future-event-audit.py` |
| Verdict | **PASS** |

---

## 13. Step 2B results

| 項目 | 結果 |
|---|---|
| 檔案 | `scripts/update-morning-brief.ps1` |
| Gate | News 後、Generate 前呼叫 freshness CLI |
| FRESH / NO_NEW_NEWS | `allowGenerate` → 進入 generate |
| STALE | exit **5**；`freshness_stale`；**不刪／不改** canonical Brief |
| INCOMPLETE | exit **6**；canonical Brief 保留 |
| Status JSON | `morning-brief-update-status.json` 可帶 `freshness` |
| Glue（2C） | generate 前設 `INVESTORTWIN_NEWS_PIPELINE_STATUS`（不改 gate 規則） |
| Tests | `tests/p2-mb-f01-update-freshness-gate.py` |
| Verdict | **PASS** |

---

## 14. Step 2C results

| 項目 | 結果 |
|---|---|
| 檔案 | `scripts/generate-morning-brief.py` |
| Reuse | 載入 Step 2A 模組；`classify_handoff_freshness`；不平行重算 |
| Event class | packet / Global‧Taiwan item 標 `eventClass` |
| Exec / Today | 僅 today-class |
| Canonical | 寫入 `freshness`（SPEC §7.5 shape） |
| Tests A–I + 09/26 | `tests/p2-mb-f01-generator-freshness.py` → **全部 PASS** |
| Verdict | **PASS** |

---

## 15. P2-105 / P2-106 / P2-111 regression

| Suite | Result |
|---|---|
| `tests/p2-105-exec-global-taiwan-alignment.py` | **PASS** |
| `tests/p2-106-today-semantic-cleanup.py` | **PASS** |
| `tests/p2-111-investment-meaning-research-loop.ps1` | **PASS**（未改 P2-111 檔；frozen `6d364af`） |

---

## 16. Files changed by P2-MB-F01

| File | Role |
|---|---|
| `docs/P2-MB-F01 Morning Brief Freshness Integrity SPEC.md` | SPEC v1.1（??） |
| `docs/P2-MB-F01 Morning Brief Freshness Integrity CHECKPOINT.md` | 本 checkpoint（新增） |
| `scripts/morning-brief-handoff-freshness.py` | Step 2A／2A.1 契約模組（??） |
| `scripts/publish-research-candidates-handoff.py` | stamp `handoffAsOf`（M） |
| `scripts/collect-news.py` | pipeline／freshness 暴露（M） |
| `scripts/update-morning-brief.ps1` | Step 2B gate + pipeline env glue（M） |
| `scripts/generate-morning-brief.py` | Step 2C event class + stamp freshness（M；檔案另有 pre-existing dirty） |
| `tests/p2-mb-f01-handoff-freshness.py` | Step 2A tests（??） |
| `tests/p2-mb-f01-2a1-future-event-audit.py` | Step 2A.1 audit（??） |
| `tests/fixtures/p2-mb-f01-2a1-*.json` | 2A.1 fixtures（??） |
| `tests/p2-mb-f01-update-freshness-gate.py` | Step 2B tests（??） |
| `tests/p2-mb-f01-generator-freshness.py` | Step 2C tests（??） |

（M = modified tracked；?? = untracked at checkpoint time。）

---

## 17. Files deliberately NOT changed

- Investor Twin Handbook  
- P2-111 production／SPEC／tests（frozen `6d364af`）  
- Investment Check / Queue / Card UI 與邏輯  
- Brief UI redesign／Today 重設計  
- Discovery／NI 重做、News DB  
- **不以 workaround 改寫** `data/morning-brief.json` 作為測試通過手段  
- 本 checkpoint 寫作當下：**不再改 production code**；不 regenerate Brief

---

## 18. Remaining dirty files（只描述，不處理）

Working tree 在 P2-MB-F01 之外仍大量 dirty（約 100+ 列），**本 checkpoint 不清理、不 stage、不 commit**。類型包含但不限於：

- **Runtime / data：** `data/morning-brief.json`、`data/research-candidates-handoff.json`、`data/evidence/**`、`data/events/calendar/**`、`data/investment-checks.json`、`data/morning-brief-update-status.json` 等  
- **其他腳本／UI：** 多支 NI／discovery／ingest scripts；`index.html`、`js/data-engine.js`、`style.css`（含尚未實作的 UI freshness banner 候選，**未在 2A–2C 宣告完成**）  
- **其他 docs／tests／research notes：** 含 P2-111 CHECKPOINT、大量既有 phase tests／fixtures  
- **P2-MB-F01 本身：** SPEC／helper／tests 仍 **uncommitted**

---

## 19. Known limitations / follow-up

| 項目 | 說明 |
|---|---|
| UI banner | SPEC §10／實作順序 Step 5：**尚未做**（STALE／INCOMPLETE 最小提示） |
| Commit | P2-MB-F01 檔案尚未 selective commit |
| Live canonical Brief | 本 checkpoint **未** regenerate；生產 `morning-brief.json` 可能仍缺／未更新 `freshness` 直到下次允許的 Daily Update |
| `generate-morning-brief.py` dirty 混合 | 檔案含 P2-MB-F01 之前既有 dirty；日後 commit 需 selective／diff review |
| Soft-fail 語意 | Gate 依 pipeline status + content lag；細節以 Step 2A classify 為準 |
| Next phase | **不要自動進入**；需明確指令才做 UI／acceptance packaging／commit |

---

## 20. Checkpoint conclusion

**P2-MB-F01 Steps 2A / 2A.1 / 2B / 2C = PASS.**

- Freshness contract（FRESH / NO_NEW_NEWS / STALE / INCOMPLETE）已落地並可測。  
- `HANDOFF_CONTENT_MAX_LAG_DAYS=1`；未來事件不再污染 `handoffAsOf`。  
- Generator reuse 同一契約；Executive／Today 不再因 briefDate 更新而重用過期 Top 3／舊「今日值得注意」。  
- P2-105／P2-106／P2-111 regression PASS。  
- Handbook／P2-111／UI／Brief workaround 未動；未 commit。

**剩餘主軸（未宣告 PASS）：** UI 最小 freshness banner；selective commit；可選 live Daily Update 驗證。

---

*End of P2-MB-F01 CHECKPOINT.*
