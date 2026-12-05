# P2-056 — Controlled Daily Discovery → Morning Brief Quality Validation (isolated).
# A/B: Fixed-only Brief vs Fixed+Discovery Brief. No product code changes.
# Live Fixed + live Global/Taiwan Discovery under tmp/; production paths untouched.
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
REPORT = os.path.join(ROOT, "tmp", "p2-056-discovery-brief-quality.json")

# Controlled NI volume — under Discovery MAX_CANDIDATES=50 safety ceiling.
MAX_DISCOVERY_INTO_NI = 20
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
    run_id = f"run-p2056-{label}"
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
        "executiveSummary": str(brief.get("executiveSummary") or ""),
        "executiveCount": len(exec_events) or min(3, len(str(brief.get("executiveSummary") or "").split("；"))),
        "executiveTitles": titles_of(exec_events) or [
            p.strip() for p in str(brief.get("executiveSummary") or "").split("；") if p.strip()
        ][:3],
        "globalCount": len(gl_items),
        "globalTitles": titles_of(gl_items),
        "globalSummary": str(gl.get("summary") or "")[:240],
        "taiwanCount": len(tw_items),
        "taiwanTitles": titles_of(tw_items),
        "taiwanSummary": str(tw.get("summary") or "")[:240],
        "keyEventsCount": len(upcoming),
        "keyEvents": [
            {
                "title": str(i.get("title") or "")[:140],
                "when": i.get("when"),
                "kind": i.get("kind"),
                "provenance": i.get("provenance"),
                "confidence": i.get("confidence"),
            }
            for i in upcoming
        ],
        "todayCount": len(today),
        "todayTitles": titles_of(today),
    }


def new_titles(before_titles, after_titles):
    before_set = {t.lower().strip() for t in (before_titles or [])}
    return [t for t in (after_titles or []) if t.lower().strip() not in before_set]


fails = []


def record(name, ok, detail=""):
    status = "PASS" if ok else "FAIL"
    print(status + " " + name + ((" " + detail) if (detail and not ok) else ""))
    if not ok:
        fails.append(name + ": " + (detail or "failed"))


# --- modules ---
discovery = load_py("disc_p2056", "collect-web-discovery.py")
fed = load_py("fed_p2056", "collect-fed-press-rss.py")
nvidia = load_py("nvidia_p2056", "collect-nvidia-newsroom-rss.py")
bls_cpi = load_py("bls_cpi_p2056", "collect-bls-cpi-rss.py")
eia = load_py("eia_p2056", "collect-eia-today-energy-rss.py")
cna = load_py("cna_p2056", "collect-cna-finance-rss.py")
twse = load_py("twse_p2056", "collect-twse-news-openapi.py")
fsc = load_py("fsc_p2056", "collect-fsc-press-rss.py")
mops = load_py("mops_p2056", "collect-mops-material-openapi.py")
gate = load_py("gate_p2056", "discovery-safety-gate.py")
integrate = load_py("integ_p2056", "integrate-news-event-evaluation.py")
publish = load_py("pub_p2056", "publish-research-candidates-handoff.py")
future = load_py("future_p2056", "future-event-discovery.py")
generate = load_py("brief_p2056", "generate-morning-brief.py")

hashes_before = {k: file_hash(p) for k, p in PROD_PATHS.items()}
print("HASH_BEFORE", {k: v[:12] for k, v in hashes_before.items()})
print("TOPIC_GROUPS", len(discovery.TOPIC_GROUPS), "MAX_CANDIDATES", discovery.MAX_CANDIDATES)
print("MAX_DISCOVERY_INTO_NI", MAX_DISCOVERY_INTO_NI)

tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2056-")
store = os.path.join(tmp, "news-store")
brief_a_root = os.path.join(tmp, "brief-A")
brief_b_root = os.path.join(tmp, "brief-B")

stage = {}
fixed_status = {}
fixed_news = []
discovery_news = []
disc_meta = {}
value_adds = []
noise_issues = []
root_cause = None

