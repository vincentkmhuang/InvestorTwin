# P2-043 — Morning Brief Executive narrative (isolated).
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


generate = load_py("gen_p2043", "generate-morning-brief.py")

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
        "summary": "宣布升息1碼（0.25個百分點），為2023年以來首度調升利率。",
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


def fomc_eval():
    return {
        "eventRef": "evt:macro-rates/federal-reserve/other",
        "importance": 4,
        "relevance": "Low / Medium-Low",
        "relevanceBasis": "與全球利率及風險資產有宏觀關聯，但目前沒有直接對應 Research Card。",
        "whatChanged": {"summary": "報導提出新的事件敘事，細節仍待 Evidence 確認"},
        "impact": {"target": "Federal Reserve", "direction": "Unclear", "strength": "Medium"},
    }


def nvidia_bundle():
    news = {
        "id": "https://blogs.nvidia.com/blog/p2-043-ai/",
        "source": "NVIDIA Newsroom RSS",
        "title": "AI Infra Summit: NVIDIA Vera Rubin and DSX Platform Advancements",
        "publishedTime": "2026-09-15T16:55:40Z",
        "url": "https://blogs.nvidia.com/blog/p2-043-ai/",
        "summary": "NVIDIA AI factory platform",
        "subject": "NVIDIA / AI Server",
        "eventRef": "evt:ai-server/ai-server,nvidia/other",
    }
    event = {
        "eventId": "evt:ai-server/ai-server,nvidia/other",
        "what": "報導新增主體／主題提及（NVIDIA）",
        "when": "2026-09-15",
        "subject": "NVIDIA / AI Server",
        "eventType": "AI / Server",
        "newsRefs": [news["id"]],
        "whatChanged": {"summary": "報導新增主體／主題提及（NVIDIA）"},
    }
    evaluation = {
        "eventRef": event["eventId"],
        "importance": 3,
        "relevance": "High",
        "relevanceBasis": "與 NVIDIA 及既有 AI 研究方向高度相關。",
        "whatChanged": event["whatChanged"],
        "impact": {"target": "NVIDIA / AI Server", "direction": "Unclear", "strength": "Medium"},
    }
    return news, event, evaluation


def vaccine_bundle():
    news = {
        "id": "https://www.cna.com.tw/news/afe/202609160338.aspx",
        "source": "CNA Finance RSS",
        "title": "吳誠文：科技預算支持台灣自主研發疫苗 強化國家韌性",
        "publishedTime": "2026-09-16T12:22:54Z",
        "url": "https://www.cna.com.tw/news/afe/202609160338.aspx",
        "summary": "國科會將透過科技預算支持自主疫苗研發計畫。",
        "subject": None,
        "eventRef": "evt:other/unknown/other",
    }
    event = {
        "eventId": "evt:other/unknown/other",
        "what": "報導提出新的事件敘事，細節仍待 Evidence 確認",
        "when": "2026-09-16",
        "subject": "UNKNOWN",
        "eventType": "Other",
        "newsRefs": [news["id"]],
        "whatChanged": {"summary": "報導提出新的事件敘事，細節仍待 Evidence 確認"},
    }
    evaluation = {
        "eventRef": event["eventId"],
        "importance": 3,
        "relevance": "Medium",
        "relevanceBasis": "與投資人觀察的市場溫度／風險偏好有關。",
        "whatChanged": event["whatChanged"],
        "impact": {"target": "UNKNOWN", "direction": "Unclear", "strength": "Low"},
    }
    return news, event, evaluation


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


tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2043-")
try:
    nv_news, nv_event, nv_eval = nvidia_bundle()
    vac_news, vac_event, vac_eval = vaccine_bundle()

    a_root = os.path.join(tmp, "a")
    seed_root(a_root, handoff(
        [fomc_news(), cna_hike_news()],
        [fomc_event()],
        [fomc_eval()],
    ))
    exec_packets = generate.collect_executive_events(a_root, "2026-09-17")
    a_brief = generate.build_brief(a_root, generate.load_evidence(a_root), {})
    a_brief.pop("_selection", None)
    exec_a = a_brief.get("executiveSummary") or ""
    first = numbered_lines(exec_a)[0] if numbered_lines(exec_a) else exec_a
    record(
        "A-fomc-low-relevance-enters-executive",
        any(row.get("eventId") == "evt:macro-rates/federal-reserve/other" for row in exec_packets),
        str([row.get("eventId") for row in exec_packets]),
    )
    record(
        "A-what-not-generic-template",
        all(token not in exec_a for token in GENERIC),
        exec_a[:280],
    )
    record(
        "A-what-uses-title-or-fact",
        ("FOMC" in exec_a or "升息" in exec_a or "25bp" in exec_a)
        and "Federal Reserve issues FOMC statement" in json.dumps(exec_packets, ensure_ascii=False),
        first[:280],
    )
    record(
        "A-no-invented-target-range",
        "3.75" not in exec_a and "4.00" not in exec_a and "4.00%" not in exec_a,
        exec_a[:280],
    )

    b_root = os.path.join(tmp, "b")
    seed_root(b_root, handoff(
        [fomc_news(), cna_hike_news(), nv_news],
        [fomc_event(), nv_event],
        [fomc_eval(), nv_eval],
    ))
    b_brief = generate.build_brief(b_root, generate.load_evidence(b_root), {})
    b_brief.pop("_selection", None)
    exec_b = b_brief.get("executiveSummary") or ""
    lines_b = numbered_lines(exec_b)
    record(
        "B-distinct-what-why",
        len(lines_b) >= 2
        and lines_b[0] != lines_b[1]
        and not (
            "SOX" in lines_b[0] and "台股" in lines_b[0]
            and "SOX" in lines_b[1] and "台股" in lines_b[1]
        ),
        exec_b[:400],
    )

    c_root = os.path.join(tmp, "c")
    seed_root(c_root, handoff(
        [fomc_news(), cna_hike_news(), vac_news],
        [fomc_event(), vac_event],
        [fomc_eval(), vac_eval],
    ))
    c_brief = generate.build_brief(c_root, generate.load_evidence(c_root), {})
    c_brief.pop("_selection", None)
    exec_c = c_brief.get("executiveSummary") or ""
    lines_c = numbered_lines(exec_c)
    record(
        "C-no-pad-generic-unknown",
        len(lines_c) == 1
        and "【UNKNOWN】" not in exec_c
        and "疫苗" not in exec_c
        and all(token not in exec_c for token in GENERIC),
        exec_c[:280],
    )

finally:
    shutil.rmtree(tmp, ignore_errors=True)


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


if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)

code, out = run_py("tests/p2-041-executive-selection.py")
record("D-p2-041", code == 0, out)
code, out = run_py("tests/p2-040-reader-first.py")
record("D-p2-040", code == 0, out)
code, out = run_py("tests/p2-023-brief-interpretation.py")
record("D-p2-023", code == 0, out)
code, out = run_py("tests/p2-036-brief-intelligence.py")
record("D-p2-036", code == 0, out)

if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)
print("P2-043 EXECUTIVE NARRATIVE OK")
raise SystemExit(0)
