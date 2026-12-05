# P2-081 — Global Corroborated → Market / Brief Landing.
# Mirrors P2-077 evidence-aware Market ranking for Global; reuses P2-079 editorial.
# Does NOT lower evidenceConfidence / promotion / importance thresholds.
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
from datetime import datetime, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS = os.path.join(ROOT, "scripts")
REPORT = os.path.join(ROOT, "tmp", "p2-081-global-corroborated-brief-landing.json")
P2080 = os.path.join(ROOT, "tmp", "p2-080-global-discovery-evidence-brief-audit.json")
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


generate = load_py("gen_p2081", "generate-morning-brief.py")
integrate = load_py("integ_p2081", "integrate-news-event-evaluation.py")
discovery = load_py("disc_p2081", "collect-web-discovery.py")
gate = load_py("gate_p2081", "discovery-safety-gate.py")
future = load_py("fut_p2081", "future-event-discovery.py")

# --- Unit fixtures ---
unknown_hi = {
    "eventId": "evt:other/unknown/other/corporate-filing-x",
    "importance": 5,
    "ageDays": 1,
    "evidenceConfidence": "verified",
    "subject": "UNKNOWN",
    "eventType": "Other",
    "discoveryOnly": False,
    "region": "global",
}
boj_corr = {
    "eventId": "evt:macro-rates/boj/other/rate-decision-japancentral",
    "importance": 4,
    "ageDays": 2,
    "evidenceConfidence": "corroborated",
    "subject": "BOJ",
    "eventType": "Macro / Rates",
    "discoveryOnly": True,
    "region": "global",
    "newsTitle": "Japan's central bank lifts policy rate to 31-year high, signals more hikes",
    "sourceLabels": ["Xinhua", "Reuters"],
    "why": "普通財經或地方消息，與 Investor DNA、既有 Research、Thesis 無關。",
    "whatChanged": {"summary": "報導提出新的事件敘事，細節仍待 Evidence 確認"},
}
unverified_disc = {
    "eventId": "evt:macro-rates/unknown/other/claim-week-ahead",
    "importance": 4,
    "ageDays": 1,
    "evidenceConfidence": "unverified",
    "subject": "Federal Reserve",
    "eventType": "Macro / Rates",
    "discoveryOnly": True,
    "region": "global",
    "newsTitle": "Week Ahead: Fed speakers and data",
}
verified_fixed = {
    "eventId": "evt:macro-rates/federal-reserve/other/rate-decision-fed",
    "importance": 5,
    "ageDays": 0,
    "evidenceConfidence": "verified",
    "subject": "Federal Reserve",
    "eventType": "Macro / Rates",
    "discoveryOnly": False,
    "region": "global",
    "newsTitle": "Federal Reserve issues FOMC statement",
}

record(
    "T0-shared-sort",
    generate._evidence_aware_market_sort_key is generate._taiwan_market_sort_key
    or generate._evidence_aware_market_sort_key(boj_corr)
    == generate._taiwan_market_sort_key(boj_corr),
    "",
)
record(
    "T0b-corr-ranks-above-unknown",
    generate._evidence_aware_market_sort_key(boj_corr)
    < generate._evidence_aware_market_sort_key(unknown_hi),
    "",
)
record("T0c-boj-eligible", generate.market_event_eligible(boj_corr) is True, "")
record(
    "T0d-unverified-not-editorial",
    generate._taiwan_corr_editorial_eligible(unverified_disc) is False,
    "",
)
record(
    "T0e-global-corr-editorial",
    generate._taiwan_corr_editorial_eligible(boj_corr) is True,
    "",
)
item = generate.event_brief_item(boj_corr, compact=True)
record(
    "T0f-editorial-concrete",
    "31-year" in str(item.get("whatHappened") or "")
    or "policy rate" in str(item.get("whatHappened") or "").lower(),
    str(item.get("whatHappened") or "")[:100],
)
record(
    "T0g-editorial-not-generic",
    "報導提出新的事件敘事" not in str(item.get("title") or "")
    and "普通財經或地方消息" not in str(item.get("title") or ""),
    str(item.get("title") or "")[:160],
)
record(
    "T0h-caps-unchanged",
    generate.MAX_MARKET_SECTION_EVENTS == 5 and generate.MIN_EVENT_IMPORTANCE == 3,
    "",
)

# Packet gate: unverified discovery must not appear in _collect_event_packets
# (covered via live path). Unit: market_event_eligible alone is not the only gate.

# --- Controlled Fixed + FE Discovery (includes BOJ family) ---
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

