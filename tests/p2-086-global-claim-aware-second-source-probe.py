# P2-086 — Global Claim-aware Second-Source Pairing Probe.
# Controlled probe ONLY. Does NOT change production intoNI/Top50 diversity floors.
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
REPORT = os.path.join(ROOT, "tmp", "p2-086-global-claim-aware-second-source-probe.json")
BRIEF_DATE = "2026-09-19"
FIRST_ENABLE_RUN = "run-20260919T145344425Z-0011"
KEEP = (
    "id", "source", "sourceId", "title", "publishedTime", "published", "url",
    "summary", "subject", "eventRef", "provenance", "factConfidence",
)

FOCUS = ("oil_energy", "geopolitics", "semiconductor", "ai_infrastructure")

# Claim-query stopwords (keep entity/action signal).
QUERY_STOP = frozenset({
    "the", "and", "for", "with", "from", "this", "that", "into", "over", "under",
    "after", "before", "about", "as", "to", "of", "in", "on", "a", "an", "is",
    "are", "was", "were", "be", "by", "at", "or", "its", "their", "new", "says",
    "say", "said", "week", "today", "next", "amid", "near", "vs", "via",
})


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


discovery = load_py("disc_p2086", "collect-web-discovery.py")
integrate = load_py("integ_p2086", "integrate-news-event-evaluation.py")
generate = load_py("gen_p2086", "generate-morning-brief.py")
gate = load_py("gate_p2086", "discovery-safety-gate.py")
link = load_py("link_p2086", "link-news-events.py")
future = load_py("fut_p2086", "future-event-discovery.py")
evaluate = link.load_eval_module()

# Production floors must remain 1 for focus (probe must not mutate them).
record(
    "T0-no-floor-bump",
    dict(discovery.INTONI_CATEGORY_RESERVES).get("oil_energy") == 1
    and dict(discovery.INTONI_CATEGORY_RESERVES).get("geopolitics") == 1,
    str(discovery.INTONI_CATEGORY_RESERVES),
)


def claim_query_from_title(title, cat):
    """Build claim/entity/action-centric query (not bare topic keyword)."""
    text = str(title or "")
    # Prefer quoted multi-word entities when present.
    boost = {
        "oil_energy": ("EIA", "Brent", "WTI", "crude inventory", "crude inventories", "OPEC"),
        "geopolitics": ("sanctions", "tariff", "Russia", "Iran", "China"),
        "semiconductor": ("TSMC", "CoWoS", "foundry", "wafer"),
        "ai_infrastructure": ("NVIDIA", "HBM", "GPU", "data center", "AI infrastructure"),
    }
    parts = []
    low = text.lower()
    for phrase in boost.get(cat, ()):
        if phrase.lower() in low:
            parts.append(phrase if " " not in phrase else f'"{phrase}"')
    # Token harvest from title (cap length).
    tokens = re.findall(r"[A-Za-z0-9][A-Za-z0-9\-]{2,}|[\u4e00-\u9fff]{2,}", text)
    for tok in tokens:
        if tok.lower() in QUERY_STOP:
            continue
        if tok in parts or tok.lower() in {p.strip('"').lower() for p in parts}:
            continue
        parts.append(tok)
        if len(parts) >= 8:
            break
    if not parts:
        parts = [text[:80]]
    # Force at least one category anchor if missing.
    anchors = {
        "oil_energy": "crude oil",
        "geopolitics": "sanctions",
        "semiconductor": "semiconductor",
        "ai_infrastructure": "NVIDIA",
    }
    blob = " ".join(parts).lower()
    if anchors[cat].lower() not in blob and not any(a.lower() in blob for a in boost.get(cat, ())):
        parts.insert(0, anchors[cat])
    return " ".join(parts[:8])


