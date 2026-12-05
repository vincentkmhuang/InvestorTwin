# P2-071 — Path B Corroborated Preservation (positive regression).
# Discovery-only BOJ (2 independent publishers) must survive Fixed+Discovery
# handoff and remain Market-eligible as corroborated — never verified / FACT.
# Does not change queries, adapters, promotion thresholds, Brief, Today, or schema.
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import sys
import tempfile
from datetime import datetime, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS = os.path.join(ROOT, "scripts")
FIX = os.path.join(ROOT, "tests", "fixtures", "p2-071-path-b-corroborated.json")
REPORT = os.path.join(ROOT, "tmp", "p2-071-path-b-corroborated.json")
BRIEF_DATE = "2026-09-18"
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


def dedup_by_url(rows):
    out, seen = [], set()
    for row in rows or []:
        url = str(row.get("url") or "").strip()
        if not url or url in seen:
            continue
        seen.add(url)
        out.append(row)
    return out


def seed_brief_root(brief_root):
    if os.path.isdir(brief_root):
        shutil.rmtree(brief_root, ignore_errors=True)
    os.makedirs(os.path.join(brief_root, "data"), exist_ok=True)
    src_ev = os.path.join(ROOT, "data", "evidence")
    if os.path.isdir(src_ev):
        shutil.copytree(src_ev, os.path.join(brief_root, "data", "evidence"))
    run_id = "run-p2071-pathb"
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
    with open(os.path.join(brief_root, "data", "morning-brief.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump({
            "date": BRIEF_DATE,
            "executiveSummary": "seed",
            "macroDecisionLens": [],
            "marketTemperature": {},
            "globalMarketAndNews": {"summary": "", "items": []},
            "taiwanMarketAndNews": {"summary": "", "items": []},
            "aiIndustryHighlights": [],
            "upcomingEvents": [],
            "today3Things": [],
            "opportunityRadar": [],
            "opportunityRadarException": False,
        }, handle)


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
        hit_urls = [
            str(r.get("url") or "")
            for r in rows
            if r and str(r.get("url") or "") in url_set
        ]
        if hit_urls:
            hits.append((evaluation, ev, rows, hit_urls))
    return hits


def fact_claims(evaluation):
    impact = evaluation.get("impact") if isinstance(evaluation.get("impact"), dict) else {}
    status = impact.get("evidenceStatus") if isinstance(impact.get("evidenceStatus"), dict) else {}
    out = []
    for row in status.get("FACT") or []:
        if isinstance(row, dict):
            text = str(row.get("claim") or "").strip()
        else:
            text = str(row or "").strip()
        if text and not text.startswith("Discovery unverified"):
            out.append(text)
    return out


fixture = json.load(open(FIX, encoding="utf-8"))
path_b = fixture["pathB"]
safety = fixture["safety"]

linker = load_py("link_p2071", "link-news-events.py")
gate = load_py("gate_p2071", "discovery-safety-gate.py")
integrate = load_py("integ_p2071", "integrate-news-event-evaluation.py")
publish = load_py("pub_p2071", "publish-research-candidates-handoff.py")
generate = load_py("brief_p2071", "generate-morning-brief.py")

disc_news = [strip_row(r) for r in path_b["discovery"]]
fixed_news = [strip_row(r) for r in path_b["fixed"]]
disc_urls = [r["url"] for r in disc_news]

# --- 1) Discovery-only baseline: corroborated ---
disc_only = integrate.integrate({"news": disc_news})
disc_hits = find_eval_for_urls(disc_only, disc_urls)
record("T1-disc-only-found", len(disc_hits) >= 1, str(len(disc_hits)))
disc_eid = None
disc_eval = None
if disc_hits:
    disc_eval, disc_ev, disc_rows, _ = disc_hits[0]
    disc_eid = disc_eval.get("eventRef")
    conf = gate.normalize_evidence_confidence(disc_eval.get("evidenceConfidence"))
    record(
        "T1b-disc-only-corroborated",
        conf == "corroborated"
        and disc_eval.get("discoveryOnly") is True
        and "boj" in str(disc_eid).lower(),
        f"conf={conf} do={disc_eval.get('discoveryOnly')} eid={disc_eid}",
    )
    record("T1c-not-verified", conf != "verified" and disc_eval.get("hasOfficialSource") is not True, str(conf))
    record("T1d-no-research-candidate", len(disc_only.get("researchCandidates") or []) == 0, str(disc_only.get("researchCandidates")))
    record("T1e-no-auto-FACT", fact_claims(disc_eval) == [], str(fact_claims(disc_eval)[:2]))

