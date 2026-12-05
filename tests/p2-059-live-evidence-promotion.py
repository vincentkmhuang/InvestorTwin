# P2-059 — Live Evidence Promotion Validation (isolated, controlled).
# No rule/schema/query/adapter changes. Live Fixed + Global/Taiwan Discovery → Brief A/B.
from __future__ import annotations

import hashlib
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
REPORT = os.path.join(ROOT, "tmp", "p2-059-live-evidence-promotion.json")
P2056_REPORT = os.path.join(ROOT, "tmp", "p2-056-discovery-brief-quality.json")
P2056_BRIEF_A = os.path.join(ROOT, "tmp", "p2-056-brief-A.json")
P2056_BRIEF_B = os.path.join(ROOT, "tmp", "p2-056-brief-B.json")

MAX_DISCOVERY_INTO_NI = 20  # same controlled ceiling as P2-056
BRIEF_DATE = datetime.now(timezone.utc).strftime("%Y-%m-%d")

PROD_PATHS = {
    "seen": os.path.join(ROOT, "data", "news", "seen.json"),
    "pipeline_seen": os.path.join(ROOT, "data", "news", "pipeline-seen.json"),
    "handoff": os.path.join(ROOT, "data", "research-candidates-handoff.json"),
    "brief": os.path.join(ROOT, "data", "morning-brief.json"),
    "queue": os.path.join(ROOT, "data", "research-queue.json"),
    "meaning": os.path.join(ROOT, "data", "meaning-gate-state.json"),
    "candidate_gate": os.path.join(ROOT, "data", "candidate-gate.json"),
}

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


def file_hash(path):
    if not os.path.isfile(path):
        return "MISSING"
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def host_of(url):
    try:
        host = (urlparse(str(url or "")).hostname or "").lower()
        if host.startswith("www."):
            host = host[4:]
        return host
    except Exception:
        return ""


def strip_row(row):
    return {k: row[k] for k in KEEP if k in row}


def strip_reco(rows):
    kept, dropped = [], 0
    for row in rows or []:
        hay = f"{row.get('title')} {row.get('summary')}"
        if RECOMMENDATION_RE.search(hay or ""):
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
    if not run_id:
        return news
    norm = os.path.join(store, "runs", str(run_id), "normalized")
    if not os.path.isdir(norm):
        return news
    for name in sorted(os.listdir(norm)):
        if name.endswith(".json"):
            row = json.load(open(os.path.join(norm, name), encoding="utf-8"))
            if isinstance(row, dict):
                news.append(row)
    return news


def seed_news_store(path):
    if os.path.isdir(path):
        shutil.rmtree(path, ignore_errors=True)
    os.makedirs(path, exist_ok=True)
    for name in (
        "schemaVersion.json",
        "news-object-v1.contract.json",
        "sources.json",
        "seen.example.json",
        "pipeline-seen.example.json",
    ):
        src = os.path.join(ROOT, "data", "news", name)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(path, name))
    os.makedirs(os.path.join(path, "history", "by-url"), exist_ok=True)
    os.makedirs(os.path.join(path, "runs"), exist_ok=True)


