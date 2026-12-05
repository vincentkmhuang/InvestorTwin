#!/usr/bin/env python3
# News Collect Foundation v1 — thin Collect → Integrate pipeline.
# Runs enabled Collect adapters, then feeds THIS RUN's new News Objects into
# existing integrate-news-event-evaluation.integrate() (optional publish_handoff).
# P2-066: Daily Discovery stage (rank_discovery_for_ni=20) + Future Event Discovery
# are wired here, gated by web-discovery-daily.enabled (default false). Discovery
# failures are fail-soft so Fixed Sources → Brief still complete.
# Does NOT reimplement evaluate/link/integrate/handoff. Does NOT write Brief/Evidence.
from __future__ import annotations

import importlib.util
import json
import os
import sys
from datetime import datetime, timezone

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_STORE_ROOT = os.path.join(REPO_ROOT, "data", "news")
DEFAULT_CALENDAR_ROOT = os.path.join(REPO_ROOT, "data", "events", "calendar")
SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
DISCOVERY_SOURCE_ID = "web-discovery-daily"
MAX_DISCOVERY_INTO_NI = 20


def utc_now_iso():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def load_module(filename, name):
    path = os.path.join(SCRIPTS_DIR, filename)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_json(path, default=None):
    if not os.path.isfile(path):
        return default
    # utf-8-sig tolerates PowerShell/Windows BOM when writing test fixtures.
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def write_json(path, obj):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write("\n")


def load_all_sources(store_root):
    path = os.path.join(store_root, "sources.json")
    if not os.path.isfile(path):
        path = os.path.join(DEFAULT_STORE_ROOT, "sources.json")
    data = read_json(path, {"sources": []})
    return [row for row in (data.get("sources") or []) if row]


def load_sources(store_root):
    """Enabled Fixed Sources only (excludes Discovery — handled separately)."""
    sources = []
    for row in load_all_sources(store_root):
        if row.get("enabled") is not True:
            continue
        if str(row.get("sourceId") or "") == DISCOVERY_SOURCE_ID:
            continue
        sources.append(row)
    return sources


def load_discovery_registry(store_root):
    for row in load_all_sources(store_root):
        if str(row.get("sourceId") or "") == DISCOVERY_SOURCE_ID:
            return row
    return {
        "sourceId": DISCOVERY_SOURCE_ID,
        "enabled": False,
        "adapter": "collect-web-discovery.py",
    }


def ensure_pipeline_seen(store_root):
    path = os.path.join(store_root, "pipeline-seen.json")
    if not os.path.isfile(path):
        example = os.path.join(store_root, "pipeline-seen.example.json")
        if not os.path.isfile(example):
            example = os.path.join(DEFAULT_STORE_ROOT, "pipeline-seen.example.json")
        seed = read_json(example, {"schemaVersion": "1.0", "byUrl": {}})
        write_json(path, seed)
    return path


def load_normalized_news(run_dir):
    norm_dir = os.path.join(run_dir, "normalized")
    if not os.path.isdir(norm_dir):
        return []
    rows = []
    for name in sorted(os.listdir(norm_dir)):
        if not name.endswith(".json"):
            continue
        path = os.path.join(norm_dir, name)
        item = read_json(path)
        if isinstance(item, dict):
            rows.append(item)
    return rows


def news_url(item):
    return str((item or {}).get("url") or (item or {}).get("id") or "").strip()


def filter_new_for_pipeline(news_list, pipeline_seen):
    by_url = pipeline_seen.get("byUrl") if isinstance(pipeline_seen.get("byUrl"), dict) else {}
    fresh = []
    skipped = []
    for item in news_list:
        url = news_url(item)
        if not url:
            skipped.append({"reason": "missing_url", "title": (item or {}).get("title")})
            continue
        if url in by_url:
            skipped.append({"reason": "pipeline_seen", "url": url})
            continue
        fresh.append(item)
    return fresh, skipped


