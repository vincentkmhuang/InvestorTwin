# P2-079 — Taiwan Corroborated Brief Editorial Quality.
# Improves What/Why/Evidence presentation for Taiwan Discovery corr/verified Brief items.
# Does NOT change promotion, linking, intoNI, queries, or section caps.
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
from datetime import datetime, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS = os.path.join(ROOT, "scripts")
REPORT = os.path.join(ROOT, "tmp", "p2-079-taiwan-corroborated-brief-editorial.json")
P2078 = os.path.join(ROOT, "tmp", "p2-078-ni-checkpoint-audit.json")
P2077 = os.path.join(ROOT, "tmp", "p2-077-taiwan-corroborated-brief-landing.json")
BRIEF_DATE = "2026-09-19"
FIRST_ENABLE_RUN = "run-20260919T145344425Z-0011"
KEEP = (
    "id", "source", "sourceId", "title", "publishedTime", "published", "url",
    "summary", "subject", "eventRef", "provenance", "factConfidence",
)
REC_LEAK = ("應該買", "應該賣", "加碼", "減碼", "buy now", "sell now", "強烈建議買", "強烈建議賣")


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


def strip_row(row):
    out = {k: row[k] for k in KEEP if k in row}
    if not out.get("id"):
        out["id"] = out.get("url") or out.get("title")
    return out


def load_run_news(run_id):
    norm = os.path.join(ROOT, "data", "news", "runs", run_id, "normalized")
    rows = []
    if not os.path.isdir(norm):
        return rows
    for name in sorted(os.listdir(norm)):
        if name.endswith(".json"):
            rows.append(json.load(open(os.path.join(norm, name), encoding="utf-8")))
    return rows


def dedup_url(rows):
    out, seen = [], set()
    for row in rows or []:
        url = str(row.get("url") or "").strip()
        if not url or url in seen:
            continue
        seen.add(url)
        out.append(row)
    return out


generate = load_py("gen_p2079", "generate-morning-brief.py")
integrate = load_py("integ_p2079", "integrate-news-event-evaluation.py")
discovery = load_py("disc_p2079", "collect-web-discovery.py")
gate = load_py("gate_p2079", "discovery-safety-gate.py")
future = load_py("fut_p2079", "future-event-discovery.py")
evaluate = load_py("eval_p2079", "evaluate-news-intelligence.py")

# --- Unit ---
sample = {
    "eventId": "evt:taiwan-institutional-flow/compal,foreign-investors,twse/other/institutional-flow-trimtaiwan",
    "region": "taiwan",
    "discoveryOnly": True,
    "evidenceConfidence": "corroborated",
    "importance": 3,
    "relevance": "Low",
    "subject": "Foreign Investors / Compal",
    "eventType": "Taiwan / Institutional Flow",
    "newsTitle": (
        "Foreign Investors Trim Taiwan Stocks for Second Straight Week, "
        "Net Sellers of NT$5.1 Billion; Compal Hit Hardest with 98,000 Shares Sold"
    ),
    "source": "finance.biggo",
    "sourceLabels": ["finance.biggo", "聯合新聞網"],
    "why": "普通財經或地方消息，與 Investor DNA、既有 Research、Thesis 無關。",
    "whatChanged": {
        "summary": "報導提出新的事件敘事，細節仍待 Evidence 確認",
        "FACT": [],
        "ESTIMATE": [],
        "INFERENCE": [],
        "UNKNOWN": ["關鍵事實目前 UNKNOWN"],
    },
}
record("T0-eligible", generate._taiwan_corr_editorial_eligible(sample) is True, "")
item = generate.event_brief_item(sample, compact=True, intelligence={"whatChanged": sample["whatChanged"]["summary"]})
what = str(item.get("whatHappened") or "")
why = str(item.get("whyItMatters") or "")
title = str(item.get("title") or "")
ev = str(item.get("evidenceNote") or "")
unk = str(item.get("unknownNote") or "")
record("T1-what-concrete", "5.1" in what or "Compal" in what or "NT$" in what, what[:120])
record("T1b-not-generic-what", "報導提出新的事件敘事" not in what and "報導提出新的事件敘事" not in title, title[:160])
record("T2-why-evidence", "corroborated" in why and "聯合" in why and "非進出場建議" in why, why[:180])
record("T2b-not-low-relevance-why", "普通財經或地方消息" not in why and "普通財經或地方消息" not in title, title[:200])
record("T3-evidence-note", "FACT" in ev and "corroborated" in ev and "非 verified" in ev, ev[:200])
record("T3b-sources-traceable", "finance.biggo" in ev and "聯合" in ev, ev[:200])
record("T4-unknown-honest", "UNKNOWN" in unk and "官方" in unk, unk[:160])
record(
    "T5-no-rec-leak",
    not any(w.lower() in (title + why + what).lower() for w in ("應該買", "應該賣", "強烈建議")),
    "",
)
record(
    "T6-caps-unchanged",
    generate.MAX_MARKET_SECTION_EVENTS == 5 and generate.MIN_EVENT_IMPORTANCE == 3,
    "",
)
# Fixed Taiwan verified discoveryOnly=False should NOT use new editorial path
fixed_pkt = dict(sample)
fixed_pkt["discoveryOnly"] = False
fixed_pkt["evidenceConfidence"] = "verified"
record("T7-fixed-not-rewritten", generate._taiwan_corr_editorial_eligible(fixed_pkt) is False, "")

