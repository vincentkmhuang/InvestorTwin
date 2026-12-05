# P2-044 — Executive same-event FACT synthesis (isolated).
# Does not modify News Collect, NI relevance, Meaning Gate, or Today logic.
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
GENERIC = (
    "報導提出新的事件敘事",
    "報導提出新的事件故事",
    "利率環境會變",
    "細節仍待 Evidence 確認",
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


generate = load_py("gen_p2044", "generate-morning-brief.py")

EVIDENCE = [
    {"instrument": "SOX", "value": 11175.55, "unit": "index", "asOf": "2026-09-15",
     "asOfKind": "close", "sourceId": "us-index-sox", "status": "ok", "changeDoD": 44.27},
    {"instrument": "Nasdaq", "value": 25981.57, "unit": "index", "asOf": "2026-09-15",
     "asOfKind": "close", "sourceId": "us-index-nasdaq", "status": "ok", "changeDoD": -204.84},
    {"instrument": "SPX", "value": 7585.73, "unit": "index", "asOf": "2026-09-15",
     "asOfKind": "close", "sourceId": "us-index-spx", "status": "ok", "changeDoD": -34.25},
    {"instrument": "DJI", "value": 51461.90, "unit": "index", "asOf": "2026-09-16",
     "asOfKind": "close", "sourceId": "us-index-dji", "status": "ok", "changeDoD": -80.0},
    {"instrument": "US10Y", "value": 5.00, "unit": "percent", "asOf": "2026-09-15",
     "asOfKind": "close", "sourceId": "fred-dgs10", "status": "ok", "changeDoD": 0.03},
    {"instrument": "US30Y", "value": 5.36, "unit": "percent", "asOf": "2026-09-15",
     "asOfKind": "close", "sourceId": "fred-dgs30", "status": "ok", "changeDoD": 0.02},
    {"instrument": "TAIEX", "value": 45848.90, "unit": "index", "asOf": "2026-09-16",
     "asOfKind": "close", "sourceId": "twse-taiex", "status": "ok", "changeDoD": -335.95},
    {"instrument": "VIX", "value": 17.20, "unit": "index", "asOf": "2026-09-15",
     "asOfKind": "close", "sourceId": "fred-vix", "status": "ok", "changeDoD": 0.4},
]


def fomc_news():
    return {
        "id": "https://www.federalreserve.gov/newsevents/pressreleases/monetary20260916a.htm",
        "source": "Federal Reserve Press RSS",
        "title": "Federal Reserve issues FOMC statement",
        "publishedTime": "2026-09-16T18:00:00Z",
        "url": "https://www.federalreserve.gov/newsevents/pressreleases/monetary20260916a.htm",
        "summary": "Federal Reserve issues FOMC statement",
        "subject": "Federal Reserve / FOMC / U.S. monetary policy",
        "eventRef": "evt:macro-rates/federal-reserve/other",
    }


def cna_hike_news():
    return {
        "id": "https://www.cna.com.tw/news/aopl/202609170006.aspx",
        "source": "CNA Finance RSS",
        "title": "聯準會升息1碼 2023年以來首度調升利率",
        "publishedTime": "2026-09-16T18:07:52Z",
        "url": "https://www.cna.com.tw/news/aopl/202609170006.aspx",
        "summary": (
            "宣布升息1碼（0.25個百分點），為2023年以來首度調升利率。"
            "聯邦基金利率目標區間升至3.75%～4.00%。"
        ),
        "subject": None,
        "eventRef": "evt:macro-inflation/unknown/other",
    }


def fomc_event():
    return {
        "eventId": "evt:macro-rates/federal-reserve/other",
        "what": "報導提出新的事件敘事，細節仍待 Evidence 確認",
        "when": "2026-09-16",
        "subject": "Federal Reserve",
        "eventType": "Macro / Rates",
        "newsRefs": [fomc_news()["id"]],
        "whatChanged": {"summary": "報導提出新的事件敘事，細節仍待 Evidence 確認"},
    }


def cna_event():
    return {
        "eventId": "evt:macro-inflation/unknown/other",
        "what": "報導提出新的事件敘事，細節仍待 Evidence 確認",
        "when": "2026-09-16",
        "subject": "UNKNOWN",
        "eventType": "Macro / Inflation",
        "newsRefs": [cna_hike_news()["id"]],
        "whatChanged": {"summary": "報導提出新的事件敘事，細節仍待 Evidence 確認"},
    }


def fomc_eval():
    return {
        "eventRef": "evt:macro-rates/federal-reserve/other",
        "importance": 4,
        "relevance": "Low / Medium-Low",
        "relevanceBasis": "與全球利率及風險資產有宏觀關聯，但目前沒有直接對應 Research Card。",
        "whatChanged": {"summary": "報導提出新的事件敘事，細節仍待 Evidence 確認"},
        "impact": {"target": "Federal Reserve", "direction": "Unclear", "strength": "Medium"},
    }


def cna_eval():
    return {
        "eventRef": "evt:macro-inflation/unknown/other",
        "importance": 4,
        "relevance": "Low / Medium-Low",
        "relevanceBasis": "與全球利率及風險資產有宏觀關聯，但目前沒有直接對應 Research Card。",
        "whatChanged": {"summary": "報導提出新的事件敘事，細節仍待 Evidence 確認"},
        "impact": {"target": "UNKNOWN", "direction": "Unclear", "strength": "Medium"},
    }


def handoff(news, events, evaluations):
    return {
        "news": news,
        "events": events,
        "links": [],
        "evaluations": evaluations,
        "researchCandidates": [],
    }


def seed_root(root, payload):
    run_id = "run-20260917T000000Z"
    run_dir = os.path.join(root, "data", "evidence", "runs", run_id)
    os.makedirs(os.path.join(run_dir, "normalized"), exist_ok=True)
    with open(os.path.join(run_dir, "run.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump({
            "runId": run_id,
            "capturedAt": "2026-09-17T00:00:00Z",
            "expectedAsOf": "2026-09-17",
            "writesBrief": False,
            "statuses": {row["instrument"]: "ok" for row in EVIDENCE},
        }, handle)
    for row in EVIDENCE:
        with open(
            os.path.join(run_dir, "normalized", row["instrument"] + ".json"),
            "w", encoding="utf-8", newline="\n",
        ) as handle:
            json.dump(row, handle)
        hist = os.path.join(root, "data", "evidence", "history", row["instrument"])
        os.makedirs(hist, exist_ok=True)
        with open(os.path.join(hist, row["asOf"] + ".json"), "w", encoding="utf-8", newline="\n") as handle:
            json.dump(row, handle)
    os.makedirs(os.path.join(root, "data"), exist_ok=True)
    with open(
        os.path.join(root, "data", "research-candidates-handoff.json"),
        "w", encoding="utf-8", newline="\n",
    ) as handle:
        json.dump(payload, handle)
    with open(os.path.join(root, "data", "morning-brief.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump({
            "date": "2026-09-16", "executiveSummary": "seed", "macroDecisionLens": [],
            "marketTemperature": {}, "globalMarketAndNews": {"summary": "", "items": []},
            "taiwanMarketAndNews": {"summary": "", "items": []}, "aiIndustryHighlights": [],
            "upcomingEvents": [], "today3Things": [], "opportunityRadar": [],
            "opportunityRadarException": False,
        }, handle)


def numbered_lines(text):
    return [
        line.strip()
        for line in str(text or "").splitlines()
        if line.strip() and line.strip()[0].isdigit()
    ]


tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2044-")
try:
    root = os.path.join(tmp, "synth")
    seed_root(root, handoff(
        [fomc_news(), cna_hike_news()],
        [fomc_event(), cna_event()],
        [fomc_eval(), cna_eval()],
    ))
    packets = generate.collect_executive_events(root, "2026-09-17")
    brief = generate.build_brief(root, generate.load_evidence(root), {})
    brief.pop("_selection", None)
    exec_text = brief.get("executiveSummary") or ""
    lines = numbered_lines(exec_text)
    first = lines[0] if lines else exec_text
    fed_ids = [
        row.get("eventId") for row in packets
        if generate._is_fed_hike_family(row) or "federal-reserve" in str(row.get("eventId") or "")
    ]
    record(
        "T1-same-event-merged-once",
        len(lines) == 1 and len(fed_ids) == 1,
        str({"lines": len(lines), "fed_ids": fed_ids, "exec": first[:220]}),
    )
    record(
        "T2-what-has-25bp-and-target-range",
        "25bp" in exec_text
        and "3.75" in exec_text
        and "4.00" in exec_text
        and "目標區間" in exec_text
        and all(token not in exec_text for token in GENERIC),
        first[:280],
    )
    record(
        "T3-why-uses-market-evidence",
        "US10Y" in exec_text
        and "5.00%" in exec_text
        and "SOX" in exec_text
        and ("道瓊" in exec_text or "Nasdaq" in exec_text)
        and "利率環境會變" not in exec_text,
        first[:320],
    )
    record(
        "T4-unknown-is-future-path-only",
        ("後續利率路徑" in exec_text or "是否再升息" in exec_text)
        and "目標區間未出現" not in exec_text
        and "3.75" in first.split("目前還無法確認")[0],
        exec_text[:360],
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
    return proc.returncode, ((proc.stdout or "") + (proc.stderr or ""))[-400:]


if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)

code, out = run_py("tests/p2-043-executive-narrative.py")
record("R-p2-043", code == 0, out)
code, out = run_py("tests/p2-041-executive-selection.py")
record("R-p2-041", code == 0, out)

if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)
print("P2-044 EXECUTIVE FACT SYNTHESIS OK")
raise SystemExit(0)
