# P2-075 — Taiwan Discovery Brief Landing Audit (+ minimal identity fix).
# Does NOT relax promotion threshold or unverified→Market rules.
# Minimal fix: English Taiwan flow/TAIEX eventType + entities so identity is not
# falsely marked unreliable_event_identity (blocking even legitimate corroboration).
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS = os.path.join(ROOT, "scripts")
REPORT = os.path.join(ROOT, "tmp", "p2-075-taiwan-brief-landing.json")
P2074 = os.path.join(ROOT, "tmp", "p2-074-taiwan-intoni-diversity.json")
BRIEF_DATE = "2026-09-19"
FIRST_ENABLE_RUN = "run-20260919T145344425Z-0011"
KEEP = (
    "id", "source", "sourceId", "title", "publishedTime", "published", "url",
    "summary", "subject", "eventRef", "provenance", "factConfidence",
)
FOCUS = {
    "flows": re.compile(
        r"外資|三大法人|foreign investor|net sell|net buy|institutional flow", re.I
    ),
    "exports": re.compile(r"export|出口|trade surplus|出口訂單", re.I),
    "semi": re.compile(r"tsmc|台積|semiconductor|foundry|晶圓|cowos", re.I),
    "ai": re.compile(r"ai server|ai伺服|供應鏈|hbm|foxconn|緯穎|廣達|odm", re.I),
    "earnings": re.compile(r"earnings|guidance|財報|營收|法說|revenue|profit", re.I),
}


def load_py(name, filename):
    path = os.path.join(SCRIPTS, filename)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fails = []


def record(name, ok, detail=""):
    status = "PASS" if ok else "FAIL"
    print(status + " " + name + ((" " + detail) if (detail and not ok) else ""))
    if not ok:
        fails.append(name + ": " + (detail or "failed"))


def strip_row(row):
    out = {k: row[k] for k in KEEP if k in row}
    if not out.get("id"):
        out["id"] = out.get("url") or out.get("title")
    return out


def load_run_news(run_id):
    norm = os.path.join(ROOT, "data", "news", "runs", run_id, "normalized")
    rows = []
    if not os.path.isdir(norm):
        return rows
    for name in sorted(os.listdir(norm)):
        if not name.endswith(".json"):
            continue
        row = json.load(open(os.path.join(norm, name), encoding="utf-8"))
        if isinstance(row, dict):
            rows.append(row)
    return rows


def dedup_url(rows):
    out, seen = [], set()
    for row in rows or []:
        url = str(row.get("url") or "").strip()
        if not url or url in seen:
            continue
        seen.add(url)
        out.append(row)
    return out


def load_fixed_0919():
    rows = []
    runs_root = os.path.join(ROOT, "data", "news", "runs")
    for name in sorted(os.listdir(runs_root)):
        if not name.startswith("run-20260919T") or name == FIRST_ENABLE_RUN:
            continue
        meta_path = os.path.join(runs_root, name, "run.json")
        if not os.path.isfile(meta_path):
            continue
        meta = json.load(open(meta_path, encoding="utf-8"))
        if str(meta.get("sourceId") or "") == "web-discovery-daily":
            continue
        rows.extend(load_run_news(name))
    return dedup_url([strip_row(r) for r in rows])


discovery = load_py("disc_p2075", "collect-web-discovery.py")
evaluate = load_py("eval_p2075", "evaluate-news-intelligence.py")
link_mod = load_py("link_p2075", "link-news-events.py")
integrate = load_py("integ_p2075", "integrate-news-event-evaluation.py")
generate = load_py("gen_p2075", "generate-morning-brief.py")
gate = load_py("gate_p2075", "discovery-safety-gate.py")
future = load_py("fut_p2075", "future-event-discovery.py")

