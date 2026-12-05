# P2-087 — Global Claim-aware Pair Retention.
# Retains confirmed same-claim Oil/Geo pairs in Top50/intoNI. NOT soft-floor=2.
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
from urllib.parse import urlparse

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS = os.path.join(ROOT, "scripts")
REPORT = os.path.join(ROOT, "tmp", "p2-087-global-claim-aware-pair-retention.json")
BRIEF_DATE = "2026-09-19"
FIRST_ENABLE_RUN = "run-20260919T145344425Z-0011"
KEEP = (
    "id", "source", "sourceId", "title", "publishedTime", "published", "url",
    "summary", "subject", "eventRef", "provenance", "factConfidence",
)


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


def host(url):
    h = (urlparse(url or "").hostname or "").lower()
    return h[4:] if h.startswith("www.") else h


def cat_of(discovery, row):
    return discovery.top50_category_key({
        "topicId": row.get("subject") or row.get("topicId"),
        "title": row.get("title"),
        "snippet": row.get("summary") or row.get("snippet"),
        "summary": row.get("summary"),
    })


def load_run_news(run_id):
    norm = os.path.join(ROOT, "data", "news", "runs", run_id, "normalized")
    rows = []
    if not os.path.isdir(norm):
        return rows
    for name in sorted(os.listdir(norm)):
        if name.endswith(".json"):
            rows.append(json.load(open(os.path.join(norm, name), encoding="utf-8")))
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


discovery = load_py("disc_p2087", "collect-web-discovery.py")
integrate = load_py("integ_p2087", "integrate-news-event-evaluation.py")
generate = load_py("gen_p2087", "generate-morning-brief.py")
gate = load_py("gate_p2087", "discovery-safety-gate.py")
future = load_py("fut_p2087", "future-event-discovery.py")

# --- Contract: floors stay 1; Semi/AI not in pair retention ---
record(
    "T0-floor-still-1",
    dict(discovery.INTONI_CATEGORY_RESERVES).get("oil_energy") == 1
    and dict(discovery.INTONI_CATEGORY_RESERVES).get("geopolitics") == 1,
    str(discovery.INTONI_CATEGORY_RESERVES),
)
record(
    "T0b-pair-cats",
    discovery.PAIR_RETENTION_CATEGORIES == frozenset({"oil_energy", "geopolitics"}),
    str(discovery.PAIR_RETENTION_CATEGORIES),
)
record(
    "T0c-semi-ai-excluded",
    "semiconductor" not in discovery.PAIR_RETENTION_CATEGORIES
    and "ai_infrastructure" not in discovery.PAIR_RETENTION_CATEGORIES,
    "",
)

# =============================================================================
# A. Controlled fixture — Oil + Geo pairs retained; unrelated not forced
# =============================================================================
now_iso = "2026-09-19T12:00:00Z"


def mk(topic, title, url, source, score=100, snippet=""):
    return {
        "topicId": topic,
        "title": title,
        "url": url,
        "source": source,
        "publishedTime": now_iso,
        "snippet": snippet or title,
        "timeWindow": "today",
        "_score": score,
    }


# Flood Taiwan+Macro so without pair retention second would be dropped from intoNI.
pool = []
for i in range(8):
    pool.append(mk("central_banks", f"Fed rate decision fixture {i}", f"https://fx.example/fed-{i}", "Wire", 200 - i))
for i in range(10):
    pool.append(mk("taiwan_stock_market", f"TAIEX Taiwan stocks {i}", f"https://fx.example/tw-{i}", "TW", 180 - i, "TAIEX Taiwan"))
for i in range(6):
    pool.append(mk("taiwan_flows_confirm", f"外資賣超 台股 {i}", f"https://fx.example/twf-{i}", "UDN", 175 - i, "外資"))

