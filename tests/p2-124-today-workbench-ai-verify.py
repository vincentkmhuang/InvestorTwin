#!/usr/bin/env python3
"""Acceptance test for D-014: Today Workbench AI Quick-Verify Workflow (Option A)."""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNNER = os.path.join(REPO_ROOT, "scripts", "run-today-verify-ai.py")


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
    # 1. Verify Markdown specs
    for rel in (
        "workflows/today-workbench/README.md",
        "workflows/today-workbench/skills/investment-check-verifier/SKILL.md",
        "workflows/today-workbench/skills/watch-evidence-scanner/SKILL.md",
    ):
        assert os.path.isfile(os.path.join(REPO_ROOT, rel)), f"Missing spec: {rel}"

    # 2. Verify serve.ps1 routes + single updateverification block + PowerShell AST clean
    serve_src = read_text("serve.ps1")
    for needle in (
        "function Invoke-TodayVerifyRunner",
        "'/api/today-verify/check' -and $method -eq 'POST'",
        "'/api/today-verify/watch' -and $method -eq 'POST'",
    ):
        assert needle in serve_src, f"Missing serve.ps1 hook: {needle}"
    assert serve_src.count("updateverification") == 1, "Expected exactly 1 updateverification handler in serve.ps1"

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

    # 3. Protect local data files (strict read-only guarantee)
    checks_path = os.path.join(REPO_ROOT, "data", "investment-checks.json")
    watch_path = os.path.join(REPO_ROOT, "data", "investor-watch.json")
    h_checks = sha256_file(checks_path)
    h_watch = sha256_file(watch_path)

    checks_store = json.loads(open(checks_path, encoding="utf-8-sig").read())
    watch_store = json.loads(open(watch_path, encoding="utf-8-sig").read())
    sample_check_id = checks_store["items"][0]["id"]
    sample_watch_id = watch_store["items"][0]["id"]

    # 4. Test Check mode: valid grounded draft + recommendation sanitization
    with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as tf:
        json.dump(
            {
                "suggestedStatus": "CHALLENGED",
                "summary": "公開財報與主流報導顯示此假設面臨毛利率壓力，不應輕易建議買進。",
                "evidence": {
                    "FACT": ["2026-11 官方財報毛利率降至 25.65%"],
                    "ESTIMATE": ["法說指引 Q4 毛利有望回穩"],
                    "INFERENCE": ["短期獲利品質承壓，需追蹤下季數據"],
                    "UNKNOWN": ["泰國廠良率實際爬坡曲線未揭露"],
                },
                "sources": [{"source": "TWSE MOPS", "title": "2026Q3 財報", "date": "2026-11-14", "url": "https://mops.twse.com.tw"}],
                "suggestedNote": "建議賣出前應先查證 Q4 毛利，不可 BUY/SELL。",
                "recommendedNextStep": "啟動季報覆盤查證",
            },
            tf,
            ensure_ascii=False,
        )
        p_check1 = tf.name

    try:
        r1 = run_cli(["check", "--id", sample_check_id, "--fixture-json", p_check1])
        assert r1.returncode == 0, f"Check CLI failed: {r1.stderr} {r1.stdout}"
        d1 = json.loads(r1.stdout)
        assert d1["ok"] is True and d1["readOnlyDraft"] is True
        assert d1["suggestedStatus"] == "CHALLENGED"
        assert "建議買進" not in d1["summary"]
        assert "建議賣出" not in d1["suggestedNote"]
        assert "BUY" not in d1["suggestedNote"] and "SELL" not in d1["suggestedNote"]
    finally:
        os.unlink(p_check1)

    # 5. Test Check conservative guardrail: SUPPORTED without FACT/ESTIMATE -> downgraded to UNKNOWN
    with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as tf:
        json.dump(
            {
                "suggestedStatus": "SUPPORTED",
                "summary": "純猜測沒有證據。",
                "evidence": {"FACT": [], "ESTIMATE": [], "INFERENCE": ["感覺不錯"], "UNKNOWN": ["全未證實"]},
                "sources": [],
                "suggestedNote": "尚待證實。",
            },
            tf,
            ensure_ascii=False,
        )
        p_check2 = tf.name

    try:
        r2 = run_cli(["check", "--id", sample_check_id, "--fixture-json", p_check2])
        assert r2.returncode == 0
        d2 = json.loads(r2.stdout)
        assert d2["suggestedStatus"] == "UNKNOWN", f"Expected downgrade to UNKNOWN, got {d2['suggestedStatus']}"
    finally:
        os.unlink(p_check2)

    # 6. Test Watch corroboration gate: hasMaterialEvidence=true with empty FACT/sources -> forced KEEP_QUIET
    with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as tf:
        json.dump(
            {
                "hasMaterialEvidence": True,
                "quietVerdict": "傳聞似乎屬實",
                "evidence": {"FACT": [], "ESTIMATE": [], "INFERENCE": ["社群傳聞"], "UNKNOWN": ["官方未證實"]},
                "sources": [],
                "suggestedAction": "ESCALATE_QUEUE",
            },
            tf,
            ensure_ascii=False,
        )
        p_watch1 = tf.name

    try:
        rw1 = run_cli(["watch", "--id", sample_watch_id, "--fixture-json", p_watch1])
        assert rw1.returncode == 0
        dw1 = json.loads(rw1.stdout)
        assert dw1["hasMaterialEvidence"] is False, "Uncorroborated watch claim must be forced quiet"
        assert dw1["suggestedAction"] == "KEEP_QUIET"
    finally:
        os.unlink(p_watch1)

    # 7. Test missing API key safe exit code 10 in isolated temp root
    with tempfile.TemporaryDirectory() as tmp_root:
        os.makedirs(os.path.join(tmp_root, "data"), exist_ok=True)
        with open(os.path.join(tmp_root, "data", "investor-watch.json"), "w", encoding="utf-8") as f:
            json.dump({"schemaVersion": "1.0", "items": [{"id": "w1", "watchTheme": "Test?"}]}, f)
        r_nokey = run_cli(["--root", tmp_root, "watch", "--id", "w1"], env_override={"GEMINI_API_KEY": ""})
        assert r_nokey.returncode == 10, f"Expected exit code 10 on missing API key, got {r_nokey.returncode}"
        dn = json.loads(r_nokey.stdout)
        assert dn["error"] == "missing_api_key"

    # 8. Verify read-only files untouched
    assert sha256_file(checks_path) == h_checks, "investment-checks.json was modified!"
    assert sha256_file(watch_path) == h_watch, "investor-watch.json was modified!"

    # 9. Verify Frontend UI hooks & CSS Design System Hygiene
    check_js = read_text("js/investment-check.js")
    watch_js = read_text("js/investor-watch.js")
    css = read_text("style.css")
    for token in ("data-check-ai-verify", "data-check-confirm-assess", "tv-review-panel", "/api/today-verify/check"):
        assert token in check_js, f"Missing Check UI hook: {token}"
    for token in ("data-watch-ai-scan", "data-watch-apply-note", "tv-review-panel", "/api/today-verify/watch"):
        assert token in watch_js, f"Missing Watch UI hook: {token}"
    assert check_js.count("{") == check_js.count("}")
    assert watch_js.count("{") == watch_js.count("}")

    assert css.count("{") == css.count("}"), "Unbalanced braces in style.css"
    root_match = re.search(r":root\s*\{(.*?)\}", css, re.DOTALL)
    assert root_match
    hex_after_root = re.findall(r":[^;{}]*#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})\b", css[root_match.end():])
    assert not hex_after_root, f"Hardcoded hex found outside :root: {hex_after_root}"

    print("PASS: D-014 Today Workbench AI Quick-Verify verified (specs, Check/Watch runners, corroboration & no-rec gates, exit 10, inline Human Gate UI, 0 hardcoded hex).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
