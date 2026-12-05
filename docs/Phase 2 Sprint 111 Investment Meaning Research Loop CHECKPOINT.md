# Phase 2 Sprint 111 — Investment Meaning Research Loop
**CHECKPOINT**

| 欄位 | 內容 |
|---|---|
| Status | **PASS** |
| Checkpoint date | 2026-09-26 |
| SPEC | `docs/Phase 2 Sprint 111 Investment Meaning Research Loop SPEC.md`（v1.0） |
| Commit | `6d364af` — `feat: complete P2-111 investment meaning research loop` |
| Full hash | `6d364af7f9410ea5b580daff3d054d0323fed30d` |

**Subordinate to Investor Twin Handbook V2.0.**  
**This checkpoint freezes the verified P2-111 Investment Meaning → Research Loop.**  
**It does not reopen Morning Brief, Today, P2-110, Discovery, or NI.**

---

## 1. Verdict

**P2-111 PASS.**

Closed the three prior breakpoints:

1. Investment Check → link existing Research Card (`researchRef`)
2. Formal handoff into Research Queue (Card-centric; not Check-as-queue-item)
3. Research → Investment Check Assessment (independent of Research Conclusion.status)

Human Gate remains mandatory. No BUY / SELL / ADD / EXIT.

---

## 2. Delivered scope (A → B → C)

| Block | Capability | Result |
|---|---|---|
| **A** | Investment Check ↔ Research Card linkage | PASS — existing Card only; missing Card rejected; no auto-create |
| **B** | Investment Check → Research Queue handoff | PASS — `Ensure-QueueItem` / Card `id`; duplicate-safe; Check retained (`EscalatedToQueue`) |
| **C** | Research → Investment Check Assessment | PASS — `SUPPORTED` / `CHALLENGED` / `CHANGED` / `UNKNOWN` + history |

Assessment retains: `researchRef`, `evidenceRefs`, `note`, `asOf`, `createdAt`, and append-only `assessmentHistory` / `latestAssessment`.

---

## 3. Commit boundary (selective)

Only these four files were committed in `6d364af`:

| File | Role |
|---|---|
| `serve.ps1` | `linkResearch` / `handoffToQueue` / `addAssessment` + forbid guard (UTF-8 BOM for CJK tokens) |
| `js/investment-check.js` | Link / formal handoff / Assessment UI |
| `docs/Phase 2 Sprint 111 Investment Meaning Research Loop SPEC.md` | SPEC v1.0 |
| `tests/p2-111-investment-meaning-research-loop.ps1` | Acceptance 1–13 (isolated temp root) |

Not in commit (intentionally left dirty / runtime):

- `data/investment-checks.json`
- `data/research-queue.json`
- `tmp/*`
- all P2-105～P2-110 and other unrelated dirty working-tree files

---

## 4. Acceptance Tests 1–13

| # | Case | Result |
|---|---|---|
| 1 | Existing Research Card can be linked | **PASS** |
| 2 | Missing Research Card linkage rejected | **PASS** |
| 3 | `researchRef` persists after reload | **PASS** |
| 4 | Linked Card enters Research Queue | **PASS** |
| 5 | Duplicate handoff does not duplicate Queue item | **PASS** |
| 6 | Investment Check retained after handoff | **PASS** |
| 7 | Assessment writable on Investment Check | **PASS** |
| 8 | All four Assessment statuses usable | **PASS** |
| 9 | Assessment history accumulates | **PASS** |
| 10 | `evidenceRefs` traceable | **PASS** |
| 11 | No BUY / SELL / ADD / EXIT produced | **PASS** |
| 12 | No Meaning Change does not create Investment Check | **PASS** |
| 13 | P2-105～P2-110 regression not broken | **PASS** |

Harness: `tests/p2-111-investment-meaning-research-loop.ps1` → OK.

Forbidden-guard probe (post-blocker fix): `buy` / `sell` / `add position` / `exit` / `加碼` / `減碼` / `應該買` / `應該賣` all **BLOCK**; normal non-trade notes **ALLOW**.

---

## 5. Regression — P2-105～P2-110

| Suite | Result |
|---|---|
| P2-105 exec / Global∪Taiwan alignment | **PASS** |
| P2-106 Today semantic cleanup | **PASS** |
| P2-108 Global discovery evidence candidate retention | **PASS** |
| P2-109 Trump–Xi E2E verification | **PASS** |
| P2-110 Claim-aware event linking | **PASS** |

（無獨立 `tests/p2-107*`；SPEC §9 #13 未要求 p2-107。）

---

## 6. Scope / Non-goals (frozen)

### In scope (done)

- Investment Check ↔ existing Research Card linkage
- Formal Queue handoff (Card-centric)
- Assessment write-back + history
- SPEC + acceptance + selective commit freeze

### Non-goals (unchanged; not done in P2-111)

- 不修改 Handbook
- 不修改 / 重開 P2-110
- 不重新設計 Morning Brief
- 不重新設計 Today
- 不新增 News/Event DB、Discovery、News Intelligence、scoring
- 不自動 BUY / SELL / ADD / EXIT
- 不自動修改 Thesis / Decision History
- 不跨越 Human Gate
- 不自動建立 Research Card
- 不把 Investment Check 變成 Queue 主體
- 不把 Meaning Gate 或 Research Conclusion.status 重用為 Assessment
- 不重寫 WorkflowEngine

---

## 7. Deferred — next independent investigation

**2026-09-26 Morning Brief 問題** is **out of P2-111 scope**.

It is recorded here as the **next independent investigation**, not as a P2-111 residual or blocker.

- Do **not** reopen P2-111 for Brief fixes.
- Do **not** treat Brief quality work as part of this checkpoint.
- Open a separate track / sprint when investigating the 2026-09-26 Morning Brief issue.

---

## 8. Safety notes from freeze audit

- Production `serve.ps1` header restored (knowledge-index / port 8765 / cleanup / Tailscale); P2-111 body retained.
- Forbidden-list semantics restored (including CJK); UTF-8 BOM used so Windows PowerShell 5.x parses tokens correctly.
- Acceptance temp serve writes UTF-8 BOM so CJK forbid tokens remain parseable in isolated harness.

---

## Document control

| 項目 | 值 |
|---|---|
| Path | `docs/Phase 2 Sprint 111 Investment Meaning Research Loop CHECKPOINT.md` |
| Companion SPEC | `docs/Phase 2 Sprint 111 Investment Meaning Research Loop SPEC.md` |
| Freeze commit | `6d364af` |
| Status | PASS |
| Next | Independent investigation: **2026-09-26 Morning Brief**（not P2-111） |
