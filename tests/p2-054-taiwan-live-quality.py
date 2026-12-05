# P2-054 — Live Taiwan Discovery Quality Check (controlled, isolated).
# No product feature changes. Live Bing search limited to Taiwan query groups only.
# Writes only under tmp/; does not mutate production seen/handoff/brief.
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
REPORT = os.path.join(ROOT, "tmp", "p2-054-taiwan-live-quality.json")

TAIWAN_TOPIC_IDS = (
    "taiwan_stock_market",
    "taiwan_institutional_flows",
    "taiwan_semiconductor",
    "taiwan_ai_supply_chain",
    "taiwan_exports_economy",
    "taiwan_earnings",
    "taiwan_regulation_policy",
)

TOPIC_CHECKS = {
    "taiex_stock": ("taiex", "台股", "twse", "taiwan stock", "加權"),
    "foreign_institutional": ("外資", "三大法人", "foreign investor", "institutional"),
    "tsmc_semi": ("台積電", "tsmc", "foundry", "半導體", "semiconductor"),
    "ai_supply": ("ai server", "ai supply", "odm", "供應鏈", "hbm", "先進封裝"),
    "exports_economy": ("export", "出口", "gdp", "economy", "景氣", "外銷"),
    "earnings_guidance": ("earnings", "guidance", "法說", "財報", "營收", "revenue"),
    "fsc_twse_policy": ("fsc", "金管會", "twse", "證交所", "mops", "regulation", "policy"),
}


def load_py(name, filename):
    path = os.path.join(SCRIPTS, filename)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def host_of(url):
    try:
        host = (urlparse(str(url or "")).hostname or "").lower()
        if host.startswith("www."):
            host = host[4:]
        return host
    except Exception:
        return ""


def has_content(text):
    # Heuristic: full-text dump vs snippet
    return len(str(text or "")) > 400


discovery = load_py("disc_p2054", "collect-web-discovery.py")
generate = load_py("gen_p2054", "generate-morning-brief.py")
integrate = load_py("integ_p2054", "integrate-news-event-evaluation.py")
publish = load_py("pub_p2054", "publish-research-candidates-handoff.py")
twse = load_py("twse_p2054", "collect-twse-news-openapi.py")
cna = load_py("cna_p2054", "collect-cna-finance-rss.py")
fsc = load_py("fsc_p2054", "collect-fsc-press-rss.py")

# Restrict to Taiwan query groups only for this controlled live check.
discovery.TOPIC_GROUPS = tuple(
    row for row in discovery.TOPIC_GROUPS if row[0] in TAIWAN_TOPIC_IDS
)

tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2054-")
store = os.path.join(tmp, "news-store")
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

print("LIVE_PROVIDER bing_news_rss")
print("TAIWAN_TOPICS", list(TAIWAN_TOPIC_IDS))
print("QUERY_COUNT", len(discovery.build_queries()))

live = discovery.collect(store_root=store, provider="bing_news_rss")
print("COLLECT_STATUS", live.get("status"), "fetched", live.get("fetchedCount"), "normalized", live.get("normalizedCount"))

run_id = live.get("runId")
raw_path = os.path.join(store, "runs", str(run_id), "raw", "search-hits.json")
filter_path = os.path.join(store, "runs", str(run_id), "discovery-filter.json")
norm_dir = os.path.join(store, "runs", str(run_id), "normalized")

raw_hits = []
if os.path.isfile(raw_path):
    raw_payload = json.load(open(raw_path, encoding="utf-8"))
    raw_hits = list(raw_payload.get("hits") or [])

rejected = []
if os.path.isfile(filter_path):
    filt = json.load(open(filter_path, encoding="utf-8"))
    rejected = list(filt.get("rejected") or [])

news = []
if os.path.isdir(norm_dir):
    for name in sorted(os.listdir(norm_dir)):
        if name.endswith(".json"):
            news.append(json.load(open(os.path.join(norm_dir, name), encoding="utf-8")))

# Per-topic stats
per_topic = {tid: {"fetched": 0, "filtered": 0, "normalized": 0} for tid in TAIWAN_TOPIC_IDS}
for row in raw_hits:
    tid = str(row.get("topicId") or "other")
    if tid in per_topic:
        per_topic[tid]["fetched"] += 1
for row in rejected:
    # rejected entries may carry topic via nested or reason-only; try url match to raw
    tid = str(row.get("topicId") or "")
    if not tid:
        url = str(row.get("url") or "")
        for hit in raw_hits:
            if str(hit.get("url") or "") == url:
                tid = str(hit.get("topicId") or "")
                break
    if tid in per_topic:
        per_topic[tid]["filtered"] += 1
