# P2-048 — Discovery → existing NI safe integration.
# Does not enable production Daily Discovery mass runs.
# Does not modify fixed adapters or Today/Meaning Gate logic.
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


gate = load_py("discovery_safety_gate", "discovery-safety-gate.py")
integrate_mod = load_py("integrate_news_event_evaluation", "integrate-news-event-evaluation.py")
evaluate_mod = load_py("evaluate_news_intelligence", "evaluate-news-intelligence.py")
generate = load_py("generate_morning_brief", "generate-morning-brief.py")
discovery = load_py("collect_web_discovery", "collect-web-discovery.py")


def discovery_news(**overrides):
    row = {
        "source": "Example Finance Wire",
        "title": "Bank of Japan raises policy rate to 1.25%",
        "publishedTime": "2026-09-18T03:00:00Z",
        "url": "https://www.example-finance.com/boj-rate-decision-2026-09-18",
        "summary": "The Bank of Japan hiked its benchmark rate by 25bps to 1.25%.",
        "subject": "central_banks",
        "eventRef": None,
        "id": "https://www.example-finance.com/boj-rate-decision-2026-09-18",
        "sourceId": "web-discovery-daily",
        "provenance": "discovery",
        "factConfidence": "unverified",
    }
    row.update(overrides)
    return row


def official_news(**overrides):
    row = {
        "source": "Federal Reserve Press RSS",
        "title": "Federal Reserve issues FOMC statement",
        "publishedTime": "2026-09-16T18:00:00Z",
        "url": "https://www.federalreserve.gov/newsevents/pressreleases/monetary20260916a.htm",
        "summary": "Federal Reserve issues FOMC statement",
        "subject": "Federal Reserve / FOMC",
        "eventRef": None,
        "id": "https://www.federalreserve.gov/newsevents/pressreleases/monetary20260916a.htm",
        "sourceId": "fed-press-rss",
    }
    row.update(overrides)
    return row


def second_discovery(**overrides):
    row = discovery_news(
        title="Yen slides after BOJ decision",
        url="https://www.fx-daily.com/yen-after-boj",
        id="https://www.fx-daily.com/yen-after-boj",
        summary="USD/JPY jumped after the Bank of Japan rate hike.",
        source="FX Daily",
        subject="fx",
    )
    row.update(overrides)
    return row


# --- 1/2/3 Discovery News Object + provenance preserved through link/integrate ---
payload = {"news": [discovery_news(), second_discovery()]}
result = integrate_mod.integrate(payload)
news_out = result.get("news") or []
record("T1-discovery-to-news-object", len(news_out) >= 2, str(len(news_out)))
record(
    "T2-provenance-preserved",
    all(str(row.get("provenance") or "") == "discovery" for row in news_out),
    str([row.get("provenance") for row in news_out]),
)
record(
    "T3-factConfidence-preserved",
    all(str(row.get("factConfidence") or "") == "unverified" for row in news_out),
    str([row.get("factConfidence") for row in news_out]),
)

# --- 4/5 Discovery evaluation: unverified must not remain FACT ---
evals = result.get("evaluations") or []
record("T4-discovery-evaluation-present", len(evals) >= 1, str(len(evals)))
fact_claims = []
for ev in evals:
    status = ((ev.get("impact") or {}).get("evidenceStatus") or {})
    for claim in status.get("FACT") or []:
        if isinstance(claim, dict):
            fact_claims.append(str(claim.get("claim") or ""))
        else:
            fact_claims.append(str(claim))
    wc = ev.get("whatChanged") or {}
    for claim in wc.get("FACT") or []:
        fact_claims.append(str(claim))
record(
    "T5-unverified-not-direct-fact",
    all(ev.get("discoveryOnly") is True for ev in evals)
    and all(not c or c.startswith("Discovery unverified") for c in fact_claims)
    and all(
        not ((ev.get("impact") or {}).get("evidenceStatus") or {}).get("FACT")
        for ev in evals
    ),
    str({"facts": fact_claims, "discoveryOnly": [e.get("discoveryOnly") for e in evals]}),
)

# --- 6/7 Discovery + official same URL: official priority ---
dup_official = official_news(
    title="Bank of Japan raises policy rate to 1.25%",
    url="https://www.example-finance.com/boj-rate-decision-2026-09-18",
    id="https://www.example-finance.com/boj-rate-decision-2026-09-18",
    summary="Official-style coverage of the same URL as discovery.",
    sourceId="fed-press-rss",
    source="Federal Reserve Press RSS",
)
# Need 2+ after gate: official (wins URL) + second discovery
mixed = integrate_mod.integrate({"news": [discovery_news(), dup_official, second_discovery()]})
mixed_news = mixed.get("news") or []
mixed_urls = [row.get("url") for row in mixed_news]
mixed_by_url = {row.get("url"): row for row in mixed_news}
winner = mixed_by_url.get("https://www.example-finance.com/boj-rate-decision-2026-09-18") or {}
record(
    "T6-discovery-official-dedup",
    mixed_urls.count("https://www.example-finance.com/boj-rate-decision-2026-09-18") == 1,
    str(mixed_urls),
)
record(
    "T7-official-source-priority",
    str(winner.get("provenance") or "") != "discovery"
    and str(winner.get("sourceId") or "") == "fed-press-rss",
    str(winner),
)

