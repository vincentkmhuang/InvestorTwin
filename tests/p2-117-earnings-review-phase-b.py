#!/usr/bin/env python3
"""End-to-end acceptance test for Phase B Earnings Review AI Pipeline & UI (D-010)."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNNER_PATH = os.path.join(REPO_ROOT, "scripts", "run-earnings-review-ai.py")


def run_cli(args: list[str], env_override: dict[str, str | None] | None = None) -> tuple[int, dict]:
    env = os.environ.copy()
    if env_override:
        for k, v in env_override.items():
            if v is None:
                env.pop(k, None)
            else:
                env[k] = v
    proc = subprocess.run(
        [sys.executable, RUNNER_PATH, *args],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        check=False,
    )
    payload = json.loads(proc.stdout.strip()) if proc.stdout.strip() else {}
    return proc.returncode, payload


def main() -> int:
    # 1. Isolated temp workspace end-to-end test
    with tempfile.TemporaryDirectory(prefix="investortwin_er_test_") as tmp:
        shutil.copytree(os.path.join(REPO_ROOT, "workflows"), os.path.join(tmp, "workflows"))
        os.makedirs(os.path.join(tmp, "data", "theses"), exist_ok=True)
        os.makedirs(os.path.join(tmp, "research", "demo-card"), exist_ok=True)

        with open(os.path.join(tmp, "research", "demo-card", "card.json"), "w", encoding="utf-8") as f:
            json.dump({"id": "demo-card", "thesisId": "demo-th", "title": "Demo Card"}, f)
        with open(os.path.join(tmp, "research", "demo-card", "notes.json"), "w", encoding="utf-8") as f:
            json.dump({"notes": [{"date": "2026-09-01", "text": "Initial note"}]}, f)
        with open(os.path.join(tmp, "research", "demo-card", "timeline.json"), "w", encoding="utf-8") as f:
            json.dump({"timeline": [{"date": "2026-09-01", "event": "Initial event"}]}, f)
        with open(os.path.join(tmp, "data", "theses", "demo-th.json"), "w", encoding="utf-8") as f:
            json.dump({
                "thesisId": "demo-th",
                "keyIndicators": ["營收與水冷滲透率上升"],
                "invalidationConditions": ["毛利率結構性崩跌"],
                "status": "active",
                "confidence": "medium",
            }, f, ensure_ascii=False)
        with open(os.path.join(tmp, "data", "investment-cases.json"), "w", encoding="utf-8") as f:
            json.dump({
                "schemaVersion": "1.0",
                "updated": "2026-10-01",
                "cases": [{
                    "id": "demo-case",
                    "title": "Demo Co",
                    "company": {"name": "Demo", "ticker": "9999", "currency": "TWD"},
                    "researchIds": ["demo-card"],
                    "thesisId": "demo-th",
                    "thesis": {"toBeVerified": [{"text": "Q4 毛利回升"}], "killCriteria": ["連兩季毛利 < 25%"]},
                    "valuationProfile": {"primaryMethod": "Historical PE", "secondaryMethod": "Forward PE", "crossCheckMethod": "PB / ROE", "userConfirmed": True},
                    "valuation": {
                        "marginOfSafety": 0.2,
                        "currentPrice": 200.0,
                        "methodInputs": {
                            "Historical PE": {
                                "referenceEPS": {"value": 10.0, "sourceType": "external", "asOf": "2026-10-01"},
                                "historicalPEBear": {"value": 14.0, "sourceType": "user", "asOf": "2026-10-01"},
                                "historicalPEBase": {"value": 18.0, "sourceType": "user", "asOf": "2026-10-01"},
                                "historicalPEBull": {"value": 22.0, "sourceType": "user", "asOf": "2026-10-01"},
                            },
                            "Forward PE": {
                                "forwardEPS": {"value": 12.0, "sourceType": "external", "asOf": "2026-10-01"},
                                "reasonablePE": {"value": 18.0, "sourceType": "user", "asOf": "2026-10-01"},
                            },
                            "PB / ROE": {
                                "BVPS": {"value": 50.0, "sourceType": "external", "asOf": "2026-10-01"},
                                "ROE": {"value": 0.25, "sourceType": "external", "asOf": "2026-10-01"},
                                "reasonablePB": {"value": 3.5, "sourceType": "user", "asOf": "2026-10-01"},
                            },
                        },
                    },
                }],
            }, f, ensure_ascii=False)

        # 1a. Outline & missing API key exit 10
        rc, pay = run_cli(["--root", tmp, "--mode", "outline", "--case-id", "demo-case", "--period", "2026Q4"])
        assert rc == 0 and pay.get("ok") is True
        outline = pay["outline"]
        assert outline["cardId"] == "demo-card" and outline["thesisId"] == "demo-th"
        ol_file = os.path.join(tmp, "ol.json")
        with open(ol_file, "w", encoding="utf-8") as f:
            json.dump(outline, f, ensure_ascii=False)

        rc_key, pay_key = run_cli(["--root", tmp, "--mode", "run", "--outline-file", ol_file], env_override={"GEMINI_API_KEY": None})
        assert rc_key == 10 and pay_key.get("error") == "missing_api_key"

        # 1b. Run offline mock WITH local transcript file -> FULL_TRANSCRIPT + local draft only
        tr_file = os.path.join(tmp, "call.txt")
        with open(tr_file, "w", encoding="utf-8") as f:
            f.write("CEO: Q4 gross margin recovered to 27.5% as Thailand phase 2 yield stabilized.")
        rc, pay = run_cli(["--root", tmp, "--mode", "run", "--outline-file", ol_file, "--transcript-file", tr_file, "--offline-mock"])
        assert rc == 0 and pay.get("ok") is True
        draft_id = pay["result"]["draftId"]

        rc_l, pay_l = run_cli(["--root", tmp, "--mode", "list-drafts"])
        assert rc_l == 0 and len(pay_l["drafts"]) == 1
        assert pay_l["drafts"][0]["transcriptStatus"] == "FULL_TRANSCRIPT"
        assert pay_l["drafts"][0]["approved"] is False

        # Canonical card notes untouched before human approval
        notes_before = json.load(open(os.path.join(tmp, "research", "demo-card", "notes.json"), encoding="utf-8"))
        assert len(notes_before["notes"]) == 1

        # 1c. Human Gate approve with --apply-case -> appends card notes/timeline and updates case EPS
        rc_a, pay_a = run_cli(["--root", tmp, "--mode", "approve", "--draft-id", draft_id, "--apply-case"])
        assert rc_a == 0 and pay_a.get("ok") is True
        assert pay_a["approval"]["cardUpdated"] is True and pay_a["approval"]["caseUpdated"] is True

        notes_after = json.load(open(os.path.join(tmp, "research", "demo-card", "notes.json"), encoding="utf-8"))
        assert len(notes_after["notes"]) == 2
        cases_after = json.load(open(os.path.join(tmp, "data", "investment-cases.json"), encoding="utf-8"))
        assert cases_after["cases"][0]["valuation"]["methodInputs"]["Historical PE"]["referenceEPS"]["value"] == 11.5

    # 2. Real workspace asset & UI verification (3324 2026Q3 approved + serve.ps1 syntax)
    cpo_notes = json.load(open(os.path.join(REPO_ROOT, "research", "ai-liquid-cooling", "notes.json"), encoding="utf-8"))
    assert any("2026Q3 季報覆盤" in n["text"] for n in cpo_notes["notes"])

    real_cases = json.load(open(os.path.join(REPO_ROOT, "data", "investment-cases.json"), encoding="utf-8"))
    case_3324 = next(c for c in real_cases["cases"] if c["id"] == "3324-ai-liquid-cooling")
    assert case_3324["valuation"]["methodInputs"]["Historical PE"]["referenceEPS"]["value"] == 44.72
    assert case_3324["valuation"]["base"] == 804.96

    index_html = open(os.path.join(REPO_ROOT, "index.html"), encoding="utf-8").read()
    assert "earningsReviewWorkflowBox" in index_html and "js/earnings-review-ui.js" in index_html

    ps_check = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-Command",
            "$err=$null; [void][System.Management.Automation.Language.Parser]::ParseFile('serve.ps1',[ref]$null,[ref]$err); if($err.Count -gt 0){$err | ForEach-Object {$_.Message}; exit 1}; Write-Output 'PS_SYNTAX_OK'",
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert ps_check.returncode == 0 and "PS_SYNTAX_OK" in ps_check.stdout, f"serve.ps1 syntax error: {ps_check.stdout} {ps_check.stderr}"

    print("PASS: Earnings Review Phase B pipeline, transcript support, Human Gate approval, 3324 real assets, and serve.ps1 syntax verified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