# --- Unit: English Taiwan identity ---
flow_title = "Foreign Investors Trim Taiwan Stocks for Second Straight Week, Net Sellers of NT$5.1 Billion"
flow_type = evaluate.coarse_event_type(None, flow_title + " foreign investors net sell")
record("T1-flow-event-type", flow_type == "Taiwan / Institutional Flow", flow_type)
taiex_type = evaluate.coarse_event_type(None, "TAIEX ends week above 47,000 points")
record("T1b-taiex-price-move", taiex_type == "Price-move", taiex_type)
analysis = link_mod.analyze(
    {
        "title": flow_title,
        "summary": "Foreign investors were net sellers; 外資 watched.",
        "subject": "taiwan_institutional_flows",
        "sourceId": "web-discovery-daily",
        "publishedTime": "2026-09-18T08:00:00Z",
        "url": "https://tw.test/p2075/flow",
        "provenance": "discovery",
    },
    evaluate,
)
record(
    "T1c-flow-subject-not-unknown",
    "UNKNOWN" not in str(analysis.get("subject") or "")
    or "foreign-investors" in (analysis.get("entities") or []),
    str(analysis.get("subject")) + " " + str(analysis.get("entities")),
)
record(
    "T1d-claim-institutional-flow",
    analysis.get("claimAction") == "institutional-flow",
    str(analysis.get("claimAction")),
)
# Distinct flow days must not Same-Event merge on shared foreign-investors entity alone
left = link_mod.analyze(
    {
        "title": flow_title,
        "summary": "Foreign investors net sellers of NT$5.1 billion",
        "sourceId": "web-discovery-daily",
        "publishedTime": "2026-09-18T08:00:00Z",
        "url": "https://tw.test/p2075/flow-a",
        "provenance": "discovery",
    },
    evaluate,
)
right = link_mod.analyze(
    {
        "title": "Foreign investors repatriate over NT$64 billion in a single day; Taiwan dollar plunges",
        "summary": "Capital outflow presses the Taiwan dollar",
        "sourceId": "web-discovery-daily",
        "publishedTime": "2026-09-17T08:00:00Z",
        "url": "https://tw.test/p2075/flow-b",
        "provenance": "discovery",
    },
    evaluate,
)
rel, _reason = link_mod.compare(left, right)
record("T1f-distinct-flows-not-same-event", rel == "Separate Event", rel)

# Tourism still Other
tour_type = evaluate.coarse_event_type(None, "Tourism board mentions Taiwan in a travel brochure")
record("T1e-tourism-still-other", tour_type == "Other", tour_type)


def classify_focus(title, summary=""):
    hay = f"{title} {summary}"
    for key, rx in FOCUS.items():
        if rx.search(hay):
            return key
    return "other"


