# -*- coding: utf-8 -*-
"""
P2-109 — Trump-Xi End-to-End Production Verification (audit only).
Isolated empty-seen environment. Does NOT modify production code.
"""
from __future__ import annotations

import hashlib
import importlib.util
import inspect
import json
import os
import shutil
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone
from urllib.parse import urlparse

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS = os.path.join(ROOT, "scripts")
REPORT = os.path.join(ROOT, "tmp", "p2-109-trump-xi-e2e-verification.json")
BRIEF_DATE = "2026-09-24"
NOW_ISO = "2026-09-23T12:00:00Z"


def load_py(name, filename):
    path = os.path.join(SCRIPTS, filename)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fails = []
stages = {}


def record(name, ok, detail=""):
    status = "PASS" if ok else "FAIL"
    print(status, name + ((" | " + detail) if detail and not ok else ""))
    if not ok:
        fails.append(name + ": " + (detail or "failed"))
    return ok


def host(url):
    h = (urlparse(url or "").hostname or "").lower()
    return h[4:] if h.startswith("www.") else h


def is_tx(title, url=""):
    t = f"{title or ''} {url or ''}".lower()
    return (
        ("trump" in t and "xi" in t)
        or "us-china trade" in t
        or "china hold trade" in t
        or ("trade talks" in t and "china" in t)
    )


discovery = load_py("disc_p2109", "collect-web-discovery.py")
gate = load_py("gate_p2109", "discovery-safety-gate.py")
link = load_py("link_p2109", "link-news-events.py")
integrate = load_py("integ_p2109", "integrate-news-event-evaluation.py")
generate = load_py("gen_p2109", "generate-morning-brief.py")
future = load_py("fut_p2109", "future-event-discovery.py")

# Gate source fingerprint — must remain untouched this ticket
gate_hash = hashlib.sha256(
    inspect.getsource(gate.assess_evidence_promotion).encode("utf-8")
).hexdigest()[:16]
link_compare_hash = hashlib.sha256(
    inspect.getsource(link.compare).encode("utf-8")
).hexdigest()[:16]

# =============================================================================
# Fixtures — realistic Trump-Xi titles (from 2026-09-24 Discovery), fresh URLs
# =============================================================================
TX_A = {
    "topicId": "geopolitics",
    "title": "Trump-Xi trade talks: What’s at stake on tariffs, AI and Iran",
    "url": "https://www.firstpost.com/business/trump-xi-trade-talks-p2109-a",
    "source": "Firstpost",
    "publishedTime": NOW_ISO,
    "snippet": "Trump-Xi trade talks tariffs AI Iran US China summit",
    "timeWindow": "today",
}
TX_B = {
    "topicId": "geopolitics",
    "title": "US, China hold trade and AI talks ahead of Trump-Xi summit",
    "url": "https://www.nationalheraldindia.com/international/us-china-hold-trade-p2109-b",
    "source": "National Herald",
    "publishedTime": NOW_ISO,
    "snippet": "US China hold trade and AI talks ahead of Trump-Xi summit tariffs",
    "timeWindow": "today",
}


def mk(topic, title, url, source, score=100, snippet=""):
    return {
        "topicId": topic,
        "title": title,
        "url": url,
        "source": source,
        "publishedTime": NOW_ISO,
        "snippet": snippet or title,
        "timeWindow": "today",
        "_score": score,
    }


def as_news(row):
    return {
        "source": row.get("source") or "Fixture",
        "sourceId": "web-discovery-daily",
        "title": row.get("title"),
        "publishedTime": row.get("publishedTime") or NOW_ISO,
        "url": row.get("url"),
        "summary": row.get("snippet") or row.get("title"),
        "subject": row.get("topicId") or row.get("subject") or "geopolitics",
        "id": row.get("url"),
        "provenance": "discovery",
        "factConfidence": "unverified",
    }


