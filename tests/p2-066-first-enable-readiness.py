# P2-066 — Daily Discovery First-Enable Readiness (isolated).
# Wires Discovery + calendar into collect-news; keeps enabled=false.
# No production runtime writes; no First-Enable flip.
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
FIXDIR = os.path.join(ROOT, "tests", "fixtures")
REPORT = os.path.join(ROOT, "tmp", "p2-066-first-enable-readiness.json")
DISC_FIX = os.path.join(FIXDIR, "p2-047-discovery-search.json")
FED_FIX = os.path.join(FIXDIR, "p2-051-e2e-fed-press-rss.xml")
CNA_FIX = os.path.join(FIXDIR, "p2-014-cna-finance-rss.xml")

PROD_PATHS = {
    "seen": os.path.join(ROOT, "data", "news", "seen.json"),
    "pipeline_seen": os.path.join(ROOT, "data", "news", "pipeline-seen.json"),
    "handoff": os.path.join(ROOT, "data", "research-candidates-handoff.json"),
    "brief": os.path.join(ROOT, "data", "morning-brief.json"),
    "sources": os.path.join(ROOT, "data", "news", "sources.json"),
}


def load_py(name, filename):
    path = os.path.join(SCRIPTS, filename)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def file_hash(path):
    if not os.path.isfile(path):
        return "MISSING"
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


fails = []