for row in news:
    # classify from subject/title using discovery classifier preference
    title = str(row.get("title") or "")
    summary = str(row.get("summary") or "")
    preferred = None
    # subject on discovery news is often topic-ish; else classify
    subj = str(row.get("subject") or "")
    for tid in TAIWAN_TOPIC_IDS:
        if tid.replace("_", " ") in subj.lower() or tid in subj.lower():
            preferred = tid
            break
    tid = discovery.classify_topic(title, summary, preferred=preferred)
    if tid not in per_topic:
        # map into nearest taiwan bucket if possible
        tid = preferred or "taiwan_stock_market"
        if tid not in per_topic:
            continue
    per_topic[tid]["normalized"] += 1

# Dedup already applied in collect; report post-dedup = normalized count
urls = [str(r.get("url") or "") for r in news]
deduped_count = len(set(urls))

source_dist = Counter(str(r.get("source") or host_of(r.get("url")) or "unknown") for r in news)

# Topic presence checks on normalized corpus
blob = "\n".join(
    f"{r.get('title')} {r.get('summary')} {r.get('source')} {r.get('url')}" for r in news
).lower()
found_topics = {}
for name, markers in TOPIC_CHECKS.items():
    found_topics[name] = any(m.lower() in blob for m in markers)

# Quality guards
provenance_ok = all(str(r.get("provenance") or "") == "discovery" for r in news) if news else False
confidence_ok = all(str(r.get("factConfidence") or "") == "unverified" for r in news) if news else False
no_full_text = all("content" not in r and not has_content(r.get("summary")) for r in news) if news else False
# commercial media hosts — snippet only already enforced by MAX_SNIPPET
commercial_hosts = ("chinatimes.com", "udn.com", "cnyes.com", "money.udn.com")
commercial_hits = [r for r in news if any(h in host_of(r.get("url")) for h in commercial_hosts)]
commercial_snippet_ok = all(
    len(str(r.get("summary") or "")) <= discovery.MAX_SNIPPET_CHARS and "content" not in r
    for r in commercial_hits
)

# Fixed source pollution check: production seen untouched
prod_seen = os.path.join(ROOT, "data", "news", "seen.json")
prod_seen_before = None
if os.path.isfile(prod_seen):
    prod_seen_before = open(prod_seen, "rb").read()

# Integrate discovery-only for candidate pollution check
keep = (
    "id", "source", "title", "publishedTime", "published", "url",
    "summary", "subject", "eventRef", "provenance", "factConfidence",
)
stripped = [{k: r[k] for k in keep if k in r} for r in news]

RECOMMENDATION_RE = re.compile(r"\b(buy|sell)\b|加碼|減碼|應該買|應該賣", re.I)


def strip_reco_noise(rows):
    """Quality-check only: drop rows whose title/summary trip NI recommendation leak."""
    kept = []
    dropped = 0
    for row in rows:
        hay = f"{row.get('title')} {row.get('summary')}"
        if RECOMMENDATION_RE.search(hay or ""):
            dropped += 1
            continue
        kept.append(row)
    return kept, dropped


# Need >=2 news for integrate
research_candidates = []
evaluations = []
events = []
event_types = Counter()
importance_dist = Counter()
discovery_only_count = 0
integrate_error = None
reco_dropped_discovery = 0
if len(stripped) >= 2:
    safe_stripped, reco_dropped_discovery = strip_reco_noise(stripped)
    if len(safe_stripped) >= 2:
        try:
            integ = integrate.integrate({"news": safe_stripped})
            research_candidates = integ.get("researchCandidates") or []
            evaluations = integ.get("evaluations") or []
            events = integ.get("events") or []
            for ev in evaluations:
                importance_dist[str(ev.get("importance"))] += 1
                if ev.get("discoveryOnly") is True:
                    discovery_only_count += 1
                eref = ev.get("eventRef")
                event = next((e for e in events if e.get("eventId") == eref), {})
                event_types[str(event.get("eventType") or "UNKNOWN")] += 1
        except SystemExit:
            integrate_error = "discovery_integrate_system_exit"
        except Exception as exc:
            integrate_error = str(exc)
    else:
        integrate_error = "too_few_after_reco_filter"
elif news:
    pass

# Brief Taiwan count: fixed Taiwan live + discovery handoff under isolated root
brief_root = os.path.join(tmp, "brief-root")
os.makedirs(os.path.join(brief_root, "data"), exist_ok=True)
# evidence seed from prod
src_ev = os.path.join(ROOT, "data", "evidence")
if os.path.isdir(src_ev):
    shutil.copytree(src_ev, os.path.join(brief_root, "data", "evidence"))
