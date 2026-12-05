# -*- coding: utf-8 -*-
"""
P2-MB-F01 Step 2A — News Collect → Handoff freshness helpers.
Reuse collect pipeline status + handoff news/events timestamps.
Not a parallel freshness system. Does not write Morning Brief.
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timezone

HANDOFF_CONTENT_MAX_LAG_DAYS = 1

STATUS_FRESH = "FRESH"
STATUS_NO_NEW_NEWS = "NO_NEW_NEWS"
STATUS_STALE = "STALE"
STATUS_INCOMPLETE = "INCOMPLETE"

DATE_RE = re.compile(r"(\d{4})-(\d{2})-(\d{2})")

# Existing collect-news.py pipeline status values (reuse, do not rename).
PIPELINE_FAILED = frozenset(
    {
        "failed",
        "skipped_insufficient_news",
    }
)
PIPELINE_NO_NEW_NEWS = frozenset(
    {
        "skipped_no_new_news",
    }
)
PIPELINE_OKISH = frozenset(
    {
        "ok",
        "reuse",
    }
)


def parse_day(value):
    """Extract YYYY-MM-DD from ISO / date strings. Returns datetime.date or None."""
    if value is None:
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    text = str(value).strip()
    if not text:
        return None
    matched = DATE_RE.search(text)
    if not matched:
        return None
    try:
        return date(int(matched.group(1)), int(matched.group(2)), int(matched.group(3)))
    except ValueError:
        return None


def day_to_str(day):
    if day is None:
        return None
    return day.isoformat()


def utc_today():
    return datetime.now(timezone.utc).date()


def compute_handoff_as_of(handoff, brief_date=None):
    """
    Verifiable *content* as-of from handoff payload (P2-MB-F01 Step 2A fix).

    Includes:
      - news.publishedTime | publishedAt | asOf  (always eligible for content as-of)
      - events.when | eventDate | asOf  ONLY when event day <= briefDate
        (if briefDate missing: event day <= UTC today)

    Future events (event day > briefDate) must NOT participate in handoffAsOf.
    They remain in handoff/calendar data untouched — this filter is compute-only.
    Returns 'YYYY-MM-DD' or None if no usable timestamps.
    """
    if not isinstance(handoff, dict):
        return None
    brief = parse_day(brief_date) if brief_date is not None else None
    if brief is None:
        brief = utc_today()

    days = []
    for news in handoff.get("news") or []:
        if not isinstance(news, dict):
            continue
        day = parse_day(
            news.get("publishedTime")
            or news.get("publishedAt")
            or news.get("asOf")
        )
        if day is not None:
            days.append(day)

    for event in handoff.get("events") or []:
        if not isinstance(event, dict):
            continue
        day = parse_day(
            event.get("when") or event.get("eventDate") or event.get("asOf")
        )
        if day is None:
            continue
        # Future relative to briefDate: exclude from content freshness only.
        if day > brief:
            continue
        days.append(day)

    if not days:
        return None
    return day_to_str(max(days))


def content_lag_days(brief_date, handoff_as_of):
    """briefDate - handoffAsOf in calendar days. None if either missing."""
    brief = parse_day(brief_date)
    handoff = parse_day(handoff_as_of)
    if brief is None or handoff is None:
        return None
    return (brief - handoff).days


def content_within_window(lag_days, max_lag=HANDOFF_CONTENT_MAX_LAG_DAYS):
    if lag_days is None:
        return False
    return lag_days <= int(max_lag)


def classify_handoff_freshness(
    brief_date,
    handoff,
    pipeline_status,
    *,
    max_lag_days=HANDOFF_CONTENT_MAX_LAG_DAYS,
):
    """
    Classify FRESH | NO_NEW_NEWS | STALE | INCOMPLETE per SPEC v1.1 Step 2A.

    Pipeline axis reuses collect-news summary['status'].
    Content axis uses handoffAsOf lag vs briefDate (NOT equality-only).
    Future events do not inflate handoffAsOf.
    """
    status_raw = str(pipeline_status or "").strip()
    handoff_as_of = compute_handoff_as_of(handoff, brief_date=brief_date)
    lag = content_lag_days(brief_date, handoff_as_of)
    in_window = content_within_window(lag, max_lag=max_lag_days)

    result = {
        "schemaVersion": "1.0",
        "kind": "handoff-freshness",
        "briefDate": day_to_str(parse_day(brief_date)),
        "handoffAsOf": handoff_as_of,
        "contentLagDays": lag,
        "contentMaxLagDays": int(max_lag_days),
        "contentWithinWindow": in_window,
        "newsPipelineStatus": status_raw or None,
        "status": None,
        "notes": [],
    }

    # 1) Pipeline failure / cannot confirm integrity → INCOMPLETE
    if status_raw in PIPELINE_FAILED:
        result["status"] = STATUS_INCOMPLETE
        result["notes"].append("pipeline_failed_or_insufficient")
        return result

    # 2) Missing verifiable content as-of → INCOMPLETE (cannot confirm freshness)
    if handoff_as_of is None or lag is None:
        result["status"] = STATUS_INCOMPLETE
        result["notes"].append("missing_handoff_as_of_or_brief_date")
        return result

    # 3) Content beyond window → STALE (including 09/26 vs 09/24)
    if not in_window:
        result["status"] = STATUS_STALE
        result["notes"].append("content_lag_exceeds_window")
        return result

    # 4) In window + explicit no-new-news → NO_NEW_NEWS (not STALE)
    if status_raw in PIPELINE_NO_NEW_NEWS:
        result["status"] = STATUS_NO_NEW_NEWS
        result["notes"].append("skipped_no_new_news_within_window")
        return result

    # 5) In window + successful pipeline → FRESH
    if status_raw in PIPELINE_OKISH or status_raw == "":
        result["status"] = STATUS_FRESH
        result["notes"].append("pipeline_ok_content_within_window")
        return result

    # Unknown pipeline token with content still in window: do not pretend FRESH.
    result["status"] = STATUS_INCOMPLETE
    result["notes"].append("unrecognized_pipeline_status")
    return result


def attach_handoff_as_of_fields(handoff, brief_date=None):
    """
    Return a shallow-copied handoff dict with handoffAsOf stamped from content.
    Preserves existing HANDOFF_KEYS lists; additive metadata only.
    Does not remove future events from the payload.
    """
    if not isinstance(handoff, dict):
        return {"handoffAsOf": None}
    out = dict(handoff)
    out["handoffAsOf"] = compute_handoff_as_of(handoff, brief_date=brief_date)
    return out


def load_json_file(path):
    with open(path, encoding="utf-8-sig") as handle:
        return json.load(handle)


def main(argv):
    """
    CLI for Daily Update Freshness Gate (P2-MB-F01 Step 2B).
    Reuses classify_handoff_freshness — does not reimplement rules.
    """
    import argparse
    import os
    import sys

    parser = argparse.ArgumentParser(description="P2-MB-F01 handoff freshness classify")
    parser.add_argument("--handoff", required=True, help="Path to research-candidates-handoff.json")
    parser.add_argument("--brief-date", required=True, help="Brief date YYYY-MM-DD")
    parser.add_argument(
        "--pipeline-status",
        default="ok",
        help="collect-news pipeline status (ok|skipped_no_new_news|failed|…)",
    )
    args = parser.parse_args(argv[1:])

    handoff_path = os.path.abspath(args.handoff)
    if os.path.isfile(handoff_path):
        handoff = load_json_file(handoff_path)
        if not isinstance(handoff, dict):
            handoff = {"news": [], "events": []}
    else:
        handoff = {"news": [], "events": []}

    result = classify_handoff_freshness(
        args.brief_date,
        handoff,
        args.pipeline_status,
    )
    # Gate hint for update-morning-brief.ps1 (Step 2B).
    status = result.get("status")
    result["allowGenerate"] = status in (STATUS_FRESH, STATUS_NO_NEW_NEWS)
    result["blockReason"] = None
    if status == STATUS_STALE:
        result["blockReason"] = "stale_handoff_content"
    elif status == STATUS_INCOMPLETE:
        result["blockReason"] = "incomplete_pipeline_or_content"
    elif status not in (STATUS_FRESH, STATUS_NO_NEW_NEWS):
        result["blockReason"] = "unknown_freshness_status"

    sys.stdout.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    import sys

    raise SystemExit(main(sys.argv))
