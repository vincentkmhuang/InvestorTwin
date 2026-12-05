# -*- coding: utf-8 -*-
"""P2-105: Executive derives from Global∪Taiwan finals; no separate handoff pool."""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = str(Path(__file__).resolve().parents[1])
sys.path.insert(0, os.path.join(ROOT, "scripts"))
spec = importlib.util.spec_from_file_location(
    "generate", os.path.join(ROOT, "scripts", "generate-morning-brief.py")
)
generate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generate)

fails = []


def record(name, ok, detail=""):
    if ok:
        print("PASS", name)
    else:
        print("FAIL", name, detail)
        fails.append(name)


def seed(root, news, events, evaluations, as_of="2026-09-24"):
    run_id = "run-20260924T000000Z"
    run_dir = os.path.join(root, "data", "evidence", "runs", run_id)
    os.makedirs(os.path.join(run_dir, "normalized"), exist_ok=True)
    evidence = [
        {
            "instrument": "US10Y",
            "asOf": "2026-09-23",
            "value": 4.2,
            "unit": "percent",
            "changeDoD": 0.01,
            "source": "FRED",
        },
        {
            "instrument": "SOX",
            "asOf": "2026-09-23",
            "value": 5000,
            "unit": "index",
            "changeDoD": 10,
            "source": "Yahoo",
        },
        {
            "instrument": "TAIEX",
            "asOf": "2026-09-23",
            "value": 22000,
            "unit": "index",
            "changeDoD": 50,
            "source": "TWSE",
        },
    ]
    with open(os.path.join(run_dir, "run.json"), "w", encoding="utf-8", newline="\n") as h:
        json.dump(
            {
                "runId": run_id,
                "capturedAt": "2026-09-24T00:00:00Z",
                "expectedAsOf": as_of,
                "writesBrief": False,
                "statuses": {r["instrument"]: "ok" for r in evidence},
            },
            h,
        )
    for row in evidence:
        with open(
            os.path.join(run_dir, "normalized", row["instrument"] + ".json"),
            "w",
            encoding="utf-8",
            newline="\n",
        ) as h:
            json.dump(row, h)
        hist = os.path.join(root, "data", "evidence", "history", row["instrument"])
        os.makedirs(hist, exist_ok=True)
        with open(os.path.join(hist, row["asOf"] + ".json"), "w", encoding="utf-8", newline="\n") as h:
            json.dump(row, h)
    os.makedirs(os.path.join(root, "data"), exist_ok=True)
    with open(
        os.path.join(root, "data", "research-candidates-handoff.json"),
        "w",
        encoding="utf-8",
        newline="\n",
    ) as h:
        json.dump(
            {
                "news": news,
                "events": events,
                "evaluations": evaluations,
                "links": [],
                "researchCandidates": [],
            },
            h,
        )


def packet(eid, region, importance, title, subject, event_type, when="2026-09-23"):
    url = "https://example.test/" + eid.replace(":", "_")
    news = {
        "id": url,
        "url": url,
        "title": title,
        "source": "CNA Finance RSS",
        "publishedTime": when + "T08:00:00Z",
        "provenance": "fixed",
        "sourceId": "cna-finance",
        "eventRef": eid,
        "summary": title,
    }
    event = {
        "eventId": eid,
        "what": title,
        "when": when,
        "subject": subject,
        "eventType": event_type,
        "newsRefs": [url],
        "whatChanged": {"summary": title},
        "region": region,
    }
    evaluation = {
        "eventRef": eid,
        "importance": importance,
        "relevance": "Low",
        "relevanceBasis": "市場層級測試事件",
        "evidenceConfidence": "verified",
        "discoveryOnly": False,
        "whatChanged": {"summary": title},
        "impact": {"target": "markets", "direction": "Unclear", "strength": "Medium"},
    }
    return news, event, evaluation


tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2105-")
try:
    rates = packet(
        "evt:macro-rates/p2105/rates",
        "global",
        4,
        "10Y yields jump on strong PMI",
        "Federal Reserve",
        "Macro / Rates",
    )
    oil1 = packet(
        "evt:macro-oil/p2105/oil1",
        "global",
        3,
        "Brent climbs above 100",
        "Brent",
        "Macro / Oil",
    )
    oil2 = packet(
        "evt:macro-oil/p2105/oil2",
        "global",
        3,
        "WTI extends rally on supply risk",
        "WTI",
        "Macro / Oil",
    )
    oil3 = packet(
        "evt:macro-oil/p2105/oil3",
        "global",
        3,
        "Crude inventories surprise draw",
        "Crude",
        "Macro / Oil",
    )
    flow = packet(
        "evt:taiwan-institutional-flow/p2105/flow",
        "taiwan",
        3,
        "外資大舉賣超台積電",
        "TWSE / Foreign Investors",
        "Taiwan / Institutional Flow",
    )
    corp = packet(
        "evt:corporate-action/p2105/land",
        "taiwan",
        5,
        "公告本公司取得不動產標的物之名稱及性質",
        "UNKNOWN",
        "Corporate Action",
    )
    news = [rates[0], oil1[0], oil2[0], oil3[0], flow[0], corp[0]]
    events = [rates[1], oil1[1], oil2[1], oil3[1], flow[1], corp[1]]
    evals = [rates[2], oil1[2], oil2[2], oil3[2], flow[2], corp[2]]
    seed(tmp, news, events, evals)

    g = generate.collect_market_section_events(tmp, "2026-09-24", region="global")
    t = generate.collect_market_section_events(tmp, "2026-09-24", region="taiwan")
    e = generate.collect_executive_events(tmp, "2026-09-24", section_packets=list(g) + list(t))
    g_ids = {p["eventId"] for p in g}
    t_ids = {p["eventId"] for p in t}
    e_ids = [p["eventId"] for p in e]

    record("T1-exec-subset-of-section-finals", all(i in (g_ids | t_ids) for i in e_ids), str(e_ids))
    record(
        "T2-corp-unknown-not-in-exec",
        "evt:corporate-action/p2105/land" not in e_ids,
        str(e_ids),
    )
    record(
        "T3-corp-unknown-not-in-taiwan",
        "evt:corporate-action/p2105/land" not in t_ids,
        str(sorted(t_ids)),
    )
    record(
        "T4-rates-or-flow-in-exec",
        "evt:macro-rates/p2105/rates" in e_ids or "evt:taiwan-institutional-flow/p2105/flow" in e_ids,
        str(e_ids),
    )
    oil_in_g = sum(1 for p in g if "oil" in str(p.get("eventId") or ""))
    record("T5-global-not-all-oil-when-rates-present", oil_in_g <= 2 or "rates" in str(g_ids), str([p.get("eventId") for p in g]))
    record("T6-no-pad-exec", len(e) <= 3 and len(e) >= 1, str(len(e)))

    # Live production spot checks (handoff as-of)
    live_g = generate.collect_market_section_events(ROOT, "2026-09-24", region="global")
    live_t = generate.collect_market_section_events(ROOT, "2026-09-24", region="taiwan")
    live_e = generate.collect_executive_events(
        ROOT, "2026-09-24", section_packets=list(live_g) + list(live_t)
    )
    live_section = {p["eventId"] for p in live_g} | {p["eventId"] for p in live_t}
    record(
        "T7-live-exec-from-sections",
        all(p["eventId"] in live_section for p in live_e),
        str([p["eventId"] for p in live_e]),
    )
    record(
        "T8-live-no-corp-unknown-exec",
        not any(generate._is_corporate_action_unknown(p) for p in live_e),
        str([(p.get("eventType"), p.get("subject")) for p in live_e]),
    )
    record(
        "T9-evidence-gate-unchanged",
        generate.MIN_EVENT_IMPORTANCE == 3
        and all(
            str(p.get("evidenceConfidence") or "") in ("corroborated", "verified", "mixed_or_official")
            for p in list(live_g) + list(live_t) + list(live_e)
        ),
        "ok",
    )
finally:
    import shutil

    shutil.rmtree(tmp, ignore_errors=True)

if fails:
    raise SystemExit(1)
print("P2-105 ALIGNMENT OK")
raise SystemExit(0)
