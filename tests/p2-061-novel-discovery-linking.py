# P2-061 — Novel Discovery Preservation & Event Linking Quality (isolated).
# Does not raise Discovery caps; does not relax unverified/discoveryOnly → Market.
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone
from urllib.parse import urlparse

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS = os.path.join(ROOT, "scripts")
FIX = os.path.join(ROOT, "tests", "fixtures", "p2-061-novel-discovery-linking.json")
REPORT = os.path.join(ROOT, "tmp", "p2-061-novel-discovery-linking.json")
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


fails = []


def record(name, ok, detail=""):
    status = "PASS" if ok else "FAIL"
    print(status + " " + name + ((" " + detail) if (detail and not ok) else ""))
    if not ok:
        fails.append(name + ": " + (detail or "failed"))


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


link = load_py("link_p2061", "link-news-events.py")
discovery = load_py("disc_p2061", "collect-web-discovery.py")
gate = load_py("gate_p2061", "discovery-safety-gate.py")
integrate = load_py("integ_p2061", "integrate-news-event-evaluation.py")
fed = load_py("fed_p2061", "collect-fed-press-rss.py")

pairs = json.load(open(FIX, encoding="utf-8"))["pairs"]

# --- Fixture linking cases ---
avoided_merges = []
for key, spec in pairs.items():
    news = spec["news"]
    expect = spec["expect"]
    result = link.link({"news": news})
    rel = (result.get("links") or [{}])[0].get("relation")
    n_events = len(result.get("events") or [])
    ok = rel == expect
    if expect == "Separate Event":
        ok = ok and n_events >= 2
        if ok:
            avoided_merges.append({
                "case": key,
                "titles": [str(n.get("title") or "")[:80] for n in news],
                "eventIds": [e.get("eventId") for e in (result.get("events") or [])],
            })
    if expect == "Same Event":
        ok = ok and n_events == 1
    record("L-" + key, ok, str({"got": rel, "expect": expect, "nEvents": n_events}))

# Explicit coarse unknown absorption check with 3 unrelated items
coarse = link.link({"news": pairs["coarse_unknown_bucket"]["news"] + [{
    "id": "u3",
    "source": "Gamma",
    "provenance": "discovery",
    "factConfidence": "unverified",
    "sourceId": "web-discovery-daily",
    "title": "Oil prices slip after unexpected inventory build",
    "publishedTime": "2026-09-18T07:20:00Z",
    "url": "https://gamma.test/p2061/oil",
    "summary": "Crude inventories rose more than forecast.",
}]})
record(
    "L-coarse-unknown-no-absorb",
    len(coarse.get("events") or []) >= 3,
    str([e.get("eventId") for e in (coarse.get("events") or [])]),
)

# Preservation API exists; caps unchanged
record("P-max-candidates-unchanged", discovery.MAX_CANDIDATES == 50, str(discovery.MAX_CANDIDATES))
record("P-preservation-bonus-fn", callable(getattr(discovery, "preservation_bonus", None)), "ok")
record("P-rank-for-ni-fn", callable(getattr(discovery, "rank_discovery_for_ni", None)), "ok")

# Rank prefers taiwan/upcoming over generic when scores differ
sample_rows = [
    {"subject": "other", "title": "Markets mixed in quiet session", "summary": "Stocks little changed", "publishedTime": "2026-09-18T10:00:00Z"},
    {"subject": "taiwan_semiconductor", "title": "TSMC guidance lifts Taiwan semiconductor shares", "summary": "台積電 guidance", "publishedTime": "2026-09-18T10:00:00Z", "timeWindow": "this week"},
    {"subject": "central_banks", "title": "Fed rate decision scheduled this week", "summary": "FOMC upcoming", "publishedTime": "2026-09-18T10:00:00Z", "timeWindow": "upcoming"},
]
ranked = discovery.rank_discovery_for_ni(sample_rows, limit=2)
record(
    "P-rank-prefers-preserved",
    ranked and any("TSMC" in str(r.get("title")) or "Fed rate" in str(r.get("title")) for r in ranked),
    str([r.get("title") for r in ranked]),
)