def mark_pipeline_seen(pipeline_seen, news_list, run_id, when):
    by_url = pipeline_seen.setdefault("byUrl", {})
    for item in news_list:
        url = news_url(item)
        if not url:
            continue
        prev = by_url.get(url) or {"firstSeenAt": when}
        prev["lastSeenAt"] = when
        prev["lastPipelineRunId"] = run_id
        prev["newsId"] = item.get("id") or url
        by_url[url] = prev
    return pipeline_seen


def strip_collect_meta_for_integrate(news_list):
    """Pass core News Object fields; leave evaluation fields absent."""
    keep_keys = (
        "id", "source", "sourceId", "title", "publishedTime", "published", "url",
        "summary", "content", "subject", "eventRef",
        "provenance", "factConfidence",
    )
    out = []
    for item in news_list:
        row = {}
        for key in keep_keys:
            if key in item:
                row[key] = item.get(key)
        out.append(row)
    return out


ADAPTER_BY_SOURCE = {
    "cna-finance-rss": ("collect-cna-finance-rss.py", "collect_cna_finance_rss"),
    "fsc-press-rss": ("collect-fsc-press-rss.py", "collect_fsc_press_rss"),
    "twse-news-openapi": ("collect-twse-news-openapi.py", "collect_twse_news_openapi"),
    "mops-material-openapi": ("collect-mops-material-openapi.py", "collect_mops_material_openapi"),
    "fed-press-rss": ("collect-fed-press-rss.py", "collect_fed_press_rss"),
    "nvidia-newsroom-rss": ("collect-nvidia-newsroom-rss.py", "collect_nvidia_newsroom_rss"),
    "bls-cpi-rss": ("collect-bls-cpi-rss.py", "collect_bls_cpi_rss"),
    "bls-empsit-rss": ("collect-bls-empsit-rss.py", "collect_bls_empsit_rss"),
    "eia-today-energy-rss": ("collect-eia-today-energy-rss.py", "collect_eia_today_energy_rss"),
    "eia-press-rss": ("collect-eia-press-rss.py", "collect_eia_press_rss"),
    "web-discovery-daily": ("collect-web-discovery.py", "collect_web_discovery"),
}


def fixture_applies_to_source(source_id, fixture_path):
    """Fixture files are adapter-specific; do not cross-feed CNA/FSC/TWSE/MOPS/Fed/NVIDIA/BLS/EIA fixtures."""
    if not fixture_path:
        return True
    name = os.path.basename(str(fixture_path)).lower()
    if "mops" in name:
        return source_id == "mops-material-openapi"
    if "twse" in name:
        return source_id == "twse-news-openapi"
    if "fsc" in name:
        return source_id == "fsc-press-rss"
    if "nvidia" in name:
        return source_id == "nvidia-newsroom-rss"
    if "empsit" in name or "bls-empsit" in name:
        return source_id == "bls-empsit-rss"
    if "bls-cpi" in name or ("bls" in name and "cpi" in name):
        return source_id == "bls-cpi-rss"
    if "discovery" in name or "p2-047" in name:
        return source_id == "web-discovery-daily"
    if "eia-press" in name or ("eia" in name and "press" in name):
        return source_id == "eia-press-rss"
    if "eia-today" in name or "todayinenergy" in name or ("eia" in name and "today" in name):
        return source_id == "eia-today-energy-rss"
    if "fed" in name:
        return source_id == "fed-press-rss"
    if "cna" in name:
        return source_id == "cna-finance-rss"
    # Unknown fixture naming: only CNA (historical default).
    return source_id == "cna-finance-rss"


def run_source_collect(source, store_root, fixture_path=None):
    source_id = str(source.get("sourceId") or "")
    entry = ADAPTER_BY_SOURCE.get(source_id)
    if not entry:
        raise ValueError("unsupported sourceId: " + source_id)
    filename, module_name = entry
    adapter = load_module(filename, module_name)
    if source_id == DISCOVERY_SOURCE_ID:
        kwargs = {"store_root": store_root}
        if fixture_path and fixture_applies_to_source(source_id, fixture_path):
            kwargs["fixture_path"] = fixture_path
            kwargs["provider"] = "fixture"
        return adapter.collect(**kwargs)
    feed_url = source.get("feedUrl") or getattr(adapter, "DEFAULT_FEED_URL", None)
    use_fixture = fixture_path if fixture_applies_to_source(source_id, fixture_path) else None
    return adapter.collect(
        feed_url=feed_url,
        fixture_path=use_fixture,
        store_root=store_root,
    )


