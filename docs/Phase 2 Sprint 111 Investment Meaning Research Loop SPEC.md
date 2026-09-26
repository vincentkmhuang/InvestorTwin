# Phase 2 Sprint 111 — Investment Meaning Research Loop
**SPEC 1.0**

| 欄位 | 內容 |
|---|---|
| Status | SPEC 1.0 |
| Version | 1.0 |
| Source of Truth | Investor Twin Handbook V2.0 |
| 上位文件 | Handbook Ch.3 H5、Ch.7 Research System、Ch.8 Decision System（Human Gate / 非自動交易） |
| 沿用能力 | Investment Check（`data/investment-checks.json` + `/api/investment-check`）；Research Queue（Card-centric `{ id, addedFrom }` + `/api/queue` + `Ensure-QueueItem` + `WorkflowEngine.ensureInQueue`）；Research Card（`research/<id>/card.json`） |
| 本 SPEC 不是 | Handbook 修改、P2-110 Linking 重開、Morning Brief / Today 重設計、News/Event DB、Discovery、News Intelligence、scoring、自動 BUY/SELL/ADD/EXIT、自動 Thesis 修改、Decision History 重寫 |
| 本 Sprint 交付 | SPEC 1.0 + 後續 implementation（A→B→C）+ acceptance tests。**本文件寫作當下只建立 SPEC，不做 implementation。** |
| Gap Audit | P2-111 Step 1 Gap Audit PASS（2026-09-26） |

**Subordinate to Investor Twin Handbook V2.0.**  
**Reuse > Modify > Add.**  
**Research Queue remains Research Card-centric.**  
**Investment Check must not become a Queue item.**  
**Human Gate remains mandatory.**

---

## 1. Purpose

關閉 Investment Meaning → Research Loop 目前的三個斷點：

```
Event → Evaluation → Meaning Change → Today
        → Investment Check
              ↓
        ❌ 無法正式 link 既有 Research Card
              ↓
        ❌ 「EscalatedToQueue」僅改 status / 開 Queue 頁，未寫入 research-queue.json
              ↓
        ❌ Research 完成後無法回寫 Investment Check Assessment
```

Sprint 111 建立最小、安全的正式閉環：

```
Event
→ Evaluation
→ Meaning Change
→ Today
→ Investment Check
→ Research Card          （A. linkage — 既有 Card only）
→ Research Queue         （B. handoff — Card id only）
→ Research
→ Evidence
→ Investment Check Assessment   （C. assessment + history）
```

目標是讓「這個變化會不會影響我的投資？」能進入正式研究，並把研究結果以 **SUPPORTED / CHALLENGED / CHANGED / UNKNOWN** 回寫到 Investment Check，**不**自動產生買賣動作，**不**跨越 Human Gate。

---

## 2. Scope

本 Sprint **只**完成下列三塊。

### A. Investment Check ↔ Research Card linkage

**現況（Gap Audit）**

- Investment Check 欄位主要為：`id`, `question`, `triggerEventRef`, `triggerTitle`, `relatedCompany`, `status`, `createdAt`, `updatedAt`, `evidenceClass`, `note`
- **無** `researchRef`
- **無** link-to-card API
- UI **不能**選擇既有 Research Card
- 「若值得正式研究」按鈕不驗證 Card 存在

**要求**

| 規則 | 說明 |
|---|---|
| Link 既有 Card | Investment Check 可連結到 **已存在** 的 Research Card |
| 不自動建 Card | linkage **不得**自動建立新的 Research Card |
| Schema 安全 | 不得破壞既有 `research/<id>/card.json` schema |
| 拒絕不存在 Card | `research/<id>/card.json` 不存在 → linkage **必須失敗** |
| 持久化 | 成功後 Check 必須保存 `researchRef`（= Research Card `id`） |

### B. Investment Check → Research Queue handoff

**現況（Gap Audit）**

- UI「若值得正式研究 → Research Queue」僅：
  1. `updateStatus` → `EscalatedToQueue`
  2. `showPage('queue')`
- **未**呼叫 `/api/queue`
- **未**寫入 `data/research-queue.json`
- **未**驗證 Research Card 是否存在
- 屬於 **假 handoff**

**要求**

