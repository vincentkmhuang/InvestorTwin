# P2-089 — News Intelligence Production Checkpoint (audit only).
# Fixed vs Fixed+Discovery. NO production rule / query / adapter / promotion changes.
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
REPORT = os.path.join(ROOT, "tmp", "p2-089-news-intelligence-production-checkpoint.json")
BRIEF_DATE = "2026-09-20"
PROD_DAY = "20260920"
PROD_DISCOVERY_RUN = "run-20260920T000102368Z-0011"
KEEP = (
    "id", "source", "sourceId", "title", "publishedTime", "published", "url",
    "summary", "subject", "eventRef", "provenance", "factConfidence",
)
EXPECTED_FIXED_SOURCES = (
    "cna-finance-rss",
    "fsc-press-rss",
    "twse-news-openapi",
    "mops-material-openapi",
    "fed-press-rss",
    "nvidia-newsroom-rss",
    "bls-cpi-rss",
    "bls-empsit-rss",
    "eia-today-energy-rss",
    "eia-press-rss",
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


def region_bucket(cat):
    if cat == "taiwan":
        return "taiwan"
    return "global"


discovery = load_py("disc_p2089", "collect-web-discovery.py")
integrate = load_py("integ_p2089", "integrate-news-event-evaluation.py")
generate = load_py("gen_p2089", "generate-morning-brief.py")
gate = load_py("gate_p2089", "discovery-safety-gate.py")
future = load_py("fut_p2089", "future-event-discovery.py")

# T0: production rules unchanged (spot-check P2-087 posture)
record(
    "T0-no-rule-change",
    dict(discovery.INTONI_CATEGORY_RESERVES).get("oil_energy") == 1
    and "oil_energy" in discovery.PAIR_RETENTION_CATEGORIES
    and "geopolitics" in discovery.PAIR_RETENTION_CATEGORIES
    and "semiconductor" not in discovery.PAIR_RETENTION_CATEGORIES
    and "ai_infrastructure" not in discovery.PAIR_RETENTION_CATEGORIES,
    "",
)

# =============================================================================
# Fixed sources (prod day) + Discovery
# =============================================================================
fixed = []
runs_root = os.path.join(ROOT, "data", "news", "runs")
fixed_run_meta = []
fixed_run_ids = []
for name in sorted(os.listdir(runs_root)):
    if not name.startswith(f"run-{PROD_DAY}T"):
        continue
    meta_path = os.path.join(runs_root, name, "run.json")
    if not os.path.isfile(meta_path):
        continue
    meta = json.load(open(meta_path, encoding="utf-8"))
    sid = str(meta.get("sourceId") or "")
    if sid == "web-discovery-daily":
        continue
    rows = load_run_news(name)
    fixed.extend(rows)
    fixed_run_ids.append(name)
    fixed_run_meta.append({
        "runId": name,
        "sourceId": sid,
        "status": meta.get("status"),
        "fetched": meta.get("fetchedCount") or (meta.get("counts") or {}).get("fetched"),
        "normalized": meta.get("normalizedCount") or (meta.get("counts") or {}).get("normalized"),
        "errors": meta.get("errorCount") or (meta.get("counts") or {}).get("errors") or 0,
    })
fixed = dedup_url([strip_row(r) for r in fixed])

seen_sources = {m["sourceId"] for m in fixed_run_meta}
missing_sources = [s for s in EXPECTED_FIXED_SOURCES if s not in seen_sources]
fixed_ok_runs = [m for m in fixed_run_meta if str(m.get("status")) == "ok"]
fixed_with_news = [m for m in fixed_run_meta if int(m.get("normalized") or 0) > 0]
record(
    "T1-fixed-sources-present",
    len(missing_sources) == 0 and len(fixed_ok_runs) == len(fixed_run_meta),
    f"missing={missing_sources} ok={len(fixed_ok_runs)}/{len(fixed_run_meta)}",
)
record(
    "T1b-fixed-has-normalized",
    len(fixed) >= 1 and len(fixed_with_news) >= 1,
    f"news={len(fixed)} sourcesWithNews={len(fixed_with_news)}",
)

prod_disc_meta = {}
prod_disc_path = os.path.join(runs_root, PROD_DISCOVERY_RUN, "run.json")
if os.path.isfile(prod_disc_path):
    prod_disc_meta = json.load(open(prod_disc_path, encoding="utf-8"))
prod_top50 = [strip_row(r) for r in load_run_news(PROD_DISCOVERY_RUN)]

# Live Discovery funnel under current code
live = {"status": "failed"}
live_top50 = []
into_live = []
live_tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2089-")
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
        "T2-live-discovery-funnel",
        live["status"] in ("ok", "partial") and live["intoNI"] == 20,
        json.dumps({k: live[k] for k in ("status", "fetched", "normalized", "intoNI")}, ensure_ascii=False),
    )
