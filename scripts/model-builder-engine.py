#!/usr/bin/env python3
"""Investor Twin — Deterministic Model Builder Calculation & Audit Engine (D-009).

Zero external pip dependencies. Ensures ALL financial math (8 valuation methods,
margin of safety, 2D sensitivity matrices, bisection-based reverse valuation,
financial quality bridge, and independent 10-rule model audit) is computed
deterministically in Python rather than LLM mental math.
"""
from __future__ import annotations

import argparse
import datetime
import json
import math
import os
import re
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TAIPEI_TZ = datetime.timezone(datetime.timedelta(hours=8))

ALL_VALUATION_METHODS = (
    "Forward PE",
    "Historical PE",
    "PB / ROE",
    "DCF",
    "EV/EBITDA",
    "EV/Sales",
    "Dividend Discount",
    "NAV",
)

VALID_SOURCE_TYPES = {"user", "research", "external", "system"}

FORBIDDEN_RECOMMENDATION_TERMS = (
    "強烈建議買進",
    "建議買進",
    "強力買進",
    "逢低買進",
    "逢低承接",
    "逢低布局",
    "建議賣出",
    "強烈賣出",
    "目標價",
    "強烈推薦",
    "建議放空",
    "strong buy",
    "price target",
)


def today_str() -> str:
    return datetime.datetime.now(TAIPEI_TZ).strftime("%Y-%m-%d")


def load_json(path: str):
    with open(path, encoding="utf-8-sig") as handle:
        return json.load(handle)


def write_json(path: str, payload) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def to_num(val) -> float | None:
    if val is None or val == "" or isinstance(val, bool):
        return None
    try:
        n = float(val)
        return n if math.isfinite(n) else None
    except (TypeError, ValueError):
        return None


def round2(val: float | None) -> float | None:
    if val is None or not math.isfinite(val):
        return None
    return round(val, 2)


def get_input_num(method_inputs: dict, method: str, field: str) -> float | None:
    node = (method_inputs or {}).get(method, {}).get(field)
    if isinstance(node, dict):
        return to_num(node.get("value"))
    return to_num(node)


def compute_dcf_per_share(
    fcf: float,
    growth_rate: float,
    discount_rate: float,
    terminal_growth_rate: float,
    years: int = 5,
    net_debt: float = 0.0,
    shares_outstanding: float | None = None,
) -> tuple[float | None, float | None]:
    """Two-stage DCF (5Y explicit FCF + Gordon Growth Terminal Value).

    Returns (fair_value_per_share, terminal_value_share_of_ev).
    If shares_outstanding is None, assumes fcf is already per-share FCF and net_debt is per-share.
    """
    if discount_rate <= terminal_growth_rate or discount_rate <= 0:
        return None, None
    pv_explicit = 0.0
    curr_fcf = fcf
    for yr in range(1, years + 1):
        curr_fcf = curr_fcf * (1.0 + growth_rate)
        pv_explicit += curr_fcf / ((1.0 + discount_rate) ** yr)
    tv = (curr_fcf * (1.0 + terminal_growth_rate)) / (discount_rate - terminal_growth_rate)
    pv_tv = tv / ((1.0 + discount_rate) ** years)
    ev = pv_explicit + pv_tv
    tv_share = (pv_tv / ev) if ev > 0 else None
    equity_val = ev - net_debt
    if shares_outstanding is not None:
        if shares_outstanding <= 0:
            return None, tv_share
        return equity_val / shares_outstanding, tv_share
    return equity_val, tv_share