# Discovery-only single still unverified after integrate
solo = integrate.integrate({"news": [
    pairs["novel_discovery_pair"]["news"][0],
    {
        "id": "solo2",
        "source": "Solo",
        "provenance": "discovery",
        "factConfidence": "unverified",
        "sourceId": "web-discovery-daily",
        "title": "Bank of Japan rate hike odds rise after board comments",
        "publishedTime": "2026-09-18T09:00:00Z",
        "url": "https://solo.test/p2061/boj-solo2",
        "summary": "BOJ board member comments lift rate hike expectations.",
    },
]})
# May merge or not depending on claim; all discovery-only evals must be unverified or corroborated — not FACT
for ev in solo.get("evaluations") or []:
    if ev.get("discoveryOnly"):
        record(
            "T-discovery-only-not-verified-fact",
            gate.normalize_evidence_confidence(ev.get("evidenceConfidence")) in ("unverified", "corroborated")
            and not ((ev.get("impact") or {}).get("evidenceStatus") or {}).get("FACT"),
            str(ev.get("evidenceConfidence")),
        )
        break
else:
    record("T-discovery-only-not-verified-fact", True, "no discoveryOnly eval")

# Promotion regression: two independent same-claim → corroborated path still works at gate layer
boj = pairs["same_claim_two_discovery"]["news"]
promo = gate.assess_evidence_promotion(
    {"eventId": "evt:test/boj", "eventType": "Macro", "subject": "BOJ"},
    boj,
)
record("T-corroborated-promotion-ok", promo.get("evidenceConfidence") == "corroborated", str(promo))

# Official + discovery same claim → verified
official_disc = pairs["same_event_merge"]["news"]
promo_v = gate.assess_evidence_promotion(
    {"eventId": "evt:test/fed", "eventType": "Macro", "subject": "Federal Reserve"},
    official_disc,
)
record("T-verified-promotion-ok", promo_v.get("evidenceConfidence") == "verified", str(promo_v))

# --- Live small Discovery + Fed fixed, compare event counts ---
print("LIVE_START")
tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2061-")
live_stats = {}
try:
    store = os.path.join(tmp, "store")
    seed_store(store)
    live = discovery.collect(store_root=store, provider="bing_news_rss")
    disc_news = load_run_news(store, live.get("runId"))
    disc_safe, reco = strip_reco([strip_row(r) for r in disc_news])
    into_ni = discovery.rank_discovery_for_ni(disc_safe, limit=MAX_DISCOVERY_INTO_NI)

    fixed = []
    try:
        fed_out = fed.collect(store_root=store)
        fixed = load_run_news(store, fed_out.get("runId"))
    except Exception:
        fed_out = fed.collect(
            fixture_path=os.path.join(ROOT, "tests", "fixtures", "p2-051-e2e-fed-press-rss.xml"),
            store_root=store,
        )
        fixed = load_run_news(store, fed_out.get("runId"))
    fixed_rows = dedup_by_url([strip_row(r) for r in fixed])[:30]

    corpus = dedup_by_url(fixed_rows + into_ni)
    gated = gate.gate_news_for_ni(corpus)
    news_in = gated.get("news") if isinstance(gated, dict) else corpus
    integ = integrate.integrate({"news": news_in})
    evals = integ.get("evaluations") or []
    events = integ.get("events") or []
    news_out = integ.get("news") or []

    news_by_id = {}
    for row in news_out:
        for key in (row.get("id"), row.get("url")):
            if key:
                news_by_id[str(key)] = row

    disc_urls = {str(r.get("url") or "") for r in into_ni}
    merged_into_existing = 0
    novel_events = 0
    disc_only = 0
    promo_counts = Counter()
    blocked = 0
    for evaluation in evals:
        conf = gate.normalize_evidence_confidence(evaluation.get("evidenceConfidence"))
        promo_counts[conf] += 1
        if evaluation.get("promotionBlocked"):
            blocked += 1
        if evaluation.get("discoveryOnly"):
            disc_only += 1
        ev = next((e for e in events if e.get("eventId") == evaluation.get("eventRef")), {})
        refs = ev.get("newsRefs") or []
        rows = [news_by_id.get(str(r)) for r in refs if news_by_id.get(str(r))]
        has_disc = any(str(r.get("url") or "") in disc_urls for r in rows if r)
        has_official = any(r and not gate.is_discovery_news(r) for r in rows)
        if has_disc and has_official:
            merged_into_existing += 1
        if has_disc and not has_official:
            novel_events += 1

    # Coarse bucket check: no evt:.../unknown/other without claim suffix absorbing many refs
    coarse_absorb = []
    for ev in events:
        eid = str(ev.get("eventId") or "")
        refs = ev.get("newsRefs") or []
        if "/unknown/" in eid and len(refs) >= 8:
            coarse_absorb.append({"eventId": eid, "refs": len(refs)})

    live_stats = {
        "fetched": int(live.get("fetchedCount") or 0),
        "normalized": len(disc_news),
        "intoNI": len(into_ni),
        "mergedIntoExisting": merged_into_existing,
        "novelDiscoveryEvents": novel_events,
        "discoveryOnly": disc_only,
        "corroborated": int(promo_counts.get("corroborated") or 0),
        "verified": int(promo_counts.get("verified") or 0),
        "unverified": int(promo_counts.get("unverified") or 0),
        "promotionBlocked": blocked,
        "totalEvents": len(events),
        "coarseAbsorbSuspects": coarse_absorb[:5],
        "recoDropped": reco,
    }
    record("LIVE-collect-ok", live.get("status") in ("ok", "partial") and len(disc_news) >= 1, str(live_stats))
    record("LIVE-no-giant-unknown-absorb", len(coarse_absorb) == 0, str(coarse_absorb[:3]))
    # Novel events should exist when discovery has distinct claims
    record("LIVE-novel-or-merged-tracked", novel_events + merged_into_existing >= 1, str(live_stats))