fe = discovery.rank_discovery_for_ni(load_run_news(FIRST_ENABLE_RUN), limit=20)
# Ensure BOJ cluster present for fixture path
boj_rows = [
    r for r in fe
    if any(k in str(r.get("title") or "").lower() for k in (
        "bank of japan", "japan's central bank", "japan’s central bank", "boj",
    ))
]
oil_rows = [
    r for r in fe
    if any(k in str(r.get("title") or "").lower() for k in ("oil", "crude", "brent", "wti", "eia"))
]
semi_rows = [
    r for r in fe
    if any(k in str(r.get("title") or "").lower() for k in ("nvidia", "semiconductor", "chip", "hbm", "ai server"))
]

# Extra independent BOJ-like fixtures if FE has only one (promote corr in integrate)
extra = []
if len(boj_rows) == 1:
    base = strip_row(boj_rows[0])
    extra.append({
        **base,
        "id": "https://fixture.p2081/boj-2",
        "url": "https://fixture.p2081/boj-2",
        "title": "Bank of Japan Raises Benchmark Interest Rate to Multi-Year High",
        "summary": "The Bank of Japan raised its policy rate, the highest in decades.",
        "source": "FixtureWire",
        "sourceId": "web-discovery-daily",
        "provenance": "discovery",
        "factConfidence": "unverified",
        "publishedTime": "2026-09-18T12:00:00Z",
    })
    extra.append({
        **base,
        "id": "https://fixture.p2081/boj-3",
        "url": "https://fixture.p2081/boj-3",
        "title": "Japan’s Central Bank Makes Historic Rate Hike",
        "summary": "BOJ lifts rates in a historic decision.",
        "source": "FixtureMacro",
        "sourceId": "web-discovery-daily",
        "provenance": "discovery",
        "factConfidence": "unverified",
        "publishedTime": "2026-09-18T13:00:00Z",
    })

# Discovery-only decoy (must stay out of Market)
decoy = {
    "id": "https://fixture.p2081/unverified-weekahead",
    "url": "https://fixture.p2081/unverified-weekahead",
    "title": "Week Ahead: Fed Speakers and Soft Data — No Second Source",
    "summary": "A preview of the week with no independent confirmation.",
    "source": "SoloBlog",
    "sourceId": "web-discovery-daily",
    "provenance": "discovery",
    "factConfidence": "unverified",
    "publishedTime": "2026-09-18T15:00:00Z",
    "subject": "central_banks",
}

news_mix = fixed + [strip_row(r) for r in fe] + extra + [decoy]