def quality_kept_from_raw(raw_rows):
    """Apply local filters without Top50 diversify — probe needs pre-cap pool."""
    now = datetime.now(timezone.utc)
    kept, rejected = [], []
    seen_urls, seen_titles = set(), set()
    for row in raw_rows or []:
        title = discovery.strip_html(row.get("title") or "")
        url = discovery.normalize_url(row.get("url") or "")
        snippet = discovery.clip_snippet(row.get("snippet") or "")
        source = discovery.normalize_source_label(row.get("source") or "", url)
        published = discovery.parse_published(row.get("publishedTime"), fallback_iso=None)
        topic = discovery.classify_topic(title, snippet, preferred=row.get("topicId"))
        fingerprint = discovery.title_fingerprint(title)
        if not title or not url:
            rejected.append({"reason": "missing_title_or_url", "url": url})
            continue
        if url in seen_urls:
            rejected.append({"reason": "url_dedup", "url": url})
            continue
        if fingerprint and fingerprint in seen_titles:
            rejected.append({"reason": "title_dedup", "title": title})
            continue
        if discovery.is_low_value(title, snippet):
            rejected.append({"reason": "low_value", "title": title})
            continue
        if discovery.is_recommendation_spam(title, snippet):
            rejected.append({"reason": "recommendation_spam", "title": title})
            continue
        if discovery.is_fixed_source_url(url):
            rejected.append({"reason": "fixed_source_duplicate", "url": url})
            continue
        age = discovery.age_days(published, now=now)
        if age is not None and age > discovery.MAX_AGE_DAYS:
            rejected.append({"reason": "stale", "title": title})
            continue
        item = {
            "queryId": row.get("queryId"),
            "topicId": topic,
            "timeWindow": row.get("timeWindow") or "today",
            "title": title,
            "url": url,
            "source": source,
            "publishedTime": published if published else discovery.utc_now_iso(),
            "snippet": snippet or title,
        }
        item["_score"] = discovery.prefilter_score(item, now=now)
        kept.append(item)
        seen_urls.add(url)
        if fingerprint:
            seen_titles.add(fingerprint)
    kept.sort(key=lambda r: (-int(r.get("_score") or 0), r.get("publishedTime") or "", r.get("url") or ""))
    return kept, rejected


def to_news_obj(row, collected_at="2026-09-19T14:54:00Z", run_id="probe"):
    news = discovery.to_news_object(row, collected_at, run_id)
    return news


def pick_primary(top50_news, cat, into_urls=None):
    """Prefer intoNI rows + concrete event language over outlook/color."""
    into_urls = into_urls or set()
    cands = [r for r in top50_news if cat_of(discovery, r) == cat]
    if not cands:
        return None

    def score_row(r):
        title = str(r.get("title") or "").lower()
        url = discovery.normalize_url(r.get("url") or "")
        bonus = 0
        if url in into_urls:
            bonus += 5
        for k in (
            "eia", "inventory", "inventories", "sanction", "tariff", "bill",
            "tsmc", "cowos", "nvidia", "hbm", "raises", "capacity", "wafer",
        ):
            if k in title:
                bonus += 2
        for k in ("outlook", "prediction", "what to watch", "gears up", "hyperliquid"):
            if k in title:
                bonus -= 4
        # Prefer non-syndication hosts as primary when possible
        h = host(url)
        if h in ("msn.com", "yahoo.com", "bing.com"):
            bonus -= 2
        return bonus

    cands = sorted(cands, key=score_row, reverse=True)
    return cands[0]