# --- 2) Path B: Fixed + Discovery single integrate ---
path_news = dedup_by_url(fixed_news + disc_news)
path_integ = integrate.integrate({"news": path_news})
path_hits = find_eval_for_urls(path_integ, disc_urls)
record("T2-pathB-found", len(path_hits) >= 1, str(len(path_hits)))
path_eid = None
path_eval = None
path_ev = None
path_rows = None
if path_hits:
    path_eval, path_ev, path_rows, hit_urls = path_hits[0]
    path_eid = path_eval.get("eventRef")
    conf = gate.normalize_evidence_confidence(path_eval.get("evidenceConfidence"))
    absorbed = "federal-reserve" in str(path_eid).lower() or "fomc" in str(path_eid).lower()
    record(
        "T2b-pathB-eventId-preserved",
        (not absorbed) and "boj" in str(path_eid).lower() and len(hit_urls) >= 2,
        f"eid={path_eid} hits={len(hit_urls)} absorbed={absorbed}",
    )
    record(
        "T2c-pathB-corroborated",
        conf == "corroborated" and path_eval.get("discoveryOnly") is True,
        f"conf={conf} do={path_eval.get('discoveryOnly')}",
    )
    record("T2d-pathB-not-verified", conf != "verified", str(conf))
    record(
        "T2e-discovery-not-official",
        path_eval.get("hasOfficialSource") is not True
        and all(str(r.get("provenance") or "") == "discovery" for r in path_rows if r.get("sourceId") == "web-discovery-daily"),
        f"hasOfficial={path_eval.get('hasOfficialSource')}",
    )
    record("T2f-same-family-as-disc-only", disc_eid and "boj" in str(disc_eid).lower() and "boj" in str(path_eid).lower(), f"{disc_eid} vs {path_eid}")
    record("T2g-no-research-from-corroborated", len(path_integ.get("researchCandidates") or []) == 0 or all(
        c.get("eventRef") != path_eid for c in (path_integ.get("researchCandidates") or [])
    ), str(path_integ.get("researchCandidates")))
    record("T2h-no-auto-FACT", fact_claims(path_eval) == [], str(fact_claims(path_eval)[:2]))

# Fed Fixed still present as separate event
fed_hits = find_eval_for_urls(path_integ, [fixed_news[0]["url"]])
fed_eid = fed_hits[0][0].get("eventRef") if fed_hits else None
record(
    "T2i-fed-boj-separate",
    bool(fed_eid) and bool(path_eid) and fed_eid != path_eid,
    f"fed={fed_eid} boj={path_eid}",
)

# --- 3) Handoff publish Path B (replace) then confirm eval survives ---
with tempfile.TemporaryDirectory(prefix="InvestorTwin-P2071-") as tmp:
    handoff_path = os.path.join(tmp, "research-candidates-handoff.json")
    brief_root = os.path.join(tmp, "brief")
    seed_brief_root(brief_root)
    publish.publish_handoff(path_integ, handoff_path, replace=True)
    handoff = json.load(open(handoff_path, encoding="utf-8"))
    # Copy handoff into brief root where generate expects it
    shutil.copy2(handoff_path, os.path.join(brief_root, "data", "research-candidates-handoff.json"))

    ho_evals = handoff.get("evaluations") or []
    ho_hit = next((e for e in ho_evals if e.get("eventRef") == path_eid), None)
    record("T3-handoff-eval-present", ho_hit is not None, f"eid={path_eid}")
    if ho_hit:
        conf = gate.normalize_evidence_confidence(ho_hit.get("evidenceConfidence"))
        record(
            "T3b-handoff-still-corroborated",
            conf == "corroborated" and ho_hit.get("discoveryOnly") is True,
            f"conf={conf} do={ho_hit.get('discoveryOnly')}",
        )
        record("T3c-handoff-not-verified", conf != "verified", str(conf))

    # Two-step handoff: Fixed-only publish then Discovery-only merge must keep BOJ
    fixed_only = integrate.integrate({"news": fixed_news + [strip_row(safety["singleSourceDiscovery"][1])]})
    # need 2+ fixed-ish rows — use fixed + filler festival from safety
    filler = strip_row(safety["singleSourceDiscovery"][1])
    filler["sourceId"] = "cna-finance-rss"
    filler.pop("provenance", None)
    filler.pop("factConfidence", None)
    fixed_only = integrate.integrate({"news": dedup_by_url(fixed_news + [filler])})
    publish.publish_handoff(fixed_only, handoff_path, replace=True)
    disc_only_pub = integrate.integrate({"news": disc_news})
    publish.publish_handoff(disc_only_pub, handoff_path, replace=False)
    merged_ho = json.load(open(handoff_path, encoding="utf-8"))
    merged_eids = {e.get("eventRef") for e in (merged_ho.get("evaluations") or [])}
    # BOJ eventRef from disc-only publish
    disc_pub_hits = find_eval_for_urls(disc_only_pub, disc_urls)
    disc_pub_eid = disc_pub_hits[0][0].get("eventRef") if disc_pub_hits else None
    record(
        "T3d-two-step-merge-preserves-boj",
        disc_pub_eid in merged_eids,
        f"eid={disc_pub_eid} present={disc_pub_eid in merged_eids}",
    )

    # Re-publish Path B handoff for market packet collection
    publish.publish_handoff(path_integ, handoff_path, replace=True)
    shutil.copy2(handoff_path, os.path.join(brief_root, "data", "research-candidates-handoff.json"))
    packets = generate._collect_event_packets(brief_root, BRIEF_DATE)
    market = [p for p in packets if generate.market_event_eligible(p)]
    market_hit = [
        p for p in market
        if p.get("eventId") == path_eid
        or "boj" in str(p.get("eventId") or "").lower()
    ]
    record("T4-market-packet-present", len(market_hit) >= 1, f"market={len(market)} bojHits={len(market_hit)}")
    if market_hit:
        p = market_hit[0]
        conf = gate.normalize_evidence_confidence(p.get("evidenceConfidence"))
        record(
            "T4b-market-packet-corroborated-discoveryOnly",
            conf == "corroborated" and p.get("discoveryOnly") is True,
            f"conf={conf} do={p.get('discoveryOnly')} eid={p.get('eventId')}",
        )
        record("T4c-market-not-verified", conf != "verified", str(conf))
    bad_unverified = [
        p for p in market
        if p.get("discoveryOnly") is True
        and gate.normalize_evidence_confidence(p.get("evidenceConfidence")) == "unverified"
    ]
    record("T4d-no-unverified-discoveryOnly-in-market", len(bad_unverified) == 0, str(len(bad_unverified)))