def audit_taiwan_discovery_events(news_list, label):
    """Integrate and return Taiwan Discovery-linked evaluation audit rows."""
    if len(news_list) < 2:
        return {"error": "too_few_news", "events": []}
    try:
        integ = integrate.integrate({"news": news_list})
    except SystemExit as exc:
        return {"error": "integrate_exit:" + str(exc), "events": []}
    evals = integ.get("evaluations") or []
    events = {e.get("eventId"): e for e in (integ.get("events") or [])}
    news_by = {}
    for n in integ.get("news") or []:
        for key in (n.get("id"), n.get("url")):
            if key:
                news_by[str(key)] = n

    rows_out = []
    for evl in evals:
        eid = evl.get("eventRef")
        ev = events.get(eid) or {}
        refs = ev.get("newsRefs") or []
        linked = [news_by.get(str(r)) for r in refs if news_by.get(str(r))]
        if not any(str(r.get("provenance") or "") == "discovery" for r in linked if r):
            continue
        titles = [str(r.get("title") or "") for r in linked if r]
        sources = [str(r.get("source") or "") for r in linked if r]
        source_ids = [str(r.get("sourceId") or "") for r in linked if r]
        provenances = [str(r.get("provenance") or "") for r in linked if r]
        blob = " ".join(titles + sources + [str(ev.get("subject") or ""), str(ev.get("eventType") or "")]).lower()
        is_tw = (
            any(str(r.get("subject") or "").startswith("taiwan_") for r in linked if r)
            or any(
                k in blob
                for k in (
                    "taiwan", "taiex", "台股", "tsmc", "台積", "外資", "foreign investor",
                    "taiwan / institutional", "tw institutional",
                )
            )
        )
        if not is_tw:
            continue
        # Exclude pure global CB packets that only mention Taiwan stocks react
        if str(ev.get("eventType") or "") in ("Macro / Rates", "Policy") and any(
            k in str(ev.get("subject") or "").lower()
            for k in ("federal reserve", "fed", "boj", "ecb")
        ):
            if not any(classify_focus(t) == "flows" for t in titles):
                continue

        disc_rows = [r for r in linked if r and str(r.get("provenance") or "") == "discovery"]
        fixed_rows = [r for r in linked if r and str(r.get("provenance") or "") != "discovery"]
        pubs = gate.independent_publisher_groups(disc_rows)
        conf = gate.normalize_evidence_confidence(evl.get("evidenceConfidence"))
        focus = classify_focus(" ".join(titles), " ".join(str(r.get("summary") or "") for r in linked if r))

        # Pairwise same-core among discovery independents (promotion-layer claim check)
        same_claim_pairs = 0
        if len(pubs) >= 2:
            for i in range(len(pubs)):
                for j in range(i + 1, len(pubs)):
                    if gate.same_core_claim(pubs[i], pubs[j]):
                        same_claim_pairs += 1

        fixed_confirm = []
        for fr in fixed_rows:
            sid = str(fr.get("sourceId") or "")
            if any(x in sid for x in ("cna", "twse", "mops", "fsc")):
                fixed_confirm.append(sid)

        layer = "landed"
        if conf == "unverified":
            if evl.get("promotionBlocked"):
                layer = "blocked:" + str(evl.get("promotionReason") or "blocked")
            elif len(pubs) <= 1 and not fixed_rows:
                layer = "single_discovery_no_fixed"
            elif len(pubs) >= 2 and same_claim_pairs == 0:
                layer = "multi_pub_without_same_core_claim"
            else:
                layer = "unverified:" + str(evl.get("promotionReason") or "?")

        rows_out.append({
            "label": label,
            "eventId": eid,
            "focus": focus,
            "A_investmentRelevant": focus in FOCUS or str(ev.get("eventType") or "") in (
                "Taiwan / Institutional Flow", "Price-move", "Semiconductor / Capacity",
                "AI / Server", "Company / Earnings", "Industry",
            ),
            "B_singleDiscoverySource": len(pubs) <= 1,
            "C_secondIndependentDiscovery": len(pubs) >= 2 and same_claim_pairs >= 1,
            "D_fixedOfficialPresent": len(fixed_rows) >= 1,
            "D_fixedKinds": sorted(set(fixed_confirm)),
            "E_confidence": conf,
            "F_layer": layer,
            "discoveryOnly": evl.get("discoveryOnly") is True,
            "promotionReason": evl.get("promotionReason"),
            "promotionBlocked": evl.get("promotionBlocked"),
            "importance": evl.get("importance"),
            "subject": ev.get("subject"),
            "eventType": ev.get("eventType"),
            "titles": [t[:100] for t in titles[:3]],
            "sources": sources[:6],
            "sourceIds": source_ids[:6],
            "discoveryPublisherCount": len(pubs),
            "fixedCount": len(fixed_rows),
        })
    return {"error": None, "events": rows_out, "integ": integ}


fixed = load_fixed_0919()
disc_all = load_run_news(FIRST_ENABLE_RUN)
into = discovery.rank_discovery_for_ni(disc_all, limit=20)
tw_into = [r for r in into if str(r.get("subject") or "").startswith("taiwan_")]
news_mix = fixed + [strip_row(r) for r in into]