def run_discovery_stage(
    store_root,
    discovery_registry,
    *,
    force_discovery=False,
    discovery_fixture=None,
    into_ni_limit=MAX_DISCOVERY_INTO_NI,
):
    """
    P2-066 Discovery stage. Returns meta + ranked news (≤ into_ni_limit).
    Does not raise; caller treats failures as soft.
    """
    enabled = bool(discovery_registry.get("enabled") is True)
    meta = {
        "sourceId": DISCOVERY_SOURCE_ID,
        "enabled": enabled,
        "forceDiscovery": bool(force_discovery),
        "executed": False,
        "skipped": False,
        "status": "skipped",
        "reason": None,
        "runId": None,
        "fetchedCount": 0,
        "normalizedCount": 0,
        "intoNI": 0,
        "intoNILimit": int(into_ni_limit),
        "errors": [],
    }
    if not enabled and not force_discovery:
        meta["skipped"] = True
        meta["reason"] = "disabled"
        meta["status"] = "skipped_disabled"
        return meta, []

    meta["executed"] = True
    try:
        source = dict(discovery_registry)
        source["sourceId"] = DISCOVERY_SOURCE_ID
        collect_run = run_source_collect(
            source,
            store_root,
            fixture_path=discovery_fixture,
        )
        meta["runId"] = collect_run.get("runId")
        meta["status"] = collect_run.get("status") or "ok"
        meta["fetchedCount"] = int(collect_run.get("fetchedCount") or 0)
        meta["normalizedCount"] = int(collect_run.get("normalizedCount") or 0)
        if collect_run.get("status") == "failed":
            meta["errors"] = list(collect_run.get("errors") or []) or [{"message": "discovery collect failed"}]
            meta["status"] = "failed_soft"
            return meta, []
        run_dir = os.path.join(store_root, "runs", str(collect_run.get("runId") or ""))
        normalized = load_normalized_news(run_dir)
        discovery_mod = load_module("collect-web-discovery.py", "collect_web_discovery")
        ranked = discovery_mod.rank_discovery_for_ni(normalized, limit=into_ni_limit)
        meta["intoNI"] = len(ranked)
        meta["status"] = "ok"
        return meta, ranked
    except Exception as exc:
        meta["status"] = "failed_soft"
        meta["errors"] = [{"message": str(exc)}]
        return meta, []


def run_calendar_stage(news_list, calendar_root=None, persist=True):
    """P2-066 Future Event Discovery + P2-094 Official Schedule Intake — fail-soft."""
    meta = {
        "executed": False,
        "status": "skipped",
        "candidateCount": 0,
        "persisted": False,
        "calendarRoot": None,
        "errors": [],
        "officialSchedule": None,
    }
    calendar_root = calendar_root or DEFAULT_CALENDAR_ROOT
    meta["calendarRoot"] = str(calendar_root).replace("\\", "/")

    # P2-094: official schedule pages first (not news-inferred dates).
    try:
        official = load_module("official-schedule-intake.py", "official_schedule_intake")
        official_result = official.run_official_schedule_intake(
            calendar_root=calendar_root,
            reference_dt=datetime.now(timezone.utc),
            persist=bool(persist),
        )
        meta["officialSchedule"] = {
            "status": official_result.get("status"),
            "candidateCount": official_result.get("candidateCount"),
            "mergedCount": official_result.get("mergedCount"),
            "persisted": official_result.get("persisted"),
            "perSource": [
                {
                    "id": row.get("id"),
                    "label": row.get("label"),
                    "status": row.get("status"),
                    "futureCount": row.get("futureCount"),
                    "parsedCount": row.get("parsedCount"),
                }
                for row in (official_result.get("perSource") or [])
            ],
        }
        meta["executed"] = True
        meta["candidateCount"] = int(official_result.get("mergedCount") or 0)
        meta["persisted"] = bool(official_result.get("persisted"))
        meta["status"] = "ok"
    except Exception as exc:
        meta["officialSchedule"] = {"status": "failed_soft", "errors": [{"message": str(exc)}]}
        meta["errors"].append({"stage": "official-schedule", "message": str(exc)})

    if not news_list:
        if meta["status"] == "skipped":
            meta["reason"] = "no_news"
        return meta
    try:
        future = load_module("future-event-discovery.py", "future_event_discovery")
        meta["executed"] = True
        out = future.discover_from_news_list(
            news_list,
            calendar_root=calendar_root,
            reference_dt=datetime.now(timezone.utc),
            persist=bool(persist),
        )
        discovery_count = len(out.get("candidates") or [])
        meta["candidateCount"] = int(meta.get("candidateCount") or 0) + discovery_count
        meta["persisted"] = bool(persist) or bool(meta.get("persisted"))
        meta["status"] = "ok"
        meta["discoveryCandidateCount"] = discovery_count
        return meta
    except Exception as exc:
        meta["status"] = "failed_soft" if meta.get("status") != "ok" else "partial"
        meta["errors"].append({"stage": "future-event-discovery", "message": str(exc)})
        return meta


