# P2-055 — Taiwan Discovery Query Quality Improvement (isolated).
# Query design only — no NI/Brief/Today/adapter/schema changes.
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS = os.path.join(ROOT, "scripts")
FIX = os.path.join(ROOT, "tests", "fixtures", "p2-055-taiwan-query-quality.json")
REPORT = os.path.join(ROOT, "tmp", "p2-055-taiwan-live-quality.json")

TAIWAN_IDS = (
    "taiwan_stock_market",
    "taiwan_institutional_flows",
    "taiwan_semiconductor",
    "taiwan_ai_supply_chain",
    "taiwan_exports_economy",
    "taiwan_earnings",
    "taiwan_regulation_policy",
)

EXPECTED_PHRASES = {
    "taiwan_stock_market": "TAIEX Taiwan stocks market",
    "taiwan_institutional_flows": "Taiwan foreign investors net buy sell",
    "taiwan_semiconductor": "TSMC Taiwan semiconductor CoWoS",
    "taiwan_ai_supply_chain": "Taiwan AI server Quanta Wiwynn Foxconn",
    "taiwan_exports_economy": "Taiwan export orders",
    "taiwan_earnings": "Taiwan monthly revenue guidance earnings",
    "taiwan_regulation_policy": "FSC Taiwan financial regulator",
}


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


discovery = load_py("disc_p2055", "collect-web-discovery.py")

by_id = {row[0]: row[1] for row in discovery.TOPIC_GROUPS}
record("T0-seven-taiwan-groups", all(tid in by_id for tid in TAIWAN_IDS) and len(TAIWAN_IDS) == 7, str(list(by_id)))
record(
    "T0b-phrases-updated",
    all(by_id.get(tid) == phrase for tid, phrase in EXPECTED_PHRASES.items()),
    str({tid: by_id.get(tid) for tid in TAIWAN_IDS}),
)

# Global queries still present
global_ids = [row[0] for row in discovery.TOPIC_GROUPS if not str(row[0]).startswith("taiwan_")]
record("T7-global-queries-intact", len(global_ids) >= 10 and "central_banks" in global_ids, str(global_ids))

tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2055-")
try:
    store = os.path.join(tmp, "store")
    os.makedirs(store, exist_ok=True)
    for name in (
        "schemaVersion.json", "news-object-v1.contract.json", "sources.json",
        "seen.example.json", "pipeline-seen.example.json",
    ):
        src = os.path.join(ROOT, "data", "news", name)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(store, name))
    os.makedirs(os.path.join(store, "history", "by-url"), exist_ok=True)
    os.makedirs(os.path.join(store, "runs"), exist_ok=True)

    result = discovery.collect(fixture_path=FIX, store_root=store, provider="fixture")
    record(
        "T1-fixture-finds-results",
        result.get("status") in ("ok", "partial") and int(result.get("normalizedCount") or 0) >= 4,
        str({k: result.get(k) for k in ("status", "fetchedCount", "normalizedCount", "rejectedCount")}),
    )

    run_id = result.get("runId")
    norm_dir = os.path.join(store, "runs", str(run_id), "normalized")
    news = []
    if os.path.isdir(norm_dir):
        for name in os.listdir(norm_dir):
            if name.endswith(".json"):
                news.append(json.load(open(os.path.join(norm_dir, name), encoding="utf-8")))

    record("T2-normalization-ok", len(news) >= 4 and all(r.get("title") and r.get("url") and r.get("summary") for r in news), str(len(news)))
    urls = [r.get("url") for r in news]
    titles = [str(r.get("title") or "") for r in news]
    record("T3-dedup-ok", len(urls) == len(set(urls)) and sum(1 for t in titles if "tech earnings season" in t) <= 1, str(titles))
    record("T4-provenance", news and all(r.get("provenance") == "discovery" for r in news), str([r.get("provenance") for r in news]))
    record("T5-unverified", news and all(r.get("factConfidence") == "unverified" for r in news), str([r.get("factConfidence") for r in news]))
    record("T6-low-value-not-false-positive", not any("dating" in t.lower() for t in titles), str(titles))

    # Weak-topic high-quality rows survived
    blob = " ".join(titles).lower()
    record("T1b-institutional-present", "foreign investors" in blob, blob[:200])
    record("T1c-exports-present", "export growth" in blob, blob[:200])
    record("T1d-earnings-present", "earnings" in blob, blob[:200])
    record("T1e-regulation-present", "fsc" in blob or "supervisory" in blob, blob[:200])

