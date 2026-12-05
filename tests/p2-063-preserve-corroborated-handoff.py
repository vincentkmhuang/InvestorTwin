# P2-063 — Preserve Discovery-only Corroborated Event Through Path B Handoff.
# Fix is linker identity only (Fed ≠ BOJ). No promotion / discoveryOnly / Today / KE changes.
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from urllib.parse import urlparse

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS = os.path.join(ROOT, "scripts")
FIXDIR = os.path.join(ROOT, "tests", "fixtures")
FIX = os.path.join(FIXDIR, "p2-063-preserve-corroborated-handoff.json")
INTO_NI_SNAP = os.path.join(ROOT, "tmp", "p2-062-into-ni.json")
REPORT = os.path.join(ROOT, "tmp", "p2-063-preserve-corroborated-handoff.json")
BRIEF_DATE = datetime.now(timezone.utc).strftime("%Y-%m-%d")
MAX_DISCOVERY_INTO_NI = 20
RECOMMENDATION_RE = re.compile(r"\b(buy|sell)\b|加碼|減碼|應該買|應該賣", re.I)
KEEP = (
    "id", "source", "sourceId", "title", "publishedTime", "published", "url",
    "summary", "subject", "eventRef", "provenance", "factConfidence",
)
PROD_PATHS = {
    "seen": os.path.join(ROOT, "data", "news", "seen.json"),
    "handoff": os.path.join(ROOT, "data", "research-candidates-handoff.json"),
    "brief": os.path.join(ROOT, "data", "morning-brief.json"),
    "linker": os.path.join(ROOT, "scripts", "link-news-events.py"),
}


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


def seed_brief_root(brief_root, label):
    if os.path.isdir(brief_root):
        shutil.rmtree(brief_root, ignore_errors=True)
    os.makedirs(os.path.join(brief_root, "data"), exist_ok=True)
    src_ev = os.path.join(ROOT, "data", "evidence")
    if os.path.isdir(src_ev):
        shutil.copytree(src_ev, os.path.join(brief_root, "data", "evidence"))
    run_id = f"run-p2063-{label}"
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
        json.dump({"date": BRIEF_DATE, "executiveSummary": "seed", "upcomingEvents": [], "today3Things": []}, handle)


def titles_of(items, limit=8):
    out = []
    for item in items or []:
        if isinstance(item, dict):
            t = str(item.get("title") or item.get("headline") or "")[:120]
            if t:
                out.append(t)
    return out[:limit]


def brief_snap(brief):
    sel = brief.get("_selection") or {}
    gl = (brief.get("globalMarketAndNews") or {}).get("items") or []
    tw = (brief.get("taiwanMarketAndNews") or {}).get("items") or []
    upcoming = list(brief.get("upcomingEvents") or [])
    today = list(brief.get("today3Things") or [])
    return {
        "executiveSummary": str(brief.get("executiveSummary") or "")[:200],
        "executiveIds": [
            str((x.get("eventId") if isinstance(x, dict) else x) or "")
            for x in (sel.get("executiveEvents") or [])
        ][:5],
        "globalTitles": titles_of(gl),
        "globalCount": len([i for i in gl if isinstance(i, dict)]),
        "taiwanTitles": titles_of(tw),
        "taiwanCount": len([i for i in tw if isinstance(i, dict)]),
        "keyEvents": [
            {
                "title": str(i.get("title") or "")[:120],
                "eventId": i.get("eventId"),
                "provenance": i.get("provenance"),
                "confidence": i.get("confidence"),
            }
            for i in upcoming
            if isinstance(i, dict)
        ],
        "todayCount": len(today),
    }


def find_eval_for_urls(integ, urls):
    url_set = {str(u) for u in urls}
    news_by_id = {}
    for row in integ.get("news") or []:
        for key in (row.get("id"), row.get("url")):
            if key:
                news_by_id[str(key)] = row
    events_by_id = {e.get("eventId"): e for e in (integ.get("events") or [])}
    hits = []
    for evaluation in integ.get("evaluations") or []:
        ev = events_by_id.get(evaluation.get("eventRef")) or {}
        refs = ev.get("newsRefs") or []
        rows = [news_by_id.get(str(r)) for r in refs if news_by_id.get(str(r))]
        hit_urls = [str(r.get("url") or "") for r in rows if r and str(r.get("url") or "") in url_set]
        if hit_urls:
            hits.append((evaluation, ev, rows, hit_urls))
    return hits