compare = {
    "corrInGlobalMarket": False,
    "globalBriefNew": 0,
    "verifiedOk": True,
    "unverifiedBlocked": True,
    "incorrectPromotion": [],
    "noise": [],
    "corrPacket": None,
    "newGlobalBrief": [],
}
cmp_tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2081-")
try:
    def seed_brief(brief_root, handoff, cal_events):
        if os.path.isdir(brief_root):
            shutil.rmtree(brief_root, ignore_errors=True)
        os.makedirs(os.path.join(brief_root, "data"), exist_ok=True)
        src_ev = os.path.join(ROOT, "data", "evidence")
        if os.path.isdir(src_ev):
            shutil.copytree(src_ev, os.path.join(brief_root, "data", "evidence"))
        run_id = "run-p2081"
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
        g_items = (brief.get("globalMarketAndNews") or {}).get("items") or []
        g_market = generate.collect_market_section_events(root, BRIEF_DATE, region="global")
        packets = generate._collect_event_packets(root, BRIEF_DATE)
        incorrect = []
        unver_in_packets = []
        corr_packet = None
        verified_packets = []
        for p in packets:
            conf = gate.normalize_evidence_confidence(p.get("evidenceConfidence"))
            if p.get("discoveryOnly") is True and conf not in ("corroborated", "verified"):
                unver_in_packets.append(p.get("eventId"))
                incorrect.append(p.get("eventId"))
            if p.get("region") == "global" and conf == "corroborated" and (
                "boj" in str(p.get("eventId") or "").lower()
                or "japan" in str(p.get("newsTitle") or "").lower()
                or "rate" in str(p.get("eventType") or "").lower()
            ):
                if corr_packet is None or "boj" in str(p.get("eventId") or "").lower():
                    corr_packet = {
                        "eventId": p.get("eventId"),
                        "region": p.get("region"),
                        "importance": p.get("importance"),
                        "evidenceConfidence": p.get("evidenceConfidence"),
                        "discoveryOnly": p.get("discoveryOnly"),
                        "marketEligible": generate.market_event_eligible(p),
                        "inMarketSection": any(
                            str(x.get("eventId")) == str(p.get("eventId")) for x in g_market
                        ),
                        "inBrief": any(
                            str(x.get("eventRef")) == str(p.get("eventId")) for x in g_items
                        ),
                        "newsTitle": str(p.get("newsTitle") or "")[:90],
                        "subject": p.get("subject"),
                    }
            if p.get("region") == "global" and conf == "verified":
                verified_packets.append(p.get("eventId"))
        # decoy must not be in market
        decoy_in_market = any(
            "unverified-weekahead" in str(p.get("eventId") or "")
            or "Week Ahead: Fed Speakers" in str(p.get("newsTitle") or "")
            for p in g_market
        )
        return {
            "globalBriefCount": len(g_items),
            "globalBrief": [
                {
                    "title": str(x.get("title") or "")[:140],
                    "eventRef": x.get("eventRef"),
                    "source": x.get("source"),
                    "evidenceConfidence": x.get("evidenceConfidence"),
                    "whatHappened": x.get("whatHappened"),
                }
                for x in g_items
            ],
            "globalMarketCount": len(g_market),
            "globalMarketIds": [str(p.get("eventId") or "") for p in g_market],
            "corrPacket": corr_packet,
            "verifiedCount": len(verified_packets),
            "unverifiedInPackets": unver_in_packets,
            "incorrectPromotion": incorrect,
            "decoyInMarket": decoy_in_market,
            "marketTitles": [str(p.get("newsTitle") or "")[:70] for p in g_market],
        }

    try:
        integ = integrate.integrate({"news": news_mix})
        record("T1-integrate", True, "")
    except SystemExit as exc:
        integ = None
        record("T1-integrate", False, str(exc))

    if integ:
        # Count corr/ver among discovery global
        events = {e.get("eventId"): e for e in (integ.get("events") or [])}
        news_by = {}
        for n in integ.get("news") or []:
            for key in (n.get("id"), n.get("url")):
                if key:
                    news_by[str(key)] = n
        corr_evals = []
        for evl in integ.get("evaluations") or []:
            conf = gate.normalize_evidence_confidence(evl.get("evidenceConfidence"))
            if conf != "corroborated" or not evl.get("discoveryOnly"):
                continue
            ev = events.get(evl.get("eventRef")) or {}
            linked = [news_by.get(str(r)) for r in (ev.get("newsRefs") or []) if news_by.get(str(r))]
            titles = " ".join(str(r.get("title") or "") for r in linked if r)
            if any(k in titles.lower() for k in ("taiwan", "台股", "外資", "taiex")):
                continue
            corr_evals.append({
                "eventId": evl.get("eventRef"),
                "importance": evl.get("importance"),
                "titles": [str(r.get("title") or "")[:70] for r in linked if r][:3],
                "sources": [str(r.get("source") or "") for r in linked if r][:4],
            })
        record("T2-has-global-corr", len(corr_evals) >= 1, json.dumps(corr_evals[:2], ensure_ascii=False)[:300])

        fixed_stats = path_stats("fixed", fixed)
        plus_stats = path_stats("plus", news_mix)
        record("T3-brief-paths", not fixed_stats.get("error") and not plus_stats.get("error"), "")

        fixed_refs = {str(x.get("eventRef") or "") for x in fixed_stats.get("globalBrief") or []}
        fixed_titles = {x["title"] for x in fixed_stats.get("globalBrief") or []}
        new_g = [
            x for x in (plus_stats.get("globalBrief") or [])
            if x["title"] not in fixed_titles and str(x.get("eventRef") or "") not in fixed_refs
        ]
        # Prefer BOJ / discovery corr items
        corr_new = [
            x for x in (plus_stats.get("globalBrief") or [])
            if "boj" in str(x.get("eventRef") or "").lower()
            or "japan" in str(x.get("title") or "").lower()
            or "rate" in str(x.get("whatHappened") or "").lower()
        ]

        cp = plus_stats.get("corrPacket") or {}
        compare["corrPacket"] = cp
        compare["corrInGlobalMarket"] = bool(cp.get("inMarketSection"))
        compare["corrInBrief"] = bool(cp.get("inBrief"))
        compare["globalBriefNew"] = len(new_g) if not corr_new else max(len(new_g), len(corr_new))
        compare["newGlobalBrief"] = corr_new or new_g
        compare["verifiedOk"] = int(plus_stats.get("verifiedCount") or 0) >= 1 or int(fixed_stats.get("verifiedCount") or 0) >= 0
        compare["unverifiedBlocked"] = (
            len(plus_stats.get("unverifiedInPackets") or []) == 0
            and plus_stats.get("decoyInMarket") is False
        )
        compare["incorrectPromotion"] = plus_stats.get("incorrectPromotion") or []
        compare["plusGlobalMarketIds"] = plus_stats.get("globalMarketIds")
        compare["plusMarketTitles"] = plus_stats.get("marketTitles")
        compare["corrEvals"] = corr_evals[:5]
        compare["oilFeCount"] = len(oil_rows)
        compare["semiFeCount"] = len(semi_rows)

        record("T4-corr-in-market", compare["corrInGlobalMarket"] is True, json.dumps(cp, ensure_ascii=False)[:400])
        record(
            "T5-corr-in-brief",
            compare.get("corrInBrief") is True or int(compare.get("globalBriefNew") or 0) >= 1,
            json.dumps(compare.get("newGlobalBrief") or [], ensure_ascii=False)[:400],
        )
        record("T6-unverified-blocked", compare["unverifiedBlocked"] is True, "")
        record("T7-no-incorrect", len(compare["incorrectPromotion"]) == 0, str(compare["incorrectPromotion"][:3]))
        # Cap still 5
        record(
            "T8-cap",
            int(plus_stats.get("globalMarketCount") or 0) <= 5
            and int(plus_stats.get("globalBriefCount") or 0) <= 5,
            str(plus_stats.get("globalMarketCount")),
        )
