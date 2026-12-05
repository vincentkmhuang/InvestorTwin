# -*- coding: utf-8 -*-
"""P2-MB-F01 Step 2A — Handoff freshness isolated tests (SPEC v1.1)."""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"


def load_py(name, filename):
    path = SCRIPTS / filename
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fresh = load_py("mb_f01_fresh", "morning-brief-handoff-freshness.py")
publish = load_py("mb_f01_pub", "publish-research-candidates-handoff.py")

fails = []


def record(name, ok, detail=""):
    print(("PASS" if ok else "FAIL"), name + ((" | " + detail) if detail and not ok else ""))
    if not ok:
        fails.append(name + ": " + (detail or "failed"))


def handoff_with_day(day, title="fixture"):
    return {
        "news": [
            {
                "id": "n-" + day,
                "url": "https://example.test/" + day,
                "title": title,
                "publishedTime": day + "T20:00:00Z",
                "source": "fixture",
                "sourceId": "fixture",
            }
        ],
        "events": [
            {
                "eventId": "evt-" + day,
                "when": day,
                "what": title,
                "newsRefs": ["n-" + day],
            }
        ],
        "links": [],
        "evaluations": [],
        "researchCandidates": [],
    }


# --- handoffAsOf ---
h = handoff_with_day("2026-09-24")
as_of = fresh.compute_handoff_as_of(h)
record("T0-handoffAsOf-from-publishedTime", as_of == "2026-09-24", str(as_of))

h2 = handoff_with_day("2026-09-23")
h2["news"].append(
    {
        "id": "n-later",
        "url": "https://example.test/later",
        "title": "later",
        "publishedTime": "2026-09-25T01:00:00Z",
    }
)
record(
    "T0b-handoffAsOf-max",
    fresh.compute_handoff_as_of(h2) == "2026-09-25",
    str(fresh.compute_handoff_as_of(h2)),
)

# --- lag window ---
record("T1-lag0", fresh.content_lag_days("2026-09-26", "2026-09-26") == 0, "")
record("T1b-lag1", fresh.content_lag_days("2026-09-26", "2026-09-25") == 1, "")
record("T1c-lag2", fresh.content_lag_days("2026-09-26", "2026-09-24") == 2, "")
record(
    "T1d-window-const",
    fresh.HANDOFF_CONTENT_MAX_LAG_DAYS == 1,
    str(fresh.HANDOFF_CONTENT_MAX_LAG_DAYS),
)

# --- FRESH lag=0 ---
r = fresh.classify_handoff_freshness(
    "2026-09-26", handoff_with_day("2026-09-26"), "ok"
)
record("T2-fresh-lag0", r["status"] == "FRESH", json.dumps(r, ensure_ascii=False))

# --- FRESH / prior US day lag=1 (TW 08:00 scenario) ---
r = fresh.classify_handoff_freshness(
    "2026-09-26", handoff_with_day("2026-09-25"), "ok"
)
record(
    "T3-prior-us-session-lag1-fresh",
    r["status"] == "FRESH" and r["contentLagDays"] == 1,
    json.dumps(r, ensure_ascii=False),
)

# --- NO_NEW_NEWS lag=1 ---
r = fresh.classify_handoff_freshness(
    "2026-09-26", handoff_with_day("2026-09-25"), "skipped_no_new_news"
)
record(
    "T4-no-new-news-not-stale",
    r["status"] == "NO_NEW_NEWS",
    json.dumps(r, ensure_ascii=False),
)

# --- 09/26 reproduction STALE ---
r = fresh.classify_handoff_freshness(
    "2026-09-26", handoff_with_day("2026-09-24"), "skipped_no_new_news"
)
record(
    "T5-20260926-reproduction-stale",
    r["status"] == "STALE"
    and r["handoffAsOf"] == "2026-09-24"
    and r["contentLagDays"] == 2,
    json.dumps(r, ensure_ascii=False),
)

# same STALE even if pipeline status was ok (content wins)
r = fresh.classify_handoff_freshness(
    "2026-09-26", handoff_with_day("2026-09-24"), "ok"
)
record("T5b-stale-even-if-pipeline-ok", r["status"] == "STALE", r["status"])

# --- INCOMPLETE ---
r = fresh.classify_handoff_freshness(
    "2026-09-26", handoff_with_day("2026-09-26"), "failed"
)
record("T6-failed-incomplete", r["status"] == "INCOMPLETE", r["status"])

r = fresh.classify_handoff_freshness(
    "2026-09-26", handoff_with_day("2026-09-26"), "skipped_insufficient_news"
)
record("T6b-insufficient-incomplete", r["status"] == "INCOMPLETE", r["status"])

r = fresh.classify_handoff_freshness("2026-09-26", {"news": [], "events": []}, "ok")
record("T6c-missing-asof-incomplete", r["status"] == "INCOMPLETE", r["status"])

# NO_NEW_NEWS must not equal STALE for lag=1
r_nn = fresh.classify_handoff_freshness(
    "2026-09-26", handoff_with_day("2026-09-25"), "skipped_no_new_news"
)
r_st = fresh.classify_handoff_freshness(
    "2026-09-26", handoff_with_day("2026-09-24"), "skipped_no_new_news"
)
record(
    "T7-no-new-vs-stale-separated",
    r_nn["status"] == "NO_NEW_NEWS" and r_st["status"] == "STALE",
    r_nn["status"] + "/" + r_st["status"],
)

# --- publish stamps handoffAsOf ---
with tempfile.TemporaryDirectory() as td:
    path = os.path.join(td, "research-candidates-handoff.json")
    payload = handoff_with_day("2026-09-25")
    # eligible candidates empty ok
    out = publish.publish_handoff(payload, path, replace=True)
    loaded = json.loads(Path(path).read_text(encoding="utf-8"))
    record(
        "T8-publish-stamps-handoffAsOf",
        loaded.get("handoffAsOf") == "2026-09-25" and out.get("handoffAsOf") == "2026-09-25",
        str(loaded.get("handoffAsOf")),
    )

# equality alone is not required for FRESH (lag=1 still FRESH)
record(
    "T9-not-equality-only",
    fresh.classify_handoff_freshness(
        "2026-09-26", handoff_with_day("2026-09-25"), "ok"
    )["status"]
    == "FRESH",
    "",
)

# --- future event must not inflate handoffAsOf ---
h_fut = handoff_with_day("2026-09-24")
h_fut["events"].append(
    {
        "eventId": "evt-future",
        "when": "2026-10-01",
        "what": "future must not set content as-of",
    }
)
record(
    "T10-future-event-excluded-from-asof",
    fresh.compute_handoff_as_of(h_fut, brief_date="2026-09-26") == "2026-09-24",
    str(fresh.compute_handoff_as_of(h_fut, brief_date="2026-09-26")),
)
r_fut = fresh.classify_handoff_freshness("2026-09-26", h_fut, "ok")
record(
    "T10b-future-cannot-make-fresh",
    r_fut["status"] == "STALE" and r_fut["handoffAsOf"] == "2026-09-24",
    json.dumps(r_fut, ensure_ascii=False),
)

report = {
    "ok": len(fails) == 0,
    "fails": fails,
    "sprint": "P2-MB-F01-Step2A",
}
out_path = ROOT / "tmp" / "p2-mb-f01-handoff-freshness.json"
out_path.parent.mkdir(parents=True, exist_ok=True)
out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("REPORT", out_path)
if fails:
    print("P2-MB-F01 STEP2A HANDOFF FRESHNESS FAIL")
    sys.exit(1)
print("P2-MB-F01 STEP2A HANDOFF FRESHNESS OK")
sys.exit(0)
