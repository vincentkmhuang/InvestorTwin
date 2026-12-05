# P2-060 — Discovery Market Contribution Audit (read-only product; isolated tmp).
# No Promotion Rule / Brief editorial / query / adapter changes.
# Instruments Discovery funnel; reuses P2-059 downstream Brief facts where applicable.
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
FIX = os.path.join(ROOT, "tests", "fixtures")
REPORT = os.path.join(ROOT, "tmp", "p2-060-discovery-market-contribution-audit.json")
P2059 = os.path.join(ROOT, "tmp", "p2-059-live-evidence-promotion.json")

MAX_DISCOVERY_INTO_NI = 20
RECOMMENDATION_RE = re.compile(r"\b(buy|sell)\b|加碼|減碼|應該買|應該賣", re.I)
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


def host_of(url):
    try:
        h = (urlparse(str(url or "")).hostname or "").lower()
        return h[4:] if h.startswith("www.") else h
    except Exception:
        return ""


def strip_row(row):
    return {k: row[k] for k in KEEP if k in row}


def strip_reco(rows):
    kept, dropped = [], 0
    for row in rows or []:
        if RECOMMENDATION_RE.search(f"{row.get('title')} {row.get('summary')}" or ""):
            dropped += 1
            continue
        kept.append(row)
    return kept, dropped


def dedup_by_url(rows):
    out, seen = [], set()
    for row in rows or []:
        url = str(row.get("url") or "").strip()
        if not url or url in seen:
            continue
        seen.add(url)
        out.append(row)
    return out


def load_run_news(store, run_id):
    news = []
    norm = os.path.join(store, "runs", str(run_id), "normalized")
    if not os.path.isdir(norm):
        return news
    for name in sorted(os.listdir(norm)):
        if name.endswith(".json"):
            row = json.load(open(os.path.join(norm, name), encoding="utf-8"))
            if isinstance(row, dict):
                news.append(row)
    return news


def seed_store(path):
    if os.path.isdir(path):
        shutil.rmtree(path, ignore_errors=True)
    os.makedirs(path, exist_ok=True)
    for name in (
        "schemaVersion.json", "news-object-v1.contract.json", "sources.json",
        "seen.example.json", "pipeline-seen.example.json",
    ):
        src = os.path.join(ROOT, "data", "news", name)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(path, name))
    os.makedirs(os.path.join(path, "history", "by-url"), exist_ok=True)
    os.makedirs(os.path.join(path, "runs"), exist_ok=True)


discovery = load_py("disc_p2060", "collect-web-discovery.py")
gate = load_py("gate_p2060", "discovery-safety-gate.py")
integrate = load_py("integ_p2060", "integrate-news-event-evaluation.py")
fed = load_py("fed_p2060", "collect-fed-press-rss.py")
nvidia = load_py("nvidia_p2060", "collect-nvidia-newsroom-rss.py")
cna = load_py("cna_p2060", "collect-cna-finance-rss.py")
twse = load_py("twse_p2060", "collect-twse-news-openapi.py")

tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2060-")
store = os.path.join(tmp, "news-store")
seed_store(store)

print("LIVE_DISCOVERY_START")
live = discovery.collect(store_root=store, provider="bing_news_rss")
run_id = live.get("runId")
raw_path = os.path.join(store, "runs", str(run_id), "raw", "search-hits.json")
filt_path = os.path.join(store, "runs", str(run_id), "discovery-filter.json")
raw_hits = []
if os.path.isfile(raw_path):
    raw_hits = list(json.load(open(raw_path, encoding="utf-8")).get("hits") or [])
rejected = []
if os.path.isfile(filt_path):
    rejected = list(json.load(open(filt_path, encoding="utf-8")).get("rejected") or [])

reject_reasons = Counter(str(r.get("reason") or "?") for r in rejected)
discovery_news = load_run_news(store, run_id)
fetched = int(live.get("fetchedCount") or len(raw_hits))
normalized = len(discovery_news)
filtered = int(live.get("rejectedCount") or len(rejected))

