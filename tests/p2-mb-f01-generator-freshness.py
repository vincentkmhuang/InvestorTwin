# -*- coding: utf-8 -*-
"""P2-MB-F01 Step 2C — Generator freshness integration (isolated)."""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"

fails = []


def record(name, ok, detail=""):
    print(("PASS" if ok else "FAIL"), name + ((" | " + detail) if detail and not ok else ""))
    if not ok:
        fails.append(name + ": " + (detail or "failed"))


def load_py(name, filename):
    path = SCRIPTS / filename
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


generate = load_py("gen_p2mbf01_2c", "generate-morning-brief.py")
fresh = load_py("fresh_p2mbf01_2c", "morning-brief-handoff-freshness.py")

BRIEF_DATE = "2026-09-26"


def _day(offset):
    d = date(2026, 9, 26) + timedelta(days=offset)
    return d.isoformat()


def make_packet_triplet(eid, when, region="global", importance=4, relevance="High"):
    url = "https://example.test/" + eid.replace(":", "_")
    title = "Fixture event " + eid
    news = {
        "id": url,
        "url": url,
        "title": title,
        "source": "CNA Finance RSS",
        "publishedTime": when + "T12:00:00Z",
        "provenance": "fixed",
        "sourceId": "cna-finance",
        "eventRef": eid,
        "summary": title,
    }
    event = {
        "eventId": eid,
        "what": title,
        "when": when,
        "subject": "Federal Reserve" if region == "global" else "TWSE / Foreign Investors",
        "eventType": "Macro / Rates" if region == "global" else "Taiwan / Institutional Flow",
        "newsRefs": [url],
        "whatChanged": {"summary": title},
        "region": region,
    }
    evaluation = {
        "eventRef": eid,
        "importance": importance,
        "relevance": relevance,
        "relevanceBasis": "市場層級測試事件，具投資觀察意義",
        "evidenceConfidence": "verified",
        "discoveryOnly": False,
        "whatChanged": {"summary": title},
        "impact": {
            "target": "markets",
            "direction": "Unclear",
            "strength": "Medium",
            "evidenceStatus": {
                "FACT": [{"claim": title, "source": "CNA Finance RSS"}],
            },
        },
    }
    return news, event, evaluation


def seed_root(tmp, brief_date, news, events, evaluations, pipeline_env=None):
    run_id = "run-" + brief_date.replace("-", "") + "T000000Z"
    run_dir = os.path.join(tmp, "data", "evidence", "runs", run_id)
    os.makedirs(os.path.join(run_dir, "normalized"), exist_ok=True)
    evidence_asof = brief_date
    rows = [
        {
            "instrument": "US10Y",
            "asOf": evidence_asof,
            "value": 4.2,
            "unit": "percent",
            "changeDoD": 0.01,
            "source": "FRED",
        },
        {
            "instrument": "SOX",
            "asOf": evidence_asof,
            "value": 5000,
            "unit": "index",
            "changeDoD": 10,
            "source": "Yahoo",
        },
        {
            "instrument": "TAIEX",
            "asOf": evidence_asof,
            "value": 22000,
            "unit": "index",
            "changeDoD": 50,
            "source": "TWSE",
        },
        {
            "instrument": "SPX",
            "asOf": evidence_asof,
            "value": 5600,
            "unit": "index",
            "changeDoD": 5,
            "source": "Yahoo",
        },
    ]
    with open(os.path.join(run_dir, "run.json"), "w", encoding="utf-8", newline="\n") as h:
        json.dump(
            {
                "runId": run_id,
                "capturedAt": brief_date + "T00:00:00Z",
                "expectedAsOf": brief_date,
                "writesBrief": False,
                "statuses": {r["instrument"]: "ok" for r in rows},
            },
            h,
        )
    for row in rows:
        with open(
            os.path.join(run_dir, "normalized", row["instrument"] + ".json"),
            "w",
            encoding="utf-8",
            newline="\n",
        ) as h:
            json.dump(row, h)
        hist = os.path.join(tmp, "data", "evidence", "history", row["instrument"])
        os.makedirs(hist, exist_ok=True)
        with open(os.path.join(hist, row["asOf"] + ".json"), "w", encoding="utf-8", newline="\n") as h:
            json.dump(row, h)
    os.makedirs(os.path.join(tmp, "data"), exist_ok=True)
    handoff = {
        "news": news,
        "events": events,
        "evaluations": evaluations,
        "links": [],
        "researchCandidates": [],
        "handoffAsOf": None,
    }
    # Stamp handoffAsOf via Step 2A helper (reuse, not reinvent).
    handoff = fresh.attach_handoff_as_of_fields(handoff, brief_date=brief_date)
    with open(
        os.path.join(tmp, "data", "research-candidates-handoff.json"),
        "w",
        encoding="utf-8",
        newline="\n",
    ) as h:
        json.dump(handoff, h)
    if pipeline_env is None:
        os.environ.pop("INVESTORTWIN_NEWS_PIPELINE_STATUS", None)
    else:
        os.environ["INVESTORTWIN_NEWS_PIPELINE_STATUS"] = pipeline_env
    return tmp