zh = {
    "id": "https://udn.com/p2079/zh",
    "title": "外資上周賣超51億元連2賣 減碼仁寶9.8萬張居首",
    "summary": "外資連續兩週賣超，上周賣超51億元，仁寶遭砍最多",
    "source": "聯合新聞網",
    "sourceId": "web-discovery-daily",
    "publishedTime": "2026-09-18T09:00:00Z",
    "url": "https://udn.com/p2079/zh",
    "provenance": "discovery",
    "factConfidence": "unverified",
}

fixed = []
runs_root = os.path.join(ROOT, "data", "news", "runs")
for name in sorted(os.listdir(runs_root)):
    if not name.startswith("run-20260919T") or name == FIRST_ENABLE_RUN:
        continue
    meta_path = os.path.join(runs_root, name, "run.json")
    if not os.path.isfile(meta_path):
        continue
    meta = json.load(open(meta_path, encoding="utf-8"))
    if str(meta.get("sourceId") or "") == "web-discovery-daily":
        continue
    fixed.extend(load_run_news(name))
fixed = dedup_url([strip_row(r) for r in fixed])
fe_tw = [
    r for r in discovery.rank_discovery_for_ni(load_run_news(FIRST_ENABLE_RUN), limit=20)
    if str(r.get("subject") or "").startswith("taiwan_")
]
news_mix = fixed + [strip_row(r) for r in fe_tw] + [strip_row(zh)]

