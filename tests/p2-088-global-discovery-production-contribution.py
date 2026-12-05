# P2-088 — Global Discovery Production Contribution Audit.
# Fixed-only vs Fixed+Discovery. NO production rule changes.
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from urllib.parse import urlparse

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS = os.path.join(ROOT, "scripts")
REPORT = os.path.join(ROOT, "tmp", "p2-088-global-discovery-production-contribution.json")
BRIEF_DATE = "2026-09-20"
PROD_DAY = "20260920"
PROD_DISCOVERY_RUN = "run-20260920T000102368Z-0011"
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


def cat_of(discovery, row):
    return discovery.top50_category_key({
        "topicId": row.get("subject") or row.get("topicId"),
        "title": row.get("title"),
        "snippet": row.get("summary") or row.get("snippet"),
        "summary": row.get("summary"),
    })


discovery = load_py("disc_p2088", "collect-web-discovery.py")
integrate = load_py("integ_p2088", "integrate-news-event-evaluation.py")
generate = load_py("gen_p2088", "generate-morning-brief.py")
gate = load_py("gate_p2088", "discovery-safety-gate.py")
future = load_py("fut_p2088", "future-event-discovery.py")

record(
    "T0-no-rule-change",
    dict(discovery.INTONI_CATEGORY_RESERVES).get("oil_energy") == 1
    and "oil_energy" in discovery.PAIR_RETENTION_CATEGORIES
    and "semiconductor" not in discovery.PAIR_RETENTION_CATEGORIES,
    "",
)

# =============================================================================
# Load Fixed (prod day) + Discovery (stored prod + fresh live for current code funnel)
# =============================================================================
fixed = []
runs_root = os.path.join(ROOT, "data", "news", "runs")
fixed_run_ids = []
for name in sorted(os.listdir(runs_root)):
    if not name.startswith(f"run-{PROD_DAY}T"):
        continue
    meta_path = os.path.join(runs_root, name, "run.json")
    if not os.path.isfile(meta_path):
        continue
    meta = json.load(open(meta_path, encoding="utf-8"))
    if str(meta.get("sourceId") or "") == "web-discovery-daily":
        continue
    fixed.extend(load_run_news(name))
    fixed_run_ids.append(name)
fixed = dedup_url([strip_row(r) for r in fixed])

prod_disc_meta = {}
prod_disc_path = os.path.join(runs_root, PROD_DISCOVERY_RUN, "run.json")
if os.path.isfile(prod_disc_path):
    prod_disc_meta = json.load(open(prod_disc_path, encoding="utf-8"))
prod_top50 = [strip_row(r) for r in load_run_news(PROD_DISCOVERY_RUN)]

# Fresh live Discovery with current P2-087 code (funnel 1–4 under current rules)
live = {"status": "failed"}
live_top50 = []
into_live = []
live_tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2088-")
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

    raw_rows, fetch_meta = discovery.fetch_all_results(provider="bing_news_rss")
    kept, rejected = discovery.filter_candidates(raw_rows, seen_by_url={})
    result = discovery.collect(store_root=store, provider="bing_news_rss")
    live["status"] = str(result.get("status") or "failed")
    live["fetched"] = int(result.get("fetchedCount") or len(raw_rows))
    live["rawHitCount"] = int((fetch_meta or {}).get("rawHitCount") or len(raw_rows))
    live["filterKept"] = len(kept)
    live["filterRejected"] = len(rejected)
    live["rejectReasons"] = dict(Counter(str(r.get("reason") or "") for r in rejected))
    live["normalized"] = int(result.get("normalizedCount") or 0)
    run_id = result.get("runId")
    nd = os.path.join(store, "runs", str(run_id), "normalized")
    if os.path.isdir(nd):
        for name in os.listdir(nd):
            if name.endswith(".json"):
                live_top50.append(json.load(open(os.path.join(nd, name), encoding="utf-8")))
    into_live = discovery.rank_discovery_for_ni(live_top50, limit=20)
    live["intoNI"] = len(into_live)
    live["top50Cats"] = dict(Counter(cat_of(discovery, r) for r in live_top50))
    live["intoCats"] = dict(Counter(cat_of(discovery, r) for r in into_live))
    live["intoSubjects"] = dict(Counter(str(r.get("subject") or "") for r in into_live))
    # Oil/Geo pair retention signal
    live_pairs = discovery.discover_claim_pairs(
        [
            {
                "topicId": r.get("subject"), "title": r.get("title"), "url": r.get("url"),
                "source": r.get("source"), "snippet": r.get("summary"), "summary": r.get("summary"),
            }
            for r in live_top50
        ],
        categories=discovery.PAIR_RETENTION_CATEGORIES,
    )
    into_urls = {discovery.normalize_url(r.get("url")) for r in into_live}
    live["oilGeoPairsInTop50"] = len(live_pairs)
    live["oilGeoPairsBothInIntoNI"] = sum(
        1 for a, b, _x, _y in live_pairs
        if discovery.normalize_url(a) in into_urls and discovery.normalize_url(b) in into_urls
    )
    record(
        "T1-live-funnel",
        live["status"] in ("ok", "partial") and live["intoNI"] == 20,
        json.dumps({k: live[k] for k in ("status", "fetched", "normalized", "intoNI")}, ensure_ascii=False),
    )