def search_second_sources(primary, cat):
    """Claim-centric Bing search; return independent same-claim candidates."""
    title = str(primary.get("title") or "")
    q = claim_query_from_title(title, cat)
    primary_url = discovery.normalize_url(primary.get("url") or "")
    primary_host = host(primary_url)
    primary_pub = gate.publisher_key(primary)

    results = []
    for window in ("", "today", "this week"):
        meta = {
            "queryId": f"probe_{cat}_{window or 'none'}",
            "topicId": {
                "oil_energy": "oil_energy_confirm",
                "geopolitics": "geopolitics_confirm",
                "semiconductor": "semiconductor_confirm",
                "ai_infrastructure": "ai_infrastructure_confirm",
            }[cat],
            "timeWindow": window or "this week",
            "q": f"{q} {window}".strip() if window else q,
        }
        try:
            rows, _info = discovery.search_bing_news(meta)
        except Exception as exc:
            results.append({"error": str(exc), "query": meta["q"]})
            continue
        for row in rows or []:
            row = dict(row)
            row["topicId"] = meta["topicId"]
            row["queryId"] = meta["queryId"]
            row["probeQuery"] = meta["q"]
            results.append(row)

    # Quality filter probe hits
    kept, rejected = quality_kept_from_raw(results)
    # Rank candidates: independent + same_core_claim vs primary
    seconds = []
    for row in kept:
        url = str(row.get("url") or "")
        if not url or url == primary_url:
            continue
        if host(url) == primary_host:
            continue
        news = to_news_obj(row)
        # Align published time near primary for linking proximity
        news["publishedTime"] = primary.get("publishedTime") or news.get("publishedTime")
        news["subject"] = row.get("topicId")
        if gate.publisher_key(news) == primary_pub:
            continue
        # Syndication / identical title
        if discovery.title_fingerprint(news.get("title")) == discovery.title_fingerprint(primary.get("title")):
            continue
        if not gate.same_core_claim(primary, news):
            continue
        # Linking must agree Same Event (not different event merge)
        try:
            la = link.analyze(strip_row(primary), evaluate)
            lb = link.analyze(strip_row(news), evaluate)
            decision = link.compare(la, lb)[0]
        except Exception:
            decision = "error"
        if decision != "Same Event":
            continue
        seconds.append({
            "row": row,
            "news": news,
            "host": host(url),
            "query": row.get("probeQuery"),
            "linkDecision": decision,
        })

    # Dedup by publisher
    out, seen_pub = [], set()
    for item in seconds:
        pk = gate.publisher_key(item["news"])
        if pk in seen_pub:
            continue
        seen_pub.add(pk)
        out.append(item)
    return {
        "query": q,
        "rawHits": len(results),
        "qualityKept": len(kept),
        "rejectSample": Counter(str(r.get("reason") or "") for r in rejected),
        "seconds": out,
    }


def simulate_layers(primary, second_news, quality_pool, top50_news):
    """
    Inject second into pre-Top50 quality pool → diversify_top50 → intoNI.
    Uses full quality pool when available (fairer than Top50+1 re-rank).
    Production floors unchanged.
    """
    primary_url = discovery.normalize_url(primary.get("url") or "")
    second_url = discovery.normalize_url(second_news.get("url") or "")
    now = datetime.now(timezone.utc)

    scored = []
    seen = set()

    def add_proxy(topic_id, title, url, source, published, snippet=""):
        url_n = discovery.normalize_url(url or "")
        if not url_n or url_n in seen:
            return
        seen.add(url_n)
        proxy = {
            "topicId": topic_id or "other",
            "title": title,
            "snippet": snippet or title or "",
            "url": url_n,
            "source": source,
            "publishedTime": published,
            "timeWindow": "today",
        }
        scored.append((discovery.prefilter_score(proxy, now=now), proxy))

    pool = quality_pool if quality_pool else []
    if pool:
        for r in pool:
            add_proxy(
                r.get("topicId"), r.get("title"), r.get("url"),
                r.get("source"), r.get("publishedTime"), r.get("snippet"),
            )
    else:
        for r in top50_news:
            add_proxy(
                r.get("subject"), r.get("title"), r.get("url"),
                r.get("source"), r.get("publishedTime"), r.get("summary"),
            )

    # Ensure primary + second present
    add_proxy(
        primary.get("subject") or primary.get("topicId"),
        primary.get("title"), primary.get("url"),
        primary.get("source"), primary.get("publishedTime"),
        primary.get("summary"),
    )
    add_proxy(
        second_news.get("subject") or second_news.get("topicId"),
        second_news.get("title"), second_news.get("url"),
        second_news.get("source"), second_news.get("publishedTime"),
        second_news.get("summary"),
    )

    scored.sort(key=lambda p: (-int(p[0]), p[1].get("url") or ""))
    top50_sim = discovery.diversify_top50(scored, limit=50, max_per_topic=10)
    top50_urls = {discovery.normalize_url(r.get("url")) for r in top50_sim}
    in_top50 = second_url in top50_urls
    primary_in_top50 = primary_url in top50_urls

    sim_news = []
    for r in top50_sim:
        n = to_news_obj(r)
        n["subject"] = r.get("topicId")
        sim_news.append(n)
    into = discovery.rank_discovery_for_ni(sim_news, limit=20)
    into_urls = {discovery.normalize_url(r.get("url")) for r in into}
    in_intoni = second_url in into_urls
    primary_in_intoni = primary_url in into_urls
    paired = primary_in_intoni and in_intoni

    if not in_top50:
        layer = "top50_diversity_drop"
    elif not in_intoni:
        layer = "intoni_diversity_drop"
    elif not primary_in_intoni:
        layer = "primary_dropped_from_intoni"
    elif paired:
        layer = "ok_paired"
    else:
        layer = "unpaired"

    return {
        "secondInTop50": in_top50,
        "secondInIntoNI": in_intoni,
        "primaryInTop50": primary_in_top50,
        "primaryInIntoNI": primary_in_intoni,
        "pairedInIntoNI": paired,
        "layer": layer,
        "qualityPoolSize": len(scored),
        "intoSubjects": dict(Counter(str(r.get("subject") or "") for r in into)),
        "intoCats": dict(Counter(cat_of(discovery, r) for r in into)),
    }


