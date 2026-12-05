# P2-067 staging gate — isolated store + force-discovery; no prod writes.
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import sys
import tempfile
from datetime import datetime, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS = os.path.join(ROOT, "scripts")
FIXDIR = os.path.join(ROOT, "tests", "fixtures")
REPORT = os.path.join(ROOT, "tmp", "p2-067-staging-gate.json")
FED_FIX = os.path.join(FIXDIR, "p2-051-e2e-fed-press-rss.xml")
CNA_FIX = os.path.join(FIXDIR, "p2-014-cna-finance-rss.xml")


def load_py(name, filename):
    path = os.path.join(SCRIPTS, filename)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def seed_store(path):
    if os.path.isdir(path):
        shutil.rmtree(path, ignore_errors=True)
    os.makedirs(path, exist_ok=True)
    for name in (
        "schemaVersion.json", "news-object-v1.contract.json", "sources.json",
        "seen.example.json", "pipeline-seen.example.json",
    ):
        src = os.path.join(ROOT, "data", "news", name)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(path, name))
    os.makedirs(os.path.join(path, "history", "by-url"), exist_ok=True)
    os.makedirs(os.path.join(path, "runs"), exist_ok=True)
    data = json.load(open(os.path.join(path, "sources.json"), encoding="utf-8"))
    for row in data.get("sources") or []:
        if row.get("sourceId") == "web-discovery-daily":
            row["enabled"] = False
    with open(os.path.join(path, "sources.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)


def seed_brief_root(brief_root):
    if os.path.isdir(brief_root):
        shutil.rmtree(brief_root, ignore_errors=True)
    os.makedirs(os.path.join(brief_root, "data"), exist_ok=True)
    src_ev = os.path.join(ROOT, "data", "evidence")
    if os.path.isdir(src_ev):
        shutil.copytree(src_ev, os.path.join(brief_root, "data", "evidence"))
    brief_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    run_id = "run-p2067-staging"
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
            "runId": run_id,
            "capturedAt": f"{brief_date}T12:00:00Z",
            "expectedAsOf": brief_date,
            "writesBrief": False,
            "statuses": statuses,
        }, handle)
    cal = os.path.join(brief_root, "data", "events", "calendar")
    os.makedirs(os.path.join(cal, "by-id"), exist_ok=True)
    for name in ("schemaVersion.json", "event-candidate-v1.contract.json", "index.example.json"):
        src = os.path.join(ROOT, "data", "events", "calendar", name)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(cal, name))
    with open(os.path.join(cal, "index.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump({"schemaVersion": "1.0", "events": {}}, handle)
    with open(os.path.join(brief_root, "data", "morning-brief.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump({"date": brief_date, "executiveSummary": "seed", "upcomingEvents": [], "today3Things": []}, handle)
    return brief_date


fails = []


def record(name, ok, detail=""):
    status = "PASS" if ok else "FAIL"
    print(status + " " + name + ((" " + detail) if (detail and not ok) else ""))
    if not ok:
        fails.append(name + ": " + (detail or "failed"))


collect_news = load_py("cn_p2067s", "collect-news.py")
generate = load_py("brief_p2067s", "generate-morning-brief.py")
gate = load_py("gate_p2067s", "discovery-safety-gate.py")

tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2067-STG-")
store = os.path.join(tmp, "store")
brief_root = os.path.join(tmp, "brief")
seed_store(store)
brief_date = seed_brief_root(brief_root)
cal = os.path.join(brief_root, "data", "events", "calendar")
handoff = os.path.join(brief_root, "data", "research-candidates-handoff.json")

print("STAGING_START", store)
# Live Discovery + Fed fixture Fixed (reliable Fixed, live Discovery)
summary = collect_news.pipeline(
    store_root=store,
    fixture_path=FED_FIX,
    force_discovery=True,
    discovery_fixture=None,  # live Bing
    ignore_pipeline_seen=True,
    calendar_root=cal,
    persist_calendar=True,
    publish_handoff_path=handoff,
    replace_handoff=True,
)

disc = summary.get("discovery") or {}
cal_meta = summary.get("calendar") or {}
integ = summary.get("integrate") or {}
record("STG-status", summary.get("status") in ("ok", "skipped_no_new_news", "skipped_insufficient_news"), str(summary.get("status")))
record("STG-discovery-executed", disc.get("executed") is True and disc.get("status") == "ok", json.dumps(disc, ensure_ascii=False)[:300])
record("STG-intoNI-cap", int(disc.get("intoNI") or 0) <= 20, str(disc.get("intoNI")))
record("STG-calendar", cal_meta.get("status") == "ok", json.dumps(cal_meta, ensure_ascii=False)[:200])
record("STG-handoff", os.path.isfile(handoff) and bool(integ), str(integ))

brief = generate.build_brief(brief_root, generate.load_evidence(brief_root), {})
upcoming = list(brief.get("upcomingEvents") or [])
today = list(brief.get("today3Things") or [])
gl = (brief.get("globalMarketAndNews") or {}).get("items") or []
tw = (brief.get("taiwanMarketAndNews") or {}).get("items") or []
exec_sum = str(brief.get("executiveSummary") or "")
record("STG-brief-built", bool(exec_sum), exec_sum[:120])
record("STG-today-cap", len(today) <= 3, str(len(today)))
record("STG-global-cap", len([i for i in gl if isinstance(i, dict)]) <= 5, str(len(gl)))
record("STG-taiwan-cap", len([i for i in tw if isinstance(i, dict)]) <= 5, str(len(tw)))
record("STG-key-events-cap", len(upcoming) <= 5, str(len(upcoming)))

# No unverified discoveryOnly in market packets
packets = generate._collect_event_packets(brief_root, brief_date)
market = [p for p in packets if generate.market_event_eligible(p)]
bad = [
    p for p in market
    if p.get("discoveryOnly") is True
    and gate.normalize_evidence_confidence(p.get("evidenceConfidence")) == "unverified"
]
record("STG-no-unverified-market", len(bad) == 0, str(len(bad)))

report = {
    "ok": len(fails) == 0,
    "storeRoot": store.replace("\\", "/"),
    "discovery": disc,
    "calendar": cal_meta,
    "integrate": integ,
    "brief": {
        "executiveLen": len(exec_sum),
        "globalCount": len([i for i in gl if isinstance(i, dict)]),
        "taiwanCount": len([i for i in tw if isinstance(i, dict)]),
        "keyEvents": [str(i.get("title") or "")[:100] for i in upcoming if isinstance(i, dict)],
        "todayCount": len(today),
        "marketPackets": len(market),
    },
    "fails": fails,
    "canFlipEnabled": len(fails) == 0,
}
os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)
print("REPORT", REPORT)
print("DISC", json.dumps(disc, ensure_ascii=False)[:400])
print("BRIEF", json.dumps(report["brief"], ensure_ascii=False)[:500])
shutil.rmtree(tmp, ignore_errors=True)
if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)
print("P2-067 STAGING GATE OK")
raise SystemExit(0)