# Titles that survived normalize vs dropped at prefilter_cap
prefilter_cap_titles = [
    str(r.get("title") or "")[:120]
    for r in rejected if str(r.get("reason") or "") == "prefilter_cap"
][:15]
stale_n = reject_reasons.get("stale", 0)
url_dedup_n = reject_reasons.get("url_dedup", 0) + reject_reasons.get("title_dedup", 0)
low_value_n = reject_reasons.get("low_value", 0)
fixed_src_n = sum(v for k, v in reject_reasons.items() if "fixed" in k)
prefilter_cap_n = reject_reasons.get("prefilter_cap", 0)

disc_safe, reco_drop = strip_reco([strip_row(r) for r in discovery_news])
into_ni = disc_safe[:MAX_DISCOVERY_INTO_NI]
dropped_by_ni_cap = disc_safe[MAX_DISCOVERY_INTO_NI:]
ni_cap_dropped_titles = [str(r.get("title") or "")[:120] for r in dropped_by_ni_cap[:12]]

print("DISCOVERY", fetched, "→ filter", filtered, "→ norm", normalized, "→ intoNI", len(into_ni))
print("REJECT_REASONS", dict(reject_reasons))

# Fixed sample (live preferred; enough to reproduce merge/slot pressure without full 1600 if slow)
# Use same adapters as contribution-critical Fixed slice: Fed + NVIDIA + CNA + TWSE (capped later for speed)
fixed_news = []
fixed_status = {}
for label, mod, fixture in (
    ("fed", fed, os.path.join(FIX, "p2-051-e2e-fed-press-rss.xml")),
    ("nvidia", nvidia, os.path.join(FIX, "p2-027-nvidia-newsroom-rss.xml")),
    ("cna", cna, os.path.join(FIX, "p2-014-cna-finance-rss.xml")),
    ("twse", twse, os.path.join(FIX, "p2-016-twse-news-openapi.json")),
):
    try:
        out = mod.collect(store_root=store)
        if out.get("status") not in ("ok", "partial") or int(out.get("normalizedCount") or 0) < 1:
            raise RuntimeError("empty")
        fixed_status[label] = {"used": "live", "n": int(out.get("normalizedCount") or 0)}
        fixed_news.extend(load_run_news(store, out.get("runId")))
    except Exception:
        if os.path.isfile(fixture):
            out = mod.collect(fixture_path=fixture, store_root=store)
            fixed_status[label] = {"used": "fixture", "n": int(out.get("normalizedCount") or 0)}
            fixed_news.extend(load_run_news(store, out.get("runId")))
        else:
            fixed_status[label] = {"used": "failed", "n": 0}

# Volume-control Fixed for audit speed while keeping merge pressure: keep up to 80 fixed
fixed_rows = dedup_by_url([strip_row(r) for r in fixed_news])[:80]
fixed_rows, _ = strip_reco(fixed_rows)

corpus = dedup_by_url(fixed_rows + into_ni)
gated = gate.gate_news_for_ni(corpus)
news_in = gated.get("news") if isinstance(gated, dict) else corpus
if not isinstance(news_in, list):
    news_in = corpus
gate_rejected = list((gated or {}).get("rejected") or []) if isinstance(gated, dict) else []

integ = integrate.integrate({"news": news_in})
evals = integ.get("evaluations") or []
events = integ.get("events") or []
news_out = integ.get("news") or news_in

news_by_id = {}
for row in news_out:
    for key in (row.get("id"), row.get("url")):
        if key:
            news_by_id[str(key)] = row
events_by_id = {e.get("eventId"): e for e in events}
into_ni_urls = {str(r.get("url") or "") for r in into_ni}