# =============================================================================
# Live collect + probe
# =============================================================================
live = {}
top50_news = []
into_live = []
quality_pool = []
live_tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2086-")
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
    quality_pool, _rej = quality_kept_from_raw(raw_rows)
    result = discovery.collect(store_root=store, provider="bing_news_rss")
    live["status"] = str(result.get("status") or "failed")
    live["normalized"] = int(result.get("normalizedCount") or 0)
    run_id = result.get("runId")
    nd = os.path.join(store, "runs", str(run_id), "normalized")
    if os.path.isdir(nd):
        for name in os.listdir(nd):
            if name.endswith(".json"):
                top50_news.append(json.load(open(os.path.join(nd, name), encoding="utf-8")))
    into_live = discovery.rank_discovery_for_ni(top50_news, limit=20)
    live["intoNI"] = len(into_live)
    live["intoCats"] = dict(Counter(cat_of(discovery, r) for r in into_live))
    live["top50Cats"] = dict(Counter(cat_of(discovery, r) for r in top50_news))
    record("B0-live", live["status"] in ("ok", "partial") and live["intoNI"] == 20, str(live))
except Exception as exc:
    record("B0-live", False, str(exc))

# Per-category probe
per = {}
into_url_set = {discovery.normalize_url(r.get("url")) for r in into_live}
for cat in FOCUS:
    primary = pick_primary(top50_news, cat, into_urls=into_url_set)
    entry = {
        "primaryFound": primary is not None,
        "primaryTitle": (primary or {}).get("title"),
        "primaryUrl": (primary or {}).get("url"),
        "primaryHost": host((primary or {}).get("url")),
        "primaryInIntoNI": bool(
            primary and any(
                discovery.normalize_url(r.get("url")) == discovery.normalize_url(primary.get("url"))
                for r in into_live
            )
        ),
    }
    if not primary:
        entry.update({
            "A_secondFound": False,
            "B_layer": "no_primary_in_top50",
            "C_corroborated": False,
            "C_corrIfPaired": False,
            "D_market": False,
            "E_brief": False,
            "UNKNOWN": True,
        })
        per[cat] = entry
        continue

    search = search_second_sources(primary, cat)
    entry["claimQuery"] = search["query"]
    entry["searchRawHits"] = search["rawHits"]
    entry["searchQualityKept"] = search["qualityKept"]
    entry["secondCandidates"] = len(search["seconds"])
    entry["secondSamples"] = [
        {
            "title": s["news"].get("title"),
            "host": s["host"],
            "query": s.get("query"),
            "link": s.get("linkDecision"),
        }
        for s in search["seconds"][:3]
    ]

    if not search["seconds"]:
        # Distinguish: hits but failed independence/claim vs no hits
        if search["rawHits"] == 0:
            layer = "no_query_hits"
        elif search["qualityKept"] == 0:
            layer = "local_filter"
        else:
            layer = "no_independent_same_claim"  # UNKNOWN — do not relax
        entry.update({
            "A_secondFound": False,
            "B_layer": layer,
            "C_corroborated": False,
            "C_corrIfPaired": False,
            "D_market": False,
            "E_brief": False,
            "UNKNOWN": True,
        })
        per[cat] = entry
        continue

    second = search["seconds"][0]
    entry["A_secondFound"] = True
    entry["secondTitle"] = second["news"].get("title")
    entry["secondHost"] = second["host"]
    entry["secondUrl"] = second["news"].get("url")

    sim = simulate_layers(primary, second["news"], quality_pool, top50_news)
    entry["sim"] = sim
    entry["B_layer"] = sim["layer"]

    # Corr if forcibly paired (gate only — does not change production intoNI)
    evt = {
        "eventId": f"evt:probe/{cat}/paired",
        "eventType": cat.replace("_", "-"),
        "subject": cat,
        "what": "probe",
    }
    # Avoid coarse-identity block
    if cat == "oil_energy":
        evt = {"eventId": "evt:macro-oil/eia/other/inventory-probe", "eventType": "macro-oil", "subject": "EIA", "what": "inventory"}
    elif cat == "geopolitics":
        evt = {"eventId": "evt:geopolitics/russia/other/sanctions-probe", "eventType": "geopolitics", "subject": "Russia", "what": "sanctions"}
    elif cat == "semiconductor":
        evt = {"eventId": "evt:semiconductor/tsmc/other/capacity-probe", "eventType": "semiconductor", "subject": "TSMC", "what": "capacity"}
    else:
        evt = {"eventId": "evt:ai-infra/nvidia/other/hbm-probe", "eventType": "ai-infrastructure", "subject": "NVIDIA", "what": "hbm"}

    meta_paired = gate.assess_evidence_promotion(evt, [strip_row(primary), strip_row(second["news"])])
    corr_if_paired = gate.normalize_evidence_confidence(meta_paired.get("evidenceConfidence")) == "corroborated"
    entry["C_corrIfPaired"] = corr_if_paired
    entry["corrReason"] = meta_paired.get("promotionReason")

    # Production-path corr only if paired in intoNI simulation
    entry["C_corroborated"] = bool(sim.get("pairedInIntoNI") and corr_if_paired)
    entry["D_market"] = False  # filled after integrate if corr
    entry["E_brief"] = False
    entry["UNKNOWN"] = not entry["A_secondFound"]
    per[cat] = entry

