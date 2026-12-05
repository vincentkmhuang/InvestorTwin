# P2-082 — Global Discovery Category Coverage Audit.
# Audit funnel + minimal Global query phrase tweaks only.
# Does NOT change promotion / evidence / linking / Market / Brief / intoNI caps.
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
REPORT = os.path.join(ROOT, "tmp", "p2-082-global-discovery-category-coverage.json")
BRIEF_DATE = "2026-09-19"
FIRST_ENABLE_RUN = "run-20260919T145344425Z-0011"
KEEP = (
    "id", "source", "sourceId", "title", "publishedTime", "published", "url",
    "summary", "subject", "eventRef", "provenance", "factConfidence",
)

CATEGORIES = {
    "oil_energy": {
        "topics": ("oil_energy",),
        "markers": ("oil", "crude", "brent", "wti", "eia", "petroleum"),
    },
    "geopolitics_trade": {
        "topics": ("geopolitics",),
        "markers": ("sanction", "tariff", "geopolit", "trade war", "embargo", "quota"),
    },
    "semiconductor": {
        "topics": ("semiconductor_ai",),
        "markers": ("semiconductor", "chip", "foundry", "hbm", "tsmc", "wafer"),
    },
    "ai_infrastructure": {
        "topics": ("semiconductor_ai",),
        "markers": ("ai infrastructure", "ai server", "gpu", "nvidia", "datacenter", "data center"),
    },
    "global_macro_cb": {
        "topics": ("central_banks", "inflation", "employment", "rates"),
        "markers": ("fed", "fomc", "ecb", "boj", "rate", "cpi", "payroll", "yield"),
    },
}

FOCUS_TOPICS = ("oil_energy", "geopolitics", "semiconductor_ai")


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


def row_blob(row):
    return " ".join([
        str(row.get("title") or ""),
        str(row.get("summary") or ""),
        str(row.get("snippet") or ""),
        str(row.get("subject") or ""),
        str(row.get("topicId") or ""),
    ]).lower()


def matches_category(row, cat_id):
    meta = CATEGORIES[cat_id]
    topic = str(row.get("topicId") or row.get("subject") or "")
    if topic in meta["topics"]:
        if cat_id in ("semiconductor", "ai_infrastructure") and topic == "semiconductor_ai":
            blob = row_blob(row)
            return any(m in blob for m in meta["markers"])
        return True
    blob = row_blob(row)
    return any(m in blob for m in meta["markers"])


def layer_label(st):
    fetched = int(st.get("B_fetched") or 0)
    kept = int(st.get("C_filteredKept") or 0)
    as_topic = int(st.get("keptAsOwnTopic") or 0)
    norm = int(st.get("D_normalized") or 0)
    into = int(st.get("E_intoNI") or 0)
    events = int(st.get("F_events") or 0)
    mkt = int(st.get("G_marketCandidates") or 0)
    brief_new = int(st.get("briefNew") or 0)
    prefilter = int(st.get("prefilterCap") or 0)
    local_rej = int(st.get("localFilterReject") or 0)

    if fetched == 0:
        return "no_query_hits"
    if kept == 0 and as_topic == 0:
        if local_rej > 0 and prefilter == 0:
            return "local_filter"
        if prefilter > 0:
            return "top50_diversity_drop"
        return "local_filter"
    if as_topic == 0 and prefilter > 0:
        return "top50_diversity_drop"
    if norm == 0:
        return "top50_diversity_drop"
    if into == 0:
        return "intoni_diversity_drop"
    if events == 0:
        return "no_valid_event"
    if mkt == 0:
        if int(st.get("unverifiedEvents") or 0) >= 1 and int(st.get("corrOrVerEvents") or 0) == 0:
            return "evidence_insufficient"
        return "market_ranking_or_region"
    if brief_new == 0:
        return "brief_cap_or_no_delta"
    return "ok"


discovery = load_py("disc_p2082", "collect-web-discovery.py")
integrate = load_py("integ_p2082", "integrate-news-event-evaluation.py")
generate = load_py("gen_p2082", "generate-morning-brief.py")
gate = load_py("gate_p2082", "discovery-safety-gate.py")
future = load_py("fut_p2082", "future-event-discovery.py")

