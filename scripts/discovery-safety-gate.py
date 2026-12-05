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


# --- P2-058 Evidence Promotion (evaluation-layer; does not upgrade News Object factConfidence) ---

CLAIM_STOPWORDS = frozenset({
    "a", "an", "the", "and", "or", "of", "to", "in", "on", "for", "as", "at", "by",
    "is", "are", "was", "were", "be", "been", "with", "from", "after", "before",
    "says", "say", "said", "report", "reports", "new", "just", "over", "into",
    "its", "their", "this", "that", "will", "could", "may", "vs", "amid",
})

# Known syndication / mirror host families — count as one publisher.
SYNDICATION_CANONICAL = {
    "msn.com": "syndication:msn",
    "www.msn.com": "syndication:msn",
    "news.yahoo.com": "syndication:yahoo",
    "finance.yahoo.com": "syndication:yahoo",
    "yahoo.com": "syndication:yahoo",
    "bing.com": "syndication:bing",
    "www.bing.com": "syndication:bing",
}

# Absolute ref count above which coarse-merge promotion is blocked unless identity is strong.
COARSE_MERGE_REF_HARD_CAP = 50
COARSE_MERGE_REF_SOFT_CAP = 20


def source_host(url_or_news):
    if isinstance(url_or_news, dict):
        url = url_or_news.get("url") or ""
    else:
        url = url_or_news
    host = (urlparse(str(url or "")).hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    return host


def publisher_key(news):
    """Registrable-ish publisher identity; syndication mirrors collapse to one key."""
    host = source_host(news)
    if not host:
        label = str((news or {}).get("source") or "").strip().lower()
        return "source:" + label if label else ""
    if host in SYNDICATION_CANONICAL:
        return SYNDICATION_CANONICAL[host]
    # Also collapse msn/yahoo path hosts already covered; keep full host as publisher unit.
    return host


def claim_tokens(text):
    """Lexical tokens + bilingual NT$ amount aliases (P2-076)."""
    raw_text = str(text or "")
    raw = TITLE_FINGERPRINT_RE.sub(" ", raw_text.lower())
    tokens = []
    for part in raw.split():
        if len(part) < 3:
            continue
        if part in CLAIM_STOPWORDS:
            continue
        tokens.append(part)
    low = raw_text.lower()
    if "仁寶" in raw_text or "compal" in low:
        tokens.append("compal")
    if "外資" in raw_text or "foreign investor" in low:
        tokens.append("foreigninvestors")
    if (
        "賣超" in raw_text
        or "外資小賣" in raw_text
        or "外資只賣" in raw_text
        or "net sell" in low
        or "net seller" in low
    ):
        tokens.append("netsell")
    for match in re.finditer(r"(?:nt\$?\s*)?(\d+(?:\.\d+)?)\s*billions?\b", raw_text, flags=re.I):
        bn = float(match.group(1))
        yi = bn * 10.0
        tokens.append(f"amt-bn-{bn:g}")
        tokens.append(f"amt-yi-{yi:g}")
    for match in re.finditer(r"(\d+(?:\.\d+)?)\s*億", raw_text):
        yi = float(match.group(1))
        bn = yi / 10.0
        tokens.append(f"amt-yi-{yi:g}")
        tokens.append(f"amt-bn-{bn:g}")
    return set(tokens)


def same_core_claim(left_news, right_news):
    """Require overlapping claim tokens across title+summary — not merely same coarse eventId."""
    left_blob = f"{left_news.get('title') or ''} {left_news.get('summary') or ''}"
    right_blob = f"{right_news.get('title') or ''} {right_news.get('summary') or ''}"
    left_fp = title_fingerprint(left_news.get("title") or "")
    right_fp = title_fingerprint(right_news.get("title") or "")
    if left_fp and right_fp and left_fp == right_fp:
        return True
    left_tok = claim_tokens(left_blob)
    right_tok = claim_tokens(right_blob)
    if not left_tok or not right_tok:
        return False
    overlap = left_tok & right_tok
    if len(overlap) >= 2:
        return True
    # Single strong shared token only if both sides are short and share a high-signal word.
    if len(overlap) == 1:
        shared = next(iter(overlap))
        strong = (
            "boj", "fed", "fomc", "ecb", "cpi", "nfp", "payroll", "taiex", "tsmc",
            "rate", "rates", "hike", "cut", "earnings", "guidance", "台灣", "台股", "外資",
        )
        if shared in strong or any(s in shared for s in ("federal", "reserve", "bank", "japan")):
            return True
    union = left_tok | right_tok
    if not union:
        return False
    return (len(overlap) / len(union)) >= 0.35


def event_identity_unreliable(event, group):
    """
    Block promotion when event identity is too coarse to trust source counts
    (e.g. evt:other/unknown/other with hundreds of unrelated refs).
    """
    rows = [row for row in (group or []) if isinstance(row, dict)]
    event = event if isinstance(event, dict) else {}
    event_id = str(event.get("eventId") or "").strip().lower()
    event_type = str(event.get("eventType") or "").strip().lower()
    subject = str(event.get("subject") or "").strip().lower()
    what = str(event.get("what") or "").strip().lower()

    if event_id.startswith("evt:other/unknown") or event_id == "evt:other/unknown/other":
        return True
    if "/unknown/" in event_id and (event_type in ("other", "") or "other" in event_id.split("/")[0:1]):
        return True
    if event_type in ("other", "") and subject in ("unknown", "", "other"):
        return True
    if what in ("other", "unknown") and event_type in ("other", "") and "unknown" in event_id:
        return True

    n = len(rows)
    if n >= COARSE_MERGE_REF_HARD_CAP:
        return True
    if n >= COARSE_MERGE_REF_SOFT_CAP:
        fps = {title_fingerprint(row.get("title") or "") for row in rows}
        fps.discard("")
        # Many distinct titles in one bucket → unrelated coarse merge.
        if len(fps) >= max(8, int(n * 0.4)):
            return True
        # Pairwise claim cohesion: if majority of pairs disagree, block.
        discovery_rows = [row for row in rows if is_discovery_news(row)][:12]
        sample = discovery_rows or rows[:12]
        if len(sample) >= 3:
            agree = 0
            total = 0
            for i in range(len(sample)):
                for j in range(i + 1, len(sample)):
                    total += 1
                    if same_core_claim(sample[i], sample[j]):
                        agree += 1
            if total and (agree / total) < 0.25:
                return True
    return False


def independent_publisher_groups(news_list):
    """
    Collapse same-domain / syndication / identical-title mirrors into one publisher.
    Returns list of representative news rows (one per independent publisher).
    """
    by_publisher = {}
    fingerprint_owners = {}
    for news in news_list or []:
        if not isinstance(news, dict):
            continue
        key = publisher_key(news)
        if not key:
            continue
        fp = title_fingerprint(news.get("title") or "")
        # Identical title across hosts → syndication/mirror, keep first publisher only.
        if fp and fp in fingerprint_owners:
            owner = fingerprint_owners[fp]
            if owner != key:
                continue
        if key not in by_publisher:
            by_publisher[key] = news
            if fp:
                fingerprint_owners[fp] = key
    return list(by_publisher.values())


def assess_evidence_promotion(event, group):
    """
    P2-058 minimal Evidence Promotion.
    Returns dict:
      evidenceConfidence: unverified | corroborated | verified
      sourceHostCount, hasOfficialSource, discoveryRefCount
      independentPublisherCount, promotionBlocked, promotionReason
    Does NOT mutate News Object provenance/factConfidence.
    """
    rows = [row for row in (group or []) if isinstance(row, dict)]
    hosts = sorted({source_host(row) for row in rows if source_host(row)})
    discovery_rows = [row for row in rows if is_discovery_news(row)]
    official_rows = [row for row in rows if not is_discovery_news(row)]
    has_official = len(official_rows) >= 1
    independents = independent_publisher_groups(rows)
    discovery_independents = independent_publisher_groups(discovery_rows)
    blocked = event_identity_unreliable(event, rows)

    meta = {
        "sourceHostCount": len(hosts),
        "hasOfficialSource": has_official,
        "discoveryRefCount": len(discovery_rows),
        "independentPublisherCount": len(independents),
        "independentDiscoveryPublisherCount": len(discovery_independents),
        "promotionBlocked": blocked,
        "promotionReason": "",
        "evidenceConfidence": "unverified",
    }

    if blocked:
        # Coarse identity must never mint corroborated from source counts.
        # Official/fixed confirmation may still yield verified (Fixed Brief regression).
        if has_official:
            meta["evidenceConfidence"] = "verified"
            meta["promotionReason"] = "official_present_identity_coarse"
            return meta
        meta["promotionReason"] = "unreliable_event_identity"
        meta["evidenceConfidence"] = "unverified"
        return meta

    # D/C: official/fixed or existing non-discovery evidence → verified event
    if has_official:
        meta["evidenceConfidence"] = "verified"
        meta["promotionReason"] = "official_or_fixed_confirmation"
        return meta

    # B: ≥2 independent discovery publishers + same core claim
    if len(discovery_independents) >= 2:
        # Require pairwise same-claim among independent discovery publishers
        ok_pairs = 0
        pair_total = 0
        for i in range(len(discovery_independents)):
            for j in range(i + 1, len(discovery_independents)):
                pair_total += 1
                if same_core_claim(discovery_independents[i], discovery_independents[j]):
                    ok_pairs += 1
        if pair_total and ok_pairs >= 1 and (ok_pairs / pair_total) >= 0.5:
            meta["evidenceConfidence"] = "corroborated"
            meta["promotionReason"] = "independent_discovery_corroboration"
            return meta
        meta["promotionReason"] = "multi_publisher_without_same_core_claim"
        meta["evidenceConfidence"] = "unverified"
        return meta

    # A: single discovery source / same-domain multi / insufficient independents
    if len(discovery_independents) <= 1:
        meta["promotionReason"] = "single_or_same_publisher_discovery"
    else:
        meta["promotionReason"] = "insufficient_corroboration"
    meta["evidenceConfidence"] = "unverified"
    return meta


def normalize_evidence_confidence(value):
    """Map legacy mixed_or_official → verified for older handoffs."""
    text = str(value or "").strip()
    if text == "mixed_or_official":
        return "verified"
    if text in ("unverified", "corroborated", "verified"):
        return text
    return "unverified"


def market_brief_evidence_eligible(evaluation_or_packet):
    """Only corroborated/verified may enter Exec / Global / Taiwan (not Today)."""
    if not isinstance(evaluation_or_packet, dict):
        return False
    conf = normalize_evidence_confidence(
        evaluation_or_packet.get("evidenceConfidence")
    )
    return conf in ("corroborated", "verified")