record(
    "B1-probe-ran",
    all(cat in per for cat in FOCUS),
    "",
)

# If any category paired+corr in simulation intoNI, run Market/Brief check
paired_corr_news = []
for cat, entry in per.items():
    if entry.get("C_corroborated") and entry.get("primaryUrl") and entry.get("secondUrl"):
        # Use intoNI sim isn't persisted; use primary+second + fixed for integrate
        p = next((r for r in top50_news if discovery.normalize_url(r.get("url")) == discovery.normalize_url(entry["primaryUrl"])), None)
        # second from entry
        if p:
            paired_corr_news.extend([strip_row(p), strip_row({
                "source": "Probe Second",
                "sourceId": "web-discovery-daily",
                "title": entry.get("secondTitle"),
                "url": entry.get("secondUrl"),
                "summary": entry.get("secondTitle"),
                "publishedTime": p.get("publishedTime"),
                "subject": p.get("subject"),
                "provenance": "discovery",
                "factConfidence": "unverified",
                "id": entry.get("secondUrl"),
            })])

compare = {"globalMarketNew": 0, "globalBriefNew": 0, "incorrectPromotion": [], "falseCorr": []}
# Always run baseline plus intoNI for regression / incorrect check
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

cmp_tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2086-cmp-")
try:
    def seed_brief(brief_root, handoff, cal_events):
        if os.path.isdir(brief_root):
            shutil.rmtree(brief_root, ignore_errors=True)
        os.makedirs(os.path.join(brief_root, "data"), exist_ok=True)
        src_ev = os.path.join(ROOT, "data", "evidence")
        if os.path.isdir(src_ev):
            shutil.copytree(src_ev, os.path.join(brief_root, "data", "evidence"))
        rid = "run-p2086"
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
        return {
            "handoff": handoff,
            "globalBrief": g_items,
            "globalMarket": g_market,
            "incorrectPromotion": incorrect,
        }

    # Forced-pair path: production intoNI + primary/second pairs that corr_if_paired
    forced = list(into_live)
    for cat, entry in per.items():
        if not entry.get("C_corrIfPaired"):
            continue
        # Ensure both in mix
        p = next((r for r in top50_news if discovery.normalize_url(r.get("url")) == discovery.normalize_url(entry.get("primaryUrl"))), None)
        if not p or not entry.get("secondUrl"):
            continue
        forced.append(strip_row(p))
        forced.append(strip_row({
            "source": "ProbeWire",
            "sourceId": "web-discovery-daily",
            "title": entry.get("secondTitle"),
            "url": entry.get("secondUrl"),
            "summary": entry.get("secondTitle"),
            "publishedTime": p.get("publishedTime"),
            "subject": {
                "oil_energy": "oil_energy_confirm",
                "geopolitics": "geopolitics_confirm",
                "semiconductor": "semiconductor_confirm",
                "ai_infrastructure": "ai_infrastructure_confirm",
            }.get(cat, p.get("subject")),
            "provenance": "discovery",
            "factConfidence": "unverified",
            "id": entry.get("secondUrl"),
        }))

    fixed_stats = run_path("fixed", fixed)
    plus_stats = run_path("plus", fixed + [strip_row(r) for r in into_live])
    forced_stats = run_path("forced", fixed + [strip_row(r) for r in forced]) if any(per[c].get("C_corrIfPaired") for c in FOCUS) else {"globalBrief": [], "globalMarket": [], "incorrectPromotion": [], "handoff": {"evaluations": [], "events": []}}

    record("C1-integrate", not fixed_stats.get("error") and not plus_stats.get("error"), "")
    record("C2-no-incorrect-prod", len(plus_stats.get("incorrectPromotion") or []) == 0, "")

    fixed_refs = {str(x.get("eventRef") or "") for x in fixed_stats.get("globalBrief") or []}
    fixed_titles = {str(x.get("title") or "") for x in fixed_stats.get("globalBrief") or []}
    fixed_mkt = {str(p.get("eventId") or "") for p in (fixed_stats.get("globalMarket") or [])}

    def new_items(stats):
        brief_new = [
            x for x in (stats.get("globalBrief") or [])
            if str(x.get("title") or "") not in fixed_titles
            and str(x.get("eventRef") or "") not in fixed_refs
        ]
        mkt_new = [
            p for p in (stats.get("globalMarket") or [])
            if str(p.get("eventId") or "") not in fixed_mkt
        ]
        return brief_new, mkt_new

    brief_new_prod, mkt_new_prod = new_items(plus_stats)
    brief_new_forced, mkt_new_forced = new_items(forced_stats)

    # Per-cat Market/Brief under forced pairing (corr_if_paired only)
    handoff_f = forced_stats.get("handoff") or {}
    events_f = {e.get("eventId"): e for e in (handoff_f.get("events") or [])}
    news_by_f = {}
    for n in handoff_f.get("news") or []:
        for key in (n.get("id"), n.get("url")):
            if key:
                news_by_f[str(key)] = n
    mkt_ids_f = {str(p.get("eventId") or "") for p in (forced_stats.get("globalMarket") or [])}
    brief_refs_f = {str(x.get("eventRef") or "") for x in (forced_stats.get("globalBrief") or [])}

    for cat, entry in per.items():
        if not entry.get("C_corrIfPaired"):
            continue
        second_url = discovery.normalize_url(entry.get("secondUrl"))
        primary_url = discovery.normalize_url(entry.get("primaryUrl"))
        hit_mkt = hit_br = False
        for evl in handoff_f.get("evaluations") or []:
            conf = gate.normalize_evidence_confidence(evl.get("evidenceConfidence"))
            if conf not in ("corroborated", "verified"):
                continue
            eid = evl.get("eventRef")
            ev = events_f.get(eid) or {}
            linked = [news_by_f.get(str(r)) for r in (ev.get("newsRefs") or []) if news_by_f.get(str(r))]
            urls = {discovery.normalize_url(r.get("url")) for r in linked if r}
            if primary_url in urls or second_url in urls:
                if any(cat_of(discovery, r) == cat for r in linked if r):
                    hit_mkt = eid in mkt_ids_f
                    hit_br = eid in brief_refs_f and eid not in fixed_refs
                    # false corr check
                    pubs = gate.independent_publisher_groups([r for r in linked if r and str(r.get("provenance")) == "discovery"])
                    if conf == "corroborated" and len(pubs) < 2:
                        compare["falseCorr"].append(eid)
                    break
        # D/E: only count if production paired OR forced-pair demonstrates landing
        if entry.get("C_corroborated"):
            entry["D_market"] = hit_mkt
            entry["E_brief"] = hit_br
        else:
            # Document forced-pair potential without claiming production Market
            entry["D_marketIfForcedPair"] = hit_mkt
            entry["E_briefIfForcedPair"] = hit_br

    compare.update({
        "globalMarketNewProd": len(mkt_new_prod),
        "globalBriefNewProd": len(brief_new_prod),
        "globalMarketNewForced": len(mkt_new_forced),
        "globalBriefNewForced": len(brief_new_forced),
        "incorrectPromotion": plus_stats.get("incorrectPromotion") or [],
        "incorrectForced": forced_stats.get("incorrectPromotion") or [],
    })
    record("C3-no-false-corr", len(compare.get("falseCorr") or []) == 0, "")
