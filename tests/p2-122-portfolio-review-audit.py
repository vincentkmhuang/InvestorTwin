#!/usr/bin/env python3
"""Acceptance test for Phase 3 UI Step 4: Portfolio Review (Core/Satellite, Sticky Table, Tailscale Safe)."""
from __future__ import annotations

import os
import re
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read_text(rel: str) -> str:
    return open(os.path.join(REPO_ROOT, rel), encoding="utf-8").read()


def main() -> int:
    gitignore = read_text(".gitignore")
    html = read_text("index.html")
    css = read_text("style.css")
    app_js = read_text("app.js")
    pf_js = read_text("js/portfolio-ui.js")
    serve_ps1 = read_text("serve.ps1")

    # 1. Local-first governance (D-007): personal holdings must stay gitignored
    assert "data/portfolio.json" in gitignore, "data/portfolio.json must be in .gitignore"

    # 2. Backend /api/portfolio GET & POST routes + zero PS syntax errors
    for needle in ("function Read-Portfolio", "function Invoke-PortfolioAction", "'/api/portfolio' -and $method -eq 'GET'", "'/api/portfolio' -and $method -eq 'POST'"):
        assert needle in serve_ps1, f"Missing portfolio API hook in serve.ps1: {needle}"

    ps_check = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-Command",
            "$e=$null; [System.Management.Automation.Language.Parser]::ParseFile('serve.ps1', [ref]$null, [ref]$e) | Out-Null; if ($e.Count -gt 0) { $e | ForEach-Object { Write-Error $_.Message }; exit 1 }",
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert ps_check.returncode == 0, f"serve.ps1 syntax error: {ps_check.stderr}"

    # 3. Frontend wiring
    assert 'id="portfolioReviewRoot"' in html
    assert "js/portfolio-ui.js" in html
    assert "PortfolioUI.init()" in app_js
    assert "PortfolioUI.render()" in app_js

    # 4. Core / Satellite visual groups, category grouping, pipeline cases, market-convention P&L
    for token in (
        "pf-group-core",
        "pf-group-satellite",
        "pf-alloc-bar",
        "pf-table-wrap",
        "pf-table",
        "pf-sticky-col",
        "pf-scroll-hint",
        "<colgroup>",
        "it-num it-num-right",
        'data-market="',
        "pf-pipeline-box",
    ):
        assert token in pf_js, f"Missing Portfolio UI feature in js/portfolio-ui.js: {token}"

    # 5. CSS sticky header, sticky first column, horizontal scroll protection, responsive breakpoints
    for rule in (
        ".pf-group-core",
        ".pf-group-satellite",
        ".pf-table-wrap",
        "position: sticky;",
        "top: 0;",
        "left: 0;",
        "table-layout: fixed;",
        ".pf-scroll-hint",
        "-webkit-overflow-scrolling: touch;",
    ):
        assert rule in css, f"Missing Portfolio CSS guarantee: {rule}"

    # 6. Zero hardcoded hex outside :root and balanced braces
    assert css.count("{") == css.count("}"), "Unbalanced braces in style.css"
    root_match = re.search(r":root\s*\{(.*?)\}", css, re.DOTALL)
    assert root_match, "Missing :root block"
    hex_after_root = re.findall(r":[^;{}]*#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})\b", css[root_match.end():])
    assert not hex_after_root, f"Hardcoded hex colors found outside :root: {hex_after_root}"
    assert pf_js.count("{") == pf_js.count("}"), "Unbalanced braces in js/portfolio-ui.js"
    assert app_js.count("{") == app_js.count("}"), "Unbalanced braces in app.js"

    print("PASS: Portfolio Review UI & Local-First API verified (Core/Satellite groups, sticky header & first col, tabular-nums, Tailscale scroll protection, 0 hardcoded hex).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
