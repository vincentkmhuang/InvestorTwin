# P2-039 Phase 2 — Morning Brief Editorial / Reader Layer (isolated).
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS = os.path.join(ROOT, "scripts")
FIXTURE = os.path.join(ROOT, "tests", "fixtures", "p2-039-editorial-layer.json")
LEAKS = (
    "source=", "changeDoD=", "publishedTime=", "eventId=", "relationship=",
    "investmentRelevance=", "eventType=", "FACT｜", "INFERENCE｜", "UNKNOWN｜",
    "instrument=",
)
UI_ORDER = [
    "briefExecutiveSummary",
    "briefMarketTemperature",
    "briefGlobalMarket",
    "briefTaiwanMarket",
    "briefMacroLens",
    "briefUpcomingEvents",
    "briefThreeThings",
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


def file_hash(path):
    if not os.path.isfile(path):
        return "MISSING"
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def reading_leak(text):
    blob = str(text or "")
    return [token for token in LEAKS if token in blob]


def reading_blob(brief, include_items=True):
    gl = brief.get("globalMarketAndNews") or {}
    tw = brief.get("taiwanMarketAndNews") or {}
    parts = [
        brief.get("executiveSummary") or "",
        gl.get("summary") or "",
        tw.get("summary") or "",
        "\n".join(str(x) for x in (brief.get("macroDecisionLens") or [])),
        "\n".join(str(t.get("title") or "") for t in (brief.get("today3Things") or [])),
        json.dumps(brief.get("marketTemperature") or {}, ensure_ascii=False),
        "\n".join(str(e.get("title") or "") + " " + str(e.get("when") or "") + " " + str(e.get("whyItMatters") or "")
                  for e in (brief.get("upcomingEvents") or [])),
    ]
    if include_items:
        for item in (gl.get("items") or []) + (tw.get("items") or []):
            parts.append(str(item.get("title") or ""))
    return "\n".join(parts)


generate = load_py("gen_p2039p2", "generate-morning-brief.py")
PROD_BRIEF = os.path.join(ROOT, "data", "morning-brief.json")
hash_before = file_hash(PROD_BRIEF)

BASE_EVIDENCE = [
    {"instrument": "SOX", "value": 11824.0, "unit": "index", "asOf": "2026-09-11",
     "asOfKind": "close", "sourceId": "us-index-sox", "status": "stale", "changeDoD": 209.8},
    {"instrument": "Nasdaq", "value": 26333.0, "unit": "index", "asOf": "2026-09-11",
     "asOfKind": "close", "sourceId": "us-index-nasdaq", "status": "stale", "changeDoD": 251.3},
    {"instrument": "SPX", "value": 7656.0, "unit": "index", "asOf": "2026-09-11",
     "asOfKind": "close", "sourceId": "us-index-spx", "status": "stale", "changeDoD": 65.0},
    {"instrument": "DJI", "value": 52573.0, "unit": "index", "asOf": "2026-09-11",
     "asOfKind": "close", "sourceId": "us-index-dji", "status": "stale", "changeDoD": 80.0},
    {"instrument": "US10Y", "value": 4.95, "unit": "percent", "asOf": "2026-09-10",
     "asOfKind": "close", "sourceId": "fred-dgs10", "status": "stale", "changeDoD": 0.12},
    {"instrument": "US30Y", "value": 5.37, "unit": "percent", "asOf": "2026-09-10",
     "asOfKind": "close", "sourceId": "fred-dgs30", "status": "stale", "changeDoD": 0.09},
    {"instrument": "TAIEX", "value": 46184.0, "unit": "index", "asOf": "2026-09-11",
     "asOfKind": "close", "sourceId": "twse-taiex", "status": "stale", "changeDoD": -146.6},
    {"instrument": "TW_FOREIGN_NET", "value": -892.7, "unit": "TWD_hundred_million",
     "asOf": "2026-09-11", "asOfKind": "close", "sourceId": "twse-institutional",
     "status": "stale", "changeDoD": -1310.2},
    {"instrument": "WTI", "value": 97.26, "unit": "usd_per_bbl", "asOf": "2026-09-09",
     "asOfKind": "close", "sourceId": "fred-wti", "status": "stale", "changeDoD": 3.0},
    {"instrument": "Brent", "value": 109.5, "unit": "usd_per_bbl", "asOf": "2026-09-09",
     "asOfKind": "close", "sourceId": "fred-brent", "status": "stale", "changeDoD": 2.5},
    {"instrument": "VIX", "value": 17.8, "unit": "index", "asOf": "2026-09-10",
     "asOfKind": "close", "sourceId": "fred-vix", "status": "stale", "changeDoD": 1.3},
    {"instrument": "Bitcoin", "value": 77270.0, "unit": "USD", "asOf": "2026-09-12",
     "asOfKind": "close", "sourceId": "fred-btc", "status": "stale", "changeDoD": 120.0},
]

SPARSE_EVIDENCE = [
    {"instrument": "Bitcoin", "value": 77270.0, "unit": "USD", "asOf": "2026-09-12",
     "asOfKind": "close", "sourceId": "fred-btc", "status": "stale", "changeDoD": 120.0},
]


def seed_root(root, evidence_rows, handoff_path=None, previous=None):
    run_id = "run-20260913T200000Z"
    run_dir = os.path.join(root, "data", "evidence", "runs", run_id)
    os.makedirs(os.path.join(run_dir, "normalized"), exist_ok=True)
    with open(os.path.join(run_dir, "run.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump({
            "runId": run_id,
            "capturedAt": "2026-09-13T20:00:00Z",
            "expectedAsOf": "2026-09-13",
            "writesBrief": False,
            "statuses": {row["instrument"]: "stale" for row in evidence_rows},
        }, handle)
    for row in evidence_rows:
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
    if handoff_path:
        shutil.copy2(handoff_path, os.path.join(root, "data", "research-candidates-handoff.json"))
    payload = previous or {
        "date": "2026-09-12", "executiveSummary": "seed", "macroDecisionLens": [],
        "marketTemperature": {}, "globalMarketAndNews": {"summary": "", "items": []},
        "taiwanMarketAndNews": {"summary": "", "items": []}, "aiIndustryHighlights": [],
        "upcomingEvents": [
            {"title": "POISON-CARRY-CPI", "when": "2026-09-15", "whyItMatters": "carry-forward"},
        ],
        "today3Things": [], "opportunityRadar": [],
        "opportunityRadarException": False,
    }
    with open(os.path.join(root, "data", "morning-brief.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump(payload, handle)


tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2039P2-")
try:
    with_root = os.path.join(tmp, "with-events")
    seed_root(with_root, BASE_EVIDENCE, FIXTURE)
    with_brief = generate.build_brief(with_root, generate.load_evidence(with_root), {})
    with_brief.pop("_selection", None)
    exec_with = with_brief.get("executiveSummary") or ""
    today_with = with_brief.get("today3Things") or []
    gl_with = with_brief.get("globalMarketAndNews") or {}
    tw_with = with_brief.get("taiwanMarketAndNews") or {}
    gl_events = [i for i in (gl_with.get("items") or []) if i.get("kind") == "event"]
    tw_events = [i for i in (tw_with.get("items") or []) if i.get("kind") == "event"]
    blob_with = json.dumps(with_brief, ensure_ascii=False)

    no_root = os.path.join(tmp, "no-events")
    seed_root(no_root, BASE_EVIDENCE, None)
    no_brief = generate.build_brief(no_root, generate.load_evidence(no_root), json.load(open(
        os.path.join(no_root, "data", "morning-brief.json"), encoding="utf-8"
    )))
    no_brief.pop("_selection", None)
    exec_no = no_brief.get("executiveSummary") or ""
    today_no = no_brief.get("today3Things") or []
    gl_no = no_brief.get("globalMarketAndNews") or {}
    tw_no = no_brief.get("taiwanMarketAndNews") or {}
    lens_no = no_brief.get("macroDecisionLens") or []
    temp = no_brief.get("marketTemperature") or {}
    upcoming_no = no_brief.get("upcomingEvents") or []

    sparse_root = os.path.join(tmp, "sparse")
    seed_root(sparse_root, SPARSE_EVIDENCE, None)
    sparse_brief = generate.build_brief(sparse_root, generate.load_evidence(sparse_root), {})
    sparse_brief.pop("_selection", None)
    exec_sparse = sparse_brief.get("executiveSummary") or ""
    gl_sparse = sparse_brief.get("globalMarketAndNews") or {}
    tw_sparse = sparse_brief.get("taiwanMarketAndNews") or {}

    # T1 Scenario A: event → event card
    record(
        "T1-event-card",
        any(i.get("eventRef") == "evt:macro-rates/p2-039-fomc" for i in gl_events)
        and any("目前資料顯示" in str(i.get("title") or "") or "發生什麼" in str(i.get("title") or "") for i in gl_events)
        and any("值得注意" in str(i.get("title") or "") for i in gl_events)
        and any("目前還無法確認" in str(i.get("title") or "") or "目前未知" in str(i.get("title") or "") for i in gl_events)
        and any(i.get("url") == "https://example.test/p2-039/fed" for i in gl_events)
        and any(i.get("source") for i in gl_events)
        and "FACT｜" not in (gl_with.get("summary") or "")
        and not any("FACT｜" in str(i.get("title") or "") for i in gl_events),
        str(gl_events)[:240],
    )

    # T2 Scenario B: no event + market evidence → market summary
    gl_sum = gl_no.get("summary") or ""
    tw_sum = tw_no.get("summary") or ""
    record(
        "T2-market-summary",
        "今日沒有新的全球重大" not in gl_sum
        and "今日沒有新的台灣重大" not in tw_sum
        and "美股" in gl_sum
        and ("目前還無法確認" in gl_sum or "目前未知" in gl_sum)
        and ("台股" in tw_sum or "TAIEX" in tw_sum)
        and "外資" in tw_sum
        and not (gl_no.get("items") or [])
        and not any(i.get("kind") == "event" for i in (tw_no.get("items") or [])),
        gl_sum[:200] + " | " + tw_sum[:200],
    )

    # T3 Scenario C: no event + insufficient evidence
    record(
        "T3-insufficient",
        "目前沒有足夠的新事件或市場證據" in exec_sparse
        and "目前沒有足夠" in (gl_sparse.get("summary") or "")
        and "目前沒有足夠" in (tw_sparse.get("summary") or "")
        and "今日沒有新的全球重大" not in (gl_sparse.get("summary") or ""),
        exec_sparse[:200],
    )

    # T4 Executive does not copy Global/Taiwan/Macro
    lens_blob = "\n".join(str(x) for x in lens_no)
    record(
        "T4-exec-not-section-copy",
        exec_no != gl_sum
        and exec_no != tw_sum
        and gl_sum not in exec_no
        and tw_sum not in exec_no
        and exec_no not in gl_sum
        and exec_no not in lens_blob
        and "請參閱下方" not in exec_no
        and "主要約束" in exec_no,
        exec_no[:180],
    )

    # T5 Today's 3 is not Executive copy
    record(
        "T5-today-not-exec-copy",
        all("【發生什麼】" not in str(t.get("title") or "") for t in today_with)
        and all(str(t.get("title") or "") != exec_with for t in today_with)
        and all(str(t.get("title") or "") != exec_no for t in today_no)
        and 0 <= len(today_with) <= 3
        and 0 <= len(today_no) <= 3,
        str([t.get("title") for t in today_with])[:200],
    )

    # T6 Global/Taiwan are not Evidence dumps
    dump_ok = (
        "FACT｜" not in gl_sum and "FACT｜" not in tw_sum
        and "市場狀態｜" not in gl_sum and "市場狀態｜" not in tw_sum
        and "TW_FOREIGN_NET" not in tw_sum
        and "台股×SOX" not in tw_sum
        and "changeDoD=" not in gl_sum
        and not any("市場狀態｜" in str(i.get("title") or "") for i in (gl_no.get("items") or []))
    )
    record("T6-no-evidence-dump", dump_ok, gl_sum[:160] + " | " + tw_sum[:160])

    # T7 Macro is not a number dump
    record(
        "T7-macro-no-number-dump",
        "【利率】" in lens_blob
        and "4.95" not in lens_blob
        and "97.26" not in lens_blob
        and "FACT｜" not in lens_blob
        and "US10Y=" not in lens_blob
        and 1 <= len(lens_no) <= 3
        and exec_no not in lens_blob,
        lens_blob[:240],
    )

    # T8 Key Events not carry-forward
    record(
        "T8-calendar-not-carry-forward",
        any("沒有可靠" in str(e.get("title") or "") or "尚未接入可靠的事件日曆" in str(e.get("title") or "") for e in upcoming_no)
        and not any("POISON-CARRY-CPI" in str(e.get("title") or "") for e in upcoming_no)
        and not any(str(e.get("when") or "") == "--" for e in upcoming_no),
        str(upcoming_no)[:240],
    )

    # T9 Market Temperature is market data only
    temp_blob = json.dumps(temp, ensure_ascii=False)
    record(
        "T9-temperature-market-only",
        "source=" not in temp_blob
        and "eventId" not in temp_blob
        and "TAIEX" in temp and "US10Y" in temp and "Dow" in temp
        and "Gold" in temp and "US2Y" in temp
        and "VIX" in temp
        and (temp.get("Gold") or {}).get("changeDoD") == "UNKNOWN"
        and (temp.get("US2Y") or {}).get("changeDoD") == "UNKNOWN",
        temp_blob[:240],
    )

    # T10 FACT/INFERENCE/UNKNOWN stay in supporting layer
    meaning = None
    for item in tw_events + gl_events:
        if isinstance(item.get("eventEvidenceMeaning"), dict):
            meaning = item["eventEvidenceMeaning"]
            break
    record(
        "T10-labels-supporting",
        '"type": "FACT"' in blob_with
        and "FACT｜" not in exec_with
        and "FACT｜" not in reading_blob(with_brief)
        and isinstance(meaning, dict)
        and bool(meaning.get("inference")),
        exec_with[:160],
    )

    # T11 traceable URL
    record(
        "T11-traceable-url",
        "https://example.test/p2-039/cooling" in blob_with
        and "https://example.test/p2-039/fed" in blob_with
        and any(i.get("newsTitle") for i in tw_events + gl_events)
        and any(i.get("source") for i in tw_events + gl_events),
    )

    # T12 Gold / US2Y missing → UNKNOWN, not invented
    gold = temp.get("Gold") or {}
    us2y = temp.get("US2Y") or {}
    record(
        "T12-gold-us2y-unknown",
        gold.get("value") == "UNKNOWN"
        and us2y.get("value") == "UNKNOWN"
        and gold.get("asOf") == "UNKNOWN"
        and us2y.get("asOf") == "UNKNOWN",
        str({"Gold": gold, "US2Y": us2y}),
    )

    html = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    positions = [html.find('id="' + name + '"') for name in UI_ORDER]
    record(
        "T13-ui-order",
        all(p > 0 for p in positions) and positions == sorted(positions)
        and html.find('id="briefThreeThings"') > html.find('id="briefGlobalMarket"')
        and html.find('id="morningRadarSection"') > html.find('id="briefThreeThings"'),
        str(positions),
    )

    record("T-reading-no-impl-leak-A", reading_leak(reading_blob(with_brief)) == [], str(reading_leak(reading_blob(with_brief))))
    record("T-reading-no-impl-leak-B", reading_leak(reading_blob(no_brief)) == [], str(reading_leak(reading_blob(no_brief))))
    record("T-reading-no-impl-leak-C", reading_leak(reading_blob(sparse_brief)) == [], str(reading_leak(reading_blob(sparse_brief))))
    record(
        "T-no-fake-news",
        "FOMC" not in gl_sum and "奇鋐" not in tw_sum,
        gl_sum[:120],
    )

finally:
    shutil.rmtree(tmp, ignore_errors=True)

record("PROD-brief-untouched-during-unit", hash_before == file_hash(PROD_BRIEF))


def run_py(rel, extra_env=None):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    if extra_env:
        env.update(extra_env)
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


# T14 regressions. Nested Fed RSS live tests stay skipped inside p2-037.
code, out = run_py("tests/p2-037-event-conditioned-meaning.py", {"P2_037_SKIP_NESTED_REGRESSION": "1"})
record("T14-p2-037-2-2", code == 0, out)
code, out = run_py("tests/p2-037-scannable-packaging.py", {"P2_037_SKIP_NESTED_REGRESSION": "1"})
record("T14-p2-037", code == 0, out)
code, out = run_py("tests/p2-036-brief-intelligence.py")
record("T14-p2-036", code == 0, out)
for label, rel in (
    ("T14-p2-035", "tests/p2-035-controlled-new-news-e2e.py"),
    ("T14-p2-024", "tests/p2-024-event-understanding.py"),
    ("T14-p2-023", "tests/p2-023-brief-interpretation.py"),
    ("T14-p2-029", "tests/p2-029-bls-collect-foundation.py"),
    ("T14-p2-029B", "tests/p2-029b-bls-rss-bootstrap.py"),
    ("T14-p2-031", "tests/p2-031-eia-collect-foundation.py"),
):
    code, out = run_py(rel)
    record(label, code == 0, out)

p2034 = os.path.join(ROOT, "tests", "p2-034-production-integration-audit.py")
if os.path.isfile(p2034):
    code, out = run_py("tests/p2-034-production-integration-audit.py")
    record("T14-p2-034", code == 0, out)
else:
    print("SKIP T14-p2-034 (no test file in repo)")

if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)
print("P2-039 PHASE2 READER LAYER OK")
raise SystemExit(0)