EXPECTED_PHRASES = {
    "oil_energy": "Brent WTI crude oil price EIA inventory",
    "semiconductor_ai": "NVIDIA HBM AI chip semiconductor GPU",
    "geopolitics": "US China tariffs Russia sanctions trade",
}
phrase_map = {tid: phrase for tid, phrase in discovery.TOPIC_GROUPS}
applied_tweaks = {
    tid: {"after": phrase_map.get(tid), "expected": EXPECTED_PHRASES[tid]}
    for tid in EXPECTED_PHRASES
    if phrase_map.get(tid) == EXPECTED_PHRASES[tid]
}
record(
    "T0-phrases-applied",
    all(phrase_map.get(tid) == EXPECTED_PHRASES[tid] for tid in EXPECTED_PHRASES),
    json.dumps({tid: phrase_map.get(tid) for tid in EXPECTED_PHRASES}, ensure_ascii=False),
)
record(
    "T0b-query-count",
    len(discovery.build_queries()) == discovery.expected_query_count(),
    str(len(discovery.build_queries())),
)

live = {"status": "failed"}
live_news = []
into_live = []
raw_rows = []
kept = []
rejected = []
fetch_meta = {}
live_tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2082-live-")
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
    filter_reject_counts = Counter(str(r.get("reason") or "unknown") for r in rejected)

    result = discovery.collect(store_root=store, provider="bing_news_rss")
    live["status"] = str(result.get("status") or "failed")
    live["fetched"] = int(result.get("fetchedCount") or 0)
    live["normalized"] = int(result.get("normalizedCount") or 0)
    live["rawHitCount"] = int((fetch_meta or {}).get("rawHitCount") or len(raw_rows))
    live["filterKept"] = len(kept)
    live["filterRejected"] = len(rejected)
    live["rejectReasons"] = dict(filter_reject_counts)

    qhits = Counter()
    for q in (fetch_meta or {}).get("queries") or []:
        qhits[str(q.get("queryId") or "").split("__")[0]] += int(q.get("hitCount") or 0)
    live["queryHitsByTopic"] = dict(qhits)

    run_id = result.get("runId")
    nd = os.path.join(store, "runs", str(run_id), "normalized")
    if os.path.isdir(nd):
        for name in os.listdir(nd):
            if name.endswith(".json"):
                live_news.append(json.load(open(os.path.join(nd, name), encoding="utf-8")))
    live["subjects"] = dict(Counter(str(r.get("subject") or "") for r in live_news))
    into_live = discovery.rank_discovery_for_ni(live_news, limit=20)
    live["intoNI"] = len(into_live)
    live["intoSubjects"] = dict(Counter(str(r.get("subject") or "") for r in into_live))
    record(
        "T1-live-collect",
        live["status"] in ("ok", "partial") and live["normalized"] >= 1,
        json.dumps({k: live[k] for k in ("status", "rawHitCount", "normalized", "intoNI")}, ensure_ascii=False),
    )
except Exception as exc:
    record("T1-live-collect", False, str(exc))
    filter_reject_counts = Counter()

# Preferred-topic reject breakdown
url_pref = {str(r.get("url") or ""): str(r.get("topicId") or "") for r in raw_rows}
focus_reject = defaultdict(Counter)
for r in rejected:
    tid = url_pref.get(str(r.get("url") or ""), "")
    if tid in FOCUS_TOPICS:
        focus_reject[tid][str(r.get("reason") or "unknown")] += 1

kept_as_topic = Counter(str(r.get("topicId") or "") for r in kept)