finally:
    shutil.rmtree(tmp, ignore_errors=True)


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from regression_verdict import RegressionLedger, fed_rss_flake_signature, probe_fed_feed  # noqa: E402


def p2054_live_contract(proc, text):
    # P2-054 exits non-zero only when live discovery is not ok/partial, found no news, or crashed.
    line = next((ln for ln in (proc.stdout or "").splitlines() if ln.startswith("COLLECT_STATUS ")), "")
    parts = line.split()
    if len(parts) < 6:
        # Original contract: stopped before COLLECT_STATUS -> live Fed RSS flake waiver (last 600 chars).
        if fed_rss_flake_signature(text[-600:]):
            available, probe = probe_fed_feed()
            if not available:
                return "WAIVED", "P2-054 ended before COLLECT_STATUS; live Fed RSS flake signature; Fed feed unavailable (%s)" % probe
            return "FAIL", "P2-054 ended before COLLECT_STATUS; Fed flake signature but Fed feed reachable now (%s)" % probe
        return "FAIL", "P2-054 ended before COLLECT_STATUS"
    if "Traceback (most recent call last)" in text:
        return "FAIL", "P2-054 crashed"
    status, normalized = parts[1], parts[5]
    if status not in ("ok", "partial") or normalized in ("0", "None"):
        return "SKIPPED", "live discovery status=%s normalized=%s; P2-054 quality unverifiable" % (status, normalized)
    return "FAIL", "live discovery status=%s normalized=%s but P2-054 exited non-zero" % (status, normalized)


# P2-053 / P2-051: retry once on live Fed signature (no waiver). P2-054 is live; still required by ticket.
regressions = RegressionLedger(record)
regressions.check("REG-P2-053", "tests/p2-053-taiwan-discovery-elevation.py", retry_live_fed=True, tail=600)
regressions.check("REG-P2-054", "tests/p2-054-taiwan-live-quality.py", tail=600, extra=p2054_live_contract)
regressions.check("REG-P2-051", "tests/p2-051-ni-e2e-validation.py", retry_live_fed=True, tail=600)

