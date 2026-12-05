# P2-045A — Market Temperature changeDoD + changeDoDPercent (isolated).
# Does not modify Executive / Global / Taiwan / Macro / Key Events / Today logic.
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS = os.path.join(ROOT, "scripts")
LABELS = [
    "Dow", "S&P 500", "Nasdaq", "SOX", "TAIEX",
    "US2Y", "US10Y", "US30Y", "WTI", "Brent", "Gold", "Bitcoin", "VIX",
]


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


generate = load_py("gen_p2045a", "generate-morning-brief.py")


def write_json(path, payload):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(payload, handle)


def seed_root(root):
    run_id = "run-20260918T000000Z"
    run_dir = os.path.join(root, "data", "evidence", "runs", run_id)
    os.makedirs(os.path.join(run_dir, "normalized"), exist_ok=True)
    write_json(os.path.join(run_dir, "run.json"), {
        "runId": run_id,
        "capturedAt": "2026-09-18T00:00:00Z",
        "expectedAsOf": "2026-09-18",
        "writesBrief": False,
        "statuses": {
            "DJI": "ok", "SPX": "ok", "Nasdaq": "ok", "SOX": "ok", "TAIEX": "ok",
            "US10Y": "ok", "US30Y": "ok", "WTI": "ok", "Brent": "ok",
            "Bitcoin": "ok", "VIX": "ok",
        },
    })

    # DJI: history latest has no changeDoD → must compute vs prior day (+ percent).
    write_json(os.path.join(root, "data", "evidence", "history", "DJI", "2026-09-16.json"), {
        "instrument": "DJI", "value": 51461.90, "unit": "index",
        "asOf": "2026-09-16", "asOfKind": "close", "sourceId": "us-index-dji",
    })
    write_json(os.path.join(root, "data", "evidence", "history", "DJI", "2026-09-17.json"), {
        "instrument": "DJI", "value": 51778.04, "unit": "index",
        "asOf": "2026-09-17", "asOfKind": "close", "sourceId": "us-index-dji",
    })

    # Nasdaq: Evidence already carries changeDoD — must prefer it; percent from prior.
    write_json(os.path.join(root, "data", "evidence", "history", "Nasdaq", "2026-09-15.json"), {
        "instrument": "Nasdaq", "value": 26000.0, "unit": "index",
        "asOf": "2026-09-15", "asOfKind": "close", "sourceId": "us-index-nasdaq",
    })
    write_json(os.path.join(root, "data", "evidence", "history", "Nasdaq", "2026-09-16.json"), {
        "instrument": "Nasdaq", "value": 25978.42, "unit": "index",
        "asOf": "2026-09-16", "asOfKind": "close", "sourceId": "us-index-nasdaq",
        "changeDoD": -21.58, "changeDoDStatus": "ok",
    })

    # SPX: Evidence already carries explicit percent — must prefer it.
    write_json(os.path.join(root, "data", "evidence", "history", "SPX", "2026-09-15.json"), {
        "instrument": "SPX", "value": 7585.73, "unit": "index",
        "asOf": "2026-09-15", "asOfKind": "close", "sourceId": "us-index-spx",
    })
    write_json(os.path.join(root, "data", "evidence", "history", "SPX", "2026-09-16.json"), {
        "instrument": "SPX", "value": 7551.81, "unit": "index",
        "asOf": "2026-09-16", "asOfKind": "close", "sourceId": "us-index-spx",
        "changeDoD": -33.92, "changeDoDPercent": -0.99, "priorValue": 7585.73,
    })

    # Single observation only → change UNKNOWN.
    write_json(os.path.join(root, "data", "evidence", "history", "SOX", "2026-09-16.json"), {
        "instrument": "SOX", "value": 11246.11, "unit": "index",
        "asOf": "2026-09-16", "asOfKind": "close", "sourceId": "us-index-sox",
    })

    rows = [
        {"instrument": "TAIEX", "value": 46288.0, "unit": "index", "asOf": "2026-09-17",
         "asOfKind": "close", "sourceId": "twse-taiex", "changeDoD": 439.1, "priorValue": 45848.9},
        {"instrument": "US10Y", "value": 5.01, "unit": "percent", "asOf": "2026-09-16",
         "asOfKind": "close", "sourceId": "fred-dgs10", "changeDoD": 0.01, "priorValue": 5.0},
        {"instrument": "US30Y", "value": 5.35, "unit": "percent", "asOf": "2026-09-16",
         "asOfKind": "close", "sourceId": "fred-dgs30", "changeDoD": -0.01, "priorValue": 5.36},
        {"instrument": "WTI", "value": 107.02, "unit": "usd_per_bbl", "asOf": "2026-09-15",
         "asOfKind": "close", "sourceId": "fred-wti", "changeDoD": 1.2, "priorValue": 105.82},
        {"instrument": "Brent", "value": 130.80, "unit": "usd_per_bbl", "asOf": "2026-09-15",
         "asOfKind": "close", "sourceId": "fred-brent", "changeDoD": 0.8, "priorValue": 130.0},
        {"instrument": "Bitcoin", "value": 76208.64, "unit": "USD", "asOf": "2026-09-16",
         "asOfKind": "close", "sourceId": "fred-btc", "changeDoD": 552.55, "priorValue": 75656.09},
        {"instrument": "VIX", "value": 17.71, "unit": "index", "asOf": "2026-09-16",
         "asOfKind": "close", "sourceId": "fred-vix", "changeDoD": 0.51, "priorValue": 17.2},
    ]
    for row in rows:
        write_json(
            os.path.join(root, "data", "evidence", "history", row["instrument"], row["asOf"] + ".json"),
            row,
        )
        write_json(os.path.join(run_dir, "normalized", row["instrument"] + ".json"), dict(row, status="ok"))

    write_json(os.path.join(run_dir, "normalized", "DJI.json"), {
        "instrument": "DJI", "value": 51461.90, "unit": "index", "asOf": "2026-09-16",
        "asOfKind": "close", "sourceId": "us-index-dji", "changeDoD": -631.21, "status": "stale",
    })
    write_json(os.path.join(run_dir, "normalized", "Nasdaq.json"), {
        "instrument": "Nasdaq", "value": 25978.42, "unit": "index", "asOf": "2026-09-16",
        "asOfKind": "close", "sourceId": "us-index-nasdaq", "changeDoD": -21.58, "status": "ok",
    })
    write_json(os.path.join(run_dir, "normalized", "SPX.json"), {
        "instrument": "SPX", "value": 7551.81, "unit": "index", "asOf": "2026-09-16",
        "asOfKind": "close", "sourceId": "us-index-spx",
        "changeDoD": -33.92, "changeDoDPercent": -0.99, "priorValue": 7585.73, "status": "ok",
    })
    write_json(os.path.join(run_dir, "normalized", "SOX.json"), {
        "instrument": "SOX", "value": 11246.11, "unit": "index", "asOf": "2026-09-16",
        "asOfKind": "close", "sourceId": "us-index-sox", "status": "ok",
    })

    write_json(os.path.join(root, "data", "morning-brief.json"), {
        "date": "2026-09-17", "executiveSummary": "seed", "macroDecisionLens": [],
        "marketTemperature": {}, "globalMarketAndNews": {"summary": "", "items": []},
        "taiwanMarketAndNews": {"summary": "", "items": []}, "aiIndustryHighlights": [],
        "upcomingEvents": [], "today3Things": [], "opportunityRadar": [],
        "opportunityRadarException": False,
    })


tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2045A-")
try:
    seed_root(tmp)
    evidence = generate.load_evidence(tmp)
    selected, _excluded = generate.select_evidence(tmp, evidence, "2026-09-18")
    by_id = generate.selected_map(selected)
    temp = generate.build_market_temperature(by_id, root=tmp)

    record(
        "T1-all-labels-have-change-fields",
        all(
            label in temp
            and "changeDoD" in temp[label]
            and "changeDoDPercent" in temp[label]
            for label in LABELS
        ),
        str({label: list((temp.get(label) or {}).keys()) for label in LABELS}),
    )

    dow = temp.get("Dow") or {}
    record(
        "T2-compute-from-prior-history",
        dow.get("value") == "51,778.04"
        and dow.get("asOf") == "2026-09-17"
        and dow.get("changeDoD") == "+316.14"
        and dow.get("changeDoDPercent") == "+0.61%",
        str(dow),
    )

    nasdaq = temp.get("Nasdaq") or {}
    record(
        "T3-prefer-existing-changeDoD",
        nasdaq.get("value") == "25,978.42"
        and nasdaq.get("asOf") == "2026-09-16"
        and nasdaq.get("changeDoD") == "-21.58"
        and nasdaq.get("changeDoDPercent") == "-0.08%",
        str(nasdaq),
    )

    sox = temp.get("SOX") or {}
    record(
        "T4-no-prior-is-unknown",
        sox.get("value") == "11,246.11"
        and sox.get("asOf") == "2026-09-16"
        and sox.get("changeDoD") == "UNKNOWN"
        and sox.get("changeDoDPercent") == "UNKNOWN",
        str(sox),
    )

    gold = temp.get("Gold") or {}
    us2y = temp.get("US2Y") or {}
    record(
        "T5-missing-instruments-unknown",
        gold.get("value") == "UNKNOWN"
        and gold.get("changeDoD") == "UNKNOWN"
        and gold.get("changeDoDPercent") == "UNKNOWN"
        and gold.get("asOf") == "UNKNOWN"
        and us2y.get("value") == "UNKNOWN"
        and us2y.get("changeDoD") == "UNKNOWN"
        and us2y.get("changeDoDPercent") == "UNKNOWN"
        and us2y.get("asOf") == "UNKNOWN",
        str({"Gold": gold, "US2Y": us2y}),
    )

    brief = generate.build_brief(tmp, evidence, {})
    brief.pop("_selection", None)
    temp2 = brief.get("marketTemperature") or {}
    record(
        "T6-brief-json-includes-change-fields",
        all(
            "changeDoD" in (temp2.get(label) or {})
            and "changeDoDPercent" in (temp2.get(label) or {})
            for label in LABELS
        )
        and (temp2.get("Dow") or {}).get("changeDoD") == "+316.14"
        and (temp2.get("Dow") or {}).get("changeDoDPercent") == "+0.61%"
        and (temp2.get("US10Y") or {}).get("changeDoD") == "+0.01"
        and (temp2.get("US10Y") or {}).get("changeDoDPercent") == "+0.20%",
        str({
            label: {
                "changeDoD": (temp2.get(label) or {}).get("changeDoD"),
                "changeDoDPercent": (temp2.get(label) or {}).get("changeDoDPercent"),
            }
            for label in LABELS
        }),
    )

    engine_path = os.path.join(ROOT, "js", "data-engine.js")
    engine = open(engine_path, encoding="utf-8").read()
    record(
        "T7-ui-renders-value-change-percent-asof",
        "morning-market-change" in engine
        and "briefChangeDisplay" in engine
        and "row.changeDoD" in engine
        and "row.changeDoDPercent" in engine
        and "morning-market-asof" in engine,
        "data-engine.js missing temperature change+percent render",
    )

    spx = temp.get("S&P 500") or {}
    record(
        "T8-prefer-existing-changeDoDPercent",
        spx.get("value") == "7,551.81"
        and spx.get("asOf") == "2026-09-16"
        and spx.get("changeDoD") == "-33.92"
        and spx.get("changeDoDPercent") == "-0.99%",
        str(spx),
    )

finally:
    shutil.rmtree(tmp, ignore_errors=True)


def run_py(rel):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    proc = subprocess.run(
        [sys.executable, "-X", "utf8", os.path.join(ROOT, rel)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    return proc.returncode, ((proc.stdout or "") + (proc.stderr or ""))[-500:]


if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)

for rel, name in (
    ("tests/p2-040-reader-first.py", "R-p2-040"),
    ("tests/p2-041-executive-selection.py", "R-p2-041"),
    ("tests/p2-043-executive-narrative.py", "R-p2-043"),
    ("tests/p2-044-executive-fact-synthesis.py", "R-p2-044"),
    ("tests/p2-023-brief-interpretation.py", "R-p2-023"),
    ("tests/p2-036-brief-intelligence.py", "R-p2-036"),
):
    code, out = run_py(rel)
    record(name, code == 0, out)

if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)
print("P2-045A MARKET TEMPERATURE CHANGE OK")
raise SystemExit(0)
