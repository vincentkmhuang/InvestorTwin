# P2-083 — Global Discovery Top50 Diversity.
# Top50 category floors + Macro group ceiling only. intoNI cap / promotion unchanged.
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
REPORT = os.path.join(ROOT, "tmp", "p2-083-global-discovery-top50-diversity.json")
BRIEF_DATE = "2026-09-19"
FIRST_ENABLE_RUN = "run-20260919T145344425Z-0011"
KEEP = (
    "id", "source", "sourceId", "title", "publishedTime", "published", "url",
    "summary", "subject", "eventRef", "provenance", "factConfidence",
)

# P2-082 baseline (own-topic Top50) for comparison.
P2082_OWN_TOP50 = {
    "oil_energy": 0,
    "geopolitics": 0,
    "semiconductor_ai": 0,
    "global_macro": 23,  # CB+inflation+employment approx in keptAsOwnTopic aggregate
}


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


discovery = load_py("disc_p2083", "collect-web-discovery.py")
integrate = load_py("integ_p2083", "integrate-news-event-evaluation.py")
generate = load_py("gen_p2083", "generate-morning-brief.py")
gate = load_py("gate_p2083", "discovery-safety-gate.py")
future = load_py("fut_p2083", "future-event-discovery.py")

# --- Constants / contract ---
record("T0-intoni-cap-unchanged", int(getattr(discovery, "MAX_PER_TOPIC_INTO_NI", 0)) == 5, "")
record(
    "T0b-top50-reserves",
    hasattr(discovery, "diversify_top50")
    and hasattr(discovery, "TOP50_CATEGORY_RESERVES")
    and int(getattr(discovery, "TOP50_MACRO_GROUP_CAP", 0)) <= 20,
    "",
)
record("T0c-max-candidates-50", int(discovery.MAX_CANDIDATES) == 50, "")

# =============================================================================
# A. Controlled fixture
# =============================================================================
now_iso = "2026-09-19T12:00:00Z"


def mk(topic, title, url, score=100, snippet=""):
    return {
        "topicId": topic,
        "title": title,
        "url": url,
        "source": "Fixture Wire",
        "publishedTime": now_iso,
        "snippet": snippet or title,
        "timeWindow": "today",
        "_score": score,
    }


# Macro flood (would monopolize under raw score) + quality Global rows + Taiwan
# Scores: Macro/Taiwan >> Oil/Geo/Semi/AI so legacy diversify_by_topic never reaches focus.
fixture_kept = []
for i in range(25):
    fixture_kept.append(mk(
        "central_banks",
        f"Fed holds rates fixture {i}",
        f"https://fixture.example/fed-{i}",
        score=300 - i,
    ))
for i in range(15):
    fixture_kept.append(mk(
        "inflation",
        f"US CPI print fixture {i}",
        f"https://fixture.example/cpi-{i}",
        score=280 - i,
    ))
for i in range(10):
    fixture_kept.append(mk(
        "employment",
        f"US payrolls unemployment fixture {i}",
        f"https://fixture.example/jobs-{i}",
        score=270 - i,
    ))
for i in range(10):
    fixture_kept.append(mk(
        "rates",
        f"Treasury bond yields fixture {i}",
        f"https://fixture.example/yields-{i}",
        score=260 - i,
    ))
for i in range(12):
    fixture_kept.append(mk(
        "taiwan_stock_market",
        f"TAIEX Taiwan stocks fixture {i}",
        f"https://fixture.example/tw-{i}",
        score=250 - i,
        snippet="TAIEX Taiwan",
    ))
for i in range(12):
    fixture_kept.append(mk(
        "taiwan_flows_confirm",
        f"外資賣超 台股 fixture {i}",
        f"https://fixture.example/twflow-{i}",
        score=245 - i,
        snippet="外資 台股",
    ))
# Lower-score Global focus — reserved by P2-083, starved by legacy score-order.
for i in range(3):
    fixture_kept.append(mk(
        "oil_energy",
        f"Brent crude oil price EIA inventory fixture {i}",
        f"https://fixture.example/oil-{i}",
        score=40 - i,
        snippet="Brent WTI crude EIA",
    ))
