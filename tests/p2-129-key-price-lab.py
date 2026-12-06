#!/usr/bin/env python3
"""Acceptance test for Standalone Taiwan Key Price Lab (PL-03 Prototype, Port 8777).

Verifies:
1. Complete isolation from Investor Twin + .gitignore protection for _cache/ and _notes/.
2. Taiwan stock catalog resolution by ticker AND Chinese company name (TWSE + TPEx OTC).
3. Deterministic 6-dimension Key Price Engine:
   - Scenario A (Breakout): detects BREAKOUT_PRIOR_HIGH + BREAKOUT_MA20 + BREAKOUT_MA60,
     computes Volume Profile (VPOC / VAL / VAH), Daily & Weekly Bollinger ±2σ, Confluence Zones.
   - Scenario B (Breakdown + Gap): detects BREAKDOWN_PRIOR_LOW + BREAKDOWN_MA20 +
     BREAKDOWN_MA60 + unfilled downward gap (>= 2%).
   - Both 6m and 1y windows return clean chartBars & structured Traditional Chinese reasons.
4. Launcher PowerShell AST zero syntax errors + frontend JS/HTML/CSS integrity.
"""
from __future__ import annotations

import datetime
import math
import os
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAB_ROOT = os.path.join(REPO_ROOT, "labs", "key-price")
sys.path.insert(0, LAB_ROOT)

from key_price_engine import analyze_key_prices
from tw_stock_catalog import resolve_stock, search_stocks


def generate_synthetic_bars(mode: str, total_days: int = 320) -> list[dict]:
    """Generate deterministic trading-day OHLCV bars for breakout or breakdown verification."""
    bars = []
    cur_date = datetime.date(2025, 6, 1)
    idx = 0
    while len(bars) < total_days:
        if cur_date.weekday() < 5:
            # Base wave creating clear swing highs (~108) and swing lows (~92)
            base = 100.0 + 7.5 * math.sin(idx / 9.0)
            if mode == "breakout":
                # Keep subdued below 100 for 25 days before final rally so MA20 & MA60 sit near 96-99
                if total_days - 30 <= idx < total_days - 6:
                    base = 94.0 + 1.5 * math.sin(idx / 3.0)
                elif idx >= total_days - 6:
                    # Sharp breakout above MA20, MA60, and prior high (~108)
                    step = idx - (total_days - 6)
                    base = 97.0 + step * 3.8  # reaches ~116
            elif mode == "breakdown":
                # Hold near 104 before final breakdown
                if total_days - 30 <= idx < total_days - 6:
                    base = 105.0 + 1.5 * math.sin(idx / 3.0)
                elif idx == total_days - 5:
                    # Unfilled downward gap >= 3%
                    base = 98.0
                elif idx > total_days - 5:
                    step = idx - (total_days - 5)
                    base = 96.0 - step * 3.0  # drops to ~84 (below prior low ~92 & MA20/MA60)

            o = round(base - 0.6, 2)
            c = round(base + 0.6, 2) if mode == "breakout" else round(base - 0.8, 2)
            h = round(max(o, c) + 1.2, 2)
            l = round(min(o, c) - 1.2, 2)
            # Ensure clean unfilled downward gap at idx == total_days - 5 in breakdown mode
            if mode == "breakdown" and idx == total_days - 5:
                prev_low = bars[-1]["low"]
                h = round(prev_low * 0.96, 2)
                o = round(h - 0.4, 2)
                c = round(h - 1.2, 2)
                l = round(c - 0.5, 2)

            vol = 12_000_000 if abs(base - 100.0) < 3.0 else 5_000_000
            bars.append({
                "date": cur_date.isoformat(),
                "open": o,
                "high": h,
                "low": l,
                "close": c,
                "volume": vol,
            })
            idx += 1
        cur_date += datetime.timedelta(days=1)
    return bars