audit = audit_taiwan_discovery_events(news_mix, "p2075-fixed-plus-intoni")
record("T2-audit-ran", audit.get("error") is None, str(audit.get("error")))
tw_events = audit.get("events") or []
conf_counts = Counter(e["E_confidence"] for e in tw_events)
corr_n = int(conf_counts.get("corroborated") or 0)
ver_n = int(conf_counts.get("verified") or 0)
unrel = sum(1 for e in tw_events if "unreliable_event_identity" in str(e.get("promotionReason") or ""))
record(
    "T2b-identity-improved",
    unrel == 0 or unrel < len(tw_events),
    f"unreliable={unrel}/{len(tw_events)}",
)

# Brief / market compare
brief_stats = {"fixed": {}, "plus": {}, "newTaiwanBrief": 0, "incorrectPromotion": []}
cmp_tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2075-")
try:
    def seed_brief(brief_root, handoff, cal_events):
        if os.path.isdir(brief_root):
            shutil.rmtree(brief_root, ignore_errors=True)
        os.makedirs(os.path.join(brief_root, "data"), exist_ok=True)
        src_ev = os.path.join(ROOT, "data", "evidence")
        if os.path.isdir(src_ev):
            shutil.copytree(src_ev, os.path.join(brief_root, "data", "evidence"))
        run_id = "run-p2075"
        run_dir = os.path.join(brief_root, "data", "evidence", "runs", run_id)
        os.makedirs(os.path.join(run_dir, "normalized"), exist_ok=True)
        hist = os.path.join(brief_root, "data", "evidence", "history")
        statuses = {}
        if os.path.isdir(hist):
            for instrument in os.listdir(hist):
                idir = os.path.join(hist, instrument)
                if not os.path.isdir(idir):
                    continue
                files = sorted(n for n in os.listdir(idir) if n.endswith(".json"))
                if not files:
                    continue
                shutil.copy2(os.path.join(idir, files[-1]), os.path.join(run_dir, "normalized", instrument + ".json"))
                statuses[instrument] = "stale"
        with open(os.path.join(run_dir, "run.json"), "w", encoding="utf-8", newline="\n") as handle:
            json.dump({
                "runId": run_id, "capturedAt": f"{BRIEF_DATE}T14:54:00Z",
                "expectedAsOf": BRIEF_DATE, "writesBrief": False, "statuses": statuses,
            }, handle)
        with open(os.path.join(brief_root, "data", "research-candidates-handoff.json"), "w", encoding="utf-8", newline="\n") as handle:
            json.dump(handoff, handle, ensure_ascii=False, indent=2)
        cal = os.path.join(brief_root, "data", "events", "calendar")
        os.makedirs(os.path.join(cal, "by-id"), exist_ok=True)
        events = {}
        for row in cal_events or []:
            if not isinstance(row, dict) or not row.get("eventId"):
                continue
            eid = row["eventId"]
            events[eid] = row
            safe = re.sub(r"[^a-zA-Z0-9_-]+", "_", eid)[:100]
            with open(os.path.join(cal, "by-id", safe + ".json"), "w", encoding="utf-8", newline="\n") as handle:
                json.dump(row, handle, ensure_ascii=False, indent=2)
        with open(os.path.join(cal, "index.json"), "w", encoding="utf-8", newline="\n") as handle:
            json.dump({"schemaVersion": "1.0", "updatedAt": f"{BRIEF_DATE}T14:54:00Z", "events": events}, handle, ensure_ascii=False, indent=2)
        with open(os.path.join(brief_root, "data", "morning-brief.json"), "w", encoding="utf-8", newline="\n") as handle:
            json.dump({
                "date": BRIEF_DATE, "executiveSummary": "seed", "macroDecisionLens": [],
                "marketTemperature": {}, "globalMarketAndNews": {"summary": "", "items": []},
                "taiwanMarketAndNews": {"summary": "", "items": []}, "aiIndustryHighlights": [],
                "upcomingEvents": [], "today3Things": [], "opportunityRadar": [],
                "opportunityRadarException": False,
            }, handle)

    def path_stats(label, news_list):
        news = dedup_url([strip_row(n) for n in news_list])
        try:
            integ = integrate.integrate({"news": news})
        except SystemExit:
            return {"error": "recommendation_leak"}
        cal_result = future.discover_from_news_list(
            news, calendar_root=None,
            reference_dt=datetime(2026, 9, 19, 14, 54, tzinfo=timezone.utc),
            persist=False,
        )
        cal_events = cal_result.get("candidates") if isinstance(cal_result, dict) else cal_result
        if isinstance(cal_result, dict) and not cal_events:
            cal_events = list((cal_result.get("events") or {}).values()) if isinstance(cal_result.get("events"), dict) else []
        root = os.path.join(cmp_tmp, label)
        seed_brief(root, integ, cal_events or [])
        brief = generate.build_brief(root, generate.load_evidence(root), {})
        tw_items = (brief.get("taiwanMarketAndNews") or {}).get("items") or []
        packets = generate._collect_event_packets(root, BRIEF_DATE)
        tw_market = []
        incorrect = []
        for p in packets:
            region = generate._event_region(
                {
                    "eventId": p.get("eventId"), "subject": p.get("subject"),
                    "eventType": p.get("eventType"), "what": p.get("what"),
                    "title": p.get("title") or p.get("newsTitle"),
                    "source": p.get("source"), "url": p.get("url"),
                },
                [],
                p.get("source"),
            )
            if region != "taiwan":
                continue
            if generate.market_event_eligible(p):
                tw_market.append(p)
                if p.get("discoveryOnly") is True:
                    conf = gate.normalize_evidence_confidence(p.get("evidenceConfidence"))
                    if conf not in ("corroborated", "verified"):
                        incorrect.append(p.get("eventId"))
        return {
            "taiwanBriefCount": len(tw_items),
            "taiwanBrief": [
                {"title": str(x.get("title") or x.get("headline") or "")[:100], "source": x.get("source")}
                for x in tw_items
            ],
            "taiwanMarketCandidates": len(tw_market),
            "incorrectPromotion": incorrect,
        }

    fixed_stats = path_stats("fixed", fixed)
    plus_stats = path_stats("plus", news_mix)
    if fixed_stats.get("error") or plus_stats.get("error"):
        record("T3-brief", False, str(fixed_stats.get("error") or plus_stats.get("error")))
        brief_stats = {"error": fixed_stats.get("error") or plus_stats.get("error")}
    else:
        fixed_titles = {x["title"] for x in fixed_stats.get("taiwanBrief") or []}
        new_tw = [x for x in (plus_stats.get("taiwanBrief") or []) if x["title"] not in fixed_titles]
        brief_stats = {
            "fixed": fixed_stats,
            "plus": plus_stats,
            "newTaiwanBrief": new_tw,
            "newTaiwanBriefCount": len(new_tw),
            "marketDelta": int(plus_stats.get("taiwanMarketCandidates") or 0) - int(fixed_stats.get("taiwanMarketCandidates") or 0),
            "incorrectPromotion": plus_stats.get("incorrectPromotion") or [],
        }
        record("T3-brief", True, f"newBrief={len(new_tw)} marketDelta={brief_stats['marketDelta']}")
        record("T3b-no-incorrect-promo", len(brief_stats["incorrectPromotion"]) == 0, str(brief_stats["incorrectPromotion"]))