# --- 4) Safety regressions ---
single = integrate.integrate({"news": [strip_row(r) for r in safety["singleSourceDiscovery"]]})
single_hits = find_eval_for_urls(single, [safety["singleSourceDiscovery"][0]["url"]])
if single_hits:
    evaluation, ev, rows, _ = single_hits[0]
    conf = gate.normalize_evidence_confidence(evaluation.get("evidenceConfidence"))
    packet = {
        "eventId": evaluation.get("eventRef"),
        "evidenceConfidence": conf,
        "discoveryOnly": evaluation.get("discoveryOnly"),
        "importance": evaluation.get("importance") or 4,
        "eventType": ev.get("eventType"),
        "subject": ev.get("subject"),
    }
    eligible = gate.market_brief_evidence_eligible(packet)
    record(
        "S1-single-source-not-market",
        conf == "unverified" and eligible is False and evaluation.get("discoveryOnly") is True,
        f"conf={conf} eligible={eligible}",
    )
else:
    record("S1-single-source-not-market", False, "not found")

fed_boj = linker.link({"news": [strip_row(r) for r in safety["fedVsBoj"]]})
fed_boj_rel = (fed_boj.get("links") or [{}])[0].get("relation")
record(
    "S2-fed-ne-boj",
    fed_boj_rel == "Separate Event" and len(fed_boj.get("events") or []) >= 2,
    f"rel={fed_boj_rel} n={len(fed_boj.get('events') or [])}",
)

boj_mops = linker.link({"news": [strip_row(r) for r in safety["bojVsMops"]]})
boj_mops_rel = (boj_mops.get("links") or [{}])[0].get("relation")
record(
    "S3-boj-ne-mops",
    boj_mops_rel == "Separate Event" and len(boj_mops.get("events") or []) >= 2,
    f"rel={boj_mops_rel} n={len(boj_mops.get('events') or [])}",
)

record(
    "S4-corroborated-ne-verified",
    gate.normalize_evidence_confidence("corroborated") != "verified"
    and gate.normalize_evidence_confidence("verified") == "verified",
    "ok",
)

report = {
    "ok": len(fails) == 0,
    "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    "pathB": {
        "discOnlyEventId": disc_eid,
        "pathBEventId": path_eid,
        "fedEventId": fed_eid,
        "evidenceConfidence": gate.normalize_evidence_confidence(path_eval.get("evidenceConfidence")) if path_eval else None,
        "discoveryOnly": path_eval.get("discoveryOnly") if path_eval else None,
    },
    "fails": fails,
}
os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)
print("REPORT", REPORT)
if fails:
    print("FAIL_COUNT", len(fails))
    for item in fails:
        print(" ", item)
    raise SystemExit(1)
print("P2-071 PATH B CORROBORATED PRESERVATION OK")
raise SystemExit(0)