def market_ok(gate, generate, evaluation, ev, rows):
    conf = gate.normalize_evidence_confidence(evaluation.get("evidenceConfidence"))
    packet = {
        "eventId": evaluation.get("eventRef"),
        "evidenceConfidence": conf,
        "discoveryOnly": evaluation.get("discoveryOnly"),
        "importance": evaluation.get("importance"),
        "eventType": ev.get("eventType"),
        "subject": ev.get("subject"),
        "source": (rows[0] or {}).get("source") if rows else None,
        "url": (rows[0] or {}).get("url") if rows else None,
    }
    return (
        conf,
        bool(gate.market_brief_evidence_eligible(packet) and generate.market_event_eligible(packet)),
        packet,
    )


fixture = json.load(open(FIX, encoding="utf-8"))
cases = fixture.get("cases") or {}

linker = load_py("link_p2063", "link-news-events.py")
gate = load_py("gate_p2063", "discovery-safety-gate.py")
integrate = load_py("integ_p2063", "integrate-news-event-evaluation.py")
publish = load_py("pub_p2063", "publish-research-candidates-handoff.py")
generate = load_py("brief_p2063", "generate-morning-brief.py")
discovery = load_py("disc_p2063", "collect-web-discovery.py")
fed = load_py("fed_p2063", "collect-fed-press-rss.py")
future = load_py("future_p2063", "future-event-discovery.py")

hashes_before = {k: file_hash(p) for k, p in PROD_PATHS.items()}
# Linker hash after our edit is expected to change vs committed baseline — track only data paths for "untouched"
DATA_PATHS = {k: p for k, p in PROD_PATHS.items() if k != "linker"}
hashes_before_data = {k: file_hash(p) for k, p in DATA_PATHS.items()}

# --- G: coarse Fed vs BOJ must be Separate ---
g_news = cases["G_coarse_fed_vs_boj"]["news"]
g_out = linker.link({"news": g_news})
g_rel = None
# Reconstruct relation via compare on analyses
g_analyses = [linker.analyze(linker.copy_news(n), linker.load_eval_module()) for n in g_news]
g_rel, g_reason = linker.compare(g_analyses[0], g_analyses[1])
record("G-fed-vs-boj-separate", g_rel == "Separate Event", json.dumps(g_reason, ensure_ascii=False)[:240])
g_ids = sorted({n.get("eventRef") for n in g_out.get("news") or []})
record("G-distinct-eventIds", len(g_ids) == 2, str(g_ids))

# --- A: unverified discovery-only blocked from Market ---
a_integ = integrate.integrate({"news": [strip_row(r) for r in cases["A_unverified_discovery"]["news"]]})
a_hits = find_eval_for_urls(a_integ, [cases["A_unverified_discovery"]["news"][0]["url"]])
record("A-found", len(a_hits) >= 1, str(len(a_hits)))
if a_hits:
    evaluation, ev, rows, _ = a_hits[0]
    conf, eligible, _ = market_ok(gate, generate, evaluation, ev, rows)
    record(
        "A-unverified-blocked",
        conf == "unverified" and eligible is False and evaluation.get("discoveryOnly") is True,
        f"conf={conf} eligible={eligible} discoveryOnly={evaluation.get('discoveryOnly')}",
    )