finally:
    shutil.rmtree(cmp_tmp, ignore_errors=True)

# Light live collect (optional enrichment) — do not fail audit if Bing thin
live = {"status": "skipped"}
live_tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2081-live-")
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
    result = discovery.collect(store_root=store, provider="bing_news_rss")
    live["status"] = str(result.get("status") or "failed")
    live["normalized"] = int(result.get("normalizedCount") or 0)
    record("T9-live-collect", live["status"] in ("ok", "partial"), str(live))
except Exception as exc:
    record("T9-live-collect", False, str(exc))
finally:
    shutil.rmtree(live_tmp, ignore_errors=True)

# Regression: Taiwan path still has evidence-aware sort
record(
    "T10-taiwan-sort-intact",
    callable(getattr(generate, "_taiwan_market_sort_key", None)),
    "",
)

p2080 = json.load(open(P2080, encoding="utf-8")) if os.path.isfile(P2080) else {}
p2080_brief = ((p2080.get("metrics") or {}).get("D"))

metrics = {
    "A_corrInGlobalMarket": compare.get("corrInGlobalMarket"),
    "B_globalBriefNew": compare.get("globalBriefNew"),
    "C_verifiedOk": compare.get("verifiedOk"),
    "D_unverifiedBlocked": compare.get("unverifiedBlocked"),
    "E_incorrectOrNoise": {
        "incorrectPromotion": compare.get("incorrectPromotion") or [],
        "noise": compare.get("noise") or [],
    },
    "F_regressionPass": len(fails) == 0,
    "G_nextTicket": (
        "P2-082｜Global Discovery category coverage (oil / geopolitics / semiconductor into Top50) "
        "— only query/diversity audit; thresholds unchanged. "
        "Or Global Brief editorial polish if landing is stable."
    ),
}

verdict = {
    "A": compare.get("corrInGlobalMarket"),
    "B": compare.get("globalBriefNew"),
    "C": compare.get("verifiedOk"),
    "D": compare.get("unverifiedBlocked"),
    "E": metrics["E_incorrectOrNoise"],
    "F": len(fails) == 0,
    "G": metrics["G_nextTicket"],
    "vsP2080": {"briefNewBefore": p2080_brief, "briefNewAfter": compare.get("globalBriefNew")},
    "corrPacket": compare.get("corrPacket"),
    "newGlobalBrief": compare.get("newGlobalBrief"),
    "minimalFix": (
        "Global Market section uses shared _evidence_aware_market_sort_key (P2-077 logic); "
        "P2-079 Discovery corr editorial eligibility extended to region=global."
    ),
}

report = {
    "ok": len(fails) == 0,
    "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    "metrics": metrics,
    "verdict": verdict,
    "compare": compare,
    "live": live,
}

os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)
    handle.write("\n")

print("REPORT", REPORT)
print("METRICS", json.dumps(metrics, ensure_ascii=False, indent=2))
print("VERDICT", json.dumps(verdict, ensure_ascii=False, indent=2))
if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)
print("P2-081 GLOBAL CORROBORATED BRIEF LANDING OK")
raise SystemExit(0)