def compute_one_method(method: str, method_inputs: dict, as_of: str) -> tuple[dict, dict]:
    """Compute bear/base/bull fair value for one method + extra diagnostics."""
    diag: dict = {}
    bear = base = bull = None

    if method == "Forward PE":
        eps = get_input_num(method_inputs, method, "forwardEPS")
        pe = get_input_num(method_inputs, method, "reasonablePE")
        pe_bear = get_input_num(method_inputs, method, "reasonablePEBear")
        pe_bull = get_input_num(method_inputs, method, "reasonablePEBull")
        if eps is not None and pe is not None:
            base = eps * pe
        if eps is not None and pe_bear is not None:
            bear = eps * pe_bear
        if eps is not None and pe_bull is not None:
            bull = eps * pe_bull

    elif method == "Historical PE":
        eps = get_input_num(method_inputs, method, "referenceEPS")
        pe_bear = get_input_num(method_inputs, method, "historicalPEBear")
        pe_base = get_input_num(method_inputs, method, "historicalPEBase")
        pe_bull = get_input_num(method_inputs, method, "historicalPEBull")
        if eps is not None:
            bear = eps * pe_bear if pe_bear is not None else None
            base = eps * pe_base if pe_base is not None else None
            bull = eps * pe_bull if pe_bull is not None else None

    elif method == "PB / ROE":
        bvps = get_input_num(method_inputs, method, "BVPS")
        pb = get_input_num(method_inputs, method, "reasonablePB")
        roe = get_input_num(method_inputs, method, "ROE")
        pb_bear = get_input_num(method_inputs, method, "reasonablePBBear")
        pb_bull = get_input_num(method_inputs, method, "reasonablePBBull")
        if bvps is not None and pb is not None:
            base = bvps * pb
        if bvps is not None and pb_bear is not None:
            bear = bvps * pb_bear
        if bvps is not None and pb_bull is not None:
            bull = bvps * pb_bull
        if roe is not None and pb is not None and pb > 0:
            diag["impliedCostOfEquityApprox"] = round(roe / pb, 4)

    elif method == "DCF":
        fcf = get_input_num(method_inputs, method, "freeCashFlow")
        g = get_input_num(method_inputs, method, "growthRate")
        wacc = get_input_num(method_inputs, method, "discountRate")
        tg = get_input_num(method_inputs, method, "terminalGrowthRate")
        net_debt = get_input_num(method_inputs, method, "netDebt") or 0.0
        shares = get_input_num(method_inputs, method, "sharesOutstanding")
        if fcf is not None and g is not None and wacc is not None and tg is not None:
            fv_base, tv_share = compute_dcf_per_share(fcf, g, wacc, tg, 5, net_debt, shares)
            base = fv_base
            diag["terminalValueShare"] = round(tv_share, 4) if tv_share is not None else None
            # Natural bear/bull bounds (+/- 1% WACC, -/+ 2% explicit growth)
            fv_bear, _ = compute_dcf_per_share(fcf, g - 0.02, wacc + 0.01, max(0.0, tg - 0.005), 5, net_debt, shares)
            fv_bull, _ = compute_dcf_per_share(fcf, g + 0.02, max(tg + 0.015, wacc - 0.01), min(wacc - 0.015, tg + 0.005), 5, net_debt, shares)
            bear = fv_bear
            bull = fv_bull

    elif method == "EV/EBITDA":
        ebitda = get_input_num(method_inputs, method, "EBITDA")
        mult = get_input_num(method_inputs, method, "reasonableEVEBITDA")
        net_debt = get_input_num(method_inputs, method, "netDebt") or 0.0
        shares = get_input_num(method_inputs, method, "sharesOutstanding")
        if ebitda is not None and mult is not None and shares is not None and shares > 0:
            base = (ebitda * mult - net_debt) / shares

    elif method == "EV/Sales":
        rev = get_input_num(method_inputs, method, "revenue")
        mult = get_input_num(method_inputs, method, "reasonableEVSales")
        net_debt = get_input_num(method_inputs, method, "netDebt") or 0.0
        shares = get_input_num(method_inputs, method, "sharesOutstanding")
        if rev is not None and mult is not None and shares is not None and shares > 0:
            base = (rev * mult - net_debt) / shares

    elif method == "Dividend Discount":
        dps = get_input_num(method_inputs, method, "DPS")
        g = get_input_num(method_inputs, method, "dividendGrowthRate")
        ke = get_input_num(method_inputs, method, "requiredReturn")
        if dps is not None and g is not None and ke is not None and ke > g:
            base = dps * (1.0 + g) / (ke - g)

    elif method == "NAV":
        assets = get_input_num(method_inputs, method, "assetValue")
        liab = get_input_num(method_inputs, method, "liabilities") or 0.0
        shares = get_input_num(method_inputs, method, "sharesOutstanding")
        if assets is not None and shares is not None and shares > 0:
            base = (assets - liab) / shares

    result = {
        "bear": round2(bear),
        "base": round2(base),
        "bull": round2(bull),
        "asOf": as_of if any(x is not None for x in (bear, base, bull)) else None,
    }
    return result, diag


