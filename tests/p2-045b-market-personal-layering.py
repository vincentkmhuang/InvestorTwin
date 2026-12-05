# P2-045B — Executive / Global / Taiwan (market) vs Today (personal) layering.
# Does not modify Collect, NI relevance definition, Meaning Gate, Temperature, Macro, Key Events.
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


generate = load_py("gen_p2045b", "generate-morning-brief.py")


def write_json(path, payload):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(payload, handle)


def seed_root(root, payload, expected_as_of="2026-09-17"):
    run_id = "run-20260917T000000Z"
    run_dir = os.path.join(root, "data", "evidence", "runs", run_id)
    os.makedirs(os.path.join(run_dir, "normalized"), exist_ok=True)
    write_json(os.path.join(run_dir, "run.json"), {
        "runId": run_id,
        "capturedAt": "2026-09-17T00:00:00Z",
        "expectedAsOf": expected_as_of,
        "writesBrief": False,
        "statuses": {row["instrument"]: "ok" for row in EVIDENCE},
    })
    for row in EVIDENCE:
        write_json(os.path.join(run_dir, "normalized", row["instrument"] + ".json"), row)
        write_json(
            os.path.join(root, "data", "evidence", "history", row["instrument"], row["asOf"] + ".json"),
            row,
        )
    write_json(os.path.join(root, "data", "research-candidates-handoff.json"), payload)
    write_json(os.path.join(root, "data", "morning-brief.json"), {
        "date": "2026-09-16", "executiveSummary": "seed", "macroDecisionLens": [],
        "marketTemperature": {}, "globalMarketAndNews": {"summary": "", "items": []},
        "taiwanMarketAndNews": {"summary": "", "items": []}, "aiIndustryHighlights": [],
        "upcomingEvents": [], "today3Things": [], "opportunityRadar": [],
        "opportunityRadarException": False,
    })


def packet_bundle(event_id, *, region, importance, relevance, title, subject, event_type, when="2026-09-16"):
    is_tw = region == "taiwan"
    url = f"https://example.com/{'tw' if is_tw else 'gl'}/{event_id.split('/')[-1]}"
    source = "CNA Taiwan RSS" if is_tw else "Reuters Business RSS"
    news = {
        "id": url,
        "source": source,
        "title": title,
        "publishedTime": when + "T12:00:00Z",
        "url": url,
        "summary": title,
        "subject": subject,
        "eventRef": event_id,
    }
    event = {
        "eventId": event_id,
        "what": title,
        "when": when,
        "subject": subject,
        "eventType": event_type,
        "newsRefs": [url],
        "whatChanged": {
            "summary": title,
            "FACT": [{"claim": "新聞提及：" + title}],
            "UNKNOWN": [{"claim": "後續影響 UNKNOWN"}],
        },
    }
    evaluation = {
        "eventRef": event_id,
        "importance": importance,
        "relevance": relevance,
        "relevanceBasis": (
            "與既有 Research Card / 持倉高度相關。"
            if "high" in str(relevance).lower()
            else "市場重要，但目前沒有直接對應使用者既有 Research Card。"
        ),
        "whatChanged": event["whatChanged"],
        "impact": {
            "target": subject,
            "direction": "Unclear",
            "strength": "Medium" if importance >= 3 else "Low",
        },
    }
    return news, event, evaluation


def handoff_from_bundles(bundles):
    news, events, evaluations = [], [], []
    for row in bundles:
        n, e, v = row
        news.append(n)
        events.append(e)
        evaluations.append(v)
    return {
        "news": news,
        "events": events,
        "links": [],
        "evaluations": evaluations,
        "researchCandidates": [],
    }


tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2045B-")
try:
    # --- A: high importance + Low relevance → market yes, Today no ---
    fomc = packet_bundle(
        "evt:macro-rates/federal-reserve/other",
        region="global",
        importance=4,
        relevance="Low / Medium-Low",
        title="Federal Reserve issues FOMC statement",
        subject="Federal Reserve / FOMC / U.S. monetary policy",
        event_type="Macro / Rates",
    )
    # Force Fed identity markers for P2-041 significant-macro path.
    fomc[0]["source"] = "Federal Reserve Press RSS"
    fomc[0]["url"] = "https://www.federalreserve.gov/newsevents/pressreleases/monetary20260916a.htm"
    fomc[0]["id"] = fomc[0]["url"]
    fomc[1]["newsRefs"] = [fomc[0]["id"]]

    a_root = os.path.join(tmp, "A")
    seed_root(a_root, handoff_from_bundles([fomc]))
    a_exec = generate.collect_executive_events(a_root, "2026-09-17")
    a_global = generate.collect_market_section_events(a_root, "2026-09-17", region="global")
    a_today = generate.collect_today_candidate_events(a_root, "2026-09-17")
    a_personal = generate.collect_evaluated_events(a_root, "2026-09-17")
    a_exec_ids = [row.get("eventId") for row in a_exec]
    a_global_ids = [row.get("eventId") for row in a_global]
    a_today_ids = [row.get("eventId") for row in a_today]
    record(
        "A-high-importance-low-relevance-enters-executive",
        "evt:macro-rates/federal-reserve/other" in a_exec_ids,
        str(a_exec_ids),
    )
    record(
        "A-high-importance-low-relevance-enters-global",
        "evt:macro-rates/federal-reserve/other" in a_global_ids,
        str(a_global_ids),
    )
    record(
        "A-high-importance-low-relevance-not-today",
        "evt:macro-rates/federal-reserve/other" not in a_today_ids
        and "evt:macro-rates/federal-reserve/other" not in [r.get("eventId") for r in a_personal],
        str({"today": a_today_ids, "personal": [r.get("eventId") for r in a_personal]}),
    )
    a_brief = generate.build_brief(a_root, generate.load_evidence(a_root), {})
    a_brief.pop("_selection", None)
    a_today_blob = json.dumps(a_brief.get("today3Things") or [], ensure_ascii=False)
    record(
        "A-brief-today-not-fed-news-dump",
        "Federal Reserve issues FOMC" not in a_today_blob
        and "federal-reserve" not in a_today_blob,
        a_today_blob[:280],
    )

    # --- B: low importance + High relevance → not auto market ---
    nv = packet_bundle(
        "evt:ai-server/nvidia/platform",
        region="global",
        importance=2,
        relevance="High",
        title="NVIDIA Vera Rubin platform update",
        subject="NVIDIA / AI Server",
        event_type="AI / Server",
    )
    b_root = os.path.join(tmp, "B")
    seed_root(b_root, handoff_from_bundles([nv]))
    b_exec = generate.collect_executive_events(b_root, "2026-09-17")
    b_global = generate.collect_market_section_events(b_root, "2026-09-17", region="global")
    b_today = generate.collect_today_candidate_events(b_root, "2026-09-17")
    record(
        "B-low-importance-high-relevance-not-executive",
        "evt:ai-server/nvidia/platform" not in [r.get("eventId") for r in b_exec],
        str([r.get("eventId") for r in b_exec]),
    )
    record(
        "B-low-importance-high-relevance-not-global",
        "evt:ai-server/nvidia/platform" not in [r.get("eventId") for r in b_global],
        str([r.get("eventId") for r in b_global]),
    )
    record(
        "B-low-importance-high-relevance-can-enter-today",
        "evt:ai-server/nvidia/platform" in [r.get("eventId") for r in b_today],
        str([r.get("eventId") for r in b_today]),
    )

    # --- C: Global / Taiwan max 5, no pad-to-3 ---
    global_bundles = [
        packet_bundle(
            f"evt:macro-rates/global-{idx}/other",
            region="global",
            importance=5 - (idx % 3),
            relevance="Low",
            title=f"Global market event {idx}",
            subject=f"Global Subject {idx}",
            event_type="Macro / Rates" if idx == 0 else "Other",
            when="2026-09-16",
        )
        for idx in range(1, 8)
    ]
    # First one needs Fed markers only if Macro/Rates significance required — importance already >= 3.
    taiwan_bundles = [
        packet_bundle(
            f"evt:taiwan-market/tw-{idx}/other",
            region="taiwan",
            importance=4,
            relevance="Low",
            title=f"台股事件 {idx}",
            subject=f"台股 / TAIEX {idx}",
            event_type="Taiwan / Market",
            when="2026-09-16",
        )
        for idx in range(1, 7)
    ]
    c_root = os.path.join(tmp, "C")
    seed_root(c_root, handoff_from_bundles(global_bundles + taiwan_bundles))
    c_global = generate.collect_market_section_events(c_root, "2026-09-17", region="global")
    c_taiwan = generate.collect_market_section_events(c_root, "2026-09-17", region="taiwan")
    record(
        "C-global-max-5",
        1 <= len(c_global) <= 5 and len(c_global) == 5,
        str(len(c_global)),
    )
    record(
        "C-taiwan-max-5",
        1 <= len(c_taiwan) <= 5 and len(c_taiwan) == 5,
        str(len(c_taiwan)),
    )
    # Single market event: do not pad to 3.
    one_root = os.path.join(tmp, "C-one")
    seed_root(one_root, handoff_from_bundles([global_bundles[0]]))
    one_brief = generate.build_brief(one_root, generate.load_evidence(one_root), {})
    one_brief.pop("_selection", None)
    one_items = (one_brief.get("globalMarketAndNews") or {}).get("items") or []
    record(
        "C-no-pad-to-three",
        len(one_items) == 1,
        str(len(one_items)),
    )
    record(
        "C-constants-market-cap-5",
        getattr(generate, "MAX_MARKET_SECTION_EVENTS", None) == 5
        and getattr(generate, "MAX_BRIEF_EVENTS", None) == 3,
        str({
            "MAX_MARKET_SECTION_EVENTS": getattr(generate, "MAX_MARKET_SECTION_EVENTS", None),
            "MAX_BRIEF_EVENTS": getattr(generate, "MAX_BRIEF_EVENTS", None),
        }),
    )

    # --- D: Today stays 0–3 personal ---
    d_bundles = [
        packet_bundle(
            f"evt:ai-server/personal-{idx}/other",
            region="global",
            importance=3,
            relevance="High",
            title=f"Personal AI event {idx}",
            subject=f"NVIDIA / Research {idx}",
            event_type="AI / Server",
        )
        for idx in range(1, 6)
    ]
    d_root = os.path.join(tmp, "D")
    seed_root(d_root, handoff_from_bundles(d_bundles))
    d_today = generate.collect_today_candidate_events(d_root, "2026-09-17")
    d_brief = generate.build_brief(d_root, generate.load_evidence(d_root), {})
    d_brief.pop("_selection", None)
    d_things = d_brief.get("today3Things") or []
    d_blob = json.dumps(d_things, ensure_ascii=False)
    record(
        "D-today-max-3",
        0 <= len(d_today) <= 3 and len(d_today) == 3 and 0 <= len(d_things) <= 3,
        str({"candidates": len(d_today), "things": len(d_things)}),
    )
    record(
        "D-today-investment-framing",
        ("對我的投資" in d_blob or "既有研究" in d_blob or "持倉" in d_blob or "研究假設" in d_blob)
        and not all(
            (item.get("presentation_text") or item.get("title") or "") == (item.get("whatHappened") or "")
            for item in d_things
        ),
        d_blob[:320],
    )

    # Same event may appear in Executive and Global; not duplicated inside one section.
    overlap_root = os.path.join(tmp, "overlap")
    seed_root(overlap_root, handoff_from_bundles([fomc]))
    o_brief = generate.build_brief(overlap_root, generate.load_evidence(overlap_root), {})
    o_brief.pop("_selection", None)
    o_exec = o_brief.get("executiveSummary") or ""
    o_gl = (o_brief.get("globalMarketAndNews") or {}).get("items") or []
    o_refs = [i.get("eventRef") for i in o_gl]
    record(
        "overlap-exec-and-global-allowed",
        ("Fed" in o_exec or "FOMC" in o_exec or "聯準會" in o_exec)
        and "evt:macro-rates/federal-reserve/other" in o_refs
        and len(o_refs) == len(set(o_refs)),
        str({"exec": o_exec[:160], "refs": o_refs}),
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
    ("tests/p2-041-executive-selection.py", "R-p2-041"),
    ("tests/p2-044-executive-fact-synthesis.py", "R-p2-044"),
    ("tests/p2-040-reader-first.py", "R-p2-040"),
    ("tests/p2-023-brief-interpretation.py", "R-p2-023"),
    ("tests/p2-043-executive-narrative.py", "R-p2-043"),
):
    code, out = run_py(rel)
    if code != 0 and "press_all.xml" in out and "404" in out:
        # Live Fed RSS flake — one retry before failing the suite.
        code, out = run_py(rel)
    record(name, code == 0, out)

if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)
print("P2-045B MARKET VS PERSONAL LAYERING OK")
raise SystemExit(0)