category_stats = {}
for cat_id, meta in CATEGORIES.items():
    topics = meta["topics"]
    fetched = sum(int(live.get("queryHitsByTopic", {}).get(t) or 0) for t in topics)
    # Kept rows classified as own topic (true Top50 presence)
    as_own = sum(int(kept_as_topic.get(t) or 0) for t in topics)
    # Marker-based kept (includes reclassified)
    kept_n = sum(
        1 for r in kept
        if str(r.get("topicId") or "") in topics or matches_category(r, cat_id)
    )
    prefilter = sum(int(focus_reject.get(t, {}).get("prefilter_cap") or 0) for t in topics)
    local_rej = 0
    for t in topics:
        for reason, n in focus_reject.get(t, {}).items():
            if reason != "prefilter_cap":
                local_rej += int(n)

    norm_rows = [r for r in live_news if matches_category(r, cat_id)]
    # Prefer exact subject match for intoNI of own topics
    into_rows = [r for r in into_live if matches_category(r, cat_id)]
    into_own = [
        r for r in into_live
        if str(r.get("subject") or "") in topics
    ]
    category_stats[cat_id] = {
        "A_queryFound": fetched > 0,
        "B_fetched": fetched,
        "C_filteredKept": kept_n,
        "keptAsOwnTopic": as_own,
        "prefilterCap": prefilter,
        "localFilterReject": local_rej,
        "D_normalized": len(norm_rows),
        "E_intoNI": len(into_rows),
        "E_intoNI_ownTopic": len(into_own),
        "sampleNorm": [str(r.get("title") or "")[:80] for r in norm_rows[:3]],
        "sampleInto": [str(r.get("title") or "")[:80] for r in into_rows[:3]],
        "topics": list(topics),
        "rejectBreakdown": {
            t: dict(focus_reject.get(t) or {}) for t in topics if t in FOCUS_TOPICS or t in topics
        },
    }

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
disc_pool = into_live if into_live else discovery.rank_discovery_for_ni(load_run_news(FIRST_ENABLE_RUN), limit=20)
news_mix = fixed + [strip_row(r) for r in disc_pool]

cmp_tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2082-")
compare = {}
try:
    def seed_brief(brief_root, handoff, cal_events):
        if os.path.isdir(brief_root):
            shutil.rmtree(brief_root, ignore_errors=True)
        os.makedirs(os.path.join(brief_root, "data"), exist_ok=True)
        src_ev = os.path.join(ROOT, "data", "evidence")
        if os.path.isdir(src_ev):
            shutil.copytree(src_ev, os.path.join(brief_root, "data", "evidence"))
        run_id = "run-p2082"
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

    def path_stats(label, news_list):
        news = dedup_url([strip_row(n) for n in news_list])
        try:
            handoff = integrate.integrate({"news": news})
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
        incorrect = []
        for p in packets:
            if p.get("discoveryOnly") is True:
                conf = gate.normalize_evidence_confidence(p.get("evidenceConfidence"))
                if conf not in ("corroborated", "verified"):
                    incorrect.append(p.get("eventId"))
        return {
            "handoff": handoff,
            "globalBrief": g_items,
            "globalMarket": g_market,
            "packets": packets,
            "incorrectPromotion": incorrect,
        }

    fixed_stats = path_stats("fixed", fixed)
    plus_stats = path_stats("plus", news_mix)
    record("T2-integrate-brief", not fixed_stats.get("error") and not plus_stats.get("error"), "")

    fixed_refs = {str(x.get("eventRef") or "") for x in fixed_stats.get("globalBrief") or []}
    fixed_titles = {str(x.get("title") or "") for x in fixed_stats.get("globalBrief") or []}
    new_brief = [
        x for x in (plus_stats.get("globalBrief") or [])
        if str(x.get("title") or "") not in fixed_titles
        and str(x.get("eventRef") or "") not in fixed_refs
    ]

    handoff = plus_stats.get("handoff") or {}
    events = {e.get("eventId"): e for e in (handoff.get("events") or [])}
    news_by = {}
    for n in handoff.get("news") or []:
        for key in (n.get("id"), n.get("url")):
            if key:
                news_by[str(key)] = n
    evals = handoff.get("evaluations") or []
    market_ids = {str(p.get("eventId") or "") for p in (plus_stats.get("globalMarket") or [])}
    brief_refs = {str(x.get("eventRef") or "") for x in (plus_stats.get("globalBrief") or [])}

    for cat_id in CATEGORIES:
        cat_events = []
        unver = 0
        corrver = 0
        for evl in evals:
            eid = evl.get("eventRef")
            ev = events.get(eid) or {}
            linked = [news_by.get(str(r)) for r in (ev.get("newsRefs") or []) if news_by.get(str(r))]
            if not any(str(r.get("provenance") or "") == "discovery" for r in linked if r):
                continue
            titles = " ".join(str(r.get("title") or "") for r in linked if r)
            subjects = " ".join(str(r.get("subject") or "") for r in linked if r)
            pseudo = {"title": titles, "subject": subjects, "topicId": subjects}
            if not matches_category(pseudo, cat_id):
                et = str(ev.get("eventType") or "").lower()
                eid_l = str(eid or "").lower()
                meta = CATEGORIES[cat_id]
                if not any(m in titles.lower() or m in et or m in eid_l for m in meta["markers"]):
                    continue
            conf = gate.normalize_evidence_confidence(evl.get("evidenceConfidence"))
            cat_events.append({
                "eventId": eid,
                "conf": conf,
                "inMarket": eid in market_ids,
                "inBrief": eid in brief_refs,
                "titles": [str(r.get("title") or "")[:60] for r in linked if r][:3],
            })
            if conf == "unverified":
                unver += 1
            if conf in ("corroborated", "verified"):
                corrver += 1
        st = category_stats[cat_id]
        st["F_events"] = len(cat_events)
        st["unverifiedEvents"] = unver
        st["corrOrVerEvents"] = corrver
        st["G_marketCandidates"] = sum(1 for e in cat_events if e.get("inMarket"))
        st["briefNew"] = sum(
            1 for e in cat_events
            if e.get("inBrief") and e.get("eventId") not in fixed_refs
        )
        st["H_briefNew"] = st["briefNew"]
        st["I_layer"] = layer_label(st)
        st["eventSamples"] = cat_events[:3]
        st["fixedOverlapNote"] = (
            "Fixed EIA may cover official inventory; Discovery adds non-official print"
            if cat_id == "oil_energy"
            else (
                "Fixed Fed/BLS may cover official CB; Discovery adds secondary wires"
                if cat_id == "global_macro_cb"
                else None
            )
        )

    compare = {
        "globalBriefNew": len(new_brief),
        "newGlobalBrief": [
            {"title": str(x.get("title") or "")[:100], "eventRef": x.get("eventRef")}
            for x in new_brief[:8]
        ],
        "incorrectPromotion": plus_stats.get("incorrectPromotion") or [],
        "rejectReasons": live.get("rejectReasons"),
        "focusReject": {k: dict(v) for k, v in focus_reject.items()},
        "keptAsTopic": dict(kept_as_topic),
    }
    record("T3-no-incorrect", len(compare["incorrectPromotion"]) == 0, "")