def compute_quality_bridge(periods: list[dict]) -> list[dict]:
    """Compute FCF, OCF/NI conversion, FCF/NI conversion, and Net Debt deterministically."""
    out = []
    for p in periods or []:
        if not isinstance(p, dict):
            continue
        ni = to_num(p.get("netIncome"))
        ocf = to_num(p.get("ocf"))
        capex = to_num(p.get("capex"))
        cash = to_num(p.get("cash"))
        debt = to_num(p.get("totalDebt"))
        fcf = (ocf - capex) if (ocf is not None and capex is not None) else to_num(p.get("fcf"))
        ocf_conv = (ocf / ni) if (ocf is not None and ni is not None and ni > 0) else None
        fcf_conv = (fcf / ni) if (fcf is not None and ni is not None and ni > 0) else None
        net_debt = (debt - cash) if (debt is not None and cash is not None) else None
        row = dict(p)
        row["computed"] = {
            "fcf": round2(fcf),
            "ocfToNetIncome": round(ocf_conv, 3) if ocf_conv is not None else None,
            "fcfToNetIncome": round(fcf_conv, 3) if fcf_conv is not None else None,
            "netDebt": round2(net_debt),
            "capexSignFlag": "NEGATIVE_CAPEX_INPUT" if (capex is not None and capex < 0) else "OK",
        }
        out.append(row)
    return out


def compute_pe_sensitivity(eps_values: list[float], pe_values: list[float]) -> dict:
    rows = []
    for eps in eps_values:
        rows.append({
            "eps": round2(eps),
            "values": [round2(eps * pe) for pe in pe_values],
        })
    return {
        "type": "PE_x_EPS",
        "peColumns": [round2(pe) for pe in pe_values],
        "rows": rows,
    }


def compute_dcf_sensitivity(
    fcf: float,
    growth_rate: float,
    wacc_values: list[float],
    tg_values: list[float],
    net_debt: float = 0.0,
    shares_outstanding: float | None = None,
) -> dict:
    rows = []
    for wacc in wacc_values:
        vals = []
        for tg in tg_values:
            fv, _ = compute_dcf_per_share(fcf, growth_rate, wacc, tg, 5, net_debt, shares_outstanding)
            vals.append(round2(fv))
        rows.append({"wacc": round(wacc, 4), "values": vals})
    return {
        "type": "WACC_x_TerminalGrowth",
        "terminalGrowthColumns": [round(tg, 4) for tg in tg_values],
        "rows": rows,
    }


def solve_implied_dcf_growth(
    current_price: float,
    fcf: float,
    discount_rate: float,
    terminal_growth_rate: float,
    net_debt: float = 0.0,
    shares_outstanding: float | None = None,
) -> float | None:
    """Bisection solver for 5-year FCF CAGR implied by current_price."""
    if current_price <= 0 or fcf <= 0 or discount_rate <= terminal_growth_rate:
        return None
    lo, hi = -0.35, 0.85
    f_lo, _ = compute_dcf_per_share(fcf, lo, discount_rate, terminal_growth_rate, 5, net_debt, shares_outstanding)
    f_hi, _ = compute_dcf_per_share(fcf, hi, discount_rate, terminal_growth_rate, 5, net_debt, shares_outstanding)
    if f_lo is None or f_hi is None:
        return None
    if current_price < f_lo or current_price > f_hi:
        return None
    for _ in range(60):
        mid = (lo + hi) / 2.0
        f_mid, _ = compute_dcf_per_share(fcf, mid, discount_rate, terminal_growth_rate, 5, net_debt, shares_outstanding)
        if f_mid is None:
            return None
        if abs(f_mid - current_price) < 1e-6:
            return round(mid, 4)
        if f_mid < current_price:
            lo = mid
        else:
            hi = mid
    return round((lo + hi) / 2.0, 4)


def compute_reverse_valuation(current_price: float | None, method_inputs: dict) -> dict:
    if current_price is None or current_price <= 0:
        return {"currentPrice": current_price, "note": "currentPrice missing or non-positive; reverse valuation skipped."}
    out: dict = {"currentPrice": round2(current_price)}
    fwd_eps = get_input_num(method_inputs, "Forward PE", "forwardEPS")
    if fwd_eps is not None and fwd_eps > 0:
        out["impliedForwardPE"] = round2(current_price / fwd_eps)
    ref_eps = get_input_num(method_inputs, "Historical PE", "referenceEPS")
    if ref_eps is not None and ref_eps > 0:
        out["impliedTrailingPE"] = round2(current_price / ref_eps)
    base_pe = get_input_num(method_inputs, "Historical PE", "historicalPEBase") or get_input_num(method_inputs, "Forward PE", "reasonablePE")
    if base_pe is not None and base_pe > 0:
        out["impliedEPSAtBasePE"] = round2(current_price / base_pe)
    bvps = get_input_num(method_inputs, "PB / ROE", "BVPS")
    if bvps is not None and bvps > 0:
        out["impliedPB"] = round2(current_price / bvps)
    fcf = get_input_num(method_inputs, "DCF", "freeCashFlow")
    wacc = get_input_num(method_inputs, "DCF", "discountRate")
    tg = get_input_num(method_inputs, "DCF", "terminalGrowthRate")
    net_debt = get_input_num(method_inputs, "DCF", "netDebt") or 0.0
    shares = get_input_num(method_inputs, "DCF", "sharesOutstanding")
    if fcf is not None and wacc is not None and tg is not None:
        implied_g = solve_implied_dcf_growth(current_price, fcf, wacc, tg, net_debt, shares)
        out["impliedDcf5yFcfCagr"] = implied_g
    return out