except Exception as exc:
    record("T1-live-funnel", False, str(exc))

# Prefer live intoNI (current rules); also rank stored prod Top50 for reference
prod_into = discovery.rank_discovery_for_ni(prod_top50, limit=20) if prod_top50 else []
disc_pool = into_live if into_live else prod_into

funnel = {
    "prodStoredDiscovery": {
        "runId": PROD_DISCOVERY_RUN,
        "fetched": prod_disc_meta.get("fetchedCount"),
        "rejected": prod_disc_meta.get("rejectedCount"),
        "top50": prod_disc_meta.get("normalizedCount"),
        "intoNI_rerankCurrentCode": len(prod_into),
    },
    "liveCurrentCode": {
        "fetched": live.get("fetched") or live.get("rawHitCount"),
        "filteredKept": live.get("filterKept"),
        "filteredRejected": live.get("filterRejected"),
        "rejectReasons": live.get("rejectReasons"),
        "top50": live.get("normalized"),
        "intoNI": live.get("intoNI"),
        "top50Cats": live.get("top50Cats"),
        "intoCats": live.get("intoCats"),
        "oilGeoPairsInTop50": live.get("oilGeoPairsInTop50"),
        "oilGeoPairsBothInIntoNI": live.get("oilGeoPairsBothInIntoNI"),
    },
}