| 規則 | 說明 |
|---|---|
| Card-centric Queue | Queue item 只能是 Research Card `id`（沿用 `{ id, addedFrom }`） |
| Check ≠ Queue item | Investment Check `id` **不得**直接成為 Queue item |
| 先有合法 Card | handoff 前必須已有有效 `researchRef`，且 Card 檔案存在 |
| Reuse queue API | 必須使用既有 `/api/queue` 與 `WorkflowEngine.ensureInQueue` / server `Ensure-QueueItem` |
| 去重 | 同一 Card id 重複 handoff → `added = false`，不產生 duplicate |
| Check 保留 | handoff 後 Investment Check **必須仍存在**；可標記 `EscalatedToQueue`，不可刪除 |
| 不重設 Queue | 不得重新設計 Research Queue 結構或改為 news/check-centric |

建議 `addedFrom` 值（implementation 可採用其一，acceptance 需可辨識）：

- `Investment Check`，或
- `InvestmentCheck:<checkId>`

不得因此新增第二套 Queue schema。

### C. Research → Investment Check Assessment

**現況（Gap Audit）**

- Check schema **無** assessment / history
- 無 SUPPORTED / CHALLENGED / CHANGED / UNKNOWN 回寫 API
- 不可把 Research Conclusion.status 或 Meaning Gate 欄位充數

**要求**

建立 **獨立** 的 Investment Check Assessment（與 Thesis evolution、Meaning Gate、Research Conclusion 分層）。

允許的 `status` **僅**：

| Status | 意義（對 Check 問題的研究回寫） |
|---|---|
| `SUPPORTED` | 研究結果支持該投資檢查問題／假設方向 |
| `CHALLENGED` | 研究結果挑戰該問題／假設 |
| `CHANGED` | 研究結果改變對該問題的理解／判斷框架（非自動改 Thesis） |
| `UNKNOWN` | 證據不足，尚無法判斷 |

每筆 Assessment **至少**包含：

| 欄位 | 類型 | 說明 |
|---|---|---|
| `status` | enum | SUPPORTED \| CHALLENGED \| CHANGED \| UNKNOWN |
| `researchRef` | string | 回寫時使用的 Research Card id |
| `evidenceRefs` | array | 可追溯的 evidence 參考（見 Data Model） |
| `note` | string | 人類可讀說明（非買賣指令） |
| `asOf` | string (date) | 評估所依據的日期 |
| `createdAt` | string (datetime) | 寫入時間 |

Investment Check **必須**保留 `assessmentHistory`（陣列，append-only 累積）。  
最新一筆可同時鏡射為 `latestAssessment`（optional convenience；history 為 Source of Truth）。

**禁止**

- 把 `researchConclusion.status`（如 `uncertain`）直接當成 Assessment
- 重用 Meaning Gate 的 Supported / Challenged / Shift / NewQuestion / Opportunity
- Assessment 觸發或暗示 BUY / SELL / ADD / EXIT
- Assessment 自動修改 Thesis 或 Decision History
- 跳過 Human Gate

---

## 3. Existing Capability Reuse

| 能力 | 路徑 / API | Sprint 111 用法 |
|---|---|---|
| Investment Check store | `data/investment-checks.json` | 擴充欄位；不換檔案 |
| Investment Check API | `GET/POST /api/investment-check` | 新增 actions（link / handoff / assess）；保留 add / updateStatus / close |
| Research Card | `research/<id>/card.json` | **只讀驗證存在**；不改 schema |
| Research Queue | `data/research-queue.json` `{ items: [{ id, addedFrom }] }` | 不變結構 |
| Queue write | `POST /api/queue` + `Ensure-QueueItem` | handoff 唯一寫入路徑 |
| Client queue helper | `WorkflowEngine.ensureInQueue(id, source)` | UI / 前端手遞優先 reuse |
| Meaning Gate | `js/investment-meaning-gate.js` | **不改**其欄位語意；不建立 Assessment |
| Candidate Gate | `/api/candidate-gate` | 不在本 Sprint 重寫；No Meaning Change → 不建 Check 的既有行為需 regression 鎖住 |

**Reuse > Modify > Add.**  
優先：在既有 `/api/investment-check` 增加 action，而不是新 microservice 或新 DB。

---

## 4. Data Model

### 4.1 Investment Check（擴充，向後相容）