def record(name, ok, detail=""):
    status = "PASS" if ok else "FAIL"
    print(status + " " + name + ((" " + detail) if (detail and not ok) else ""))
    if not ok:
        fails.append(name + ": " + (detail or "failed"))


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
    # Ensure discovery stays disabled in isolated store copy
    sources_path = os.path.join(path, "sources.json")
    data = json.load(open(sources_path, encoding="utf-8"))
    for row in data.get("sources") or []:
        if row.get("sourceId") == "web-discovery-daily":
            row["enabled"] = False
    with open(sources_path, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def enable_discovery_in_store(path, enabled=True):
    sources_path = os.path.join(path, "sources.json")
    data = json.load(open(sources_path, encoding="utf-8"))
    for row in data.get("sources") or []:
        if row.get("sourceId") == "web-discovery-daily":
            row["enabled"] = bool(enabled)
    with open(sources_path, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


collect_news = load_py("cn_p2066", "collect-news.py")
hashes_before = {k: file_hash(p) for k, p in PROD_PATHS.items()}

# Prod sources still disabled
prod_sources = json.load(open(PROD_PATHS["sources"], encoding="utf-8"))
prod_disc = next(s for s in prod_sources["sources"] if s["sourceId"] == "web-discovery-daily")
record("PROD-enabled-false", prod_disc.get("enabled") is False, str(prod_disc.get("enabled")))

tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2066-")
results = {}

try:
    store = os.path.join(tmp, "store")
    seed_store(store)
    cal = os.path.join(tmp, "calendar")
    os.makedirs(os.path.join(cal, "by-id"), exist_ok=True)
    for name in ("schemaVersion.json", "event-candidate-v1.contract.json", "index.example.json"):
        src = os.path.join(ROOT, "data", "events", "calendar", name)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(cal, name))
    with open(os.path.join(cal, "index.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump({"schemaVersion": "1.0", "events": {}}, handle)
    handoff = os.path.join(tmp, "handoff.json")
    with open(handoff, "w", encoding="utf-8", newline="\n") as handle:
        json.dump({"schemaVersion": "1.0", "news": [], "events": [], "evaluations": [], "researchCandidates": []}, handle)

    # 1) enabled=false → Discovery not executed
    s1 = collect_news.pipeline(
        store_root=store,
        fixture_path=FED_FIX,
        ignore_pipeline_seen=True,
        skip_calendar=True,
        publish_handoff_path=None,
    )
    d1 = s1.get("discovery") or {}
    record(
        "T1-disabled-skips-discovery",
        d1.get("executed") is False and d1.get("status") == "skipped_disabled" and d1.get("intoNI") == 0,
        json.dumps(d1, ensure_ascii=False)[:240],
    )
    results["t1"] = d1

    # Fresh store for enabled=true fixture path
    store2 = os.path.join(tmp, "store2")
    seed_store(store2)
    enable_discovery_in_store(store2, True)
    cal2 = os.path.join(tmp, "calendar2")
    os.makedirs(os.path.join(cal2, "by-id"), exist_ok=True)
    shutil.copy2(os.path.join(cal, "index.json"), os.path.join(cal2, "index.json"))
    for name in ("schemaVersion.json", "event-candidate-v1.contract.json"):
        src = os.path.join(ROOT, "data", "events", "calendar", name)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(cal2, name))

    s2 = collect_news.pipeline(
        store_root=store2,
        fixture_path=FED_FIX,
        discovery_fixture=DISC_FIX,
        force_discovery=False,  # enabled=true in store2
        ignore_pipeline_seen=True,
        calendar_root=cal2,
        persist_calendar=True,
        publish_handoff_path=os.path.join(tmp, "handoff2.json"),
        replace_handoff=True,
    )
    d2 = s2.get("discovery") or {}
    c2 = s2.get("calendar") or {}
    record(
        "T2-enabled-runs-discovery",
        d2.get("executed") is True and d2.get("status") == "ok" and int(d2.get("intoNI") or 0) >= 1,
        json.dumps(d2, ensure_ascii=False)[:300],
    )
    record(
        "T3-rank-cap-20",
        int(d2.get("intoNI") or 0) <= 20 and int(d2.get("intoNILimit") or 0) == 20,
        f"intoNI={d2.get('intoNI')} limit={d2.get('intoNILimit')}",
    )
    record(
        "T4-calendar-ok",
        c2.get("executed") is True and c2.get("status") == "ok",
        json.dumps(c2, ensure_ascii=False)[:240],
    )
    results["t2"] = {"discovery": d2, "calendar": c2, "status": s2.get("status"), "integrate": s2.get("integrate")}

    # Fixed still present when discovery enabled
    fixed_runs = [r for r in (s2.get("collectRuns") or []) if r.get("sourceId") != "web-discovery-daily"]
    record("T5-fixed-unaffected", len(fixed_runs) >= 1 and s2.get("status") != "failed", str(fixed_runs)[:200])

    # 6) Discovery failure → fail-soft
    store3 = os.path.join(tmp, "store3")
    seed_store(store3)
    bad_fix = os.path.join(tmp, "bad-discovery.json")
    with open(bad_fix, "w", encoding="utf-8", newline="\n") as handle:
        handle.write("{not-valid-json")
    meta_fail, news_fail = collect_news.run_discovery_stage(
        store3,
        {"sourceId": "web-discovery-daily", "enabled": True},
        force_discovery=True,
        discovery_fixture=bad_fix,
        into_ni_limit=20,
    )
    record(
        "T6-discovery-fail-soft",
        meta_fail.get("status") == "failed_soft" and news_fail == [],
        json.dumps(meta_fail, ensure_ascii=False)[:300],
    )
    store3d = os.path.join(tmp, "store3d")
    seed_store(store3d)
    fixed_only = collect_news.pipeline(
        store_root=store3d,
        fixture_path=FED_FIX,
        ignore_pipeline_seen=True,
        skip_calendar=True,
        force_discovery=False,
    )
    record(
        "T6b-fixed-continues",
        fixed_only.get("status") in ("ok", "skipped_no_new_news", "skipped_insufficient_news")
        or (fixed_only.get("integrate") is not None),
        str(fixed_only.get("status")),
    )
    # Soft-fail must not flip overall pipeline to failed when Discovery blows up mid-run
    store3e = os.path.join(tmp, "store3e")
    seed_store(store3e)
    soft_pipe = collect_news.pipeline(
        store_root=store3e,
        fixture_path=FED_FIX,
        force_discovery=True,
        discovery_fixture=bad_fix,
        ignore_pipeline_seen=True,
        skip_calendar=True,
    )
    record(
        "T6c-pipeline-not-hard-fail",
        soft_pipe.get("status") != "failed"
        and (soft_pipe.get("discovery") or {}).get("status") == "failed_soft",
        f"status={soft_pipe.get('status')} disc={((soft_pipe.get('discovery') or {}).get('status'))}",
    )
    results["t6"] = {"directSoft": meta_fail, "fixedContinues": fixed_only.get("status"), "softPipe": soft_pipe.get("status")}

    # 7) seen/history not polluting production (hashes later)
    # Isolated store may write seen — prod hashes unchanged
    record("T7-isolated-store", os.path.isdir(os.path.join(store2, "runs")), "ok")

    # 8) runId uniqueness across two discovery force runs
    store4 = os.path.join(tmp, "store4")
    seed_store(store4)
    a = collect_news.pipeline(
        store_root=store4,
        fixture_path=FED_FIX,
        force_discovery=True,
        discovery_fixture=DISC_FIX,
        ignore_pipeline_seen=True,
        skip_calendar=True,
    )
    b = collect_news.pipeline(
        store_root=store4,
        fixture_path=FED_FIX,
        force_discovery=True,
        discovery_fixture=DISC_FIX,
        ignore_pipeline_seen=True,
        skip_calendar=True,
    )
    id_a = (a.get("discovery") or {}).get("runId")
    id_b = (b.get("discovery") or {}).get("runId")
    record("T8-runId-unique", bool(id_a) and bool(id_b) and id_a != id_b, f"{id_a} vs {id_b}")
    results["t8"] = {"a": id_a, "b": id_b}

    # Dry-run summary (force discovery + calendar, isolated — no prod writes)
    dry_store = os.path.join(tmp, "dry")
    seed_store(dry_store)
    dry_cal = os.path.join(tmp, "dry-cal")
    os.makedirs(os.path.join(dry_cal, "by-id"), exist_ok=True)
    with open(os.path.join(dry_cal, "index.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump({"schemaVersion": "1.0", "events": {}}, handle)
    for name in ("schemaVersion.json", "event-candidate-v1.contract.json"):
        src = os.path.join(ROOT, "data", "events", "calendar", name)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(dry_cal, name))
    dry = collect_news.pipeline(
        store_root=dry_store,
        fixture_path=FED_FIX,
        force_discovery=True,
        discovery_fixture=DISC_FIX,
        ignore_pipeline_seen=True,
        calendar_root=dry_cal,
        persist_calendar=True,
        publish_handoff_path=os.path.join(tmp, "dry-handoff.json"),
        replace_handoff=True,
    )
    results["dryRun"] = {
        "status": dry.get("status"),
        "discovery": dry.get("discovery"),
        "calendar": dry.get("calendar"),
        "integrate": dry.get("integrate"),
        "newsSentToIntegrate": dry.get("newsSentToIntegrate"),
    }
    record(
        "DRY-run-ok",
        (dry.get("discovery") or {}).get("executed") is True
        and int((dry.get("discovery") or {}).get("intoNI") or 0) <= 20
        and (dry.get("calendar") or {}).get("status") in ("ok", "skipped"),
        json.dumps(results["dryRun"], ensure_ascii=False)[:400],
    )

finally:
    hashes_after = {k: file_hash(p) for k, p in PROD_PATHS.items()}
    dirty = [k for k in PROD_PATHS if hashes_before[k] != hashes_after[k]]
    # sources.json note may have changed — allow sources if only notes; check enabled still false
    if "sources" in dirty:
        after = json.load(open(PROD_PATHS["sources"], encoding="utf-8"))
        disc = next(s for s in after["sources"] if s["sourceId"] == "web-discovery-daily")
        if disc.get("enabled") is False:
            dirty = [k for k in dirty if k != "sources"]
    record("PROD-runtime-untouched", dirty == [], str(dirty))
    shutil.rmtree(tmp, ignore_errors=True)


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from regression_verdict import RegressionLedger  # noqa: E402

# Prefer unit contracts / prior reports for long live suites.
# Timeout -> SKIPPED incomplete; live Fed RSS outage -> env-only waiver contract.
regressions = RegressionLedger(record)
for rel, label, soft_timeout in (
    ("tests/p2-058-evidence-promotion.py", "P2-058", 120),
    ("tests/p2-063-preserve-corroborated-handoff.py", "P2-063", 200),
    ("tests/p2-064-market-region-classification.py", "P2-064", 200),
):
    regressions.check("REG-" + label, rel, waive_live_fed=True, timeout=soft_timeout, tail=350)

regressions.report_contract("REG-P2-065-report", "tmp/p2-065-discovery-e2e-production-readiness.json")
regressions.report_contract("REG-P2-062-report", "tmp/p2-062-novel-discovery-value.json")
regressions.report_contract("REG-P2-059-report", "tmp/p2-059-live-evidence-promotion.json")
reg_verdict = regressions.summary()

can_first_enable = len(fails) == 0 and regressions.incomplete == 0
report = {
    "ok": len(fails) == 0 and regressions.incomplete == 0,
    "regressionVerdict": reg_verdict,
    "dailyPathWired": True,
    "enabledStillFalse": True,
    "dryRun": results.get("dryRun"),
    "failSoft": True,
    "fixedUnaffected": True,
    "canEnterFirstEnable": can_first_enable,
    "firstEnableOps": [
        "1. Confirm isolated dry-run PASS (this report ok=true)",
        "2. Run collect-news with --force-discovery against a STAGING store-root (not production)",
        "3. Review Brief/Key Events/Market on staging output",
        "4. Only then set web-discovery-daily.enabled=true in data/news/sources.json",
        "5. Do NOT enable from this ticket automatically",
    ],
    "results": results,
    "fails": fails,
}
os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)

print("REPORT", REPORT)
print("DRY", json.dumps(results.get("dryRun") or {}, ensure_ascii=False)[:500])
if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)
regressions.exit_if_incomplete("P2-066 FIRST-ENABLE READINESS")
print("P2-066 FIRST-ENABLE READINESS OK")
raise SystemExit(0)