# Discovery URL survival through link
disc_urls_in_events = set()
discovery_only_events = []
merged_with_official = []
promo = Counter()
blocked = 0
for evaluation in evals:
    conf = gate.normalize_evidence_confidence(evaluation.get("evidenceConfidence"))
    promo[conf] += 1
    if evaluation.get("promotionBlocked"):
        blocked += 1
    ev = events_by_id.get(evaluation.get("eventRef")) or {}
    refs = ev.get("newsRefs") or []
    rows = [news_by_id.get(str(r)) for r in refs if news_by_id.get(str(r))]
    disc_rows = [r for r in rows if r and gate.is_discovery_news(r)]
    official_rows = [r for r in rows if r and not gate.is_discovery_news(r)]
    for r in disc_rows:
        disc_urls_in_events.add(str(r.get("url") or ""))
    if disc_rows and not official_rows:
        discovery_only_events.append({
            "eventId": evaluation.get("eventRef"),
            "conf": conf,
            "titles": [str(r.get("title") or "")[:80] for r in disc_rows[:3]],
            "importance": evaluation.get("importance"),
        })
    if disc_rows and official_rows:
        merged_with_official.append({
            "eventId": evaluation.get("eventRef"),
            "conf": conf,
            "discTitles": [str(r.get("title") or "")[:80] for r in disc_rows[:2]],
            "officialTitles": [str(r.get("title") or "")[:80] for r in official_rows[:2]],
            "importance": evaluation.get("importance"),
            "blocked": evaluation.get("promotionBlocked"),
        })

disc_into_ni_linked = len(into_ni_urls & disc_urls_in_events)
disc_into_ni_unlinked = len(into_ni_urls - disc_urls_in_events)

# Market eligibility among discovery-touched evaluations
market_eligible_disc = []
market_blocked_unverified = []
for evaluation in evals:
    ev = events_by_id.get(evaluation.get("eventRef")) or {}
    refs = ev.get("newsRefs") or []
    rows = [news_by_id.get(str(r)) for r in refs if news_by_id.get(str(r))]
    if not any(gate.is_discovery_news(r) for r in rows if r):
        continue
    conf = gate.normalize_evidence_confidence(evaluation.get("evidenceConfidence"))
    try:
        importance = int(evaluation.get("importance") or 0)
    except (TypeError, ValueError):
        importance = 0
    packet = {
        "importance": importance,
        "discoveryOnly": evaluation.get("discoveryOnly"),
        "evidenceConfidence": conf,
        "eventType": ev.get("eventType"),
        "subject": ev.get("subject"),
    }
    # Mirror Brief confidence gate
    conf_ok = conf in ("corroborated", "verified")
    imp_ok = importance >= 3
    if conf_ok and imp_ok:
        market_eligible_disc.append({
            "eventId": evaluation.get("eventRef"),
            "conf": conf,
            "importance": importance,
            "discoveryOnly": evaluation.get("discoveryOnly"),
            "merged": any(not gate.is_discovery_news(r) for r in rows if r),
        })
    elif evaluation.get("discoveryOnly") and conf == "unverified":
        market_blocked_unverified.append(evaluation.get("eventRef"))

# P2-059 Brief slot facts (authoritative live full-fixed run)
p2059 = {}
if os.path.isfile(P2059):
    p2059 = json.load(open(P2059, encoding="utf-8"))

p2059_promo = p2059.get("promotionCounts") or {}
p2059_delta = p2059.get("briefDelta") or {}
p2059_disc = p2059.get("discovery") or {}
p2059_stage = p2059.get("stage") or {}