既有欄位保留。Sprint 111 **新增**（皆 optional 至首次使用）：

```text
researchRef: string | null
  — Research Card id；未 link 前為 null

latestAssessment: object | null
  — 最新一筆 Assessment 的鏡射（optional）

assessmentHistory: array
  — Assessment 物件列表；append-only；預設 []
```

既有 `status` 枚舉保留：

```text
Pending | Open | EscalatedToQueue | Closed
```

`EscalatedToQueue` 表示「已正式 handoff 到 Queue（或至少完成合法 handoff 流程）」，**不是** Queue item 本身。

### 4.2 Assessment object

```json
{
  "status": "SUPPORTED",
  "researchRef": "cpo",
  "evidenceRefs": [
    {
      "class": "FACT",
      "newsRef": "https://example.example/evidence",
      "claim": "optional short claim text",
      "source": "optional"
    }
  ],
  "note": "Human-readable note. Not a trade instruction.",
  "asOf": "2026-09-26",
  "createdAt": "2026-09-26T10:00:00+08:00"
}
```

`evidenceRefs` 最低要求：

- 必須是 array（可為空，但空陣列時 `status` 通常應為 `UNKNOWN`——implementation 可 soft-warn，acceptance 要求「可追溯」時至少能保存非空 refs）
- 每筆建議含可追溯 key：`newsRef` 與／或 `claim`；`class` 若存在必須是證據分類語意（FACT/ESTIMATE/INFERENCE/UNKNOWN），**不是**買賣動作

### 4.3 Research Queue（不變）

```json
{
  "items": [
    { "id": "<researchCardId>", "addedFrom": "Investment Check" }
  ]
}
```

禁止：

```json
{ "id": "check-....", "addedFrom": "..." }
```

除非該字串恰好也是合法 Research Card id（不得用 Check id 冒充）。

### 4.4 Research Card（不變）

不修改 `card.json` 必填結構。  
Linkage / handoff 只要求：

```text
Test-Path research/<researchRef>/card.json
```

---

## 5. API / Contract

全部掛在既有 `POST /api/investment-check`（建議），body 含 `action`。  
（若 implementation 選擇獨立 path，須在實作 PR 註明，但仍須滿足下列語意。）

### 5.1 `action: linkResearch`

**Request**

```json
{
  "action": "linkResearch",
  "id": "<checkId>",
  "researchRef": "<existingCardId>"
}
```

**Rules**

1. Check 必須存在  
2. `research/<researchRef>/card.json` 必須存在，否則 **404/400**，不寫入  
3. 成功：寫入 `researchRef`，更新 `updatedAt`  
4. 不建立 Card；不寫 Queue  

**Response（成功）**

```json
{ "ok": true, "item": { "...check with researchRef..." }, "items": [ ... ] }
```

### 5.2 `action: handoffToQueue`（名稱可微調，語意固定）

**Request**

```json
{
  "action": "handoffToQueue",
  "id": "<checkId>"
}
```

**Rules**

1. Check 必須存在  
2. Check 必須已有非空 `researchRef`  
3. Card 檔案必須存在，否則失敗  
4. 呼叫既有 Queue ensure（server `Ensure-QueueItem` 或等價）：以 **Card id** 入列  
5. 重複 handoff：Queue 不去重失敗；回傳 `queueAdded: false`  
6. Check status → `EscalatedToQueue`（若尚未 Closed）  
7. Check **不得刪除**  

**Response（成功）**

```json
{
  "ok": true,
  "item": { "...check..." },
  "items": [ ... ],
  "queueAdded": true,
  "queueItems": [ ... ]
}
```

### 5.3 `action: addAssessment`

**Request**

```json
{
  "action": "addAssessment",
  "id": "<checkId>",
  "assessment": {
    "status": "SUPPORTED",
    "researchRef": "<cardId>",
    "evidenceRefs": [ ... ],
    "note": "...",
    "asOf": "2026-09-26"
  }
}
```

**Rules**

1. `status` 必須是四枚舉之一，否則拒絕  
2. `researchRef` 必須存在且 Card 存在（建議要求與 Check.researchRef 一致，或允許明確覆寫並寫入 history）  
3. Append 到 `assessmentHistory`；設定 `createdAt`（server 產生）  
4. 更新 `latestAssessment`（若採用）  
5. **不**寫入买卖建議欄位；**不**改 Thesis / Decision History  