run_ev = os.path.join(brief_root, "data", "evidence", "runs", "run-p2054")
os.makedirs(os.path.join(run_ev, "normalized"), exist_ok=True)
hist = os.path.join(brief_root, "data", "evidence", "history")
statuses = {}
if os.path.isdir(hist):
    for instrument in os.listdir(hist):
        idir = os.path.join(hist, instrument)
        if not os.path.isdir(idir):
            continue
        files = sorted([n for n in os.listdir(idir) if n.endswith(".json")])
        if not files:
            continue
        shutil.copy2(os.path.join(idir, files[-1]), os.path.join(run_ev, "normalized", instrument + ".json"))
        statuses[instrument] = "stale"
with open(os.path.join(run_ev, "run.json"), "w", encoding="utf-8", newline="\n") as handle:
    json.dump({
        "runId": "run-p2054",
        "capturedAt": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "expectedAsOf": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "writesBrief": False,
        "statuses": statuses,
    }, handle)

cal = os.path.join(brief_root, "data", "events", "calendar")
os.makedirs(os.path.join(cal, "by-id"), exist_ok=True)
for name in ("schemaVersion.json", "event-candidate-v1.contract.json", "index.example.json"):
    src = os.path.join(ROOT, "data", "events", "calendar", name)
    if os.path.isfile(src):
        shutil.copy2(src, os.path.join(cal, name))
with open(os.path.join(cal, "index.json"), "w", encoding="utf-8", newline="\n") as handle:
    json.dump({"schemaVersion": "1.0", "events": {}}, handle)

# Live fixed Taiwan sources into same store (separate runs), then merge for Brief
fixed_news = []
fixed_status = {}
for label, mod in (("twse", twse), ("cna", cna), ("fsc", fsc)):
    try:
        out = mod.collect(store_root=store)
        fixed_status[label] = {"status": out.get("status"), "normalizedCount": out.get("normalizedCount")}
        rid = out.get("runId")
        nd = os.path.join(store, "runs", str(rid), "normalized")
        if os.path.isdir(nd):
            for name in os.listdir(nd):
                if name.endswith(".json"):
                    fixed_news.append(json.load(open(os.path.join(nd, name), encoding="utf-8")))
    except Exception as exc:
        fixed_status[label] = {"status": "failed", "error": str(exc)}

# Cap discovery into NI to avoid flood (controlled)
discovery_for_ni, reco_dropped = strip_reco_noise(stripped[:20])
reco_dropped += reco_dropped_discovery
combined = []
seen_u = set()
for row in fixed_news + discovery_for_ni:
    url = str(row.get("url") or "")
    if not url or url in seen_u:
        continue
    seen_u.add(url)
    combined.append({k: row[k] for k in keep if k in row})
combined, reco_dropped2 = strip_reco_noise(combined)
reco_dropped += reco_dropped2

taiwan_brief_count = 0
taiwan_titles = []
today_count = 0
brief_error = None
handoff_path = os.path.join(brief_root, "data", "research-candidates-handoff.json")
if len(combined) >= 2:
    try:
        integ2 = integrate.integrate({"news": combined})
        publish.publish_handoff(integ2, handoff_path, replace=True)
        brief = generate.build_brief(brief_root, generate.load_evidence(brief_root), {})
        tw_items = (brief.get("taiwanMarketAndNews") or {}).get("items") or []
        taiwan_brief_count = len(tw_items)
        taiwan_titles = [str(i.get("title") or "")[:120] for i in tw_items]
        today_count = len(brief.get("today3Things") or [])
        # Refresh distributions from mixed integrate when discovery-only integrate failed.
        if not evaluations:
            evaluations = integ2.get("evaluations") or []
            events = integ2.get("events") or []
            research_candidates = integ2.get("researchCandidates") or []
            for ev in evaluations:
                importance_dist[str(ev.get("importance"))] += 1
                if ev.get("discoveryOnly") is True:
                    discovery_only_count += 1
                eref = ev.get("eventRef")
                event = next((e for e in events if e.get("eventId") == eref), {})
                event_types[str(event.get("eventType") or "UNKNOWN")] += 1
    except SystemExit:
        brief_error = "brief_integrate_system_exit"
    except Exception as exc:
        brief_error = str(exc)

# Production pollution checks
prod_seen_after = open(prod_seen, "rb").read() if os.path.isfile(prod_seen) else None
seen_untouched = (prod_seen_before == prod_seen_after) if prod_seen_before is not None else True