# Oil pair — same EIA draw claim, independent pubs, primary high score, second low
oil_primary = mk(
    "oil_energy",
    "EIA reports US crude oil inventories draw of 2.1 million barrels",
    "https://www.reuters.com/oil/eia-draw",
    "Reuters",
    score=95,
    snippet="EIA crude inventories drew 2.1 million barrels",
)
oil_second = mk(
    "oil_energy_confirm",
    "US crude inventories fall 2.1 million barrels, EIA data show",
    "https://www.bloomberg.com/news/eia-draw",
    "Bloomberg",
    score=40,  # would lose score race without pair retention
    snippet="EIA data: crude oil inventories draw 2.1 million barrels",
)
# Geo pair
geo_primary = mk(
    "geopolitics",
    "Trump signs Russia sanctions bill with secondary tariff powers",
    "https://www.reuters.com/geo/sanctions",
    "Reuters",
    score=94,
    snippet="Russia sanctions bill expands tariff authority",
)
geo_second = mk(
    "geopolitics_confirm",
    "US enacts Russia sanctions package including tariff threat",
    "https://apnews.com/article/sanctions-bill",
    "AP",
    score=38,
    snippet="Russia sanctions and tariff powers signed into law",
)
# Unrelated oil (different claim) — must NOT be pulled just because oil
oil_noise = mk(
    "oil_energy",
    "US crude inventories build 4 million barrels surprises market",
    "https://www.wsj.com/oil/build",
    "WSJ",
    score=39,
    snippet="Crude oil inventories rose 4 million barrels",
)
# Semi pair-like (same claim) — must NOT get pair retention (excluded category)
semi_a = mk(
    "semiconductor_confirm",
    "TSMC expands CoWoS foundry capacity for advanced chips",
    "https://www.reuters.com/semi/cowos",
    "Reuters",
    score=93,
    snippet="TSMC CoWoS capacity expansion",
)
semi_b = mk(
    "semiconductor_ai",
    "Taiwan Semiconductor boosts CoWoS chip packaging capacity",
    "https://www.nikkei.com/semi/cowos",
    "Nikkei",
    score=37,
    snippet="TSMC CoWoS capacity for semiconductor packaging",
)

pool.extend([oil_primary, oil_second, oil_noise, geo_primary, geo_second, semi_a, semi_b])
scored = [(int(r["_score"]), {k: v for k, v in r.items() if k != "_score"}) for r in pool]
scored.sort(key=lambda p: (-p[0], p[1].get("url") or ""))

# Attach _score on rows for discover_claim_pairs preference
for s, r in scored:
    r["_score"] = s

top50 = discovery.diversify_top50(scored, limit=50, max_per_topic=10)
top50_urls = {str(r.get("url") or "") for r in top50}
record(
    "A1-oil-pair-top50",
    oil_primary["url"] in top50_urls and oil_second["url"] in top50_urls,
    f"urls oil in={[u for u in top50_urls if 'eia-draw' in u or 'oil' in u]}",
)
record(
    "A2-geo-pair-top50",
    geo_primary["url"] in top50_urls and geo_second["url"] in top50_urls,
    "",
)
record(
    "A3-oil-noise-not-forced-with-pair",
    # noise may or may not be in Top50 via score; must not be required. Check pair discovery didn't treat noise as partner of primary.
    all(
        oil_noise["url"] not in (a, b)
        for a, b, _x, _y in discovery.discover_claim_pairs(
            [oil_primary, oil_second, oil_noise], categories={"oil_energy"}
        )
    ),
    "",
)

# intoNI from Top50-as-news
def as_news(row):
    return {
        "source": row.get("source") or "Fixture",
        "sourceId": "web-discovery-daily",
        "title": row.get("title"),
        "publishedTime": row.get("publishedTime") or now_iso,
        "url": row.get("url"),
        "summary": row.get("snippet") or row.get("title"),
        "subject": row.get("topicId"),
        "id": row.get("url"),
        "provenance": "discovery",
        "factConfidence": "unverified",
    }