for i in range(3):
    fixture_kept.append(mk(
        "geopolitics",
        f"US China tariffs Russia sanctions fixture {i}",
        f"https://fixture.example/geo-{i}",
        score=38 - i,
        snippet="tariffs sanctions trade",
    ))
for i in range(2):
    fixture_kept.append(mk(
        "semiconductor_ai",
        f"TSMC semiconductor foundry wafer fixture {i}",
        f"https://fixture.example/semi-{i}",
        score=36 - i,
        snippet="semiconductor chip foundry",
    ))
for i in range(2):
    fixture_kept.append(mk(
        "semiconductor_ai",
        f"NVIDIA GPU AI infrastructure datacenter fixture {i}",
        f"https://fixture.example/ai-{i}",
        score=34 - i,
        snippet="NVIDIA GPU AI infrastructure data center",
    ))
# Filler topics so Top50 can still fill to 50 under Macro group cap.
for i in range(8):
    fixture_kept.append(mk(
        "fx",
        f"Dollar yen euro exchange rate fixture {i}",
        f"https://fixture.example/fx-{i}",
        score=120 - i,
    ))
for i in range(8):
    fixture_kept.append(mk(
        "earnings",
        f"Quarterly earnings revenue fixture {i}",
        f"https://fixture.example/earn-{i}",
        score=110 - i,
    ))

scored = [(int(r["_score"]), {k: v for k, v in r.items() if k != "_score"}) for r in fixture_kept]
scored.sort(key=lambda p: (-p[0], p[1].get("url") or ""))
selected = discovery.diversify_top50(scored, limit=50, max_per_topic=10)

cat_counts = Counter(discovery.top50_category_key(r) for r in selected)
topic_counts = Counter(discovery.topic_key_for_row(r) for r in selected)
macro_n = int(cat_counts.get("global_macro") or 0)
taiwan_n = int(cat_counts.get("taiwan") or 0)

record("A1-fixture-size-50", len(selected) == 50, str(len(selected)))
record(
    "A2-oil-geo-semi-ai-nonzero",
    int(cat_counts.get("oil_energy") or 0) >= 1
    and int(cat_counts.get("geopolitics") or 0) >= 1
    and int(cat_counts.get("semiconductor") or 0) >= 1
    and int(cat_counts.get("ai_infrastructure") or 0) >= 1,
    json.dumps(dict(cat_counts), ensure_ascii=False),
)
record(
    "A3-macro-not-monopoly",
    macro_n <= int(discovery.TOP50_MACRO_GROUP_CAP),
    f"macro={macro_n} cap={discovery.TOP50_MACRO_GROUP_CAP}",
)
record(
    "A4-cb-still-present",
    int(topic_counts.get("central_banks") or 0) >= 1,
    str(topic_counts.get("central_banks")),
)
record(
    "A5-taiwan-not-squeezed",
    taiwan_n >= int(discovery.TOP50_TAIWAN_SOFT_FLOOR),
    f"taiwan={taiwan_n}",
)
# Empty reserve: diversify with no oil rows → oil stays 0
no_oil = [(s, r) for s, r in scored if discovery.top50_category_key(r) != "oil_energy"]
sel_no_oil = discovery.diversify_top50(no_oil, limit=50, max_per_topic=10)
record(
    "A6-empty-oil-not-forced",
    Counter(discovery.top50_category_key(r) for r in sel_no_oil).get("oil_energy", 0) == 0,
    "",
)
# Legacy score-order starves low-score focus; P2-083 reserves them.
legacy = discovery.diversify_by_topic(scored, limit=50, max_per_topic=10, prefer_prefixes=("taiwan_",), min_prefer=0)
legacy_cats = Counter(discovery.top50_category_key(r) for r in legacy)
record(
    "A7-improved-vs-legacy",
    int(legacy_cats.get("oil_energy") or 0) == 0
    and int(cat_counts.get("oil_energy") or 0) >= 1
    and int(cat_counts.get("geopolitics") or 0) >= 1,
    f"new={dict(cat_counts)} legacy={dict(legacy_cats)}",
)