# --- 8 Discovery does not enter Today / Brief packets ---
tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2048-")
try:
    # Seed evidence + handoff with discovery-only evaluation
    run_id = "run-20260918T000000Z"
    run_dir = os.path.join(tmp, "data", "evidence", "runs", run_id)
    os.makedirs(os.path.join(run_dir, "normalized"), exist_ok=True)
    evidence_rows = [
        {"instrument": "US10Y", "value": 5.0, "unit": "percent", "asOf": "2026-09-16",
         "asOfKind": "close", "sourceId": "fred-dgs10", "status": "ok", "changeDoD": 0.01},
        {"instrument": "SOX", "value": 11200.0, "unit": "index", "asOf": "2026-09-16",
         "asOfKind": "close", "sourceId": "us-index-sox", "status": "ok", "changeDoD": 10.0},
        {"instrument": "Nasdaq", "value": 26000.0, "unit": "index", "asOf": "2026-09-16",
         "asOfKind": "close", "sourceId": "us-index-nasdaq", "status": "ok", "changeDoD": -1.0},
        {"instrument": "SPX", "value": 7500.0, "unit": "index", "asOf": "2026-09-16",
         "asOfKind": "close", "sourceId": "us-index-spx", "status": "ok", "changeDoD": -1.0},
        {"instrument": "DJI", "value": 51000.0, "unit": "index", "asOf": "2026-09-16",
         "asOfKind": "close", "sourceId": "us-index-dji", "status": "ok", "changeDoD": -1.0},
        {"instrument": "US30Y", "value": 5.3, "unit": "percent", "asOf": "2026-09-16",
         "asOfKind": "close", "sourceId": "fred-dgs30", "status": "ok", "changeDoD": 0.0},
        {"instrument": "TAIEX", "value": 46000.0, "unit": "index", "asOf": "2026-09-16",
         "asOfKind": "close", "sourceId": "twse-taiex", "status": "ok", "changeDoD": 10.0},
        {"instrument": "VIX", "value": 17.0, "unit": "index", "asOf": "2026-09-16",
         "asOfKind": "close", "sourceId": "fred-vix", "status": "ok", "changeDoD": 0.1},
    ]
    with open(os.path.join(run_dir, "run.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump({
            "runId": run_id,
            "capturedAt": "2026-09-18T00:00:00Z",
            "expectedAsOf": "2026-09-18",
            "writesBrief": False,
            "statuses": {row["instrument"]: "ok" for row in evidence_rows},
        }, handle)
    for row in evidence_rows:
        with open(os.path.join(run_dir, "normalized", row["instrument"] + ".json"), "w", encoding="utf-8", newline="\n") as handle:
            json.dump(row, handle)
        hist = os.path.join(tmp, "data", "evidence", "history", row["instrument"])
        os.makedirs(hist, exist_ok=True)
        with open(os.path.join(hist, row["asOf"] + ".json"), "w", encoding="utf-8", newline="\n") as handle:
            json.dump(row, handle)

    disc_a = discovery_news()
    # Unrelated second Discovery (not same BOJ claim) so the pair stays unverified
    # discoveryOnly — P2-058 allows corroborated Discovery into Market, which would
    # otherwise make two same-claim BOJ rows fail this pre-promotion assertion.
    disc_b = second_discovery(
        title="Oil prices slip after unexpected inventory build",
        url="https://www.fx-daily.com/oil-inventory-p2048",
        id="https://www.fx-daily.com/oil-inventory-p2048",
        summary="Crude inventories rose more than forecast, pressuring oil prices.",
        source="FX Daily",
        subject="oil",
    )
    integ = integrate_mod.integrate({"news": [disc_a, disc_b]})
    handoff_path = os.path.join(tmp, "data", "research-candidates-handoff.json")
    os.makedirs(os.path.dirname(handoff_path), exist_ok=True)
    with open(handoff_path, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(integ, handle)
    with open(os.path.join(tmp, "data", "morning-brief.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump({
            "date": "2026-09-17", "executiveSummary": "seed", "macroDecisionLens": [],
            "marketTemperature": {}, "globalMarketAndNews": {"summary": "", "items": []},
            "taiwanMarketAndNews": {"summary": "", "items": []}, "aiIndustryHighlights": [],
            "upcomingEvents": [], "today3Things": [], "opportunityRadar": [],
            "opportunityRadarException": False,
        }, handle)

    packets = generate._collect_event_packets(tmp, "2026-09-18")
    today = generate.collect_today_candidate_events(tmp, "2026-09-18")
    market = generate.collect_market_section_events(tmp, "2026-09-18")
    brief = generate.build_brief(tmp, generate.load_evidence(tmp), {})
    brief.pop("_selection", None)
    today_blob = json.dumps(brief.get("today3Things") or [], ensure_ascii=False)
    gl_items = (brief.get("globalMarketAndNews") or {}).get("items") or []
    record(
        "T8-discovery-not-direct-today",
        packets == []
        and today == []
        and "example-finance.com/boj" not in today_blob
        and "Bank of Japan raises policy rate" not in today_blob,
        str({"packets": len(packets), "today": len(today), "blob": today_blob[:200]}),
    )
    record(
        "T8b-discovery-not-direct-brief-events",
        market == []
        and not any("boj" in str(i.get("eventRef") or "").lower() for i in gl_items)
        and not any("Bank of Japan raises" in str(i.get("title") or "") for i in gl_items),
        str({"market": len(market), "globalItems": len(gl_items)}),
    )

    # --- 9 Discovery does not create Decision / eligible candidate ---
    cands = integ.get("researchCandidates") or []
    record(
        "T9-discovery-no-decision-or-eligible-candidate",
        cands == []
        and all((ev.get("researchCandidate") or {}).get("eligible") is not True for ev in (integ.get("evaluations") or [])),
        str(cands),
    )
finally:
    shutil.rmtree(tmp, ignore_errors=True)

# --- Safety gate unit checks ---
bad = discovery_news(provenance="official", factConfidence="verified")
gated = gate.gate_news_for_ni([bad, second_discovery(), official_news()])
record(
    "T-gate-rejects-bad-discovery-markers",
    any(row.get("reason") == "missing_provenance_discovery" for row in gated.get("rejected") or []),
    str(gated.get("rejected")),
)

# Direct evaluate demotion
ev = evaluate_mod.evaluate(discovery_news())
wc = ev.get("whatChanged") or {}
imp = (ev.get("impact") or {}).get("evidenceStatus") or {}
record(
    "T-evaluate-discovery-demotes-fact",
    not (wc.get("FACT") or [])
    and not (imp.get("FACT") or [])
    and (ev.get("researchCandidate") or {}).get("eligible") is not True,
    str({"wcFACT": wc.get("FACT"), "impFACT": imp.get("FACT"), "cand": ev.get("researchCandidate")}),
)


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
    return proc.returncode, ((proc.stdout or "") + (proc.stderr or ""))[-600:]


if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)

