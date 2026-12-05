# P2-072 — Discovery Incremental Value Audit (isolated).
# Compares Fixed-only vs Fixed+Discovery Morning Brief using First-Enable day
# artifacts already on disk. Does NOT re-fetch Discovery or change production.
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

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS = os.path.join(ROOT, "scripts")
REPORT = os.path.join(ROOT, "tmp", "p2-072-incremental-value.json")
BRIEF_DATE = "2026-09-19"
KEEP = (
    "id", "source", "sourceId", "title", "publishedTime", "published", "url",
    "summary", "subject", "eventRef", "provenance", "factConfidence",
)
TW_MARKERS = re.compile(
    r"外資|三大法人|投信|自營|出口|財報|營收|半導體|台積|AI|供應鏈|金管會|央行|政策|散熱|緯穎|輝達|NVIDIA",
    re.I,
)


def load_py(name, filename):
    path = os.path.join(SCRIPTS, filename)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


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
        if not name.endswith(".json"):
            continue
        row = json.load(open(os.path.join(norm, name), encoding="utf-8"))
        if isinstance(row, dict):
            rows.append(row)
        elif isinstance(row, list):
            rows.extend([r for r in row if isinstance(r, dict)])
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


def seed_brief_root(brief_root, handoff, calendar_events):
    if os.path.isdir(brief_root):
        shutil.rmtree(brief_root, ignore_errors=True)
    os.makedirs(os.path.join(brief_root, "data"), exist_ok=True)
    src_ev = os.path.join(ROOT, "data", "evidence")
    if os.path.isdir(src_ev):
        shutil.copytree(src_ev, os.path.join(brief_root, "data", "evidence"))
    run_id = "run-p2072-audit"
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
            "capturedAt": f"{BRIEF_DATE}T14:54:00Z",
            "expectedAsOf": BRIEF_DATE,
            "writesBrief": False,
            "statuses": statuses,
        }, handle)
    with open(
        os.path.join(brief_root, "data", "research-candidates-handoff.json"),
        "w", encoding="utf-8", newline="\n",
    ) as handle:
        json.dump(handoff, handle, ensure_ascii=False, indent=2)
    cal = os.path.join(brief_root, "data", "events", "calendar")
    os.makedirs(os.path.join(cal, "by-id"), exist_ok=True)
    events = {}
    for row in calendar_events or []:
        if not isinstance(row, dict) or not row.get("eventId"):
            continue
        eid = row["eventId"]
        events[eid] = row
        safe = re.sub(r"[^a-zA-Z0-9_-]+", "_", eid)[:100]
        with open(os.path.join(cal, "by-id", safe + ".json"), "w", encoding="utf-8", newline="\n") as handle:
            json.dump(row, handle, ensure_ascii=False, indent=2)
    with open(os.path.join(cal, "index.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump(
            {"schemaVersion": "1.0", "updatedAt": f"{BRIEF_DATE}T14:54:00Z", "events": events},
            handle,
            ensure_ascii=False,
            indent=2,
        )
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


def build_path(label, news_list, generate, integrate, future, gate, tmp_parent):
    news = dedup_url([strip_row(n) for n in news_list])
    if len(news) < 2:
        raise SystemExit(f"{label}: need >=2 news, got {len(news)}")
    integ = integrate.integrate({"news": news})
    cal_result = future.discover_from_news_list(
        news,
        calendar_root=None,
        reference_dt=datetime(2026, 9, 19, 14, 54, tzinfo=timezone.utc),
        persist=False,
    )
    cal_events = cal_result.get("candidates") if isinstance(cal_result, dict) else cal_result
    if isinstance(cal_result, dict) and not cal_events:
        cal_events = list((cal_result.get("events") or {}).values()) if isinstance(cal_result.get("events"), dict) else []
    brief_root = os.path.join(tmp_parent, label)
    seed_brief_root(brief_root, integ, cal_events or [])
    brief = generate.build_brief(brief_root, generate.load_evidence(brief_root), {})
    sel = brief.get("_selection") or {}
    gl = (brief.get("globalMarketAndNews") or {}).get("items") or []
    tw = (brief.get("taiwanMarketAndNews") or {}).get("items") or []
    ke = list(brief.get("upcomingEvents") or [])
    today = list(brief.get("today3Things") or [])
    packets = generate._collect_event_packets(brief_root, BRIEF_DATE)
    market = [p for p in packets if generate.market_event_eligible(p)]

    evals = integ.get("evaluations") or []
    events = {e.get("eventId"): e for e in (integ.get("events") or [])}
    news_by = {}
    for n in integ.get("news") or []:
        for key in (n.get("id"), n.get("url")):
            if key:
                news_by[str(key)] = n

    disc_evals = []
    for evl in evals:
        conf = gate.normalize_evidence_confidence(evl.get("evidenceConfidence"))
        do = evl.get("discoveryOnly") is True
        eid = evl.get("eventRef")
        ev = events.get(eid) or {}
        refs = ev.get("newsRefs") or []
        rows = [news_by.get(str(r)) for r in refs if news_by.get(str(r))]
        titles = [str(r.get("title") or "")[:120] for r in rows if r]
        hosts = sorted({
            (r.get("source") or "") for r in rows if r
        })
        in_market = any(p.get("eventId") == eid for p in market)
        disc_evals.append({
            "eventId": eid,
            "title": titles[0] if titles else str(ev.get("what") or "")[:120],
            "titles": titles[:3],
            "evidenceConfidence": conf,
            "discoveryOnly": do,
            "promotionBlocked": evl.get("promotionBlocked"),
            "promotionReason": evl.get("promotionReason"),
            "importance": evl.get("importance"),
            "hosts": hosts,
            "inMarket": in_market,
            "subject": ev.get("subject"),
            "eventType": ev.get("eventType"),
        })

    return {
        "label": label,
        "newsCount": len(news),
        "evalCount": len(evals),
        "eventCount": len(events),
        "calendarCount": len(cal_events or []),
        "executiveSummary": str(brief.get("executiveSummary") or "")[:320],
        "executiveIds": [
            str((x.get("eventId") if isinstance(x, dict) else x) or "")
            for x in (sel.get("executiveEvents") or [])
        ][:5],
        "global": [
            {
                "title": str(i.get("newsTitle") or i.get("title") or "")[:160],
                "source": i.get("source"),
                "eventRef": i.get("eventRef"),
            }
            for i in gl if isinstance(i, dict)
        ],
        "taiwan": [
            {
                "title": str(i.get("newsTitle") or i.get("title") or "")[:160],
                "source": i.get("source"),
                "eventRef": i.get("eventRef"),
                "eventType": i.get("eventType"),
                "twMarker": bool(TW_MARKERS.search(str(i.get("newsTitle") or "") + str(i.get("title") or ""))),
            }
            for i in tw if isinstance(i, dict)
        ],
        "keyEvents": [
            {
                "title": str(i.get("title") or "")[:160],
                "eventId": i.get("eventId"),
                "provenance": i.get("provenance"),
                "confidence": i.get("evidenceConfidence") or i.get("confidence"),
            }
            for i in ke if isinstance(i, dict)
        ],
        "todayCount": len(today),
        "today": [str(t.get("title") or t.get("text") or "")[:180] for t in today if isinstance(t, dict)],
        "market": [
            {
                "eventId": p.get("eventId"),
                "title": str(p.get("newsTitle") or p.get("title") or p.get("subject") or "")[:140],
                "evidenceConfidence": p.get("evidenceConfidence"),
                "discoveryOnly": p.get("discoveryOnly"),
                "source": p.get("source"),
            }
            for p in market
        ],
        "discoveryEvals": [e for e in disc_evals if e.get("discoveryOnly")],
        "allEvals": disc_evals,
    }


discovery_mod = load_py("disc_p2072", "collect-web-discovery.py")
integrate = load_py("integ_p2072", "integrate-news-event-evaluation.py")
generate = load_py("brief_p2072", "generate-morning-brief.py")
gate = load_py("gate_p2072", "discovery-safety-gate.py")
future = load_py("future_p2072", "future-event-discovery.py")

# Fixed corpus: First-Enable day fixed runs with normalized > 0
fixed_news = []
runs_root = os.path.join(ROOT, "data", "news", "runs")
for run_id in sorted(os.listdir(runs_root)):
    if not run_id.startswith("run-20260919T145"):
        continue
    meta_path = os.path.join(runs_root, run_id, "run.json")
    if not os.path.isfile(meta_path):
        continue
    meta = json.load(open(meta_path, encoding="utf-8"))
    if meta.get("sourceId") == "web-discovery-daily":
        continue
    if int(meta.get("normalizedCount") or 0) <= 0:
        continue
    for row in load_run_news(run_id):
        fixed_news.append(strip_row(row))
fixed_news = dedup_url(fixed_news)

# Discovery intoNI=20 from First-Enable discovery run (no re-fetch)
disc_run = "run-20260919T145344425Z-0011"
disc_all = []
for row in load_run_news(disc_run):
    r = strip_row(row)
    r["sourceId"] = "web-discovery-daily"
    r["provenance"] = "discovery"
    r["factConfidence"] = "unverified"
    disc_all.append(r)
disc_into = discovery_mod.rank_discovery_for_ni(disc_all, limit=20)
disc_into = dedup_url([strip_row(r) for r in disc_into])

print(
    "CORPUS",
    "fixed", len(fixed_news),
    "disc_norm", len(disc_all),
    "disc_intoNI", len(disc_into),
)

with tempfile.TemporaryDirectory(prefix="InvestorTwin-P2072-") as tmp:
    fixed_only = build_path(
        "fixed-only", fixed_news, generate, integrate, future, gate, tmp,
    )
    combined_news = dedup_url(fixed_news + disc_into)
    fixed_plus = build_path(
        "fixed-plus-discovery", combined_news, generate, integrate, future, gate, tmp,
    )

# --- Diff ---
fixed_global_titles = {i["title"] for i in fixed_only["global"]}
plus_global_new = [i for i in fixed_plus["global"] if i["title"] not in fixed_global_titles]
fixed_tw_titles = {i["title"] for i in fixed_only["taiwan"]}
plus_tw_new = [i for i in fixed_plus["taiwan"] if i["title"] not in fixed_tw_titles]
fixed_ke = {i.get("eventId") or i.get("title") for i in fixed_only["keyEvents"]}
plus_ke_new = [
    i for i in fixed_plus["keyEvents"]
    if (i.get("eventId") or i.get("title")) not in fixed_ke
]
fixed_exec = fixed_only["executiveSummary"]
plus_exec = fixed_plus["executiveSummary"]
exec_changed = fixed_exec != plus_exec

# Discovery-only eval classification
disc_evals = fixed_plus.get("discoveryEvals") or []
noise, novel_waiting, valuable_landed = [], [], []
for e in disc_evals:
    conf = e.get("evidenceConfidence")
    title = e.get("title") or ""
    low = title.lower()
    is_noiseish = any(tok in low for tok in (
        "kenya", "azerbaijan", "egypt", "nigeria", "cbn", "bybit", "crypto",
        "festival", "parking", "al-maghrib", "morocco",
    )) or (e.get("importance") or 0) <= 1
    if e.get("inMarket") and conf in ("corroborated", "verified"):
        valuable_landed.append(e)
    elif conf == "unverified" and not e.get("promotionBlocked") and not is_noiseish:
        novel_waiting.append(e)
    elif is_noiseish or e.get("promotionBlocked") or conf == "unverified":
        noise.append(e)
    else:
        novel_waiting.append(e)

# Missed-if-no-discovery: items in plus market/KE/global that are discoveryOnly or only in plus
missed = []
for p in fixed_plus["market"]:
    if p.get("discoveryOnly") is True:
        missed.append({
            "event": p.get("title"),
            "eventId": p.get("eventId"),
            "evidence": p.get("source"),
            "confidence": p.get("evidenceConfidence"),
            "section": "Market/Global-or-Executive",
            "why": "discoveryOnly corroborated/verified Market packet absent from Fixed-only path",
        })
for i in plus_ke_new:
    missed.append({
        "event": i.get("title"),
        "eventId": i.get("eventId"),
        "evidence": i.get("provenance"),
        "confidence": i.get("confidence"),
        "section": "Key Events",
        "why": "calendar/upcoming present only when Discovery news feeds Future Event Discovery",
    })
# Dedup missed by eventId/title
seen_m, missed_u = set(), []
for m in missed:
    key = m.get("eventId") or m.get("event")
    if key in seen_m:
        continue
    seen_m.add(key)
    missed_u.append(m)

# Top noise examples with block layer
noise_examples = []
for e in disc_evals:
    if e.get("inMarket"):
        continue
    layer = []
    if e.get("promotionBlocked"):
        layer.append("promotionBlocked:" + str(e.get("promotionReason")))
    conf = e.get("evidenceConfidence")
    if conf == "unverified":
        layer.append("P2-058_unverified_blocks_Market")
    if (e.get("importance") or 0) < 4 and conf == "unverified":
        layer.append("low_importance_or_unverified")
    # in KE?
    in_ke = any(
        (e.get("eventId") and e.get("eventId") == k.get("eventId"))
        or (e.get("title") and e.get("title")[:40] in str(k.get("title") or ""))
        for k in fixed_plus["keyEvents"]
    )
    if in_ke:
        layer.append("landed_KeyEvents_only")
    noise_examples.append({
        "event": e.get("title"),
        "confidence": conf,
        "blockedBy": layer or ["not_selected_into_Brief_sections"],
        "promotionReason": e.get("promotionReason"),
    })

report = {
    "ok": True,
    "auditDate": BRIEF_DATE,
    "corpus": {
        "fixedNews": len(fixed_news),
        "discoveryNormalized": len(disc_all),
        "discoveryIntoNI": len(disc_into),
        "discoveryRunId": disc_run,
        "note": "First-Enable day artifacts; no new Discovery fetch",
    },
    "fixedOnly": {
        "newsCount": fixed_only["newsCount"],
        "executiveSummary": fixed_only["executiveSummary"],
        "executiveIds": fixed_only["executiveIds"],
        "global": fixed_only["global"],
        "taiwan": fixed_only["taiwan"],
        "keyEvents": fixed_only["keyEvents"],
        "todayCount": fixed_only["todayCount"],
        "marketCount": len(fixed_only["market"]),
    },
    "fixedPlusDiscovery": {
        "newsCount": fixed_plus["newsCount"],
        "executiveSummary": fixed_plus["executiveSummary"],
        "executiveIds": fixed_plus["executiveIds"],
        "global": fixed_plus["global"],
        "taiwan": fixed_plus["taiwan"],
        "keyEvents": fixed_plus["keyEvents"],
        "todayCount": fixed_plus["todayCount"],
        "marketCount": len(fixed_plus["market"]),
        "discoveryOnlyEvalCount": len(disc_evals),
    },
    "delta": {
        "executiveChanged": exec_changed,
        "newGlobal": plus_global_new[:5],
        "newTaiwan": plus_tw_new[:5],
        "newKeyEvents": plus_ke_new[:8],
        "discoveryOnlyInMarket": [p for p in fixed_plus["market"] if p.get("discoveryOnly")],
        "confCounts": dict(Counter(e.get("evidenceConfidence") for e in disc_evals)),
        "noiseCount": len(noise),
        "novelWaitingCount": len(novel_waiting),
        "valuableLandedCount": len(valuable_landed),
    },
    "missedWithoutDiscovery": missed_u[:8],
    "noiseExamples": noise_examples[:8],
    "valuableLanded": valuable_landed[:5],
    "novelWaiting": novel_waiting[:8],
    "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
}

os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)

print("REPORT", REPORT)
print("EXEC_CHANGED", exec_changed)
print("NEW_GLOBAL", len(plus_global_new), [x["title"][:60] for x in plus_global_new])
print("NEW_TAIWAN", len(plus_tw_new), [x["title"][:60] for x in plus_tw_new])
print("NEW_KE", len(plus_ke_new), [x["title"][:50] for x in plus_ke_new])
print("DISC_IN_MARKET", len(report["delta"]["discoveryOnlyInMarket"]))
print("NOISE", len(noise), "NOVEL_WAIT", len(novel_waiting), "VALUABLE", len(valuable_landed))
print("MISSED", [(m["section"], (m["event"] or "")[:50]) for m in missed_u[:5]])
raise SystemExit(0)
