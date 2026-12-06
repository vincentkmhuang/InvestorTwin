#!/usr/bin/env python3
"""Acceptance test for D-015: Research Queue Pre-Screen DNA Workflow (Option A)."""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNNER = os.path.join(REPO_ROOT, "scripts", "run-queue-screen-ai.py")


def read_text(rel: str) -> str:
    return open(os.path.join(REPO_ROOT, rel), encoding="utf-8").read()


def sha256_file(path: str) -> str:
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def run_cli(args: list[str], env_override=None):
    env = os.environ.copy()
    if env_override:
        env.update(env_override)
    return subprocess.run(
        [sys.executable, RUNNER] + args,
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
    )


def main() -> int:
    # 1. Verify Markdown specs & reuse of dna-candidate-filter
    for rel in (
        "workflows/research-queue/README.md",
        "workflows/research-queue/skills/pre-queue-screen/SKILL.md",
        "workflows/market-research/skills/dna-candidate-filter/SKILL.md",
    ):
        assert os.path.isfile(os.path.join(REPO_ROOT, rel)), f"Missing spec: {rel}"

    # 2. Verify serve.ps1 endpoint + PowerShell AST clean
    serve_src = read_text("serve.ps1")
    assert "function Invoke-QueueScreenRunner" in serve_src
    assert "'/api/queue-screen/run' -and $method -eq 'POST'" in serve_src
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

    # 3. Protect local queue file (strict read-only check)
    queue_path = os.path.join(REPO_ROOT, "data", "research-queue.json")
    h_queue = sha256_file(queue_path)

    # 4. Test Hard Exclusion Enforcement: company with exclusionTriggered=True must be forced REJECT
    with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as tf:
        json.dump(
            {
                "inputType": "company",
                "verdict": "ADMIT",
                "suggestedSlug": "pre-rev-biotech-test",
                "suggestedTitle": "某無營收新藥生技",
                "dnaGate": {
                    "exclusionTriggered": True,
                    "exclusionReasons": ["屬於無營收新藥生技，觸犯 Handbook 4.5 硬排除條款"],
                    "summary": "不符合 Investor DNA 門檻。",
                    "candidateFlags": [{"name": "某生技", "ticker": "9998", "dnaStatus": "FAIL", "note": "無營收"}],
                },
                "structuralGrowthCheck": "臨床期新藥，無實質營收。",
                "proposedQuestions": ["不應納入研究佇列"],
                "evidence": {"FACT": ["近三年營收為 0"], "ESTIMATE": [], "INFERENCE": [], "UNKNOWN": []},
                "sources": [],
            },
            tf,
            ensure_ascii=False,
        )
        p_excl = tf.name

    try:
        r1 = run_cli(["--topic", "某無營收新藥生技", "--fixture-json", p_excl])
        assert r1.returncode == 0, f"CLI failed: {r1.stderr} {r1.stdout}"
        d1 = json.loads(r1.stdout)
        assert d1["ok"] is True and d1["readOnlyDraft"] is True
        assert d1["verdict"] == "REJECT", f"Expected forced REJECT on 4.5 exclusion, got {d1['verdict']}"
        assert d1["dnaGate"]["exclusionTriggered"] is True
    finally:
        os.unlink(p_excl)

    # 5. Test Theme screening + duplicate detection + recommendation sanitizer
    with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as tf:
        json.dump(
            {
                "inputType": "theme",
                "verdict": "ADMIT",
                "suggestedSlug": "ai-liquid-cooling",
                "suggestedTitle": "AI 伺服器水冷（重複測試）",
                "dnaGate": {
                    "exclusionTriggered": False,
                    "exclusionReasons": [],
                    "summary": "主流台廠具實質營收，不應直接建議買進，值得研究。",
                    "candidateFlags": [{"name": "台達電", "ticker": "2308", "dnaStatus": "PASS", "note": "通過 Mid Cap 門檻"}],
                },
                "structuralGrowthCheck": "3–5 年功耗上升趨勢明確，切勿 BUY/SELL。",
                "proposedQuestions": ["800V HVDC 導入時程為何？", "台達電實質營收佔比何時突破 20%？"],
                "evidence": {"FACT": ["NVIDIA 公布次世代機櫃功耗規格"], "ESTIMATE": [], "INFERENCE": [], "UNKNOWN": ["台廠毛利率貢獻待確認"]},
                "sources": [{"source": "NVIDIA", "title": "Architecture Spec", "date": "2026-11-01", "url": "https://nvidia.com"}],
            },
            tf,
            ensure_ascii=False,
        )
        p_theme = tf.name

    try:
        r2 = run_cli(["--topic", "AI 伺服器水冷", "--fixture-json", p_theme])
        assert r2.returncode == 0
        d2 = json.loads(r2.stdout)
        assert d2["verdict"] == "ADMIT"
        assert d2["alreadyInQueue"] is True
        assert d2["existingCard"]["id"] == "ai-liquid-cooling"
        assert "建議買進" not in d2["dnaGate"]["summary"]
        assert "BUY" not in d2["structuralGrowthCheck"] and "SELL" not in d2["structuralGrowthCheck"]
        assert len(d2["proposedQuestions"]) == 2
    finally:
        os.unlink(p_theme)

    # 6. Test missing API key safe exit code 10 in isolated temp root
    with tempfile.TemporaryDirectory() as tmp_root:
        r_nokey = run_cli(["--root", tmp_root, "--topic", "HVDC 電源架構"], env_override={"GEMINI_API_KEY": ""})
        assert r_nokey.returncode == 10, f"Expected exit code 10, got {r_nokey.returncode}"
        dn = json.loads(r_nokey.stdout)
        assert dn["error"] == "missing_api_key"

    # 7. Verify read-only queue file untouched
    assert sha256_file(queue_path) == h_queue, "data/research-queue.json was modified!"

    # 8. Verify Frontend wiring & CSS Design System Hygiene
    html = read_text("index.html")
    app_js = read_text("app.js")
    qs_js = read_text("js/queue-screen-ui.js")
    css = read_text("style.css")
    assert 'id="queueScreenBtn"' in html and 'id="queueScreenRoot"' in html and "js/queue-screen-ui.js" in html
    assert "QueueScreenUI.init()" in app_js
    assert "/api/queue-screen/run" in qs_js and "qsAdmitBtn" in qs_js
    assert qs_js.count("{") == qs_js.count("}")

    assert css.count("{") == css.count("}"), "Unbalanced braces in style.css"
    root_match = re.search(r":root\s*\{(.*?)\}", css, re.DOTALL)
    assert root_match
    hex_after_root = re.findall(r":[^;{}]*#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})\b", css[root_match.end():])
    assert not hex_after_root, f"Hardcoded hex found outside :root: {hex_after_root}"

    print("PASS: D-015 Research Queue Pre-Screen DNA Workflow verified (specs, 4.5 REJECT gate, duplicate check, no-rec sanitizer, exit 10, Human Gate UI, 0 hardcoded hex).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