def pipeline(
    store_root=None,
    fixture_path=None,
    publish_handoff_path=None,
    skip_collect=False,
    run_id=None,
    replace_handoff=False,
    ignore_pipeline_seen=False,
    force_discovery=False,
    discovery_fixture=None,
    calendar_root=None,
    persist_calendar=True,
    skip_calendar=False,
    into_ni_limit=MAX_DISCOVERY_INTO_NI,
    brief_date=None,
):
    store_root = store_root or DEFAULT_STORE_ROOT
    started_at = utc_now_iso()
    errors = []
    collect_runs = []
    integrate_result = None
    status = "ok"
    pipeline_news = []
    skipped = []
    discovery_meta = None
    calendar_meta = None
    discovery_news = []
    fixed_normalized = []

    sources = load_sources(store_root)
    discovery_registry = load_discovery_registry(store_root)
    if not sources and not (force_discovery or discovery_registry.get("enabled") is True):
        status = "failed"
        errors.append({"stage": "registry", "message": "no enabled sources in sources.json"})

    collect_run = None
    collect_run_ids = []

    if status != "failed" and not skip_collect:
        for source in sources:
            source_id = str(source.get("sourceId") or "")
            if source_id not in ADAPTER_BY_SOURCE:
                errors.append({
                    "stage": "collect",
                    "message": "unsupported sourceId; skipped " + source_id,
                })
                continue
            if fixture_path and not fixture_applies_to_source(source_id, fixture_path):
                # Fixture runs target one adapter; skip other enabled sources.
                continue
            try:
                collect_run = run_source_collect(source, store_root, fixture_path=fixture_path)
                collect_run_ids.append(collect_run.get("runId"))
                collect_runs.append({
                    "sourceId": source_id,
                    "runId": collect_run.get("runId"),
                    "status": collect_run.get("status"),
                    "normalizedCount": collect_run.get("normalizedCount"),
                    "skippedSeenCount": collect_run.get("skippedSeenCount"),
                    "errorCount": collect_run.get("errorCount"),
                })
                if collect_run.get("status") == "failed":
                    status = "failed"
                    errors.append({
                        "stage": "collect",
                        "message": "collect failed",
                        "sourceId": source_id,
                        "errors": collect_run.get("errors") or [],
                    })
                else:
                    run_dir = os.path.join(store_root, "runs", str(collect_run.get("runId") or ""))
                    fixed_normalized.extend(load_normalized_news(run_dir))
            except Exception as exc:
                status = "failed"
                errors.append({"stage": "collect", "message": str(exc), "sourceId": source_id})
    elif status != "failed" and skip_collect:
        if not run_id:
            status = "failed"
            errors.append({"stage": "collect", "message": "--run-id required with --skip-collect"})
        else:
            collect_run = {"runId": run_id, "status": "reuse"}
            collect_run_ids = [run_id]
            run_dir = os.path.join(store_root, "runs", str(run_id))
            fixed_normalized.extend(load_normalized_news(run_dir))

    # P2-066 Discovery stage (enabled gate; fail-soft).
    if status != "failed":
        disc_fixture = discovery_fixture
        if not disc_fixture and fixture_path and fixture_applies_to_source(DISCOVERY_SOURCE_ID, fixture_path):
            disc_fixture = fixture_path
        discovery_meta, discovery_news = run_discovery_stage(
            store_root,
            discovery_registry,
            force_discovery=force_discovery,
            discovery_fixture=disc_fixture,
            into_ni_limit=into_ni_limit,
        )
        if discovery_meta.get("runId"):
            collect_run_ids.append(discovery_meta.get("runId"))
            collect_runs.append({
                "sourceId": DISCOVERY_SOURCE_ID,
                "runId": discovery_meta.get("runId"),
                "status": discovery_meta.get("status"),
                "normalizedCount": discovery_meta.get("normalizedCount"),
                "intoNI": discovery_meta.get("intoNI"),
                "soft": True,
            })
        if discovery_meta.get("status") == "failed_soft":
            errors.append({
                "stage": "discovery",
                "message": "discovery failed soft; Fixed pipeline continues",
                "errors": discovery_meta.get("errors") or [],
            })

    news_for_integrate = []
    if status != "failed":
        combined = list(fixed_normalized) + list(discovery_news)
        pipeline_seen_path = ensure_pipeline_seen(store_root)
        pipeline_seen = read_json(pipeline_seen_path, {"schemaVersion": "1.0", "byUrl": {}})
        if ignore_pipeline_seen:
            pipeline_news, skipped = combined, []
        else:
            pipeline_news, skipped = filter_new_for_pipeline(combined, pipeline_seen)
        news_for_integrate = strip_collect_meta_for_integrate(pipeline_news)
        # Quarantine individual external items whose raw headline/summary triggers
        # recommendation-language guard, instead of crashing the whole daily batch.
        try:
            eval_guard_mod = load_module(
                "evaluate-news-intelligence.py",
                "evaluate_news_intelligence_guard",
            )
            clean_news = []
            clean_pipeline_news = []
            for raw_item, stripped_item in zip(pipeline_news, news_for_integrate):
                probe = {
                    "title": stripped_item.get("title"),
                    "summary": stripped_item.get("summary"),
                }
                leaks = eval_guard_mod.recommendation_leak(probe)
                if leaks:
                    skipped.append({
                        "reason": "recommendation_language_filtered",
                        "url": news_url(raw_item),
                        "title": stripped_item.get("title"),
                        "tokens": leaks,
                    })
                    continue
                clean_pipeline_news.append(raw_item)
                clean_news.append(stripped_item)
            pipeline_news = clean_pipeline_news
            news_for_integrate = clean_news
        except Exception:
            pass
        primary_run_id = collect_run_ids[-1] if collect_run_ids else None

        if len(news_for_integrate) == 0:
            status = "skipped_no_new_news"
        elif len(news_for_integrate) < 2:
            status = "skipped_insufficient_news"
            errors.append({
                "stage": "integrate",
                "message": "existing integrate requires two or more News Objects; refusing to invent filler",
                "newsCount": len(news_for_integrate),
            })
        else:
            try:
                integrate_mod = load_module(
                    "integrate-news-event-evaluation.py",
                    "integrate_news_event_evaluation",
                )
                integrate_result = integrate_mod.integrate({"news": news_for_integrate})
                if publish_handoff_path:
                    publisher = load_module(
                        "publish-research-candidates-handoff.py",
                        "publish_research_candidates_handoff",
                    )
                    publisher.publish_handoff(
                        integrate_result,
                        publish_handoff_path,
                        replace=replace_handoff,
                    )
                pipeline_seen = mark_pipeline_seen(
                    pipeline_seen, pipeline_news, primary_run_id, started_at
                )
                write_json(pipeline_seen_path, pipeline_seen)
            except SystemExit as exc:
                status = "failed"
                errors.append({
                    "stage": "integrate",
                    "message": "integrate failed",
                    "detail": str(exc),
                })
                integrate_result = None
            except Exception as exc:
                status = "failed"
                errors.append({"stage": "integrate", "message": str(exc)})
                integrate_result = None

    # P2-066 Future Event Discovery / Calendar (fail-soft; after NI when possible).
    if not skip_calendar and status != "failed":
        cal_news = news_for_integrate or strip_collect_meta_for_integrate(
            list(fixed_normalized) + list(discovery_news)
        )
        calendar_meta = run_calendar_stage(
            cal_news,
            calendar_root=calendar_root,
            persist=persist_calendar,
        )
        if calendar_meta.get("status") == "failed_soft":
            errors.append({
                "stage": "calendar",
                "message": "future-event-discovery failed soft",
                "errors": calendar_meta.get("errors") or [],
            })
    elif skip_calendar:
        calendar_meta = {"executed": False, "status": "skipped", "reason": "skip_calendar"}

    if discovery_meta is None:
        discovery_meta = {
            "sourceId": DISCOVERY_SOURCE_ID,
            "enabled": bool(discovery_registry.get("enabled") is True),
            "executed": False,
            "skipped": True,
            "status": "skipped",
            "reason": "pipeline_failed_before_discovery" if status == "failed" else "not_run",
            "intoNI": 0,
            "intoNILimit": int(into_ni_limit),
        }

    finished_at = utc_now_iso()
    summary = {
        "schemaVersion": "1.0",
        "kind": "news-collect-pipeline",
        "startedAt": started_at,
        "finishedAt": finished_at,
        "status": status,
        "storeRoot": store_root.replace("\\", "/"),
        "collectRuns": collect_runs,
        "collectRunId": (collect_run or {}).get("runId"),
        "newsInRun": len(pipeline_news) + len([s for s in skipped if s.get("reason") == "pipeline_seen"]),
        "newsSentToIntegrate": len(news_for_integrate),
        "pipelineSkipped": skipped,
        "publishHandoff": bool(publish_handoff_path and integrate_result is not None),
        "publishHandoffPath": publish_handoff_path,
        "replaceHandoff": bool(
            replace_handoff and publish_handoff_path and integrate_result is not None
        ),
        "writesBrief": False,
        "writesEvidence": False,
        "usesExistingIntegrate": True,
        "discovery": discovery_meta,
        "calendar": calendar_meta,
        "maxDiscoveryIntoNI": int(into_ni_limit),
        "errorCount": len(errors),
        "errors": errors,
        "integrate": None,
    }
    if integrate_result is not None:
        summary["integrate"] = {
            "newsCount": len(integrate_result.get("news") or []),
            "eventCount": len(integrate_result.get("events") or []),
            "evaluationCount": len(integrate_result.get("evaluations") or []),
            "candidateCount": len(integrate_result.get("researchCandidates") or []),
        }

    # P2-MB-F01 Step 2A: handoff freshness from existing pipeline status + handoff content.
    summary["handoffFreshness"] = _build_handoff_freshness_summary(
        brief_date=brief_date,
        pipeline_status=status,
        publish_handoff_path=publish_handoff_path,
    )

    # Persist pipeline summary beside last Fixed collect run when possible (runtime; gitignored).
    if collect_run and collect_run.get("runId"):
        run_dir = os.path.join(store_root, "runs", collect_run["runId"])
        if os.path.isdir(run_dir):
            write_json(os.path.join(run_dir, "pipeline.json"), summary)

    return summary


