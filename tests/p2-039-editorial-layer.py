# P2-039 Phase 1 — Morning Brief Editorial Layer (isolated).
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


def file_hash(path):
    if not os.path.isfile(path):
        return "MISSING"
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def reading_leak(text):
    blob = str(text or "")
    return [token for token in LEAKS if token in blob]


generate = load_py("gen_p2039", "generate-morning-brief.py")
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
    {"instrument": "WTI", "value": 97.26, "unit": "usd_per_bbl", "asOf": "2026-09-09",
     "asOfKind": "close", "sourceId": "fred-wti", "status": "stale", "changeDoD": 3.0},
    {"instrument": "Brent", "value": 109.5, "unit": "usd_per_bbl", "asOf": "2026-09-09",
     "asOfKind": "close", "sourceId": "fred-brent", "status": "stale", "changeDoD": 2.5},
    {"instrument": "VIX", "value": 17.8, "unit": "index", "asOf": "2026-09-10",
     "asOfKind": "close", "sourceId": "fred-vix", "status": "stale", "changeDoD": 1.3},
    {"instrument": "Bitcoin", "value": 77270.0, "unit": "USD", "asOf": "2026-09-12",
     "asOfKind": "close", "sourceId": "fred-btc", "status": "stale", "changeDoD": 120.0},
]


def seed_root(root, evidence_rows, handoff_path=None):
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
    with open(os.path.join(root, "data", "morning-brief.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump({
            "date": "2026-09-12", "executiveSummary": "seed", "macroDecisionLens": [],
            "marketTemperature": {}, "globalMarketAndNews": {"summary": "", "items": []},
            "taiwanMarketAndNews": {"summary": "", "items": []}, "aiIndustryHighlights": [],
            "upcomingEvents": [], "today3Things": [], "opportunityRadar": [],
            "opportunityRadarException": False,
        }, handle)


tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2039-")
try:
    with_root = os.path.join(tmp, "with-events")
    seed_root(with_root, BASE_EVIDENCE, FIXTURE)
    with_brief = generate.build_brief(with_root, generate.load_evidence(with_root), {})
    with_brief.pop("_selection", None)
    exec_with = with_brief.get("executiveSummary") or ""
    today_with = with_brief.get("today3Things") or []
    gl_with = (with_brief.get("globalMarketAndNews") or {})
    tw_with = (with_brief.get("taiwanMarketAndNews") or {})
    gl_events = [i for i in (gl_with.get("items") or []) if i.get("kind") == "event"]
    tw_events = [i for i in (tw_with.get("items") or []) if i.get("kind") == "event"]
    blob_with = json.dumps(with_brief, ensure_ascii=False)
    reading_with = "\n".join([
        exec_with,
        gl_with.get("summary") or "",
        "\n".join(str(i.get("title") or "") for i in gl_events),
        tw_with.get("summary") or "",
        "\n".join(str(i.get("title") or "") for i in tw_events),
        "\n".join(str(x) for x in (with_brief.get("macroDecisionLens") or [])),
        "\n".join(str(t.get("title") or "") for t in today_with),
        json.dumps(with_brief.get("marketTemperature") or {}, ensure_ascii=False),
        "\n".join(str(e.get("title") or "") for e in (with_brief.get("upcomingEvents") or [])),
    ])

    record(
        "T1-exec-with-event",
        ("目前資料顯示" in exec_with or "【發生什麼】" in exec_with)
        and ("值得注意" in exec_with or "【為什麼重要】" in exec_with)
        and ("目前還無法確認" in exec_with or "【目前仍不知道什麼】" in exec_with)
        and "SOX×" not in exec_with
        and "台股×SOX" not in exec_with
        and "請參閱下方" not in exec_with,
        exec_with[:240],
    )

    no_root = os.path.join(tmp, "no-events")
    seed_root(no_root, BASE_EVIDENCE, None)
    no_brief = generate.build_brief(no_root, generate.load_evidence(no_root), {})
    no_brief.pop("_selection", None)
    exec_no = no_brief.get("executiveSummary") or ""
    today_no = no_brief.get("today3Things") or []
    gl_no = no_brief.get("globalMarketAndNews") or {}
    tw_no = no_brief.get("taiwanMarketAndNews") or {}
    lens_no = no_brief.get("macroDecisionLens") or []
    temp = no_brief.get("marketTemperature") or {}
    reading_no = "\n".join([
        exec_no,
        gl_no.get("summary") or "",
        "\n".join(str(i.get("title") or "") for i in (gl_no.get("items") or [])),
        tw_no.get("summary") or "",
        "\n".join(str(i.get("title") or "") for i in (tw_no.get("items") or []) if i.get("kind") == "event"),
        "\n".join(str(x) for x in lens_no),
        "\n".join(str(t.get("title") or "") for t in today_no),
    ])

    record(
        "T2-exec-no-relationship-fill",
        "台股×SOX" not in exec_no
        and "半導體／Nasdaq" not in exec_no
        and "FACT｜" not in exec_no
        and ("主要約束" in exec_no or "目前沒有足夠" in exec_no or "目前資料顯示" in exec_no)
        and "請參閱下方" not in exec_no
        and "今天沒有足夠的新投資相關新聞事件" not in exec_no,
        exec_no[:240],
    )
    record(
        "T3-global-event-card",
        any(i.get("eventRef") == "evt:macro-rates/p2-039-fomc" for i in gl_events)
        and any("目前資料顯示" in str(i.get("title") or "") or "發生什麼" in str(i.get("title") or "") for i in gl_events)
        and any(i.get("url") == "https://example.test/p2-039/fed" for i in gl_events),
        str(gl_events)[:240],
    )
    record(
        "T4-global-no-market-dump",
        "今日沒有新的全球重大" not in (gl_no.get("summary") or "")
        and "FACT｜" not in (gl_no.get("summary") or "")
        and not any("市場狀態｜" in str(i.get("title") or "") for i in (gl_no.get("items") or []))
        and (
            "美股" in (gl_no.get("summary") or "")
            or "Nasdaq" in (gl_no.get("summary") or "")
            or "目前沒有足夠" in (gl_no.get("summary") or "")
        ),
        str(gl_no)[:240],
    )
    record(
        "T5-taiwan-event-card",
        any(i.get("eventRef") == "evt:ai-server/p2-039-cooling" for i in tw_events)
        and any("值得注意" in str(i.get("title") or "") for i in tw_events),
        str(tw_events)[:240],
    )
    record(
        "T6-taiwan-no-event-dump",
        "今日沒有新的台灣重大" not in (tw_no.get("summary") or "")
        and not any(i.get("kind") == "event" for i in (tw_no.get("items") or []))
        and "FACT｜" not in (tw_no.get("summary") or "")
        and "台股×SOX" not in (tw_no.get("summary") or "")
        and "TW_FOREIGN_NET" not in (tw_no.get("summary") or "")
        and (
            "台股" in (tw_no.get("summary") or "")
            or "TAIEX" in (tw_no.get("summary") or "")
            or "目前沒有足夠" in (tw_no.get("summary") or "")
        ),
        str(tw_no)[:240],
    )
    record(
        "T7-macro-not-exec-copy",
        "【利率】" in "\n".join(str(x) for x in lens_no)
        and exec_no not in "\n".join(str(x) for x in lens_no)
        and "FACT｜" not in "\n".join(str(x) for x in lens_no)
        and "4.95" not in "\n".join(str(x) for x in lens_no),
        str(lens_no)[:240],
    )
    record(
        "T8-today-not-exec-copy",
        all("【發生什麼】" not in str(t.get("title") or "") for t in today_with)
        and all((t.get("title") or "") != exec_with for t in today_with)
        and all((t.get("title") or "") != exec_no for t in today_no)
        and 0 <= len(today_no) <= 3,
        str(today_with)[:200],
    )
    record("T9-today-0-to-3", 0 <= len(today_with) <= 3 and 0 <= len(today_no) <= 3, "n=" + str(len(today_with)))
    temp_blob = json.dumps(temp, ensure_ascii=False)
    record(
        "T10-temperature-no-debug",
        "source=" not in temp_blob
        and "TAIEX" in temp and "US10Y" in temp
        and "Dow" in temp
        and "changeDoD" in (temp.get("Dow") or {}),
        temp_blob[:240],
    )
    meaning = None
    for item in tw_events + gl_events:
        if isinstance(item.get("eventEvidenceMeaning"), dict):
            meaning = item["eventEvidenceMeaning"]
            break
    record(
        "T11-labels-in-support-layer",
        isinstance(meaning, dict)
        and bool(meaning.get("inference"))
        and isinstance(meaning.get("unknown"), list)
        and '"type": "FACT"' in blob_with
        and "FACT｜" not in exec_with,
    )
    record(
        "T12-traceable-url",
        "https://example.test/p2-039/cooling" in blob_with
        and "publishedTime" in blob_with
        and "輝達與ASIC雙引擎推動" in blob_with,
    )
    gold = temp.get("Gold") or {}
    us2y = temp.get("US2Y") or {}
    record(
        "T13-no-invented-gold-us2y",
        gold.get("value") in ("unavailable", "UNKNOWN")
        and us2y.get("value") in ("unavailable", "UNKNOWN")
        and gold.get("asOf") == "UNKNOWN"
        and us2y.get("asOf") == "UNKNOWN",
        str({"Gold": gold, "US2Y": us2y}),
    )
    record("T-reading-no-impl-leak-with-event", reading_leak(reading_with) == [], str(reading_leak(reading_with)))
    record("T-reading-no-impl-leak-no-event", reading_leak(reading_no) == [], str(reading_leak(reading_no)))
    record(
        "T-calendar-unknown",
        any(
            "沒有可靠" in str(e.get("title") or "")
            or "尚未接入可靠的事件日曆" in str(e.get("title") or "")
            or "尚未接入可靠 calendar" in str(e.get("title") or "")
            for e in (no_brief.get("upcomingEvents") or [])
        ),
        str(no_brief.get("upcomingEvents")),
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
    return proc.returncode, ((proc.stdout or "") + (proc.stderr or ""))[-400:]


code, out = run_py("tests/p2-037-event-conditioned-meaning.py", {"P2_037_SKIP_NESTED_REGRESSION": "1"})
record("R-p2-037-2-2", code == 0, out)
code, out = run_py("tests/p2-037-scannable-packaging.py", {"P2_037_SKIP_NESTED_REGRESSION": "1"})
record("R-p2-037", code == 0, out)
code, out = run_py("tests/p2-036-brief-intelligence.py")
record("R-p2-036", code == 0, out)
for label, rel in (
    ("R-p2-035", "tests/p2-035-controlled-new-news-e2e.py"),
    ("R-p2-024", "tests/p2-024-event-understanding.py"),
    ("R-p2-023", "tests/p2-023-brief-interpretation.py"),
    ("R-p2-029", "tests/p2-029-bls-collect-foundation.py"),
    ("R-p2-029B", "tests/p2-029b-bls-rss-bootstrap.py"),
    ("R-p2-031", "tests/p2-031-eia-collect-foundation.py"),
):
    code, out = run_py(rel)
    record(label, code == 0, out)

p2034 = os.path.join(ROOT, "tests", "p2-034-production-integration-audit.py")
if os.path.isfile(p2034):
    code, out = run_py("tests/p2-034-production-integration-audit.py")
    record("R-p2-034", code == 0, out)
else:
    print("SKIP R-p2-034 (no test file in repo)")

if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)
print("P2-039 PHASE1 EDITORIAL LAYER OK")
raise SystemExit(0)