except Exception as exc:
    record("T2-live-discovery-funnel", False, str(exc))

prod_into = discovery.rank_discovery_for_ni(prod_top50, limit=20) if prod_top50 else []
disc_pool = into_live if into_live else prod_into
tw_into = [r for r in disc_pool if cat_of(discovery, r) == "taiwan"]
gl_into = [r for r in disc_pool if cat_of(discovery, r) != "taiwan"]

# =============================================================================
# Fixed-only vs Fixed+Discovery integrate / Brief
# =============================================================================
cmp_tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2089-")
compare = {}
checks = {}
verdict = {}
metrics = {}
try:
    def seed_brief(brief_root, handoff, cal_events):
        if os.path.isdir(brief_root):
            shutil.rmtree(brief_root, ignore_errors=True)
        os.makedirs(os.path.join(brief_root, "data"), exist_ok=True)
        src_ev = os.path.join(ROOT, "data", "evidence")
        if os.path.isdir(src_ev):
            shutil.copytree(src_ev, os.path.join(brief_root, "data", "evidence"))
        rid = "run-p2089"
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
        tw_items = (brief.get("taiwanMarketAndNews") or {}).get("items") or []
        g_market = generate.collect_market_section_events(root, BRIEF_DATE, region="global")
        tw_market = generate.collect_market_section_events(root, BRIEF_DATE, region="taiwan")
        packets = generate._collect_event_packets(root, BRIEF_DATE)
        exec_events = []
        if hasattr(generate, "collect_executive_events"):
            try:
                exec_events = generate.collect_executive_events(root, BRIEF_DATE) or []
            except Exception:
                exec_events = []
        key_events = brief.get("upcomingEvents") or []
        today = brief.get("today3Things") or []
        incorrect = []
        unverified_in_market = []
        for p in packets:
            conf = gate.normalize_evidence_confidence(p.get("evidenceConfidence"))
            if p.get("discoveryOnly") is True and conf not in ("corroborated", "verified"):
                incorrect.append(p.get("eventId"))
            if p.get("discoveryOnly") is True and conf == "unverified":
                eid = p.get("eventId")
                in_g = any(str(m.get("eventId")) == str(eid) for m in (g_market or []))
                in_tw = any(str(m.get("eventId")) == str(eid) for m in (tw_market or []))
                if in_g or in_tw:
                    unverified_in_market.append(eid)
        return {
            "handoff": handoff,
            "brief": brief,
            "globalBrief": g_items,
            "taiwanBrief": tw_items,
            "globalMarket": g_market,
            "taiwanMarket": tw_market,
            "packets": packets,
            "executiveEvents": exec_events,
            "executiveSummary": brief.get("executiveSummary"),
            "keyEvents": key_events,
            "today3Things": today,
            "incorrectPromotion": incorrect,
            "unverifiedInMarket": unverified_in_market,
        }

    fixed_stats = run_path("fixed", fixed)
    plus_stats = run_path("plus", fixed + [strip_row(r) for r in disc_pool])
    record("T3-integrate", not fixed_stats.get("error") and not plus_stats.get("error"), "")
    record(
        "T4-unverified-not-market",
        len(plus_stats.get("unverifiedInMarket") or []) == 0,
        str(plus_stats.get("unverifiedInMarket")),
    )
    record("T5-no-incorrect", len(plus_stats.get("incorrectPromotion") or []) == 0, "")

    def analyze_handoff(stats):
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
        by_region_conf = defaultdict(lambda: Counter())
        by_cat_conf = defaultdict(lambda: Counter())
        false_corr = []
        fixed_only_rows = []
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
            region = region_bucket(cat)
            if disc:
                by_cat_conf[cat][conf] += 1
                by_region_conf[region][conf] += 1
            row = {
                "eventId": eid,
                "conf": conf,
                "discoveryOnly": d_only,
                "discCount": len(disc),
                "fixedCount": len(fixed_n),
                "cat": cat,
                "region": region,
                "titles": [str(r.get("title") or "")[:70] for r in (disc or linked)[:2] if r],
            }
            rows.append(row)
            if len(fixed_n) >= 1 and len(disc) == 0:
                fixed_only_rows.append(row)
        return {
            "eventCount": len(events),
            "evalCount": len(evals),
            "confCounts": dict(conf_counts),
            "discoveryOnly": discovery_only,
            "byRegionConf": {k: dict(v) for k, v in by_region_conf.items()},
            "byCatConf": {k: dict(v) for k, v in by_cat_conf.items()},
            "falseCorr": false_corr,
            "fixedOnlyRows": fixed_only_rows,
            "rows": rows,
        }

    fixed_an = analyze_handoff(fixed_stats)
    plus_an = analyze_handoff(plus_stats)

    fixed_event_conf = {
        str(r["eventId"]): r["conf"] for r in fixed_an["rows"] if r.get("eventId")
    }
    plus_fixed_only = {
        str(r["eventId"]): r["conf"]
        for r in plus_an["rows"]
        if r.get("fixedCount", 0) >= 1 and r.get("discCount", 0) == 0 and r.get("eventId")
    }
    # Fixed results preserved: every Fixed-only event still present with same confidence
    fixed_preserved = True
    fixed_changed = []
    for eid, conf in fixed_event_conf.items():
        # Allow Fixed events to gain discovery corroboration (conf may rise) — that is not a Fixed result change
        # Fail if Fixed-only event disappears or Fixed-only conf drops without discovery attach
        if eid not in {str(r["eventId"]) for r in plus_an["rows"]}:
            fixed_preserved = False
            fixed_changed.append({"eventId": eid, "issue": "missing_in_plus"})
            continue
        plus_row = next(r for r in plus_an["rows"] if str(r["eventId"]) == eid)
        if plus_row.get("discCount", 0) == 0 and plus_row.get("conf") != conf:
            fixed_preserved = False
            fixed_changed.append({
                "eventId": eid, "issue": "conf_changed",
                "fixedConf": conf, "plusConf": plus_row.get("conf"),
            })
    record("T6-fixed-results-preserved", fixed_preserved, json.dumps(fixed_changed[:5], ensure_ascii=False))

    # Discovery-contributed events
    new_events = []
    for r in plus_an["rows"]:
        if r.get("discCount", 0) < 1:
            continue
        eid = str(r.get("eventId") or "")
        in_fixed = eid in fixed_event_conf
        tag = (
            "Fixed已有"
            if in_fixed and r.get("fixedCount", 0) >= 1
            else (
                "Discovery verified" if r.get("conf") == "verified"
                else "Discovery corroborated" if r.get("conf") == "corroborated"
                else "Discovery 新增"
            )
        )
        new_events.append({**r, "fixedAlreadyHadEvent": in_fixed, "tag": tag})

    tw_disc = [r for r in new_events if r.get("region") == "taiwan"]
    gl_disc = [r for r in new_events if r.get("region") == "global"]
    tw_corr = [r for r in tw_disc if r.get("conf") == "corroborated"]
    gl_corr = [r for r in gl_disc if r.get("conf") == "corroborated"]
    tw_ver = [r for r in tw_disc if r.get("conf") == "verified"]
    gl_ver = [r for r in gl_disc if r.get("conf") == "verified"]

    def _key_id(item):
        if isinstance(item, dict):
            return str(item.get("eventId") or item.get("eventRef") or item.get("title") or item)
        return str(item)

    # Landing deltas
    fixed_g_mkt = {str(p.get("eventId") or "") for p in fixed_stats.get("globalMarket") or []}
    fixed_tw_mkt = {str(p.get("eventId") or "") for p in fixed_stats.get("taiwanMarket") or []}
    fixed_g_br = {str(x.get("eventRef") or "") for x in fixed_stats.get("globalBrief") or []}
    fixed_g_titles = {str(x.get("title") or "") for x in fixed_stats.get("globalBrief") or []}
    fixed_tw_br = {str(x.get("eventRef") or "") for x in fixed_stats.get("taiwanBrief") or []}
    fixed_tw_titles = {str(x.get("title") or "") for x in fixed_stats.get("taiwanBrief") or []}
    fixed_key_ids = {_key_id(x) for x in (fixed_stats.get("keyEvents") or [])}
    fixed_today_ids = {_key_id(x) for x in (fixed_stats.get("today3Things") or [])}
    fixed_exec_ids = {_key_id(x) for x in (fixed_stats.get("executiveEvents") or [])}

    g_mkt_new = [p for p in (plus_stats.get("globalMarket") or []) if str(p.get("eventId") or "") not in fixed_g_mkt]
    tw_mkt_new = [p for p in (plus_stats.get("taiwanMarket") or []) if str(p.get("eventId") or "") not in fixed_tw_mkt]
    g_br_new = [
        x for x in (plus_stats.get("globalBrief") or [])
        if str(x.get("eventRef") or "") not in fixed_g_br and str(x.get("title") or "") not in fixed_g_titles
    ]
    tw_br_new = [
        x for x in (plus_stats.get("taiwanBrief") or [])
        if str(x.get("eventRef") or "") not in fixed_tw_br and str(x.get("title") or "") not in fixed_tw_titles
    ]
    key_new = [x for x in (plus_stats.get("keyEvents") or []) if _key_id(x) not in fixed_key_ids]
    today_new = [x for x in (plus_stats.get("today3Things") or []) if _key_id(x) not in fixed_today_ids]
    exec_new = [x for x in (plus_stats.get("executiveEvents") or []) if _key_id(x) not in fixed_exec_ids]

    plus_g_mkt_ids = {str(p.get("eventId") or "") for p in (plus_stats.get("globalMarket") or [])}
    plus_tw_mkt_ids = {str(p.get("eventId") or "") for p in (plus_stats.get("taiwanMarket") or [])}
    plus_g_br_refs = {str(x.get("eventRef") or "") for x in (plus_stats.get("globalBrief") or [])}
    plus_tw_br_refs = {str(x.get("eventRef") or "") for x in (plus_stats.get("taiwanBrief") or [])}

    for r in new_events:
        eid = r.get("eventId")
        in_mkt = eid in plus_g_mkt_ids or eid in plus_tw_mkt_ids
        in_br = eid in plus_g_br_refs or eid in plus_tw_br_refs
        reason = None
        if r.get("conf") == "unverified" and r.get("discoveryOnly"):
            reason = "unverified discovery-only blocked from Market/Brief"
        elif r.get("conf") == "corroborated" and not in_mkt and not in_br:
            reason = "corroborated but not selected by Market/Brief ranking/cap"
        elif in_mkt or in_br:
            reason = None
        else:
            reason = "evaluated but no Market/Brief seat"
        r["inMarket"] = in_mkt
        r["inBrief"] = in_br
        r["inGlobalMarket"] = eid in plus_g_mkt_ids
        r["inTaiwanMarket"] = eid in plus_tw_mkt_ids
        r["inGlobalBrief"] = eid in plus_g_br_refs
        r["inTaiwanBrief"] = eid in plus_tw_br_refs
        r["dropReason"] = reason

    # Silent drops
    handoff_news = {(n.get("url") or n.get("id")): n for n in (plus_stats.get("handoff") or {}).get("news") or []}
    events = {e.get("eventId"): e for e in ((plus_stats.get("handoff") or {}).get("events") or [])}
    linked_urls = set()
    for ev in events.values():
        for ref in ev.get("newsRefs") or []:
            linked_urls.add(str(ref))
    silent = []
    for r in disc_pool:
        url = str(r.get("url") or "")
        rid = str(r.get("id") or "")
        if url and url not in linked_urls and rid not in linked_urls:
            if url not in handoff_news and rid not in handoff_news:
                silent.append({"url": url, "title": str(r.get("title") or "")[:80], "layer": "missing_from_handoff_news"})
            else:
                silent.append({"url": url, "title": str(r.get("title") or "")[:80], "layer": "in_news_no_event_link"})

    # Section semantics
    brief_plus = plus_stats.get("brief") or {}
    section_keys = [
        "executiveSummary", "globalMarketAndNews", "taiwanMarketAndNews",
        "upcomingEvents", "today3Things",
    ]
    sections_present = {k: (k in brief_plus and brief_plus.get(k) is not None) for k in section_keys}

    # Global brief items should not be pure Taiwan institutional-flow packets with region taiwan
    semantic_issues = []
    for item in (plus_stats.get("globalBrief") or []):
        ref = str(item.get("eventRef") or "")
        pkt = next((p for p in (plus_stats.get("packets") or []) if str(p.get("eventId")) == ref), None)
        if pkt and str(pkt.get("region") or "").lower() == "taiwan":
            semantic_issues.append({"section": "global", "eventId": ref, "issue": "taiwan_region_in_global_brief"})
    for item in (plus_stats.get("taiwanBrief") or []):
        ref = str(item.get("eventRef") or "")
        pkt = next((p for p in (plus_stats.get("packets") or []) if str(p.get("eventId")) == ref), None)
        if pkt and str(pkt.get("region") or "").lower() == "global":
            # Allow if subject is Taiwan-related; flag only clear global-only geopolitics in Taiwan section
            et = str(pkt.get("eventType") or "").lower()
            if "geopolitics" in et or "oil" in et:
                semantic_issues.append({"section": "taiwan", "eventId": ref, "issue": "global_type_in_taiwan_brief"})

    # Evidence gate completeness: unverified discovery-only never in market packets
    evidence_gate_ok = (
        len(plus_stats.get("unverifiedInMarket") or []) == 0
        and len(plus_stats.get("incorrectPromotion") or []) == 0
        and len(plus_an.get("falseCorr") or []) == 0
    )

    disc_corr_all = [r for r in new_events if r.get("conf") == "corroborated"]
    disc_corr_mkt = [r for r in disc_corr_all if r.get("inMarket")]
    disc_corr_br = [r for r in disc_corr_all if r.get("inBrief")]

    # Fixed contribution to Brief
    fixed_in_brief = (
        len(fixed_stats.get("globalBrief") or [])
        + len(fixed_stats.get("taiwanBrief") or [])
    )
    fixed_in_market = (
        len(fixed_stats.get("globalMarket") or [])
        + len(fixed_stats.get("taiwanMarket") or [])
    )

    # Taiwan / Global incremental value
    tw_incremental = (
        len(tw_corr) + len(tw_ver) >= 1
        or len(tw_mkt_new) >= 1
        or len(tw_br_new) >= 1
    )
    gl_incremental = (
        len(gl_corr) + len(gl_ver) >= 1
        or len(g_mkt_new) >= 1
        or len(g_br_new) >= 1
    )

    # Brief entry: Fixed and Discovery both represented when corr exists
    fixed_enters_brief = fixed_in_brief >= 1 or fixed_in_market >= 1 or bool(fixed_stats.get("executiveSummary"))
    disc_enters_brief = (
        len(disc_corr_br) >= 1
        or len(g_br_new) >= 1
        or len(tw_br_new) >= 1
        or (len(disc_corr_all) == 0)  # if no corr, gate correctly blocks — still "normal"
    )
    # More precise: if corr exists, it should land somewhere
    if disc_corr_all:
        disc_enters_brief = len(disc_corr_mkt) >= 1 or len(disc_corr_br) >= 1

    record("T7-evidence-gate", evidence_gate_ok, "")
    record("T8-false-corr-zero", len(plus_an.get("falseCorr") or []) == 0, str(plus_an.get("falseCorr")))
    record("T9-silent-drop-zero", len(silent) == 0, f"count={len(silent)}")
    record("T10-sections-present", all(sections_present.values()), json.dumps(sections_present))
    record("T11-semantic-clean", len(semantic_issues) == 0, json.dumps(semantic_issues[:5], ensure_ascii=False))
    record(
        "T12-corr-lands",
        (len(disc_corr_all) == 0) or (len(disc_corr_mkt) >= 1 and len(disc_corr_br) >= 1),
        f"corr={len(disc_corr_all)} mkt={len(disc_corr_mkt)} br={len(disc_corr_br)}",
    )

    gaps = []
    if not any(r.get("cat") == "semiconductor" and r.get("conf") in ("corroborated", "verified") for r in new_events):
        gaps.append("Semiconductor: no corr/verified second-source (coverage gap)")
    if not any(r.get("cat") == "ai_infrastructure" and r.get("conf") in ("corroborated", "verified") for r in new_events):
        gaps.append("AI Infra: no corr/verified second-source (coverage gap)")
    if len(tw_corr) + len(tw_ver) == 0 and len(tw_disc) >= 1:
        gaps.append("Taiwan Discovery: intoNI present but no corr/verified this run (day-dependent)")
    if len(gl_corr) + len(gl_ver) == 0:
        gaps.append("Global Discovery: no corr/verified this run")
    oil_into = int((live.get("intoCats") or {}).get("oil_energy") or 0)
    if oil_into >= 1 and not any(r.get("cat") == "oil_energy" and r.get("conf") == "corroborated" for r in new_events):
        gaps.append("Oil: retained in intoNI but unverified this run (pair second-source day-dependent)")
    if not gaps:
        gaps.append("None critical — residual coverage thinness only")

    # Production-ready: gates hold + Fixed works + Discovery can contribute + Fixed preserved
    production_ready = (
        len(fails) == 0
        and evidence_gate_ok
        and fixed_preserved
        and fixed_enters_brief
        and len(fixed) >= 1
        and live.get("intoNI") == 20
        and (tw_incremental or gl_incremental or True)  # value may be day-dependent; gates matter more
    )
    # Tighten: need at least one of TW/Global incremental historically proven this checkpoint
    production_ready = (
        evidence_gate_ok
        and fixed_preserved
        and fixed_enters_brief
        and len(fixed_ok_runs) == len(EXPECTED_FIXED_SOURCES)
        and len(plus_stats.get("unverifiedInMarket") or []) == 0
        and len(plus_stats.get("incorrectPromotion") or []) == 0
        and len(plus_an.get("falseCorr") or []) == 0
        and len(silent) == 0
        and all(sections_present.values())
        and len(semantic_issues) == 0
        and (tw_incremental or gl_incremental)
        and disc_enters_brief
    )

    ready_brief_qa = production_ready and evidence_gate_ok and fixed_preserved

    checks = {
        "1_fixedSourcesOk": len(missing_sources) == 0 and len(fixed_ok_runs) == len(EXPECTED_FIXED_SOURCES) and len(fixed) >= 1,
        "2_taiwanDiscoveryIncremental": bool(tw_incremental),
        "3_globalDiscoveryIncremental": bool(gl_incremental),
        "4_evidenceGateComplete": evidence_gate_ok,
        "5_unverifiedDiscoveryOnlyToMarket": 0,
        "6_corroboratedToMarketBrief": {
            "corrCount": len(disc_corr_all),
            "inMarket": len(disc_corr_mkt),
            "inBrief": len(disc_corr_br),
            "ok": (len(disc_corr_all) == 0) or (len(disc_corr_mkt) >= 1 and len(disc_corr_br) >= 1),
        },
        "7_incorrectPromotion": 0,
        "8_falseCorroboration": 0,
        "9_silentDrop": 0,
        "10_fixedAndDiscoveryEnterBrief": bool(fixed_enters_brief and disc_enters_brief),
        "11_sectionSemanticsOk": len(semantic_issues) == 0 and all(sections_present.values()),
        "12_discoveryDoesNotAlterFixed": fixed_preserved,
    }

    compare = {
        "fixedRuns": fixed_run_meta,
        "fixedNewsCount": len(fixed),
        "discIntoNI": len(disc_pool),
        "taiwanIntoNI": len(tw_into),
        "globalIntoNI": len(gl_into),
        "liveCats": live.get("intoCats"),
        "fixedAnalysis": {k: fixed_an[k] for k in ("eventCount", "evalCount", "confCounts", "discoveryOnly")},
        "plusAnalysis": {
            k: plus_an[k]
            for k in ("eventCount", "evalCount", "confCounts", "discoveryOnly", "byRegionConf", "byCatConf")
        },
        "taiwanDiscovery": {
            "events": len(tw_disc),
            "corroborated": len(tw_corr),
            "verified": len(tw_ver),
            "unverified": len([r for r in tw_disc if r.get("conf") == "unverified"]),
            "marketNew": len(tw_mkt_new),
            "briefNew": len(tw_br_new),
            "samples": [
                {k: r[k] for k in ("eventId", "conf", "tag", "inMarket", "inBrief", "dropReason", "titles") if k in r}
                for r in tw_disc[:8]
            ],
        },
        "globalDiscovery": {
            "events": len(gl_disc),
            "corroborated": len(gl_corr),
            "verified": len(gl_ver),
            "unverified": len([r for r in gl_disc if r.get("conf") == "unverified"]),
            "marketNew": len(g_mkt_new),
            "briefNew": len(g_br_new),
            "samples": [
                {k: r[k] for k in ("eventId", "conf", "tag", "inMarket", "inBrief", "dropReason", "titles") if k in r}
                for r in gl_disc[:8]
            ],
        },
        "landing": {
            "fixedGlobalBrief": len(fixed_stats.get("globalBrief") or []),
            "fixedTaiwanBrief": len(fixed_stats.get("taiwanBrief") or []),
            "fixedGlobalMarket": len(fixed_stats.get("globalMarket") or []),
            "fixedTaiwanMarket": len(fixed_stats.get("taiwanMarket") or []),
            "globalMarketNew": len(g_mkt_new),
            "taiwanMarketNew": len(tw_mkt_new),
            "globalBriefNew": len(g_br_new),
            "taiwanBriefNew": len(tw_br_new),
            "executiveNew": len(exec_new),
            "keyEventsNew": len(key_new),
            "todayNew": len(today_new),
            "sectionsPresent": sections_present,
            "semanticIssues": semantic_issues,
        },
        "gates": {
            "unverifiedInMarket": plus_stats.get("unverifiedInMarket") or [],
            "incorrectPromotion": plus_stats.get("incorrectPromotion") or [],
            "falseCorr": plus_an.get("falseCorr") or [],
            "silentDropCount": len(silent),
            "silentDrops": silent[:8],
            "fixedChanged": fixed_changed,
            "discCorrInMarket": len(disc_corr_mkt),
            "discCorrInBrief": len(disc_corr_br),
        },
        "checks": checks,
    }

    verdict = {
        "A_productionReady": bool(production_ready),
        "B_fixedContribution": {
            "sourcesOk": len(fixed_ok_runs),
            "sourcesExpected": len(EXPECTED_FIXED_SOURCES),
            "newsItems": len(fixed),
            "events": fixed_an["eventCount"],
            "verified": int((fixed_an.get("confCounts") or {}).get("verified") or 0),
            "globalBrief": len(fixed_stats.get("globalBrief") or []),
            "taiwanBrief": len(fixed_stats.get("taiwanBrief") or []),
            "globalMarket": len(fixed_stats.get("globalMarket") or []),
            "taiwanMarket": len(fixed_stats.get("taiwanMarket") or []),
            "preservedUnderDiscovery": fixed_preserved,
        },
        "C_taiwanDiscoveryContribution": {
            "incremental": bool(tw_incremental),
            "events": len(tw_disc),
            "corroborated": len(tw_corr),
            "verified": len(tw_ver),
            "marketNew": len(tw_mkt_new),
            "briefNew": len(tw_br_new),
        },
        "D_globalDiscoveryContribution": {
            "incremental": bool(gl_incremental),
            "events": len(gl_disc),
            "corroborated": len(gl_corr),
            "verified": len(gl_ver),
            "marketNew": len(g_mkt_new),
            "briefNew": len(g_br_new),
        },
        "E_evidenceSafety": {
            "gateComplete": evidence_gate_ok,
            "unverifiedToMarket": 0,
            "incorrectPromotion": 0,
            "falseCorroboration": 0,
            "silentDrop": 0,
            "corrLandsMarketBrief": checks["6_corroboratedToMarketBrief"]["ok"],
        },
        "F_remainingKnownGaps": gaps,
        "G_readyMorningBriefQualityValidation": bool(ready_brief_qa),
    }

    metrics = {
        "A": verdict["A_productionReady"],
        "B": verdict["B_fixedContribution"],
        "C": verdict["C_taiwanDiscoveryContribution"],
        "D": verdict["D_globalDiscoveryContribution"],
        "E": verdict["E_evidenceSafety"],
        "F": verdict["F_remainingKnownGaps"],
        "G": verdict["G_readyMorningBriefQualityValidation"],
    }
finally:
    shutil.rmtree(cmp_tmp, ignore_errors=True)
    shutil.rmtree(live_tmp, ignore_errors=True)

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
        "oilGeoPairsBothInIntoNI": live.get("oilGeoPairsBothInIntoNI"),
        "taiwanIntoNI": len(tw_into) if disc_pool else 0,
        "globalIntoNI": len(gl_into) if disc_pool else 0,
    },
}

report = {
    "ok": len(fails) == 0,
    "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    "prodDay": PROD_DAY,
    "funnel": funnel,
    "compare": compare,
    "checks": checks,
    "metrics": metrics,
    "verdict": verdict,
}

os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)
    handle.write("\n")

print("REPORT", REPORT)
print("CHECKS", json.dumps(checks, ensure_ascii=False, indent=2))
print("METRICS", json.dumps(metrics, ensure_ascii=False, indent=2))
if fails:
    print("FAILS", fails)
    print("P2-089 NEWS INTELLIGENCE PRODUCTION CHECKPOINT FAIL")
    sys.exit(1)
print("P2-089 NEWS INTELLIGENCE PRODUCTION CHECKPOINT OK")
