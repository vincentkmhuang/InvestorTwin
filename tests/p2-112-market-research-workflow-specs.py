#!/usr/bin/env python3
"""Acceptance test for Phase A Market Research Workflow Specifications (D-008).

Verifies:
1. All required workflow overview, agent specs, and 4 localized SKILL.md files exist,
   while pptx-author remains excluded (Parking Lot per Handbook 11.4).
2. Frontmatter references from research-orchestrator.md resolve to real files.
3. Constitutional guardrails (H1-H5, Investor DNA thresholds/exclusions, public-only
   data boundary D-004, draft-only write boundary, Sprint 111 assessment states) are
   present across the specifications.
4. Local draft path research/_drafts/ is ignored by Git per D-007 (Investment Data != Code).
"""
from __future__ import annotations

import os
import re
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKFLOW_ROOT = os.path.join(REPO_ROOT, "workflows", "market-research")

REQUIRED_FILES = [
    "README.md",
    "agents/research-orchestrator.md",
    "agents/card-synthesizer.md",
    "skills/sector-value-chain/SKILL.md",
    "skills/competitive-moat/SKILL.md",
    "skills/dna-valuation-check/SKILL.md",
    "skills/dna-candidate-filter/SKILL.md",
]


def read_text(rel_path: str) -> str:
    full_path = os.path.join(WORKFLOW_ROOT, rel_path)
    with open(full_path, encoding="utf-8") as handle:
        return handle.read()


def extract_frontmatter(text: str) -> str:
    match = re.match(r"^---\r?\n(.*?)\r?\n---", text, re.DOTALL)
    assert match, "Missing YAML frontmatter block"
    return match.group(1)


def main() -> int:
    # 1. Structure & Parking Lot check
    for rel in REQUIRED_FILES:
        full_path = os.path.join(WORKFLOW_ROOT, rel)
        assert os.path.isfile(full_path), f"Missing required workflow file: {rel}"

    excluded_pptx = os.path.join(WORKFLOW_ROOT, "skills", "pptx-author")
    assert not os.path.exists(excluded_pptx), "pptx-author must stay excluded (Parking Lot)"

    # 2. Frontmatter & reference integrity check
    orchestrator_text = read_text("agents/research-orchestrator.md")
    orchestrator_fm = extract_frontmatter(orchestrator_text)
    assert "writes_canonical_research: false" in orchestrator_fm
    assert "research/_drafts/" in orchestrator_fm

    skill_refs = re.findall(r"^\s*-\s*(skills/[A-Za-z0-9\-/]+\.md)\s*$", orchestrator_fm, re.MULTILINE)
    handoff_refs = re.findall(r"^handoff_agent:\s*(agents/[A-Za-z0-9\-/]+\.md)\s*$", orchestrator_fm, re.MULTILINE)
    referenced_paths = skill_refs + handoff_refs
    assert len(skill_refs) == 4, f"Expected 4 skills, got {skill_refs}"
    assert len(handoff_refs) == 1, f"Expected 1 handoff_agent, got {handoff_refs}"
    for ref in referenced_paths:
        assert os.path.isfile(os.path.join(WORKFLOW_ROOT, ref)), f"Broken reference in orchestrator: {ref}"

    synthesizer_text = read_text("agents/card-synthesizer.md")
    synthesizer_fm = extract_frontmatter(synthesizer_text)
    assert "writes_canonical_research: false" in synthesizer_fm
    assert "research/_drafts/" in synthesizer_fm

    # 3. Constitutional & Investor DNA guardrails check
    for token in ("FACT", "ESTIMATE", "INFERENCE", "UNKNOWN", "[UNSOURCED]", "Impact ≠ Recommendation"):
        assert token in orchestrator_text, f"Missing guardrail token in orchestrator: {token}"

    for token in ("SUPPORTED", "CHALLENGED", "CHANGED", "UNKNOWN", "Reference-only", "research/_drafts/"):
        assert token in synthesizer_text, f"Missing contract token in card-synthesizer: {token}"

    sector_text = read_text("skills/sector-value-chain/SKILL.md")
    for token in ("L1 題材點名", "L4 實質營收／訂單指引", "[UNSOURCED]"):
        assert token in sector_text, f"Missing token in sector-value-chain: {token}"

    moat_text = read_text("skills/competitive-moat/SKILL.md")
    for token in ("Phase 1", "Phase 2", "invalidationConditions"):
        assert token in moat_text, f"Missing token in competitive-moat: {token}"

    val_text = read_text("skills/dna-valuation-check/SKILL.md")
    for token in ("10 年 EPS", "P/E River", "P/B River", "Bollinger Bands ±2", "[UNSOURCED]", "[OUTLIER]"):
        assert token in val_text, f"Missing token in dna-valuation-check: {token}"
    for forbidden in ("mcp__capiq", "mcp__factset"):
        assert forbidden not in val_text, f"Paid MCP dependency forbidden per D-004: {forbidden}"

    filter_text = read_text("skills/dna-candidate-filter/SKILL.md")
    for token in ("臻鼎-KY", "中租-KY", "300 億元", "15 年", "10 年", "6 年", "UNVERIFIED", "EXCLUDED"):
        assert token in filter_text, f"Missing Investor DNA rule in dna-candidate-filter: {token}"

    # 4. D-007 Git boundary check: research/_drafts/ must be gitignored
    probe = subprocess.run(
        ["git", "check-ignore", "-q", "research/_drafts/sample-20261205/research-brief.md"],
        cwd=REPO_ROOT,
        check=False,
    )
    assert probe.returncode == 0, "research/_drafts/ must be ignored by .gitignore per D-007"

    print("PASS: Market Research Workflow Phase A specifications and governance checks verified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