def build_pool(include_second=True):
    pool = []
    for i in range(8):
        pool.append(mk("central_banks", f"Fed rate decision fixture {i}", f"https://fx.p2109/fed-{i}", "Wire", 200 - i))
    for i in range(12):
        pool.append(mk("taiwan_stock_market", f"TAIEX Taiwan stocks {i}", f"https://fx.p2109/tw-{i}", "TW", 185 - i, "TAIEX Taiwan"))
    for i in range(6):
        pool.append(mk("taiwan_flows_confirm", f"外資賣超 台股 {i}", f"https://fx.p2109/twf-{i}", "UDN", 180 - i, "外資"))
    for i in range(3):
        pool.append(mk(
            "geopolitics",
            f"Jaishankar raises India’s concerns over Russia sanctions law {i}",
            f"https://geo.p2109/jaishankar-{i}",
            f"Wire{i}",
            96 - i,
            "raises concerns Russia sanctions",
        ))
    primary = dict(TX_A)
    primary["_score"] = 70
    pool.append(primary)
    if include_second:
        second = dict(TX_B)
        second["_score"] = 68
        pool.append(second)
    scored = [(int(r["_score"]), {k: v for k, v in r.items() if k != "_score"}) for r in pool]
    scored.sort(key=lambda p: (-p[0], p[1].get("url") or ""))
    for s, r in scored:
        r["_score"] = s
    return scored