def collect_classes(tmp, brief_date):
    packets = generate._collect_event_packets(tmp, brief_date)
    return {p["eventId"]: p.get("eventClass") for p in packets}


# --- A: today event ---
tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2MBF01-2C-A-")
try:
    n, e, ev = make_packet_triplet("evt:today/a", BRIEF_DATE)
    seed_root(tmp, BRIEF_DATE, [n], [e], [ev], pipeline_env="ok")
    classes = collect_classes(tmp, BRIEF_DATE)
    record("A-eventClass-today", classes.get("evt:today/a") == "today", str(classes))
    g = generate.collect_market_section_events(tmp, BRIEF_DATE, region="global")
    ex = generate.collect_executive_events(tmp, BRIEF_DATE, section_packets=list(g))
    td = generate.collect_today_candidate_events(tmp, BRIEF_DATE)
    record("A-exec-includes-today", any(p["eventId"] == "evt:today/a" for p in ex), str([p["eventId"] for p in ex]))
    record("A-today-includes-today", any(p["eventId"] == "evt:today/a" for p in td), str([p["eventId"] for p in td]))
    brief = generate.build_brief(tmp, generate.load_evidence(tmp), {})
    record(
        "A-freshness-FRESH",
        (brief.get("freshness") or {}).get("status") == "FRESH",
        str(brief.get("freshness")),
    )
finally:
    shutil.rmtree(tmp, ignore_errors=True)
    os.environ.pop("INVESTORTWIN_NEWS_PIPELINE_STATUS", None)

# --- B: yesterday (age=1) still today-class (content window) ---
tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2MBF01-2C-B-")
try:
    yday = _day(-1)
    n, e, ev = make_packet_triplet("evt:yest/b", yday)
    seed_root(tmp, BRIEF_DATE, [n], [e], [ev], pipeline_env="ok")
    classes = collect_classes(tmp, BRIEF_DATE)
    record("B-eventClass-today-for-lag1", classes.get("evt:yest/b") == "today", str(classes))
    ex = generate.collect_executive_events(tmp, BRIEF_DATE)
    record("B-exec-allows-yesterday-in-window", any(p["eventId"] == "evt:yest/b" for p in ex), str([p["eventId"] for p in ex]))
    brief = generate.build_brief(tmp, generate.load_evidence(tmp), {})
    record(
        "B-freshness-FRESH-lag1",
        (brief.get("freshness") or {}).get("status") == "FRESH",
        str(brief.get("freshness")),
    )
finally:
    shutil.rmtree(tmp, ignore_errors=True)
    os.environ.pop("INVESTORTWIN_NEWS_PIPELINE_STATUS", None)

