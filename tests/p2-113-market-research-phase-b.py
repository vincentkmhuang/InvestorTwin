#!/usr/bin/env python3
"""End-to-end acceptance test for Phase B Market Research AI Pipeline & UI (D-008).

Tests in an isolated temp workspace (never mutating real user data) plus verifies
real workspace assets, PowerShell syntax of serve.ps1, and frontend wiring.
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNNER_PATH = os.path.join(REPO_ROOT, "scripts", "run-market-research-ai.py")


def load_runner_module():
    spec = importlib.util.spec_from_file_location("run_market_research_ai", RUNNER_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_cli(args: list[str], env_override: dict[str, str] | None = None) -> tuple[int, dict]:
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
    mod = load_runner_module()

    # 1. Spec loading & no-recommendation sanitizer
    specs = mod.load_workflow_specs(REPO_ROOT)
    assert len(specs["selected_skills"]) == 4
    assert "Research Orchestrator" in specs["orchestrator"]
    assert "Card Synthesizer" in specs["synthesizer"]

    sanitized, hits = mod.sanitize_no_recommendation("強烈建議買進，目標價 1000 元，或建議放空同業。")
    assert len(hits) >= 3
    assert "強烈建議買進" not in sanitized and "目標價" not in sanitized and "建議放空" not in sanitized

    # 2. Isolated temp workspace end-to-end test
    with tempfile.TemporaryDirectory(prefix="investortwin_mr_test_") as tmp:
        shutil.copytree(os.path.join(REPO_ROOT, "workflows"), os.path.join(tmp, "workflows"))
        os.makedirs(os.path.join(tmp, "data", "theses"), exist_ok=True)
        os.makedirs(os.path.join(tmp, "research", "demo-card"), exist_ok=True)

        # Seed existing card (to verify conclusion history preservation) & thesis
        with open(os.path.join(tmp, "research", "demo-card", "card.json"), "w", encoding="utf-8") as f:
            json.dump({
                "id": "demo-card",
                "thesisId": "demo-thesis",
                "title": "Demo Card",
                "summary": "old summary",
                "investmentThesis": "old thesis",
                "questions": ["Old Q1?"],
                "status": "researching",
                "updated": "2026-08-01",
                "researchConclusion": {
                    "conclusion": "Old conclusion must be preserved.",
                    "status": "uncertain",
                    "asOf": "2026-08-01",
                },
            }, f, ensure_ascii=False)
        with open(os.path.join(tmp, "data", "theses", "demo-thesis.json"), "w", encoding="utf-8") as f:
            json.dump({
                "thesisId": "demo-thesis",
                "type": "industry",
                "title": "Demo Thesis",
                "subject": "demo",
                "thesis": "demo",
                "rationale": "demo",
                "supportingEvidence": [],
                "contradictingEvidence": [],
                "keyIndicators": [],
                "invalidationConditions": [],
                "status": "under_review",
                "confidence": "low",
                "linkedResearch": [],
                "linkedDecision": None,
                "updatedAt": "2026-08-01",
            }, f, ensure_ascii=False)
        with open(os.path.join(tmp, "data", "research-queue.json"), "w", encoding="utf-8") as f:
            json.dump({"items": []}, f)

        # 2a. Missing API key safe fallback (exit code 10)
        rc, pay = run_cli(
            ["--root", tmp, "--mode", "outline", "--topic", "AI Power"],
            env_override={"GEMINI_API_KEY": None},
        )
        assert rc == 10 and pay.get("error") == "missing_api_key", f"Expected exit 10 missing_api_key, got {rc} {pay}"

        # 2b. Checkpoint 1 outline (offline mock)
        rc, pay = run_cli(["--root", tmp, "--mode", "outline", "--card-id", "demo-card", "--topic", "Demo Topic", "--offline-mock"])
        assert rc == 0 and pay.get("ok") is True
        outline = pay["outline"]
        assert outline["cardId"] == "demo-card"
        assert outline["thesisId"] == "demo-thesis"

        outline_path = os.path.join(tmp, "outline.json")
        with open(outline_path, "w", encoding="utf-8") as f:
            json.dump(outline, f, ensure_ascii=False)

        # 2c. Checkpoint 2 run -> writes ONLY to research/_drafts/
        rc, pay = run_cli(["--root", tmp, "--mode", "run", "--outline-file", outline_path, "--offline-mock"])
        assert rc == 0 and pay.get("ok") is True
        draft_id = pay["result"]["draftId"]
        draft_dir = os.path.join(tmp, "research", "_drafts", draft_id)
        for fn in (
            "research-brief.md",
            "card-update.draft.json",
            "notes-append.draft.json",
            "sources-append.draft.json",
            "timeline-append.draft.json",
            "thesis-assessment.draft.json",
            "audit.json",
        ):
            assert os.path.isfile(os.path.join(draft_dir, fn)), f"Missing draft artifact: {fn}"

        # Canonical card must still have old conclusion before human approval
        card_before = json.load(open(os.path.join(tmp, "research", "demo-card", "card.json"), encoding="utf-8"))
        assert card_before["researchConclusion"]["conclusion"] == "Old conclusion must be preserved."

        # 2d. list-drafts
        rc, pay = run_cli(["--root", tmp, "--mode", "list-drafts"])
        assert rc == 0 and len(pay["drafts"]) == 1 and pay["drafts"][0]["approved"] is False

        # 2e. Human Gate approve -> preserves conclusion history, strips draftMeta, updates queue & thesis
        rc, pay = run_cli(["--root", tmp, "--mode", "approve", "--draft-id", draft_id, "--apply-thesis"])
        assert rc == 0 and pay.get("ok") is True
        assert pay["approval"]["queueAdded"] is True
        assert pay["approval"]["thesisUpdated"] is True

        card_after = json.load(open(os.path.join(tmp, "research", "demo-card", "card.json"), encoding="utf-8"))
        assert "draftMeta" not in card_after
        assert len(card_after.get("researchConclusionHistory") or []) == 1
        assert card_after["researchConclusionHistory"][0]["conclusion"] == "Old conclusion must be preserved."

        notes_after = json.load(open(os.path.join(tmp, "research", "demo-card", "notes.json"), encoding="utf-8"))
        assert any("Archived Prior Conclusion" in n["text"] for n in notes_after["notes"])

        queue_after = json.load(open(os.path.join(tmp, "data", "research-queue.json"), encoding="utf-8"))
        assert any(it["id"] == "demo-card" for it in queue_after["items"])

        thesis_after = json.load(open(os.path.join(tmp, "data", "theses", "demo-thesis.json"), encoding="utf-8"))
        assert thesis_after["linkedResearch"] == [{"researchId": "demo-card"}]
        assert set(thesis_after["linkedResearch"][0].keys()) == {"researchId"}

    # 3. Real workspace asset & UI wiring verification
    for p in (
        "research/ai-liquid-cooling/card.json",
        "research/ai-liquid-cooling/notes.json",
        "research/ai-liquid-cooling/sources.json",
        "research/ai-liquid-cooling/timeline.json",
        "js/market-research-ui.js",
    ):
        assert os.path.isfile(os.path.join(REPO_ROOT, p)), f"Missing real workspace file: {p}"

    ai_thermal = json.load(open(os.path.join(REPO_ROOT, "data", "theses", "ai-thermal.json"), encoding="utf-8"))
    assert ai_thermal["status"] == "active" and ai_thermal["confidence"] == "medium"
    assert {"researchId": "ai-liquid-cooling"} in ai_thermal["linkedResearch"]

    kidx = json.load(open(os.path.join(REPO_ROOT, "data", "knowledge-index.json"), encoding="utf-8"))
    assert "ai-liquid-cooling" in kidx.get("cardIds", [])

    index_html = open(os.path.join(REPO_ROOT, "index.html"), encoding="utf-8").read()
    assert "marketResearchWorkflowBox" in index_html and "js/market-research-ui.js" in index_html

    # 4. PowerShell syntax verification of serve.ps1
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

    print("PASS: Phase B Market Research AI pipeline, Human Gate approval, real assets, and serve.ps1 syntax verified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