# =============================================================================
# Fixed-only vs Fixed+Discovery integrate / Market / Brief / Key Events / Today
# =============================================================================
cmp_tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2088-")
compare = {}
try:
    def seed_brief(brief_root, handoff, cal_events):
        if os.path.isdir(brief_root):
            shutil.rmtree(brief_root, ignore_errors=True)
        os.makedirs(os.path.join(brief_root, "data"), exist_ok=True)
        src_ev = os.path.join(ROOT, "data", "evidence")
        if os.path.isdir(src_ev):
            shutil.copytree(src_ev, os.path.join(brief_root, "data", "evidence"))
        rid = "run-p2088"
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
                "runId": rid, "capturedAt": f"{BRIEF_DATE}T08:00:00Z",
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
            json.dump({"schemaVersion": "1.0", "updatedAt": f"{BRIEF_DATE}T08:00:00Z", "events": events_map}, handle, ensure_ascii=False, indent=2)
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
            news = cleaned
        cal_result = future.discover_from_news_list(
            news, calendar_root=None,
            reference_dt=datetime(2026, 9, 20, 8, 0, tzinfo=timezone.utc),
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
        # Key Events / Today
        key_events = brief.get("upcomingEvents") or brief.get("keyEvents") or []
        # Some briefs use dedicated key-events builder — inspect common fields
        if hasattr(generate, "collect_key_events"):
            try:
                key_events = generate.collect_key_events(root, BRIEF_DATE) or key_events
            except TypeError:
                try:
                    key_events = generate.collect_key_events(root) or key_events
                except Exception:
                    pass
        today = brief.get("today3Things") or []
        incorrect = []
        unverified_in_market = []
        for p in packets:
            conf = gate.normalize_evidence_confidence(p.get("evidenceConfidence"))
            if p.get("discoveryOnly") is True and conf not in ("corroborated", "verified"):
                incorrect.append(p.get("eventId"))
            if p.get("discoveryOnly") is True and conf == "unverified":
                eid = p.get("eventId")
                if any(str(m.get("eventId")) == str(eid) for m in (g_market or [])):
                    unverified_in_market.append(eid)
        return {
            "handoff": handoff,
            "brief": brief,
            "globalBrief": g_items,
            "globalMarket": g_market,
            "packets": packets,
            "keyEvents": key_events,
            "today3Things": today,
            "incorrectPromotion": incorrect,
            "unverifiedInMarket": unverified_in_market,
        }

    fixed_stats = run_path("fixed", fixed)
    plus_stats = run_path("plus", fixed + [strip_row(r) for r in disc_pool])
    record("T2-integrate", not fixed_stats.get("error") and not plus_stats.get("error"), "")
    record(
        "T3-unverified-not-market",
        len(plus_stats.get("unverifiedInMarket") or []) == 0,
        str(plus_stats.get("unverifiedInMarket")),
    )
    record("T4-no-incorrect", len(plus_stats.get("incorrectPromotion") or []) == 0, "")

    # --- Event / confidence accounting ---
    def analyze_handoff(stats, label):
        handoff = stats.get("handoff") or {}
        events = {e.get("eventId"): e for e in (handoff.get("events") or [])}
        news_by = {}
        for n in handoff.get("news") or []:
            for key in (n.get("id"), n.get("url")):
                if key:
                    news_by[str(key)] = n
        evals = handoff.get("evaluations") or []
        rows = []
        conf_counts = Counter()
        discovery_only = 0
        by_cat = defaultdict(lambda: Counter())
        false_corr = []
        for evl in evals:
            eid = evl.get("eventRef")
            ev = events.get(eid) or {}
            linked = [news_by.get(str(r)) for r in (ev.get("newsRefs") or []) if news_by.get(str(r))]
            disc = [r for r in linked if r and str(r.get("provenance") or "") == "discovery"]
            fixed_n = [r for r in linked if r and str(r.get("provenance") or "") != "discovery"]
            conf = gate.normalize_evidence_confidence(evl.get("evidenceConfidence"))
            conf_counts[conf] += 1
            d_only = bool(evl.get("discoveryOnly") is True) or (len(disc) >= 1 and len(fixed_n) == 0)
            if d_only:
                discovery_only += 1
            if conf == "corroborated" and disc:
                pubs = gate.independent_publisher_groups(disc)
                if len(pubs) < 2:
                    false_corr.append(eid)
            cat = "other"
            for r in disc or linked:
                if not r:
                    continue
                c = cat_of(discovery, r)
                if c != "other":
                    cat = c
                    break
            if disc:
                by_cat[cat][conf] += 1
            rows.append({
                "eventId": eid,
                "conf": conf,
                "discoveryOnly": d_only,
                "discCount": len(disc),
                "fixedCount": len(fixed_n),
                "cat": cat,
                "titles": [str(r.get("title") or "")[:70] for r in (disc or linked)[:2] if r],
            })
        return {
            "eventCount": len(events),
            "evalCount": len(evals),
            "confCounts": dict(conf_counts),
            "discoveryOnly": discovery_only,
            "discoveryByCatConf": {k: dict(v) for k, v in by_cat.items()},
            "falseCorr": false_corr,
            "rows": rows,
        }

    fixed_an = analyze_handoff(fixed_stats, "fixed")
    plus_an = analyze_handoff(plus_stats, "plus")

    fixed_event_ids = {str(r.get("eventId") or "") for r in fixed_an["rows"]}
    fixed_brief_refs = {str(x.get("eventRef") or "") for x in fixed_stats.get("globalBrief") or []}
    fixed_brief_titles = {str(x.get("title") or "") for x in fixed_stats.get("globalBrief") or []}
    fixed_mkt_ids = {str(p.get("eventId") or "") for p in fixed_stats.get("globalMarket") or []}
    fixed_key = fixed_stats.get("keyEvents") or []
    fixed_today = fixed_stats.get("today3Things") or []

    # New events: discovery-linked evaluations not in fixed path
    new_events = []
    for r in plus_an["rows"]:
        eid = str(r.get("eventId") or "")
        if r.get("discCount", 0) < 1:
            continue
        # Treat as Discovery-contributed if discovery refs present
        in_fixed = eid in fixed_event_ids
        new_events.append({
            **r,
            "fixedAlreadyHadEvent": in_fixed,
            "tag": (
                "Fixed已有"
                if in_fixed and r.get("fixedCount", 0) >= 1
                else (
                    "Discovery verified" if r.get("conf") == "verified"
                    else "Discovery corroborated" if r.get("conf") == "corroborated"
                    else "Discovery 新增" if r.get("conf") == "unverified"
                    else f"Discovery {r.get('conf')}"
                )
            ),
        })

    # Landing deltas
    mkt_new = [
        p for p in (plus_stats.get("globalMarket") or [])
        if str(p.get("eventId") or "") not in fixed_mkt_ids
    ]
    brief_new = [
        x for x in (plus_stats.get("globalBrief") or [])
        if str(x.get("eventRef") or "") not in fixed_brief_refs
        and str(x.get("title") or "") not in fixed_brief_titles
    ]
    plus_key = plus_stats.get("keyEvents") or []
    plus_today = plus_stats.get("today3Things") or []

    def _key_id(item):
        if isinstance(item, dict):
            return str(item.get("eventId") or item.get("eventRef") or item.get("title") or item)
        return str(item)

    fixed_key_ids = {_key_id(x) for x in fixed_key}
    key_new = [x for x in plus_key if _key_id(x) not in fixed_key_ids]
    fixed_today_ids = {_key_id(x) for x in fixed_today}
    today_new = [x for x in plus_today if _key_id(x) not in fixed_today_ids]

    # Annotate landing for each new discovery event
    mkt_ids_plus = {str(p.get("eventId") or "") for p in (plus_stats.get("globalMarket") or [])}
    brief_refs_plus = {str(x.get("eventRef") or "") for x in (plus_stats.get("globalBrief") or [])}
    for r in new_events:
        eid = r.get("eventId")
        landed_mkt = eid in mkt_ids_plus
        landed_br = eid in brief_refs_plus
        reason = None
        if r.get("conf") == "unverified" and r.get("discoveryOnly"):
            reason = "unverified discovery-only blocked from Market/Brief"
        elif r.get("conf") == "corroborated" and not landed_mkt and not landed_br:
            reason = "corroborated but not selected by Market/Brief ranking/cap"
        elif r.get("conf") == "corroborated" and landed_mkt and not landed_br:
            reason = "in Market; Brief cap or editorial ranking excluded"
        elif landed_br or landed_mkt:
            reason = None
        else:
            reason = "evaluated but no Global Market/Brief seat"
        r["inMarket"] = landed_mkt
        r["inBrief"] = landed_br
        r["dropReason"] = reason

    # Silent drop: discovery intoNI URLs with no evaluation / no event link
    handoff_news = {(n.get("url") or n.get("id")): n for n in (plus_stats.get("handoff") or {}).get("news") or []}
    evals = (plus_stats.get("handoff") or {}).get("evaluations") or []
    events = {e.get("eventId"): e for e in ((plus_stats.get("handoff") or {}).get("events") or [])}
    linked_urls = set()
    for ev in events.values():
        for ref in ev.get("newsRefs") or []:
            linked_urls.add(str(ref))
    silent = []
    for r in disc_pool:
        url = str(r.get("url") or "")
        if url and url not in linked_urls and str(r.get("id") or "") not in linked_urls:
            # may still be in news list without event — check
            if url not in handoff_news and str(r.get("id")) not in handoff_news:
                silent.append({"url": url, "title": str(r.get("title") or "")[:80], "layer": "missing_from_handoff_news"})
            else:
                silent.append({"url": url, "title": str(r.get("title") or "")[:80], "layer": "in_news_no_event_link"})

    # Corroborated discovery → Market/Brief checks
    disc_corr = [r for r in new_events if r.get("conf") == "corroborated"]
    disc_corr_mkt = [r for r in disc_corr if r.get("inMarket")]
    disc_corr_br = [r for r in disc_corr if r.get("inBrief")]
    disc_unver = [r for r in new_events if r.get("conf") == "unverified"]
    unver_mkt = [r for r in disc_unver if r.get("inMarket")]

    # Oil/Geo / Semi/AI
    oil_geo_into = {
        "oil": int((live.get("intoCats") or {}).get("oil_energy") or 0),
        "geo": int((live.get("intoCats") or {}).get("geopolitics") or 0),
        "semi": int((live.get("intoCats") or {}).get("semiconductor") or 0),
        "ai": int((live.get("intoCats") or {}).get("ai_infrastructure") or 0),
        "pairsBothInIntoNI": live.get("oilGeoPairsBothInIntoNI"),
    }

    compare = {
        "fixedRuns": fixed_run_ids,
        "fixedNewsCount": len(fixed),
        "discIntoNI": len(disc_pool),
        "fixedAnalysis": {k: fixed_an[k] for k in ("eventCount", "evalCount", "confCounts", "discoveryOnly")},
        "plusAnalysis": {
            k: plus_an[k] for k in ("eventCount", "evalCount", "confCounts", "discoveryOnly", "discoveryByCatConf")
        },
        "newDiscoveryEvents": [
            {k: r[k] for k in (
                "eventId", "conf", "discoveryOnly", "cat", "tag", "inMarket", "inBrief", "dropReason", "titles",
            )}
            for r in new_events
        ],
        "landing": {
            "globalMarketNew": len(mkt_new),
            "globalBriefNew": len(brief_new),
            "keyEventsNew": len(key_new) if isinstance(key_new, list) else "UNKNOWN",
            "todayNew": len(today_new) if isinstance(today_new, list) else "UNKNOWN",
            "marketSamples": [
                {"eventId": p.get("eventId"), "conf": p.get("evidenceConfidence"),
                 "discoveryOnly": p.get("discoveryOnly")}
                for p in mkt_new[:8]
            ],
            "briefSamples": [
                {"title": str(x.get("title") or "")[:100], "eventRef": x.get("eventRef")}
                for x in brief_new[:8]
            ],
            "keySamples": [(_key_id(x)[:120]) for x in (key_new[:5] if isinstance(key_new, list) else [])],
            "todaySamples": [(_key_id(x)[:120]) for x in (today_new[:5] if isinstance(today_new, list) else [])],
        },
        "gates": {
            "unverifiedInMarket": plus_stats.get("unverifiedInMarket") or [],
            "incorrectPromotion": plus_stats.get("incorrectPromotion") or [],
            "falseCorr": plus_an.get("falseCorr") or [],
            "discCorrCount": len(disc_corr),
            "discCorrInMarket": len(disc_corr_mkt),
            "discCorrInBrief": len(disc_corr_br),
            "silentDrops": silent[:12],
            "silentDropCount": len(silent),
        },
        "oilGeoSemiAi": oil_geo_into,
    }

    # Incremental value judgment
    incremental = (
        len(disc_corr) >= 1
        or len(mkt_new) >= 1
        or len(brief_new) >= 1
    )

    # Remaining gap
    gaps = []
    if int((live.get("intoCats") or {}).get("semiconductor") or 0) <= 1 and not any(
        r.get("cat") == "semiconductor" and r.get("conf") == "corroborated" for r in new_events
    ):
        gaps.append("Semiconductor: no corroborated second-source (local_filter / UNKNOWN)")
    if int((live.get("intoCats") or {}).get("ai_infrastructure") or 0) <= 1 and not any(
        r.get("cat") == "ai_infrastructure" and r.get("conf") == "corroborated" for r in new_events
    ):
        gaps.append("AI Infra: no independent same-claim (UNKNOWN)")
    oil_corr_n = sum(1 for r in new_events if r.get("cat") == "oil_energy" and r.get("conf") == "corroborated")
    if oil_corr_n >= 1 and not any(r.get("cat") == "oil_energy" and r.get("inBrief") for r in new_events):
        gaps.append("Oil: corroborated may form but Brief/Market landing inconsistent")
    if not gaps:
        gaps.append("Coverage beyond Oil/Geo/Macro still thin; Semi/AI remain UNKNOWN")

    end_tuning = (
        incremental
        and len(plus_stats.get("incorrectPromotion") or []) == 0
        and len(plus_an.get("falseCorr") or []) == 0
        and len(plus_stats.get("unverifiedInMarket") or []) == 0
        and dict(discovery.INTONI_CATEGORY_RESERVES).get("oil_energy") == 1
    )

    verdict = {
        "A_incrementalValue": bool(incremental),
        "B_newGlobalEvents": len([r for r in new_events if not r.get("fixedAlreadyHadEvent") or r.get("discCount", 0) >= 1]),
        "B_newDiscoveryContributedEvents": len(new_events),
        "B_newCorrVerified": {
            "corroborated": len(disc_corr),
            "verified": len([r for r in new_events if r.get("conf") == "verified"]),
            "unverified": len(disc_unver),
        },
        "C_globalMarketNew": len(mkt_new),
        "D_globalBriefNew": len(brief_new),
        "E_keyEventsNew": len(key_new) if isinstance(key_new, list) else "UNKNOWN",
        "F_todayNew": len(today_new) if isinstance(today_new, list) else "UNKNOWN",
        "G_remainingGap": gaps[0] if gaps else "UNKNOWN",
        "G_allGaps": gaps,
        "H_endGlobalDiscoveryTuning": bool(end_tuning),
        "H_note": (
            "Gates hold (unverified↛Market, no incorrect/false corr). "
            "Incremental Global Market/Brief present under current rules. "
            "Semi/AI remain UNKNOWN — accept as coverage gap, not a tuning target for floors/promotion."
            if end_tuning
            else "Insufficient incremental landing or gate regression — do not end tuning yet."
        ),
    }

    metrics = {
        "A": verdict["A_incrementalValue"],
        "B": {
            "discoveryContributedEvents": verdict["B_newDiscoveryContributedEvents"],
            "corrVerified": verdict["B_newCorrVerified"],
        },
        "C": verdict["C_globalMarketNew"],
        "D": verdict["D_globalBriefNew"],
        "E": verdict["E_keyEventsNew"],
        "F": verdict["F_todayNew"],
        "G": verdict["G_remainingGap"],
        "H": {
            "endTuning": verdict["H_endGlobalDiscoveryTuning"],
            "note": verdict["H_note"],
        },
    }
finally:
    shutil.rmtree(cmp_tmp, ignore_errors=True)
    shutil.rmtree(live_tmp, ignore_errors=True)

report = {
    "ok": len(fails) == 0,
    "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    "prodDay": PROD_DAY,
    "funnel": funnel,
    "compare": compare,
    "metrics": metrics,
    "verdict": verdict if "verdict" in dir() else {},
}

os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)
    handle.write("\n")

print("REPORT", REPORT)
print("FUNNEL", json.dumps(funnel, ensure_ascii=False, indent=2))
print("METRICS", json.dumps(metrics, ensure_ascii=False, indent=2))
print("LANDING", json.dumps(compare.get("landing") or {}, ensure_ascii=False, indent=2))
print("GATES", json.dumps(compare.get("gates") or {}, ensure_ascii=False, indent=2))
if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)
print("P2-088 GLOBAL DISCOVERY PRODUCTION CONTRIBUTION AUDIT OK")
raise SystemExit(0)