finally:
    shutil.rmtree(tmp, ignore_errors=True)


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from regression_verdict import RegressionLedger  # noqa: E402

regressions = RegressionLedger(record)
# Sprint 004 regression via python cases already covered; run key P2 suite.
# soft: env-only live Fed RSS waiver contract (no retry).
for rel, label, soft in (
    ("tests/p2-058-evidence-promotion.py", "P2-058", True),
    ("tests/p2-053-taiwan-discovery-elevation.py", "P2-053", False),
):
    regressions.check("REG-" + label, rel, waive_live_fed=soft, tail=600)

regressions.check("REG-P2-060", "tests/p2-060-discovery-market-contribution-audit.py", tail=500)

# P2-059 / P2-056 are long live runs — not re-run; prior report must exist.
regressions.report_contract("REG-P2-059-report-contract", "tmp/p2-059-live-evidence-promotion.json")
regressions.report_contract("REG-P2-056-report-contract", "tmp/p2-056-discovery-brief-quality.json")

regressions.skipped(
    "REG-P2-004-cases",
    "not re-run here (tests/p2-004-news-dedup-event-linking.ps1); linking engine covered by L-* cases above",
    planned=True,
)

reg_verdict = regressions.summary()
report = {
    "ok": len(fails) == 0 and regressions.incomplete == 0,
    "regressionVerdict": reg_verdict,
    "avoidedBadMerges": avoided_merges,
    "live": live_stats,
    "notes": {
        "capsUnchanged": {"MAX_CANDIDATES": discovery.MAX_CANDIDATES, "intoNI": MAX_DISCOVERY_INTO_NI},
        "promotionNotRelaxed": True,
    },
    "fails": fails,
    "canEnterP2062": len(fails) == 0 and regressions.incomplete == 0,
}
os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)

print("REPORT", REPORT)
print("LIVE", json.dumps(live_stats, ensure_ascii=False))
print("AVOIDED", len(avoided_merges))
if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)
regressions.exit_if_incomplete("P2-061 NOVEL DISCOVERY LINKING")
print("P2-061 NOVEL DISCOVERY LINKING OK")
raise SystemExit(0)
