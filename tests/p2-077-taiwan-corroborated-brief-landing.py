# P2-077 — Taiwan Corroborated → Brief Landing.
# Fixes Taiwan Market section ranking so corroborated Discovery is not crowded
# out by Fixed UNKNOWN corporate filings under the existing cap=5.
# Does NOT lower evidenceConfidence / promotion thresholds.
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
REPORT = os.path.join(ROOT, "tmp", "p2-077-taiwan-corroborated-brief-landing.json")
P2076 = os.path.join(ROOT, "tmp", "p2-076-taiwan-second-source-recall.json")
BRIEF_DATE = "2026-09-19"
FIRST_ENABLE_RUN = "run-20260919T145344425Z-0011"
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


discovery = load_py("disc_p2077", "collect-web-discovery.py")
evaluate = load_py("eval_p2077", "evaluate-news-intelligence.py")
link_mod = load_py("link_p2077", "link-news-events.py")
integrate = load_py("integ_p2077", "integrate-news-event-evaluation.py")
generate = load_py("gen_p2077", "generate-morning-brief.py")
gate = load_py("gate_p2077", "discovery-safety-gate.py")
future = load_py("fut_p2077", "future-event-discovery.py")

# --- Unit: Taiwan sort prefers corroborated concrete subject over UNKNOWN verified ---
unknown_hi = {
    "eventId": "evt:other/unknown/other/corporate-filing-x",
    "importance": 5,
    "ageDays": 1,
    "evidenceConfidence": "verified",
    "subject": "UNKNOWN",
    "eventType": "Other",
    "discoveryOnly": False,
}
corr_flow = {
    "eventId": "evt:taiwan-institutional-flow/compal,foreign-investors,twse/other/institutional-flow-trimtaiwan",
    "importance": 3,
    "ageDays": 5,
    "evidenceConfidence": "corroborated",
    "subject": "Foreign Investors / Compal",
    "eventType": "Taiwan / Institutional Flow",
    "discoveryOnly": True,
    "newsTitle": "Foreign Investors Trim Taiwan Stocks NT$5.1 Billion Compal",
    "region": "taiwan",
}
record(
    "T0-taiwan-sort-key",
    hasattr(generate, "_taiwan_market_sort_key"),
    "",
)
record(
    "T0b-corr-ranks-above-unknown",
    generate._taiwan_market_sort_key(corr_flow) < generate._taiwan_market_sort_key(unknown_hi),
    str((generate._taiwan_market_sort_key(corr_flow), generate._taiwan_market_sort_key(unknown_hi))),
)
record(
    "T0c-eligible-corr",
    generate.market_event_eligible(corr_flow) is True,
    "",
)
record(
    "T0d-no-threshold-change",
    gate.normalize_evidence_confidence("corroborated") == "corroborated"
    and generate.MIN_EVENT_IMPORTANCE == 3
    and generate.MAX_MARKET_SECTION_EVENTS == 5,
    "",
)

zh = {
    "id": "https://udn.com/p2077/zh",
    "title": "外資上周賣超51億元連2賣 減碼仁寶9.8萬張居首",
    "summary": "外資連續兩週賣超，上周賣超51億元，仁寶遭砍最多",
    "source": "聯合新聞網",
    "sourceId": "web-discovery-daily",
    "publishedTime": "2026-09-18T09:00:00Z",
    "url": "https://udn.com/p2077/zh",
    "provenance": "discovery",
    "factConfidence": "unverified",
}

# --- Build Fixed + FE Taiwan + ZH (same co-location as P2-076 landing path) ---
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

disc_base = discovery.rank_discovery_for_ni(load_run_news(FIRST_ENABLE_RUN), limit=20)
fe_tw = [r for r in disc_base if str(r.get("subject") or "").startswith("taiwan_")]
news_mix = fixed + [strip_row(r) for r in fe_tw] + [strip_row(zh)]

try:
    integ = integrate.integrate({"news": news_mix})
except SystemExit as exc:
    integ = None
    record("T1-integrate", False, str(exc))

corr_eval = None
audit = {}
if integ:
    record("T1-integrate", True, "")
    events = {e.get("eventId"): e for e in (integ.get("events") or [])}
    news_by = {}
    for n in integ.get("news") or []:
        for key in (n.get("id"), n.get("url")):
            if key:
                news_by[str(key)] = n
    for evl in integ.get("evaluations") or []:
        eid = str(evl.get("eventRef") or "")
        if "trimtaiwan" not in eid and "5.1" not in eid:
            # also match by titles in group
            ev = events.get(eid) or {}
            linked = [news_by.get(str(r)) for r in (ev.get("newsRefs") or []) if news_by.get(str(r))]
            titles = " ".join(str(r.get("title") or "") for r in linked if r)
            if "5.1" not in titles and "51億" not in titles:
                continue
        conf = gate.normalize_evidence_confidence(evl.get("evidenceConfidence"))
        if conf == "corroborated":
            corr_eval = evl
            ev = events.get(eid) or {}
            linked = [news_by.get(str(r)) for r in (ev.get("newsRefs") or []) if news_by.get(str(r))]
            audit = {
                "eventId": eid,
                "evidenceConfidence": conf,
                "importance": evl.get("importance"),
                "relevance": evl.get("relevance"),
                "discoveryOnly": evl.get("discoveryOnly"),
                "subject": ev.get("subject"),
                "eventType": ev.get("eventType"),
                "when": ev.get("when"),
                "titles": [str(r.get("title") or "")[:90] for r in linked if r][:4],
                "sources": [str(r.get("source") or "") for r in linked if r][:4],
                "pubCount": len(gate.independent_publisher_groups(
                    [r for r in linked if r and str(r.get("provenance") or "") == "discovery"]
                )),
            }
            break
    record(
        "T2-corroborated-present",
        corr_eval is not None,
        json.dumps(audit, ensure_ascii=False)[:300],
    )

