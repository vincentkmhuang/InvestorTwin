#!/usr/bin/env python3
"""Acceptance test for Phase 3 UI Step 2: Research Queue & Research Cards Upgrade."""
from __future__ import annotations

import os
import re
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read_text(rel: str) -> str:
    return open(os.path.join(REPO_ROOT, rel), encoding="utf-8").read()


def main() -> int:
    html = read_text("index.html")
    css = read_text("style.css")
    app_js = read_text("app.js")
    wf_js = read_text("js/workflow-engine.js")
    gate_js = read_text("js/candidate-gate.js")
    engine_js = read_text("js/data-engine.js")

    # 1. Queue & Cards unified card grids and headers in index.html
    for needle in (
        'id="queueCountBadge"',
        'class="queue-add-bar"',
        'id="queueList" class="rc-card-grid"',
        'id="queueOpportunityRadar" class="rc-radar-grid"',
        'id="cardListCountBadge"',
        'id="cardList" class="rc-card-grid"',
        'class="box rc-detail-shell"',
    ):
        assert needle in html, f"Missing Queue/Cards markup in index.html: {needle}"

    # 2. Unified list card builder (tickers, status, industry tags, 2-line snippet)
    assert "buildResearchListCard" in app_js, "Missing buildResearchListCard in app.js"
    for token in (
        "rc-list-card",
        "rc-list-card-active",
        "rc-badge-ticker",
        "rc-tag-pill",
        "rc-list-card-snippet",
        "rc-nav-bar",
    ):
        assert token in app_js, f"Missing unified card/nav token in app.js: {token}"
        assert f".{token}" in css, f"Missing CSS rule for .{token}"

    # 3. Scannable Research Card Dossier (Core Thesis + Key Indicators + Expandable Notes)
    for token in (
        "renderStructuredConclusion",
        "renderScannableNotes",
        "statusBadgeTone",
        "rc-dossier",
        "rc-detail-header",
        "rc-kpi-strip",
        "rc-core-section",
        "rc-conclusion-box",
        "rc-trace-chain",
        "rc-drawer",
        "rc-note-card",
        "rc-note-expand",
    ):
        assert token in wf_js, f"Missing scannable Research Card feature in workflow-engine.js: {token}"

    # 4. Preserve all critical Research Card DOM contracts & interactive controls
    for attr in (
        'data-integrity-gate=',
        'data-integrity-label',
        'data-current-conclusion',
        'data-thesis-id=',
        'data-create-thesis',
        'data-link-thesis',
        'data-existing-thesis',
        'data-trace="research-conclusion"',
        'data-trace="thesis"',
        'data-trace="case"',
        'data-trace="decision"',
        'data-case-evidence="supporting"',
        'data-case-evidence="counter"',
        'data-related-id=',
        'data-open-case-id=',
        'data-append-note',
        'data-append-question',
        'data-append-save',
        'data-conclusion-text',
        'data-conclusion-save',
        'data-queue-follow-up',
        'data-case-company',
        'data-case-ticker',
        'data-case-create',
        'data-evidence-intake="1"',
        'data-evidence-recheck="1"',
        'data-research-history',
        'data-linked-research-candidates="1"',
    ):
        assert attr in wf_js, f"Missing preserved DOM contract in workflow-engine.js: {attr}"

    # 5. Candidate Gate & Opportunity Radar unified cards
    assert "candidate-gate-evidence-block" in gate_js, "Missing Candidate Gate structured evidence block"
    assert "rc-radar-card" in engine_js, "Missing Opportunity Radar card rendering in data-engine.js"

    # 6. Strict Design System Hygiene: zero hardcoded hex outside :root, balanced braces
    assert css.count("{") == css.count("}"), "Unbalanced braces in style.css"
    root_match = re.search(r":root\s*\{(.*?)\}", css, re.DOTALL)
    assert root_match, "Missing :root block"
    hex_after_root = re.findall(r":[^;{}]*#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})\b", css[root_match.end():])
    assert not hex_after_root, f"Hardcoded hex colors found outside :root: {hex_after_root}"

    # 7. JS brace balance sanity check
    for rel in ("app.js", "js/workflow-engine.js", "js/candidate-gate.js", "js/data-engine.js"):
        src = read_text(rel)
        assert src.count("{") == src.count("}"), f"Unbalanced braces in {rel}"

    print("PASS: Research Queue & Research Cards UI Upgrade verified (unified cards/tags, scannable dossier, expandable notes, 0 hardcoded hex).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