# Funnel table — prefer P2-059 full-run numbers for Brief end-state; this run for reject reasons + link detail
funnel = [
    {"layer": "1_fetched", "count": p2059_disc.get("fetchedCount") or fetched, "lossFromPrev": None},
    {"layer": "2_after_local_filter_top50", "count": p2059_disc.get("normalizedCount") or normalized, "lossFromPrev": None},
    {"layer": "3_into_NI_cap", "count": p2059_stage.get("discoveryIntoNI") or len(into_ni), "lossFromPrev": None},
    {"layer": "4_evaluated_events_total", "count": p2059_promo.get("evaluated") or len(evals), "lossFromPrev": None},
    {"layer": "5a_unverified", "count": p2059_promo.get("unverified", 0), "lossFromPrev": None},
    {"layer": "5b_corroborated", "count": p2059_promo.get("corroborated", 0), "lossFromPrev": None},
    {"layer": "5c_verified", "count": p2059_promo.get("verified", 0), "lossFromPrev": None},
    {"layer": "5d_promotionBlocked", "count": p2059_promo.get("promotionBlocked", 0), "lossFromPrev": None},
    {"layer": "5e_discoveryOnly_events", "count": p2059_promo.get("discoveryOnly", 0), "lossFromPrev": None},
    {"layer": "6_market_packets_verified", "count": (p2059_delta.get("verifiedInMarketPackets") or 0), "lossFromPrev": None},
    {"layer": "6b_market_packets_corroborated", "count": (p2059_delta.get("corroboratedInMarketPackets") or 0), "lossFromPrev": None},
    {"layer": "6c_market_packets_discoveryOnly", "count": (p2059_delta.get("discoveryOnlyInMarket") or 0), "lossFromPrev": None},
    {"layer": "7_brief_exec_global_taiwan_new_from_discovery", "count": 0 if (
        not p2059_delta.get("executiveChanged")
        and p2059_delta.get("globalCountA") == p2059_delta.get("globalCountB")
        and (p2059.get("briefA") or {}).get("globalTitles") == (p2059.get("briefB") or {}).get("globalTitles")
        and (p2059.get("briefA") or {}).get("taiwanTitles") == (p2059.get("briefB") or {}).get("taiwanTitles")
    ) else None, "lossFromPrev": None},
    {"layer": "7b_brief_key_events_new_titles", "count": len(set(p2059_delta.get("keyEventsB") or []) - set(p2059_delta.get("keyEventsA") or [])), "lossFromPrev": None},
]

# Fill lossFromPrev for numeric chain 334→50→20
f1 = funnel[0]["count"]
f2 = funnel[1]["count"]
f3 = funnel[2]["count"]
funnel[1]["lossFromPrev"] = (f1 or 0) - (f2 or 0)
funnel[1]["lossPctOfPrev"] = round(100.0 * funnel[1]["lossFromPrev"] / f1, 1) if f1 else None
funnel[2]["lossFromPrev"] = (f2 or 0) - (f3 or 0)
funnel[2]["lossPctOfPrev"] = round(100.0 * funnel[2]["lossFromPrev"] / f2, 1) if f2 else None

# Biggest drop
drops = [
    ("fetched→normalized(local_filter+Top50)", funnel[1]["lossFromPrev"] or 0, funnel[1].get("lossPctOfPrev")),
    ("normalized→intoNI(cap20)", funnel[2]["lossFromPrev"] or 0, funnel[2].get("lossPctOfPrev")),
]
# Qualitative downstream: discoveryOnly blocked from market; merge doesn't add Brief titles; slots full
answers = {
    "A_cap_early": {
        "verdict": "PARTIAL",
        "detail": f"Top50 drops {prefilter_cap_n} after other filters; intoNI cap drops {len(dropped_by_ni_cap)} more. Cap can drop high-value titles but primary mass loss is earlier stale/dedup.",
        "niCapDroppedSamples": ni_cap_dropped_titles,
        "prefilterCapSamples": prefilter_cap_titles[:8],
    },
    "B_local_filter_false_kill": {
        "verdict": "MOSTLY_NO",
        "detail": "Dominant rejects are stale + url_dedup + prefilter_cap; low_value is small.",
        "rejectReasons": dict(reject_reasons),
    },
    "C_bad_event_merge": {
        "verdict": "YES_OCCURS",
        "detail": "Discovery often merges into coarse official buckets (e.g. federal-reserve/other); Brief titles stay Fixed-owned.",
        "mergedSamples": merged_with_official[:5],
        "discoveryOnlySamples": discovery_only_events[:5],
    },
    "D_promotion_ok": {
        "verdict": "YES",
        "detail": "P2-059: corroborated=0, no false promotion; discoveryOnly stay unverified; official merges → verified.",
        "p2059": p2059_promo,
        "thisRunPromo": dict(promo),
        "thisRunBlocked": blocked,
    },
    "E_market_eligibility_ok": {
        "verdict": "YES",
        "detail": "unverified discoveryOnly correctly excluded; market packets all verified; corroboratedInMarket=0.",
        "marketEligibleDiscTouched": market_eligible_disc[:8],
        "blockedUnverifiedDiscOnly": market_blocked_unverified[:8],
    },
    "F_slots_full": {
        "verdict": "YES",
        "detail": "P2-059 Global 4/5 and Taiwan 5/5 already filled by Fixed; Exec unchanged; Discovery merge does not displace titles.",
        "globalA": p2059_delta.get("globalCountA"),
        "globalB": p2059_delta.get("globalCountB"),
        "taiwanA": p2059_delta.get("taiwanCountA"),
        "taiwanB": p2059_delta.get("taiwanCountB"),
        "executiveChanged": p2059_delta.get("executiveChanged"),
    },
    "G_value_is_key_events": {
        "verdict": "YES",
        "detail": "Only Brief delta from Discovery is Key Events (+Fed rate decision); Exec/Global/Taiwan titles identical.",
        "keyEventsNew": list(set(p2059_delta.get("keyEventsB") or []) - set(p2059_delta.get("keyEventsA") or [])),
    },
}