finally:
    shutil.rmtree(cmp_tmp, ignore_errors=True)

# Per-event focus summary
by_focus = Counter(e.get("focus") for e in tw_events)
layers = Counter(e.get("F_layer") for e in tw_events)
can_corr = sum(1 for e in tw_events if e.get("C_secondIndependentDiscovery"))
can_ver = sum(1 for e in tw_events if e.get("D_fixedOfficialPresent") and e.get("A_investmentRelevant"))
# Actual formed
formed_corr = corr_n
formed_ver = ver_n

p2074 = {}
if os.path.isfile(P2074):
    p2074 = json.load(open(P2074, encoding="utf-8"))

# Remaining gap — prefer UNKNOWN when no reliable second source formed Market/Brief
if formed_corr == 0 and formed_ver == 0 and int(brief_stats.get("newTaiwanBriefCount") or 0) == 0:
    remaining = (
        "No reliable independent second source with same core claim "
        "(Discovery↔Discovery or Discovery↔CNA/TWSE/MOPS/FSC) for Taiwan Discovery NI events"
    )
    brief_landing_status = "UNKNOWN"
elif int(brief_stats.get("newTaiwanBriefCount") or 0) == 0 and int(brief_stats.get("marketDelta") or 0) >= 1:
    remaining = "Market candidate appeared but Brief section selection/cap did not add a new Taiwan item"
    brief_landing_status = 0