# --- Brief path: fixed vs plus ---
compare = {
    "corrInTaiwanMarket": False,
    "taiwanBriefNew": 0,
    "newTaiwanBrief": [],
    "gateLayer": "UNKNOWN",
    "incorrectPromotion": [],
    "fixedTaiwanBriefCount": 0,
    "plusTaiwanBriefCount": 0,
    "plusTaiwanMarketCount": 0,
    "corrPacket": None,
}
cmp_tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2077-")
try:
    def seed_brief(brief_root, handoff, cal_events):
        if os.path.isdir(brief_root):
            shutil.rmtree(brief_root, ignore_errors=True)
        os.makedirs(os.path.join(brief_root, "data"), exist_ok=True)
        src_ev = os.path.join(ROOT, "data", "evidence")
        if os.path.isdir(src_ev):
            shutil.copytree(src_ev, os.path.join(brief_root, "data", "evidence"))
        run_id = "run-p2077"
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
        tw_items = (brief.get("taiwanMarketAndNews") or {}).get("items") or []
        tw_market = generate.collect_market_section_events(root, BRIEF_DATE, region="taiwan")
        packets = generate._collect_event_packets(root, BRIEF_DATE)
        corr_packet = None
        incorrect = []
        for p in packets:
            if "trimtaiwan" in str(p.get("eventId") or "") or (
                "5.1" in str(p.get("newsTitle") or "") and "Compal" in str(p.get("newsTitle") or "")
            ):
                corr_packet = {
                    "eventId": p.get("eventId"),
                    "region": p.get("region"),
                    "importance": p.get("importance"),
                    "evidenceConfidence": p.get("evidenceConfidence"),
                    "discoveryOnly": p.get("discoveryOnly"),
                    "marketEligible": generate.market_event_eligible(p),
                    "inMarketSection": any(
                        str(x.get("eventId")) == str(p.get("eventId")) for x in tw_market
                    ),
                    "inBrief": any(
                        str(x.get("eventRef")) == str(p.get("eventId")) for x in tw_items
                    ),
                }
            if p.get("region") == "taiwan" and generate.market_event_eligible(p):
                if p.get("discoveryOnly") is True:
                    conf = gate.normalize_evidence_confidence(p.get("evidenceConfidence"))
                    if conf not in ("corroborated", "verified"):
                        incorrect.append(p.get("eventId"))
        return {
            "taiwanBriefCount": len(tw_items),
            "taiwanBrief": [
                {
                    "title": str(x.get("title") or x.get("headline") or "")[:120],
                    "source": x.get("source"),
                    "eventRef": x.get("eventRef"),
                    "kind": x.get("kind"),
                }
                for x in tw_items
            ],
            "taiwanMarketCandidates": len(tw_market),
            "taiwanMarketIds": [str(p.get("eventId") or "") for p in tw_market],
            "corrPacket": corr_packet,
            "incorrectPromotion": incorrect,
        }

    if integ:
        fixed_stats = path_stats("fixed", fixed)
        plus_stats = path_stats("plus", news_mix)
        if fixed_stats.get("error") or plus_stats.get("error"):
            record("T3-brief", False, str(fixed_stats.get("error") or plus_stats.get("error")))
        else:
            fixed_refs = {str(x.get("eventRef") or "") for x in fixed_stats.get("taiwanBrief") or []}
            fixed_titles = {x["title"] for x in fixed_stats.get("taiwanBrief") or []}
            new_tw = [
                x for x in (plus_stats.get("taiwanBrief") or [])
                if x["title"] not in fixed_titles
                and str(x.get("eventRef") or "") not in fixed_refs
            ]
            # Prefer counting the corr event specifically
            corr_new = [
                x for x in (plus_stats.get("taiwanBrief") or [])
                if "trimtaiwan" in str(x.get("eventRef") or "")
                or "Compal" in str(x.get("title") or "")
                or "Foreign Investors" in str(x.get("title") or "")
            ]
            compare["fixedTaiwanBriefCount"] = int(fixed_stats.get("taiwanBriefCount") or 0)
            compare["plusTaiwanBriefCount"] = int(plus_stats.get("taiwanBriefCount") or 0)
            compare["plusTaiwanMarketCount"] = int(plus_stats.get("taiwanMarketCandidates") or 0)
            compare["corrPacket"] = plus_stats.get("corrPacket")
            compare["incorrectPromotion"] = plus_stats.get("incorrectPromotion") or []
            cp = plus_stats.get("corrPacket") or {}
            compare["corrInTaiwanMarket"] = bool(cp.get("inMarketSection"))
            if cp.get("inBrief"):
                compare["taiwanBriefNew"] = max(len(new_tw), 1)
                compare["newTaiwanBrief"] = corr_new or new_tw
                compare["gateLayer"] = "landed"
            elif cp.get("inMarketSection"):
                compare["taiwanBriefNew"] = len(new_tw)
                compare["newTaiwanBrief"] = new_tw
                compare["gateLayer"] = "market_ok_brief_selection"
            elif cp.get("marketEligible") and cp.get("region") == "taiwan":
                compare["gateLayer"] = "eligible_but_capped_out"
            elif cp:
                compare["gateLayer"] = "packet_gate:" + json.dumps({
                    "region": cp.get("region"),
                    "eligible": cp.get("marketEligible"),
                    "conf": cp.get("evidenceConfidence"),
                }, ensure_ascii=False)
            else:
                compare["gateLayer"] = "corr_packet_missing"
            record(
                "T3-brief",
                True,
                f"market={compare['corrInTaiwanMarket']} briefNew={compare['taiwanBriefNew']} gate={compare['gateLayer']}",
            )
            record(
                "T3b-corr-in-market",
                compare["corrInTaiwanMarket"] is True,
                json.dumps(cp, ensure_ascii=False)[:400],
            )
            record(
                "T3c-brief-new",
                int(compare["taiwanBriefNew"] or 0) >= 1,
                json.dumps(compare.get("newTaiwanBrief") or [], ensure_ascii=False)[:400],
            )
            record(
                "T3d-no-incorrect",
                len(compare["incorrectPromotion"]) == 0,
                str(compare["incorrectPromotion"]),
            )