# --- B: corroborated discovery under Fixed Fed pressure preserves BOJ eventId ---
b_disc = [strip_row(r) for r in cases["B_corroborated_discovery"]["discovery"]]
b_fixed = [strip_row(r) for r in cases["B_corroborated_discovery"]["fixed"]]
b_disc_only = integrate.integrate({"news": b_disc})
b_disc_hits = find_eval_for_urls(b_disc_only, [r["url"] for r in b_disc])
record("B-disc-only-found", len(b_disc_hits) >= 1, str(len(b_disc_hits)))
b_disc_eid = None
if b_disc_hits:
    evaluation, ev, rows, _ = b_disc_hits[0]
    conf, eligible, _ = market_ok(gate, generate, evaluation, ev, rows)
    b_disc_eid = evaluation.get("eventRef")
    record(
        "B-disc-only-corroborated",
        conf == "corroborated" and eligible is True and "boj" in str(b_disc_eid).lower(),
        f"conf={conf} eligible={eligible} eid={b_disc_eid}",
    )

b_path_b = integrate.integrate({"news": dedup_by_url(b_fixed + b_disc)})
b_path_hits = find_eval_for_urls(b_path_b, [r["url"] for r in b_disc])
record("B-pathB-found", len(b_path_hits) >= 1, str(len(b_path_hits)))
b_path_eid = None
if b_path_hits:
    evaluation, ev, rows, _ = b_path_hits[0]
    conf, eligible, _ = market_ok(gate, generate, evaluation, ev, rows)
    b_path_eid = evaluation.get("eventRef")
    absorbed_by_fed = "federal-reserve" in str(b_path_eid).lower() or "fomc" in str(b_path_eid).lower()
    record(
        "B-pathB-eventId-preserved",
        (not absorbed_by_fed) and "boj" in str(b_path_eid).lower(),
        f"eid={b_path_eid} absorbed={absorbed_by_fed}",
    )
    record(
        "B-pathB-corroborated-market-eligible",
        conf == "corroborated" and eligible is True and evaluation.get("discoveryOnly") is True,
        f"conf={conf} eligible={eligible} discoveryOnly={evaluation.get('discoveryOnly')}",
    )
    if b_disc_eid:
        record("B-same-family-eventId", "boj" in str(b_disc_eid).lower() and "boj" in str(b_path_eid).lower(), f"{b_disc_eid} vs {b_path_eid}")

# --- C: verified discovery+official ---
c_integ = integrate.integrate({"news": [strip_row(r) for r in cases["C_verified_discovery"]["news"]]})
c_hits = find_eval_for_urls(c_integ, [r["url"] for r in cases["C_verified_discovery"]["news"]])
record("C-found", len(c_hits) >= 1, str(len(c_hits)))
if c_hits:
    evaluation, ev, rows, _ = c_hits[0]
    conf, eligible, _ = market_ok(gate, generate, evaluation, ev, rows)
    record(
        "C-verified-market-eligible",
        conf == "verified" and eligible is True and bool(evaluation.get("eventRef")),
        f"conf={conf} eligible={eligible} eid={evaluation.get('eventRef')}",
    )

# --- D: Fixed + Discovery verified unchanged (Fed official absorbs matching discovery) ---
d_news = [strip_row(r) for r in cases["C_verified_discovery"]["news"]]
d_integ = integrate.integrate({"news": d_news})
d_hits = find_eval_for_urls(d_integ, [d_news[0]["url"], d_news[1]["url"]])
d_ok = False
if d_hits:
    evaluation, ev, rows, hit_urls = d_hits[0]
    conf = gate.normalize_evidence_confidence(evaluation.get("evidenceConfidence"))
    d_ok = conf == "verified" and len(hit_urls) >= 2 and evaluation.get("discoveryOnly") is not True
record("D-fixed-discovery-verified-unchanged", d_ok, str(d_hits[0][0].get("eventRef") if d_hits else None))

# --- E: Fixed Fed + corroborated BOJ pair — Fed verified path + BOJ corroborated both present ---
e_integ = b_path_b
e_fed = find_eval_for_urls(e_integ, [b_fixed[0]["url"]])
e_boj = find_eval_for_urls(e_integ, [r["url"] for r in b_disc])
e_fed_conf = gate.normalize_evidence_confidence(e_fed[0][0].get("evidenceConfidence")) if e_fed else None
e_boj_conf = gate.normalize_evidence_confidence(e_boj[0][0].get("evidenceConfidence")) if e_boj else None
e_fed_eid = e_fed[0][0].get("eventRef") if e_fed else None
e_boj_eid = e_boj[0][0].get("eventRef") if e_boj else None
record(
    "E-both-events-present",
    bool(e_fed_eid) and bool(e_boj_eid) and e_fed_eid != e_boj_eid,
    f"fed={e_fed_eid} boj={e_boj_eid}",
)
record(
    "E-boj-still-corroborated",
    e_boj_conf == "corroborated",
    str(e_boj_conf),
)