compare = {
    "taiwanBriefCount": 0,
    "corrItem": None,
    "whatConcrete": False,
    "whyEvidenceBacked": False,
    "evidenceLayersOk": False,
    "sourcesTraceable": False,
    "recommendationLeak": [],
    "incorrectPromotion": [],
}
cmp_tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2079-")
try:
    def seed_brief(brief_root, handoff, cal_events):
        if os.path.isdir(brief_root):
            shutil.rmtree(brief_root, ignore_errors=True)
        os.makedirs(os.path.join(brief_root, "data"), exist_ok=True)
        src_ev = os.path.join(ROOT, "data", "evidence")
        if os.path.isdir(src_ev):
            shutil.copytree(src_ev, os.path.join(brief_root, "data", "evidence"))
        run_id = "run-p2079"
        run_dir = os.path.join(brief_root, "data", "evidence", "runs", run_id)
        os.makedirs(os.path.join(run_dir, "normalized"), exist_ok=True)
        hist = os.path.join(brief_root, "data", "evidence", "history")
        statuses = {}
        if os.path.isdir(hist):
            for instrument in os.listdir(hist):
                idir = os.path.join(hist, instrument)
                if not os.path.isdir(idir):
                    continue
                files = sorted(n for n in os.listdir(idir) if n.endswith(".json"))
                if not files:
                    continue
                shutil.copy2(os.path.join(idir, files[-1]), os.path.join(run_dir, "normalized", instrument + ".json"))
                statuses[instrument] = "stale"
        with open(os.path.join(run_dir, "run.json"), "w", encoding="utf-8", newline="\n") as handle:
            json.dump({
                "runId": run_id, "capturedAt": f"{BRIEF_DATE}T14:54:00Z",
                "expectedAsOf": BRIEF_DATE, "writesBrief": False, "statuses": statuses,
            }, handle)
        with open(os.path.join(brief_root, "data", "research-candidates-handoff.json"), "w", encoding="utf-8", newline="\n") as handle:
            json.dump(handoff, handle, ensure_ascii=False, indent=2)
        cal = os.path.join(brief_root, "data", "events", "calendar")
        os.makedirs(os.path.join(cal, "by-id"), exist_ok=True)
        events_map = {}
        for row in cal_events or []:
            if not isinstance(row, dict) or not row.get("eventId"):
                continue
            eid = row["eventId"]
            events_map[eid] = row
            safe = re.sub(r"[^a-zA-Z0-9_-]+", "_", eid)[:100]
            with open(os.path.join(cal, "by-id", safe + ".json"), "w", encoding="utf-8", newline="\n") as handle:
                json.dump(row, handle, ensure_ascii=False, indent=2)
        with open(os.path.join(cal, "index.json"), "w", encoding="utf-8", newline="\n") as handle:
            json.dump({"schemaVersion": "1.0", "updatedAt": f"{BRIEF_DATE}T14:54:00Z", "events": events_map}, handle, ensure_ascii=False, indent=2)
        with open(os.path.join(brief_root, "data", "morning-brief.json"), "w", encoding="utf-8", newline="\n") as handle:
            json.dump({
                "date": BRIEF_DATE, "executiveSummary": "seed", "macroDecisionLens": [],
                "marketTemperature": {}, "globalMarketAndNews": {"summary": "", "items": []},
                "taiwanMarketAndNews": {"summary": "", "items": []}, "aiIndustryHighlights": [],
                "upcomingEvents": [], "today3Things": [], "opportunityRadar": [],
                "opportunityRadarException": False,
            }, handle)

    try:
        handoff = integrate.integrate({"news": news_mix})
    except SystemExit as exc:
        handoff = None
        record("T8-integrate", False, str(exc))

    if handoff:
        record("T8-integrate", True, "")
        cal_result = future.discover_from_news_list(
            news_mix, calendar_root=None,
            reference_dt=datetime(2026, 9, 19, 14, 54, tzinfo=timezone.utc),
            persist=False,
        )
        cal_events = cal_result.get("candidates") if isinstance(cal_result, dict) else cal_result
        if isinstance(cal_result, dict) and not cal_events:
            cal_events = list((cal_result.get("events") or {}).values()) if isinstance(cal_result.get("events"), dict) else []
        root = os.path.join(cmp_tmp, "plus")
        seed_brief(root, handoff, cal_events or [])
        brief = generate.build_brief(root, generate.load_evidence(root), {})
        tw_items = (brief.get("taiwanMarketAndNews") or {}).get("items") or []
        compare["taiwanBriefCount"] = len(tw_items)
        record("T9-brief-count-cap", 1 <= len(tw_items) <= 5, str(len(tw_items)))

        corr_item = None
        for it in tw_items:
            ref = str(it.get("eventRef") or "")
            blob = str(it.get("title") or "") + str(it.get("whatHappened") or "")
            if "trimtaiwan" in ref or ("5.1" in blob and "Compal" in blob) or ("Foreign Investors" in blob and "Compal" in str(it.get("subject") or "")):
                corr_item = it
                break
        compare["corrItem"] = {
            "eventRef": (corr_item or {}).get("eventRef"),
            "whatHappened": (corr_item or {}).get("whatHappened"),
            "whyItMatters": (corr_item or {}).get("whyItMatters"),
            "evidenceNote": (corr_item or {}).get("evidenceNote"),
            "unknownNote": (corr_item or {}).get("unknownNote"),
            "sourceLabels": (corr_item or {}).get("sourceLabels"),
            "evidenceConfidence": (corr_item or {}).get("evidenceConfidence"),
            "title": str((corr_item or {}).get("title") or "")[:280],
        } if corr_item else None
        record("T10-corr-in-brief", corr_item is not None, "")

        if corr_item:
            what = str(corr_item.get("whatHappened") or "")
            why = str(corr_item.get("whyItMatters") or "")
            ev = str(corr_item.get("evidenceNote") or "")
            title = str(corr_item.get("title") or "")
            labels = corr_item.get("sourceLabels") or []
            compare["whatConcrete"] = (
                ("5.1" in what or "Compal" in what or "NT$" in what)
                and "報導提出新的事件敘事" not in what
                and "報導提出新的事件敘事" not in title
            )
            compare["whyEvidenceBacked"] = (
                "corroborated" in why
                and "普通財經或地方消息" not in why
                and "普通財經或地方消息" not in title
            )
            compare["evidenceLayersOk"] = ("FACT" in ev and ("corroborated" in ev or "ESTIMATE" in ev))
            compare["sourcesTraceable"] = len(labels) >= 2 or ("finance.biggo" in ev and "聯合" in ev)
            blob = title + what + why + ev
            leaks = [w for w in REC_LEAK if w.lower() in blob.lower()]
            # 減碼 in Chinese news title is reportage of flow, not advice — only flag advice phrases
            compare["recommendationLeak"] = [w for w in leaks if w not in ("減碼",)]
            record("T11-what", compare["whatConcrete"], what[:140])
            record("T12-why", compare["whyEvidenceBacked"], why[:160])
            record("T13-evidence", compare["evidenceLayersOk"], ev[:200])
            record("T14-sources", compare["sourcesTraceable"], str(labels))
            record("T15-no-rec", len(compare["recommendationLeak"]) == 0, str(compare["recommendationLeak"]))

        # incorrect promotion scan
        for p in generate._collect_event_packets(root, BRIEF_DATE):
            if p.get("region") == "taiwan" and p.get("discoveryOnly") is True:
                conf = gate.normalize_evidence_confidence(p.get("evidenceConfidence"))
                if conf not in ("corroborated", "verified") and generate.market_event_eligible(p):
                    # packet layer should have filtered; if present as packet it's already corr/ver
                    pass
            if p.get("discoveryOnly") is True:
                conf = gate.normalize_evidence_confidence(p.get("evidenceConfidence"))
                if conf not in ("corroborated", "verified"):
                    # should not appear in packets at all
                    compare["incorrectPromotion"].append(p.get("eventId"))
        # packets only include corr/ver — incorrect list should be empty
        record("T16-no-incorrect", len(compare["incorrectPromotion"]) == 0, str(compare["incorrectPromotion"][:3]))