def audit_case_valuation(case_obj: dict, diagnostics: dict | None = None, text_blobs: list[str] | None = None) -> dict:
    """Independent 10-rule mathematical and governance audit (skills/model-audit/SKILL.md)."""
    findings: list[dict] = []

    def add(severity: str, rule: str, message: str, path: str = "") -> None:
        findings.append({"severity": severity, "rule": rule, "path": path, "message": message})

    profile = case_obj.get("valuationProfile") or {}
    val = case_obj.get("valuation") or {}
    method_inputs = val.get("methodInputs") or {}
    method_fvs = val.get("methodFairValues") or {}
    diagnostics = diagnostics or {}

    # Rule 1: Positive-only multipliers, share counts, prices, and non-negative fair values
    positive_fields = [
        ("Forward PE", "reasonablePE"),
        ("Forward PE", "reasonablePEBear"),
        ("Forward PE", "reasonablePEBull"),
        ("Historical PE", "historicalPEBear"),
        ("Historical PE", "historicalPEBase"),
        ("Historical PE", "historicalPEBull"),
        ("PB / ROE", "reasonablePB"),
        ("EV/EBITDA", "reasonableEVEBITDA"),
        ("EV/EBITDA", "sharesOutstanding"),
        ("EV/Sales", "reasonableEVSales"),
        ("EV/Sales", "sharesOutstanding"),
        ("DCF", "sharesOutstanding"),
        ("NAV", "sharesOutstanding"),
    ]
    for m, f in positive_fields:
        n = get_input_num(method_inputs, m, f)
        if n is not None and n <= 0:
            add("CRITICAL", "R1_POSITIVE_INPUT", f"{m}.{f} = {n} 必須為正數（不可 <= 0）", f"valuation.methodInputs.{m}.{f}")

    curr_price = to_num(val.get("currentPrice"))
    if curr_price is not None and curr_price <= 0:
        add("CRITICAL", "R1_POSITIVE_PRICE", f"currentPrice = {curr_price} 不可 <= 0", "valuation.currentPrice")

    for m, fv in method_fvs.items():
        if not isinstance(fv, dict):
            continue
        for k in ("bear", "base", "bull"):
            v = to_num(fv.get(k))
            if v is not None and v < 0:
                add("CRITICAL", "R1_NON_NEGATIVE_FV", f"{m} 算出負估值 {k} = {v}", f"valuation.methodFairValues.{m}.{k}")
        # Rule 2: Monotonicity bear <= base <= bull
        vb, vm, vu = to_num(fv.get("bear")), to_num(fv.get("base")), to_num(fv.get("bull"))
        if vb is not None and vm is not None and vb > vm:
            add("WARN", "R2_MONOTONICITY", f"{m} 出現 Bear ({vb}) > Base ({vm}) 順序顛倒", f"valuation.methodFairValues.{m}")
        if vm is not None and vu is not None and vm > vu:
            add("WARN", "R2_MONOTONICITY", f"{m} 出現 Base ({vm}) > Bull ({vu}) 順序顛倒", f"valuation.methodFairValues.{m}")

    for k in ("bear", "base", "bull", "buyUnder"):
        v = to_num(val.get(k))
        if v is not None and v < 0:
            add("CRITICAL", "R1_NON_NEGATIVE_CASE_FV", f"Case-level valuation.{k} = {v} 不可為負數", f"valuation.{k}")

    # Rule 3 & 4: DCF & DDM denominator safety + Terminal Value weight
    wacc = get_input_num(method_inputs, "DCF", "discountRate")
    tg = get_input_num(method_inputs, "DCF", "terminalGrowthRate")
    if wacc is not None and tg is not None:
        if wacc <= tg or wacc <= 0:
            add("CRITICAL", "R3_DCF_DENOMINATOR", f"DCF discountRate ({wacc}) 必須嚴格大於 terminalGrowthRate ({tg})", "valuation.methodInputs.DCF")
        if tg > 0.05:
            add("WARN", "R3_DCF_HIGH_TG", f"DCF terminalGrowthRate ({tg:.2%}) 高於 5%，恐超越長期名目經濟成長常識", "valuation.methodInputs.DCF.terminalGrowthRate")
    tv_share = (diagnostics.get("DCF") or {}).get("terminalValueShare")
    if tv_share is not None and tv_share > 0.80:
        add("WARN", "R4_DCF_TV_HEAVY", f"DCF 終值現值佔總價值達 {tv_share:.1%}（> 80%），對終端假設高度敏感，須以其他方法交叉檢核", "valuation.methodFairValues.DCF")

    ddm_ke = get_input_num(method_inputs, "Dividend Discount", "requiredReturn")
    ddm_g = get_input_num(method_inputs, "Dividend Discount", "dividendGrowthRate")
    if ddm_ke is not None and ddm_g is not None and ddm_ke <= ddm_g:
        add("CRITICAL", "R3_DDM_DENOMINATOR", f"DDM requiredReturn ({ddm_ke}) 必須嚴格大於 dividendGrowthRate ({ddm_g})", "valuation.methodInputs.Dividend Discount")

    # Rule 5: Cross-method spread check
    profile_methods = [profile.get("primaryMethod"), profile.get("secondaryMethod"), profile.get("crossCheckMethod")]
    active_bases = {}
    for pm in profile_methods:
        if pm and isinstance(method_fvs.get(pm), dict):
            bv = to_num(method_fvs[pm].get("base"))
            if bv is not None and bv > 0:
                active_bases[pm] = bv
    if len(active_bases) >= 2:
        hi_v = max(active_bases.values())
        lo_v = min(active_bases.values())
        if hi_v / lo_v > 1.8:
            add("WARN", "R5_CROSS_METHOD_SPREAD", f"主／輔／交叉估值法 Base 差距達 {hi_v/lo_v:.2f} 倍（{active_bases}），需檢查假設一致性", "valuation.methodFairValues")

    # Rule 6: PB / ROE sanity check
    roe = get_input_num(method_inputs, "PB / ROE", "ROE")
    pb = get_input_num(method_inputs, "PB / ROE", "reasonablePB")
    if roe is not None and pb is not None and pb > 0:
        implied_ke = roe / pb
        if implied_ke < 0.03:
            add("WARN", "R6_PB_ROE_DISCONNECT", f"PB/ROE 隱含報酬 ROE/PB = {implied_ke:.2%}（< 3%），reasonablePB ({pb}) 相對 ROE ({roe:.1%}) 偏高", "valuation.methodInputs.PB / ROE")

    # Rule 7: Margin of safety range
    mos = to_num(val.get("marginOfSafety"))
    if mos is None:
        add("WARN", "R7_MOS_MISSING", "尚未設定安全邊際 marginOfSafety", "valuation.marginOfSafety")
    elif mos < 0 or mos > 0.75:
        add("CRITICAL", "R7_MOS_OUT_OF_RANGE", f"marginOfSafety = {mos} 超出合理區間 [0, 0.75]", "valuation.marginOfSafety")

    # Rule 8: Source & asOf completeness on populated inputs
    for m, fields in method_inputs.items():
        if not isinstance(fields, dict):
            continue
        for f, leaf in fields.items():
            if not isinstance(leaf, dict):
                continue
            if to_num(leaf.get("value")) is not None:
                st = leaf.get("sourceType")
                as_of = leaf.get("asOf")
                if st not in VALID_SOURCE_TYPES:
                    add("WARN", "R8_SOURCE_TYPE", f"{m}.{f} 缺少合法 sourceType（目前：{st}）", f"valuation.methodInputs.{m}.{f}")
                if not as_of:
                    add("WARN", "R8_ASOF_MISSING", f"{m}.{f} 缺少基準日 asOf", f"valuation.methodInputs.{m}.{f}")

    # Rule 9: Profile confirmation
    if profile.get("userConfirmed") is not True:
        add("WARN", "R9_PROFILE_UNCONFIRMED", "valuationProfile.userConfirmed 尚未經人類確認", "valuationProfile.userConfirmed")

    # Rule 10: No-recommendation text scan
    for blob in text_blobs or []:
        for term in FORBIDDEN_RECOMMENDATION_TERMS:
            if re.search(re.escape(term), str(blob or ""), flags=re.I):
                add("CRITICAL", "R10_NO_RECOMMENDATION", f"報告或備註含禁止投資建議字眼：{term}", "text")

    critical_count = sum(1 for x in findings if x["severity"] == "CRITICAL")
    warn_count = sum(1 for x in findings if x["severity"] == "WARN")
    status = "CRITICAL_FAIL" if critical_count > 0 else ("PASS_WITH_WARNINGS" if warn_count > 0 else "PASS")
    return {
        "caseId": case_obj.get("id"),
        "title": case_obj.get("title"),
        "status": status,
        "criticalCount": critical_count,
        "warnCount": warn_count,
        "findings": findings,
    }


