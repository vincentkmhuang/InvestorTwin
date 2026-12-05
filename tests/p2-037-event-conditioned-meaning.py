# P2-037 Phase 2-2 — Event-conditioned Evidence investment meaning (isolated).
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


generate = load_py("gen_p2037", "generate-morning-brief.py")
PROD_BRIEF = os.path.join(ROOT, "data", "morning-brief.json")
hash_before = file_hash(PROD_BRIEF)


def seed_root(root, evidence_rows, handoff_path=None):
    run_id = "run-20260913T180000Z"
    run_dir = os.path.join(root, "data", "evidence", "runs", run_id)
    os.makedirs(os.path.join(run_dir, "normalized"), exist_ok=True)
    with open(os.path.join(run_dir, "run.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump({
            "runId": run_id,
            "capturedAt": "2026-09-13T18:00:00Z",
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

tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2037-")
try:
    # --- Unit: relationship modes via build_event_evidence_meaning ---
    packet_ai = {
        "eventId": "evt:ai-server/p2-037-test",
        "subject": "NVIDIA / ASIC / AI Server / Taiwan Cooling",
        "eventType": "AI / Server",
        "newsTitle": "輝達與ASIC雙引擎推動 奇鋐雙鴻年底再拉新成長曲線",
        "factTitle": "NVIDIA｜AI / Server｜reportage",
        "why": "與 AI infrastructure 相關",
        "whatChanged": {"summary": "報導提及 AI server / 散熱供應鏈", "UNKNOWN": [{"claim": "未確認訂單"}]},
        "source": "CNA Finance RSS",
        "url": "https://example.test/p2-037/ai",
        "publishedTime": "2026-09-12T00:30:01Z",
        "importance": 4,
        "relevance": "High",
        "ageDays": 1,
    }

    # Build selected-map style by_id from BASE_EVIDENCE
    def by_id_from(rows):
        out = {}
        for row in rows:
            out[row["instrument"]] = {
                "instrument": row["instrument"],
                "row": row,
                "selected": True,
                "latest": False,
                "theme": "market",
            }
        return out

    meaning_div = generate.build_event_evidence_meaning(packet_ai, by_id_from(BASE_EVIDENCE))
    record("T5-divergence", meaning_div.get("relationship") == "divergence", str(meaning_div))

    support_rows = [dict(r) for r in BASE_EVIDENCE]
    for r in support_rows:
        if r["instrument"] == "TAIEX":
            r["changeDoD"] = 120.0
    meaning_sup = generate.build_event_evidence_meaning(packet_ai, by_id_from(support_rows))
    record("T3-support", meaning_sup.get("relationship") == "support", str(meaning_sup))

    # Constraint: equity up, no taiex down (remove taiex or flat), rates up
    constraint_rows = [dict(r) for r in BASE_EVIDENCE if r["instrument"] != "TAIEX"]
    meaning_con = generate.build_event_evidence_meaning(packet_ai, by_id_from(constraint_rows))
    record("T4-constraint", meaning_con.get("relationship") == "constraint", str(meaning_con))

    record(
        "T2-relevant-evidence",
        any(r.get("instrument") == "SOX" for r in meaning_div.get("relevantEvidence") or [])
        and any(r.get("instrument") == "TAIEX" for r in meaning_div.get("relevantEvidence") or [])
        and not any(r.get("instrument") == "WTI" for r in meaning_div.get("relevantEvidence") or []),
        str(meaning_div.get("relevantEvidence")),
    )
    record("T6-inference-labeled", bool(meaning_div.get("inference")), meaning_div.get("inference"))
    record("T7-unknown-kept", isinstance(meaning_div.get("unknown"), list) and len(meaning_div.get("unknown") or []) >= 1)
    blob_m = json.dumps(meaning_div, ensure_ascii=False).lower()
    record("T8-no-buysell", "buy" not in blob_m and "sell" not in blob_m and "買進" not in blob_m and "賣出" not in blob_m)

    # --- Full brief isolation ---
    root = os.path.join(tmp, "root")
    seed_root(root, BASE_EVIDENCE, FIXTURE)
    evidence = generate.load_evidence(root)
    brief = generate.build_brief(root, evidence, {})
    brief.pop("_selection", None)
    exec_text = brief.get("executiveSummary") or ""
    today = brief.get("today3Things") or []
    tw_items = (brief.get("taiwanMarketAndNews") or {}).get("items") or []
    event_items = [i for i in tw_items if i.get("kind") == "event"]
    blob = json.dumps(brief, ensure_ascii=False)

    record(
        "T1-event-traceable",
        "https://example.test/p2-037/cooling" in blob
        and "evt:ai-server/p2-037-cooling" in blob
        and ("publishedTime" in blob or "2026-09-12" in blob),
        exec_text[:240],
    )
    record(
        "T9-exec-not-full-dump",
        (
            ("【發生什麼】" in exec_text and "【為什麼重要】" in exec_text)
            or ("目前資料顯示" in exec_text and "值得注意" in exec_text and "目前還無法確認" in exec_text)
        )
        and "FACT｜" not in exec_text,
        str(len(exec_text)),
    )
    compact_ok = False
    for item in event_items:
        title = str(item.get("title") or "")
        compact_ok = (
            item.get("eventRef") == "evt:ai-server/p2-037-cooling"
            and ("為什麼值得注意" in title or "值得注意" in title)
            and ("尚待確認" in title or "目前未知" in title or "目前還無法確認" in title)
            and len(title) < 800
            and isinstance(item.get("eventEvidenceMeaning"), dict)
        )
        if compact_ok:
            break
    record("T10-section-compact", compact_ok, str(event_items)[:300])

    today_ok = False
    for th in today:
        title = str(th.get("title") or "")
        today_ok = (
            (
                ("What happened" in title and "Why it matters" in title and "Next research implication" in title)
                or (
                    bool(th.get("whatHappened"))
                    and bool(th.get("whyItMatters"))
                    and bool(th.get("nextResearchImplication"))
                )
            )
            and len(title) < 1200
            and "【發生什麼】" not in title
        )
        if today_ok:
            break
    record("T11-today-not-exec-copy", today_ok and 0 < len(today) <= 3, str(today)[:300])
    record("T12-no-acceptance", "Acceptance Fixture" not in blob)

    print("MEANING_REL", meaning_div.get("relationship"))
    print("EXEC_LEN", len(exec_text))
    print("TODAY_N", len(today))
    print("EVENT_ITEMS", len(event_items))

finally:
    shutil.rmtree(tmp, ignore_errors=True)

record("PROD-brief-untouched-during-unit", hash_before == file_hash(PROD_BRIEF))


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
    return proc.returncode, ((proc.stdout or "") + (proc.stderr or ""))[-300:]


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
print("P2-037 PHASE2-2 EVENT EVIDENCE MEANING OK")
raise SystemExit(0)