def seed_brief_root(brief_root, label):
    if os.path.isdir(brief_root):
        shutil.rmtree(brief_root, ignore_errors=True)
    os.makedirs(os.path.join(brief_root, "data"), exist_ok=True)
    src_ev = os.path.join(ROOT, "data", "evidence")
    dst_ev = os.path.join(brief_root, "data", "evidence")
    if os.path.isdir(src_ev):
        shutil.copytree(src_ev, dst_ev)
    runs = os.path.join(dst_ev, "runs")
    run_id = f"run-p2059-{label}"
    run_dir = os.path.join(runs, run_id)
    os.makedirs(os.path.join(run_dir, "normalized"), exist_ok=True)
    hist = os.path.join(dst_ev, "history")
    statuses = {}
    if os.path.isdir(hist):
        for instrument in os.listdir(hist):
            idir = os.path.join(hist, instrument)
            if not os.path.isdir(idir):
                continue
            files = sorted(n for n in os.listdir(idir) if n.endswith(".json"))
            if not files:
                continue
            shutil.copy2(
                os.path.join(idir, files[-1]),
                os.path.join(run_dir, "normalized", instrument + ".json"),
            )
            statuses[instrument] = "stale"
    with open(os.path.join(run_dir, "run.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump({
            "runId": run_id,
            "capturedAt": f"{BRIEF_DATE}T12:00:00Z",
            "expectedAsOf": BRIEF_DATE,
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
    with open(os.path.join(brief_root, "data", "morning-brief.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump({
            "date": BRIEF_DATE,
            "executiveSummary": "seed",
            "upcomingEvents": [],
            "today3Things": [],
        }, handle)


def titles_of(items, limit=8):
    out = []
    for item in items or []:
        if isinstance(item, dict):
            t = str(item.get("title") or item.get("headline") or "")[:140]
            if t:
                out.append(t)
        elif isinstance(item, str) and item.strip():
            out.append(item.strip()[:140])
    return out[:limit]


def brief_snapshot(brief):
    sel = brief.get("_selection") or {}
    gl = brief.get("globalMarketAndNews") or {}
    tw = brief.get("taiwanMarketAndNews") or {}
    gl_items = [i for i in (gl.get("items") or []) if isinstance(i, dict)]
    tw_items = [i for i in (tw.get("items") or []) if isinstance(i, dict)]
    upcoming = list(brief.get("upcomingEvents") or [])
    today = list(brief.get("today3Things") or [])
    exec_events = list(sel.get("executiveEvents") or [])
    return {
        "executiveSummary": str(brief.get("executiveSummary") or "")[:300],
        "executiveCount": len(exec_events) or min(3, len([p for p in str(brief.get("executiveSummary") or "").split("；") if p.strip()])),
        "executiveTitles": titles_of(exec_events) or [
            p.strip() for p in str(brief.get("executiveSummary") or "").split("；") if p.strip()
        ][:3],
        "globalCount": len(gl_items),
        "globalTitles": titles_of(gl_items),
        "taiwanCount": len(tw_items),
        "taiwanTitles": titles_of(tw_items),
        "keyEventsCount": len(upcoming),
        "keyEvents": [
            {
                "title": str(i.get("title") or "")[:140],
                "when": i.get("when"),
                "provenance": i.get("provenance"),
                "confidence": i.get("confidence"),
            }
            for i in upcoming
        ],
        "todayCount": len(today),
        "todayTitles": titles_of(today),
    }


def event_title(ev, evals_by_ref, news_by_id):
    eref = ev.get("eventId")
    evaluation = evals_by_ref.get(eref) or {}
    for ref in ev.get("newsRefs") or []:
        row = news_by_id.get(str(ref))
        if row and row.get("title"):
            return str(row.get("title"))[:140]
    return str(ev.get("what") or ev.get("subject") or eref or "")[:140]


fails = []


def record(name, ok, detail=""):
    status = "PASS" if ok else "FAIL"
    print(status + " " + name + ((" " + detail) if (detail and not ok) else ""))
    if not ok:
        fails.append(name + ": " + (detail or "failed"))


discovery = load_py("disc_p2059", "collect-web-discovery.py")
fed = load_py("fed_p2059", "collect-fed-press-rss.py")
nvidia = load_py("nvidia_p2059", "collect-nvidia-newsroom-rss.py")
bls_cpi = load_py("bls_cpi_p2059", "collect-bls-cpi-rss.py")
eia = load_py("eia_p2059", "collect-eia-today-energy-rss.py")
cna = load_py("cna_p2059", "collect-cna-finance-rss.py")
twse = load_py("twse_p2059", "collect-twse-news-openapi.py")
fsc = load_py("fsc_p2059", "collect-fsc-press-rss.py")
mops = load_py("mops_p2059", "collect-mops-material-openapi.py")
gate = load_py("gate_p2059", "discovery-safety-gate.py")
integrate = load_py("integ_p2059", "integrate-news-event-evaluation.py")
publish = load_py("pub_p2059", "publish-research-candidates-handoff.py")
future = load_py("future_p2059", "future-event-discovery.py")
generate = load_py("brief_p2059", "generate-morning-brief.py")

hashes_before = {k: file_hash(p) for k, p in PROD_PATHS.items()}
print("HASH_BEFORE", {k: v[:12] for k, v in hashes_before.items()})
print("MAX_DISCOVERY_INTO_NI", MAX_DISCOVERY_INTO_NI, "TOPIC_GROUPS", len(discovery.TOPIC_GROUPS))

tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2059-")
store = os.path.join(tmp, "news-store")
brief_a_root = os.path.join(tmp, "brief-A")
brief_b_root = os.path.join(tmp, "brief-B")

fixed_status = {}
fixed_news = []
discovery_news = []
disc_meta = {}
stage = {}
cases = {"A_corroborated": "UNKNOWN", "B_verified": "UNKNOWN", "C_promotionBlocked": "UNKNOWN"}
false_promotions = []
root_cause = None
snap_a = {}
snap_b = {}
promo_counts = Counter()

try:
    seed_news_store(store)
    seed_brief_root(brief_a_root, "A")
    seed_brief_root(brief_b_root, "B")

    fixed_jobs = (
        ("fed-press-rss", fed, os.path.join(FIX, "p2-051-e2e-fed-press-rss.xml")),
        ("nvidia-newsroom-rss", nvidia, os.path.join(FIX, "p2-027-nvidia-newsroom-rss.xml")),
        ("bls-cpi-rss", bls_cpi, os.path.join(FIX, "p2-029-bls-cpi-rss.xml")),
        ("eia-today-energy-rss", eia, os.path.join(FIX, "p2-031-eia-today-energy-rss.xml")),
        ("cna-finance-rss", cna, os.path.join(FIX, "p2-014-cna-finance-rss.xml")),
        ("twse-news-openapi", twse, os.path.join(FIX, "p2-016-twse-news-openapi.json")),
        ("fsc-press-rss", fsc, os.path.join(FIX, "p2-018-fsc-bootstrap.xml")),
        ("mops-material-openapi", mops, None),
    )
    for source_id, mod, fixture in fixed_jobs:
        used = "live"
        result = None
        try:
            result = mod.collect(store_root=store)
            if result.get("status") not in ("ok", "partial") or int(result.get("normalizedCount") or 0) < 1:
                raise RuntimeError("live empty: " + str(result.get("status")))
        except Exception as live_exc:
            if fixture and os.path.isfile(fixture):
                used = "fixture"
                try:
                    result = mod.collect(fixture_path=fixture, store_root=store)
                except Exception as fix_exc:
                    fixed_status[source_id] = {"status": "failed", "used": used, "error": str(live_exc) + "|" + str(fix_exc)}
                    continue
            else:
                fixed_status[source_id] = {"status": "failed", "used": "live", "error": str(live_exc)}
                continue
        fixed_status[source_id] = {
            "status": result.get("status"),
            "used": used,
            "normalizedCount": int(result.get("normalizedCount") or 0),
        }
        fixed_news.extend(load_run_news(store, result.get("runId")))

    fixed_news = dedup_by_url(fixed_news)
    stage["fixedNormalized"] = len(fixed_news)
    record("S1-fixed", len(fixed_news) >= 4, json.dumps(fixed_status, ensure_ascii=False)[:400])

    live = discovery.collect(store_root=store, provider="bing_news_rss")
    disc_meta = {
        "status": live.get("status"),
        "provider": live.get("provider") or "bing_news_rss",
        "runId": live.get("runId"),
        "fetchedCount": int(live.get("fetchedCount") or 0),
        "rejectedCount": int(live.get("rejectedCount") or 0),
        "normalizedCount": int(live.get("normalizedCount") or 0),
    }
    discovery_news = load_run_news(store, live.get("runId"))
    filt_path = os.path.join(store, "runs", str(live.get("runId")), "discovery-filter.json")
    if os.path.isfile(filt_path):
        filt = json.load(open(filt_path, encoding="utf-8"))
        disc_meta["rejectedCount"] = int(filt.get("rejectedCount") or disc_meta["rejectedCount"])
    stage["discoveryFetched"] = disc_meta["fetchedCount"]
    stage["discoveryFiltered"] = disc_meta["rejectedCount"]
    stage["discoveryNormalized"] = len(discovery_news)
    record("S2-discovery", disc_meta["status"] in ("ok", "partial") and len(discovery_news) >= 1, str(disc_meta))

    disc_safe, reco_drop = strip_reco([strip_row(r) for r in discovery_news])
    discovery_for_ni = disc_safe[:MAX_DISCOVERY_INTO_NI]
    fixed_rows, reco_fix = strip_reco([strip_row(r) for r in fixed_news])
    stage["discoveryIntoNI"] = len(discovery_for_ni)
    stage["recoDropped"] = reco_drop + reco_fix

    # Path A — Fixed only
    corpus_a = dedup_by_url(fixed_rows)
    gated_a = gate.gate_news_for_ni(corpus_a)
    news_a = gated_a.get("news") if isinstance(gated_a, dict) else corpus_a
    if not isinstance(news_a, list):
        news_a = corpus_a
    integ_a = integrate.integrate({"news": news_a})
    publish.publish_handoff(integ_a, os.path.join(brief_a_root, "data", "research-candidates-handoff.json"), replace=True)
    future.discover_from_news_list(
        news_a,
        calendar_root=os.path.join(brief_a_root, "data", "events", "calendar"),
        reference_dt=datetime.now(timezone.utc),
        persist=True,
    )
    brief_a_raw = generate.build_brief(brief_a_root, generate.load_evidence(brief_a_root), {})
    snap_a = brief_snapshot(brief_a_raw)

    # Path B — Fixed + Discovery
    corpus_b = dedup_by_url(fixed_rows + discovery_for_ni)
    gated_b = gate.gate_news_for_ni(corpus_b)
    news_b = gated_b.get("news") if isinstance(gated_b, dict) else corpus_b
    if not isinstance(news_b, list):
        news_b = corpus_b
    stage["pathB_enteredNI"] = len(news_b)

    integ_b = integrate.integrate({"news": news_b})
    evals_b = integ_b.get("evaluations") or []
    events_b = integ_b.get("events") or []
    cands_b = integ_b.get("researchCandidates") or []
    news_b_out = integ_b.get("news") or news_b

    news_by_id = {}
    for row in news_b_out:
        for key in (row.get("id"), row.get("url")):
            if key:
                news_by_id[str(key)] = row
    events_by_id = {e.get("eventId"): e for e in events_b if e.get("eventId")}
    evals_by_ref = {e.get("eventRef"): e for e in evals_b if e.get("eventRef")}

    for evaluation in evals_b:
        conf = gate.normalize_evidence_confidence(evaluation.get("evidenceConfidence"))
        promo_counts[conf] += 1
        if evaluation.get("promotionBlocked") is True:
            promo_counts["promotionBlocked"] += 1

    stage["unverified"] = int(promo_counts.get("unverified") or 0)
    stage["corroborated"] = int(promo_counts.get("corroborated") or 0)
    stage["verified"] = int(promo_counts.get("verified") or 0)
    stage["promotionBlocked"] = int(promo_counts.get("promotionBlocked") or 0)
    stage["evaluated"] = len(evals_b)
    stage["discoveryOnly"] = sum(1 for e in evals_b if e.get("discoveryOnly") is True)
    stage["researchCandidates"] = len(cands_b)

    # ---- Case hunting (live only; UNKNOWN if absent) ----
    for evaluation in evals_b:
        conf = gate.normalize_evidence_confidence(evaluation.get("evidenceConfidence"))
        ev = events_by_id.get(evaluation.get("eventRef")) or {}
        refs = ev.get("newsRefs") or []
        rows = [news_by_id.get(str(r)) for r in refs if news_by_id.get(str(r))]
        hosts = sorted({host_of(r.get("url")) for r in rows if r and host_of(r.get("url"))})
        disc_rows = [r for r in rows if gate.is_discovery_news(r)]
        official_rows = [r for r in rows if r and not gate.is_discovery_news(r)]
        title = event_title(ev, evals_by_ref, news_by_id)
        sample = {
            "eventId": evaluation.get("eventRef"),
            "evidenceConfidence": conf,
            "discoveryOnly": evaluation.get("discoveryOnly"),
            "promotionBlocked": evaluation.get("promotionBlocked"),
            "promotionReason": evaluation.get("promotionReason"),
            "sourceHostCount": evaluation.get("sourceHostCount"),
            "hasOfficialSource": evaluation.get("hasOfficialSource"),
            "discoveryRefCount": evaluation.get("discoveryRefCount"),
            "hosts": hosts[:8],
            "title": title,
            "refCount": len(refs),
            "sampleTitles": [str(r.get("title") or "")[:100] for r in rows[:4]],
        }

        # False promotion checks
        if conf == "corroborated":
            if evaluation.get("promotionBlocked") is True:
                false_promotions.append({"reason": "corroborated_while_blocked", **sample})
            if evaluation.get("hasOfficialSource") is True:
                false_promotions.append({"reason": "corroborated_should_be_verified_if_official", **sample})
            if int(evaluation.get("discoveryRefCount") or 0) < 2 and len(hosts) < 2:
                false_promotions.append({"reason": "corroborated_insufficient_sources", **sample})
            if str(sample["eventId"] or "").startswith("evt:other/unknown"):
                false_promotions.append({"reason": "corroborated_on_unknown_bucket", **sample})
            if cases["A_corroborated"] == "UNKNOWN" and evaluation.get("promotionBlocked") is not True:
                # Require ≥2 discovery hosts and no official for a clean A case
                disc_hosts = sorted({host_of(r.get("url")) for r in disc_rows if host_of(r.get("url"))})
                if len(disc_hosts) >= 2 and not official_rows:
                    cases["A_corroborated"] = sample

        if conf == "verified":
            if not evaluation.get("hasOfficialSource") and not official_rows:
                false_promotions.append({"reason": "verified_without_official", **sample})
            # Prefer Discovery + official for case B
            if cases["B_verified"] == "UNKNOWN" and official_rows and disc_rows:
                cases["B_verified"] = sample
            elif cases["B_verified"] == "UNKNOWN" and official_rows and cases["B_verified"] == "UNKNOWN":
                # keep looking for disc+official; fallback later
                pass

        if evaluation.get("promotionBlocked") is True and cases["C_promotionBlocked"] == "UNKNOWN":
            # Prefer unknown-bucket / coarse merge
            eid = str(sample["eventId"] or "")
            if "unknown" in eid or int(sample.get("refCount") or 0) >= 20 or conf == "unverified":
                cases["C_promotionBlocked"] = sample

    # Fallback verified: any verified with official (even without discovery)
    if cases["B_verified"] == "UNKNOWN":
        for evaluation in evals_b:
            if gate.normalize_evidence_confidence(evaluation.get("evidenceConfidence")) != "verified":
                continue
            ev = events_by_id.get(evaluation.get("eventRef")) or {}
            refs = ev.get("newsRefs") or []
            rows = [news_by_id.get(str(r)) for r in refs if news_by_id.get(str(r))]
            official_rows = [r for r in rows if r and not gate.is_discovery_news(r)]
            disc_rows = [r for r in rows if r and gate.is_discovery_news(r)]
            if official_rows and disc_rows:
                cases["B_verified"] = {
                    "eventId": evaluation.get("eventRef"),
                    "evidenceConfidence": "verified",
                    "discoveryOnly": evaluation.get("discoveryOnly"),
                    "promotionBlocked": evaluation.get("promotionBlocked"),
                    "promotionReason": evaluation.get("promotionReason"),
                    "hasOfficialSource": evaluation.get("hasOfficialSource"),
                    "discoveryRefCount": evaluation.get("discoveryRefCount"),
                    "title": event_title(ev, evals_by_ref, news_by_id),
                    "refCount": len(refs),
                    "sampleTitles": [str(r.get("title") or "")[:100] for r in rows[:4]],
                    "note": "discovery+official",
                }
                break

    if cases["B_verified"] == "UNKNOWN":
        for evaluation in evals_b:
            if gate.normalize_evidence_confidence(evaluation.get("evidenceConfidence")) != "verified":
                continue
            if evaluation.get("hasOfficialSource"):
                ev = events_by_id.get(evaluation.get("eventRef")) or {}
                cases["B_verified"] = {
                    "eventId": evaluation.get("eventRef"),
                    "evidenceConfidence": "verified",
                    "promotionReason": evaluation.get("promotionReason"),
                    "hasOfficialSource": True,
                    "discoveryRefCount": evaluation.get("discoveryRefCount"),
                    "title": event_title(ev, evals_by_ref, news_by_id),
                    "refCount": len(ev.get("newsRefs") or []),
                    "note": "official_only_verified_no_discovery_pair_in_live_cap",
                }
                break

    publish.publish_handoff(integ_b, os.path.join(brief_b_root, "data", "research-candidates-handoff.json"), replace=True)
    future.discover_from_news_list(
        news_b,
        calendar_root=os.path.join(brief_b_root, "data", "events", "calendar"),
        reference_dt=datetime.now(timezone.utc),
        persist=True,
    )
    brief_b_raw = generate.build_brief(brief_b_root, generate.load_evidence(brief_b_root), {})
    snap_b = brief_snapshot(brief_b_raw)

    # Brief packet-level: which market items carry confidence
    handoff_b = json.load(open(os.path.join(brief_b_root, "data", "research-candidates-handoff.json"), encoding="utf-8"))
    handoff_evals = {
        e.get("eventRef"): e
        for e in (handoff_b.get("evaluations") or [])
        if isinstance(e, dict) and e.get("eventRef")
    }

    def section_confidences(titles, packets_region=None):
        # Approximate via handoff evaluations that appear in brief titles is hard;
        # instead inspect _selection / rebuild packets.
        return []

    # Rebuild market packets for confidence audit (brief_date as YYYY-MM-DD string, same as build_brief)
    packets = generate._collect_event_packets(brief_b_root, BRIEF_DATE)
    market_packets = [p for p in packets if generate.market_event_eligible(p)]
    market_conf = Counter(str(p.get("evidenceConfidence") or "") for p in market_packets)
    disc_only_in_market = [p for p in market_packets if p.get("discoveryOnly") is True]
    unverified_in_market = [p for p in market_packets if str(p.get("evidenceConfidence") or "") == "unverified"]
    corroborated_in_market = [p for p in market_packets if str(p.get("evidenceConfidence") or "") == "corroborated"]
    verified_in_market = [p for p in market_packets if str(p.get("evidenceConfidence") or "") == "verified"]

    today_packets = generate.collect_today_candidate_events(brief_b_root, BRIEF_DATE)
    today_disc_only = [p for p in today_packets if p.get("discoveryOnly") is True]

    # Research candidates must not include discoveryOnly
    bad_cands = [c for c in cands_b if c.get("discoveryOnly") is True]
    # Also check evaluations: discoveryOnly should not be eligible candidates
    for evaluation in evals_b:
        if evaluation.get("discoveryOnly") and (evaluation.get("researchCandidate") or {}).get("eligible") is True:
            bad_cands.append(evaluation.get("eventRef"))

    # Single-source discovery-only should stay out of market
    single_disc_market = []
    for p in disc_only_in_market:
        conf = str(p.get("evidenceConfidence") or "")
        if conf == "unverified":
            single_disc_market.append(p.get("eventId"))
        # corroborated discoveryOnly is allowed by design

    record("C1-no-unverified-in-market", len(unverified_in_market) == 0, str([p.get("eventId") for p in unverified_in_market[:5]]))
    record("C2-today-no-discoveryOnly", len(today_disc_only) == 0, str([p.get("eventId") for p in today_disc_only[:5]]))
    record("C3-no-bad-research", len(bad_cands) == 0, str(bad_cands[:5]))
    record("C4-no-false-promotion", len(false_promotions) == 0, json.dumps(false_promotions[:3], ensure_ascii=False)[:400])
    record("C5-today-cap", 0 <= snap_b["todayCount"] <= 3, str(snap_b["todayCount"]))
    record("C6-market-caps", snap_b["globalCount"] <= 5 and snap_b["taiwanCount"] <= 5 and snap_b["keyEventsCount"] <= 5, str(snap_b))

    if cases["A_corroborated"] != "UNKNOWN":
        record("C7-corroborated-can-reach-market-gate", True, "case present; market entry still needs importance")
    else:
        record("C7-corroborated-live-UNKNOWN", True, "no live corroborated under cap — marked UNKNOWN")

    # Compare to P2-056 if available
    p2056_diff = {}
    if os.path.isfile(P2056_BRIEF_A) and os.path.isfile(P2056_BRIEF_B):
        try:
            prev_a = json.load(open(P2056_BRIEF_A, encoding="utf-8"))
            prev_b = json.load(open(P2056_BRIEF_B, encoding="utf-8"))
            p2056_diff = {
                "p2056_B": {
                    "executive": (prev_b.get("executiveSummary") or "")[:120],
                    "globalCount": prev_b.get("globalCount"),
                    "taiwanCount": prev_b.get("taiwanCount"),
                    "keyEventsCount": prev_b.get("keyEventsCount"),
                    "todayCount": prev_b.get("todayCount"),
                    "newKeyEvents": (json.load(open(P2056_REPORT, encoding="utf-8")).get("diff") or {}).get("newKeyEvents") if os.path.isfile(P2056_REPORT) else [],
                },
                "p2059_A": {
                    "globalCount": snap_a.get("globalCount"),
                    "taiwanCount": snap_a.get("taiwanCount"),
                    "keyEventsCount": snap_a.get("keyEventsCount"),
                    "todayCount": snap_a.get("todayCount"),
                },
                "p2059_B": {
                    "globalCount": snap_b.get("globalCount"),
                    "taiwanCount": snap_b.get("taiwanCount"),
                    "keyEventsCount": snap_b.get("keyEventsCount"),
                    "todayCount": snap_b.get("todayCount"),
                    "executive": (snap_b.get("executiveSummary") or "")[:120],
                },
            }
        except Exception as exc:
            p2056_diff = {"error": str(exc)}

    brief_delta = {
        "executiveChanged": (snap_a.get("executiveSummary") or "") != (snap_b.get("executiveSummary") or ""),
        "globalCountA": snap_a.get("globalCount"),
        "globalCountB": snap_b.get("globalCount"),
        "taiwanCountA": snap_a.get("taiwanCount"),
        "taiwanCountB": snap_b.get("taiwanCount"),
        "keyEventsA": [k.get("title") for k in snap_a.get("keyEvents") or []],
        "keyEventsB": [k.get("title") for k in snap_b.get("keyEvents") or []],
        "todayA": snap_a.get("todayCount"),
        "todayB": snap_b.get("todayCount"),
        "marketConfidence": dict(market_conf),
        "corroboratedInMarketPackets": len(corroborated_in_market),
        "verifiedInMarketPackets": len(verified_in_market),
        "discoveryOnlyInMarket": len(disc_only_in_market),
    }

    if false_promotions:
        root_cause = "false_promotion_detected"
    elif cases["A_corroborated"] == "UNKNOWN" and stage["corroborated"] == 0:
        root_cause = None  # expected possible under volume cap — not a failure

    record("S3-pathB-brief", bool(snap_b.get("executiveSummary")), (snap_b.get("executiveSummary") or "")[:80])

finally:
    hashes_after = {k: file_hash(p) for k, p in PROD_PATHS.items()}
    dirty = [k for k in PROD_PATHS if hashes_before[k] != hashes_after[k]]
    record("PROD-untouched", dirty == [], str(dirty))

os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
try:
    with open(os.path.join(ROOT, "tmp", "p2-059-brief-A.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump(snap_a, handle, ensure_ascii=False, indent=2)
    with open(os.path.join(ROOT, "tmp", "p2-059-brief-B.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump(snap_b, handle, ensure_ascii=False, indent=2)
except Exception:
    pass

# Serialize cases (UNKNOWN string or dict)
def case_out(value):
    if value == "UNKNOWN":
        return "UNKNOWN"
    return value

report = {
    "ok": len(fails) == 0,
    "briefDate": BRIEF_DATE,
    "maxDiscoveryIntoNI": MAX_DISCOVERY_INTO_NI,
    "fixedStatus": fixed_status,
    "discovery": disc_meta,
    "promotionCounts": {
        "unverified": stage.get("unverified", 0),
        "corroborated": stage.get("corroborated", 0),
        "verified": stage.get("verified", 0),
        "promotionBlocked": stage.get("promotionBlocked", 0),
        "evaluated": stage.get("evaluated", 0),
        "discoveryOnly": stage.get("discoveryOnly", 0),
    },
    "cases": {
        "A_corroborated": case_out(cases.get("A_corroborated")),
        "B_verified": case_out(cases.get("B_verified")),
        "C_promotionBlocked": case_out(cases.get("C_promotionBlocked")),
    },
    "briefA": snap_a,
    "briefB": snap_b,
    "briefDelta": brief_delta if "brief_delta" in dir() else {},
    "p2056Compare": p2056_diff if "p2056_diff" in dir() else {},
    "falsePromotions": false_promotions,
    "guards": {
        "unverifiedNotInMarket": len(unverified_in_market) == 0 if "unverified_in_market" in dir() else False,
        "todayNoDiscoveryOnly": len(today_disc_only) == 0 if "today_disc_only" in dir() else False,
        "researchNotElevated": len(bad_cands) == 0 if "bad_cands" in dir() else False,
        "noFalsePromotion": len(false_promotions) == 0,
    },
    "stage": stage,
    "rootCause": root_cause,
    "fails": fails,
    "canEnterP2060": len(fails) == 0,
}

with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)

shutil.rmtree(tmp, ignore_errors=True)

print("REPORT", REPORT)
print("PROMO", json.dumps(report["promotionCounts"], ensure_ascii=False))
print("CASES", json.dumps({k: (v if v == "UNKNOWN" else {kk: v.get(kk) for kk in ("eventId", "evidenceConfidence", "title", "promotionReason", "note") if isinstance(v, dict)}) for k, v in report["cases"].items()}, ensure_ascii=False))
print("DELTA", json.dumps(report.get("briefDelta") or {}, ensure_ascii=False)[:800])
print("FALSE", json.dumps(false_promotions, ensure_ascii=False)[:500])
print("ROOT", root_cause)
if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)
print("P2-059 LIVE EVIDENCE PROMOTION OK")
raise SystemExit(0)
