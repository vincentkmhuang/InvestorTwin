#!/usr/bin/env python3
"""Acceptance test for D-016: Research Cards Optional Financial Skills.

Verifies:
1. New SKILL.md specs exist for `company-deep-dive` and `counter-thesis-audit`
   with strict constitutional guardrails (Impact ≠ Recommendation, 4-class evidence,
   [UNSOURCED], zero paid MCP dependencies like mcp__capiq / mcp__factset).
2. `workflows/market-research/README.md` & `agents/research-orchestrator.md` document
   both optional skills while preserving the 4-core-skill frontmatter contract (p2-112).
3. `scripts/run-market-research-ai.py`:
   - `DEFAULT_SKILLS` stays at the 4 core skills; `load_workflow_specs(REPO_ROOT)`
     defaults to 4 skills (preserving p2-113).
   - Explicitly passing `["company-deep-dive", "counter-thesis-audit"]` or all 6 skills
     loads both SKILL.md files into `specs["skills_bundle"]`.
   - `build_optional_section_instructions` emits targeted extension instructions only when
     optional skills are selected.
   - End-to-end offline-mock outline + run in an isolated temp workspace writes both
     optional sections into `research-brief.md` and records selected skills in `audit.json`
     without touching canonical `research/<id>/`.
   - Recommendation sanitizer catches sell-side rating terms (`買進評級`, `sell rating`, `目標價`).
4. Frontend `js/market-research-ui.js` defines both optional skills with
   `defaultChecked: false` (core 4 skills remain `defaultChecked: true`), has balanced
   braces, and `index.html` references the updated cache-busted script.
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import sys
import tempfile

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WF_ROOT = os.path.join(REPO_ROOT, "workflows", "market-research")


def read_text(rel_path: str) -> str:
    full = os.path.join(REPO_ROOT, rel_path)
    assert os.path.isfile(full), f"Missing file: {rel_path}"
    with open(full, encoding="utf-8-sig") as handle:
        return handle.read()


def load_runner():
    path = os.path.join(REPO_ROOT, "scripts", "run-market-research-ai.py")
    spec = importlib.util.spec_from_file_location("run_market_research_ai", path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def check_balanced_braces(js_text: str) -> None:
    depth = 0
    for ch in js_text:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            assert depth >= 0, "Unbalanced closing brace in JS"
    assert depth == 0, f"Unbalanced braces in JS (remaining depth={depth})"


def main() -> int:
    # 1. Verify both new SKILL.md specs & guardrails
    deep_dive = read_text("workflows/market-research/skills/company-deep-dive/SKILL.md")
    counter_audit = read_text("workflows/market-research/skills/counter-thesis-audit/SKILL.md")

    for name, content in (("company-deep-dive", deep_dive), ("counter-thesis-audit", counter_audit)):
        for required in ("Impact ≠ Recommendation", "[FACT]", "[ESTIMATE]", "[INFERENCE]", "[UNKNOWN]", "[UNSOURCED]", "public-only (D-004)"):
            assert required in content, f"{name} missing guardrail token: {required}"
        for forbidden in ("mcp__capiq", "mcp__factset", "mcp__morningstar", "mcp__lseg"):
            assert forbidden not in content, f"{name} contains forbidden paid MCP dep: {forbidden}"

    for token in ("商業模式", "集中度", "資本配置", "Core", "Satellite", "Guidance"):
        assert token in deep_dive, f"company-deep-dive missing expected section token: {token}"
    for token in ("Bear Case Steelman", "Kill Criteria", "invalidationConditions", "CHALLENGED", "紅旗"):
        assert token in counter_audit, f"counter-thesis-audit missing expected section token: {token}"

    # 2. README & Orchestrator docs
    readme = read_text("workflows/market-research/README.md")
    orchestrator = read_text("workflows/market-research/agents/research-orchestrator.md")
    for doc_name, doc in (("README.md", readme), ("research-orchestrator.md", orchestrator)):
        assert "company-deep-dive" in doc, f"{doc_name} missing company-deep-dive"
        assert "counter-thesis-audit" in doc, f"{doc_name} missing counter-thesis-audit"

    # 3. Runner module behavior
    mod = load_runner()
    assert len(mod.DEFAULT_SKILLS) == 4, f"Expected 4 DEFAULT_SKILLS, got {mod.DEFAULT_SKILLS}"
    assert set(mod.OPTIONAL_SKILLS) == {"company-deep-dive", "counter-thesis-audit"}
    assert len(mod.AVAILABLE_SKILLS) == 6, f"Expected 6 AVAILABLE_SKILLS, got {mod.AVAILABLE_SKILLS}"

    # Default call must keep 4 core skills (preserves p2-113)
    default_specs = mod.load_workflow_specs(REPO_ROOT)
    assert default_specs["selected_skills"] == list(mod.DEFAULT_SKILLS), f"Unexpected defaults: {default_specs['selected_skills']}"
    assert "company-deep-dive" not in default_specs["skills_bundle"]
    assert "counter-thesis-audit" not in default_specs["skills_bundle"]
    assert mod.build_optional_section_instructions(default_specs["selected_skills"]) == ""

    # Explicit opt-in of both optional skills
    opt_specs = mod.load_workflow_specs(REPO_ROOT, ["company-deep-dive", "counter-thesis-audit"])
    assert opt_specs["selected_skills"] == ["company-deep-dive", "counter-thesis-audit"]
    assert "=== SKILL: company-deep-dive ===" in opt_specs["skills_bundle"]
    assert "=== SKILL: counter-thesis-audit ===" in opt_specs["skills_bundle"]
    opt_instr = mod.build_optional_section_instructions(opt_specs["selected_skills"])
    assert "company-deep-dive" in opt_instr and "counter-thesis-audit" in opt_instr and "Kill Criteria" in opt_instr

    # Full 6-skill selection
    all_specs = mod.load_workflow_specs(REPO_ROOT, list(mod.AVAILABLE_SKILLS))
    assert len(all_specs["selected_skills"]) == 6

    # Sanitizer catches sell-side ratings
    cleaned, hits = mod.sanitize_no_recommendation("外資給予買進評級並上調目標價，另附 sell rating 參考。")
    assert len(hits) >= 3 and "買進評級" not in cleaned and "目標價" not in cleaned and "sell rating" not in cleaned.lower()

    # 4. Isolated temp workspace offline-mock E2E run with optional skills
    with tempfile.TemporaryDirectory(prefix="it_d016_test_") as tmp_root:
        shutil.copytree(WF_ROOT, os.path.join(tmp_root, "workflows", "market-research"))
        os.makedirs(os.path.join(tmp_root, "data", "theses"), exist_ok=True)
        os.makedirs(os.path.join(tmp_root, "research"), exist_ok=True)

        selected = list(mod.DEFAULT_SKILLS) + ["company-deep-dive", "counter-thesis-audit"]
        outline = mod.generate_outline(
            tmp_root,
            topic="AI 伺服器光電互連核心廠深拆",
            card_id="d016-demo-card",
            thesis_id=None,
            skills=selected,
            model=mod.DEFAULT_MODEL,
            offline_mock=True,
        )
        assert outline["skills"] == selected, f"Outline dropped optional skills: {outline['skills']}"

        res = mod.run_research_to_draft(tmp_root, outline, model=mod.DEFAULT_MODEL, offline_mock=True)
        draft_dir = os.path.join(tmp_root, res["draftDir"])
        assert os.path.isdir(draft_dir)
        # Canonical research card must NOT exist before Human Gate approval
        assert not os.path.exists(os.path.join(tmp_root, "research", "d016-demo-card"))

        with open(os.path.join(draft_dir, "research-brief.md"), encoding="utf-8") as fh:
            brief_text = fh.read()
        assert "company-deep-dive" in brief_text, "Missing company-deep-dive section in research-brief.md"
        assert "counter-thesis-audit" in brief_text, "Missing counter-thesis-audit section in research-brief.md"
        assert "Kill Criteria" in brief_text

        with open(os.path.join(draft_dir, "audit.json"), encoding="utf-8") as fh:
            audit = json.load(fh)
        assert audit["skills"] == selected
        assert audit["writesCanonicalResearch"] is False

        # Also test default 4-skill run does NOT add optional sections
        outline_core = mod.generate_outline(
            tmp_root,
            topic="Core 4 Skills Only",
            card_id="d016-core-only",
            thesis_id=None,
            skills=[],
            model=mod.DEFAULT_MODEL,
            offline_mock=True,
        )
        assert outline_core["skills"] == list(mod.DEFAULT_SKILLS)
        res_core = mod.run_research_to_draft(tmp_root, outline_core, model=mod.DEFAULT_MODEL, offline_mock=True)
        with open(os.path.join(tmp_root, res_core["draftDir"], "research-brief.md"), encoding="utf-8") as fh:
            core_brief = fh.read()
        assert "company-deep-dive" not in core_brief
        assert "counter-thesis-audit" not in core_brief

    # 5. Frontend UI & index.html checks
    ui_js = read_text("js/market-research-ui.js")
    check_balanced_braces(ui_js)
    assert "'company-deep-dive'" in ui_js and "defaultChecked: false" in ui_js
    assert "'counter-thesis-audit'" in ui_js
    assert "sk.defaultChecked !== false" in ui_js
    assert "mr-skill-chip-optional" in ui_js

    css_text = read_text("style.css")
    assert ".mr-skill-chip-optional" in css_text

    index_html = read_text("index.html")
    assert "js/market-research-ui.js?v=ds10" in index_html

    print("PASS: p2-126-market-research-optional-skills (D-016)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
