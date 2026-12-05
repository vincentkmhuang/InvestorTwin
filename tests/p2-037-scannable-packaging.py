# P2-037 Phase 2-3 — Scannable Morning Brief packaging (isolated).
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
FIXTURE = os.path.join(ROOT, "tests", "fixtures", "p2-037-event-evidence-meaning.json")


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


generate = load_py("gen_p2037_scan", "generate-morning-brief.py")
PROD_BRIEF = os.path.join(ROOT, "data", "morning-brief.json")
hash_before = file_hash(PROD_BRIEF)


def seed_root(root, evidence_rows, handoff_path=None):
    run_id = "run-20260913T190000Z"
    run_dir = os.path.join(root, "data", "evidence", "runs", run_id)
    os.makedirs(os.path.join(run_dir, "normalized"), exist_ok=True)
    with open(os.path.join(run_dir, "run.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump({
            "runId": run_id,
            "capturedAt": "2026-09-13T19:00:00Z",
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


BASE_EVIDENCE = [
    {"instrument": "SOX", "value": 11824.0, "unit": "index", "asOf": "2026-09-11",
     "asOfKind": "close", "sourceId": "us-index-sox", "status": "stale", "changeDoD": 209.8},
    {"instrument": "Nasdaq", "value": 26333.0, "unit": "index", "asOf": "2026-09-11",
     "asOfKind": "close", "sourceId": "us-index-nasdaq", "status": "stale", "changeDoD": 251.3},
    {"instrument": "SPX", "value": 7656.0, "unit": "index", "asOf": "2026-09-11",
     "asOfKind": "close", "sourceId": "us-index-spx", "status": "stale", "changeDoD": 65.0},
    {"instrument": "US10Y", "value": 4.95, "unit": "percent", "asOf": "2026-09-10",
     "asOfKind": "close", "sourceId": "fred-dgs10", "status": "stale", "changeDoD": 0.12},
    {"instrument": "TAIEX", "value": 46184.0, "unit": "index", "asOf": "2026-09-11",
     "asOfKind": "close", "sourceId": "twse-taiex", "status": "stale", "changeDoD": -146.6},
    {"instrument": "WTI", "value": 97.26, "unit": "usd_per_bbl", "asOf": "2026-09-09",
     "asOfKind": "close", "sourceId": "fred-wti", "status": "stale", "changeDoD": 3.0},
    {"instrument": "Brent", "value": 109.5, "unit": "usd_per_bbl", "asOf": "2026-09-09",
     "asOfKind": "close", "sourceId": "fred-brent", "status": "stale", "changeDoD": 2.5},
    {"instrument": "VIX", "value": 17.8, "unit": "index", "asOf": "2026-09-10",
     "asOfKind": "close", "sourceId": "fred-vix", "status": "stale", "changeDoD": 1.3},
    {"instrument": "US30Y", "value": 5.37, "unit": "percent", "asOf": "2026-09-10",
     "asOfKind": "close", "sourceId": "fred-dgs30", "status": "stale", "changeDoD": 0.09},
]

tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2037S-")
try:
    root = os.path.join(tmp, "root")
    seed_root(root, BASE_EVIDENCE, FIXTURE)
    evidence = generate.load_evidence(root)
    brief = generate.build_brief(root, evidence, {})
    brief.pop("_selection", None)
    exec_text = brief.get("executiveSummary") or ""
    today = brief.get("today3Things") or []
    tw_items = (brief.get("taiwanMarketAndNews") or {}).get("items") or []
    gl_items = (brief.get("globalMarketAndNews") or {}).get("items") or []
    event_tw = [i for i in tw_items if i.get("kind") == "event"]
    event_gl = [i for i in gl_items if i.get("kind") == "event"]
    blob = json.dumps(brief, ensure_ascii=False)

    # T1 / T2 Executive compact
    event_line = exec_text.split("\n")[0] if exec_text else ""
    record(
        "T1-exec-compact-structure",
        (
            "【發生什麼】" in exec_text
            or (
                "目前資料顯示" in exec_text
                and "值得注意" in exec_text
                and "目前還無法確認" in exec_text
            )
        )
        and len(exec_text) <= 900,
        str(len(exec_text)),
    )
    record(
        "T2-exec-not-full-intelligence",
        "FACT｜" not in exec_text
        and "publishedTime=" not in exec_text
        and "http" not in exec_text
        and "eventEvidenceMeaning" not in exec_text,
        event_line[:200],
    )

    # T3 / T4 section compact
    gl_compact = all(
        i.get("kind") != "event"
        or (
            ("為什麼值得注意" in str(i.get("title") or "") or "值得注意" in str(i.get("title") or ""))
            and (
                "目前未知" in str(i.get("title") or "")
                or "尚待確認" in str(i.get("title") or "")
                or "目前還無法確認" in str(i.get("title") or "")
            )
            and len(str(i.get("title") or "")) < 700
        )
        for i in gl_items
    )
    record("T3-global-compact", gl_compact, str(event_gl)[:200])
    tw_ok = False
    for item in event_tw:
        title = str(item.get("title") or "")
        tw_ok = (
            item.get("eventRef") == "evt:ai-server/p2-037-cooling"
            and ("為什麼值得注意" in title or "值得注意" in title)
            and ("目前證據" in title or "目前資料顯示" in title)
            and ("目前未知" in title or "尚待確認" in title or "目前還無法確認" in title)
            and len(title) < 700
            and isinstance(item.get("eventEvidenceMeaning"), dict)
        )
        if tw_ok:
            break
    record("T4-taiwan-compact", tw_ok, str(event_tw)[:240])

    # T5 / T6 Today count discipline
    record("T5-today-0-to-3", 0 <= len(today) <= 3, "n=" + str(len(today)))
    empty = generate.build_today_things([], elevate_packets=[], brief_date="2026-09-13", relationships=[])
    # With elevated event fixture brief should not force 3
    record("T6-today-no-force-three", len(today) < 3 and empty == [], "n=" + str(len(today)))

    # T7 / T8 Today fields
    today_ok = False
    today_title = ""
    for th in today:
        today_title = str(th.get("title") or "")
        fields = 0
        title_l = today_title
        if "What happened" in title_l or "發生什麼" in title_l:
            fields += 1
        if "Why it matters" in title_l or "為什麼重要" in title_l or "為什麼值得注意" in title_l:
            fields += 1
        if "Next research implication" in title_l or "接下來" in title_l:
            fields += 1
        structured = bool(
            th.get("whatHappened") and th.get("whyItMatters") and th.get("nextResearchImplication")
        )
        today_ok = (fields == 3 or structured) and len(title_l) < 500 and "【發生什麼】" not in title_l
        if today_ok:
            break
    record("T7-today-three-fields", today_ok, today_title[:200])
    record(
        "T8-today-no-event-dump",
        "http://" not in today_title
        and "https://" not in today_title
        and "publishedTime" not in today_title
        and today_title.count("FACT｜") == 0
        and "eventEvidenceMeaning" not in today_title,
        today_title[:200],
    )

    # T9 evidence discipline on AI today item
    ai_item = today[0] if today else {}
    ev_ids = ai_item.get("evidence") or []
    record(
        "T9-no-irrelevant-evidence",
        "WTI" not in ev_ids and "Brent" not in ev_ids and "VIX" not in ev_ids,
        str(ev_ids),
    )

    # T10 labels preserved in data/presentation
    meaning = None
    for item in event_tw:
        meaning = item.get("eventEvidenceMeaning")
        if meaning:
            break
    record(
        "T10-labels-preserved",
        '"type": "FACT"' in blob and '"inference"' in blob and '"unknown"' in blob
        and isinstance(meaning, dict)
        and bool(meaning.get("inference"))
        and isinstance(meaning.get("unknown"), list)
        and len(meaning.get("unknown") or []) >= 1,
    )

    # T11 nextResearchImplication
    record(
        "T11-next-research",
        bool(ai_item.get("nextResearchImplication"))
        or "Next research implication" in str(ai_item.get("title") or ""),
        str(ai_item.get("nextResearchImplication")),
    )
    record("T12-no-acceptance", "Acceptance Fixture" not in blob)

    print("EXEC1_LEN", len(event_line))
    print("TODAY_N", len(today))
    print("TW_EVENTS", len(event_tw))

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


# Phase 2-2 unit only here; leaf regressions run once below (avoid nested live Fed flakes).
code, out = run_py("tests/p2-037-event-conditioned-meaning.py", {"P2_037_SKIP_NESTED_REGRESSION": "1"})
record("R-p2-037-2-2", code == 0, out)

if os.environ.get("P2_037_SKIP_NESTED_REGRESSION") == "1":
    print("SKIP nested regressions (parent suite owns leaf regressions)")
else:
    for label, rel in (
        ("R-p2-036", "tests/p2-036-brief-intelligence.py"),
        ("R-p2-035", "tests/p2-035-controlled-new-news-e2e.py"),
        ("R-p2-024", "tests/p2-024-event-understanding.py"),
        ("R-p2-023", "tests/p2-023-brief-interpretation.py"),
        ("R-p2-029", "tests/p2-029-bls-collect-foundation.py"),
        ("R-p2-029B", "tests/p2-029b-bls-rss-bootstrap.py"),
        ("R-p2-031", "tests/p2-031-eia-collect-foundation.py"),
    ):
        code, out = run_py(rel)
        record(label, code == 0, out)

if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)
print("P2-037 PHASE2-3 SCANNABLE PACKAGING OK")
raise SystemExit(0)