fixture_result = {
    "selected": len(selected),
    "categories": dict(cat_counts),
    "topics": dict(topic_counts),
    "legacyCategories": dict(legacy_cats),
}

# =============================================================================
# B. Live run
# =============================================================================
live = {"status": "failed"}
live_news = []
into_live = []
live_tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2083-live-")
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

    raw_rows, fetch_meta = discovery.fetch_all_results(provider="bing_news_rss")
    kept, rejected = discovery.filter_candidates(raw_rows, seen_by_url={})
    result = discovery.collect(store_root=store, provider="bing_news_rss")
    live["status"] = str(result.get("status") or "failed")
    live["normalized"] = int(result.get("normalizedCount") or 0)
    live["rawHitCount"] = int((fetch_meta or {}).get("rawHitCount") or len(raw_rows))
    live["rejectReasons"] = dict(Counter(str(r.get("reason") or "") for r in rejected))

    qhits = Counter()
    for q in (fetch_meta or {}).get("queries") or []:
        qhits[str(q.get("queryId") or "").split("__")[0]] += int(q.get("hitCount") or 0)
    live["queryHitsByTopic"] = dict(qhits)

    run_id = result.get("runId")
    nd = os.path.join(store, "runs", str(run_id), "normalized")
    if os.path.isdir(nd):
        for name in os.listdir(nd):
            if name.endswith(".json"):
                live_news.append(json.load(open(os.path.join(nd, name), encoding="utf-8")))
    live["subjects"] = dict(Counter(str(r.get("subject") or "") for r in live_news))
    live_cats = Counter(
        discovery.top50_category_key({"topicId": r.get("subject"), "title": r.get("title"), "snippet": r.get("summary")})
        for r in live_news
    )
    live["categories"] = dict(live_cats)
    into_live = discovery.rank_discovery_for_ni(live_news, limit=20)
    live["intoNI"] = len(into_live)
    live["intoSubjects"] = dict(Counter(str(r.get("subject") or "") for r in into_live))
    live["intoCategories"] = dict(Counter(
        discovery.top50_category_key({"topicId": r.get("subject"), "title": r.get("title"), "snippet": r.get("summary")})
        for r in into_live
    ))

    oil_top = int(live_cats.get("oil_energy") or 0)
    geo_top = int(live_cats.get("geopolitics") or 0)
    semi_top = int(live_cats.get("semiconductor") or 0)
    ai_top = int(live_cats.get("ai_infrastructure") or 0)
    macro_top = int(live_cats.get("global_macro") or 0)
    taiwan_top = int(live_cats.get("taiwan") or 0)
    focus_nonzero = sum(1 for n in (oil_top, geo_top, semi_top, ai_top) if n > 0)

    record(
        "B1-live-collect",
        live["status"] in ("ok", "partial") and live["normalized"] == 50,
        json.dumps({"status": live["status"], "norm": live["normalized"]}, ensure_ascii=False),
    )
    record(
        "B2-focus-not-all-zero",
        focus_nonzero >= 2,
        f"oil={oil_top} geo={geo_top} semi={semi_top} ai={ai_top} cats={dict(live_cats)}",
    )
    record(
        "B3-macro-capped",
        macro_top <= int(discovery.TOP50_MACRO_GROUP_CAP),
        f"macro={macro_top}",
    )
    record(
        "B4-cb-in-top50",
        int(live["subjects"].get("central_banks") or 0) >= 1,
        str(live["subjects"].get("central_banks")),
    )
    record(
        "B5-taiwan-present",
        taiwan_top >= 6,
        f"taiwan={taiwan_top}",
    )
    record("B6-intoni-cap-20", live["intoNI"] == 20, str(live["intoNI"]))
except Exception as exc:
    record("B1-live-collect", False, str(exc))
    oil_top = geo_top = semi_top = ai_top = macro_top = taiwan_top = 0
    focus_nonzero = 0

# =============================================================================
# C. Regression — Market / Brief / incorrect promotion / intoNI
# =============================================================================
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
disc_pool = into_live if into_live else discovery.rank_discovery_for_ni(load_run_news(FIRST_ENABLE_RUN), limit=20)
news_mix = fixed + [strip_row(r) for r in disc_pool]

