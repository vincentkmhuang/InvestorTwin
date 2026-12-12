#!/usr/bin/env python3
"""Acceptance test for Phase 3 Frontend Design System V1.0 & Market-Convention Tokens (D-012)."""
from __future__ import annotations

import os
import re
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main() -> int:
    ds_doc = os.path.join(REPO_ROOT, "docs", "design-system.md")
    assert os.path.isfile(ds_doc), "Missing docs/design-system.md"
    ds_text = open(ds_doc, encoding="utf-8").read()
    for token in ("#F8FAFC", "#FFFFFF", "#E2E8F0", "tabular-nums", "--it-tw-up", "--it-intl-up", "overflow-x: auto"):
        assert token in ds_text, f"Missing design-system.md section/token: {token}"

    css_text = open(os.path.join(REPO_ROOT, "style.css"), encoding="utf-8").read()
    assert css_text.count("{") == css_text.count("}"), "Unbalanced braces in style.css"

    root_match = re.search(r":root\s*\{(.*?)\}", css_text, re.DOTALL)
    assert root_match, "Missing :root block in style.css"
    root_block = root_match.group(1)
    tokens = re.findall(r"(--it-[a-z0-9\-]+)\s*:", root_block)
    assert len(tokens) >= 65, f"Expected >= 65 tokens, got {len(tokens)}"

    # Ensure zero hardcoded hex color codes outside :root (100% variable-driven!)
    after_root = css_text[root_match.end():]
    # Remove selector IDs like #title, #brief, #today, #cards, #cases, #morning...
    # Only check property values (after ':') for hex colors
    hex_in_values = re.findall(r":[^;{}]*#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})\b", after_root)
    assert not hex_in_values, f"Hardcoded hex colors found outside :root: {hex_in_values}"

    # Verify required design guarantees
    for req in (
        "font-variant-numeric: tabular-nums;",
        "overflow-x: auto;",
        "overflow-wrap: anywhere;",
        '[data-market="tw"][data-dir="up"]',
        '[data-market="intl"][data-dir="up"]',
        "@media (max-width: 768px)",
        "@media (max-width: 900px) and (orientation: landscape)",
        "aside{width:220px",
        ".explorer-grid{display:grid;grid-template-columns:220px 1fr",
    ):
        assert req in css_text, f"Missing required CSS rule: {req}"

    # Verify Morning Brief market tiles market-convention & tabular alignment wiring
    engine_js = open(os.path.join(REPO_ROOT, "js", "data-engine.js"), encoding="utf-8").read()
    for token in ("detectDeltaDirection", "marketConvention", "brief-market-tile", "tile.dataset.market"):
        assert token in engine_js, f"Missing market-convention wiring in data-engine.js: {token}"

    index_html = open(os.path.join(REPO_ROOT, "index.html"), encoding="utf-8").read()
    assert 'class="brief-market-tiles"' in index_html

    print(f"PASS: Design System V1.0 verified ({len(tokens)} CSS variables, 0 hardcoded hex values outside :root, market-convention delta & tabular-nums active).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