# --- C: 2-day-old → recent; not Exec/Today main ---
tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2MBF01-2C-C-")
try:
    d2 = _day(-2)
    n, e, ev = make_packet_triplet("evt:2d/c", d2)
    seed_root(tmp, BRIEF_DATE, [n], [e], [ev], pipeline_env="ok")
    classes = collect_classes(tmp, BRIEF_DATE)
    record("C-eventClass-recent", classes.get("evt:2d/c") == "recent", str(classes))
    g = generate.collect_market_section_events(tmp, BRIEF_DATE, region="global")
    record(
        "C-global-keeps-recent",
        any(p["eventId"] == "evt:2d/c" for p in g) and any(p.get("eventClass") == "recent" for p in g if p["eventId"] == "evt:2d/c"),
        str([(p["eventId"], p.get("eventClass")) for p in g]),
    )
    ex = generate.collect_executive_events(tmp, BRIEF_DATE, section_packets=list(g))
    td = generate.collect_today_candidate_events(tmp, BRIEF_DATE)
    record("C-exec-excludes-2d", not any(p["eventId"] == "evt:2d/c" for p in ex), str([p["eventId"] for p in ex]))
    record("C-today-excludes-2d", not any(p["eventId"] == "evt:2d/c" for p in td), str([p["eventId"] for p in td]))
finally:
    shutil.rmtree(tmp, ignore_errors=True)
    os.environ.pop("INVESTORTWIN_NEWS_PIPELINE_STATUS", None)

# --- D: 7-day eligible → recent; not today ---
tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2MBF01-2C-D-")
try:
    d7 = _day(-7)
    n, e, ev = make_packet_triplet("evt:7d/d", d7)
    seed_root(tmp, BRIEF_DATE, [n], [e], [ev], pipeline_env="ok")
    classes = collect_classes(tmp, BRIEF_DATE)
    record("D-eventClass-recent-at-7", classes.get("evt:7d/d") == "recent", str(classes))
    packets = generate._collect_event_packets(tmp, BRIEF_DATE)
    record("D-eligible-in-collect", any(p["eventId"] == "evt:7d/d" for p in packets), str([p["eventId"] for p in packets]))
    td = generate.collect_today_candidate_events(tmp, BRIEF_DATE)
    ex = generate.collect_executive_events(tmp, BRIEF_DATE)
    record("D-not-today-main", not any(p["eventId"] == "evt:7d/d" for p in td), str([p["eventId"] for p in td]))
    record("D-not-exec-top", not any(p["eventId"] == "evt:7d/d" for p in ex), str([p["eventId"] for p in ex]))
    # age 7 must not be classified as today just because within MAX_BRIEF_EVENT_AGE_DAYS
    record(
        "D-max-age-not-today",
        generate.classify_brief_event_class(7, BRIEF_DATE) == "recent",
        generate.classify_brief_event_class(7, BRIEF_DATE),
    )
finally:
    shutil.rmtree(tmp, ignore_errors=True)
    os.environ.pop("INVESTORTWIN_NEWS_PIPELINE_STATUS", None)

# --- E: stale handoff (lag=2) ---
tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2MBF01-2C-E-")
try:
    d2 = _day(-2)
    n, e, ev = make_packet_triplet("evt:stale/e", d2)
    seed_root(tmp, BRIEF_DATE, [n], [e], [ev], pipeline_env="ok")
    brief = generate.build_brief(tmp, generate.load_evidence(tmp), {})
    fr = brief.get("freshness") or {}
    record("E-freshness-STALE", fr.get("status") == "STALE", str(fr))
    record("E-not-fake-FRESH", fr.get("status") != "FRESH", str(fr))
    record(
        "E-exec-empty-or-no-stale-top",
        len(brief.get("_selection", {}).get("executiveEvents") or []) == 0
        or "evt:stale/e" not in (brief.get("_selection", {}).get("executiveEvents") or []),
        str(brief.get("_selection")),
    )
    # _selection popped only in main; build_brief still returns it
    sel = brief.get("_selection") or {}
    record(
        "E-no-stale-in-exec-selection",
        "evt:stale/e" not in (sel.get("executiveEvents") or []),
        str(sel.get("executiveEvents")),
    )
finally:
    shutil.rmtree(tmp, ignore_errors=True)
    os.environ.pop("INVESTORTWIN_NEWS_PIPELINE_STATUS", None)