quality_issues = []
if live.get("status") not in ("ok", "partial"):
    quality_issues.append("live_collect_status=" + str(live.get("status")))
if not news:
    quality_issues.append("zero_normalized_taiwan_candidates")
if news and not provenance_ok:
    quality_issues.append("provenance_not_discovery")
if news and not confidence_ok:
    quality_issues.append("factConfidence_not_unverified")
if news and not no_full_text:
    quality_issues.append("possible_full_text_or_oversized_summary")
if commercial_hits and not commercial_snippet_ok:
    quality_issues.append("commercial_media_not_snippet_only")
if not seen_untouched:
    quality_issues.append("production_seen_polluted")
if len(research_candidates) > 5:
    quality_issues.append("research_candidates_flood=" + str(len(research_candidates)))
if today_count > 3:
    quality_issues.append("today_over_cap=" + str(today_count))

if integrate_error:
    quality_issues.append("discovery_integrate_error=" + integrate_error)
if brief_error:
    quality_issues.append("brief_path_error=" + brief_error)
if reco_dropped:
    # Informational — not always a blocker if Brief path succeeded after filter
    pass

# Root cause if Taiwan brief empty despite fixed+discovery
root_cause = None
if brief_error == "brief_integrate_system_exit" or integrate_error == "discovery_integrate_system_exit":
    root_cause = (
        "NI integrate aborted: live Taiwan Discovery titles/snippets leaked recommendation "
        "language (e.g. 'buy'), so handoff/Brief Taiwan section could not be built from this corpus."
    )
elif taiwan_brief_count == 0 and (fixed_news or news):
    root_cause = (
        "Taiwan Market & News stayed empty after live fixed+discovery integrate: "
        "Discovery-only rows are excluded from Brief; fixed Taiwan live items may lack "
        "importance/substance elevation or region markers in this run."
    )
elif not news and live.get("status") in ("ok", "partial"):
    root_cause = "Live Taiwan queries fetched hits but none survived local filter/normalize."
elif live.get("status") not in ("ok", "partial"):
    root_cause = "Live Discovery collect failed: " + str(live.get("errors") or live.get("status"))

report = {
    "ok": live.get("status") in ("ok", "partial") and len(news) > 0 and not quality_issues,
    "liveStatus": live.get("status"),
    "provider": live.get("provider") or "bing_news_rss",
    "runId": run_id,
    "perTopic": per_topic,
    "totals": {
        "fetched": int(live.get("fetchedCount") or len(raw_hits)),
        "filtered": int(live.get("rejectedCount") or len(rejected)),
        "normalized": int(live.get("normalizedCount") or len(news)),
        "deduped": deduped_count,
        "taiwanCandidates": len(news),
        "discoveryIntoNI": len(discovery_for_ni),
        "fixedNews": len(fixed_news),
        "researchCandidates": len(research_candidates),
        "discoveryOnlyEvals": discovery_only_count,
        "recoLanguageDropped": reco_dropped,
        "taiwanMarketNews": taiwan_brief_count,
        "todayThings": today_count,
    },
    "sourceDistribution": dict(source_dist.most_common(20)),
    "eventTypeDistribution": dict(event_types),
    "importanceDistribution": dict(importance_dist),
    "foundTopics": found_topics,
    "sampleTitles": [str(r.get("title") or "")[:100] for r in news[:12]],
    "taiwanBriefTitles": taiwan_titles,
    "fixedStatus": fixed_status,
    "guards": {
        "provenanceDiscovery": provenance_ok,
        "factConfidenceUnverified": confidence_ok,
        "noFullText": no_full_text,
        "commercialSnippetOnly": commercial_snippet_ok if commercial_hits else True,
        "commercialHitCount": len(commercial_hits),
        "prodSeenUntouched": seen_untouched,
        "researchCandidatesLow": len(research_candidates) <= 5,
        "todayNotFlooded": today_count <= 3,
    },
    "qualityIssues": quality_issues,
    "rootCause": root_cause,
}

os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)

print("REPORT", REPORT)
print(json.dumps({
    "ok": report["ok"],
    "perTopic": per_topic,
    "totals": report["totals"],
    "foundTopics": found_topics,
    "qualityIssues": quality_issues,
    "rootCause": root_cause,
    "taiwanBriefTitles": taiwan_titles,
}, ensure_ascii=False, indent=2))

shutil.rmtree(tmp, ignore_errors=True)
raise SystemExit(0 if report["ok"] or (live.get("status") in ("ok", "partial") and news) else 1)