def _build_handoff_freshness_summary(brief_date, pipeline_status, publish_handoff_path):
    """Attach SPEC v1.1 freshness block; fail-soft if helper/handoff unavailable."""
    try:
        freshness = load_module(
            "morning-brief-handoff-freshness.py",
            "morning_brief_handoff_freshness",
        )
    except Exception as exc:
        return {
            "status": "INCOMPLETE",
            "notes": ["freshness_helper_load_failed", str(exc)],
        }

    brief = brief_date
    if not brief:
        # Default: UTC calendar day (Brief evidence date usually supplied by caller).
        brief = freshness.day_to_str(freshness.utc_today())

    handoff = {"news": [], "events": []}
    if publish_handoff_path and os.path.isfile(publish_handoff_path):
        loaded = read_json(publish_handoff_path, {})
        if isinstance(loaded, dict):
            handoff = loaded

    return freshness.classify_handoff_freshness(brief, handoff, pipeline_status)


def main(argv):
    store_root = DEFAULT_STORE_ROOT
    fixture_path = None
    publish_handoff_path = None
    skip_collect = False
    run_id = None
    replace_handoff = False
    ignore_pipeline_seen = False
    force_discovery = False
    discovery_fixture = None
    calendar_root = None
    persist_calendar = True
    skip_calendar = False
    into_ni_limit = MAX_DISCOVERY_INTO_NI
    brief_date = None
    i = 1
    while i < len(argv):
        if argv[i] == "--store-root" and i + 1 < len(argv):
            store_root = os.path.abspath(argv[i + 1])
            i += 2
            continue
        if argv[i] == "--fixture" and i + 1 < len(argv):
            fixture_path = os.path.abspath(argv[i + 1])
            i += 2
            continue
        if argv[i] == "--publish-handoff" and i + 1 < len(argv):
            publish_handoff_path = os.path.abspath(argv[i + 1])
            i += 2
            continue
        if argv[i] == "--replace-handoff":
            replace_handoff = True
            i += 1
            continue
        if argv[i] == "--ignore-pipeline-seen":
            ignore_pipeline_seen = True
            i += 1
            continue
        if argv[i] == "--skip-collect":
            skip_collect = True
            i += 1
            continue
        if argv[i] == "--run-id" and i + 1 < len(argv):
            run_id = argv[i + 1]
            i += 2
            continue
        if argv[i] == "--force-discovery":
            force_discovery = True
            i += 1
            continue
        if argv[i] == "--discovery-fixture" and i + 1 < len(argv):
            discovery_fixture = os.path.abspath(argv[i + 1])
            i += 2
            continue
        if argv[i] == "--calendar-root" and i + 1 < len(argv):
            calendar_root = os.path.abspath(argv[i + 1])
            i += 2
            continue
        if argv[i] == "--no-calendar-persist":
            persist_calendar = False
            i += 1
            continue
        if argv[i] == "--skip-calendar":
            skip_calendar = True
            i += 1
            continue
        if argv[i] == "--into-ni-limit" and i + 1 < len(argv):
            into_ni_limit = int(argv[i + 1])
            i += 2
            continue
        if argv[i] == "--brief-date" and i + 1 < len(argv):
            brief_date = str(argv[i + 1]).strip()
            i += 2
            continue
        sys.stderr.write("NEWS_COLLECT_PIPELINE_FAIL\nunknown argument: " + argv[i] + "\n")
        return 2

    if fixture_path and not os.path.isfile(fixture_path):
        sys.stderr.write("NEWS_COLLECT_PIPELINE_FAIL\nfixture not found: " + fixture_path + "\n")
        return 2
    if discovery_fixture and not os.path.isfile(discovery_fixture):
        sys.stderr.write("NEWS_COLLECT_PIPELINE_FAIL\ndiscovery fixture not found: " + discovery_fixture + "\n")
        return 2

    summary = pipeline(
        store_root=store_root,
        fixture_path=fixture_path,
        publish_handoff_path=publish_handoff_path,
        skip_collect=skip_collect,
        run_id=run_id,
        replace_handoff=replace_handoff,
        ignore_pipeline_seen=ignore_pipeline_seen,
        force_discovery=force_discovery,
        discovery_fixture=discovery_fixture,
        calendar_root=calendar_root,
        persist_calendar=persist_calendar,
        skip_calendar=skip_calendar,
        into_ni_limit=into_ni_limit,
        brief_date=brief_date,
    )
    sys.stdout.write(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    if summary.get("status") == "failed":
        sys.stderr.write("NEWS_COLLECT_PIPELINE_FAIL\n")
        return 1
    sys.stdout.write("NEWS_COLLECT_PIPELINE_OK\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