### 5.4 既有 actions（保留）

- `add` — 建立 Check（入口）  
- `updateStatus` / `close` — 狀態維護  

`updateStatus` 單獨設為 `EscalatedToQueue` **不足以**滿足本 SPEC 的 handoff；正式 handoff 必須走 `handoffToQueue`（或等價會寫 Queue 的路徑）。

### 5.5 Queue API（不改契約）

```text
POST /api/queue
{ "id": "<researchCardId>", "addedFrom": "Investment Check" }
```

---

## 6. UI behavior

### 6.1 Investment Check card

在既有 Today Investment Check UI（`js/investment-check.js`）上 **最小增量**：

1. **Link Research Card**
   - 可輸入或選擇既有 Card id（實作可先用 prompt / 既有 research 清單）  
   - 成功顯示 `researchRef`  
   - 失敗顯示錯誤（Card 不存在）

2. **正式進 Research Queue**
   - 取代目前「只改 status + 開頁」的假 handoff  
   - 無 `researchRef` 時禁用或先要求 link  
   - 成功後可導向 Queue 頁；Check 仍顯示在列表（Escalated 可視為非 Open 篩選——若今日只顯示 Open，Escalated 可不在 Open 列表，但 **資料必須仍在 store**）

3. **Assessment（最小）**
   - 允許對已 link 的 Check 新增一筆 Assessment（四狀態）  
   - 顯示 latest + history 摘要  
   - 文案必須強調：不是買賣建議  

### 6.2 禁止 UI 行為

- 一鍵「建立新 Research Card 並 link」（本 Sprint non-goal）  
- 顯示 BUY / SELL / ADD / EXIT 按鈕或等價文案作為 Assessment 結果  
- 讓 Investment Check id 出現在 Queue 列表充數  

---

## 7. Workflow

Canonical flow（本 SPEC）：

```text
Event
→ Evaluation
→ Meaning Change
→ Today
→ Investment Check          （Human 建立入口；非自動估值）
→ Research Card             （A. link 既有 Card）
→ Research Queue            （B. Card-centric handoff）
→ Research
→ Evidence
→ Investment Check Assessment   （C. SUPPORTED|CHALLENGED|CHANGED|UNKNOWN）
```

狀態機（Check）：

```text
Pending / Open
    → (linkResearch) 仍 Pending/Open，帶 researchRef
    → (handoffToQueue) EscalatedToQueue，Queue 含 card id
    → (addAssessment) 任意非 Closed 狀態可累積 history（Closed 後是否允許：預設允許 append history，不重開買賣）
    → Closed
```

---

## 8. Human Gate

| 閘門 | 規則 |
|---|---|
| Check 建立 | 仍由使用者從 Attention / 明確動作建立；本 Sprint 不新增自動建 Check |
| Card link | 使用者選擇既有 Card；系統不自動挑 Card |
| Queue handoff | 使用者觸發；系統驗證 Card 後才入列 |
| Assessment | 使用者（或明確研究回寫動作）寫入；不因 Brief 自動評估 |
| Decision | Assessment **不**等於 Decision；不跨越 Decision / Position Playbook Human Gate |

**No Meaning Change → 不建立 Investment Check**  
既有 Meaning Gate / Today 行為必須保留；本 Sprint 不放寬。

---

## 9. Acceptance Tests

至少驗證：