top50_news = [as_news(r) for r in top50]
into = discovery.rank_discovery_for_ni(top50_news, limit=20)
into_urls = {str(r.get("url") or "") for r in into}
record("A4-intoni-20", len(into) == 20, str(len(into)))
record(
    "A5-oil-pair-intoni",
    oil_primary["url"] in into_urls and oil_second["url"] in into_urls,
    f"oil_into={[u for u in into_urls if 'oil' in u or 'eia' in u]}",
)
record(
    "A6-geo-pair-intoni",
    geo_primary["url"] in into_urls and geo_second["url"] in into_urls,
    f"geo_into={[u for u in into_urls if 'sanction' in u or 'geo' in u]}",
)
# Semi must not participate in Oil/Geo pair retention.
semi_pairs = discovery.discover_claim_pairs([semi_a, semi_b], categories=discovery.PAIR_RETENTION_CATEGORIES)
record(
    "A7-semi-not-in-pair-retention",
    len(semi_pairs) == 0
    and "semiconductor" not in discovery.PAIR_RETENTION_CATEGORIES,
    f"semi_a={semi_a['url'] in into_urls} semi_b={semi_b['url'] in into_urls}",
)
record("A8-semi-no-pair-discovery", len(semi_pairs) == 0, str(semi_pairs))

# Gate corr when both oil in group
oil_evt = {"eventId": "evt:macro-oil/eia/other/inventory-draw", "eventType": "macro-oil", "subject": "EIA", "what": "inventory"}
oil_meta = gate.assess_evidence_promotion(oil_evt, [as_news(oil_primary), as_news(oil_second)])
record(
    "A9-oil-corr-if-paired",
    gate.normalize_evidence_confidence(oil_meta.get("evidenceConfidence")) == "corroborated",
    str(oil_meta.get("evidenceConfidence")),
)

# =============================================================================
# B. Live collect + optional claim inject (production diversify with retention)
# =============================================================================
live = {}
top50_live = []
into_live = []
live_tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2087-")
try:
    store = os.path.join(live_tmp, "store")
    os.makedirs(store, exist_ok=True)
    for name in (
        "schemaVersion.json", "news-object-v1.contract.json", "sources.json",
        "seen.example.json", "pipeline-seen.example.json",
    ):
        src = os.path.join(ROOT, "data", "news", name)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(store, name))
    os.makedirs(os.path.join(store, "history", "by-url"), exist_ok=True)
    os.makedirs(os.path.join(store, "runs"), exist_ok=True)

    result = discovery.collect(store_root=store, provider="bing_news_rss")
    live["status"] = str(result.get("status") or "failed")
    live["normalized"] = int(result.get("normalizedCount") or 0)
    run_id = result.get("runId")
    nd = os.path.join(store, "runs", str(run_id), "normalized")
    if os.path.isdir(nd):
        for name in os.listdir(nd):
            if name.endswith(".json"):
                top50_live.append(json.load(open(os.path.join(nd, name), encoding="utf-8")))
    into_live = discovery.rank_discovery_for_ni(top50_live, limit=20)
    live["intoNI"] = len(into_live)
    live["intoCats"] = dict(Counter(cat_of(discovery, r) for r in into_live))
    live["top50Cats"] = dict(Counter(cat_of(discovery, r) for r in top50_live))

    # Detect pairs already inside live Top50
    live_pairs = discovery.discover_claim_pairs(
        [{"topicId": r.get("subject"), "title": r.get("title"), "url": r.get("url"),
          "source": r.get("source"), "snippet": r.get("summary"), "summary": r.get("summary")}
         for r in top50_live],
        categories=discovery.PAIR_RETENTION_CATEGORIES,
    )
    live["pairsInTop50"] = len(live_pairs)
    live["pairedBothInIntoNI"] = 0
    into_url_set = {discovery.normalize_url(r.get("url")) for r in into_live}
    for a, b, _ra, _rb in live_pairs:
        if discovery.normalize_url(a) in into_url_set and discovery.normalize_url(b) in into_url_set:
            live["pairedBothInIntoNI"] += 1

    record("B1-live", live["status"] in ("ok", "partial") and live["intoNI"] == 20, str(live.get("intoNI")))
    record("B2-floor-unchanged", dict(discovery.INTONI_CATEGORY_RESERVES).get("oil_energy") == 1, "")
except Exception as exc:
    record("B1-live", False, str(exc))

# =============================================================================
# C. Integrate Market/Brief for fixture-paired intoNI
# =============================================================================
fixed = []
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
    fixed.extend(load_run_news(name))
fixed = dedup_url([strip_row(r) for r in fixed])