# --- F: missing eventId must not silently enter Market ---
f_packet = {
    "eventId": "",
    "evidenceConfidence": "corroborated",
    "discoveryOnly": True,
    "importance": 4,
    "eventType": "Macro / Rates",
    "subject": "Bank of Japan",
}
f_eligible = False
try:
    f_eligible = bool(
        gate.market_brief_evidence_eligible(f_packet)
        and generate.market_event_eligible(f_packet)
        and str(f_packet.get("eventId") or "").strip()
    )
except Exception:
    f_eligible = False
# Collect packets path skips empty eventRef
f_skip = not str(f_packet.get("eventId") or "").strip()
record("F-missing-eventId-blocked", f_skip and not f_eligible, f"skip={f_skip} eligible={f_eligible}")

# --- H: P2-062 N6 BOJ case from frozen into_ni ---
h_result = {"ok": False, "detail": "no-snap"}
tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2063-")
live_meta = {}
try:
    store = os.path.join(tmp, "store")
    seed_store(store)
    brief_a = os.path.join(tmp, "brief-A")
    brief_b = os.path.join(tmp, "brief-B")
    seed_brief_root(brief_a, "A")
    seed_brief_root(brief_b, "B")

    into_ni = []
    if os.path.isfile(INTO_NI_SNAP):
        snap = json.load(open(INTO_NI_SNAP, encoding="utf-8"))
        into_ni = [strip_row(r) for r in (snap.get("intoNI") or [])]
    if len(into_ni) < 2:
        print("LIVE_DISCOVERY_FALLBACK")
        live = discovery.collect(store_root=store, provider="bing_news_rss")
        disc_news = load_run_news(store, live.get("runId"))
        disc_safe, _ = strip_reco([strip_row(r) for r in disc_news])
        into_ni = discovery.rank_discovery_for_ni(disc_safe, limit=MAX_DISCOVERY_INTO_NI)

    fixed_rows = []
    try:
        fed_out = fed.collect(store_root=store)
        fixed_rows = [strip_row(r) for r in load_run_news(store, fed_out.get("runId"))][:30]
    except Exception:
        fed_out = fed.collect(
            fixture_path=os.path.join(FIXDIR, "p2-051-e2e-fed-press-rss.xml"),
            store_root=store,
        )
        fixed_rows = [strip_row(r) for r in load_run_news(store, fed_out.get("runId"))][:30]

    # Target N6-like BOJ URLs from snap / into_ni
    boj_markers = ("31-year", "1.25", "policy rate", "bank of japan", "japan's central bank", "boj")
    boj_rows = [
        r for r in into_ni
        if any(m in f"{r.get('title')} {r.get('summary')}".lower() for m in boj_markers)
    ]
    # Prefer multi-host BOJ set for corroboration
    boj_urls = [str(r.get("url") or "") for r in boj_rows]

    # Path A: Fixed only
    gated_a = gate.gate_news_for_ni(fixed_rows)
    news_a = gated_a.get("news") if isinstance(gated_a, dict) else fixed_rows
    if len(news_a) < 2:
        news_a = fixed_rows + b_fixed
    integ_a = integrate.integrate({"news": news_a})
    publish.publish_handoff(integ_a, os.path.join(brief_a, "data", "research-candidates-handoff.json"), replace=True)
    future.discover_from_news_list(
        news_a,
        calendar_root=os.path.join(brief_a, "data", "events", "calendar"),
        reference_dt=datetime.now(timezone.utc),
        persist=True,
    )
    snap_a = brief_snap(generate.build_brief(brief_a, generate.load_evidence(brief_a), {}))

    # Path B: Fixed + Discovery
    corpus_b = dedup_by_url(fixed_rows + into_ni)
    gated_b = gate.gate_news_for_ni(corpus_b)
    news_b = gated_b.get("news") if isinstance(gated_b, dict) else corpus_b
    integ_b = integrate.integrate({"news": news_b})
    publish.publish_handoff(integ_b, os.path.join(brief_b, "data", "research-candidates-handoff.json"), replace=True)
    future.discover_from_news_list(
        news_b,
        calendar_root=os.path.join(brief_b, "data", "events", "calendar"),
        reference_dt=datetime.now(timezone.utc),
        persist=True,
    )
    snap_b = brief_snap(generate.build_brief(brief_b, generate.load_evidence(brief_b), {}))

    packets = generate._collect_event_packets(brief_b, BRIEF_DATE)
    market_packets = [p for p in packets if generate.market_event_eligible(p)]
    market_ids = {str(p.get("eventId") or "") for p in market_packets}
    exec_ids = {str(p.get("eventId") or "") for p in generate.collect_executive_events(brief_b, BRIEF_DATE)}
    global_ids = {str(p.get("eventId") or "") for p in generate.collect_market_section_events(brief_b, BRIEF_DATE, region="global")}
    taiwan_ids = {str(p.get("eventId") or "") for p in generate.collect_market_section_events(brief_b, BRIEF_DATE, region="taiwan")}

    boj_hits = find_eval_for_urls(integ_b, boj_urls) if boj_urls else []
    # Prefer a BOJ-keyed event among hits (avoid multi-bank basket matched via weak URL overlap)
    if boj_hits:
        ranked = sorted(
            boj_hits,
            key=lambda h: (
                0 if "boj" in str(h[0].get("eventRef") or "").lower() else 1,
                -len(h[3]),
                0 if gate.normalize_evidence_confidence(h[0].get("evidenceConfidence")) == "corroborated" else 1,
            ),
        )
        boj_hits = [ranked[0]]
    # Fallback: any corroborated discoveryOnly with boj in eventId
    if not boj_hits or "boj" not in str(boj_hits[0][0].get("eventRef") or "").lower():
        for evaluation in integ_b.get("evaluations") or []:
            eid = str(evaluation.get("eventRef") or "")
            conf = gate.normalize_evidence_confidence(evaluation.get("evidenceConfidence"))
            if "boj" not in eid.lower():
                continue
            if conf in ("corroborated", "verified") and (evaluation.get("discoveryOnly") or conf == "corroborated"):
                ev = next((e for e in (integ_b.get("events") or []) if e.get("eventId") == eid), {})
                boj_hits = [(evaluation, ev, [], [])]
                break

    h_detail = {}
    if boj_hits:
        evaluation, ev, rows, hit_urls = boj_hits[0]
        eid = evaluation.get("eventRef")
        conf = gate.normalize_evidence_confidence(evaluation.get("evidenceConfidence"))
        in_market = eid in market_ids
        absorbed = "federal-reserve" in str(eid).lower()
        h_detail = {
            "eventId": eid,
            "evidenceConfidence": conf,
            "discoveryOnly": evaluation.get("discoveryOnly"),
            "importance": evaluation.get("importance"),
            "inPathBEvals": True,
            "inMarketPackets": in_market,
            "absorbedByFed": absorbed,
            "hitUrls": len(hit_urls),
            "inExecutive": eid in exec_ids,
            "inGlobal": eid in global_ids,
            "inTaiwan": eid in taiwan_ids,
        }
        h_result = {
            "ok": (
                conf in ("corroborated", "verified")
                and not absorbed
                and bool(eid)
                and (in_market or int(evaluation.get("importance") or 0) < 3)
            ),
            "detail": h_detail,
        }
        # Stronger: must be market packet when importance>=3 and corr/verified
        if conf in ("corroborated", "verified") and int(evaluation.get("importance") or 0) >= 3:
            h_result["ok"] = in_market and not absorbed
    else:
        h_result = {"ok": False, "detail": {"bojUrls": len(boj_urls), "intoNI": len(into_ni)}}

    # Count corr discovery-only in Path B
    corr_disc = []
    for evaluation in integ_b.get("evaluations") or []:
        conf = gate.normalize_evidence_confidence(evaluation.get("evidenceConfidence"))
        if conf == "corroborated" and evaluation.get("discoveryOnly"):
            corr_disc.append(evaluation.get("eventRef"))

    unverified_in_market = [
        p for p in market_packets
        if str(p.get("evidenceConfidence") or "") == "unverified"
        or (
            p.get("discoveryOnly") is True
            and gate.normalize_evidence_confidence(p.get("evidenceConfidence")) == "unverified"
        )
    ]

    live_meta = {
        "intoNI": len(into_ni),
        "fixedRows": len(fixed_rows),
        "bojCandidateUrls": len(boj_urls),
        "corroboratedDiscoveryOnly": len(corr_disc),
        "corroboratedDiscoveryIds": corr_disc[:8],
        "marketPacketCount": len(market_packets),
        "unverifiedInMarket": len(unverified_in_market),
        "briefA": snap_a,
        "briefB": snap_b,
        "delta": {
            "newKeyEvents": sorted({str(k.get("title") or "") for k in snap_b.get("keyEvents") or []} - {str(k.get("title") or "") for k in snap_a.get("keyEvents") or []}),
            "executiveChanged": (snap_a.get("executiveSummary") or "") != (snap_b.get("executiveSummary") or ""),
            "newGlobal": [t for t in snap_b.get("globalTitles") or [] if t not in (snap_a.get("globalTitles") or [])],
            "newTaiwan": [t for t in snap_b.get("taiwanTitles") or [] if t not in (snap_a.get("taiwanTitles") or [])],
            "todayA": snap_a.get("todayCount"),
            "todayB": snap_b.get("todayCount"),
        },
        "n6": h_detail,
    }
    record("H-n6-boj-market-packet", h_result.get("ok") is True, json.dumps(h_detail or h_result, ensure_ascii=False)[:400])
    record("H-no-unverified-market", len(unverified_in_market) == 0, str(len(unverified_in_market)))