# Small live run — Taiwan topics only
print("LIVE_SMALL_START")
live_mod = load_py("disc_p2055_live", "collect-web-discovery.py")
live_mod.TOPIC_GROUPS = tuple(row for row in live_mod.TOPIC_GROUPS if row[0] in TAIWAN_IDS)
live_tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2055-live-")
per_topic = {tid: {"fetched": 0, "filtered": 0, "normalized": 0} for tid in TAIWAN_IDS}
live_status = "failed"
taiwan_candidates = 0
try:
    store = os.path.join(live_tmp, "store")
    os.makedirs(store, exist_ok=True)
    for name in (
        "schemaVersion.json", "news-object-v1.contract.json", "sources.json",
        "seen.example.json", "pipeline-seen.example.json",
    ):
        src = os.path.join(ROOT, "data", "news", name)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(store, name))
    os.makedirs(os.path.join(store, "history", "by-url"), exist_ok=True)
    os.makedirs(os.path.join(store, "runs"), exist_ok=True)

    live = live_mod.collect(store_root=store, provider="bing_news_rss")
    live_status = str(live.get("status") or "failed")
    run_id = live.get("runId")
    raw_path = os.path.join(store, "runs", str(run_id), "raw", "search-hits.json")
    filter_path = os.path.join(store, "runs", str(run_id), "discovery-filter.json")
    norm_dir = os.path.join(store, "runs", str(run_id), "normalized")
    raw_hits = []
    if os.path.isfile(raw_path):
        raw_hits = list(json.load(open(raw_path, encoding="utf-8")).get("hits") or [])
    rejected = []
    if os.path.isfile(filter_path):
        rejected = list(json.load(open(filter_path, encoding="utf-8")).get("rejected") or [])
    news = []
    if os.path.isdir(norm_dir):
        for name in os.listdir(norm_dir):
            if name.endswith(".json"):
                news.append(json.load(open(os.path.join(norm_dir, name), encoding="utf-8")))
    taiwan_candidates = len(news)

    for row in raw_hits:
        tid = str(row.get("topicId") or "")
        if tid in per_topic:
            per_topic[tid]["fetched"] += 1
    for row in rejected:
        url = str(row.get("url") or "")
        tid = ""
        for hit in raw_hits:
            if str(hit.get("url") or "") == url:
                tid = str(hit.get("topicId") or "")
                break
        if tid in per_topic:
            per_topic[tid]["filtered"] += 1
            # track reject reason sample
            per_topic[tid].setdefault("rejectReasons", Counter())[str(row.get("reason") or "?")] += 1
    for row in news:
        tid = live_mod.classify_topic(str(row.get("title") or ""), str(row.get("summary") or ""), preferred=str(row.get("subject") or None))
        if tid not in per_topic:
            # subject may already be topic id
            subj = str(row.get("subject") or "")
            tid = subj if subj in per_topic else "taiwan_stock_market"
        if tid in per_topic:
            per_topic[tid]["normalized"] += 1

    # Serialize counters
    for tid in per_topic:
        reasons = per_topic[tid].get("rejectReasons")
        if isinstance(reasons, Counter):
            per_topic[tid]["rejectReasons"] = dict(reasons)

    report = {
        "liveStatus": live_status,
        "fetched": int(live.get("fetchedCount") or 0),
        "normalized": int(live.get("normalizedCount") or 0),
        "taiwanCandidates": taiwan_candidates,
        "perTopic": per_topic,
        "sampleTitles": [str(r.get("title") or "")[:100] for r in news[:10]],
        "p2054ZeroDiagnoses": {
            "exports_economy": "stale_filter — Bing returned mostly old export/GDP articles for prior long query + upcoming/scheduled windows (age>14d)",
            "earnings": "bing_recall_zero — prior phrase 'Taiwan listed company earnings guidance' fetched 0 on Bing News RSS",
            "regulation_policy": "stale_filter — prior FSC/TWSE phrase returned old articles (age>14d) that failed freshness",
        },
        "regressionVerdict": regressions.snapshot(),
    }
    os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
    with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)
    print("LIVE_SMALL", json.dumps({
        "status": live_status,
        "candidates": taiwan_candidates,
        "perTopic": {k: {"fetched": v["fetched"], "filtered": v["filtered"], "normalized": v["normalized"]} for k, v in per_topic.items()},
    }, ensure_ascii=False))
    record(
        "T8-live-small-ok",
        live_status in ("ok", "partial") and taiwan_candidates >= 1,
        str({"status": live_status, "candidates": taiwan_candidates}),
    )
    # Improved weak topics should preferably have some normalize, else mark UNKNOWN in report only
    weak_ok = (
        per_topic["taiwan_exports_economy"]["normalized"] >= 1
        or per_topic["taiwan_earnings"]["normalized"] >= 1
        or per_topic["taiwan_regulation_policy"]["normalized"] >= 1
        or per_topic["taiwan_institutional_flows"]["normalized"] >= 1
    )
    record("T9-weak-topics-improved", weak_ok, str(per_topic))
finally:
    shutil.rmtree(live_tmp, ignore_errors=True)

regressions.summary()
if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)
regressions.exit_if_incomplete("P2-055 TAIWAN QUERY QUALITY")
print("P2-055 TAIWAN QUERY QUALITY OK")
print("REPORT", REPORT)
raise SystemExit(0)