# Use fixture into (with oil+geo pairs) for corr/Market/Brief delta
fixture_into = into
news_mix = fixed + [strip_row(r) for r in fixture_into]
news_fixed_only = fixed

cmp_tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2087-cmp-")
compare = {}
try:
    def seed_brief(brief_root, handoff, cal_events):
        if os.path.isdir(brief_root):
            shutil.rmtree(brief_root, ignore_errors=True)
        os.makedirs(os.path.join(brief_root, "data"), exist_ok=True)
        src_ev = os.path.join(ROOT, "data", "evidence")
        if os.path.isdir(src_ev):
            shutil.copytree(src_ev, os.path.join(brief_root, "data", "evidence"))
        rid = "run-p2087"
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
                "runId": rid, "capturedAt": f"{BRIEF_DATE}T14:54:00Z",
                "expectedAsOf": BRIEF_DATE, "writesBrief": False, "statuses": statuses,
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
            safe = re.sub(r"[^a-zA-Z0-9_-]+", "_", eid)[:100]
            with open(os.path.join(cal, "by-id", safe + ".json"), "w", encoding="utf-8", newline="\n") as handle:
                json.dump(row, handle, ensure_ascii=False, indent=2)
        with open(os.path.join(cal, "index.json"), "w", encoding="utf-8", newline="\n") as handle:
            json.dump({"schemaVersion": "1.0", "updatedAt": f"{BRIEF_DATE}T14:54:00Z", "events": events_map}, handle, ensure_ascii=False, indent=2)
        with open(os.path.join(brief_root, "data", "morning-brief.json"), "w", encoding="utf-8", newline="\n") as handle:
            json.dump({
                "date": BRIEF_DATE, "executiveSummary": "seed", "macroDecisionLens": [],
                "marketTemperature": {}, "globalMarketAndNews": {"summary": "", "items": []},
                "taiwanMarketAndNews": {"summary": "", "items": []}, "aiIndustryHighlights": [],
                "upcomingEvents": [], "today3Things": [], "opportunityRadar": [],
                "opportunityRadarException": False,
            }, handle)

    def run_path(label, news_list):
        news = dedup_url([strip_row(n) for n in news_list])
        news = [n for n in news if not discovery.is_recommendation_spam(n.get("title"), n.get("summary"))]
        try:
            handoff = integrate.integrate({"news": news})
        except SystemExit:
            cleaned = []
            for n in news:
                hay = f"{n.get('title') or ''} {n.get('summary') or ''}".lower()
                if re.search(r"\b(sell|buy)\b", hay) and str(n.get("provenance") or "") == "discovery":
                    if not any(k in hay for k in ("外資", "賣超", "買超", "台股")):
                        continue
                cleaned.append(n)
            try:
                handoff = integrate.integrate({"news": cleaned})
            except SystemExit:
                return {"error": "leak"}
        cal_result = future.discover_from_news_list(
            news, calendar_root=None,
            reference_dt=datetime(2026, 9, 19, 14, 54, tzinfo=timezone.utc),
            persist=False,
        )
        cal_events = cal_result.get("candidates") if isinstance(cal_result, dict) else cal_result
        if isinstance(cal_result, dict) and not cal_events:
            cal_events = list((cal_result.get("events") or {}).values()) if isinstance(cal_result.get("events"), dict) else []
        root = os.path.join(cmp_tmp, label)
        seed_brief(root, handoff, cal_events or [])
        brief = generate.build_brief(root, generate.load_evidence(root), {})
        g_items = (brief.get("globalMarketAndNews") or {}).get("items") or []
        g_market = generate.collect_market_section_events(root, BRIEF_DATE, region="global")
        packets = generate._collect_event_packets(root, BRIEF_DATE)
        incorrect = [
            p.get("eventId") for p in packets
            if p.get("discoveryOnly") is True
            and gate.normalize_evidence_confidence(p.get("evidenceConfidence")) not in ("corroborated", "verified")
        ]
        # Focus corr events
        events = {e.get("eventId"): e for e in (handoff.get("events") or [])}
        news_by = {}
        for n in handoff.get("news") or []:
            for key in (n.get("id"), n.get("url")):
                if key:
                    news_by[str(key)] = n
        focus_corr = {"oil_energy": [], "geopolitics": [], "semiconductor": [], "ai_infrastructure": []}
        mkt_ids = {str(p.get("eventId") or "") for p in (g_market or [])}
        brief_refs = {str(x.get("eventRef") or "") for x in (g_items or [])}
        false_corr = []
        for evl in handoff.get("evaluations") or []:
            conf = gate.normalize_evidence_confidence(evl.get("evidenceConfidence"))
            if conf not in ("corroborated", "verified"):
                continue
            eid = evl.get("eventRef")
            ev = events.get(eid) or {}
            linked = [news_by.get(str(r)) for r in (ev.get("newsRefs") or []) if news_by.get(str(r))]
            disc = [r for r in linked if r and str(r.get("provenance") or "") == "discovery"]
            if not disc:
                continue
            pubs = gate.independent_publisher_groups(disc)
            if conf == "corroborated" and len(pubs) < 2:
                false_corr.append(eid)
            for r in disc:
                c = cat_of(discovery, r)
                if c in focus_corr:
                    focus_corr[c].append({
                        "eventId": eid,
                        "conf": conf,
                        "inMarket": eid in mkt_ids,
                        "inBrief": eid in brief_refs,
                        "titles": [str(x.get("title") or "")[:60] for x in disc[:3]],
                    })
                    break
        return {
            "handoff": handoff,
            "globalBrief": g_items,
            "globalMarket": g_market,
            "incorrectPromotion": incorrect,
            "focusCorr": focus_corr,
            "falseCorr": false_corr,
        }

    fixed_stats = run_path("fixed", news_fixed_only)
    plus_stats = run_path("plus", news_mix)
    live_plus = run_path("live", fixed + [strip_row(r) for r in into_live]) if into_live else {"error": "no_live"}

    record("C1-integrate", not fixed_stats.get("error") and not plus_stats.get("error"), "")
    record("C2-no-incorrect", len(plus_stats.get("incorrectPromotion") or []) == 0, "")
    record("C3-no-false-corr", len(plus_stats.get("falseCorr") or []) == 0, str(plus_stats.get("falseCorr")))

    fixed_refs = {str(x.get("eventRef") or "") for x in fixed_stats.get("globalBrief") or []}
    fixed_titles = {str(x.get("title") or "") for x in fixed_stats.get("globalBrief") or []}
    fixed_mkt = {str(p.get("eventId") or "") for p in (fixed_stats.get("globalMarket") or [])}
    brief_new = [
        x for x in (plus_stats.get("globalBrief") or [])
        if str(x.get("title") or "") not in fixed_titles and str(x.get("eventRef") or "") not in fixed_refs
    ]
    mkt_new = [
        p for p in (plus_stats.get("globalMarket") or [])
        if str(p.get("eventId") or "") not in fixed_mkt
    ]

    oil_corr = plus_stats.get("focusCorr", {}).get("oil_energy") or []
    geo_corr = plus_stats.get("focusCorr", {}).get("geopolitics") or []
    semi_corr = plus_stats.get("focusCorr", {}).get("semiconductor") or []
    ai_corr = plus_stats.get("focusCorr", {}).get("ai_infrastructure") or []

    compare = {
        "oilCorr": len(oil_corr),
        "geoCorr": len(geo_corr),
        "semiCorr": len(semi_corr),
        "aiCorr": len(ai_corr),
        "oilMarket": sum(1 for e in oil_corr if e.get("inMarket")),
        "geoMarket": sum(1 for e in geo_corr if e.get("inMarket")),
        "oilBrief": sum(1 for e in oil_corr if e.get("inBrief") and e.get("eventId") not in fixed_refs),
        "geoBrief": sum(1 for e in geo_corr if e.get("inBrief") and e.get("eventId") not in fixed_refs),
        "globalBriefNew": len(brief_new),
        "globalMarketNew": len(mkt_new),
        "incorrectPromotion": plus_stats.get("incorrectPromotion") or [],
        "falseCorr": plus_stats.get("falseCorr") or [],
        "oilSamples": oil_corr[:2],
        "geoSamples": geo_corr[:2],
        "liveIntoCats": live.get("intoCats"),
        "livePairsInTop50": live.get("pairsInTop50"),
        "livePairedBothInIntoNI": live.get("pairedBothInIntoNI"),
    }