finally:
    shutil.rmtree(cmp_tmp, ignore_errors=True)
    shutil.rmtree(live_tmp, ignore_errors=True)

# Summary metrics
found_map = {c: bool(per[c].get("A_secondFound")) for c in FOCUS}
layer_map = {c: per[c].get("B_layer") for c in FOCUS}
corr_map = {c: bool(per[c].get("C_corroborated")) for c in FOCUS}
corr_if_map = {c: bool(per[c].get("C_corrIfPaired")) for c in FOCUS}
all_blocked_intoni = all(
    (not found_map[c]) or layer_map[c] == "intoni_diversity_drop"
    for c in FOCUS
    if found_map[c] or True
)
# Recommend P2-087 only if at least one second-source found AND all found ones die at intoNI
found_any = any(found_map.values())
found_layers = [layer_map[c] for c in FOCUS if found_map[c]]
recommend_087 = found_any and found_layers and all(l == "intoni_diversity_drop" for l in found_layers)

verdict = {
    "A_secondFound": found_map,
    "B_layers": layer_map,
    "C_corroboratedProduction": corr_map,
    "C_corrIfPaired": corr_if_map,
    "D_market": {c: bool(per[c].get("D_market")) for c in FOCUS},
    "E_brief": {c: bool(per[c].get("E_brief")) for c in FOCUS},
    "F_noise": {
        "incorrectPromotion": compare.get("incorrectPromotion") or [],
        "falseCorr": compare.get("falseCorr") or [],
        "incorrectForced": compare.get("incorrectForced") or [],
    },
    "G_regression": {
        "intoNI20": live.get("intoNI") == 20,
        "floorsUnchanged": dict(discovery.INTONI_CATEGORY_RESERVES).get("oil_energy") == 1,
        "noIncorrect": len(compare.get("incorrectPromotion") or []) == 0,
    },
    "H_recommendP2087SoftFloor2": recommend_087,
    "H_note": (
        "All found second-sources die at intoNI diversity (floor=1). "
        "Controlled experiment P2-087 soft floor 2 is justified — do not change floors in this ticket."
        if recommend_087
        else (
            "Not all blockers are intoNI — see B_layers; do not jump to soft floor 2 yet."
            if found_any
            else "Second-source UNKNOWN for all categories — do not relax thresholds; do not bump floors."
        )
    ),
}

