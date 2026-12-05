# P2-067 production First-Enable — ONE run only. Discovery already enabled in sources.json.
from __future__ import annotations

import importlib.util
import json
import os
import sys
from datetime import datetime, timezone
from urllib.parse import urlparse

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS = os.path.join(ROOT, "scripts")
REPORT = os.path.join(ROOT, "tmp", "p2-067-first-enable.json")


def load_py(name, filename):
    path = os.path.join(SCRIPTS, filename)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


collect_news = load_py("cn_p2067", "collect-news.py")
generate = load_py("brief_p2067", "generate-morning-brief.py")
gate = load_py("gate_p2067", "discovery-safety-gate.py")

# Confirm enabled
sources = json.load(open(os.path.join(ROOT, "data", "news", "sources.json"), encoding="utf-8"))
disc_reg = next(s for s in sources["sources"] if s["sourceId"] == "web-discovery-daily")
if disc_reg.get("enabled") is not True:
    sys.stderr.write("ABORT: web-discovery-daily.enabled is not true\n")
    raise SystemExit(2)

print("FIRST_ENABLE_START")
# ONE production collect — no --force-discovery (uses enabled=true)
summary = collect_news.pipeline(
    store_root=os.path.join(ROOT, "data", "news"),
    publish_handoff_path=os.path.join(ROOT, "data", "research-candidates-handoff.json"),
    replace_handoff=True,
    calendar_root=os.path.join(ROOT, "data", "events", "calendar"),
    persist_calendar=True,
    # force_discovery=False — production path
)

print("COLLECT_DONE", summary.get("status"))
print("DISCOVERY", json.dumps(summary.get("discovery") or {}, ensure_ascii=False)[:500])

# Generate Brief once
brief_root = ROOT
brief_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
brief = generate.build_brief(brief_root, generate.load_evidence(brief_root), {})
# Persist brief (same as generator CLI)
out_path = os.path.join(ROOT, "data", "morning-brief.json")
# Keep prior structure via generate write path if available
if hasattr(generate, "write_brief"):
    generate.write_brief(brief_root, brief)
else:
    with open(out_path, "w", encoding="utf-8", newline="\n") as handle:
        # strip internal selection for public brief if present
        public = {k: v for k, v in brief.items() if not str(k).startswith("_")}
        json.dump(public, handle, ensure_ascii=False, indent=2)
        handle.write("\n")

disc = summary.get("discovery") or {}
cal = summary.get("calendar") or {}
integ = summary.get("integrate") or {}

# NI confidence breakdown from handoff
handoff = json.load(open(os.path.join(ROOT, "data", "research-candidates-handoff.json"), encoding="utf-8"))
evals = handoff.get("evaluations") or []
events = handoff.get("events") or []
news = handoff.get("news") or []
conf_counts = {"unverified": 0, "corroborated": 0, "verified": 0, "other": 0}
discovery_only = 0
for e in evals:
    conf = gate.normalize_evidence_confidence(e.get("evidenceConfidence"))
    if conf in conf_counts:
        conf_counts[conf] += 1
    else:
        conf_counts["other"] += 1
    if e.get("discoveryOnly") is True:
        discovery_only += 1

packets = generate._collect_event_packets(brief_root, brief_date)
market = [p for p in packets if generate.market_event_eligible(p)]
bad_promo = [
    p for p in market
    if p.get("discoveryOnly") is True
    and gate.normalize_evidence_confidence(p.get("evidenceConfidence")) == "unverified"
]
exec_packets = generate.collect_executive_events(brief_root, brief_date)
global_packets = generate.collect_market_section_events(brief_root, brief_date, region="global")
taiwan_packets = generate.collect_market_section_events(brief_root, brief_date, region="taiwan")

upcoming = list(brief.get("upcomingEvents") or [])
today = list(brief.get("today3Things") or [])
gl = (brief.get("globalMarketAndNews") or {}).get("items") or []
tw = (brief.get("taiwanMarketAndNews") or {}).get("items") or []

# Fixed collect runs
fixed_runs = [r for r in (summary.get("collectRuns") or []) if r.get("sourceId") != "web-discovery-daily"]
disc_runs = [r for r in (summary.get("collectRuns") or []) if r.get("sourceId") == "web-discovery-daily"]

# Key event labels
ke_titles = [str(i.get("title") or "")[:120] for i in upcoming if isinstance(i, dict)]
ke_has_boj = any("boj" in t.lower() or "日" in t for t in ke_titles)
ke_has_fed = any("fed" in t.lower() or "fomc" in t.lower() or "聯準" in t for t in ke_titles)

report = {
    "ok": summary.get("status") != "failed" and len(bad_promo) == 0,
    "firstEnable": True,
    "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    "pipelineStatus": summary.get("status"),
    "discovery": {
        "fetched": disc.get("fetchedCount"),
        "normalized": disc.get("normalizedCount"),
        "intoNI": disc.get("intoNI"),
        "intoNILimit": disc.get("intoNILimit"),
        "runId": disc.get("runId"),
        "status": disc.get("status"),
        "executed": disc.get("executed"),
        "enabled": disc.get("enabled"),
    },
    "ni": {
        "newsCount": integ.get("newsCount"),
        "eventCount": integ.get("eventCount"),
        "evaluationCount": integ.get("evaluationCount"),
        "discoveryOnly": discovery_only,
        "confidence": conf_counts,
        "newsSentToIntegrate": summary.get("newsSentToIntegrate"),
    },
    "calendar": {
        "candidates": cal.get("candidateCount"),
        "status": cal.get("status"),
        "upcomingKeyEvents": ke_titles,
    },
    "brief": {
        "executiveIds": [p.get("eventId") for p in exec_packets][:3],
        "executiveSummary": str(brief.get("executiveSummary") or "")[:240],
        "globalCount": len([i for i in gl if isinstance(i, dict)]),
        "taiwanCount": len([i for i in tw if isinstance(i, dict)]),
        "keyEventsCount": len(upcoming),
        "keyEvents": ke_titles,
        "todayCount": len(today),
        "marketPacketCount": len(market),
    },
    "checks": {
        "unverifiedDiscoveryOnlyInMarket": len(bad_promo),
        "todayCapOk": len(today) <= 3,
        "globalCapOk": len([i for i in gl if isinstance(i, dict)]) <= 5,
        "taiwanCapOk": len([i for i in tw if isinstance(i, dict)]) <= 5,
        "keyEventsCapOk": len(upcoming) <= 5,
        "keHasBojOrFed": ke_has_boj or ke_has_fed,
        "fixedRuns": len(fixed_runs),
        "discoveryRuns": len(disc_runs),
        "runId": disc.get("runId"),
        "pipelineNotFailed": summary.get("status") != "failed",
    },
    "fixedCollectRuns": fixed_runs,
    "errors": summary.get("errors") or [],
}

os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)

print("REPORT", REPORT)
print("SUMMARY", json.dumps({
    "ok": report["ok"],
    "disc": report["discovery"],
    "ni": report["ni"],
    "brief": {k: report["brief"][k] for k in ("globalCount", "taiwanCount", "keyEventsCount", "todayCount")},
    "checks": report["checks"],
}, ensure_ascii=False)[:900])
if not report["ok"]:
    raise SystemExit(1)
print("P2-067 FIRST-ENABLE OK")
raise SystemExit(0)
