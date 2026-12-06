#!/usr/bin/env python3
"""End-to-end acceptance test for D-018: Portfolio Health, Drift & Read-Only AI Review.

Verifies:
1. Both new SKILL.md specs & README under `workflows/portfolio-review/` enforce
   constitutional guardrails (Impact ≠ Recommendation, read-only, D-004/D-007,
   explicit exclusion of US tax-loss-harvesting / auto-rebalance orders / D-011 PE GP-LP).
2. `scripts/run-portfolio-review-ai.py --mode health`:
   - 100% deterministic, exits 0 WITHOUT GEMINI_API_KEY
   - Accurately detects WEIGHT_DRIFT (>=5%), SINGLE_HOLDING_CONCENTRATION (>=25%),
     CATEGORY_CONCENTRATION (>=40%), HIGH_SATELLITE_RATIO (>40%), UNCOVERED_HOLDING,
     STALE_VALUATION (>90d across holdings & pipeline cases), THESIS_ALERT (challenged),
     and BELOW_BUY_UNDER opportunities.
   - Strictly READ-ONLY (SHA-256 unchanged on portfolio.json, investment-cases.json, thesis).
3. `scripts/run-portfolio-review-ai.py --mode review`:
   - Exit 10 on missing GEMINI_API_KEY
   - Offline-mock returns locked deterministicHealth + hiddenConcentrationRisks +
     decisionAttributionReviews + priorityMaintenanceActions (strictly read-only).
   - Sanitizer strips buy/sell/rebalance trade order language.
4. `serve.ps1` zero PowerShell AST syntax errors + single clean occurrence of
   `/api/portfolio/health` and `/api/portfolio/review`.
5. Frontend UI (`js/portfolio-ui.js`, `style.css`, `index.html`) wiring & balanced braces.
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
PF_RUNNER = os.path.join(REPO_ROOT, "scripts", "run-portfolio-review-ai.py")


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


def run_cli(args: list[str], env_override: dict[str, str | None] | None = None) -> tuple[int, dict]:
    env = os.environ.copy()
    if env_override:
        for k, v in env_override.items():
            if v is None:
                env.pop(k, None)
            else:
                env[k] = v
    proc = subprocess.run(
        [sys.executable, PF_RUNNER, *args],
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


def make_case(case_id: str, ticker: str, updated_at: str, current_price: float, thesis_id: str | None = None) -> dict:
    return {
        "id": case_id,
        "title": f"Case {ticker}",
        "company": {"name": f"Co {ticker}", "ticker": ticker, "currency": "TWD"},
        "thesisId": thesis_id,
        "origin": {"createdAt": updated_at, "updatedAt": updated_at},
        "valuationProfile": {
            "primaryMethod": "Historical PE",
            "secondaryMethod": "Forward PE",
            "crossCheckMethod": "PB / ROE",
            "userConfirmed": True,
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
        "decision": {"judgment": "Core long-term hold", "reason": "Strong moat", "status": "active"},
    }


def main() -> int:
    # 1. Specs & guardrails check
    readme = read_text("workflows/portfolio-review/README.md")
    health_spec = read_text("workflows/portfolio-review/skills/portfolio-health-drift/SKILL.md")
    review_spec = read_text("workflows/portfolio-review/skills/portfolio-review-brief/SKILL.md")

    for name, content in (("README", readme), ("portfolio-health-drift", health_spec), ("portfolio-review-brief", review_spec)):
        assert "Impact ≠ Recommendation" in content, f"{name} missing Impact ≠ Recommendation"
        for forbidden in ("mcp__capiq", "mcp__factset", "mcp__lseg"):
            assert forbidden not in content, f"{name} contains forbidden paid MCP: {forbidden}"
    assert "tax-loss-harvesting" in readme and "Parking Lot" in readme
    assert "STALE_VALUATION" in health_spec and "WEIGHT_DRIFT" in health_spec and "UNCOVERED_HOLDING" in health_spec
    assert "D-011" in review_spec and "[UNSOURCED]" in review_spec

    # 2. Isolated temp workspace end-to-end tests
    with tempfile.TemporaryDirectory(prefix="it_d018_test_") as tmp:
        shutil.copytree(os.path.join(REPO_ROOT, "workflows"), os.path.join(tmp, "workflows"))
        os.makedirs(os.path.join(tmp, "data", "theses"), exist_ok=True)

        pf_path = os.path.join(tmp, "data", "portfolio.json")
        cases_path = os.path.join(tmp, "data", "investment-cases.json")
        th_path = os.path.join(tmp, "data", "theses", "th-warn.json")

        with open(th_path, "w", encoding="utf-8") as f:
            json.dump({
                "thesisId": "th-warn",
                "status": "challenged",
                "invalidationConditions": ["毛利率低於 25%"],
            }, f, ensure_ascii=False)

        with open(cases_path, "w", encoding="utf-8") as f:
            json.dump({
                "schemaVersion": "1.0",
                "updated": "2026-12-01",
                "cases": [
                    # Held core stock, stale (>90d) & challenged thesis, price 130 <= buyUnder 144
                    make_case("case-2330", "2330", updated_at="2026-06-01", current_price=130.0, thesis_id="th-warn"),
                    # Pipeline case not held, fresh, price 140 <= buyUnder 144
                    make_case("case-3324", "3324", updated_at="2026-12-01", current_price=140.0, thesis_id=None),
                ],
            }, f, ensure_ascii=False)

        with open(pf_path, "w", encoding="utf-8") as f:
            json.dump({
                "schemaVersion": "1.0",
                "updated": "2026-12-06",
                "items": [
                    {
                        "id": "h1",
                        "ticker": "2330",
                        "name": "TSMC Demo",
                        "tier": "core",
                        "market": "tw",
                        "category": "AI 供應鏈",
                        "shares": 1000,
                        "avgCost": 100.0,
                        "currentPrice": 130.0,
                        "targetWeightPct": 20.0,  # actual ~48.1% -> WEIGHT_DRIFT + SINGLE_HOLDING_CONCENTRATION
                        "caseId": "case-2330",
                    },
                    {
                        "id": "h2",
                        "ticker": "9998",
                        "name": "Uncovered Satellite",
                        "tier": "satellite",
                        "market": "tw",
                        "category": "AI 供應鏈",  # AI 供應鏈 = 100% -> CATEGORY_CONCENTRATION; sat ~51.9% -> HIGH_SATELLITE_RATIO
                        "shares": 1000,
                        "avgCost": 150.0,
                        "currentPrice": 140.0,
                        "targetWeightPct": 20.0,
                        "caseId": None,  # -> UNCOVERED_HOLDING
                    },
                ],
            }, f, ensure_ascii=False)

        pf_hash = sha256_file(pf_path)
        cases_hash = sha256_file(cases_path)
        th_hash = sha256_file(th_path)

        # 2a. Deterministic health mode MUST succeed with NO GEMINI_API_KEY
        rc, pay = run_cli(["--root", tmp, "--mode", "health"], env_override={"GEMINI_API_KEY": None})
        assert rc == 0 and pay.get("ok") is True, f"Health mode failed without API key: {rc} {pay}"
        h = pay["health"]
        assert h["readOnly"] is True
        assert h["overallStatus"] == "ACTION_NEEDED"
        codes = {a["code"] for a in h["alerts"]}
        for expected_code in (
            "WEIGHT_DRIFT",
            "SINGLE_HOLDING_CONCENTRATION",
            "CATEGORY_CONCENTRATION",
            "HIGH_SATELLITE_RATIO",
            "UNCOVERED_HOLDING",
            "STALE_VALUATION",
            "THESIS_ALERT",
            "BELOW_BUY_UNDER",
        ):
            assert expected_code in codes, f"Missing expected alert code {expected_code}; got {codes}"
        assert h["summaryCounts"]["belowBuyUnderCount"] == 2  # case-2330 + pipeline case-3324
        assert len(h["pipelineOpportunities"]) == 1 and h["pipelineOpportunities"][0]["caseId"] == "case-3324"

        # 2b. Review mode without API key -> exit 10
        rc, pay = run_cli(["--root", tmp, "--mode", "review"], env_override={"GEMINI_API_KEY": None})
        assert rc == 10 and pay.get("error") == "missing_api_key", f"Expected exit 10, got {rc} {pay}"

        # 2c. Review mode offline-mock -> returns locked deterministicHealth + attribution + maintenance actions
        rc, pay = run_cli(["--root", tmp, "--mode", "review", "--offline-mock"])
        assert rc == 0 and pay.get("ok") is True
        rev = pay["review"]
        assert rev["readOnly"] is True
        assert rev["deterministicHealth"]["overallStatus"] == "ACTION_NEEDED"
        assert len(rev["hiddenConcentrationRisks"]) >= 1
        assert len(rev["decisionAttributionReviews"]) == 2
        assert len(rev["priorityMaintenanceActions"]) >= 1

        # Strictly READ-ONLY verification
        assert sha256_file(pf_path) == pf_hash
        assert sha256_file(cases_path) == cases_hash
        assert sha256_file(th_path) == th_hash

    # 3. Sanitizer unit check (including rebalance trade orders)
    spec = importlib.util.spec_from_file_location("run_portfolio_review_ai", PF_RUNNER)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    cleaned, hits = mod.sanitize_no_recommendation("建議賣出 3 張並執行再平衡買進，目標價 500，buy shares。")
    assert len(hits) >= 4 and "建議賣出" not in cleaned and "再平衡買進" not in cleaned and "buy shares" not in cleaned.lower()

    # 4. serve.ps1 AST & single-route check
    serve_text = read_text("serve.ps1")
    assert serve_text.count("'/api/portfolio/health'") == 1, "Duplicate or missing /api/portfolio/health route"
    assert serve_text.count("'/api/portfolio/review'") == 1, "Duplicate or missing /api/portfolio/review route"
    assert "Invoke-PortfolioReviewRunner" in serve_text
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

    # 5. Frontend checks
    pf_js = read_text("js/portfolio-ui.js")
    assert pf_js.count("{") == pf_js.count("}"), "Unbalanced braces in js/portfolio-ui.js"
    for tok in ("/api/portfolio/health", "/api/portfolio/review", "renderHealthSection", "pfRunAiReviewBtn", "pf-ai-review-panel"):
        assert tok in pf_js, f"Missing token in js/portfolio-ui.js: {tok}"
    assert "js/portfolio-ui.js?v=ds12" in read_text("index.html")
    assert ".pf-health-box" in read_text("style.css")

    print("PASS: p2-128-portfolio-health-and-review (D-018)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