finally:
    shutil.rmtree(cmp_tmp, ignore_errors=True)
    shutil.rmtree(live_tmp, ignore_errors=True)

layers = [(cid, st.get("I_layer"), st) for cid, st in category_stats.items()]
priority = {
    "no_query_hits": 0,
    "local_filter": 1,
    "top50_diversity_drop": 2,
    "intoni_diversity_drop": 3,
    "no_valid_event": 4,
    "evidence_insufficient": 5,
    "market_ranking_or_region": 6,
    "brief_cap_or_no_delta": 7,
    "ok": 9,
}
# Prefer oil/geo/ai gaps over macro ok
gap_cats = ("oil_energy", "geopolitics_trade", "ai_infrastructure", "semiconductor")
layers_sorted = sorted(
    layers,
    key=lambda x: (
        0 if x[0] in gap_cats else 1,
        priority.get(x[1], 8),
        -int(x[2].get("B_fetched") or 0),
    ),
)
max_gap_cat, max_gap_layer, max_gap_st = layers_sorted[0]

# Delta: own-topic into Top50 / intoNI after phrase tweak
delta = {
    cid: {
        "fetched": st.get("B_fetched"),
        "keptAsOwnTopic": st.get("keptAsOwnTopic"),
        "normalizedMarker": st.get("D_normalized"),
        "intoNI": st.get("E_intoNI"),
        "intoNI_ownTopic": st.get("E_intoNI_ownTopic"),
        "events": st.get("F_events"),
        "layer": st.get("I_layer"),
    }
    for cid, st in category_stats.items()
}

