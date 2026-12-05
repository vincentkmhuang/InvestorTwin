# P2-040 — Morning Brief Reader-first Editorial Layer (isolated).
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
NO_NEWS = (
    "今天沒有足夠的新投資相關新聞事件",
    "請參閱下方",
    "今天沒有新聞",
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
    return [token for token in LEAKS if token in str(text or "")]


generate = load_py("gen_p2040", "generate-morning-brief.py")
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
            "upcomingEvents": [{"title": "POISON-CARRY-CPI", "when": "2026-09-15"}],
            "today3Things": [], "opportunityRadar": [],
            "opportunityRadarException": False,
        }, handle)


def reader_layer(brief):
    gl = brief.get("globalMarketAndNews") or {}
    tw = brief.get("taiwanMarketAndNews") or {}
    today = brief.get("today3Things") or []
    return "\n".join([
        brief.get("executiveSummary") or "",
        brief.get("marketTemperatureNote") or "",
        gl.get("summary") or "",
        tw.get("summary") or "",
        "\n".join(str(x) for x in (brief.get("macroDecisionLens") or [])),
        "\n".join(str(t.get("title") or t.get("readerProse") or "") for t in today),
        "\n".join(str(e.get("title") or "") for e in (brief.get("upcomingEvents") or [])),
        "\n".join(str(i.get("title") or "") for i in (gl.get("items") or []) + (tw.get("items") or [])),
    ])


tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2040-")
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
    note = no_brief.get("marketTemperatureNote") or ""
    upcoming_no = no_brief.get("upcomingEvents") or []
    gl_sum = gl_no.get("summary") or ""
    tw_sum = tw_no.get("summary") or ""
    lens_blob = "\n".join(str(x) for x in lens_no)
    reading_no = reader_layer(no_brief)
    reading_with = reader_layer(with_brief)

    record(
        "T1-exec-with-event-what-why-unknown",
        ("目前資料顯示" in exec_with or "發生" in exec_with)
        and "值得注意" in exec_with
        and "目前還無法確認" in exec_with
        and all(token not in exec_with for token in NO_NEWS)
        and "FACT｜" not in exec_with,
        exec_with[:240],
    )
    record(
        "T2-exec-no-event-market-interpretation",
        "主要約束" in exec_no
        and all(token not in exec_no for token in NO_NEWS)
        and "FACT｜" not in exec_no
        and "台股×SOX" not in exec_no,
        exec_no[:240],
    )
    record(
        "T3-global-event-card",
        any(i.get("eventRef") == "evt:macro-rates/p2-039-fomc" for i in gl_events)
        and any(i.get("url") == "https://example.test/p2-039/fed" for i in gl_events)
        and any("目前資料顯示" in str(i.get("title") or "") for i in gl_events),
        str(gl_events)[:240],
    )
    record(
        "T4-global-no-event-market-summary",
        "今日沒有新的全球重大" not in gl_sum
        and "目前資料顯示" in gl_sum
        and "FACT｜" not in gl_sum
        and not (gl_no.get("items") or [])
        and "主要約束" not in gl_sum,
        gl_sum[:240],
    )
    record(
        "T5-taiwan-event-card",
        any(i.get("eventRef") == "evt:ai-server/p2-039-cooling" for i in tw_events)
        and any(i.get("url") == "https://example.test/p2-039/cooling" for i in tw_events),
        str(tw_events)[:240],
    )
    record(
        "T6-taiwan-no-event-market-summary",
        "今日沒有新的台灣重大" not in tw_sum
        and "台股" in tw_sum
        and "外資" in tw_sum
        and "TW_FOREIGN_NET" not in tw_sum
        and "FACT｜" not in tw_sum
        and not any(i.get("kind") == "event" for i in (tw_no.get("items") or [])),
        tw_sum[:240],
    )
    today_titles = [str(t.get("title") or t.get("readerProse") or "") for t in today_no]
    record(
        "T7-today-not-copy-exec",
        all(title != exec_no and exec_no not in title for title in today_titles)
        and all("發生什麼：" not in title and "What happened" not in title for title in today_titles)
        and all(title != exec_with for t, title in ((None, str(x.get("title") or "")) for x in today_with)),
        str(today_titles)[:240],
    )
    record("T8-today-0-to-3", 0 <= len(today_no) <= 3 and 0 <= len(today_with) <= 3, "n=" + str(len(today_no)))
    record(
        "T9-macro-no-raw-dump",
        "【利率】" in lens_blob
        and ("限制" in lens_blob or "支持" in lens_blob or "中性" in lens_blob)
        and "4.95" not in lens_blob
        and "FACT｜" not in lens_blob
        and exec_no not in lens_blob
        and 1 <= len(lens_no) <= 3,
        lens_blob[:240],
    )
    record(
        "T10-reading-no-label-dump",
        reading_leak(reading_no) == []
        and reading_leak(reading_with) == []
        and all(token not in reading_no for token in NO_NEWS),
        str(reading_leak(reading_no) + reading_leak(reading_with)),
    )
    record(
        "T11-unknown-kept-no-invent",
        "目前還無法確認" in exec_no
        and "目前還無法確認" in tw_sum
        and "regime" in exec_no.lower(),
        exec_no[:160],
    )
    record(
        "T12-url-traceable",
        "https://example.test/p2-039/cooling" in blob_with
        and "https://example.test/p2-039/fed" in blob_with
        and any(i.get("source") for i in gl_events + tw_events)
        and '"type": "FACT"' in blob_with,
    )
    record(
        "T13-no-full-repeat",
        exec_no not in gl_sum
        and exec_no not in tw_sum
        and exec_no not in lens_blob
        and all(exec_no not in title for title in today_titles)
        and gl_sum not in exec_no
        and tw_sum not in exec_no,
        exec_no[:120],
    )
    gold = temp.get("Gold") or {}
    us2y = temp.get("US2Y") or {}
    record(
        "T14-gold-us2y-unknown",
        gold.get("value") == "UNKNOWN"
        and us2y.get("value") == "UNKNOWN"
        and gold.get("asOf") == "UNKNOWN"
        and us2y.get("asOf") == "UNKNOWN"
        and gold.get("changeDoD") == "UNKNOWN"
        and us2y.get("changeDoD") == "UNKNOWN"
        and gold.get("changeDoDPercent") == "UNKNOWN"
        and us2y.get("changeDoDPercent") == "UNKNOWN"
        and "source=" not in json.dumps(temp),
        str({"Gold": gold, "US2Y": us2y, "note": note}),
    )
    scan = "\n".join([exec_no, note, "\n".join(today_titles)])
    record(
        "T15-thirty-second-scan",
        bool(note)
        and ("科技股" in scan or "半導體" in scan)
        and ("利率" in scan or "約束" in scan)
        and 1 <= len(today_no) <= 3
        and all(token not in scan for token in NO_NEWS)
        and "FACT｜" not in scan,
        scan[:280],
    )
    record(
        "T-temperature-note",
        "風險偏好" in note or "約束" in note,
        note,
    )
    record(
        "T-watchlist-no-fake-date",
        any("沒有可靠" in str(e.get("title") or "") for e in upcoming_no)
        and not any("POISON-CARRY-CPI" in str(e.get("title") or "") for e in upcoming_no)
        and any(e.get("kind") == "watch" for e in upcoming_no)
        and all(str(e.get("when") or "") != "--" for e in upcoming_no),
        str(upcoming_no)[:240],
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
code, out = run_py("tests/p2-023-brief-interpretation.py")
record("R-p2-023", code == 0, out)
code, out = run_py("tests/p2-023-phase2-cross-evidence.py")
record("R-p2-023-phase2", code == 0, out)
code, out = run_py("tests/p2-036-brief-intelligence.py")
record("R-p2-036", code == 0, out)

if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)
print("P2-040 READER-FIRST EDITORIAL LAYER OK")
raise SystemExit(0)
