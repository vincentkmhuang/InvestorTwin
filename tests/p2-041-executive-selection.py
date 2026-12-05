# P2-041 — Morning Brief Executive selection (isolated).
# Does not modify News Collect, NI relevance, Meaning Gate, or Today logic.
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS = os.path.join(ROOT, "scripts")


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


generate = load_py("gen_p2041", "generate-morning-brief.py")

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


def fomc_news(**overrides):
    row = {
        "id": "https://www.federalreserve.gov/newsevents/pressreleases/monetary20260916a.htm",
        "source": "Federal Reserve Press RSS",
        "title": "Federal Reserve issues FOMC statement",
        "publishedTime": "2026-09-16T18:00:00Z",
        "url": "https://www.federalreserve.gov/newsevents/pressreleases/monetary20260916a.htm",
        "summary": "Federal Reserve issues FOMC statement",
        "subject": "Federal Reserve / FOMC / U.S. monetary policy",
        "eventRef": "evt:macro-rates/federal-reserve/other",
    }
    row.update(overrides)
    return row


def fomc_event(**overrides):
    row = {
        "eventId": "evt:macro-rates/federal-reserve/other",
        "what": "FOMC issued a policy statement",
        "when": "2026-09-16",
        "subject": "Federal Reserve",
        "eventType": "Macro / Rates",
        "newsRefs": [
            "https://www.federalreserve.gov/newsevents/pressreleases/monetary20260916a.htm"
        ],
        "whatChanged": {
            "summary": "FOMC issued a policy statement",
            "FACT": [{"claim": "新聞提及：FOMC statement"}],
            "UNKNOWN": [{"claim": "政策路徑是否改變目前 UNKNOWN"}],
        },
    }
    row.update(overrides)
    return row


def fomc_eval(importance=4, relevance="Low / Medium-Low", **overrides):
    row = {
        "eventRef": "evt:macro-rates/federal-reserve/other",
        "importance": importance,
        "relevance": relevance,
        "relevanceBasis": "與全球利率及風險資產有宏觀關聯，但目前沒有直接對應使用者既有 Research Card。",
        "whatChanged": {
            "summary": "FOMC issued a policy statement",
            "FACT": [{"claim": "新聞提及：FOMC statement"}],
            "UNKNOWN": [{"claim": "政策路徑是否改變目前 UNKNOWN"}],
        },
        "impact": {
            "target": "Federal Reserve",
            "direction": "Unclear",
            "strength": "Medium",
        },
    }
    row.update(overrides)
    return row


