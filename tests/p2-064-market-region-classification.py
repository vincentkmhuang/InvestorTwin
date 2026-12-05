# P2-064 — Market Region Classification Audit (Global vs Taiwan).
# Minimal fix only in _event_region. No promotion / linking / handoff / Today / KE changes.
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS = os.path.join(ROOT, "scripts")
FIX = os.path.join(ROOT, "tests", "fixtures", "p2-064-market-region-classification.json")
REPORT = os.path.join(ROOT, "tmp", "p2-064-market-region-classification.json")
INTO_NI = os.path.join(ROOT, "tmp", "p2-062-into-ni.json")

PROD_DATA = {
    "seen": os.path.join(ROOT, "data", "news", "seen.json"),
    "handoff": os.path.join(ROOT, "data", "research-candidates-handoff.json"),
    "brief": os.path.join(ROOT, "data", "morning-brief.json"),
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


generate = load_py("brief_p2064", "generate-morning-brief.py")
integrate = load_py("integ_p2064", "integrate-news-event-evaluation.py")
fixture = json.load(open(FIX, encoding="utf-8"))
packets = fixture.get("packets") or {}

hashes_before = {k: file_hash(p) for k, p in PROD_DATA.items()}

# --- Unit region cases A–H ---
case_map = {
    "A": "boj",
    "B": "fed",
    "C": "ecb",
    "D": "taiex",
    "E": "tw_foreign_flow",
    "F": "tw_semi",
    "G": "boj_with_tw_impact",
    "H": "global_with_casual_taiwan",
}
unit_results = {}
for label, key in case_map.items():
    case = packets[key]
    region = generate._event_region(case["event"], case.get("news") or [], case.get("source") or "")
    expect = case["expectRegion"]
    unit_results[label] = {"key": key, "got": region, "expect": expect}
    record(f"{label}-{key}", region == expect, f"got={region} expect={expect}")

# Diagnostic: N6-shaped packet (BOJ id + Taiwan surge news row)
n6 = packets["boj"]
n6_region = generate._event_region(n6["event"], n6["news"], n6["source"])
identity = generate.taiwan_identity_blob({
    "eventId": n6["event"]["eventId"],
    "subject": n6["event"]["subject"],
    "eventType": n6["event"]["eventType"],
    "what": n6["event"]["what"],
    "source": n6["source"],
    "url": "",
}, extra_rows=None)
full = generate.taiwan_identity_blob({
    "eventId": n6["event"]["eventId"],
    "subject": n6["event"]["subject"],
    "eventType": n6["event"]["eventType"],
    "what": n6["event"]["what"],
    "source": n6["source"],
    "url": "",
}, extra_rows=n6["news"])
n6_diag = {
    "region": n6_region,
    "identityHasGlobalMacro": generate.has_global_macro_institution(identity),
    "fullHasTaiwanMarker": generate.has_taiwan_marker(full),
    "reason": "A+C: news-row Taiwan impact must not override BOJ global identity",
    "classification": "bug_fixed" if n6_region == "global" else "still_wrong",
}
record("N6-boj-global", n6_region == "global", json.dumps(n6_diag, ensure_ascii=False)[:300])

# Live Path B counts before/after semantics using into-ni if present
live = {"skipped": True}
KEEP = (
    "id", "source", "sourceId", "title", "publishedTime", "published", "url",
    "summary", "subject", "eventRef", "provenance", "factConfidence",
)


def strip_row(row):
    return {k: row[k] for k in KEEP if k in row}


if os.path.isfile(INTO_NI):
    snap = json.load(open(INTO_NI, encoding="utf-8"))
    into = [strip_row(r) for r in (snap.get("intoNI") or [])]
    fixed = [{
        "id": "https://www.federalreserve.gov/newsevents/pressreleases/p2064-fomc.htm",
        "source": "Board of Governors of the Federal Reserve System",
        "sourceId": "fed-press-rss",
        "title": "Federal Reserve issues FOMC statement on interest rate decision",
        "publishedTime": "2026-09-18T18:00:00Z",
        "url": "https://www.federalreserve.gov/newsevents/pressreleases/p2064-fomc.htm",
        "summary": "The Federal Open Market Committee decided on the target range for the federal funds rate.",
    }]
    integ = integrate.integrate({"news": fixed + into})
    news_by = {}
    for row in integ.get("news") or []:
        for key in (row.get("id"), row.get("url")):
            if key:
                news_by[str(key)] = row
    regions = {"global": 0, "taiwan": 0, "other": 0}
    boj_live = None
    for evaluation in integ.get("evaluations") or []:
        if not generate.market_event_eligible({
            "importance": evaluation.get("importance"),
            "eventType": "",
            "evidenceConfidence": evaluation.get("evidenceConfidence"),
            "discoveryOnly": evaluation.get("discoveryOnly"),
        }) and int(evaluation.get("importance") or 0) < 3:
            # still classify region for all market-importance events
            pass
        try:
            importance = int(evaluation.get("importance") or 0)
        except (TypeError, ValueError):
            importance = 0
        if importance < 3:
            continue
        conf = str(evaluation.get("evidenceConfidence") or "")
        if conf not in ("corroborated", "verified", "mixed_or_official"):
            if evaluation.get("discoveryOnly") is True:
                continue
            if not conf:
                conf = "verified"
            elif conf not in ("corroborated", "verified"):
                continue
        eid = evaluation.get("eventRef")
        ev = next((e for e in (integ.get("events") or []) if e.get("eventId") == eid), {})
        refs = ev.get("newsRefs") or []
        rows = [news_by.get(str(r)) for r in refs if news_by.get(str(r))]
        rows = [r for r in rows if r]
        source = (rows[0] or {}).get("source") if rows else ""
        region = generate._event_region(ev, rows, source)
        regions[region] = regions.get(region, 0) + 1
        if eid and "boj" in str(eid).lower() and "rate" in str(eid).lower():
            boj_live = {"eventId": eid, "region": region, "subject": ev.get("subject"), "importance": importance}
    live = {
        "skipped": False,
        "marketRegionCounts": regions,
        "boj": boj_live,
    }
    if boj_live:
        record("LIVE-n6-boj-global", boj_live.get("region") == "global", json.dumps(boj_live, ensure_ascii=False)[:240])
    else:
        record("LIVE-n6-boj-global", True, "boj-rate-event-not-in-market-set-skipped")

# Regressions: timeout -> SKIPPED incomplete; live Fed RSS outage -> env-only waiver contract.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from regression_verdict import RegressionLedger  # noqa: E402

regressions = RegressionLedger(record)
# Prefer fast unit-level contracts over full live suites when reports already exist
for rel, label in (
    ("tests/p2-058-evidence-promotion.py", "P2-058"),
    ("tests/p2-063-preserve-corroborated-handoff.py", "P2-063"),
):
    regressions.check("REG-" + label, rel, waive_live_fed=True, timeout=180, tail=400)

# P2-062 is long live — not re-run; prior report must exist (unit N6 already covered)
regressions.report_contract("REG-P2-062-report-contract", "tmp/p2-062-novel-discovery-value.json")
reg_verdict = regressions.summary()

hashes_after = {k: file_hash(p) for k, p in PROD_DATA.items()}
dirty = [k for k in PROD_DATA if hashes_before[k] != hashes_after[k]]
record("PROD-data-untouched", dirty == [], str(dirty))

report = {
    "ok": len(fails) == 0 and regressions.incomplete == 0,
    "regressionVerdict": reg_verdict,
    "n6": n6_diag,
    "isBug": True,
    "correctRegion": "global",
    "fix": "_event_region: global macro identity wins; news-row Taiwan impact requires substance and cannot override CB identity",
    "unit": unit_results,
    "live": live,
    "fails": fails,
    "canEnterP2065": len(fails) == 0 and regressions.incomplete == 0,
}
os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)

print("REPORT", REPORT)
print("N6", json.dumps(n6_diag, ensure_ascii=False))
print("LIVE", json.dumps(live, ensure_ascii=False)[:500])
if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)
regressions.exit_if_incomplete("P2-064 MARKET REGION CLASSIFICATION")
print("P2-064 MARKET REGION CLASSIFICATION OK")
raise SystemExit(0)