| # | Case | Expected |
|---|---|---|
| 1 | 既有 Research Card 可被 Investment Check link | PASS；`researchRef` 寫入 |
| 2 | 不存在的 Research Card linkage | FAIL（明確錯誤）；Check 不被錯誤寫入無效 ref |
| 3 | link 後 `researchRef` 正確保存 | reload store 後仍正確 |
| 4 | 已 link 的合法 Card 可正式進 Research Queue | `research-queue.json` 出現該 Card `id` |
| 5 | duplicate handoff | Queue item 不重複；`queueAdded` 第二次為 false |
| 6 | handoff 後 Investment Check 仍存在 | store 仍含該 `checkId`；status 可為 EscalatedToQueue |
| 7 | Assessment 可寫入 Investment Check | history 長度 +1 |
| 8 | 四種 Assessment status 全部可用 | SUPPORTED / CHALLENGED / CHANGED / UNKNOWN 皆可寫入 |
| 9 | Assessment history 累積 | 連續兩筆皆保留，順序可驗證 |
| 10 | evidenceRefs 可追溯 | 寫入後可讀回 refs（含 newsRef/claim 等） |
| 11 | 不產生 BUY / SELL / ADD / EXIT | API/UI/資料無交易指令欄位或輸出 |
| 12 | No Meaning Change 不建立 Investment Check | 既有 Meaning Gate regression；本 Sprint 不新增自動建立路徑 |
| 13 | P2-105～P2-110 regression 不受破壞 | 至少跑既有 p2-105 / p2-106 / p2-108 / p2-109 / p2-110（或專案當前對應測試入口）且不得因本 Sprint 修改 NI/Linking |

測試必須在 **isolated temp root** 執行，**不得**覆蓋使用者 dirty 的 production `data/research-queue.json` / `data/investment-checks.json` 內容作為測試副作用。

---

## 10. Regression / Safety

| 區域 | 規則 |
|---|---|
| Handbook | 不修改 |
| P2-110 / Linking | 不修改 `scripts/link-news-events.py` 與相關 NI 行為 |
| Morning Brief / Today | 除非 blocker；本 SPEC **不要求**改 Brief/Today 結構 |
| Research Card schema | 不破壞 |
| Research Queue schema | 不重新設計 |
| Dirty working tree | implementation 不得 reset/clean/stash/checkout；不得覆蓋無關 dirty 檔 |
| Evidence Gate / Discovery / NI | 非本 Sprint scope |

---

## 11. Non-goals

- 不修改 Handbook  
- 不修改 / 重開 P2-110  
- 不重新設計 Morning Brief  
- 不重新設計 Today  
- 不新增 News/Event DB  
- 不新增 Discovery  
- 不新增 News Intelligence  
- 不新增 scoring system  
- 不自動 BUY / SELL / ADD / EXIT  
- 不自動修改 Thesis  
- 不修改 Decision History  
- 不跨越 Human Gate  
- 不自動建立 Research Card  
- 不把 Investment Check 變成 Queue 主體  
- 不把 Meaning Gate 欄位或 Research Conclusion.status 重用為 Assessment  

---

## 12. Implementation order

嚴格順序（Reuse 優先）：

1. **Data model + API：`linkResearch`**  
   - Check 存 `researchRef`；拒絕 missing card  
2. **API + UI：`handoffToQueue`**  
   - 接上 `/api/queue` / `Ensure-QueueItem`；修假 escalation  
3. **API + UI：`addAssessment` + history**  
   - 四狀態；evidenceRefs；append history  
4. **Acceptance tests（§9）**  
5. **Regression：P2-105～P2-110 + No Meaning Change 不建 Check**  

每一步完成後再進入下一步；不得一次重寫 WorkflowEngine / Queue。

---

## 13. Consistency notes

### 13.1 Handbook

| Handbook | SPEC 對齊 |
|---|---|
| H5 Research Queue Principle | Queue 只收值得研究、且以研究主題（Card）為單位 |
| Ch.7 Research Card / Loop | Check → Card → Queue → Research → Evidence → Assessment |
| Ch.7 Thesis Evolution | Support/Challenge/Change 在 Thesis 層；本 SPEC Assessment 是 Check 層，**分開** |
| Ch.8 Decision ≠ 自動買賣 | Assessment 不產生交易指令；Human Gate 保留 |

### 13.2 現有架構

| 現有 | SPEC |
|---|---|
| Queue `{ id, addedFrom }` | 保持 |
| Check entry-only | 保持；僅擴充 link / handoff / assessment |
| Escalation 假 handoff | 改為真 handoff（implementation 階段） |
| Meaning Gate 枚舉 | 不重用為 Assessment |

---

## Document control

| 項目 | 值 |
|---|---|
| SPEC path | `docs/Phase 2 Sprint 111 Investment Meaning Research Loop SPEC.md` |
| Version | 1.0 |
| Created | 2026-09-26 |
| Based on | P2-111 Step 1 Gap Audit PASS |
| Implementation | **Not started in this document write** |
