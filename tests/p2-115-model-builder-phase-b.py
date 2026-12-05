#!/usr/bin/env python3
"""End-to-end acceptance test for Phase B Model Builder AI Pipeline, .xlsx Export & UI (D-009)."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNNER_PATH = os.path.join(REPO_ROOT, "scripts", "run-model-builder-ai.py")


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


def verify_xlsx_structure(xlsx_path: str) -> None:
    assert os.path.isfile(xlsx_path), f"Missing xlsx: {xlsx_path}"
    with zipfile.ZipFile(xlsx_path, "r") as zf:
        names = set(zf.namelist())
        for req in ("[Content_Types].xml", "xl/workbook.xml", "xl/styles.xml", "xl/worksheets/sheet1.xml", "xl/worksheets/sheet2.xml", "xl/worksheets/sheet3.xml", "xl/worksheets/sheet4.xml"):
            assert req in names, f"Missing OOXML entry {req}"
            ET.fromstring(zf.read(req))  # must be well-formed XML
        s1 = zf.read("xl/worksheets/sheet1.xml").decode("utf-8")
        s2 = zf.read("xl/worksheets/sheet2.xml").decode("utf-8")
        s3 = zf.read("xl/worksheets/sheet3.xml").decode("utf-8")
        assert "<f>$B$10*C11</f>" in s1, "Missing dynamic Historical PE Base formula in sheet1"
        assert "<f>C12*(1-$B$6)</f>" in s1, "Missing dynamic Margin of Safety formula in sheet1"
        assert "<f>D2-E2</f>" in s2, "Missing dynamic FCF=OCF-CapEx formula in sheet2"
        assert "<f>$A3*B$2</f>" in s3, "Missing dynamic 2D sensitivity formula in sheet3"


def main() -> int:
    # 1. Isolated temp workspace end-to-end test
    with tempfile.TemporaryDirectory(prefix="investortwin_mb_test_") as tmp:
        shutil.copytree(os.path.join(REPO_ROOT, "workflows"), os.path.join(tmp, "workflows"))
        os.makedirs(os.path.join(tmp, "data", "theses"), exist_ok=True)
        os.makedirs(os.path.join(tmp, "research"), exist_ok=True)

        with open(os.path.join(tmp, "data", "investment-cases.json"), "w", encoding="utf-8") as f:
            json.dump({"schemaVersion": "1.0", "updated": "2026-08-15", "cases": [{"id": "existing-case", "title": "Existing"}]}, f)
        with open(os.path.join(tmp, "data", "theses", "demo-th.json"), "w", encoding="utf-8") as f:
            json.dump({
                "thesisId": "demo-th",
                "type": "industry",
                "title": "Demo",
                "subject": "demo",
                "thesis": "demo",
                "rationale": "demo",
                "supportingEvidence": [],
                "contradictingEvidence": [],
                "keyIndicators": [],
                "invalidationConditions": [],
                "status": "active",
                "confidence": "medium",
                "linkedResearch": [],
                "linkedDecision": None,
                "updatedAt": "2026-12-01",
            }, f)

        # 1a. Outline -> Missing API key safe exit 10 on live run
        rc, pay = run_cli(["--root", tmp, "--mode", "outline", "--company", "台達電", "--ticker", "2308", "--thesis-id", "demo-th"])
        assert rc == 0 and pay.get("ok") is True
        outline = pay["outline"]
        outline_file = os.path.join(tmp, "outline.json")
        with open(outline_file, "w", encoding="utf-8") as f:
            json.dump(outline, f, ensure_ascii=False)

        rc_key, pay_key = run_cli(["--root", tmp, "--mode", "run", "--outline-file", outline_file], env_override={"GEMINI_API_KEY": None})
        assert rc_key == 10 and pay_key.get("error") == "missing_api_key"

        # 1b. Run offline mock -> writes ONLY to research/_model_drafts/
        rc, pay = run_cli(["--root", tmp, "--mode", "run", "--outline-file", outline_file, "--offline-mock"])
        assert rc == 0 and pay.get("ok") is True
        draft_id = pay["result"]["draftId"]
        assert pay["result"]["criticalCount"] == 0

        # Canonical cases untouched before approval
        before_cases = json.load(open(os.path.join(tmp, "data", "investment-cases.json"), encoding="utf-8"))
        assert len(before_cases["cases"]) == 1

        # 1c. Export dynamic-formula .xlsx & verify OOXML structure
        rc, pay = run_cli(["--root", tmp, "--mode", "export-xlsx", "--draft-id", draft_id])
        assert rc == 0 and pay.get("ok") is True
        xlsx_abs = os.path.join(tmp, pay["export"]["xlsxPath"])
        verify_xlsx_structure(xlsx_abs)

        # 1d. CRITICAL audit error must block approval
        patch_path = os.path.join(tmp, "research", "_model_drafts", draft_id, "case-patch.draft.json")
        orig_patch = json.load(open(patch_path, encoding="utf-8"))
        bad_patch = json.loads(json.dumps(orig_patch))
        bad_patch["valuation"]["methodInputs"]["Forward PE"]["reasonablePE"]["value"] = -5
        with open(patch_path, "w", encoding="utf-8") as f:
            json.dump(bad_patch, f, ensure_ascii=False)
        rc_bad, _ = run_cli(["--root", tmp, "--mode", "approve", "--draft-id", draft_id])
        assert rc_bad != 0, "CRITICAL audit error must block approval"

        # Restore clean patch and approve
        with open(patch_path, "w", encoding="utf-8") as f:
            json.dump(orig_patch, f, ensure_ascii=False)
        rc, pay = run_cli(["--root", tmp, "--mode", "approve", "--draft-id", draft_id, "--apply-thesis"])
        assert rc == 0 and pay.get("ok") is True
        assert pay["approval"]["thesisUpdated"] is True

        after_cases = json.load(open(os.path.join(tmp, "data", "investment-cases.json"), encoding="utf-8"))
        ids = {c["id"] for c in after_cases["cases"]}
        assert "existing-case" in ids and outline["caseId"] in ids
        th_after = json.load(open(os.path.join(tmp, "data", "theses", "demo-th.json"), encoding="utf-8"))
        assert th_after["linkedDecision"] == outline["caseId"]

    # 2. Real workspace verification (3324 approved case, .xlsx export, 8-method UI, serve.ps1 syntax)
    real_cases = json.load(open(os.path.join(REPO_ROOT, "data", "investment-cases.json"), encoding="utf-8"))
    real_ids = {c["id"] for c in real_cases["cases"]}
    assert "3363-glass-bridge" in real_ids and "3324-ai-liquid-cooling" in real_ids

    ai_th = json.load(open(os.path.join(REPO_ROOT, "data", "theses", "ai-thermal.json"), encoding="utf-8"))
    assert ai_th["linkedDecision"] == "3324-ai-liquid-cooling"

    verify_xlsx_structure(os.path.join(REPO_ROOT, "research", "_model_drafts", "3324-ai-liquid-cooling-20261205", "3324-valuation-model.xlsx"))

    wf_js = open(os.path.join(REPO_ROOT, "js", "workflow-engine.js"), encoding="utf-8").read()
    for m in ("'DCF'", "'EV/EBITDA'", "'EV/Sales'", "'Dividend Discount'", "'NAV'"):
        assert m in wf_js, f"Missing method in workflow-engine.js: {m}"

    index_html = open(os.path.join(REPO_ROOT, "index.html"), encoding="utf-8").read()
    assert "modelBuilderWorkflowBox" in index_html and "js/model-builder-ui.js" in index_html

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

    print("PASS: Model Builder Phase B pipeline, dynamic .xlsx export, CRITICAL approval block, 3324 real assets, and serve.ps1 syntax verified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