def nvidia_bundle():
    news = {
        "id": "https://blogs.nvidia.com/blog/p2-041-ai/",
        "source": "NVIDIA Newsroom RSS",
        "title": "NVIDIA Vera Rubin platform update",
        "publishedTime": "2026-09-15T16:55:40Z",
        "url": "https://blogs.nvidia.com/blog/p2-041-ai/",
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
        "whatChanged": {
            "summary": "報導新增主體／主題提及（NVIDIA）",
            "FACT": [{"claim": "新聞提及：NVIDIA"}],
            "UNKNOWN": [{"claim": "訂單尚未確認"}],
        },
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


def inflation_bundle():
    news = {
        "id": "https://www.cna.com.tw/news/aopl/p2-041-cpi.aspx",
        "source": "CNA Finance RSS",
        "title": "美國通膨仍高",
        "publishedTime": "2026-09-16T12:00:00Z",
        "url": "https://www.cna.com.tw/news/aopl/p2-041-cpi.aspx",
        "summary": "CPI 年增仍高",
        "subject": None,
        "eventRef": "evt:macro-inflation/unknown/other",
    }
    event = {
        "eventId": "evt:macro-inflation/unknown/other",
        "what": "通膨報導",
        "when": "2026-09-16",
        "subject": "UNKNOWN",
        "eventType": "Macro / Inflation",
        "newsRefs": [news["id"]],
        "whatChanged": {"summary": "通膨報導", "UNKNOWN": [{"claim": "傳導 UNKNOWN"}]},
    }
    evaluation = {
        "eventRef": event["eventId"],
        "importance": 4,
        "relevance": "Low / Medium-Low",
        "relevanceBasis": "與全球利率及風險資產有宏觀關聯，但沒有對應 Research Card。",
        "whatChanged": event["whatChanged"],
        "impact": {"target": "UNKNOWN", "direction": "Unclear", "strength": "Medium"},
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


def seed_root(root, payload, expected_as_of="2026-09-17"):
    run_id = "run-20260917T000000Z"
    run_dir = os.path.join(root, "data", "evidence", "runs", run_id)
    os.makedirs(os.path.join(run_dir, "normalized"), exist_ok=True)
    with open(os.path.join(run_dir, "run.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump({
            "runId": run_id,
            "capturedAt": "2026-09-17T00:00:00Z",
            "expectedAsOf": expected_as_of,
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


def first_exec_line(text):
    lines = [line.strip() for line in str(text or "").splitlines() if line.strip()]
    return lines[0] if lines else ""


tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2041-")
try:
    nv_news, nv_event, nv_eval = nvidia_bundle()
    inf_news, inf_event, inf_eval = inflation_bundle()

    pos_root = os.path.join(tmp, "pos")
    seed_root(pos_root, handoff(
        [fomc_news(), nv_news],
        [fomc_event(), nv_event],
        [fomc_eval(), nv_eval],
    ))
    section = generate.collect_evaluated_events(pos_root, "2026-09-17")
    executive = generate.collect_executive_events(pos_root, "2026-09-17")
    section_ids = [row.get("eventId") for row in section]
    exec_ids = [row.get("eventId") for row in executive]
    record(
        "T1-fomc-low-relevance-enters-executive",
        "evt:macro-rates/federal-reserve/other" in exec_ids
        and exec_ids[0] == "evt:macro-rates/federal-reserve/other",
        str(exec_ids),
    )
    record(
        "T1b-fomc-low-relevance-still-out-of-today-section",
        "evt:macro-rates/federal-reserve/other" not in section_ids,
        str(section_ids),
    )

    pos_brief = generate.build_brief(pos_root, generate.load_evidence(pos_root), {})
    pos_brief.pop("_selection", None)
    exec_text = pos_brief.get("executiveSummary") or ""
    first = first_exec_line(exec_text)
    today = pos_brief.get("today3Things") or []
    today_blob = json.dumps(today, ensure_ascii=False)
    record(
        "T2-production-shape-exec-first-is-fed",
        first.startswith("1.")
        and ("Fed" in first or "FOMC" in first or "Federal Reserve" in first or "聯準會" in first),
        first[:280],
    )
    record(
        "T2b-today-unchanged-no-low-fomc",
        "federal-reserve" not in today_blob
        and "FOMC" not in today_blob
        and "Federal Reserve issues FOMC" not in today_blob,
        today_blob[:280],
    )

    neg_root = os.path.join(tmp, "neg")
    seed_root(neg_root, handoff(
        [fomc_news(id="https://www.federalreserve.gov/low.htm", url="https://www.federalreserve.gov/low.htm")],
        [fomc_event(
            eventId="evt:macro-rates/federal-reserve/low",
            newsRefs=["https://www.federalreserve.gov/low.htm"],
        )],
        [fomc_eval(
            importance=2,
            relevance="Low",
            eventRef="evt:macro-rates/federal-reserve/low",
        )],
    ))
    # Keep eventId in event object matching evaluation.
    low_handoff = json.load(open(
        os.path.join(neg_root, "data", "research-candidates-handoff.json"), encoding="utf-8"
    ))
    low_handoff["events"][0]["eventId"] = "evt:macro-rates/federal-reserve/low"
    with open(
        os.path.join(neg_root, "data", "research-candidates-handoff.json"),
        "w", encoding="utf-8", newline="\n",
    ) as handle:
        json.dump(low_handoff, handle)
    neg_exec = generate.collect_executive_events(neg_root, "2026-09-17")
    neg_section = generate.collect_evaluated_events(neg_root, "2026-09-17")
    record(
        "T3-low-importance-low-relevance-excluded",
        neg_exec == [] and neg_section == [],
        str({"exec": [r.get("eventId") for r in neg_exec], "section": [r.get("eventId") for r in neg_section]}),
    )

    inf_root = os.path.join(tmp, "inflation")
    seed_root(inf_root, handoff([inf_news], [inf_event], [inf_eval]))
    inf_exec = generate.collect_executive_events(inf_root, "2026-09-17")
    record(
        "T4-macro-inflation-traceable-via-global-final",
        any(r.get("eventId") == "evt:macro-inflation/unknown/other" for r in inf_exec)
        and all(
            r.get("eventId") in {
                x.get("eventId")
                for x in generate.collect_market_section_events(inf_root, "2026-09-17", region="global")
            }
            for r in inf_exec
        ),
        str([r.get("eventId") for r in inf_exec]),
    )

    sep_news = fomc_news(
        id="https://www.federalreserve.gov/newsevents/pressreleases/monetary20260916b.htm",
        url="https://www.federalreserve.gov/newsevents/pressreleases/monetary20260916b.htm",
        title="Federal Reserve Board and Federal Open Market Committee release economic projections from the September 15-16 FOMC meeting",
        summary="economic projections",
        eventRef="evt:macro-rates/federal-reserve,fomc/other",
    )
    sep_event = fomc_event(
        eventId="evt:macro-rates/federal-reserve,fomc/other",
        subject="FOMC / Federal Reserve",
        newsRefs=[sep_news["id"]],
        what="SEP released",
        whatChanged={"summary": "FOMC released economic projections"},
    )
    sep_eval = fomc_eval(
        eventRef="evt:macro-rates/federal-reserve,fomc/other",
        whatChanged={"summary": "FOMC released economic projections"},
    )
    dup_root = os.path.join(tmp, "dedup")
    seed_root(dup_root, handoff(
        [fomc_news(), sep_news],
        [fomc_event(), sep_event],
        [fomc_eval(), sep_eval],
    ))
    dup_exec = generate.collect_executive_events(dup_root, "2026-09-17")
    record(
        "T5-fomc-cluster-dedup-one-slot",
        len(dup_exec) == 1 and dup_exec[0].get("eventId") == "evt:macro-rates/federal-reserve/other",
        str([r.get("eventId") for r in dup_exec]),
    )

finally:
    shutil.rmtree(tmp, ignore_errors=True)

if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)
print("P2-041 EXECUTIVE SELECTION OK")
raise SystemExit(0)
