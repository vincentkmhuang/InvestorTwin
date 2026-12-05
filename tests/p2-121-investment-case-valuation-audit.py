#!/usr/bin/env python3
"""Acceptance test for Phase 3 UI Step 3: Investment Case Valuation Dashboard Upgrade."""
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

    # 1. Cases page markup & list grid
    for needle in (
        'id="caseListCountBadge"',
        'id="caseList" class="rc-card-grid"',
        'class="box ic-detail-shell"',
        'id="caseView"',
    ):
        assert needle in html, f"Missing Investment Cases markup in index.html: {needle}"

    # 2. Investment Case list cards with mini valuation metrics (tabular-nums)
    for token in ("ic-list-card", "ic-list-metrics", "activeCaseId"):
        assert token in app_js, f"Missing case list card feature in app.js: {token}"

    # 3. Top Valuation Summary Hero KPIs + Scenario Matrix + Aligned Details
    for token in (
        "computeImpliedMultiples",
        "renderValuationSummaryHero",
        "renderOneMethodInputCard",
        "ic-val-hero",
        "ic-kpi-grid",
        "ic-kpi-card",
        "ic-range-track",
        "ic-multiples-list",
        "ic-compare-table",
        "ic-profile-card",
        "ic-method-card",
        "ic-input-table",
        "ic-method-fv-bar",
        "ic-input-warning",
    ):
        assert token in wf_js, f"Missing valuation dashboard feature in workflow-engine.js: {token}"

    # 4. Verify Valuation Summary Hero is rendered ABOVE Valuation Profile & Inputs
    idx_hero_call = wf_js.index("this.renderValuationSummaryHero(caseObj, valuation)")
    idx_profile_call = wf_js.index("this.renderValuationProfile(caseObj.valuationProfile)")
    idx_inputs_call = wf_js.index("this.renderValuationInputs(caseObj.valuationProfile, valuation, caseObj.researchIds)")
    assert idx_hero_call < idx_profile_call < idx_inputs_call, (
        "Valuation Summary Hero must appear above Valuation Profile and Valuation Inputs"
    )

    # 5. Verify zero inline hardcoded warning color remains in renderOneMethodInputCard
    assert "#b45309" not in wf_js, "Hardcoded #b45309 still present in workflow-engine.js"

    # 6. Preserve all critical Case interactive hooks & compliance labels
    for attr in (
        'data-case-research-id=',
        'data-case-thesis-id=',
        'data-case-existing-thesis',
        'data-case-link-thesis',
        'Case working notes',
        'data-case-company-type',
        'data-case-confirm-profile',
        'data-method-value=',
        'data-method-save=',
        'data-case-mos',
        'data-case-mos-save',
        'data-investment-decision="1"',
        'data-decision-empty="1"',
        'data-case-decision-text',
        'data-case-decision-reason',
        'data-case-decision-status',
        'data-case-decision-save',
        'data-case-decision-error',
        'data-case-playbook-target',
        'data-case-playbook-initial',
        'data-case-playbook-entry-triggers',
        'data-case-playbook-monitoring-items',
        'data-case-playbook-save',
        'data-case-playbook-error',
        'data-monitoring-trigger-status',
    ):
        assert attr in wf_js, f"Missing preserved Investment Case hook in workflow-engine.js: {attr}"

    # 7. Verify tabular-nums & overflow-x: auto protection on tables and inputs
    assert 'class="it-table-wrap"><table class="ic-compare-table"' in wf_js or 'class="it-table-wrap">\n          <table class="ic-compare-table"' in wf_js
    assert 'class="it-table-wrap"><table class="ic-input-table"' in wf_js
    assert 'class="it-num" data-case-mos' in wf_js
    assert 'class="it-num" data-method-value=' in wf_js

    # 8. Strict Design System Hygiene: zero hardcoded hex outside :root, balanced braces
    assert css.count("{") == css.count("}"), "Unbalanced braces in style.css"
    root_match = re.search(r":root\s*\{(.*?)\}", css, re.DOTALL)
    assert root_match, "Missing :root block"
    hex_after_root = re.findall(r":[^;{}]*#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})\b", css[root_match.end():])
    assert not hex_after_root, f"Hardcoded hex colors found outside :root: {hex_after_root}"
    assert wf_js.count("{") == wf_js.count("}"), "Unbalanced braces in js/workflow-engine.js"
    assert app_js.count("{") == app_js.count("}"), "Unbalanced braces in app.js"

    print("PASS: Investment Case Valuation UI Upgrade verified (top KPI cards, PE/PB multiples, scenario matrix, aligned details, tabular-nums, 0 hardcoded hex).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