# --- 10/11/12/13 regressions ---
for rel, name in (
    ("tests/p2-047-web-discovery.py", "R-p2-047"),
    ("tests/p2-041-executive-selection.py", "R-p2-041"),
    ("tests/p2-023-brief-interpretation.py", "R-p2-023"),
    ("tests/p2-040-reader-first.py", "R-p2-040"),
):
    code, out = run_py(rel)
    record(name, code == 0, out)

# Existing NI fixture regression (p2-005 Case A) without production-file-guard wrapper.
case_a = os.path.join(ROOT, "tests", "fixtures", "p2-005-case-a-nvidia-same-event.json")
with open(case_a, encoding="utf-8") as handle:
    fixture_a = json.load(handle)
try:
    integ_a = integrate_mod.integrate(fixture_a)
    record(
        "R-p2-005-case-a-integrate",
        len(integ_a.get("evaluations") or []) >= 1
        and len(integ_a.get("researchCandidates") or []) >= 1
        and all(not ev.get("discoveryOnly") for ev in (integ_a.get("evaluations") or [])),
        str({
            "evals": len(integ_a.get("evaluations") or []),
            "cands": len(integ_a.get("researchCandidates") or []),
        }),
    )
except SystemExit as exc:
    record("R-p2-005-case-a-integrate", False, str(exc))

# Research queue file must not be written by integrate
queue_before = None
queue_path = os.path.join(ROOT, "data", "research-queue.json")
if os.path.isfile(queue_path):
    queue_before = open(queue_path, encoding="utf-8").read()
_ = integrate_mod.integrate({"news": [discovery_news(), second_discovery()]})
queue_after = open(queue_path, encoding="utf-8").read() if os.path.isfile(queue_path) else None
record(
    "R-research-queue-untouched",
    queue_before == queue_after,
    "research-queue.json changed by integrate",
)

# Fixed adapter script unchanged by discovery coupling
fed = open(os.path.join(ROOT, "scripts", "collect-fed-press-rss.py"), encoding="utf-8").read()
record("R-fixed-adapter-untouched", "discovery" not in fed.lower() or "Discovery" not in fed, "fed adapter mentions discovery")

if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)
print("P2-048 DISCOVERY NI SAFE INTEGRATION OK")
raise SystemExit(0)