def compute_full_model(payload: dict) -> dict:
    """Compute quality bridge, all 8 valuation methods, sensitivity grids, reverse valuation, and audit."""
    as_of = str(payload.get("asOf") or today_str())
    case_obj = json.loads(json.dumps(payload.get("case") or {}))
    profile = case_obj.get("valuationProfile") or {}
    val = case_obj.setdefault("valuation", {})
    method_inputs = val.get("methodInputs") or {}

    computed_fvs = {}
    diagnostics = {}
    for m in ALL_VALUATION_METHODS:
        fv, diag = compute_one_method(m, method_inputs, as_of)
        computed_fvs[m] = fv
        if diag:
            diagnostics[m] = diag

    val["methodFairValues"] = computed_fvs
    primary = profile.get("primaryMethod")
    mos = to_num(val.get("marginOfSafety"))
    curr_price = to_num(val.get("currentPrice"))
    if primary and primary in computed_fvs:
        pfv = computed_fvs[primary]
        val["bear"] = pfv["bear"]
        val["base"] = pfv["base"]
        val["bull"] = pfv["bull"]
        if pfv["base"] is not None and mos is not None and 0 <= mos <= 0.75:
            val["buyUnder"] = round2(pfv["base"] * (1.0 - mos))
        else:
            val["buyUnder"] = None
        if pfv["base"] is not None and pfv["base"] > 0 and curr_price is not None:
            val["currentDiscount"] = round((pfv["base"] - curr_price) / pfv["base"], 4)
        else:
            val["currentDiscount"] = None

    quality_bridge = compute_quality_bridge(payload.get("financialHistory") or [])
    reverse_val = compute_reverse_valuation(curr_price, method_inputs)

    sens_spec = payload.get("sensitivity") or {}
    sensitivities = {}
    if sens_spec.get("peGrid"):
        pg = sens_spec["peGrid"]
        sensitivities["peGrid"] = compute_pe_sensitivity(pg["epsValues"], pg["peValues"])
    if sens_spec.get("dcfGrid"):
        dg = sens_spec["dcfGrid"]
        sensitivities["dcfGrid"] = compute_dcf_sensitivity(
            dg["freeCashFlow"],
            dg["growthRate"],
            dg["waccValues"],
            dg["terminalGrowthValues"],
            dg.get("netDebt", 0.0),
            dg.get("sharesOutstanding"),
        )

    audit = audit_case_valuation(case_obj, diagnostics=diagnostics, text_blobs=payload.get("textBlobs") or [])
    return {
        "asOf": as_of,
        "case": case_obj,
        "diagnostics": diagnostics,
        "financialQualityBridge": quality_bridge,
        "reverseValuation": reverse_val,
        "sensitivities": sensitivities,
        "audit": audit,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Investor Twin Deterministic Model Builder Engine")
    parser.add_argument("--root", default=REPO_ROOT)
    parser.add_argument("--mode", required=True, choices=("audit-cases", "compute"))
    parser.add_argument("--input", default="")
    parser.add_argument("--output", default="")
    args = parser.parse_args()

    if args.mode == "audit-cases":
        cases_path = os.path.join(os.path.abspath(args.root), "data", "investment-cases.json")
        store = load_json(cases_path)
        reports = [audit_case_valuation(c) for c in (store.get("cases") or [])]
        print(json.dumps({"ok": True, "asOf": today_str(), "reports": reports}, ensure_ascii=False, indent=2))
        return 0

    if args.mode == "compute":
        if not args.input:
            raise SystemExit("--input is required for compute mode")
        payload = load_json(args.input)
        result = compute_full_model(payload)
        if args.output:
            write_json(args.output, result)
        print(json.dumps({"ok": True, "auditStatus": result["audit"]["status"], "result": result}, ensure_ascii=False, indent=2))
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())