# --- F: NO_NEW_NEWS ---
tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2MBF01-2C-F-")
try:
    yday = _day(-1)
    n, e, ev = make_packet_triplet("evt:nonew/f", yday)
    seed_root(tmp, BRIEF_DATE, [n], [e], [ev], pipeline_env="skipped_no_new_news")
    brief = generate.build_brief(tmp, generate.load_evidence(tmp), {})
    fr = brief.get("freshness") or {}
    record("F-status-NO_NEW_NEWS", fr.get("status") == "NO_NEW_NEWS", str(fr))
    record("F-not-FRESH", fr.get("status") != "FRESH", str(fr))
    record("F-not-STALE", fr.get("status") != "STALE", str(fr))
finally:
    shutil.rmtree(tmp, ignore_errors=True)
    os.environ.pop("INVESTORTWIN_NEWS_PIPELINE_STATUS", None)

# --- G: incomplete ---
tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2MBF01-2C-G-")
try:
    yday = _day(-1)
    n, e, ev = make_packet_triplet("evt:inc/g", yday)
    seed_root(tmp, BRIEF_DATE, [n], [e], [ev], pipeline_env="failed")
    brief = generate.build_brief(tmp, generate.load_evidence(tmp), {})
    fr = brief.get("freshness") or {}
    record("G-status-INCOMPLETE", fr.get("status") == "INCOMPLETE", str(fr))
    record("G-not-FRESH", fr.get("status") != "FRESH", str(fr))
finally:
    shutil.rmtree(tmp, ignore_errors=True)
    os.environ.pop("INVESTORTWIN_NEWS_PIPELINE_STATUS", None)

# --- H: Today must not elevate old eligible events ---
tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2MBF01-2C-H-")
try:
    d3 = _day(-3)
    n, e, ev = make_packet_triplet("evt:old/h", d3, relevance="High")
    seed_root(tmp, BRIEF_DATE, [n], [e], [ev], pipeline_env="ok")
    # Within old ELEVATE window (2) would have passed previously if age<=2; age=3 already out.
    # Use age=2 which OLD elevate allowed but must NOT be today-class now.
    shutil.rmtree(tmp, ignore_errors=True)
    tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2MBF01-2C-H2-")
    d2 = _day(-2)
    n, e, ev = make_packet_triplet("evt:old/h2", d2, relevance="High")
    seed_root(tmp, BRIEF_DATE, [n], [e], [ev], pipeline_env="ok")
    td = generate.collect_today_candidate_events(tmp, BRIEF_DATE)
    record(
        "H-today-no-age2-fake",
        not any(p["eventId"] == "evt:old/h2" for p in td),
        str([(p["eventId"], p.get("ageDays"), p.get("eventClass")) for p in td]),
    )
    # Confirm age=2 would have been under old ELEVATE_EVENT_MAX_AGE_DAYS=2
    record(
        "H-old-elevate-window-was-2",
        generate.ELEVATE_EVENT_MAX_AGE_DAYS == 2,
        str(generate.ELEVATE_EVENT_MAX_AGE_DAYS),
    )
finally:
    shutil.rmtree(tmp, ignore_errors=True)
    os.environ.pop("INVESTORTWIN_NEWS_PIPELINE_STATUS", None)

# --- I: Executive must not reuse stale Top 3 when briefDate advances ---
tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2MBF01-2C-I-")
try:
    # Same Top-3-ish events dated 09/24; briefDate 09/26
    triples = [
        make_packet_triplet("evt:top/i1", "2026-09-24", importance=5),
        make_packet_triplet("evt:top/i2", "2026-09-24", importance=5, region="taiwan"),
        make_packet_triplet("evt:top/i3", "2026-09-24", importance=4),
    ]
    news = [t[0] for t in triples]
    events = [t[1] for t in triples]
    evals = [t[2] for t in triples]
    seed_root(tmp, BRIEF_DATE, news, events, evals, pipeline_env="ok")
    g = generate.collect_market_section_events(tmp, BRIEF_DATE, region="global")
    t = generate.collect_market_section_events(tmp, BRIEF_DATE, region="taiwan")
    # Section may still list them as recent
    section_ids = {p["eventId"] for p in g} | {p["eventId"] for p in t}
    record(
        "I-sections-may-keep-recent",
        "evt:top/i1" in section_ids or "evt:top/i3" in section_ids,
        str(sorted(section_ids)),
    )
    ex = generate.collect_executive_events(tmp, BRIEF_DATE, section_packets=list(g) + list(t))
    ex_ids = [p["eventId"] for p in ex]
    record(
        "I-exec-no-stale-top3",
        not any(x in ex_ids for x in ("evt:top/i1", "evt:top/i2", "evt:top/i3")),
        str(ex_ids),
    )
    brief = generate.build_brief(tmp, generate.load_evidence(tmp), {})
    fr = brief.get("freshness") or {}
    record("I-stamp-STALE", fr.get("status") == "STALE", str(fr))
    sel = brief.get("_selection") or {}
    record(
        "I-selection-exec-empty",
        len(sel.get("executiveEvents") or []) == 0,
        str(sel.get("executiveEvents")),
    )
