#!/usr/bin/env python3
# P2-048 — Discovery Safety Gate before existing NI integrate.
# Validates Discovery metadata, preserves unverified status, prefers official/fixed sources.
# Does not write Brief / Today / Queue / Cards. No full-text fetch.
from __future__ import annotations

import re
from datetime import datetime, timezone
from urllib.parse import urlparse

MAX_AGE_DAYS = 14
TITLE_FINGERPRINT_RE = re.compile(r"[^a-z0-9\u4e00-\u9fff]+")

FIXED_SOURCE_HOSTS = (
    "federalreserve.gov",
    "bls.gov",
    "eia.gov",
    "nvidianews.nvidia.com",
    "blogs.nvidia.com",
    "feeds.feedburner.com",
    "fsc.gov.tw",
    "openapi.twse.com.tw",
    "twse.com.tw",
)


def utc_now():
    return datetime.now(timezone.utc)


def is_discovery_news(news):
    if not isinstance(news, dict):
        return False
    if str(news.get("provenance") or "").strip() == "discovery":
        return True
    if str(news.get("sourceId") or "").strip() == "web-discovery-daily":
        return True
    if str(news.get("factConfidence") or "").strip() == "unverified" and str(
        news.get("sourceId") or ""
    ).startswith("web-discovery"):
        return True
    return False