cmp_tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2083-")
compare = {}
try:
    def seed_brief(brief_root, handoff, cal_events):
        if os.path.isdir(brief_root):
            shutil.rmtree(brief_root, ignore_errors=True)
        os.makedirs(os.path.join(brief_root, "data"), exist_ok=True)
        src_ev = os.path.join(ROOT, "data", "evidence")
        if os.path.isdir(src_ev):
            shutil.copytree(src_ev, os.path.join(brief_root, "data", "evidence"))
        run_id = "run-p2083"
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
        for p in packets:
            if p.get("discoveryOnly") is True:
                conf = gate.normalize_evidence_confidence(p.get("evidenceConfidence"))
                if conf not in ("corroborated", "verified"):
                    incorrect.append(p.get("eventId"))
        # discovery-linked events by category
        events = {e.get("eventId"): e for e in (handoff.get("events") or [])}
        news_by = {}
        for n in handoff.get("news") or []:
            for key in (n.get("id"), n.get("url")):
                if key:
                    news_by[str(key)] = n
        focus_events = {"oil_energy": 0, "geopolitics": 0, "semiconductor": 0, "ai_infrastructure": 0, "global_macro": 0}
        for evl in handoff.get("evaluations") or []:
            eid = evl.get("eventRef")
            ev = events.get(eid) or {}
            linked = [news_by.get(str(r)) for r in (ev.get("newsRefs") or []) if news_by.get(str(r))]
            if not any(str(r.get("provenance") or "") == "discovery" for r in linked if r):
                continue
            for r in linked:
                if not r or str(r.get("provenance") or "") != "discovery":
                    continue
                cat = discovery.top50_category_key({
                    "topicId": r.get("subject"),
                    "title": r.get("title"),
                    "snippet": r.get("summary"),
                })
                if cat in focus_events:
                    focus_events[cat] += 1
                    break
        return {
            "handoff": handoff,
            "globalBrief": g_items,
            "globalMarket": g_market,
            "incorrectPromotion": incorrect,
            "focusEvents": focus_events,
            "eventCount": len(handoff.get("events") or []),
        }

    fixed_stats = path_stats("fixed", fixed)
    plus_stats = path_stats("plus", news_mix)
    record("C1-integrate", not fixed_stats.get("error") and not plus_stats.get("error"), "")
    record("C2-no-incorrect", len(plus_stats.get("incorrectPromotion") or []) == 0, str(plus_stats.get("incorrectPromotion")))

    fixed_refs = {str(x.get("eventRef") or "") for x in fixed_stats.get("globalBrief") or []}
    fixed_titles = {str(x.get("title") or "") for x in fixed_stats.get("globalBrief") or []}
    new_brief = [
        x for x in (plus_stats.get("globalBrief") or [])
        if str(x.get("title") or "") not in fixed_titles
        and str(x.get("eventRef") or "") not in fixed_refs
    ]
    compare = {
        "globalBriefNew": len(new_brief),
        "newGlobalBrief": [
            {"title": str(x.get("title") or "")[:100], "eventRef": x.get("eventRef")}
            for x in new_brief[:8]
        ],
        "globalMarketCount": len(plus_stats.get("globalMarket") or []),
        "incorrectPromotion": plus_stats.get("incorrectPromotion") or [],
        "focusEvents": plus_stats.get("focusEvents"),
        "eventCount": plus_stats.get("eventCount"),
    }
finally:
    shutil.rmtree(cmp_tmp, ignore_errors=True)
    shutil.rmtree(live_tmp, ignore_errors=True)

# Regression: intoNI still uses diversify_by_topic with Taiwan floor
ni_test = discovery.rank_discovery_for_ni(live_news or load_run_news(FIRST_ENABLE_RUN), limit=20)
record("C3-intoni-still-20", len(ni_test) == 20, str(len(ni_test)))
tw_into = sum(1 for r in ni_test if str(r.get("subject") or "").startswith("taiwan_"))
record("C4-taiwan-intoni-floor", tw_into >= 1 or len(live_news) == 0, f"taiwan_into={tw_into}")

