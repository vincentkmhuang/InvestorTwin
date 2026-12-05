#!/usr/bin/env python3
"""Investor Twin — Deterministic Earnings Variance, Valuation Drift & Trigger Engine (D-010).

Zero external pip dependencies. Directly reuses `scripts/model-builder-engine.py`
for all 8 valuation methods, reverse valuation, and 10-rule `model-audit` checks.

Computes deterministically:
  1. Quarterly earnings variance table (QoQ, YoY, bps changes, vs Consensus / Prior Est)
  2. Single-quarter cash flow quality (FCF = OCF - CapEx, OCF/NI, FCF/NI)
  3. Before vs. After valuation drift when new quarterly actuals are applied
  4. Objective Decision Trigger classification (NO_ACTION_MONITOR / RE_RUN_VALUATION / TRIGGER_DECISION_REVIEW)
"""
from __future__ import annotations

import argparse
import copy
import datetime
import importlib.util
import json
import math
import os
import re
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
TAIPEI_TZ = datetime.timezone(datetime.timedelta(hours=8))

VALID_TRANSCRIPT_STATUSES = {"FULL_TRANSCRIPT", "PARTIAL_TRANSCRIPT", "NO_TRANSCRIPT"}


def load_model_engine():
    path = os.path.join(SCRIPTS_DIR, "model-builder-engine.py")
    spec = importlib.util.spec_from_file_location("model_builder_engine_shared", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MODEL_ENGINE = load_model_engine()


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
    return MODEL_ENGINE.to_num(val)


def pct_change(actual: float | None, base: float | None) -> float | None:
    if actual is None or base is None or base == 0:
        return None
    return round((actual - base) / abs(base), 4)


def bps_change(actual_pct_points: float | None, base_pct_points: float | None) -> float | None:
    """Inputs in percentage points (e.g., 25.65 and 29.00 -> -335.0 bps)."""
    if actual_pct_points is None or base_pct_points is None:
        return None
    return round((actual_pct_points - base_pct_points) * 100.0, 1)


def compute_earnings_variance(print_data: dict) -> dict:
    """Compute QoQ, YoY, bps, vs-consensus, and cash flow conversion deterministically."""
    metrics_spec = (
        ("revenue", "營收", "pct"),
        ("grossMarginPct", "毛利率 (%)", "bps"),
        ("operatingMarginPct", "營益率 (%)", "bps"),
        ("netIncome", "稅後淨利", "pct"),
        ("eps", "稀釋 EPS", "pct"),
    )
    rows = []
    warnings = []

    for key, label, diff_mode in metrics_spec:
        node = (print_data.get("metrics") or {}).get(key) or {}
        act = to_num(node.get("actual"))
        prev_q = to_num(node.get("priorQuarter"))
        prev_y = to_num(node.get("priorYearQuarter"))
        cons = to_num(node.get("consensus"))
        prior_est = to_num(node.get("priorEstimate"))

        row = {
            "metric": key,
            "label": label,
            "unit": node.get("unit") or "",
            "actual": act,
            "priorQuarter": prev_q,
            "priorYearQuarter": prev_y,
            "consensus": cons,
            "priorEstimate": prior_est,
        }
        if diff_mode == "bps":
            row["qoqBps"] = bps_change(act, prev_q)
            row["yoyBps"] = bps_change(act, prev_y)
            row["vsConsensusBps"] = bps_change(act, cons)
            if key == "grossMarginPct" and row["qoqBps"] is not None and row["qoqBps"] <= -200.0:
                warnings.append(f"毛利率季減 {abs(row['qoqBps']):.0f} bps（從 {prev_q}% 降至 {act}%），須釐清為試產一次性費用或定價壓力")
        else:
            row["qoqPct"] = pct_change(act, prev_q)
            row["yoyPct"] = pct_change(act, prev_y)
            row["vsConsensusPct"] = pct_change(act, cons)
            row["vsPriorEstPct"] = pct_change(act, prior_est)
        rows.append(row)

    cf = print_data.get("cashFlow") or {}
    ni = to_num(((print_data.get("metrics") or {}).get("netIncome") or {}).get("actual"))
    ocf = to_num(cf.get("ocf"))
    capex = to_num(cf.get("capex"))
    fcf = (ocf - capex) if (ocf is not None and capex is not None) else to_num(cf.get("fcf"))
    ocf_ni = round(ocf / ni, 3) if (ocf is not None and ni is not None and ni > 0) else None
    fcf_ni = round(fcf / ni, 3) if (fcf is not None and ni is not None and ni > 0) else None
    capex_flag = "NEGATIVE_CAPEX_INPUT" if (capex is not None and capex < 0) else "OK"

    if fcf is not None and fcf < 0:
        warnings.append(f"本季自由現金流 FCF 為負（{round(fcf, 2)}），須對照擴產進度與籌資／負債水位")
    if ocf_ni is not None and ocf_ni < 0.5:
        warnings.append(f"本季營業現金流／淨利轉換率僅 {ocf_ni:.1%}（低於 50%），須留意應收帳款與存貨占用")

    return {
        "period": print_data.get("period") or "",
        "transcriptStatus": print_data.get("transcriptStatus") if print_data.get("transcriptStatus") in VALID_TRANSCRIPT_STATUSES else "NO_TRANSCRIPT",
        "varianceTable": rows,
        "cashFlowQuality": {
            "unit": cf.get("unit") or "",
            "ocf": MODEL_ENGINE.round2(ocf),
            "capex": MODEL_ENGINE.round2(capex),
            "fcf": MODEL_ENGINE.round2(fcf),
            "ocfToNetIncome": ocf_ni,
            "fcfToNetIncome": fcf_ni,
            "capexSignFlag": capex_flag,
            "cash": to_num(cf.get("cash")),
            "debtRatioPct": to_num(cf.get("debtRatioPct")),
        },
        "qualityWarnings": warnings,
    }


def apply_model_input_updates(base_case: dict, updates: dict, as_of: str) -> dict:
    """Apply new quarterly actuals (e.g., TTM EPS, BVPS, currentPrice) without overwriting user multiples unless explicitly specified."""
    after = copy.deepcopy(base_case)
    val = after.setdefault("valuation", {})
    if updates.get("currentPrice") is not None:
        val["currentPrice"] = to_num(updates["currentPrice"])
    mi = val.setdefault("methodInputs", {})
    for method, fields in (updates.get("methodInputs") or {}).items():
        if not isinstance(fields, dict):
            continue
        m_node = mi.setdefault(method, {})
        for field, patch in fields.items():
            if not isinstance(patch, dict):
                continue
            leaf = dict(m_node.get(field) or {})
            for k in ("value", "sourceType", "researchId", "period", "asOf"):
                if k in patch:
                    leaf[k] = patch[k]
            if not leaf.get("asOf"):
                leaf["asOf"] = as_of
            m_node[field] = leaf
    return after


def compute_valuation_drift(before_case: dict | None, model_updates: dict | None, as_of: str) -> dict:
    if not isinstance(before_case, dict) or not before_case.get("id"):
        return {"available": False, "note": "No baseline Investment Case provided."}

    before_res = MODEL_ENGINE.compute_full_model({"asOf": as_of, "case": before_case})
    b_val = before_res["case"]["valuation"]

    if not model_updates:
        return {
            "available": True,
            "updated": False,
            "primaryMethod": (before_case.get("valuationProfile") or {}).get("primaryMethod"),
            "before": {
                "bear": b_val.get("bear"),
                "base": b_val.get("base"),
                "bull": b_val.get("bull"),
                "buyUnder": b_val.get("buyUnder"),
                "currentPrice": b_val.get("currentPrice"),
                "reverseValuation": before_res["reverseValuation"],
            },
            "after": None,
            "baseDriftPct": 0.0,
            "buyUnderDriftPct": 0.0,
            "auditAfter": before_res["audit"],
        }

    after_case_in = apply_model_input_updates(before_case, model_updates, as_of)
    after_res = MODEL_ENGINE.compute_full_model({"asOf": as_of, "case": after_case_in})
    a_val = after_res["case"]["valuation"]

    return {
        "available": True,
        "updated": True,
        "primaryMethod": (after_case_in.get("valuationProfile") or {}).get("primaryMethod"),
        "before": {
            "bear": b_val.get("bear"),
            "base": b_val.get("base"),
            "bull": b_val.get("bull"),
            "buyUnder": b_val.get("buyUnder"),
            "currentPrice": b_val.get("currentPrice"),
            "reverseValuation": before_res["reverseValuation"],
        },
        "after": {
            "bear": a_val.get("bear"),
            "base": a_val.get("base"),
            "bull": a_val.get("bull"),
            "buyUnder": a_val.get("buyUnder"),
            "currentPrice": a_val.get("currentPrice"),
            "reverseValuation": after_res["reverseValuation"],
        },
        "baseDriftPct": pct_change(to_num(a_val.get("base")), to_num(b_val.get("base"))),
        "buyUnderDriftPct": pct_change(to_num(a_val.get("buyUnder")), to_num(b_val.get("buyUnder"))),
        "auditAfter": after_res["audit"],
        "updatedCase": after_res["case"],
    }


def evaluate_decision_trigger(
    key_indicators: list[dict],
    invalidation_checks: list[dict],
    kill_criteria_checks: list[dict],
    variance_result: dict,
    drift_result: dict,
    text_blobs: list[str] | None = None,
) -> dict:
    """Objective rule-based Sprint 111 assessment + Handbook 8.2 Decision Trigger."""
    triggered_items = []
    warning_items = []
    positive_confirmed = 0

    for item in key_indicators or []:
        st = str(item.get("status") or "").upper()
        if st in ("CONFIRMED", "ON_TRACK"):
            positive_confirmed += 1
        elif st == "WEAKENING":
            warning_items.append(f"指標轉弱：{item.get('indicator')}")

    for item in invalidation_checks or []:
        st = str(item.get("status") or "").upper()
        if st == "TRIGGERED":
            triggered_items.append(f"Thesis 失效條件觸發：{item.get('condition')}")
        elif st == "WATCH_WARNING":
            warning_items.append(f"Thesis 失效條件警戒：{item.get('condition')}")

    for item in kill_criteria_checks or []:
        st = str(item.get("status") or "").upper()
        if st == "TRIGGERED":
            triggered_items.append(f"Case Kill Criteria 觸發：{item.get('criteria')}")
        elif st == "WATCH_WARNING":
            warning_items.append(f"Case Kill Criteria 警戒：{item.get('criteria')}")

    for qw in variance_result.get("qualityWarnings") or []:
        warning_items.append(qw)

    drift_pct = drift_result.get("baseDriftPct")
    if drift_pct is not None and abs(drift_pct) >= 0.15:
        warning_items.append(f"估值主方法 Base 漂移達 {drift_pct:+.1%}（逾 ±15% 門檻）")

    audit_after = drift_result.get("auditAfter") or {}
    if audit_after.get("criticalCount", 0) > 0:
        warning_items.append(f"更新後模型存在 {audit_after['criticalCount']} 件 CRITICAL 稽核錯誤")

    # Scan for forbidden recommendation terms
    rec_hits = []
    for blob in text_blobs or []:
        for term in MODEL_ENGINE.FORBIDDEN_RECOMMENDATION_TERMS:
            if re.search(re.escape(term), str(blob or ""), flags=re.I):
                rec_hits.append(term)

    if triggered_items:
        trigger = "TRIGGER_DECISION_REVIEW"
        assessment = "CHANGED"
    elif warning_items:
        trigger = "RE_RUN_VALUATION"
        assessment = "CHALLENGED" if not positive_confirmed else "SUPPORTED"
        # Distinguish cleanly: if thesis indicators are strong but margin/FCF warnings exist,
        # keep assessment transparent with explicit warning flag.
        if any("警戒" in w or "轉弱" in w for w in warning_items):
            assessment = "CHALLENGED"
    elif positive_confirmed > 0:
        trigger = "NO_ACTION_MONITOR"
        assessment = "SUPPORTED"
    else:
        trigger = "NO_ACTION_MONITOR"
        assessment = "UNKNOWN"

    return {
        "assessment": assessment,
        "decisionTrigger": trigger,
        "triggeredCount": len(triggered_items),
        "warningCount": len(warning_items),
        "triggeredItems": triggered_items,
        "warningItems": warning_items,
        "recommendationViolations": sorted(set(rec_hits)),
    }


def compute_earnings_review(payload: dict) -> dict:
    as_of = str(payload.get("asOf") or today_str())
    variance = compute_earnings_variance(payload.get("earningsPrint") or {})
    drift = compute_valuation_drift(payload.get("baselineCase"), payload.get("modelUpdates"), as_of)
    trigger = evaluate_decision_trigger(
        key_indicators=payload.get("keyIndicatorChecks") or [],
        invalidation_checks=payload.get("invalidationChecks") or [],
        kill_criteria_checks=payload.get("killCriteriaChecks") or [],
        variance_result=variance,
        drift_result=drift,
        text_blobs=payload.get("textBlobs") or [],
    )
    return {
        "asOf": as_of,
        "caseId": (payload.get("baselineCase") or {}).get("id") or payload.get("caseId"),
        "cardId": payload.get("cardId"),
        "thesisId": payload.get("thesisId"),
        "period": variance["period"],
        "transcriptStatus": variance["transcriptStatus"],
        "earningsVariance": variance,
        "valuationDrift": drift,
        "triggerEvaluation": trigger,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Investor Twin Deterministic Earnings Review Engine")
    parser.add_argument("--mode", required=True, choices=("compute",))
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", default="")
    args = parser.parse_args()

    payload = load_json(args.input)
    result = compute_earnings_review(payload)
    if args.output:
        write_json(args.output, result)
    print(json.dumps({"ok": True, "result": result}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