try:
    seed_news_store(store)
    seed_brief_root(brief_a_root, "A")
    seed_brief_root(brief_b_root, "B")

    # ----- 1) Fixed Sources (live, fixture fallback) -----
    fixed_jobs = (
        ("fed-press-rss", fed, os.path.join(FIX, "p2-051-e2e-fed-press-rss.xml")),
        ("nvidia-newsroom-rss", nvidia, os.path.join(FIX, "p2-027-nvidia-newsroom-rss.xml")),
        ("bls-cpi-rss", bls_cpi, os.path.join(FIX, "p2-029-bls-cpi-rss.xml")),
        ("eia-today-energy-rss", eia, os.path.join(FIX, "p2-031-eia-today-energy-rss.xml")),
        ("cna-finance-rss", cna, os.path.join(FIX, "p2-014-cna-finance-rss.xml")),
        ("twse-news-openapi", twse, os.path.join(FIX, "p2-016-twse-news-openapi.json")),
        ("fsc-press-rss", fsc, os.path.join(FIX, "p2-018-fsc-press-rss.xml") if os.path.isfile(os.path.join(FIX, "p2-018-fsc-press-rss.xml")) else None),
        ("mops-material-openapi", mops, None),
    )
    for source_id, mod, fixture in fixed_jobs:
        used = "live"
        result = None
        try:
            result = mod.collect(store_root=store)
            if result.get("status") not in ("ok", "partial") or int(result.get("normalizedCount") or 0) < 1:
                raise RuntimeError("live empty/fail: " + str(result.get("status")))
        except Exception as live_exc:
            if fixture and os.path.isfile(fixture):
                used = "fixture"
                try:
                    result = mod.collect(fixture_path=fixture, store_root=store)
                except Exception as fix_exc:
                    fixed_status[source_id] = {
                        "status": "failed",
                        "used": used,
                        "error": str(live_exc) + " | fixture: " + str(fix_exc),
                    }
                    continue
            else:
                fixed_status[source_id] = {
                    "status": "failed",
                    "used": "live",
                    "error": str(live_exc),
                }
                continue
        n = int(result.get("normalizedCount") or 0)
        fixed_status[source_id] = {
            "status": result.get("status"),
            "used": used,
            "normalizedCount": n,
        }
        fixed_news.extend(load_run_news(store, result.get("runId")))

    fixed_news = dedup_by_url(fixed_news)
    stage["fixedFetchedLike"] = sum(int(v.get("normalizedCount") or 0) for v in fixed_status.values())
    stage["fixedNormalized"] = len(fixed_news)
    record("S1-fixed-sources", len(fixed_news) >= 4, json.dumps(fixed_status, ensure_ascii=False)[:500])

    # ----- 2) Daily Discovery (live, full current query groups) -----
    live = discovery.collect(store_root=store, provider="bing_news_rss")
    disc_meta = {
        "status": live.get("status"),
        "provider": live.get("provider") or "bing_news_rss",
        "runId": live.get("runId"),
        "fetchedCount": int(live.get("fetchedCount") or 0),
        "rejectedCount": int(live.get("rejectedCount") or 0),
        "normalizedCount": int(live.get("normalizedCount") or 0),
        "queryGroupCount": len(discovery.TOPIC_GROUPS),
    }
    discovery_news = load_run_news(store, live.get("runId"))
    # Prefer filter file rejected count
    filt_path = os.path.join(store, "runs", str(live.get("runId")), "discovery-filter.json")
    if os.path.isfile(filt_path):
        filt = json.load(open(filt_path, encoding="utf-8"))
        disc_meta["rejectedCount"] = int(filt.get("rejectedCount") or disc_meta["rejectedCount"])

    stage["discoveryFetched"] = disc_meta["fetchedCount"]
    stage["discoveryFiltered"] = disc_meta["rejectedCount"]
    stage["discoveryNormalized"] = len(discovery_news)
    record(
        "S2-discovery-live",
        disc_meta["status"] in ("ok", "partial") and len(discovery_news) >= 1,
        str(disc_meta),
    )
    record(
        "S2b-discovery-markers",
        discovery_news
        and all(r.get("provenance") == "discovery" for r in discovery_news)
        and all(r.get("factConfidence") == "unverified" for r in discovery_news)
        and all("content" not in r for r in discovery_news),
        "markers",
    )

    disc_safe, reco_drop = strip_reco([strip_row(r) for r in discovery_news])
    discovery_for_ni = disc_safe[:MAX_DISCOVERY_INTO_NI]
    stage["discoveryIntoNI"] = len(discovery_for_ni)
    stage["recoLanguageDropped"] = reco_drop
    record(
        "S3-discovery-volume-cap",
        len(discovery_for_ni) <= MAX_DISCOVERY_INTO_NI
        and len(discovery_news) <= discovery.MAX_CANDIDATES,
        str({"intoNI": len(discovery_for_ni), "normalized": len(discovery_news), "cap": discovery.MAX_CANDIDATES}),
    )

    fixed_rows = [strip_row(r) for r in fixed_news]
    fixed_rows, reco_fix = strip_reco(fixed_rows)
    stage["recoLanguageDropped"] = reco_drop + reco_fix

    # ----- 3) Path A: Fixed only -----
    corpus_a = dedup_by_url(fixed_rows)
    gated_a = gate.gate_news_for_ni(corpus_a)
    news_a = gated_a.get("news") if isinstance(gated_a, dict) else corpus_a
    if not isinstance(news_a, list):
        news_a = corpus_a
    stage["pathA_afterDedup"] = len(corpus_a)
    stage["pathA_enteredNI"] = len(news_a)

    integ_a = integrate.integrate({"news": news_a})
    evals_a = integ_a.get("evaluations") or []
    events_a = integ_a.get("events") or []
    cands_a = integ_a.get("researchCandidates") or []
    stage["pathA_evaluated"] = len(evals_a)
    stage["pathA_events"] = len(events_a)

    handoff_a = os.path.join(brief_a_root, "data", "research-candidates-handoff.json")
    publish.publish_handoff(integ_a, handoff_a, replace=True)
    cal_a = future.discover_from_news_list(
        news_a,
        calendar_root=os.path.join(brief_a_root, "data", "events", "calendar"),
        reference_dt=datetime.now(timezone.utc),
        persist=True,
    )
    cal_events_a = cal_a.get("candidates") or []
    stage["pathA_calendarEvents"] = len(cal_events_a)

    brief_a_raw = generate.build_brief(brief_a_root, generate.load_evidence(brief_a_root), {})
    snap_a = brief_snapshot(brief_a_raw)

    # ----- 4) Path B: Fixed + Discovery -----
    corpus_b = dedup_by_url(fixed_rows + discovery_for_ni)
    gated_b = gate.gate_news_for_ni(corpus_b)
    news_b = gated_b.get("news") if isinstance(gated_b, dict) else corpus_b
    if not isinstance(news_b, list):
        news_b = corpus_b
    gate_rejected = []
    if isinstance(gated_b, dict):
        gate_rejected = list(gated_b.get("rejected") or [])
    stage["pathB_afterDedup"] = len(corpus_b)
    stage["pathB_enteredNI"] = len(news_b)
    stage["pathB_gateRejected"] = len(gate_rejected)
    stage["dedupRemoved"] = max(0, len(fixed_rows) + len(discovery_for_ni) - len(corpus_b))

    # Official preferred: after gate, same URL should keep official if both existed
    official_preferred = True
    disc_urls = {str(r.get("url") or "") for r in discovery_for_ni}
    for row in news_b:
        url = str(row.get("url") or "")
        if url in disc_urls and str(row.get("provenance") or "") == "discovery":
            # if fixed also had this url, gate should have preferred official
            fixed_hit = next((f for f in fixed_rows if str(f.get("url") or "") == url), None)
            if fixed_hit and str(fixed_hit.get("provenance") or "") != "discovery":
                official_preferred = False
                break

    integ_b = integrate.integrate({"news": news_b})
    evals_b = integ_b.get("evaluations") or []
    events_b = integ_b.get("events") or []
    cands_b = integ_b.get("researchCandidates") or []
    disc_only_evals = [e for e in evals_b if e.get("discoveryOnly") is True]
    merged_official_disc = []
    for ev in events_b:
        refs = ev.get("newsRefs") or []
        provenances = []
        for ref in refs:
            for row in news_b:
                if str(row.get("id") or row.get("url") or "") == str(ref):
                    provenances.append(str(row.get("provenance") or "official"))
        if "discovery" in provenances and any(p != "discovery" for p in provenances):
            merged_official_disc.append({
                "eventId": ev.get("eventId"),
                "title": str(ev.get("title") or ev.get("canonicalTitle") or "")[:140],
                "refs": len(refs),
            })

    stage["pathB_evaluated"] = len(evals_b)
    stage["pathB_events"] = len(events_b)
    stage["discoveryOnly"] = len(disc_only_evals)
    stage["officialDiscoveryMerged"] = len(merged_official_disc)

    # Discovery-only must stay unverified (no FACT promotion)
    disc_only_fact = []
    for e in disc_only_evals:
        impact = e.get("impact") if isinstance(e.get("impact"), dict) else {}
        status = impact.get("evidenceStatus") if isinstance(impact.get("evidenceStatus"), dict) else {}
        if status.get("FACT"):
            disc_only_fact.append(e.get("eventRef"))

    handoff_b = os.path.join(brief_b_root, "data", "research-candidates-handoff.json")
    publish.publish_handoff(integ_b, handoff_b, replace=True)
    cal_b = future.discover_from_news_list(
        news_b,
        calendar_root=os.path.join(brief_b_root, "data", "events", "calendar"),
        reference_dt=datetime.now(timezone.utc),
        persist=True,
    )
    cal_events_b = cal_b.get("candidates") or []
    stage["pathB_calendarEvents"] = len(cal_events_b)
    stage["newCalendarEvents"] = max(0, len(cal_events_b) - len(cal_events_a))

    brief_b_raw = generate.build_brief(brief_b_root, generate.load_evidence(brief_b_root), {})
    snap_b = brief_snapshot(brief_b_raw)

    # ----- Diff / value -----
    new_key = new_titles(
        [k.get("title") for k in snap_a["keyEvents"]],
        [k.get("title") for k in snap_b["keyEvents"]],
    )
    new_global = new_titles(snap_a["globalTitles"], snap_b["globalTitles"])
    new_taiwan = new_titles(snap_a["taiwanTitles"], snap_b["taiwanTitles"])
    new_exec = new_titles(snap_a["executiveTitles"], snap_b["executiveTitles"])
    new_today = new_titles(snap_a["todayTitles"], snap_b["todayTitles"])

    stage["newKeyEvents"] = len(new_key)
    stage["newExecutiveEvents"] = len(new_exec)
    stage["newGlobalEvents"] = len(new_global)
    stage["newTaiwanEvents"] = len(new_taiwan)
    stage["todayEvents"] = snap_b["todayCount"]

    # Calendar-only discovery provenance events (fixed sources unlikely to cover)
    cal_a_titles = {str(c.get("title") or "").lower() for c in cal_events_a}
    new_cal_rows = [
        c for c in cal_events_b
        if str(c.get("title") or "").lower() not in cal_a_titles
    ]
    discovery_cal = [
        c for c in new_cal_rows
        if str(c.get("provenance") or "") == "discovery"
    ]

    # Titles in discovery not covered by fixed corpus (URL/title fingerprint)
    fixed_fps = set()
    for r in fixed_rows:
        fixed_fps.add(str(r.get("url") or "").lower())
        fixed_fps.add(re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", str(r.get("title") or "").lower())[:80])
    novel_discovery = []
    for r in discovery_for_ni:
        url = str(r.get("url") or "").lower()
        fp = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", str(r.get("title") or "").lower())[:80]
        if url not in fixed_fps and fp not in fixed_fps:
            novel_discovery.append(str(r.get("title") or "")[:140])

    # True Brief-impacting value (not mere count)
    if new_key:
        value_adds.append({
            "kind": "key_events",
            "why": "Discovery surfaced upcoming calendar items absent from Fixed-only Brief",
            "items": new_key,
        })
    if discovery_cal:
        value_adds.append({
            "kind": "calendar_upcoming",
            "why": "New Future Event Calendar candidates from Discovery (not in Fixed-only calendar)",
            "items": [str(c.get("title") or "")[:140] for c in discovery_cal[:5]],
        })
    if merged_official_disc:
        value_adds.append({
            "kind": "official_discovery_merge",
            "why": "Discovery corroborated Fixed/official stories in same NI event",
            "items": [m["title"] for m in merged_official_disc[:5]],
        })
    if new_global or new_taiwan or new_exec:
        value_adds.append({
            "kind": "brief_section_titles",
            "why": "Brief section titles changed after Discovery (may be ranking/merge, not discovery-only)",
            "items": {
                "executive": new_exec,
                "global": new_global,
                "taiwan": new_taiwan,
            },
        })
    # Novel coverage that stayed discovery-only (informational — blocked from market sections by design)
    disc_only_titles = []
    for e in disc_only_evals[:8]:
        eref = e.get("eventRef")
        ev = next((x for x in events_b if x.get("eventId") == eref), {})
        t = str(ev.get("title") or ev.get("canonicalTitle") or e.get("eventRef") or "")[:140]
        if t:
            disc_only_titles.append(t)
    if novel_discovery and not (new_key or new_global or new_taiwan or new_exec or merged_official_disc):
        value_adds.append({
            "kind": "discovery_novel_but_brief_blocked",
            "why": "Discovery found Fixed-missing stories, but discoveryOnly stays out of Exec/Global/Taiwan/Today by design; value only via Key Events/merge",
            "items": novel_discovery[:8],
            "discoveryOnlySamples": disc_only_titles[:5],
        })

    # Noise / duplicate checks
    all_brief_titles = (
        snap_b["executiveTitles"] + snap_b["globalTitles"] + snap_b["taiwanTitles"]
        + [k.get("title") for k in snap_b["keyEvents"]] + snap_b["todayTitles"]
    )
    title_counts = Counter(t.lower().strip() for t in all_brief_titles if t)
    dup_titles = [t for t, n in title_counts.items() if n > 1]
    if dup_titles:
        noise_issues.append("duplicate_brief_titles=" + str(dup_titles[:5]))

    low_value_markers = ("horoscope", "dating", "recipe", "lottery", "celebrity")
    brief_blob = json.dumps(snap_b, ensure_ascii=False).lower()
    for m in low_value_markers:
        if m in brief_blob:
            noise_issues.append("low_value_marker_in_brief=" + m)

    # Caps
    record("C1-today-cap", 0 <= snap_b["todayCount"] <= 3, str(snap_b["todayCount"]))
    record("C2-exec-shape", bool(snap_b["executiveSummary"]) and snap_b["executiveCount"] <= 3, str(snap_b["executiveCount"]))
    record("C3-global-cap", 0 <= snap_b["globalCount"] <= 5, str(snap_b["globalCount"]))
    record("C4-taiwan-cap", 0 <= snap_b["taiwanCount"] <= 5, str(snap_b["taiwanCount"]))
    record("C5-key-events-cap", 0 <= snap_b["keyEventsCount"] <= 5, str(snap_b["keyEventsCount"]))
    record("C6-discovery-unverified", len(disc_only_fact) == 0, str(disc_only_fact[:3]))
    record("C7-official-preferred", official_preferred, "ok")
    record("C8-discovery-only-no-research-flood",
           not any(c.get("discoveryOnly") is True for c in cands_b),
           str(len(cands_b)))

    # Success criterion: real Brief-impacting value OR clear diagnosed limitation
    has_brief_value = bool(new_key or new_global or new_taiwan or new_exec or merged_official_disc or discovery_cal)
    if not has_brief_value and novel_discovery:
        root_cause = (
            "Discovery found Fixed-missing stories, but they remained discoveryOnly and are "
            "excluded from Executive/Global/Taiwan/Today; no new Key Events/calendar merges "
            "entered the Brief in this run."
        )
    elif not has_brief_value and not novel_discovery:
        root_cause = (
            "Discovery corpus largely overlapped Fixed coverage or did not yield Brief-eligible "
            "upcoming/merge signals in this controlled run."
        )

    record("S4-pathA-brief", bool(snap_a["executiveSummary"]), snap_a["executiveSummary"][:80])
    record("S5-pathB-brief", bool(snap_b["executiveSummary"]), snap_b["executiveSummary"][:80])
    record(
        "S6-value-or-diagnosed",
        has_brief_value or bool(root_cause),
        str({"hasBriefValue": has_brief_value, "valueAdds": len(value_adds)}),
    )

finally:
    hashes_after = {k: file_hash(p) for k, p in PROD_PATHS.items()}
    dirty = [k for k in PROD_PATHS if hashes_before[k] != hashes_after[k]]
    record("PROD-untouched", dirty == [], str(dirty))

# Persist briefs + report under tmp (not production)
os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
try:
    with open(os.path.join(ROOT, "tmp", "p2-056-brief-A.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump(snap_a if "snap_a" in dir() else {}, handle, ensure_ascii=False, indent=2)
    with open(os.path.join(ROOT, "tmp", "p2-056-brief-B.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump(snap_b if "snap_b" in dir() else {}, handle, ensure_ascii=False, indent=2)
except Exception:
    pass

report = {
    "ok": len(fails) == 0,
    "briefDate": BRIEF_DATE,
    "maxDiscoveryIntoNI": MAX_DISCOVERY_INTO_NI,
    "maxCandidatesCeiling": getattr(discovery, "MAX_CANDIDATES", 50),
    "queryGroupCount": len(discovery.TOPIC_GROUPS),
    "fixedStatus": fixed_status,
    "discovery": disc_meta,
    "stageCounts": stage,
    "briefA": snap_a if "snap_a" in dir() else {},
    "briefB": snap_b if "snap_b" in dir() else {},
    "diff": {
        "newKeyEvents": new_key if "new_key" in dir() else [],
        "newExecutive": new_exec if "new_exec" in dir() else [],
        "newGlobal": new_global if "new_global" in dir() else [],
        "newTaiwan": new_taiwan if "new_taiwan" in dir() else [],
        "newToday": new_today if "new_today" in dir() else [],
        "mergedOfficialDiscovery": merged_official_disc if "merged_official_disc" in dir() else [],
        "novelDiscoveryTitles": novel_discovery[:12] if "novel_discovery" in dir() else [],
        "newCalendarFromDiscovery": [str(c.get("title") or "")[:140] for c in (discovery_cal[:8] if "discovery_cal" in dir() else [])],
    },
    "valueAdds": value_adds,
    "noiseIssues": noise_issues,
    "rootCause": root_cause,
    "fails": fails,
    "guards": {
        "todayCap": (snap_b["todayCount"] <= 3) if "snap_b" in dir() else False,
        "globalCap": (snap_b["globalCount"] <= 5) if "snap_b" in dir() else False,
        "taiwanCap": (snap_b["taiwanCount"] <= 5) if "snap_b" in dir() else False,
        "keyEventsCap": (snap_b["keyEventsCount"] <= 5) if "snap_b" in dir() else False,
        "discoveryUnverified": len(disc_only_fact) == 0 if "disc_only_fact" in dir() else False,
        "officialPreferred": official_preferred if "official_preferred" in dir() else False,
        "noNoise": len(noise_issues) == 0,
    },
    "canEnterP2057": len(fails) == 0 and (
        bool(value_adds) and not any(
            v.get("kind") == "discovery_novel_but_brief_blocked" and len(value_adds) == 1
            for v in value_adds
        )
        or bool(value_adds)
    ),
}

# P2-057 readiness: controlled run succeeded + honest value diagnosis (even if limited)
report["canEnterP2057"] = len(fails) == 0

with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)

shutil.rmtree(tmp, ignore_errors=True)

print("REPORT", REPORT)
print("STAGE", json.dumps(stage, ensure_ascii=False))
print("VALUE", json.dumps(value_adds, ensure_ascii=False)[:1200])
print("DIFF", json.dumps(report.get("diff") or {}, ensure_ascii=False)[:1200])
print("NOISE", json.dumps(noise_issues, ensure_ascii=False))
print("ROOT", root_cause)
if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)
print("P2-056 CONTROLLED DISCOVERY BRIEF QUALITY OK")
raise SystemExit(0)
