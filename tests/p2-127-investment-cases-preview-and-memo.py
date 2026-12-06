#!/usr/bin/env python3
"""End-to-end acceptance test for D-017: Investment Cases Pre-Earnings Preview & Pre-Decision Memo Audit.

Verifies:
1. Both new SKILL.md specs (`earnings-preview-brief` & `decision-memo-audit`) enforce
   constitutional guardrails (Impact ≠ Recommendation, 4-class evidence, [UNSOURCED],
   public-only D-004, zero paid MCP dependencies).
2. `scripts/run-earnings-review-ai.py --mode preview`:
   - Exit 10 on missing GEMINI_API_KEY
   - Isolated temp workspace offline-mock writes ONLY to research/_earnings_drafts/<id>-preview-<date>/
   - Deterministically anchors Base / Buy Under from model-builder-engine.py
   - `list-drafts` returns kind='preview' and `approve` appends card note without mutating investment-cases.json
3. `scripts/run-decision-memo-ai.py`:
   - Exit 10 on missing GEMINI_API_KEY
   - Strictly READ-ONLY (SHA-256 unchanged on investment-cases.json, thesis, card)
   - Deterministic readiness gate: BLOCKED_FIX_MODEL / NEEDS_VERIFICATION (with >90d staleness) / READY_FOR_HUMAN_DECISION
   - Recommendation sanitizer removes sell-side buy/sell terms
4. `serve.ps1` zero PowerShell AST syntax errors + both new routes wired
5. Frontend JS/CSS/HTML wiring (`js/earnings-review-ui.js`, `js/decision-memo-ui.js`,
   `js/workflow-engine.js`, `index.html`, `style.css`).
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ER_RUNNER = os.path.join(REPO_ROOT, "scripts", "run-earnings-review-ai.py")
DM_RUNNER = os.path.join(REPO_ROOT, "scripts", "run-decision-memo-ai.py")


def read_text(rel_path: str) -> str:
    full = os.path.join(REPO_ROOT, rel_path)
    assert os.path.isfile(full), f"Missing file: {rel_path}"
    with open(full, encoding="utf-8-sig") as fh:
        return fh.read()


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        h.update(fh.read())
    return h.hexdigest()


def run_cli(script_path: str, args: list[str], env_override: dict[str, str | None] | None = None) -> tuple[int, dict]:
    env = os.environ.copy()
    if env_override:
        for k, v in env_override.items():
            if v is None:
                env.pop(k, None)
            else:
                env[k] = v
    proc = subprocess.run(
        [sys.executable, script_path, *args],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        check=False,
    )
    out = proc.stdout.strip()
    payload = json.loads(out) if out else {}
    return proc.returncode, payload


def check_balanced_braces(js_text: str) -> None:
    depth = 0
    for ch in js_text:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            assert depth >= 0, "Unbalanced closing brace"
    assert depth == 0, f"Unbalanced braces: depth={depth}"


def make_base_case(
    case_id: str,
    user_confirmed: bool = True,
    updated_at: str = "2026-12-01",
    current_price: float = 135.0,
    with_playbook: bool = True,
    open_verify: bool = False,
) -> dict:
    return {
        "id": case_id,
        "title": f"Test Case {case_id}",
        "company": {"name": "TestCo", "ticker": "9999", "currency": "TWD"},
        "researchIds": ["demo-card"],
        "thesisId": "demo-th",
        "origin": {"createdAt": updated_at, "updatedAt": updated_at},
        "thesis": {
            "toBeVerified": [{"text": "Verify Q4 yield", "status": "open"}] if open_verify else [],
            "killCriteria": ["毛利率連兩季低於 25%"] if with_playbook else [],
        },
        "valuationProfile": {
            "primaryMethod": "Historical PE",
            "secondaryMethod": "Forward PE",
            "crossCheckMethod": "PB / ROE",
            "userConfirmed": user_confirmed,
        },
        "valuation": {
            "marginOfSafety": 0.2,
            "currentPrice": current_price,
            "methodInputs": {
                "Historical PE": {
                    "referenceEPS": {"value": 10.0, "sourceType": "external", "asOf": updated_at},
                    "historicalPEBear": {"value": 14.0, "sourceType": "user", "asOf": updated_at},
                    "historicalPEBase": {"value": 18.0, "sourceType": "user", "asOf": updated_at},
                    "historicalPEBull": {"value": 22.0, "sourceType": "user", "asOf": updated_at},
                },
                "Forward PE": {
                    "forwardEPS": {"value": 12.0, "sourceType": "external", "asOf": updated_at},
                    "reasonablePE": {"value": 18.0, "sourceType": "user", "asOf": updated_at},
                },
                "PB / ROE": {
                    "BVPS": {"value": 50.0, "sourceType": "external", "asOf": updated_at},
                    "ROE": {"value": 0.25, "sourceType": "external", "asOf": updated_at},
                    "reasonablePB": {"value": 3.5, "sourceType": "user", "asOf": updated_at},
                },
            },
        },
        "positionPlaybook": {
            "targetPosition": "10%" if with_playbook else None,
            "initialPosition": "3%" if with_playbook else None,
            "entryTriggers": ["現價低於 Buy Under 144 元分批評估"] if with_playbook else [],
            "monitoringItems": ["毛利率與 OCF | demo-card"] if with_playbook else [],
        },
    }


def main() -> int:
    # 1. Spec guardrails check
    prev_spec = read_text("workflows/earnings-review/skills/earnings-preview-brief/SKILL.md")
    memo_spec = read_text("workflows/model-builder/skills/decision-memo-audit/SKILL.md")
    for name, content in (("earnings-preview-brief", prev_spec), ("decision-memo-audit", memo_spec)):
        for tok in ("Impact ≠ Recommendation", "[FACT]", "[INFERENCE]", "[UNKNOWN]", "[UNSOURCED]", "public-only (D-004)"):
            assert tok in content, f"{name} missing guardrail token: {tok}"
        for forbidden in ("mcp__capiq", "mcp__factset", "mcp__lseg"):
            assert forbidden not in content, f"{name} contains forbidden paid MCP: {forbidden}"

    assert "Hindsight Bias" in prev_spec and "Pre-Earnings Checklist" in prev_spec
    assert "Pre-Mortem" in memo_spec and "BLOCKED_FIX_MODEL" in memo_spec

    # 2. Isolated workspace tests for both preview & decision-memo
    with tempfile.TemporaryDirectory(prefix="it_d017_test_") as tmp:
        shutil.copytree(os.path.join(REPO_ROOT, "workflows"), os.path.join(tmp, "workflows"))
        os.makedirs(os.path.join(tmp, "data", "theses"), exist_ok=True)
        os.makedirs(os.path.join(tmp, "research", "demo-card"), exist_ok=True)

        card_path = os.path.join(tmp, "research", "demo-card", "card.json")
        notes_path = os.path.join(tmp, "research", "demo-card", "notes.json")
        timeline_path = os.path.join(tmp, "research", "demo-card", "timeline.json")
        thesis_path = os.path.join(tmp, "data", "theses", "demo-th.json")
        cases_path = os.path.join(tmp, "data", "investment-cases.json")

        with open(card_path, "w", encoding="utf-8") as f:
            json.dump({"id": "demo-card", "thesisId": "demo-th", "title": "Demo Card"}, f)
        with open(notes_path, "w", encoding="utf-8") as f:
            json.dump({"notes": [{"date": "2026-10-01", "text": "Initial note"}]}, f)
        with open(timeline_path, "w", encoding="utf-8") as f:
            json.dump({"timeline": [{"date": "2026-10-01", "event": "Initial event"}]}, f)
        with open(thesis_path, "w", encoding="utf-8") as f:
            json.dump({
                "thesisId": "demo-th",
                "keyIndicators": ["毛利率維持 27%+"],
                "invalidationConditions": ["毛利率結構性低於 25%"],
                "status": "active",
                "confidence": "medium",
            }, f, ensure_ascii=False)
        with open(cases_path, "w", encoding="utf-8") as f:
            json.dump({
                "schemaVersion": "1.0",
                "updated": "2026-12-01",
                "cases": [
                    make_base_case("case-ready", user_confirmed=True, updated_at="2026-12-01", current_price=135.0, with_playbook=True, open_verify=False),
                    make_base_case("case-stale", user_confirmed=True, updated_at="2026-06-01", current_price=210.0, with_playbook=False, open_verify=True),
                    make_base_case("case-blocked", user_confirmed=False, updated_at="2026-12-01", current_price=135.0, with_playbook=True, open_verify=False),
                ],
            }, f, ensure_ascii=False)

        cases_hash_before = sha256_file(cases_path)
        thesis_hash_before = sha256_file(thesis_path)
        card_hash_before = sha256_file(card_path)

        # 2a. Pre-Earnings Preview: missing key -> exit 10
        rc, pay = run_cli(ER_RUNNER, ["--root", tmp, "--mode", "preview", "--case-id", "case-ready", "--period", "2026Q4"], env_override={"GEMINI_API_KEY": None})
        assert rc == 10 and pay.get("error") == "missing_api_key", f"Expected exit 10, got {rc} {pay}"

        # 2b. Pre-Earnings Preview: offline mock writes ONLY local draft
        rc, pay = run_cli(ER_RUNNER, ["--root", tmp, "--mode", "preview", "--case-id", "case-ready", "--period", "2026Q4", "--offline-mock"])
        assert rc == 0 and pay.get("ok") is True, f"Preview failed: {rc} {pay}"
        res = pay["result"]
        assert res["kind"] == "preview" and res["checklistCount"] >= 3
        draft_dir = os.path.join(tmp, res["draftDir"])
        assert os.path.isfile(os.path.join(draft_dir, "preview.draft.json"))
        assert os.path.isfile(os.path.join(draft_dir, "earnings-preview.md"))
        with open(os.path.join(draft_dir, "preview.draft.json"), encoding="utf-8") as fh:
            prev_json = json.load(fh)
        assert prev_json["modelBaseline"]["base"] == 180.0
        assert prev_json["modelBaseline"]["buyUnder"] == 144.0

        # Canonical files untouched before Human Gate approval
        assert sha256_file(cases_path) == cases_hash_before
        assert len(json.load(open(notes_path, encoding="utf-8"))["notes"]) == 1

        # list-drafts includes kind='preview'
        rc, list_pay = run_cli(ER_RUNNER, ["--root", tmp, "--mode", "list-drafts"])
        assert rc == 0 and list_pay.get("ok") is True
        assert any(d.get("kind") == "preview" and d.get("draftId") == res["draftId"] for d in list_pay["drafts"])

        # Human Gate approve preview -> appends card note, never mutates investment-cases.json
        rc, app_pay = run_cli(ER_RUNNER, ["--root", tmp, "--mode", "approve", "--draft-id", res["draftId"]])
        assert rc == 0 and app_pay["approval"]["cardUpdated"] is True and app_pay["approval"]["caseUpdated"] is False
        assert sha256_file(cases_path) == cases_hash_before
        assert len(json.load(open(notes_path, encoding="utf-8"))["notes"]) == 2

        # 3a. Decision Memo Audit: missing key -> exit 10
        rc, pay = run_cli(DM_RUNNER, ["--root", tmp, "--case-id", "case-ready"], env_override={"GEMINI_API_KEY": None})
        assert rc == 10 and pay.get("error") == "missing_api_key", f"Expected exit 10, got {rc} {pay}"

        # 3b. Ready case -> READY_FOR_HUMAN_DECISION + BELOW_BUY_UNDER
        rc, pay = run_cli(DM_RUNNER, ["--root", tmp, "--case-id", "case-ready", "--offline-mock"])
        assert rc == 0 and pay.get("ok") is True
        memo_ready = pay["memo"]
        assert memo_ready["readOnly"] is True
        assert memo_ready["deterministicAudit"]["readinessStatus"] == "READY_FOR_HUMAN_DECISION"
        assert memo_ready["deterministicAudit"]["valuation"]["priceVsBuyUnderStatus"] == "BELOW_BUY_UNDER"
        assert memo_ready["deterministicAudit"]["valuation"]["base"] == 180.0
        assert memo_ready["deterministicAudit"]["valuation"]["buyUnder"] == 144.0
        assert len(memo_ready["preMortemRisks"]) >= 2

        # 3c. Stale + incomplete playbook + above buyUnder -> NEEDS_VERIFICATION + isStale True
        rc, pay = run_cli(DM_RUNNER, ["--root", tmp, "--case-id", "case-stale", "--offline-mock"])
        assert rc == 0 and pay.get("ok") is True
        det_stale = pay["memo"]["deterministicAudit"]
        assert det_stale["readinessStatus"] == "NEEDS_VERIFICATION"
        assert det_stale["staleness"]["isStale"] is True
        assert det_stale["valuation"]["priceVsBuyUnderStatus"] == "ABOVE_BUY_UNDER"

        # 3d. Unconfirmed valuationProfile -> BLOCKED_FIX_MODEL
        rc, pay = run_cli(DM_RUNNER, ["--root", tmp, "--case-id", "case-blocked", "--offline-mock"])
        assert rc == 0 and pay.get("ok") is True
        assert pay["memo"]["deterministicAudit"]["readinessStatus"] == "BLOCKED_FIX_MODEL"

        # Strictly READ-ONLY verification after all 3 Decision Memo runs
        assert sha256_file(cases_path) == cases_hash_before
        assert sha256_file(thesis_path) == thesis_hash_before
        assert sha256_file(card_path) == card_hash_before

    # 3e. Sanitizer unit check
    spec = importlib.util.spec_from_file_location("run_decision_memo_ai", DM_RUNNER)
    dm_mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(dm_mod)
    cleaned, hits = dm_mod.sanitize_no_recommendation("建議進場並給予買進評級，目標價 999 元。")
    assert len(hits) >= 3 and "建議進場" not in cleaned and "買進評級" not in cleaned and "目標價" not in cleaned

    # 4. serve.ps1 PowerShell AST syntax check & route presence
    serve_text = read_text("serve.ps1")
    for route in ("/api/earnings-review/preview", "/api/decision-memo/run", "Invoke-DecisionMemoRunner"):
        assert route in serve_text, f"Missing route/helper in serve.ps1: {route}"
    ps_check = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-Command",
            "$e=$null; [void][System.Management.Automation.Language.Parser]::ParseFile('serve.ps1',[ref]$null,[ref]$e); if($e.Count -gt 0){ $e | ForEach-Object { Write-Error $_.Message }; exit 1 }",
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert ps_check.returncode == 0, f"serve.ps1 syntax error: {ps_check.stderr}"

    # 5. Frontend JS/CSS/HTML checks
    er_ui = read_text("js/earnings-review-ui.js")
    dm_ui = read_text("js/decision-memo-ui.js")
    wf_js = read_text("js/workflow-engine.js")
    index_html = read_text("index.html")
    css_text = read_text("style.css")

    check_balanced_braces(er_ui)
    check_balanced_braces(dm_ui)
    assert "/api/earnings-review/preview" in er_ui and "erTabPreview" in er_ui
    assert "/api/decision-memo/run" in dm_ui and "prefillDecisionForm" in dm_ui and "prefillPlaybookForm" in dm_ui
    assert "data-case-decision-memo-btn" in wf_js and "DecisionMemoUI.bindToCaseContainer" in wf_js
    assert "js/decision-memo-ui.js?v=ds11" in index_html and "js/earnings-review-ui.js?v=ds11" in index_html
    assert ".er-mode-tabs" in css_text and ".dm-panel" in css_text

    print("PASS: p2-127-investment-cases-preview-and-memo (D-017)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