finally:
    shutil.rmtree(cmp_tmp, ignore_errors=True)
    shutil.rmtree(live_tmp, ignore_errors=True)

oil_ok = oil_primary["url"] in into_urls and oil_second["url"] in into_urls and int(compare.get("oilCorr") or 0) >= 1
geo_ok = geo_primary["url"] in into_urls and geo_second["url"] in into_urls and int(compare.get("geoCorr") or 0) >= 1

# Soft-floor-2 experiment still not required if pair retention works for Oil/Geo
recommend_floor2 = False  # pair retention addresses P2-086 intoNI/Top50 pair split without floor=2

verdict = {
    "A_oilPairSuccess": oil_ok,
    "B_geoPairSuccess": geo_ok,
    "C_corroboratedDelta": {
        "oil": compare.get("oilCorr"),
        "geo": compare.get("geoCorr"),
        "totalFocus": int(compare.get("oilCorr") or 0) + int(compare.get("geoCorr") or 0),
    },
    "D_marketBrief": {
        "oilMarket": compare.get("oilMarket"),
        "geoMarket": compare.get("geoMarket"),
        "oilBrief": compare.get("oilBrief"),
        "geoBrief": compare.get("geoBrief"),
        "globalMarketNew": compare.get("globalMarketNew"),
        "globalBriefNew": compare.get("globalBriefNew"),
    },
    "E_noise": {
        "incorrectPromotion": compare.get("incorrectPromotion") or [],
        "falseCorr": compare.get("falseCorr") or [],
    },
    "F_semiAiUnchanged": {
        "pairRetentionExcludesSemiAi": True,
        "semiCorr": compare.get("semiCorr"),
        "aiCorr": compare.get("aiCorr"),
        "floorsStill1": dict(discovery.INTONI_CATEGORY_RESERVES).get("oil_energy") == 1,
    },
    "G_regression": {
        "intoNI20": live.get("intoNI") == 20 and len(into) == 20,
        "noIncorrect": len(compare.get("incorrectPromotion") or []) == 0,
        "noFalseCorr": len(compare.get("falseCorr") or []) == 0,
        "fixtureOilGeoRetained": oil_primary["url"] in into_urls and geo_primary["url"] in into_urls,
    },
    "H_softFloor2Experiment": {
        "recommend": recommend_floor2,
        "note": (
            "Pair retention covers confirmed Oil/Geo same-claim pairs without raising floor to 2. "
            "Soft-floor-2 experiment not needed unless unpaired high-quality seconds still starve."
        ),
    },
}