finally:
    shutil.rmtree(cmp_tmp, ignore_errors=True)

p2076 = json.load(open(P2076, encoding="utf-8")) if os.path.isfile(P2076) else {}
p2076_metrics = p2076.get("metrics") or {}
p2076_brief = p2076_metrics.get("F_taiwanBriefNew")
p2076_market = p2076_metrics.get("E_taiwanMarketCandidatesDelta")

metrics = {
    "A_corrInTaiwanMarket": compare.get("corrInTaiwanMarket"),
    "B_taiwanBriefNew": compare.get("taiwanBriefNew"),
    "C_gateLayerIfZero": compare.get("gateLayer") if int(compare.get("taiwanBriefNew") or 0) == 0 else None,
    "D_incorrectPromotion": compare.get("incorrectPromotion") or [],
    "E_regressionPass": len(fails) == 0,
    "F_readyNextStage": (
        compare.get("corrInTaiwanMarket") is True
        and int(compare.get("taiwanBriefNew") or 0) >= 1
        and len(compare.get("incorrectPromotion") or []) == 0
    ),
}

verdict = {
    "1_rootCause": (
        "Corroborated Taiwan flow was market_event_eligible (region=taiwan, conf=corroborated, "
        "importance=3) but collect_market_section_events sorted by raw importance and capped at 5, "
        "so Fixed UNKNOWN corporate filings (importance 4–5) crowded it out of Taiwan Brief."
    ),
    "2_minimalFix": (
        "Taiwan-only sort key: prefer corroborated/verified + concrete subject over UNKNOWN; "
        "Global ranking / evidence thresholds / cap size unchanged."
    ),
    "3_vsP2076": {
        "p2076_briefNew": p2076_brief,
        "p2077_briefNew": compare.get("taiwanBriefNew"),
        "p2076_marketDelta": p2076_market,
        "p2077_corrInMarket": compare.get("corrInTaiwanMarket"),
    },
    "audit": audit,
    "corrPacket": compare.get("corrPacket"),
    "newTaiwanBrief": compare.get("newTaiwanBrief"),
}

report = {
    "ok": len(fails) == 0,
    "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    "metrics": metrics,
    "verdict": verdict,
    "compare": {k: v for k, v in compare.items() if k != "newTaiwanBrief"} | {
        "newTaiwanBrief": compare.get("newTaiwanBrief"),
    },
}

os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)
    handle.write("\n")

print("REPORT", REPORT)
print("METRICS", json.dumps(metrics, ensure_ascii=False, indent=2))
print("VERDICT", json.dumps({
    "rootCause": verdict["1_rootCause"],
    "minimalFix": verdict["2_minimalFix"],
    "vsP2076": verdict["3_vsP2076"],
}, ensure_ascii=False, indent=2))
if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)
print("P2-077 TAIWAN CORROBORATED BRIEF LANDING OK")
raise SystemExit(0)