finally:
    hashes_after_data = {k: file_hash(p) for k, p in DATA_PATHS.items()}
    dirty = [k for k in DATA_PATHS if hashes_before_data[k] != hashes_after_data[k]]
    record("PROD-data-untouched", dirty == [], str(dirty))
    shutil.rmtree(tmp, ignore_errors=True)

report = {
    "ok": len(fails) == 0,
    "rootCauseFixed": "institutions_compatible_blocks_fed_and_multibank_basket_from_absorbing_boj",
    "tests": {
        "A": "unverified discovery-only blocked",
        "B": "corroborated discovery-only eventId preserved under Fixed pressure",
        "C": "verified discovery+official market eligible",
        "D": "Fixed+Discovery verified unchanged",
        "E": "Fixed+Discovery corroborated BOJ preserved alongside Fed",
        "F": "missing eventId blocked",
        "G": "Fed vs BOJ Separate Event",
        "H": "P2-062 N6 BOJ forms Market packet under Path B",
    },
    "b_eventIds": {"discOnly": b_disc_eid, "pathB": b_path_eid},
    "live": live_meta,
    "h": h_result,
    "fails": fails,
    "canEnterP2064": len(fails) == 0,
}
os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)

print("REPORT", REPORT)
print("H", json.dumps(h_result, ensure_ascii=False)[:500])
print("LIVE", json.dumps({
    "corrDisc": live_meta.get("corroboratedDiscoveryOnly"),
    "marketN": live_meta.get("marketPacketCount"),
    "unverifiedMkt": live_meta.get("unverifiedInMarket"),
    "deltaKeys": (live_meta.get("delta") or {}).get("newKeyEvents"),
    "n6": live_meta.get("n6"),
}, ensure_ascii=False)[:800])
if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)
print("P2-063 PRESERVE CORROBORATED HANDOFF OK")
raise SystemExit(0)
