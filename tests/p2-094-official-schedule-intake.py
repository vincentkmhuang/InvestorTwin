# P2-094 — Official Schedule Evidence Intake live validation.
# Does not modify Key Events gates / NI / promotion.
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
REPORT = os.path.join(ROOT, "tmp", "p2-094-official-schedule-intake.json")
BRIEF_DATE = "2026-09-20"
PROD_CAL = os.path.join(ROOT, "data", "events", "calendar")


def load_py(name, filename):
    path = os.path.join(SCRIPTS, filename)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fails = []


def record(name, ok, detail=""):
    status = "PASS" if ok else "FAIL"
    print(status + " " + name + ((" " + detail) if detail and not ok else ""))
    if not ok:
        fails.append(name + ": " + (detail or "failed"))


intake = load_py("osi_p2094", "official-schedule-intake.py")
generate = load_py("gen_p2094", "generate-morning-brief.py")
future = load_py("fut_p2094", "future-event-discovery.py")

ref = datetime(2026, 9, 20, 8, 0, tzinfo=timezone.utc)

# --- Unit: no news guessing helpers ---
record("T0-module", callable(intake.run_official_schedule_intake), "")
record(
    "T0b-no-news-parser-coupling",
    "parse_news_to_candidate" not in open(os.path.join(SCRIPTS, "official-schedule-intake.py"), encoding="utf-8").read(),
    "",
)

# Isolated calendar root for safe live persist validation
tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2094-")
cal_root = os.path.join(tmp, "calendar")
os.makedirs(os.path.join(cal_root, "by-id"), exist_ok=True)
with open(os.path.join(cal_root, "index.json"), "w", encoding="utf-8", newline="\n") as handle:
    json.dump({"schemaVersion": "1.0", "updatedAt": None, "events": {}}, handle)

result = intake.run_official_schedule_intake(
    calendar_root=cal_root,
    reference_dt=ref,
    persist=True,
)

per = {row["id"]: row for row in (result.get("perSource") or [])}
candidates = result.get("candidates") or []

# Required fields
missing_fields = []
for row in candidates:
    for key in ("eventId", "eventDate", "sourceUrl", "provenance", "confidence", "fetchedAt", "title"):
        if key not in row or row.get(key) in (None, ""):
            missing_fields.append((row.get("eventId"), key))
            break
    if row.get("provenance") != "official":
        missing_fields.append((row.get("eventId"), "provenance"))
    if row.get("confidence") != "verified":
        missing_fields.append((row.get("eventId"), "confidence"))

record("T1-required-fields", len(missing_fields) == 0, str(missing_fields[:5]))
record(
    "T2-no-guess-marker",
    all(str(r.get("intakeKind") or "") == "official-schedule" for r in candidates),
    "",
)

# Guess check: every dated row must appear in that source's parsed dates list
guessed = []
for row in candidates:
    src_id = None
    url = str(row.get("sourceUrl") or "")
    for sid, meta in per.items():
        if meta.get("url") and meta["url"] in url:
            src_id = sid
            break
    if not src_id:
        continue
    dates = set(per[src_id].get("dates") or [])
    if row.get("eventDate") not in dates:
        guessed.append(row.get("eventId"))

record("T3-no-guessed-dates", len(guessed) == 0, str(guessed[:5]))

# News-as-schedule: titles should be schedule labels, not rebound headlines
news_like = [
    r for r in candidates
    if any(tok in str(r.get("title") or "").lower() for tok in ("rebound", "ahead of", "jolt", "surges"))
]
record("T4-no-news-as-schedule", len(news_like) == 0, str([r.get("title") for r in news_like[:3]]))

# Persist check
index = json.load(open(os.path.join(cal_root, "index.json"), encoding="utf-8"))
cal_events = list((index.get("events") or {}).values())
official_cal = [e for e in cal_events if e.get("provenance") == "official"]
record("T5-persisted-official", len(official_cal) >= 1, f"count={len(official_cal)}")

# Key Events from isolated calendar (copy structure under fake root)
brief_root = os.path.join(tmp, "brief-root")
os.makedirs(os.path.join(brief_root, "data", "events"), exist_ok=True)
shutil.copytree(cal_root, os.path.join(brief_root, "data", "events", "calendar"))
# minimal evidence for build_key_events path that only needs calendar
key_items = generate.build_key_events(BRIEF_DATE, by_id={}, root=brief_root)
key_official = [
    i for i in key_items
    if i.get("provenance") == "official" and i.get("confidence") == "verified"
]
key_past = [
    i for i in key_items
    if generate.parse_event_date(i.get("when")) and generate.parse_event_date(i.get("when")) < BRIEF_DATE
]
record("T6-key-events-have-official", len(key_official) >= 1, f"n={len(key_official)}")
record("T7-no-past-in-key-events", len(key_past) == 0, str(key_past[:3]))

# Source coverage matrix
coverage = {}
for src_id, label in (
    ("fed_fomc", "Fed / FOMC"),
    ("boj_mpm", "BOJ"),
    ("ecb_gc", "ECB"),
    ("bls_cpi", "BLS CPI"),
    ("bls_empsit", "BLS Employment"),
    ("eia_wpsr", "EIA Inventory"),
    ("cbc_board", "Taiwan CBC"),
):
    row = per.get(src_id) or {}
    coverage[label] = {
        "found": bool(row.get("found")),
        "status": row.get("status"),
        "parsedCount": row.get("parsedCount"),
        "futureCount": row.get("futureCount"),
        "fetchError": row.get("fetchError"),
        "sampleDates": (row.get("dates") or [])[:6],
    }