metrics = {
    "A": verdict["A_oilPairSuccess"],
    "B": verdict["B_geoPairSuccess"],
    "C": verdict["C_corroboratedDelta"],
    "D": verdict["D_marketBrief"],
    "E": verdict["E_noise"],
    "F": verdict["F_semiAiUnchanged"],
    "G": verdict["G_regression"],
    "H": verdict["H_softFloor2Experiment"],
}

report = {
    "ok": len(fails) == 0,
    "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    "fixture": {
        "oilBothTop50": oil_primary["url"] in top50_urls and oil_second["url"] in top50_urls,
        "geoBothTop50": geo_primary["url"] in top50_urls and geo_second["url"] in top50_urls,
        "oilBothIntoNI": oil_primary["url"] in into_urls and oil_second["url"] in into_urls,
        "geoBothIntoNI": geo_primary["url"] in into_urls and geo_second["url"] in into_urls,
        "intoCats": dict(Counter(cat_of(discovery, r) for r in into)),
    },
    "live": live,
    "compare": compare,
    "metrics": metrics,
    "verdict": verdict,
}

os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)
    handle.write("\n")

print("REPORT", REPORT)
print("METRICS", json.dumps(metrics, ensure_ascii=False, indent=2))
print("FIXTURE", json.dumps(report["fixture"], ensure_ascii=False))
if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)
print("P2-087 CLAIM-AWARE PAIR RETENTION OK")
raise SystemExit(0)