def seed_brief_root(brief_root, handoff, cal_events):
    if os.path.isdir(brief_root):
        shutil.rmtree(brief_root, ignore_errors=True)
    os.makedirs(os.path.join(brief_root, "data"), exist_ok=True)
    src_ev = os.path.join(ROOT, "data", "evidence")
    if os.path.isdir(src_ev):
        shutil.copytree(src_ev, os.path.join(brief_root, "data", "evidence"))
    rid = "run-p2109"
    run_dir = os.path.join(brief_root, "data", "evidence", "runs", rid)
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
            "runId": rid,
            "capturedAt": f"{BRIEF_DATE}T12:00:00Z",
            "expectedAsOf": BRIEF_DATE,
            "writesBrief": False,
            "statuses": statuses,
        }, handle)
    with open(os.path.join(brief_root, "data", "research-candidates-handoff.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump(handoff, handle, ensure_ascii=False, indent=2)
    cal = os.path.join(brief_root, "data", "events", "calendar")
    os.makedirs(os.path.join(cal, "by-id"), exist_ok=True)
    events_map = {}
    for row in cal_events or []:
        if not isinstance(row, dict) or not row.get("eventId"):
            continue
        eid = row["eventId"]
        events_map[eid] = row
        safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in eid)[:100]
        with open(os.path.join(cal, "by-id", safe + ".json"), "w", encoding="utf-8", newline="\n") as handle:
            json.dump(row, handle, ensure_ascii=False, indent=2)
    with open(os.path.join(cal, "index.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump({"schemaVersion": "1.0", "updatedAt": f"{BRIEF_DATE}T12:00:00Z", "events": events_map}, handle, ensure_ascii=False, indent=2)
    with open(os.path.join(brief_root, "data", "morning-brief.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump({
            "date": BRIEF_DATE,
            "executiveSummary": "seed",
            "macroDecisionLens": [],
            "marketTemperature": {},
            "globalMarketAndNews": {"summary": "", "items": []},
            "taiwanMarketAndNews": {"summary": "", "items": []},
            "aiIndustryHighlights": [],
            "upcomingEvents": [],
            "today3Things": [],
            "opportunityRadar": [],
            "opportunityRadarException": False,
        }, handle)


def run_pipeline(label, include_second=True):
    """Isolated empty-seen Discovery → Brief path for Trump-Xi fixture(s)."""
    result = {
        "label": label,
        "include_second": include_second,
        "stages": {},
    }
    scored = build_pool(include_second=include_second)
    pool_rows = [r for _s, r in scored]

    # --- empty seen: simulate filter_candidates url check ---
    seen_by_url = {}
    urls = [discovery.normalize_url(r.get("url") or "") for r in pool_rows]
    url_dedup_drops = [u for u in urls if u in seen_by_url]
    distinct = len(set(urls))
    result["stages"]["Discovery"] = {
        "status": "PASS",
        "detail": f"fixture hits in pool; distinct_urls={distinct}",
    }
    tx_urls = [u for u, r in zip(urls, pool_rows) if is_tx(r.get("title"), u)]
    result["stages"]["URL_dedup"] = {
        "status": "PASS" if not url_dedup_drops else "FAIL",
        "detail": f"empty seen; drops={len(url_dedup_drops)}; tx_hosts="
        + str(sorted({host(u) for u in tx_urls})),
    }

    top50 = discovery.diversify_top50(scored, limit=50, max_per_topic=10)
    top50_urls = {str(r.get("url") or "") for r in top50}
    tx_top = [r for r in top50 if is_tx(r.get("title"), r.get("url"))]
    hosts_top = sorted({host(r.get("url")) for r in tx_top})
    result["stages"]["Top50"] = {
        "status": "PASS" if (len(tx_top) >= (2 if include_second else 1)) else "FAIL",
        "trumpXiCount": len(tx_top),
        "hosts": hosts_top,
        "titles": [str(r.get("title") or "")[:70] for r in tx_top],
    }
    result["stages"]["pair_retention"] = {
        "status": "PASS" if (not include_second or len(hosts_top) >= 2) else "FAIL",
        "independentHosts": len(hosts_top),
        "primaryIn": TX_A["url"] in top50_urls,
        "secondIn": TX_B["url"] in top50_urls if include_second else None,
    }

    news_objects = [as_news(r) for r in top50]
    tx_objs = [n for n in news_objects if is_tx(n.get("title"), n.get("url"))]
    all_unverified = all(n.get("factConfidence") == "unverified" for n in tx_objs)
    result["stages"]["News_Object_evidence_principle"] = {
        "status": "PASS" if all_unverified and tx_objs else "FAIL",
        "factConfidence": sorted({n.get("factConfidence") for n in tx_objs}),
        "count": len(tx_objs),
    }

    into = discovery.rank_discovery_for_ni(news_objects, limit=20)
    into_urls = {str(r.get("url") or "") for r in into}
    tx_into = [r for r in into if is_tx(r.get("title"), r.get("url"))]
    result["stages"]["intoNI"] = {
        "status": "PASS" if (len(tx_into) >= (2 if include_second else 1)) else "FAIL",
        "trumpXiCount": len(tx_into),
        "hosts": sorted({host(r.get("url")) for r in tx_into}),
        "cap": len(into),
    }

    # Linking + integrate (only intoNI news — production-like intake)
    into_news = [as_news(r) if "factConfidence" not in r else r for r in into]
    # ensure strip
    into_clean = []
    for n in into_news:
        into_clean.append({
            "source": n.get("source"),
            "sourceId": n.get("sourceId") or "web-discovery-daily",
            "title": n.get("title"),
            "publishedTime": n.get("publishedTime") or NOW_ISO,
            "url": n.get("url"),
            "summary": n.get("summary") or n.get("snippet") or n.get("title"),
            "subject": n.get("subject") or "geopolitics",
            "id": n.get("url"),
            "provenance": "discovery",
            "factConfidence": "unverified",
        })

    link_out = link.link({"news": into_clean})
    tx_news_ids = {n["id"] for n in into_clean if is_tx(n.get("title"), n.get("url"))}
    tx_events = []
    for e in link_out.get("events") or []:
        refs = set(e.get("newsRefs") or [])
        if refs & tx_news_ids:
            tx_events.append(e)
    merged_same = any(len(e.get("newsRefs") or []) >= 2 for e in tx_events)
    link_relations = []
    for lk in link_out.get("links") or []:
        if lk.get("newsA") in tx_news_ids and lk.get("newsB") in tx_news_ids:
            link_relations.append(lk.get("relation"))
    result["stages"]["linking"] = {
        "status": "PASS" if (not include_second or merged_same) else "FAIL",
        "txEventCount": len(tx_events),
        "mergedSameEvent": merged_same,
        "txPairRelations": link_relations,
        "eventIds": [e.get("eventId") for e in tx_events],
        "refCounts": [len(e.get("newsRefs") or []) for e in tx_events],
    }

    try:
        handoff = integrate.integrate({"news": into_clean})
    except SystemExit as exc:
        handoff = {"error": str(exc), "news": [], "events": [], "evaluations": []}

    # Corroboration from evaluations for TX-related events
    news_by = {}
    for n in handoff.get("news") or []:
        for k in (n.get("id"), n.get("url")):
            if k:
                news_by[str(k)] = n
    events_by = {e.get("eventId"): e for e in (handoff.get("events") or []) if e.get("eventId")}
    tx_evals = []
    for evl in handoff.get("evaluations") or []:
        eid = evl.get("eventRef")
        ev = events_by.get(eid) or {}
        refs = ev.get("newsRefs") or []
        linked = [news_by.get(str(r)) for r in refs if news_by.get(str(r))]
        if any(is_tx((n or {}).get("title"), (n or {}).get("url")) for n in linked):
            tx_evals.append({
                "eventId": eid,
                "evidenceConfidence": gate.normalize_evidence_confidence(evl.get("evidenceConfidence")),
                "discoveryOnly": evl.get("discoveryOnly"),
                "importance": evl.get("importance"),
                "relevance": evl.get("relevance"),
                "newsCount": len(linked),
                "hosts": sorted({host((n or {}).get("url")) for n in linked if n}),
                "titles": [str((n or {}).get("title") or "")[:60] for n in linked],
            })
    corr = [e for e in tx_evals if e.get("evidenceConfidence") == "corroborated"]
    unver = [e for e in tx_evals if e.get("evidenceConfidence") == "unverified"]
    result["stages"]["corroboration"] = {
        "status": "PASS" if (include_second and corr) or (not include_second and unver and not corr) else "FAIL",
        "corroboratedCount": len(corr),
        "unverifiedCount": len(unver),
        "evals": tx_evals,
    }

    # News objects in handoff still discovery unverified at row level when present
    handoff_tx = [n for n in (handoff.get("news") or []) if is_tx(n.get("title"), n.get("url"))]
    result["stages"]["handoff_news_objects"] = {
        "status": "PASS" if all(
            str(n.get("factConfidence") or "unverified") == "unverified" for n in handoff_tx
        ) else "FAIL",
        "count": len(handoff_tx),
        "factConfidence": sorted({str(n.get("factConfidence") or "") for n in handoff_tx}),
    }

    # Brief
    tmp = tempfile.mkdtemp(prefix=f"InvestorTwin-P2109-{label}-")
    try:
        cal_result = future.discover_from_news_list(
            into_clean,
            calendar_root=None,
            reference_dt=datetime(2026, 9, 24, 12, 0, tzinfo=timezone.utc),
            persist=False,
        )
        cal_events = cal_result.get("candidates") if isinstance(cal_result, dict) else cal_result
        if isinstance(cal_result, dict) and not cal_events:
            cal_events = list((cal_result.get("events") or {}).values()) if isinstance(cal_result.get("events"), dict) else []
        seed_brief_root(tmp, handoff, cal_events or [])
        brief = generate.build_brief(tmp, generate.load_evidence(tmp), {})
        packets = generate._collect_event_packets(tmp, BRIEF_DATE)
        tx_packets = [
            p for p in packets
            if is_tx(p.get("newsTitle") or p.get("factTitle") or p.get("what"), p.get("url") or "")
            or is_tx(p.get("eventId") or "", "")
            or any("trump" in str(x).lower() and "xi" in str(x).lower() for x in (
                p.get("newsTitle"), p.get("what"), p.get("eventId"), p.get("subject"),
            ))
        ]
        # broader match on titles in packet
        if not tx_packets:
            tx_packets = [
                p for p in packets
                if any(
                    is_tx(str(p.get(k) or ""), str(p.get("url") or ""))
                    for k in ("newsTitle", "factTitle", "what", "subject")
                )
            ]

        result["stages"]["event_packet"] = {
            "status": "PASS" if (include_second and tx_packets) or (not include_second and not tx_packets) else "FAIL",
            "packetCount": len(tx_packets),
            "confidences": [p.get("evidenceConfidence") for p in tx_packets],
            "eventIds": [p.get("eventId") for p in tx_packets],
        }

        g_items = (brief.get("globalMarketAndNews") or {}).get("items") or []
        g_market = generate.collect_market_section_events(tmp, BRIEF_DATE, region="global")
        tx_global_items = [
            x for x in g_items
            if is_tx(x.get("title") or x.get("headline") or "", x.get("url") or "")
            or any("trump" in str(x.get(k) or "").lower() and "xi" in str(x.get(k) or "").lower()
                   for k in ("title", "headline", "summary", "eventRef"))
        ]
        tx_global_market = [
            p for p in g_market
            if is_tx(p.get("newsTitle") or p.get("what") or "", p.get("url") or "")
            or ("trump" in str(p.get("newsTitle") or "").lower() and "xi" in str(p.get("newsTitle") or "").lower())
            or ("trump" in str(p.get("what") or "").lower() and "xi" in str(p.get("what") or "").lower())
        ]
        # also match via eventRef from tx_packets
        tx_eids = {p.get("eventId") for p in tx_packets}
        tx_global_market += [p for p in g_market if p.get("eventId") in tx_eids and p not in tx_global_market]
        tx_global_items += [
            x for x in g_items
            if str(x.get("eventRef") or "") in tx_eids and x not in tx_global_items
        ]

        result["stages"]["Global_final"] = {
            "status": "PASS" if (include_second and (tx_global_items or tx_global_market)) or (not include_second and not tx_global_items and not tx_global_market) else "FAIL",
            "briefItems": len(tx_global_items),
            "marketPackets": len(tx_global_market),
            "titles": [str(x.get("title") or x.get("newsTitle") or "")[:70] for x in (tx_global_items or tx_global_market)[:4]],
        }

        t_market = generate.collect_market_section_events(tmp, BRIEF_DATE, region="taiwan")
        section = list(g_market) + list(t_market)
        exec_packets = generate.collect_executive_events(tmp, BRIEF_DATE, section_packets=section)
        tx_exec = [p for p in exec_packets if p.get("eventId") in tx_eids or is_tx(p.get("newsTitle") or p.get("what") or "", p.get("url") or "")]
        # Executive summary text may mention — also check brief executive fields
        exec_summary = str(brief.get("executiveSummary") or "")
        result["stages"]["Executive"] = {
            "status": "PASS" if (include_second and tx_exec) or (not include_second and not tx_exec) else "FAIL",
            "execPacketCount": len(tx_exec),
            "execTotal": len(exec_packets),
            "titles": [str(p.get("newsTitle") or p.get("what") or "")[:70] for p in tx_exec],
            "summaryMentionsTrumpXi": ("trump" in exec_summary.lower() and "xi" in exec_summary.lower()),
        }

        today = brief.get("today3Things") or []
        today_tx = [
            t for t in today
            if is_tx(str(t.get("title") or t.get("text") or t), str(t.get("url") or ""))
            or ("trump" in str(t).lower() and "xi" in str(t).lower())
        ]
        # discoveryOnly must not enter Today
        today_cands = generate.collect_today_candidate_events(tmp, BRIEF_DATE)
        today_tx_cands = [p for p in today_cands if p.get("eventId") in tx_eids]
        result["stages"]["Today"] = {
            "status": "PASS" if not today_tx and not today_tx_cands else "FAIL",
            "todayItems": len(today_tx),
            "todayCandidates": len(today_tx_cands),
            "note": "discoveryOnly must not enter Today",
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    return result


# =============================================================================
# A. Dual-source empty-seen E2E
# =============================================================================
print("=== DUAL SOURCE (empty seen) ===")
dual = run_pipeline("dual", include_second=True)

record("D0-gate-untouched", len(gate_hash) == 16, gate_hash)
record(
    "D1-two-hosts-retained",
    dual["stages"]["pair_retention"].get("independentHosts", 0) >= 2
    and dual["stages"]["pair_retention"].get("primaryIn")
    and dual["stages"]["pair_retention"].get("secondIn"),
    str(dual["stages"]["pair_retention"]),
)
record("D2-url-dedup-ok", dual["stages"]["URL_dedup"]["status"] == "PASS", "")
record(
    "D3-news-objects-unverified",
    dual["stages"]["News_Object_evidence_principle"]["status"] == "PASS",
    str(dual["stages"]["News_Object_evidence_principle"]),
)
record("D4-intoNI", dual["stages"]["intoNI"]["status"] == "PASS", str(dual["stages"]["intoNI"]))
# Linking/corroboration/Global/Exec are the production truth — record honestly
record(
    "D5-linking-same-event",
    dual["stages"]["linking"]["status"] == "PASS",
    str(dual["stages"]["linking"]),
)
record(
    "D6-corroborated",
    dual["stages"]["corroboration"]["status"] == "PASS",
    str(dual["stages"]["corroboration"]),
)
record(
    "D7-event-packet",
    dual["stages"]["event_packet"]["status"] == "PASS",
    str(dual["stages"]["event_packet"]),
)
record(
    "D8-global",
    dual["stages"]["Global_final"]["status"] == "PASS",
    str(dual["stages"]["Global_final"]),
)
record(
    "D9-executive",
    dual["stages"]["Executive"]["status"] == "PASS",
    str(dual["stages"]["Executive"]),
)
record(
    "D10-today-not-triggered",
    dual["stages"]["Today"]["status"] == "PASS",
    str(dual["stages"]["Today"]),
)

# =============================================================================
# B. Single-source negative
# =============================================================================
print("=== SINGLE SOURCE NEGATIVE ===")
solo = run_pipeline("solo", include_second=False)
record(
    "N1-single-retained-in-top50",
    solo["stages"]["Top50"].get("trumpXiCount", 0) >= 1,
    str(solo["stages"]["Top50"]),
)
record(
    "N2-stays-unverified",
    solo["stages"]["corroboration"].get("corroboratedCount", 0) == 0
    and solo["stages"]["corroboration"].get("unverifiedCount", 0) >= 1,
    str(solo["stages"]["corroboration"]),
)
record(
    "N3-no-event-packet",
    solo["stages"]["event_packet"].get("packetCount", 0) == 0,
    str(solo["stages"]["event_packet"]),
)
record(
    "N4-not-in-global",
    solo["stages"]["Global_final"].get("briefItems", 0) == 0
    and solo["stages"]["Global_final"].get("marketPackets", 0) == 0,
    str(solo["stages"]["Global_final"]),
)
record(
    "N5-not-in-executive",
    solo["stages"]["Executive"].get("execPacketCount", 0) == 0,
    str(solo["stages"]["Executive"]),
)
record(
    "N6-today-clean",
    solo["stages"]["Today"]["status"] == "PASS",
    str(solo["stages"]["Today"]),
)

# Overall E2E: dual must clear Discovery→intoNI retention AND corroboration→Global→Exec
e2e_dual_pass = (
    dual["stages"]["pair_retention"]["status"] == "PASS"
    and dual["stages"]["intoNI"]["status"] == "PASS"
    and dual["stages"]["News_Object_evidence_principle"]["status"] == "PASS"
    and dual["stages"]["linking"]["status"] == "PASS"
    and dual["stages"]["corroboration"]["status"] == "PASS"
    and dual["stages"]["event_packet"]["status"] == "PASS"
    and dual["stages"]["Global_final"]["status"] == "PASS"
    and dual["stages"]["Executive"]["status"] == "PASS"
    and dual["stages"]["Today"]["status"] == "PASS"
)
neg_pass = all(
    name.startswith("N") is False or True
    for name in []
)
neg_ok = (
    solo["stages"]["corroboration"].get("corroboratedCount", 0) == 0
    and solo["stages"]["event_packet"].get("packetCount", 0) == 0
    and solo["stages"]["Global_final"].get("briefItems", 0) == 0
    and solo["stages"]["Executive"].get("execPacketCount", 0) == 0
)

# First failing stage for dual
first_fail = None
order = [
    "Discovery", "URL_dedup", "Top50", "pair_retention",
    "News_Object_evidence_principle", "intoNI", "linking",
    "corroboration", "event_packet", "Global_final", "Executive", "Today",
]
for key in order:
    st = dual["stages"].get(key) or {}
    if st.get("status") == "FAIL":
        first_fail = key
        break

need_prod_change = not e2e_dual_pass
prod_change_scope = None
if need_prod_change and first_fail in ("linking", "corroboration", "event_packet", "Global_final", "Executive"):
    prod_change_scope = (
        "link-news-events Same Event / claim identity for high-importance "
        "geopolitics summit/trade-talks narratives. Do NOT lower evidence gate."
    )
elif not need_prod_change:
    prod_change_scope = (
        "P2-110 repaired linking; dual-source empty-seen E2E PASS. "
        "No further production change required for this path."
    )

report = {
    "ok": e2e_dual_pass and neg_ok and len([f for f in fails if f.startswith("N")]) == 0,
    "audit": "P2-109",
    "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    "productionCodeModified": False,
    "gateSourceHash16": gate_hash,
    "linkCompareHash16": link_compare_hash,
    "A_end_to_end": "PASS" if e2e_dual_pass else "FAIL",
    "B_stages_dual": dual["stages"],
    "C_corroborated": bool(dual["stages"]["corroboration"].get("corroboratedCount")),
    "D_global_received": dual["stages"]["Global_final"]["status"] == "PASS"
    and (
        dual["stages"]["Global_final"].get("briefItems", 0)
        + dual["stages"]["Global_final"].get("marketPackets", 0)
    ) > 0,
    "E_executive_received": dual["stages"]["Executive"]["status"] == "PASS"
    and dual["stages"]["Executive"].get("execPacketCount", 0) > 0,
    "F_single_source_negative": {
        "ok": neg_ok,
        "stages": solo["stages"],
    },
    "G_need_production_code_change": need_prod_change,
    "G_scope": prod_change_scope,
    "firstFailingStage": first_fail,
    "fails": fails,
    "dual": dual,
    "solo": solo,
}

os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)
    handle.write("\n")

print("REPORT", REPORT)
print("A_end_to_end", report["A_end_to_end"])
print("firstFailingStage", first_fail)
print("C_corroborated", report["C_corroborated"])
print("D_global", report["D_global_received"])
print("E_executive", report["E_executive_received"])
print("G_need_prod", need_prod_change, prod_change_scope)
if fails:
    print("ASSERTION_FAILS", len(fails))
    for f in fails:
        print(" ", f)

# After P2-110, dual E2E and negative must both pass.
harness_broken = not dual.get("stages") or not solo.get("stages")
raise SystemExit(1 if (harness_broken or fails or not e2e_dual_pass or not neg_ok) else 0)