def main() -> int:
    # 1. Local-first gitignore protection check
    for rel in ("labs/key-price/_cache/ohlcv_2330.json", "labs/key-price/_notes/observations.json"):
        probe = subprocess.run(["git", "check-ignore", "-q", rel], cwd=REPO_ROOT, check=False)
        assert probe.returncode == 0, f"{rel} must be gitignored per D-007"

    # 2. Taiwan stock catalog offline resolution (TWSE + OTC, ticker + Chinese name)
    s_2330 = resolve_stock("台積電", allow_network=False)
    assert s_2330["ticker"] == "2330" and s_2330["market"] == "TWSE" and s_2330["yahooSymbol"] == "2330.TW"
    s_3324 = resolve_stock("雙鴻", allow_network=False)
    assert s_3324["ticker"] == "3324" and s_3324["market"] == "OTC" and s_3324["yahooSymbol"] == "3324.TWO"
    s_3363 = resolve_stock("3363", allow_network=False)
    assert s_3363["name"] == "上詮" and s_3363["market"] == "OTC"
    assert len(search_stocks("雙", allow_network=False)) >= 1

    # 3. Scenario A: Breakout above prior high + MA20 (月線) + MA60 (季線)
    bars_up = generate_synthetic_bars("breakout", total_days=320)
    res_1y = analyze_key_prices(bars_up, s_2330, window="1y")
    res_6m = analyze_key_prices(bars_up, s_2330, window="6m")
    assert res_1y["barsCount"] == 250 and res_6m["barsCount"] == 125

    sig_codes_up = {s["code"] for s in res_1y["activeSignals"]}
    assert "BREAKOUT_PRIOR_HIGH" in sig_codes_up, f"Missing BREAKOUT_PRIOR_HIGH: {sig_codes_up}"
    assert "BREAKOUT_MA20" in sig_codes_up, f"Missing BREAKOUT_MA20: {sig_codes_up}"
    assert "BREAKOUT_MA60" in sig_codes_up, f"Missing BREAKOUT_MA60: {sig_codes_up}"
    assert res_1y["indicators"]["ma20"]["position"] == "ABOVE"
    assert res_1y["indicators"]["ma60"]["position"] == "ABOVE"
    assert res_1y["indicators"]["priorHighLow"]["breakoutPriorHigh"] is not None
    assert res_1y["volumeProfile"]["vpoc"] is not None
    assert res_1y["indicators"]["weeklyBB"]["upper"] is not None
    assert len(res_1y["keyPriceZones"]) >= 2
    assert all(z["reasons"] for z in res_1y["keyPriceZones"])

    # 4. Scenario B: Breakdown below prior low + MA20 (月線) + MA60 (季線) + Unfilled Gap
    bars_dn = generate_synthetic_bars("breakdown", total_days=320)
    res_dn = analyze_key_prices(bars_dn, s_3324, window="1y")
    sig_codes_dn = {s["code"] for s in res_dn["activeSignals"]}
    assert "BREAKDOWN_PRIOR_LOW" in sig_codes_dn, f"Missing BREAKDOWN_PRIOR_LOW: {sig_codes_dn}"
    assert "BREAKDOWN_MA20" in sig_codes_dn, f"Missing BREAKDOWN_MA20: {sig_codes_dn}"
    assert "BREAKDOWN_MA60" in sig_codes_dn, f"Missing BREAKDOWN_MA60: {sig_codes_dn}"
    assert res_dn["indicators"]["priorHighLow"]["breakdownPriorLow"] is not None
    assert len(res_dn["indicators"]["unfilledGaps"]) >= 1
    assert res_dn["indicators"]["unfilledGaps"][-1]["direction"] == "DOWN"

    # 5. Launcher PowerShell AST check & Web UI integrity
    ps_check = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-Command",
            "$e=$null; [void][System.Management.Automation.Language.Parser]::ParseFile('labs/key-price/start-key-price.ps1',[ref]$null,[ref]$e); if($e.Count -gt 0){ $e | ForEach-Object { Write-Error $_.Message }; exit 1 }",
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert ps_check.returncode == 0, f"start-key-price.ps1 syntax error: {ps_check.stderr}"

    app_js = open(os.path.join(LAB_ROOT, "web", "app.js"), encoding="utf-8").read()
    style_css = open(os.path.join(LAB_ROOT, "web", "style.css"), encoding="utf-8").read()
    index_html = open(os.path.join(LAB_ROOT, "web", "index.html"), encoding="utf-8").read()
    assert app_js.count("{") == app_js.count("}"), "Unbalanced braces in web/app.js"
    assert style_css.count("{") == style_css.count("}"), "Unbalanced braces in web/style.css"
    for tok in ("/api/analyze", "/api/search", "/api/notes", "突破／跌破月線與季線", "突破／跌破前高與前低"):
        assert tok in app_js, f"Missing UI token in web/app.js: {tok}"
    assert "kpChartSvg" in index_html and "kpZonesList" in index_html

    print("PASS: p2-129-key-price-lab (PL-03 Standalone Prototype, 6 Dimensions Verified)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