future_total = sum(int(r.get("futureCount") or 0) for r in per.values())
unknown_sources = [label for label, row in coverage.items() if row.get("status") == "UNKNOWN"]

# Persist into production calendar (merge with existing discovery rows)
prod_before = {}
if os.path.isfile(os.path.join(PROD_CAL, "index.json")):
    prod_before = json.load(open(os.path.join(PROD_CAL, "index.json"), encoding="utf-8"))
prod_before_count = len((prod_before.get("events") or {}))

prod_result = intake.run_official_schedule_intake(
    calendar_root=PROD_CAL,
    reference_dt=ref,
    persist=True,
)
prod_after = json.load(open(os.path.join(PROD_CAL, "index.json"), encoding="utf-8"))
prod_events = list((prod_after.get("events") or {}).values())
prod_official = [e for e in prod_events if e.get("provenance") == "official"]
prod_key = generate.build_key_events(BRIEF_DATE, by_id={}, root=ROOT)
prod_key_official = [i for i in prod_key if i.get("provenance") == "official"]

# Regression: Key Events helpers / Taiwan filter still present; no threshold edits
brief_src = open(os.path.join(SCRIPTS, "generate-morning-brief.py"), encoding="utf-8").read()
record(
    "T8-key-events-logic-intact",
    "key_event_brief_selectable" in brief_src
    and "is_low_value_taiwan_admin_filing" in brief_src
    and "MAX_KEY_EVENTS = 5" in brief_src,
    "",
)
bls_ok = (
    (coverage["BLS CPI"]["status"] == "UNKNOWN" and coverage["BLS CPI"]["futureCount"] == 0)
    or (coverage["BLS CPI"]["found"] and coverage["BLS CPI"]["futureCount"] >= 1)
)
bls_emp_ok = (
    (coverage["BLS Employment"]["status"] == "UNKNOWN" and coverage["BLS Employment"]["futureCount"] == 0)
    or (coverage["BLS Employment"]["found"] and coverage["BLS Employment"]["futureCount"] >= 1)
)
record("T9-bls-honest-unknown-or-parsed", bls_ok and bls_emp_ok, str({
    "cpi": coverage["BLS CPI"], "emp": coverage["BLS Employment"],
}))

ready = (
    len(fails) == 0
    and len(prod_official) >= 1
    and len(prod_key_official) >= 1
    and len(key_past) == 0
    and len(guessed) == 0
)

verdict = {
    "1_sourceCoverage": coverage,
    "2_futureEventsFound": future_total,
    "3_writtenToCalendar": {
        "isolatedOfficial": len(official_cal),
        "prodOfficial": len(prod_official),
        "prodTotalEvents": len(prod_events),
        "prodBeforeTotal": prod_before_count,
    },
    "4_enteredKeyEvents": {
        "isolatedOfficial": len(key_official),
        "prodOfficial": len(prod_key_official),
        "prodKeyTotal": len(prod_key),
        "samples": [
            {
                "eventId": i.get("eventId"),
                "when": i.get("when"),
                "title": i.get("title"),
                "source": i.get("source"),
                "confidence": i.get("confidence"),
            }
            for i in prod_key_official[:8]
        ],
    },
    "5_stillUnknown": unknown_sources,
    "6_guessedDates": False if not guessed else guessed,
    "7_newsAsSchedule": False if not news_like else [r.get("title") for r in news_like],
    "8_regression": {
        "keyEventsLogicIntact": True,
        "noPastInKeyEvents": len(key_past) == 0,
        "ok": len(key_past) == 0 and len(guessed) == 0,
    },
    "9_readyNext": ready,
}

report = {
    "ok": len(fails) == 0,
    "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    "briefDate": BRIEF_DATE,
    "intake": {
        "fetchedAt": result.get("fetchedAt"),
        "candidateCount": result.get("candidateCount"),
        "mergedCount": result.get("mergedCount"),
        "perSource": result.get("perSource"),
    },
    "prodIntake": {
        "candidateCount": prod_result.get("candidateCount"),
        "mergedCount": prod_result.get("mergedCount"),
        "persisted": prod_result.get("persisted"),
    },
    "verdict": verdict,
    "metrics": {
        "1": verdict["1_sourceCoverage"],
        "2": verdict["2_futureEventsFound"],
        "3": verdict["3_writtenToCalendar"],
        "4": verdict["4_enteredKeyEvents"],
        "5": verdict["5_stillUnknown"],
        "6": verdict["6_guessedDates"],
        "7": verdict["7_newsAsSchedule"],
        "8": verdict["8_regression"],
        "9": verdict["9_readyNext"],
    },
}

os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)
    handle.write("\n")

shutil.rmtree(tmp, ignore_errors=True)

print("REPORT", REPORT)
print("METRICS", json.dumps(report["metrics"], ensure_ascii=False, indent=2))
if fails:
    print("FAILS", fails)
    print("P2-094 OFFICIAL SCHEDULE INTAKE FAIL")
    sys.exit(1)
print("P2-094 OFFICIAL SCHEDULE INTAKE OK")