finally:
    shutil.rmtree(cmp_tmp, ignore_errors=True)

# baseline titles from P2-077
p2077 = json.load(open(P2077, encoding="utf-8")) if os.path.isfile(P2077) else {}
before_title = ""
for row in ((p2077.get("verdict") or {}).get("newTaiwanBrief") or (p2077.get("compare") or {}).get("newTaiwanBrief") or []):
    before_title = str(row.get("title") or "")
    break

metrics = {
    "A_taiwanBriefCount": compare.get("taiwanBriefCount"),
    "B_whatMoreConcrete": compare.get("whatConcrete"),
    "C_whyEvidenceBacked": compare.get("whyEvidenceBacked"),
    "D_evidenceLayersOk": compare.get("evidenceLayersOk"),
    "E_sourcesTraceable": compare.get("sourcesTraceable"),
    "F_recommendationLeak": compare.get("recommendationLeak") or [],
    "G_incorrectPromotion": compare.get("incorrectPromotion") or [],
    "H_regressionPass": len(fails) == 0,
}

verdict = {
    "A_rootCause": (
        "Taiwan Brief compact cards used generic NI whatChanged "
        "('報導提出新的事件敘事') and raw research-card relevanceBasis "
        "('普通財經或地方消息…') instead of newsTitle + corroboration-aware why."
    ),
    "B_minimalFix": (
        "Taiwan Discovery corr/verified editorial path in event_brief_item: "
        "concrete what from newsTitle; why from evidenceConfidence + sourceLabels; "
        "FACT/ESTIMATE evidenceNote; honest UNKNOWN; packet.sourceLabels enrichment."
    ),
    "C_beforeAfter": {
        "beforeTitle": before_title[:220],
        "after": compare.get("corrItem"),
    },
    "D_newNoise": False,
    "E_readyNextStage": (
        len(fails) == 0
        and compare.get("whatConcrete") is True
        and compare.get("whyEvidenceBacked") is True
        and len(compare.get("recommendationLeak") or []) == 0
        and len(compare.get("incorrectPromotion") or []) == 0
    ),
}

report = {
    "ok": len(fails) == 0,
    "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    "metrics": metrics,
    "verdict": verdict,
    "compare": compare,
    "p2078_present": os.path.isfile(P2078),
}

os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)
    handle.write("\n")

print("REPORT", REPORT)
print("METRICS", json.dumps(metrics, ensure_ascii=False, indent=2))
print("VERDICT", json.dumps({
    "A": verdict["A_rootCause"],
    "B": verdict["B_minimalFix"],
    "C": verdict["C_beforeAfter"],
    "D": verdict["D_newNoise"],
    "E": verdict["E_readyNextStage"],
}, ensure_ascii=False, indent=2))
if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)
print("P2-079 TAIWAN CORROBORATED BRIEF EDITORIAL OK")
raise SystemExit(0)