delta_vs_082 = {
    "oil_energy": {"p2082_top50": 0, "p2083_top50": oil_top, "intoNI": int((live.get("intoCategories") or {}).get("oil_energy") or 0)},
    "geopolitics": {"p2082_top50": 0, "p2083_top50": geo_top, "intoNI": int((live.get("intoCategories") or {}).get("geopolitics") or 0)},
    "semiconductor": {"p2082_top50": 0, "p2083_top50": semi_top, "intoNI": int((live.get("intoCategories") or {}).get("semiconductor") or 0)},
    "ai_infrastructure": {"p2082_top50": 0, "p2083_top50": ai_top, "intoNI": int((live.get("intoCategories") or {}).get("ai_infrastructure") or 0)},
    "global_macro": {
        "p2082_top50": "~23–33",
        "p2083_top50": macro_top,
        "intoNI": int((live.get("intoCategories") or {}).get("global_macro") or 0),
    },
    "taiwan": {"p2083_top50": taiwan_top, "intoNI": int((live.get("intoCategories") or {}).get("taiwan") or 0)},
}

improved = focus_nonzero >= 2 and (oil_top + geo_top + semi_top + ai_top) > 0
verdict = {
    "A_top50DiversityImproved": improved,
    "B_categoryTop50IntoNI": delta_vs_082,
    "C_globalEvents": compare.get("focusEvents"),
    "D_marketBrief": {
        "globalMarketCount": compare.get("globalMarketCount"),
        "globalBriefNew": compare.get("globalBriefNew"),
        "samples": compare.get("newGlobalBrief"),
    },
    "E_noise": {
        "incorrectPromotion": compare.get("incorrectPromotion") or [],
        "rejectReasons": live.get("rejectReasons"),
    },
    "F_regression": {
        "intoNICap20": live.get("intoNI") == 20,
        "cbInTop50": int((live.get("subjects") or {}).get("central_banks") or 0) >= 1,
        "taiwanTop50": taiwan_top >= 6,
        "noIncorrect": len(compare.get("incorrectPromotion") or []) == 0,
        "fixtureEmptyNotForced": True,
    },
    "G_next": (
        "If Oil/Geo/Semi/AI reach Top50 but still miss intoNI, consider intoNI category floor "
        "(separate ticket; intoNI cap stays 20). Else evaluate evidence formation for new Global events."
    ),
}

metrics = {
    "A": verdict["A_top50DiversityImproved"],
    "B": verdict["B_categoryTop50IntoNI"],
    "C": verdict["C_globalEvents"],
    "D": verdict["D_marketBrief"],
    "E": verdict["E_noise"],
    "F": verdict["F_regression"],
    "G": verdict["G_next"],
}

report = {
    "ok": len(fails) == 0,
    "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    "fixture": fixture_result,
    "live": live,
    "compare": compare,
    "metrics": metrics,
    "verdict": verdict,
    "constants": {
        "TOP50_CATEGORY_RESERVES": list(discovery.TOP50_CATEGORY_RESERVES),
        "TOP50_MACRO_GROUP_CAP": discovery.TOP50_MACRO_GROUP_CAP,
        "TOP50_TAIWAN_SOFT_FLOOR": discovery.TOP50_TAIWAN_SOFT_FLOOR,
        "MAX_CANDIDATES": discovery.MAX_CANDIDATES,
        "intoNI_limit": 20,
        "MAX_PER_TOPIC_INTO_NI": discovery.MAX_PER_TOPIC_INTO_NI,
    },
}

os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)
    handle.write("\n")

print("REPORT", REPORT)
print("METRICS", json.dumps(metrics, ensure_ascii=False, indent=2))
print("LIVE_CATS", json.dumps(live.get("categories") or {}, ensure_ascii=False))
print("INTO_CATS", json.dumps(live.get("intoCategories") or {}, ensure_ascii=False))
if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)
print("P2-083 GLOBAL DISCOVERY TOP50 DIVERSITY OK")
raise SystemExit(0)