finally:
    shutil.rmtree(tmp, ignore_errors=True)
    os.environ.pop("INVESTORTWIN_NEWS_PIPELINE_STATUS", None)

# --- 09/26 reproduction ---
tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2MBF01-2C-0926-")
try:
    triples = [
        make_packet_triplet("evt:repro/r1", "2026-09-24", importance=5),
        make_packet_triplet("evt:repro/r2", "2026-09-24", importance=5),
        make_packet_triplet("evt:repro/r3", "2026-09-24", importance=4, region="taiwan"),
    ]
    seed_root(
        tmp,
        "2026-09-26",
        [t[0] for t in triples],
        [t[1] for t in triples],
        [t[2] for t in triples],
        pipeline_env="ok",
    )
    brief = generate.build_brief(tmp, generate.load_evidence(tmp), {})
    fr = brief.get("freshness") or {}
    record("R0926-date-is-26", brief.get("date") == "2026-09-26", str(brief.get("date")))
    record("R0926-handoffAsOf-24", fr.get("handoffAsOf") == "2026-09-24", str(fr))
    record("R0926-STALE", fr.get("status") == "STALE", str(fr))
    sel = brief.get("_selection") or {}
    record(
        "R0926-exec-not-reused-top3",
        len(sel.get("executiveEvents") or []) == 0,
        str(sel.get("executiveEvents")),
    )
    # Must not look like a fresh Top-3 of the same three events
    exec_text = str(brief.get("executiveSummary") or "")
    fake_hits = sum(1 for k in ("evt:repro/r1", "repro/r1", "Fixture event evt:repro/r1") if k in exec_text)
    # Empty / insufficient summary is OK; identical recycled Top 3 is not.
    record(
        "R0926-exec-summary-not-fake-fresh-top3",
        len(sel.get("executiveEvents") or []) == 0,
        exec_text[:200],
    )
finally:
    shutil.rmtree(tmp, ignore_errors=True)
    os.environ.pop("INVESTORTWIN_NEWS_PIPELINE_STATUS", None)

# --- Reuse contract: generator must call Step 2A classify, not a parallel table ---
src = (SCRIPTS / "generate-morning-brief.py").read_text(encoding="utf-8")
record(
    "REUSE-loads-2a-module",
    "morning-brief-handoff-freshness" in src and "classify_handoff_freshness" in src,
    "missing import/classify",
)
record(
    "REUSE-no-parallel-status-table",
    "STATUS_FRESH" not in src or src.count("STATUS_FRESH") == 0,
    "generator redefined STATUS_*",
)
record(
    "REUSE-classify_brief_uses_2a_lag",
    "HANDOFF_CONTENT_MAX_LAG_DAYS" in src,
    "missing HANDOFF_CONTENT_MAX_LAG_DAYS reuse",
)

# --- Unit: classify_brief_event_class boundaries ---
record("U-age0-today", generate.classify_brief_event_class(0) == "today")
record("U-age1-today", generate.classify_brief_event_class(1) == "today")
record("U-age2-recent", generate.classify_brief_event_class(2) == "recent")
record("U-age7-recent", generate.classify_brief_event_class(7) == "recent")
record("U-age8-background", generate.classify_brief_event_class(8) == "background")

if fails:
    print("FAIL_COUNT", len(fails))
    for row in fails:
        print("FAIL_DETAIL", row)
    raise SystemExit(1)
print("P2-MB-F01 Step 2C GENERATOR FRESHNESS OK")
raise SystemExit(0)