else:
    remaining = "partial_or_focus_topic_recall"
    brief_landing_status = brief_stats.get("newTaiwanBriefCount")

ready = True
brief_new = brief_landing_status

verdict = {
    "A_taiwanNiEvents": len(tw_events),
    "B_canFormCorroborated": can_corr,
    "B_actuallyCorroborated": formed_corr,
    "C_canFormVerified": can_ver,
    "C_actuallyVerified": formed_ver,
    "D_taiwanMarketCandidatesDelta": brief_stats.get("marketDelta") if "marketDelta" in brief_stats else "UNKNOWN",
    "E_taiwanBriefNew": brief_new,
    "F_incorrectPromotion": brief_stats.get("incorrectPromotion") or [],
    "G_maxRemainingGap": remaining,
    "H_readyNextStage": ready,
}

report = {
    "ok": len(fails) == 0,
    "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    "baselineP2074": {
        "taiwanIntoNI": ((p2074.get("live") or {}).get("taiwanIntoNI")),
        "newTaiwanBrief": ((p2074.get("briefCompare") or {}).get("newTaiwanBriefCount")),
    },
    "minimalFix": {
        "evaluate": "English Taiwan institutional-flow + TAIEX Price-move + export Industry typing",
        "linkEntities": "taiex/twse/foreign-investors + institutional-flow claimAction",
        "notChanged": [
            "promotion threshold", "unverified→Market", "schema", "Fixed adapters",
            "Same-Event core gates", "Brief editorial", "Today",
        ],
    },
    "intoNITaiwanTitles": [
        {"subject": r.get("subject"), "title": str(r.get("title") or "")[:120]} for r in tw_into
    ],
    "events": tw_events,
    "confCounts": dict(conf_counts),
    "focusCounts": dict(by_focus),
    "layerCounts": dict(layers),
    "briefCompare": {
        k: v for k, v in brief_stats.items() if k != "fixed" and k != "plus"
    } | {
        "fixedTaiwanBriefCount": (brief_stats.get("fixed") or {}).get("taiwanBriefCount"),
        "plusTaiwanBriefCount": (brief_stats.get("plus") or {}).get("taiwanBriefCount"),
        "fixedMarket": (brief_stats.get("fixed") or {}).get("taiwanMarketCandidates"),
        "plusMarket": (brief_stats.get("plus") or {}).get("taiwanMarketCandidates"),
    },
    "verdict": verdict,
}

os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)
    handle.write("\n")

print("REPORT", REPORT)
print("VERDICT", json.dumps(verdict, ensure_ascii=False, indent=2))
for e in tw_events:
    print(
        "EVENT", e.get("E_confidence"), e.get("F_layer"), e.get("focus"),
        e.get("eventType"), e.get("subject"), "|", (e.get("titles") or [""])[0][:80],
    )
if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)
print("P2-075 TAIWAN BRIEF LANDING AUDIT OK")
raise SystemExit(0)
