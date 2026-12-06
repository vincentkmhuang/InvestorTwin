#!/usr/bin/env python3
"""Investor Twin — Portfolio Health, Drift & Read-Only Review Runner (D-018).

Zero external pip dependencies. STRICTLY READ-ONLY:
- Never modifies data/portfolio.json, data/investment-cases.json, data/theses/*.json, or research/<id>/
- Modes:
  --mode health : 100% deterministic math (zero LLM, zero API key needed):
                  weight drift vs targetWeightPct, single-holding & category concentration,
                  Core/Satellite balance, uncovered holdings, cross-case >90d staleness,
                  model-audit CRITICAL flags, linked Thesis health, and Margin-of-Safety zones.
  --mode review : Runs deterministic health FIRST (locking all numbers), loads
                  `workflows/portfolio-review/skills/portfolio-review-brief/SKILL.md`,
                  and produces read-only AI synthesis on hidden theme correlations,
                  Decision History attribution learning, and prioritized maintenance actions
                  (strictly Impact ≠ Recommendation; zero trade/rebalance orders).
"""
from __future__ import annotations

import argparse
import datetime
import glob
import importlib.util
import json
import os
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_MODEL = "gemini-3.8-flash"
GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
TAIPEI_TZ = datetime.timezone(datetime.timedelta(hours=8))

STALE_DAYS_THRESHOLD = 90
WEIGHT_DRIFT_THRESHOLD_PCT = 5.0
SINGLE_HOLDING_CAP_PCT = 25.0
CATEGORY_CAP_PCT = 40.0
SATELLITE_CAP_PCT = 40.0