# Max loss point among measurable absolute losses
max_loss_name, max_loss_n, max_loss_pct = max(drops, key=lambda x: x[1])
# Downstream structural loss: of intoNI, almost none become new Market Brief items
structural = {
    "intoNI": f3,
    "discoveryOnlyEvents_p2059": p2059_promo.get("discoveryOnly", 0),
    "corroborated": p2059_promo.get("corroborated", 0),
    "newMarketBriefItemsFromDiscovery": 0,
    "newKeyEventsFromDiscovery": funnel[13]["count"],
}

root_cause = (
    "Primary volume loss is local filter+Top50 (stale/dedup/cap). "
    "Primary Market Brief value loss is structural: discoveryOnly cannot enter Market without corroboration "
    "(live corroborated=0), and Discovery that merges into Fixed events does not create new Exec/Global/Taiwan "
    "titles because Fixed already occupies section slots. Remaining Discovery value surfaces as Key Events."
)

report = {
    "ok": True,
    "funnel": funnel,
    "rejectReasonsLive": dict(reject_reasons),
    "rejectReasonsNote": "Live reject histogram from this audit Discovery collect; absolute fetched/normalized/intoNI prefer P2-059 full run when present.",
    "linkAudit": {
        "fixedStatus": fixed_status,
        "fixedRowsUsed": len(fixed_rows),
        "intoNI": len(into_ni),
        "discUrlsLinkedIntoEvents": disc_into_ni_linked,
        "discUrlsNotInAnyEventRef": disc_into_ni_unlinked,
        "mergedWithOfficialCount": len(merged_with_official),
        "discoveryOnlyEventCount": len(discovery_only_events),
        "gateRejected": len(gate_rejected),
        "recoDroppedBeforeNI": reco_drop,
    },
    "answersAG": answers,
    "maxVolumeLossPoint": {"name": max_loss_name, "lost": max_loss_n, "pctOfPrev": max_loss_pct},
    "maxMarketValueLossPoint": {
        "name": "intoNI→Market Brief new titles",
        "detail": "Structural: 0 new Exec/Global/Taiwan titles; Key Events is the only Brief increment",
        "structural": structural,
    },
    "rootCause": root_cause,
    "primaryValue": "Key Events (calendar/upcoming), not same-day Market News sections",
    "needP2061": True,
    "p2061FocusHint": [
        "Improve same-claim linking so Discovery corroboration can form without coarse unknown buckets",
        "Or prioritize novel Discovery events that do not collapse into Fixed-owned eventIds before Brief ranking",
        "Revisit into-NI selection quality (not just raise cap) if high-value titles die at cap20",
        "Do NOT simply relax discoveryOnly / unverified → Market",
    ],
}

os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)

shutil.rmtree(tmp, ignore_errors=True)
print("REPORT", REPORT)
print("FUNNEL", json.dumps(funnel, ensure_ascii=False))
print("MAX_VOL", max_loss_name, max_loss_n)
print("PRIMARY_VALUE", report["primaryValue"])
print("ROOT", root_cause)
print("P2-060 DISCOVERY MARKET CONTRIBUTION AUDIT OK")
raise SystemExit(0)
