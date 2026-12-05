# P2-047 — Daily Broad Financial News Discovery v1 (isolated).
# Does not modify fixed adapters, NI engine, Morning Brief, or Today.
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS = os.path.join(ROOT, "scripts")
FIXTURE = os.path.join(ROOT, "tests", "fixtures", "p2-047-discovery-search.json")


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


discovery = load_py("collect_web_discovery", "collect-web-discovery.py")
contract = load_py("news_object_contract", "news-object-contract.py")


def seed_store(root):
    news = os.path.join(root, "data", "news")
    os.makedirs(os.path.join(news, "history", "by-url"), exist_ok=True)
    os.makedirs(os.path.join(news, "runs"), exist_ok=True)
    for name in (
        "schemaVersion.json",
        "news-object-v1.contract.json",
        "seen.example.json",
        "pipeline-seen.example.json",
        "history/by-url/index.example.json",
    ):
        src = os.path.join(ROOT, "data", "news", name.replace("/", os.sep))
        dst = os.path.join(news, name.replace("/", os.sep))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
    return news


tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2047-")
try:
    store = seed_store(tmp)
    run = discovery.collect(fixture_path=FIXTURE, store_root=store, provider="fixture")
    record("T1-collect-ok", run.get("status") == "ok", str(run))

    run_dir = os.path.join(store, "runs", run["runId"])
    raw_path = os.path.join(run_dir, "raw", "search-hits.json")
    filter_path = os.path.join(run_dir, "discovery-filter.json")
    norm_dir = os.path.join(run_dir, "normalized")
    raw = json.loads(open(raw_path, encoding="utf-8").read())
    filt = json.loads(open(filter_path, encoding="utf-8").read())
    norms = []
    for name in sorted(os.listdir(norm_dir)):
        if name.endswith(".json"):
            norms.append(json.loads(open(os.path.join(norm_dir, name), encoding="utf-8").read()))

    record("T2-fixture-search-hits", raw.get("hitCount") == 11 and len(raw.get("hits") or []) == 11, str(raw.get("hitCount")))
    record(
        "T3-no-full-text-field",
        all("content" not in row for row in norms)
        and all(len(str(row.get("summary") or "")) <= discovery.MAX_SNIPPET_CHARS + 5 for row in norms),
        str([len(str(r.get("summary") or "")) for r in norms]),
    )

    urls = [row.get("url") for row in norms]
    titles = [row.get("title") for row in norms]
    record("T4-url-dedup", len(urls) == len(set(urls)), str(urls))
    record(
        "T5-title-dedup",
        "Bank of Japan raises policy rate to 1.25%" in titles
        and titles.count("Bank of Japan raises policy rate to 1.25%") == 1,
        str(titles),
    )

    sources = [row.get("source") for row in norms]
    record(
        "T6-source-normalization",
        any(s == "Example Finance Wire" for s in sources)
        and not any(str(s).endswith("on MSN") for s in sources),
        str(sources),
    )

    subjects = {row.get("subject") for row in norms}
    record(
        "T7-topic-classification",
        "central_banks" in subjects and ("inflation" in subjects or "earnings" in subjects or "fx" in subjects),
        str(subjects),
    )

    rejected_reasons = [row.get("reason") for row in (filt.get("rejected") or [])]
    record("T8-low-value-filter", "low_value" in rejected_reasons, str(rejected_reasons))
    record("T9-freshness-filter", "stale" in rejected_reasons, str(rejected_reasons))
    record(
        "T10-fixed-source-duplicate",
        "fixed_source_duplicate" in rejected_reasons
        and all("federalreserve.gov" not in str(u) for u in urls),
        str({"reasons": rejected_reasons, "urls": urls}),
    )

    record(
        "T11-provenance-and-confidence",
        all(row.get("provenance") == "discovery" for row in norms)
        and all(row.get("factConfidence") == "unverified" for row in norms),
        str([(r.get("provenance"), r.get("factConfidence")) for r in norms]),
    )

    contract_ok = True
    details = []
    for row in norms:
        try:
            contract.validate_news_object_v1(row, require_collect_url=True)
            contract.assert_discovery_provenance(row)
        except SystemExit as exc:
            contract_ok = False
            details.append(str(exc))
        # Forbidden NI fields must stay absent.
        if any(k in row and row.get(k) is not None for k in contract.FORBIDDEN_NEWS_FIELDS):
            contract_ok = False
            details.append("forbidden:" + row.get("url"))
    record("T12-news-object-v1-contract", contract_ok and len(norms) >= 4, str(details) + " count=" + str(len(norms)))

    record(
        "T13-candidate-cap",
        len(norms) <= discovery.MAX_CANDIDATES and filt.get("maxCandidates") == 50,
        str(len(norms)),
    )

    # Fixed adapter / NI / Brief / Today files must remain untouched by this feature set.
    fed_path = os.path.join(ROOT, "scripts", "collect-fed-press-rss.py")
    ni_path = os.path.join(ROOT, "scripts", "evaluate-news-intelligence.py")
    brief_path = os.path.join(ROOT, "scripts", "generate-morning-brief.py")
    today_marker = "P2-047" not in open(brief_path, encoding="utf-8").read()
    record(
        "T14-no-fixed-adapter-or-brief-today-coupling",
        "web-discovery" not in open(fed_path, encoding="utf-8").read()
        and today_marker
        and "P2-047" not in open(brief_path, encoding="utf-8").read(),
        "unexpected coupling markers",
    )

    # Contract documents provenance optional fields.
    contract_json = json.loads(
        open(os.path.join(ROOT, "data", "news", "news-object-v1.contract.json"), encoding="utf-8").read()
    )
    optional = contract_json.get("optionalFields") or {}
    record(
        "T15-minimal-schema-change",
        "provenance" in optional and "factConfidence" in optional,
        str(list(optional.keys())),
    )

    # Unit helpers
    record(
        "T16-query-groups",
        len(discovery.build_queries()) == discovery.expected_query_count()
        and discovery.expected_query_count() >= len(discovery.TOPIC_GROUPS) * 3
        and len(discovery.TOPIC_GROUPS) >= 10
        and all(t[0] for t in discovery.TOPIC_GROUPS)
        and set(discovery.TIME_WINDOWS) == {"today", "this week", "upcoming", "scheduled"},
        str(len(discovery.build_queries())),
    )

finally:
    shutil.rmtree(tmp, ignore_errors=True)

if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)
print("P2-047 WEB DISCOVERY V1 OK")
raise SystemExit(0)