def load_model_engine():
    path = os.path.join(SCRIPTS_DIR, "model-builder-engine.py")
    spec = importlib.util.spec_from_file_location("model_builder_engine_pf", path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


MB_ENGINE = load_model_engine()

EXTRA_FORBIDDEN_TERMS = (
    "買進評級",
    "賣出評級",
    "持有評級",
    "建議進場",
    "建議出場",
    "建議加碼",
    "建議減碼",
    "建議買入",
    "建議賣出",
    "建議停損",
    "建議停利",
    "減碼賣出",
    "再平衡賣出",
    "再平衡買進",
    "sell rating",
    "hold rating",
    "buy shares",
    "sell shares",
    "rebalance trade",
)


def taipei_now() -> datetime.datetime:
    return datetime.datetime.now(TAIPEI_TZ)


def today_str() -> str:
    return taipei_now().strftime("%Y-%m-%d")


def load_json(path: str, default=None):
    if not path or not os.path.isfile(path):
        return default
    with open(path, encoding="utf-8-sig") as handle:
        return json.load(handle)


def read_text(path: str) -> str:
    if not path or not os.path.isfile(path):
        return ""
    with open(path, encoding="utf-8-sig") as handle:
        return handle.read()


def to_num(val) -> float | None:
    if val is None or val == "" or isinstance(val, bool):
        return None
    try:
        n = float(val)
        return n if n == n else None
    except (TypeError, ValueError):
        return None


def parse_date_safe(raw: str | None) -> datetime.date | None:
    if not raw:
        return None
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", str(raw))
    if not m:
        return None
    try:
        return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def load_env_file(root: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for fn in (".env.local", ".env"):
        p = os.path.join(root, fn)
        if not os.path.isfile(p):
            continue
        try:
            with open(p, encoding="utf-8-sig") as handle:
                for raw in handle:
                    line = raw.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    k, v = line.split("=", 1)
                    k, v = k.strip(), v.strip().strip('"').strip("'")
                    if k and v and k not in out:
                        out[k] = v
        except OSError:
            continue
    return out


def resolve_api_key(root: str) -> str:
    return str(os.environ.get("GEMINI_API_KEY") or load_env_file(root).get("GEMINI_API_KEY") or "").strip()


def resolve_model(root: str, cli_model: str | None = None) -> str:
    if cli_model and cli_model.strip():
        return cli_model.strip()
    return str(os.environ.get("GEMINI_MODEL") or load_env_file(root).get("GEMINI_MODEL") or DEFAULT_MODEL).strip() or DEFAULT_MODEL


def sanitize_no_recommendation(text: str) -> tuple[str, list[str]]:
    cleaned = str(text or "")
    hits: list[str] = []
    for term in tuple(MB_ENGINE.FORBIDDEN_RECOMMENDATION_TERMS) + EXTRA_FORBIDDEN_TERMS:
        if re.search(re.escape(term), cleaned, flags=re.I):
            hits.append(term)
            cleaned = re.sub(re.escape(term), "[已移除投資建議字眼]", cleaned, flags=re.I)
    return cleaned, hits


def sanitize_nested(obj, hits_acc: list[str]):
    if isinstance(obj, str):
        cleaned, hits = sanitize_no_recommendation(obj)
        hits_acc.extend(hits)
        return cleaned
    if isinstance(obj, list):
        return [sanitize_nested(x, hits_acc) for x in obj]
    if isinstance(obj, dict):
        return {k: sanitize_nested(v, hits_acc) for k, v in obj.items()}
    return obj


def load_all_theses(root: str) -> dict[str, dict]:
    out: dict[str, dict] = {}
    tdir = os.path.join(root, "data", "theses")
    if not os.path.isdir(tdir):
        return out
    for path in sorted(glob.glob(os.path.join(tdir, "*.json"))):
        if os.path.basename(path).lower() == "schema.json":
            continue
        obj = load_json(path)
        if isinstance(obj, dict) and obj.get("thesisId"):
            out[str(obj["thesisId"])] = obj
    return out


def evaluate_case_snapshot(case_obj: dict, theses_map: dict[str, dict], as_of: str, today_d: datetime.date) -> dict:
    bundle = MB_ENGINE.compute_full_model({"asOf": as_of, "case": case_obj})
    comp_val = ((bundle.get("case") or {}).get("valuation")) or {}
    audit = bundle.get("audit") or {}
    profile = case_obj.get("valuationProfile") or {}
    val_raw = case_obj.get("valuation") or {}

    bear = comp_val.get("bear")
    base = comp_val.get("base")
    bull = comp_val.get("bull")
    buy_under = comp_val.get("buyUnder")
    curr_price = to_num(comp_val.get("currentPrice"))

    if curr_price is None or buy_under is None or buy_under <= 0:
        val_zone = "UNPRICED"
    elif curr_price <= buy_under:
        val_zone = "BELOW_BUY_UNDER"
    elif curr_price <= buy_under * 1.10:
        val_zone = "NEAR_BUY_UNDER_10PCT"
    elif bull is not None and curr_price >= bull:
        val_zone = "ABOVE_BULL"
    else:
        val_zone = "BETWEEN_BUY_UNDER_AND_BULL"

    # Valuation staleness
    origin_d = parse_date_safe((case_obj.get("origin") or {}).get("updatedAt"))
    input_dates: list[datetime.date] = []
    for method_map in (val_raw.get("methodInputs") or {}).values():
        if isinstance(method_map, dict):
            for fobj in method_map.values():
                if isinstance(fobj, dict):
                    d = parse_date_safe(fobj.get("asOf"))
                    if d:
                        input_dates.append(d)
    latest_d = max([d for d in ([origin_d] + input_dates) if d], default=None)
    days_since = (today_d - latest_d).days if latest_d else None
    is_stale = bool(days_since is not None and days_since > STALE_DAYS_THRESHOLD)

    thesis_id = case_obj.get("thesisId")
    thesis_obj = theses_map.get(str(thesis_id)) if thesis_id else None
    thesis_status = str(thesis_obj.get("status") or "").lower() if isinstance(thesis_obj, dict) else None

    dec = case_obj.get("decision")
    has_decision = bool(isinstance(dec, dict) and str(dec.get("judgment") or dec.get("decision") or "").strip())
    decision_judgment = str(dec.get("judgment") or dec.get("decision") or "").strip() if has_decision else ""

    return {
        "caseId": case_obj.get("id"),
        "title": case_obj.get("title") or case_obj.get("id"),
        "ticker": str((case_obj.get("company") or {}).get("ticker") or "").strip(),
        "primaryMethod": profile.get("primaryMethod") or "--",
        "bear": bear,
        "base": base,
        "bull": bull,
        "buyUnder": buy_under,
        "currentPrice": curr_price,
        "valuationZone": val_zone,
        "latestValuationDate": latest_d.isoformat() if latest_d else None,
        "daysSinceUpdate": days_since,
        "isStale": is_stale,
        "auditStatus": audit.get("status") or "UNKNOWN",
        "auditCriticalCount": audit.get("criticalCount", 0),
        "thesisId": thesis_id,
        "thesisStatus": thesis_status,
        "thesisInvalidation": (thesis_obj.get("invalidationConditions") or []) if isinstance(thesis_obj, dict) else [],
        "hasDecision": has_decision,
        "decisionJudgment": decision_judgment,
    }


def match_case_for_holding(item: dict, cases_by_id: dict[str, dict], cases_by_ticker: dict[str, dict]) -> dict | None:
    cid = str(item.get("caseId") or "").strip()
    if cid and cid in cases_by_id:
        return cases_by_id[cid]
    tk = str(item.get("ticker") or "").strip().upper()
    if tk and tk in cases_by_ticker:
        return cases_by_ticker[tk]
    return None


def compute_portfolio_health(root: str, as_of: str | None = None) -> dict:
    """100% deterministic portfolio health, drift, concentration, staleness, and attribution engine."""
    as_of_str = as_of or today_str()
    today_d = parse_date_safe(as_of_str) or taipei_now().date()

    pf_store = load_json(os.path.join(root, "data", "portfolio.json"), {"items": []}) or {}
    raw_items = [x for x in (pf_store.get("items") or []) if isinstance(x, dict)]
    cases_store = load_json(os.path.join(root, "data", "investment-cases.json"), {"cases": []}) or {}
    raw_cases = [x for x in (cases_store.get("cases") or []) if isinstance(x, dict)]
    theses_map = load_all_theses(root)

    case_snaps: dict[str, dict] = {}
    cases_by_id: dict[str, dict] = {}
    cases_by_ticker: dict[str, dict] = {}
    for c in raw_cases:
        cid = str(c.get("id") or "").strip()
        if not cid:
            continue
        cases_by_id[cid] = c
        tk = str((c.get("company") or {}).get("ticker") or "").strip().upper()
        if tk and tk not in cases_by_ticker:
            cases_by_ticker[tk] = c
        case_snaps[cid] = evaluate_case_snapshot(c, theses_map, as_of_str, today_d)

    # Enrich holdings deterministically
    enriched = []
    held_case_ids: set[str] = set()
    for raw in raw_items:
        linked_case = match_case_for_holding(raw, cases_by_id, cases_by_ticker)
        linked_id = linked_case.get("id") if linked_case else None
        if linked_id:
            held_case_ids.add(linked_id)
        snap = case_snaps.get(linked_id) if linked_id else None

        shares = to_num(raw.get("shares"))
        avg_cost = to_num(raw.get("avgCost"))
        price = to_num(raw.get("currentPrice"))
        if price is None and snap is not None:
            price = snap.get("currentPrice")

        mv = round(shares * price, 2) if (shares is not None and price is not None) else None
        cost = round(shares * avg_cost, 2) if (shares is not None and avg_cost is not None) else None
        pnl = round(mv - cost, 2) if (mv is not None and cost is not None) else None
        ret_pct = round(pnl / cost, 4) if (pnl is not None and cost is not None and cost > 0) else None
        tier = "satellite" if str(raw.get("tier") or "").lower() == "satellite" else "core"
        category = str(raw.get("category") or "").strip() or "未分類"

        enriched.append({
            "id": raw.get("id") or raw.get("ticker") or "",
            "ticker": str(raw.get("ticker") or "").strip(),
            "name": str(raw.get("name") or raw.get("ticker") or "").strip(),
            "tier": tier,
            "market": "intl" if str(raw.get("market") or "").lower() == "intl" else "tw",
            "category": category,
            "shares": shares,
            "avgCost": avg_cost,
            "effectivePrice": price,
            "marketValue": mv,
            "costBasis": cost,
            "pnl": pnl,
            "returnPct": ret_pct,
            "targetWeightPct": to_num(raw.get("targetWeightPct")),
            "caseId": linked_id,
            "snap": snap,
        })

    total_mv = round(sum(r["marketValue"] for r in enriched if r["marketValue"] is not None), 2)
    total_cost = round(sum(r["costBasis"] for r in enriched if r["costBasis"] is not None), 2)
    has_pnl = any(r["pnl"] is not None for r in enriched)
    total_pnl = round(sum(r["pnl"] for r in enriched if r["pnl"] is not None), 2) if has_pnl else None
    total_ret_pct = round(total_pnl / total_cost, 4) if (total_pnl is not None and total_cost > 0) else None

    core_mv = sum(r["marketValue"] for r in enriched if r["tier"] == "core" and r["marketValue"] is not None)
    sat_mv = sum(r["marketValue"] for r in enriched if r["tier"] == "satellite" and r["marketValue"] is not None)
    core_wt = round((core_mv / total_mv) * 100.0, 2) if total_mv > 0 else 0.0
    sat_wt = round((sat_mv / total_mv) * 100.0, 2) if total_mv > 0 else 0.0

    alerts: list[dict] = []
    cat_agg: dict[str, dict] = {}
    attribution_rows: list[dict] = []

    drift_count = 0
    uncovered_count = 0
    stale_count = 0
    below_buy_under_count = 0
    thesis_alert_count = 0
    audited_stale_cases: set[str] = set()

    for r in enriched:
        wt = round((r["marketValue"] / total_mv) * 100.0, 2) if (total_mv > 0 and r["marketValue"] is not None) else None
        r["weightPct"] = wt
        target_wt = r["targetWeightPct"]
        drift = round(wt - target_wt, 2) if (wt is not None and target_wt is not None) else None
        r["driftPct"] = drift

        cat = r["category"]
        if cat not in cat_agg:
            cat_agg[cat] = {"category": cat, "count": 0, "marketValue": 0.0, "pnl": 0.0, "weightPct": 0.0}
        cat_agg[cat]["count"] += 1
        if r["marketValue"] is not None:
            cat_agg[cat]["marketValue"] = round(cat_agg[cat]["marketValue"] + r["marketValue"], 2)
        if r["pnl"] is not None:
            cat_agg[cat]["pnl"] = round(cat_agg[cat]["pnl"] + r["pnl"], 2)

        label = f"{r['name']} ({r['ticker']})" if r["ticker"] and r["ticker"] != r["name"] else (r["name"] or r["ticker"])
        snap = r["snap"]

        # 1. Weight drift check
        if drift is not None and abs(drift) >= WEIGHT_DRIFT_THRESHOLD_PCT:
            drift_count += 1
            direction = "高於" if drift > 0 else "低於"
            alerts.append({
                "severity": "MEDIUM",
                "code": "WEIGHT_DRIFT",
                "target": label,
                "ticker": r["ticker"],
                "caseId": r["caseId"],
                "message": f"{label} 實際權重 {wt:.1f}% {direction}目標 {target_wt:.1f}%（偏移 {drift:+.1f}%，超過 ±{WEIGHT_DRIFT_THRESHOLD_PCT:.0f}% 警戒線）。",
            })

        # 2. Single-holding concentration
        if wt is not None and wt >= SINGLE_HOLDING_CAP_PCT and len(enriched) >= 2:
            alerts.append({
                "severity": "MEDIUM",
                "code": "SINGLE_HOLDING_CONCENTRATION",
                "target": label,
                "ticker": r["ticker"],
                "caseId": r["caseId"],
                "message": f"{label} 單一持股佔比達 {wt:.1f}%（超過 {SINGLE_HOLDING_CAP_PCT:.0f}% 單股集中度門檻）。",
            })

        # 3. Uncovered holding vs linked case checks
        if snap is None:
            uncovered_count += 1
            alerts.append({
                "severity": "MEDIUM",
                "code": "UNCOVERED_HOLDING",
                "target": label,
                "ticker": r["ticker"],
                "caseId": None,
                "message": f"{label} 尚未連結任何 Investment Case（缺少估值安全邊際與 Kill Criteria 基準）。",
            })
        else:
            if snap["auditCriticalCount"] > 0:
                alerts.append({
                    "severity": "HIGH",
                    "code": "MODEL_AUDIT_CRITICAL",
                    "target": label,
                    "ticker": r["ticker"],
                    "caseId": snap["caseId"],
                    "message": f"{label} 關聯個案（{snap['caseId']}）存在 {snap['auditCriticalCount']} 項 model-audit CRITICAL 錯誤。",
                })
            if snap["thesisStatus"] in ("challenged", "invalidated"):
                thesis_alert_count += 1
                alerts.append({
                    "severity": "HIGH",
                    "code": "THESIS_ALERT",
                    "target": label,
                    "ticker": r["ticker"],
                    "caseId": snap["caseId"],
                    "message": f"{label} 對應 Thesis（{snap['thesisId']}）狀態為 {snap['thesisStatus']}，請優先重檢失效條件。",
                })
            if snap["isStale"]:
                stale_count += 1
                audited_stale_cases.add(snap["caseId"])
                alerts.append({
                    "severity": "MEDIUM",
                    "code": "STALE_VALUATION",
                    "target": label,
                    "ticker": r["ticker"],
                    "caseId": snap["caseId"],
                    "message": f"{label} 估值已距今 {snap['daysSinceUpdate']} 天（超過 {STALE_DAYS_THRESHOLD} 天門檻），建議重檢財報與估值模型。",
                })
            if snap["valuationZone"] == "BELOW_BUY_UNDER":
                below_buy_under_count += 1
                alerts.append({
                    "severity": "INFO",
                    "code": "BELOW_BUY_UNDER",
                    "target": label,
                    "ticker": r["ticker"],
                    "caseId": snap["caseId"],
                    "message": f"持股 {label} 現價 {r['effectivePrice']} 低於安全邊際 Buy Under（{snap['buyUnder']}）。",
                })

        attribution_rows.append({
            "ticker": r["ticker"],
            "name": r["name"],
            "tier": r["tier"],
            "category": r["category"],
            "weightPct": wt,
            "targetWeightPct": target_wt,
            "driftPct": drift,
            "returnPct": r["returnPct"],
            "pnl": r["pnl"],
            "caseId": r["caseId"],
            "valuationZone": snap["valuationZone"] if snap else "UNCOVERED",
            "base": snap["base"] if snap else None,
            "buyUnder": snap["buyUnder"] if snap else None,
            "daysSinceUpdate": snap["daysSinceUpdate"] if snap else None,
            "thesisStatus": snap["thesisStatus"] if snap else None,
            "hasDecision": snap["hasDecision"] if snap else False,
            "decisionJudgment": snap["decisionJudgment"] if snap else "",
        })

    # Category concentration check
    category_breakdown = []
    for cat, obj in sorted(cat_agg.items(), key=lambda kv: kv[1]["marketValue"], reverse=True):
        c_wt = round((obj["marketValue"] / total_mv) * 100.0, 2) if total_mv > 0 else 0.0
        obj["weightPct"] = c_wt
        category_breakdown.append(obj)
        if c_wt >= CATEGORY_CAP_PCT and len(enriched) >= 2:
            alerts.append({
                "severity": "MEDIUM",
                "code": "CATEGORY_CONCENTRATION",
                "target": cat,
                "ticker": "",
                "caseId": None,
                "message": f"產業類別「{cat}」佔總市值達 {c_wt:.1f}%（超過 {CATEGORY_CAP_PCT:.0f}% 類別集中度門檻）。",
            })

    # Core / Satellite ratio check
    if total_mv > 0 and sat_wt > SATELLITE_CAP_PCT:
        alerts.append({
            "severity": "MEDIUM",
            "code": "HIGH_SATELLITE_RATIO",
            "target": "Core / Satellite 配置",
            "ticker": "",
            "caseId": None,
            "message": f"衛星部位（3–5 年）佔比達 {sat_wt:.1f}%，高於 {SATELLITE_CAP_PCT:.0f}% 參考警戒線（Core 8–10 年為 {core_wt:.1f}%）。",
        })

    # Pipeline cases cross-case staleness & Buy Under scan (even when portfolio is empty!)
    pipeline_opportunities = []
    for cid, snap in case_snaps.items():
        if cid in held_case_ids:
            continue
        pipeline_opportunities.append({
            "caseId": cid,
            "title": snap["title"],
            "ticker": snap["ticker"],
            "currentPrice": snap["currentPrice"],
            "base": snap["base"],
            "buyUnder": snap["buyUnder"],
            "valuationZone": snap["valuationZone"],
            "daysSinceUpdate": snap["daysSinceUpdate"],
            "isStale": snap["isStale"],
            "auditCriticalCount": snap["auditCriticalCount"],
            "thesisStatus": snap["thesisStatus"],
        })
        if snap["isStale"] and cid not in audited_stale_cases:
            stale_count += 1
            alerts.append({
                "severity": "MEDIUM",
                "code": "STALE_VALUATION",
                "target": f"追蹤個案 {snap['title']}",
                "ticker": snap["ticker"],
                "caseId": cid,
                "message": f"追蹤中個案 {snap['title']}（{cid}）估值已距今 {snap['daysSinceUpdate']} 天（超過 {STALE_DAYS_THRESHOLD} 天門檻）。",
            })
        if snap["auditCriticalCount"] > 0:
            alerts.append({
                "severity": "HIGH",
                "code": "MODEL_AUDIT_CRITICAL",
                "target": f"追蹤個案 {snap['title']}",
                "ticker": snap["ticker"],
                "caseId": cid,
                "message": f"追蹤中個案 {snap['title']}（{cid}）存在 {snap['auditCriticalCount']} 項 model-audit CRITICAL 錯誤。",
            })
        if snap["valuationZone"] == "BELOW_BUY_UNDER":
            below_buy_under_count += 1
            alerts.append({
                "severity": "INFO",
                "code": "BELOW_BUY_UNDER",
                "target": f"追蹤個案 {snap['title']}",
                "ticker": snap["ticker"],
                "caseId": cid,
                "message": f"追蹤中個案 {snap['title']} 現價 {snap['currentPrice']} 已低於安全邊際 Buy Under（{snap['buyUnder']}）。",
            })

    severity_rank = {"HIGH": 0, "MEDIUM": 1, "INFO": 2}
    alerts.sort(key=lambda a: (severity_rank.get(a["severity"], 9), a["code"], a["target"]))

    high_cnt = sum(1 for a in alerts if a["severity"] == "HIGH")
    med_cnt = sum(1 for a in alerts if a["severity"] == "MEDIUM")
    info_cnt = sum(1 for a in alerts if a["severity"] == "INFO")

    if high_cnt > 0:
        overall_status = "ACTION_NEEDED"
    elif med_cnt > 0:
        overall_status = "WATCH_WARNINGS"
    else:
        overall_status = "HEALTHY"

    return {
        "asOf": as_of_str,
        "readOnly": True,
        "overallStatus": overall_status,
        "totals": {
            "holdingsCount": len(enriched),
            "coreCount": sum(1 for r in enriched if r["tier"] == "core"),
            "satelliteCount": sum(1 for r in enriched if r["tier"] == "satellite"),
            "totalMarketValue": total_mv,
            "totalCostBasis": total_cost,
            "totalPnl": total_pnl,
            "totalReturnPct": total_ret_pct,
            "coreWeightPct": core_wt,
            "satelliteWeightPct": sat_wt,
            "linkedCaseCount": sum(1 for r in enriched if r["caseId"]),
            "pipelineCasesCount": len(pipeline_opportunities),
        },
        "summaryCounts": {
            "highAlerts": high_cnt,
            "mediumAlerts": med_cnt,
            "infoAlerts": info_cnt,
            "driftCount": drift_count,
            "uncoveredCount": uncovered_count,
            "staleCasesCount": stale_count,
            "belowBuyUnderCount": below_buy_under_count,
            "thesisAlertCount": thesis_alert_count,
        },
        "categoryBreakdown": category_breakdown,
        "alerts": alerts,
        "attributionRows": attribution_rows,
        "pipelineOpportunities": pipeline_opportunities,
        "specSource": "workflows/portfolio-review/skills/portfolio-health-drift/SKILL.md",
    }


def call_gemini(api_key: str, model: str, body: dict, label: str, timeout: int = 120, retries: int = 2) -> dict:
    url = f"{GEMINI_API_BASE}/{urllib.parse.quote(model, safe='')}:generateContent?key={urllib.parse.quote(api_key, safe='')}"
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    last_exc = None
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=ssl.create_default_context()) as resp:
                return json.loads(resp.read().decode("utf-8", errors="replace"))
        except urllib.error.HTTPError as exc:
            err_body = ""
            try:
                err_body = exc.read().decode("utf-8", errors="replace")[:400]
            except Exception:
                pass
            if exc.code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(2.5 * (attempt + 1))
                last_exc = RuntimeError(f"{label} HTTP {exc.code}: {err_body}")
                continue
            raise RuntimeError(f"{label} HTTP {exc.code}: {err_body}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_exc = exc
            if attempt < retries:
                time.sleep(2.5 * (attempt + 1))
                continue
            raise RuntimeError(f"{label} network error: {exc}") from exc
    raise last_exc


def extract_candidate_text(resp: dict) -> str:
    cands = resp.get("candidates") or []
    if not cands:
        raise RuntimeError("Gemini returned no candidates")
    parts = ((cands[0].get("content") or {}).get("parts")) or []
    txt = "\n".join(str(p.get("text") or "") for p in parts if isinstance(p, dict) and p.get("text")).strip()
    if not txt:
        raise RuntimeError("Gemini returned empty text")
    return txt


def parse_json_text(raw: str) -> dict:
    t = str(raw or "").strip()
    if t.startswith("```"):
        t = re.sub(r"^```(?:json)?\s*", "", t, flags=re.I)
        t = re.sub(r"\s*```$", "", t)
    s, e = t.find("{"), t.rfind("}")
    if s >= 0 and e > s:
        t = t[s : e + 1]
    return json.loads(t)


def run_portfolio_ai_review(root: str, model: str, offline_mock: bool = False) -> dict:
    spec_path = os.path.join(root, "workflows", "portfolio-review", "skills", "portfolio-review-brief", "SKILL.md")
    spec_text = read_text(spec_path)
    if not spec_text:
        raise FileNotFoundError("Missing workflows/portfolio-review/skills/portfolio-review-brief/SKILL.md")

    health = compute_portfolio_health(root)
    totals = health["totals"]
    counts = health["summaryCounts"]

    if offline_mock:
        cats = health["categoryBreakdown"]
        top_cat = cats[0]["category"] if cats else "尚未建立持股"
        exposed_tickers = [r["ticker"] or r["name"] for r in health["attributionRows"][:3]]
        attributions = []
        for r in health["attributionRows"][:5]:
            verdict = "假設鬆動或缺乏紀錄"
            if r["thesisStatus"] in ("challenged", "invalidated"):
                verdict = "假設警戒（Thesis challenged/invalidated）"
            elif r["valuationZone"] == "ABOVE_BULL":
                verdict = "估值擴張領先基本面"
            elif r["valuationZone"] == "BELOW_BUY_UNDER":
                verdict = "左側等待或安全邊際區間"
            elif r["caseId"]:
                verdict = "基本面與假設持續追蹤中"
            attributions.append({
                "ticker": r["ticker"] or r["name"],
                "caseId": r["caseId"],
                "verdict": verdict,
                "lesson": f"[FACT] 估值區間 {r['valuationZone']}、已建立決策={r['hasDecision']}；[INFERENCE] 建議對照原 Thesis 驗證指標定期覆盤。",
            })
        actions = []
        for idx, a in enumerate(health["alerts"][:3], start=1):
            actions.append({
                "priority": f"P{idx}",
                "target": a["target"],
                "action": f"優先檢視 {a['code']} 警示並補齊對應研究／估值模型檢核（非買賣指令）",
                "why": a["message"],
            })
        if not actions:
            actions.append({
                "priority": "P1",
                "target": "全投組日常維護",
                "action": "目前無高優先級警示，維持既定季報覆盤與安全邊際觀察節奏。",
                "why": "所有已連結個案均在 90 天有效期內且無 CRITICAL 稽核錯誤。",
            })

        ai_part = {
            "executiveSummary": (
                f"[FACT] 目前本機投組共 {totals['holdingsCount']} 檔持股（Core {totals['coreWeightPct']:.1f}% / "
                f"Satellite {totals['satelliteWeightPct']:.1f}%）、追蹤中個案 {totals['pipelineCasesCount']} 筆；"
                f"確定性體檢檢出 {counts['highAlerts']} 項高優先警示、{counts['mediumAlerts']} 項中度警示與 "
                f"{counts['belowBuyUnderCount']} 項低於 Buy Under 標記（離線驗證草稿，嚴格唯讀）。"
            ),
            "hiddenConcentrationRisks": [
                {
                    "theme": f"主要產業暴露集中度檢視（{top_cat}）",
                    "exposedTickers": exposed_tickers,
                    "evidenceClass": "INFERENCE" if exposed_tickers else "UNKNOWN",
                    "rationale": (
                        "若多檔持股同屬單一資本支出循環或共同美股大客戶供應鏈，景氣反轉時相關係數將顯著升高。"
                        if exposed_tickers
                        else "目前尚無持股紀錄（[UNKNOWN]），建議建立持股後再檢視跨標的隱性相關性。"
                    ),
                }
            ],
            "decisionAttributionReviews": attributions,
            "priorityMaintenanceActions": actions,
        }
    else:
        api_key = resolve_api_key(root)
        if not api_key:
            raise PermissionError("MISSING_API_KEY")

        prompt = f"""你是 Investor Twin 的定期投組體檢與決策歸因夥伴（Portfolio Review Brief，D-018）。
今天日期：{health['asOf']}（台北時間）。

【技能規格書】
{spec_text}

【確定性投組健康與偏移報告（數字已鎖定，禁止重算或竄改）】
{json.dumps(health, ensure_ascii=False, indent=2)}

請嚴格遵守 Impact ≠ Recommendation（絕不輸出買進、賣出、加碼、減碼、停損、再平衡下單指令），輸出單一合法 JSON：
{{
  "executiveSummary": "2–3 句繁體中文總覽，標示 [FACT]/[INFERENCE]",
  "hiddenConcentrationRisks": [
    {{"theme": "隱性共通主題或供應鏈風險", "exposedTickers": ["代號1", "代號2"], "evidenceClass": "FACT|INFERENCE|UNKNOWN", "rationale": "為何帳面分散但實質相關"}}
  ],
  "decisionAttributionReviews": [
    {{"ticker": "代號", "caseId": "caseId 或 null", "verdict": "基本面與假設同步兌現 | 估值擴張領先基本面 | 左側等待或正常震盪 | 假設鬆動或缺乏紀錄", "lesson": "對照原 Decision / Thesis / 估值區間之學習重點"}}
  ],
  "priorityMaintenanceActions": [
    {{"priority": "P1|P2|P3", "target": "標的或個案", "action": "研究／重估／檢核維護動作（嚴禁買賣指令）", "why": "依據確定性警示說明原因"}}
  ]
}}
"""
        resp = call_gemini(
            api_key,
            model,
            {
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
            },
            label="portfolio-review-brief",
            timeout=120,
        )
        ai_part = parse_json_text(extract_candidate_text(resp))

    rec_hits: list[str] = []
    ai_part = sanitize_nested(ai_part, rec_hits)

    return {
        "asOf": health["asOf"],
        "readOnly": True,
        "specSource": "workflows/portfolio-review/skills/portfolio-review-brief/SKILL.md",
        "deterministicHealth": health,
        "executiveSummary": ai_part.get("executiveSummary") or "",
        "hiddenConcentrationRisks": ai_part.get("hiddenConcentrationRisks") or [],
        "decisionAttributionReviews": ai_part.get("decisionAttributionReviews") or [],
        "priorityMaintenanceActions": ai_part.get("priorityMaintenanceActions") or [],
        "recommendationTermsSanitized": sorted(set(rec_hits)),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Investor Twin Portfolio Health & Read-Only AI Review Runner (D-018)")
    parser.add_argument("--root", default=REPO_ROOT)
    parser.add_argument("--mode", required=True, choices=("health", "review"))
    parser.add_argument("--model", default="")
    parser.add_argument("--offline-mock", action="store_true")
    args = parser.parse_args()

    root = os.path.abspath(args.root)
    model = resolve_model(root, args.model or None)
    try:
        if args.mode == "health":
            health = compute_portfolio_health(root)
            print(json.dumps({"ok": True, "health": health}, ensure_ascii=False))
            return 0
        if args.mode == "review":
            review = run_portfolio_ai_review(root, model=model, offline_mock=args.offline_mock)
            print(json.dumps({"ok": True, "review": review}, ensure_ascii=False))
            return 0
    except PermissionError as exc:
        if "MISSING_API_KEY" in str(exc):
            print(json.dumps({"ok": False, "error": "missing_api_key", "message": "未設定 GEMINI_API_KEY（請先執行 scripts/set-gemini-key.ps1 或設定 .env.local）"}, ensure_ascii=False))
            return 10
        print(json.dumps({"ok": False, "error": "permission_error", "message": str(exc)}, ensure_ascii=False))
        return 1
    except Exception as exc:
        print(json.dumps({"ok": False, "error": "runner_error", "message": str(exc)}, ensure_ascii=False))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