metrics = {
    "A": verdict["A_secondFound"],
    "B": verdict["B_layers"],
    "C": {"production": verdict["C_corroboratedProduction"], "ifPaired": verdict["C_corrIfPaired"]},
    "D": verdict["D_market"],
    "E": verdict["E_brief"],
    "F": verdict["F_noise"],
    "G": verdict["G_regression"],
    "H": {
        "recommendSoftFloor2Experiment": verdict["H_recommendP2087SoftFloor2"],
        "note": verdict["H_note"],
    },
}

report = {
    "ok": len(fails) == 0,
    "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    "live": live,
    "perCategory": per,
    "compare": compare,
    "metrics": metrics,
    "verdict": verdict,
    "productionFloors": list(discovery.INTONI_CATEGORY_RESERVES),
}

os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)
    handle.write("\n")

print("REPORT", REPORT)
print("METRICS", json.dumps(metrics, ensure_ascii=False, indent=2))
for c in FOCUS:
    e = per.get(c) or {}
    print(
        c,
        "found=", e.get("A_secondFound"),
        "layer=", e.get("B_layer"),
        "corrProd=", e.get("C_corroborated"),
        "corrIfPair=", e.get("C_corrIfPaired"),
        "|", (e.get("primaryTitle") or "")[:50],
    )
if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)
print("P2-086 CLAIM-AWARE SECOND-SOURCE PROBE OK")
raise SystemExit(0)