def is_official_or_fixed_news(news):
    if not isinstance(news, dict):
        return False
    if is_discovery_news(news):
        return False
    source_id = str(news.get("sourceId") or "").strip()
    if source_id and source_id != "web-discovery-daily":
        return True
    host = (urlparse(str(news.get("url") or "")).hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    for allowed in FIXED_SOURCE_HOSTS:
        base = allowed[4:] if allowed.startswith("www.") else allowed
        if host == base or host.endswith("." + base):
            return True
    # Non-discovery without sourceId still counts as non-discovery (fixture/official RSS).
    return not is_discovery_news(news)


def normalize_url(url):
    value = str(url or "").strip().split("#", 1)[0]
    if value.startswith("http://"):
        value = "https://" + value[len("http://"):]
    return value


def title_fingerprint(title):
    text = str(title or "").lower().strip()
    return TITLE_FINGERPRINT_RE.sub("", text)[:160]


def age_days(published, now=None):
    now = now or utc_now()
    raw = str(published or "").strip()
    if not raw or raw.upper() == "UNKNOWN":
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return max(0, int((now - dt.astimezone(timezone.utc)).total_seconds() // 86400))
    except (TypeError, ValueError):
        return None


def validate_discovery_item(news, now=None):
    """Return (ok, reason, duplicate_status)."""
    if not isinstance(news, dict):
        return False, "not_object", "unknown"
    title = str(news.get("title") or "").strip()
    url = normalize_url(news.get("url") or "")
    source = str(news.get("source") or "").strip()
    snippet = str(news.get("summary") or news.get("snippet") or "").strip()
    published = str(news.get("publishedTime") or news.get("published") or "").strip()
    provenance = str(news.get("provenance") or "").strip()
    confidence = str(news.get("factConfidence") or "").strip()

    if not title:
        return False, "missing_title", "unknown"
    if not url:
        return False, "missing_url", "unknown"
    if not source:
        return False, "missing_source", "unknown"
    if not snippet:
        return False, "missing_snippet", "unknown"
    if provenance != "discovery":
        return False, "missing_provenance_discovery", "unknown"
    if confidence != "unverified":
        return False, "missing_factConfidence_unverified", "unknown"
    if "content" in news and news.get("content") is not None:
        return False, "full_text_forbidden", "unknown"
    age = age_days(published, now=now)
    if age is not None and age > MAX_AGE_DAYS:
        return False, "stale", "stale"
    return True, "ok", "unique"


def prefer_official_over_discovery(news_list):
    """
    Same URL: official/fixed wins over Discovery.
    Same title fingerprint: Discovery drops when an official/fixed twin exists.
    Two non-discovery items with similar titles must BOTH survive (Same Event linking).
    """
    chosen_by_url = {}
    discovery_by_title = {}
    kept = []
    rejected = []
    seen_ids = set()

    def rank(news):
        if is_discovery_news(news):
            return 2
        if is_official_or_fixed_news(news):
            return 0
        return 1

    # Pass 1: URL-level official priority (safe for all sources).
    for news in news_list or []:
        if not isinstance(news, dict):
            continue
        url = normalize_url(news.get("url") or "")
        if not url:
            kept.append(news)
            continue
        prev = chosen_by_url.get(url)
        if prev is None:
            chosen_by_url[url] = news
            continue
        if rank(news) < rank(prev):
            rejected.append({
                "reason": "official_priority_replaced_discovery",
                "url": prev.get("url"),
                "title": prev.get("title"),
                "winnerUrl": news.get("url"),
            })
            chosen_by_url[url] = news
        else:
            rejected.append({
                "reason": "official_priority_kept",
                "url": news.get("url"),
                "title": news.get("title"),
                "winnerUrl": prev.get("url"),
                "duplicateStatus": "duplicate_of_official",
            })

    # Rebuild after URL pass: URL winners + URL-less rows already in kept.
    url_rows = list(chosen_by_url.values())
    candidates = url_rows + [row for row in kept if normalize_url(row.get("url") or "") == ""]
    kept = []

    # Pass 2: title fingerprint only drops Discovery when official twin exists.
    official_titles = set()
    for news in candidates:
        if not is_discovery_news(news):
            fp = title_fingerprint(news.get("title") or "")
            if fp:
                official_titles.add(fp)

    for news in candidates:
        oid = id(news)
        if oid in seen_ids:
            continue
        fp = title_fingerprint(news.get("title") or "")
        if is_discovery_news(news) and fp and fp in official_titles:
            rejected.append({
                "reason": "official_priority_kept",
                "url": news.get("url"),
                "title": news.get("title"),
                "duplicateStatus": "duplicate_of_official_title",
            })
            continue
        if is_discovery_news(news) and fp:
            prev = discovery_by_title.get(fp)
            if prev is not None:
                rejected.append({
                    "reason": "discovery_title_dedup",
                    "url": news.get("url"),
                    "title": news.get("title"),
                })
                continue
            discovery_by_title[fp] = news
        seen_ids.add(oid)
        kept.append(news)

    return kept, rejected


def gate_news_for_ni(news_list, now=None):
    """
    Safety gate before link/evaluate/integrate.
    Returns {news, rejected, discoveryCount, officialCount, duplicateRejected}.
    """
    now = now or utc_now()
    passed = []
    rejected = []
    for news in news_list or []:
        if not isinstance(news, dict):
            rejected.append({"reason": "not_object"})
            continue
        if is_discovery_news(news):
            ok, reason, dup = validate_discovery_item(news, now=now)
            if not ok:
                rejected.append({
                    "reason": reason,
                    "duplicateStatus": dup,
                    "url": news.get("url"),
                    "title": news.get("title"),
                })
                continue
            # Force canonical discovery markers (never upgrade).
            row = dict(news)
            row["provenance"] = "discovery"
            row["factConfidence"] = "unverified"
            if "content" in row:
                del row["content"]
            passed.append(row)
        else:
            # Fixed / non-discovery pass through unchanged.
            passed.append(news)

    prioritized, dup_rejected = prefer_official_over_discovery(passed)
    rejected.extend(dup_rejected)
    discovery_count = sum(1 for row in prioritized if is_discovery_news(row))
    official_count = len(prioritized) - discovery_count
    return {
        "news": prioritized,
        "rejected": rejected,
        "discoveryCount": discovery_count,
        "officialCount": official_count,
        "duplicateRejected": len(dup_rejected),
    }


def demote_discovery_evidence_status(status):
    """Move FACT claims to ESTIMATE; Discovery never stays as verified FACT."""
    out = {
        "FACT": [],
        "ESTIMATE": list((status or {}).get("ESTIMATE") or []),
        "INFERENCE": list((status or {}).get("INFERENCE") or []),
        "UNKNOWN": list((status or {}).get("UNKNOWN") or []),
    }
    for claim in (status or {}).get("FACT") or []:
        text = str(claim).strip()
        if not text:
            continue
        if not text.startswith("Discovery unverified"):
            text = "Discovery unverified｜" + text
        if text not in out["ESTIMATE"]:
            out["ESTIMATE"].append(text)
    marker = "Discovery factConfidence=unverified；不得視為已驗證 FACT"
    if marker not in out["UNKNOWN"]:
        out["UNKNOWN"].append(marker)
    return out


def group_is_discovery_only(group):
    rows = [row for row in (group or []) if isinstance(row, dict)]
    if not rows:
        return False
    return all(is_discovery_news(row) for row in rows)
