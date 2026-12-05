#!/usr/bin/env python3
"""Acceptance test for Phase 3 UI Step 1: Morning Brief & Daily Workbench Upgrade."""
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
    engine_js = read_text("js/data-engine.js")
    watch_js = read_text("js/investor-watch.js")
    check_js = read_text("js/investment-check.js")
    gate_js = read_text("js/candidate-gate.js")

    # 1. Morning Brief 3-second hierarchy: Hero -> Today's 3 Things -> Market Table -> News
    idx_hero = html.index('id="briefExecutiveSummary"')
    idx_three = html.index('id="briefThreeThings"')
    idx_mkt = html.index('id="briefMarketTemperature"')
    idx_global = html.index('id="briefGlobalMarket"')
    assert idx_hero < idx_three < idx_mkt < idx_global, (
        "Morning Brief hierarchy must be Hero -> Today's 3 Things -> Market Table -> News"
    )
    assert "brief-hero-actions" in html, "Missing quick action bar in Morning Brief hero"
    assert "前往今日工作台" in html, "Missing direct CTA to Today Workbench"

    # 2. Morning Brief structured focus cards & inline tags
    for token in ("brief-focus-grid", "brief-focus-card", "brief-rank-pill", "brief-inline-tag"):
        assert token in engine_js, f"Missing Morning Brief structured renderer class in data-engine.js: {token}"
        assert f".{token}" in css, f"Missing CSS rule for .{token}"

    # 3. Daily Workbench (#today) top KPI summary bar & structured cards
    idx_today_sum = html.index('id="todayWorkbenchSummary"')
    idx_meaning = html.index('id="todayMeaningSection"')
    idx_watch = html.index('id="todayInvestorWatchSection"')
    idx_check = html.index('id="todayInvestmentCheckSection"')
    idx_queue = html.index('id="todayQueueSection"')
    assert idx_today_sum < idx_meaning < idx_watch < idx_check < idx_queue, (
        "Today Workbench hierarchy must be Summary Bar -> Meaning -> Watch -> Check -> Queue"
    )
    for kpi_id in ("todayKpiMeaning", "todayKpiWatch", "todayKpiCheck", "todayKpiQueue", "todayNextActionCue"):
        assert f'id="{kpi_id}"' in html, f"Missing KPI id in index.html: {kpi_id}"
        assert kpi_id in app_js, f"Missing KPI binding in app.js: {kpi_id}"

    # 4. Structured Queue cards, deduplicated Watch/Check cards, and Gate card badges
    assert "today-queue-card" in app_js, "Missing structured Queue cards in app.js"
    assert "updateTodayWorkbenchSummary" in app_js, "Missing summary updater in app.js"
    assert "showRawSeparately" in watch_js, "Missing duplicate rawObservation guard in investor-watch.js"
    assert "today-meta-grid" in watch_js and "today-meta-grid" in check_js, "Missing structured metadata grid in Watch/Check"
    assert "showTrigger" in check_js, "Missing duplicate trigger guard in investment-check.js"
    assert "meaning-change-evidence-grid" in gate_js, "Missing structured evidence grid in candidate-gate.js"

    # 5. Preserve all critical compliance & DOM contracts
    for attr in (
        'data-today-v2="1"',
        'data-candidate-attention="1"',
        'id="morningRevA2CoreSummary"',
        'id="morningRevA2MarketTable"',
        'id="morningTodaysThreeThings"',
        'id="todayInvestorWatch"',
        'id="todayInvestmentCheck"',
        'id="todayQueueList"',
        'id="todayQueueOpenBtn"',
    ):
        assert attr in html, f"Missing preserved DOM contract: {attr}"

    # 6. CSS hygiene: zero hardcoded hex outside :root and balanced braces
    assert css.count("{") == css.count("}"), "Unbalanced braces in style.css"
    root_match = re.search(r":root\s*\{(.*?)\}", css, re.DOTALL)
    assert root_match, "Missing :root block"
    hex_after_root = re.findall(r":[^;{}]*#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})\b", css[root_match.end():])
    assert not hex_after_root, f"Hardcoded hex colors found outside :root: {hex_after_root}"

    # 7. Basic JS brace balance sanity check on all modified JS files
    for rel in ("app.js", "js/data-engine.js", "js/investor-watch.js", "js/investment-check.js", "js/candidate-gate.js"):
        src = read_text(rel)
        assert src.count("{") == src.count("}"), f"Unbalanced curly braces in {rel}"

    print("PASS: Morning Brief & Daily Workbench UI Upgrade verified (3-sec hero, Today KPI bar, structured cards, 0 hardcoded hex).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