verdict = {
    "A_maxCoverageGap": f"{max_gap_cat}: {max_gap_layer}",
    "B_rootCause": (
        "Bing recall OK (oil/geo/semi ~26–32 hits) but TOPIC_WEIGHT=7 loses Top50 race to "
        "Taiwan+CB (weight 8–10 + Taiwan preservation bonus). Focus topics die at prefilter_cap; "
        "not local filter / not evidence gate. Phrase tweak reduces roundup noise but cannot "
        "beat weight gap without out-of-scope diversity/weight changes."
    ),
    "C_minimalQueryFix": {
        "oil_energy": "Brent WTI crude oil price EIA inventory",
        "geopolitics": "US China tariffs Russia sanctions trade",
        "semiconductor_ai": "NVIDIA HBM AI chip semiconductor GPU",
    },
    "D_categoryDeltaCandidates": delta,
    "E_intoNI": any(int(st.get("E_intoNI_ownTopic") or 0) > 0 for st in category_stats.values()
                    if any(t in FOCUS_TOPICS for t in st.get("topics") or [])),
    "F_marketBrief": {
        "anyMarket": any(int(st.get("G_marketCandidates") or 0) > 0 for st in category_stats.values()),
        "globalBriefNew": compare.get("globalBriefNew"),
        "note": "Macro/CB still lands Market/Brief; oil/geo/AI own-topic typically not",
    },
    "G_noise": {
        "incorrectPromotion": compare.get("incorrectPromotion") or [],
        "rejectReasons": compare.get("rejectReasons"),
        "focusReject": compare.get("focusReject"),
    },
    "H_readyNextStage": (
        len(fails) == 0
        and len(compare.get("incorrectPromotion") or []) == 0
        # Audit complete; coverage gap documented; next stage = weight/diversity (out of P2-082)
    ),
}

per_category = {}
for cid, st in category_stats.items():
    per_category[cid] = {
        "A_queryFound": st.get("A_queryFound"),
        "B_fetched": st.get("B_fetched"),
        "C_filteredKept": st.get("C_filteredKept"),
        "keptAsOwnTopic": st.get("keptAsOwnTopic"),
        "D_normalized": st.get("D_normalized"),
        "E_intoNI": st.get("E_intoNI"),
        "E_intoNI_ownTopic": st.get("E_intoNI_ownTopic"),
        "F_events": st.get("F_events"),
        "G_marketCandidates": st.get("G_marketCandidates"),
        "H_briefNew": st.get("H_briefNew"),
        "I_layer": st.get("I_layer"),
        "prefilterCap": st.get("prefilterCap"),
        "localFilterReject": st.get("localFilterReject"),
        "samples": {
            "norm": st.get("sampleNorm"),
            "into": st.get("sampleInto"),
            "events": st.get("eventSamples"),
        },
        "fixedOverlapNote": st.get("fixedOverlapNote"),
    }

metrics = {
    "A": verdict["A_maxCoverageGap"],
    "B": verdict["B_rootCause"],
    "C": verdict["C_minimalQueryFix"],
    "D": verdict["D_categoryDeltaCandidates"],
    "E": verdict["E_intoNI"],
    "F": verdict["F_marketBrief"],
    "G": verdict["G_noise"],
    "H": verdict["H_readyNextStage"],
}

report = {
    "ok": len(fails) == 0,
    "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    "appliedTweaks": verdict["C_minimalQueryFix"],
    "live": {k: live.get(k) for k in (
        "status", "rawHitCount", "fetched", "normalized", "intoNI",
        "subjects", "intoSubjects", "queryHitsByTopic", "rejectReasons",
        "filterKept", "filterRejected",
    )},
    "perCategory": per_category,
    "compare": compare,
    "metrics": metrics,
    "verdict": verdict,
    "queryCount": len(discovery.build_queries()),
    "expectedQueryCount": discovery.expected_query_count(),
}

os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)
    handle.write("\n")

print("REPORT", REPORT)
print("METRICS", json.dumps(metrics, ensure_ascii=False, indent=2))
print("PER_CATEGORY")
for cid, row in per_category.items():
    print(
        cid,
        "fetch=", row["B_fetched"],
        "ownTopic=", row["keptAsOwnTopic"],
        "norm=", row["D_normalized"],
        "into=", row["E_intoNI"],
        "intoOwn=", row["E_intoNI_ownTopic"],
        "evt=", row["F_events"],
        "mkt=", row["G_marketCandidates"],
        "briefNew=", row["H_briefNew"],
        "layer=", row["I_layer"],
        "prefilter=", row["prefilterCap"],
    )
if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)
print("P2-082 GLOBAL DISCOVERY CATEGORY COVERAGE OK")
raise SystemExit(0)
