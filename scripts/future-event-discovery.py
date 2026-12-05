#!/usr/bin/env python3
# P2-049 — Future Event Discovery Foundation.
# Discovery News Objects → Event Candidates → data/events/calendar/
# No Morning Brief / Today / NI evaluation / fixed-adapter changes.
# No per-institution adapters (BOJ/PBoC/ECB/Fed/CPI/NFP share one detector).
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_CALENDAR_ROOT = os.path.join(REPO_ROOT, "data", "events", "calendar")

EVENT_TYPES = (
    "central_bank",
    "macro_release",
    "earnings",
    "corporate_event",
    "geopolitics",
    "policy",
    "market_event",
    "other",
)

OFFICIAL_HOSTS = (
    "federalreserve.gov",
    "boj.or.jp",
    "ecb.europa.eu",
    "pbc.gov.cn",
    "safe.gov.cn",
    "bls.gov",
    "bea.gov",
    "eia.gov",
    "sec.gov",
    "europa.eu",
)

# Shared detectors — never institution-specific collectors.
SUBJECT_PATTERNS = (
    ("boj", "BOJ", ("boj", "bank of japan", "日銀", "日本銀行")),
    ("pboc", "PBoC", ("pboc", "people's bank of china", "人民銀行", "央行货币政策")),
    ("ecb", "ECB", ("ecb", "european central bank", "歐洲央行", "欧洲央行")),
    ("fed", "Fed", ("fomc", "federal reserve", "federal open market", "聯準會", "美联储")),
    ("cpi", "CPI", ("cpi", "consumer price", "通膨", "物価", "物價")),
    ("ppi", "PPI", ("ppi", "producer price")),
    ("nfp", "NFP", ("nfp", "nonfarm", "non-farm", "payrolls", "employment situation", "非農", "非农")),
    ("gdp", "GDP", ("gdp", "gross domestic product")),
    ("eia", "EIA", ("eia ", "eia:", "crude inventory", "petroleum status")),
)

FUTURE_MARKERS = (
    "upcoming", "scheduled", "expected to", "set to", "will announce", "to announce",
    "to decide", "decision on", "meeting on", "due ", "slated", "this week", "next week",
    "tomorrow", "friday", "thursday", "wednesday", "tuesday", "monday", "sunday", "saturday",
    "即將", "預計", "將於", "排定", "本週", "下周", "明日",
)

PASSED_MARKERS = (
    "announced", "raised", "hikes", "hiked", "cut rates", "released today",
    "said on", "decided to", "已宣布", "宣布升息", "已公布",
)

WEEKDAYS = {
    "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
    "friday": 4, "saturday": 5, "sunday": 6,
    "週一": 0, "周一": 0, "週二": 1, "周二": 1, "週三": 2, "周三": 2,
    "週四": 3, "周四": 3, "週五": 4, "周五": 4, "週六": 5, "周六": 5,
    "週日": 6, "周日": 6,
}


def utc_now_iso():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def read_json(path, default=None):
    if not os.path.isfile(path):
        return default
    with open(path, encoding="utf-8-sig") as handle:
        return json.load(handle)


def write_json(path, obj):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(obj, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def lower(text):
    return str(text or "").lower()


def slugify(text):
    value = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "-", lower(text)).strip("-")
    return value[:64] or "unknown"


def host_of(url):
    host = (urlparse(str(url or "")).hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    return host


def is_official_url(url):
    host = host_of(url)
    for allowed in OFFICIAL_HOSTS:
        if host == allowed or host.endswith("." + allowed):
            return True
    return False


def parse_iso_date(value):
    raw = str(value or "").strip()
    if not raw or raw.upper() == "UNKNOWN":
        return None
    try:
        if "T" in raw:
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        else:
            dt = datetime.strptime(raw[:10], "%Y-%m-%d")
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except (TypeError, ValueError):
        return None


def next_weekday_on_or_after(base_date, weekday):
    delta = (weekday - base_date.weekday()) % 7
    return base_date + timedelta(days=delta)


def extract_event_date(text, reference_dt):
    """Return YYYY-MM-DD or UNKNOWN. Never invent a clock time."""
    hay = str(text or "")
    iso = re.search(r"\b(20\d{2})-(\d{2})-(\d{2})\b", hay)
    if iso:
        return f"{iso.group(1)}-{iso.group(2)}-{iso.group(3)}"

    # 17 (Thurs.), 18 (Fri.), 2026 — prefer decision/second day when present.
    span = re.search(
        r"\b(January|February|March|April|May|June|July|August|September|October|November|December)"
        r"\s+(\d{1,2})\s*\([^)]{0,16}\),\s*(\d{1,2})\s*\([^)]{0,16}\),\s*(20\d{2})\b",
        hay,
        re.I,
    )
    if span:
        try:
            dt = datetime.strptime(f"{span.group(1)} {span.group(3)} {span.group(4)}", "%B %d %Y")
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            pass

    # 18 September 2026 / September 18, 2026
    mdy = re.search(
        r"\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(20\d{2})\b",
        hay,
        re.I,
    )
    if mdy:
        try:
            dt = datetime.strptime(f"{mdy.group(1)} {mdy.group(2)} {mdy.group(3)}", "%B %d %Y")
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            pass
    dmy = re.search(
        r"\b(\d{1,2})\s+(January|February|March|April|May|June|July|August|September|October|November|December)\s+(20\d{2})\b",
        hay,
        re.I,
    )
    if dmy:
        try:
            dt = datetime.strptime(f"{dmy.group(2)} {dmy.group(1)} {dmy.group(3)}", "%B %d %Y")
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            pass

    base = reference_dt.date()
    low = hay.lower()
    if "tomorrow" in low or "明日" in hay:
        return (base + timedelta(days=1)).isoformat()
    if "today" in low or "今日" in hay:
        return base.isoformat()

    for name, weekday in WEEKDAYS.items():
        if name in low or name in hay:
            return next_weekday_on_or_after(base, weekday).isoformat()

    if "this week" in low or "本週" in hay or "本周" in hay:
        # Date uncertain within the week — do not invent a day.
        return "UNKNOWN"
    if "next week" in low or "下周" in hay or "下週" in hay:
        return "UNKNOWN"

    return "UNKNOWN"


def detect_subject(hay):
    for subject_id, label, markers in SUBJECT_PATTERNS:
        if any(marker in hay for marker in markers):
            return subject_id, label
    return None, None


def detect_event_type(hay, subject_id):
    if subject_id in ("boj", "pboc", "ecb", "fed"):
        return "central_bank"
    if subject_id in ("cpi", "ppi", "nfp", "gdp", "eia"):
        return "macro_release"
    if any(token in hay for token in ("earning", "results", "營收", "財報", "eps")):
        return "earnings"
    if any(token in hay for token in ("merger", "acquisition", "m&a", "guidance", "收購", "合併")):
        return "corporate_event"
    if any(token in hay for token in ("sanction", "tariff", "geopolit", "制裁", "關稅")):
        return "geopolitics"
    if any(token in hay for token in ("regulation", "policy", "監管", "政策")):
        return "policy"
    if any(token in hay for token in ("market", "index", "yield", "外匯", "股市")):
        return "market_event"
    return "other"


def looks_like_future_event(hay, title):
    # Explicit past-outcome / negated-schedule language is not a future calendar hit.
    if re.search(r"\bnot\s+(?:an?\s+)?(?:upcoming|scheduled|expected)\b", hay):
        return False
    if re.search(r"\bpast\s+(?:decision|event|meeting|release)\b", hay):
        return False
    past_move = bool(
        re.search(r"\b(raised|hiked|cut|lowered)\b.{0,48}\b(rate|rates|interest)\b", hay)
        or re.search(r"\b(rate|rates|interest)\b.{0,48}\b(raised|hiked|cut|lowered)\b", hay)
    )
    scheduleish = any(marker in hay for marker in FUTURE_MARKERS)
    if past_move and not scheduleish:
        return False
    if past_move and scheduleish:
        # "hiked … not an upcoming schedule" already rejected above; other past+weekday noise → skip.
        if any(marker in hay for marker in PASSED_MARKERS) and not any(
            marker in hay
            for marker in ("expected to", "scheduled", "will announce", "to announce", "set to", "slated", "due ")
        ):
            return False

    if scheduleish:
        return True
    # Explicit schedule language without past-tense decision verbs.
    if re.search(r"\b(rate decision|monetary policy meeting|policy decision|jobs report|cpi report)\b", hay):
        if not any(marker in hay for marker in PASSED_MARKERS):
            return True
    if re.search(r"(利率決策|政策會議|非農|cpi.?公布)", hay):
        if not any(marker in hay for marker in PASSED_MARKERS):
            return True
    return False


def default_title(event_type, subject_label, hay):
    if event_type == "central_bank":
        if "rate" in hay or "interest" in hay or "升息" in hay or "降息" in hay or "利率" in hay:
            return f"{subject_label} rate decision"
        return f"{subject_label} monetary policy decision"
    if event_type == "macro_release":
        return f"{subject_label} release"
    if event_type == "earnings":
        return "Major earnings event"
    if event_type == "corporate_event":
        return "Major corporate event"
    if event_type == "geopolitics":
        return "Geopolitical / trade event"
    if event_type == "policy":
        return "Policy / regulation event"
    return subject_label or "Market event"


def make_event_id(event_type, subject_id, event_date):
    date_part = event_date if event_date and event_date != "UNKNOWN" else "unknown"
    return f"cal:{event_type}/{subject_id or 'unknown'}/{date_part}"


def resolve_status(event_date, reference_dt):
    if not event_date or event_date == "UNKNOWN":
        return "date-uncertain"
    try:
        day = datetime.strptime(event_date, "%Y-%m-%d").date()
    except ValueError:
        return "date-uncertain"
    today = reference_dt.date()
    if day < today:
        return "passed"
    return "upcoming"


def news_blob(news):
    return " ".join([
        str(news.get("title") or ""),
        str(news.get("summary") or ""),
        str(news.get("subject") or ""),
    ])


def parse_news_to_candidate(news, reference_dt=None, discovered_at=None):
    """Parse one Discovery/News Object into an Event Candidate or None."""
    if not isinstance(news, dict):
        return None
    title = str(news.get("title") or "").strip()
    summary = str(news.get("summary") or "").strip()
    url = str(news.get("url") or news.get("sourceUrl") or "").strip()
    if not title or not url:
        return None

    reference_dt = reference_dt or datetime.now(timezone.utc)
    published = parse_iso_date(news.get("publishedTime") or news.get("published"))
    if published:
        reference_dt = published

    hay = lower(news_blob(news))
    subject_id, subject_label = detect_subject(hay)
    if not subject_id and not looks_like_future_event(hay, title):
        return None
    if not looks_like_future_event(hay, title) and any(marker in hay for marker in PASSED_MARKERS):
        # Pure past decision report without upcoming/schedule language — skip for calendar.
        return None
    if not looks_like_future_event(hay, title):
        return None

    event_type = detect_event_type(hay, subject_id)
    if event_type == "other" and not subject_id:
        return None

    event_date = extract_event_date(f"{title} {summary}", reference_dt)
    # Prefer explicit ISO in summary/title already handled; never invent time.
    event_time = ""
    timezone_name = ""

    official = is_official_url(url)
    provenance = "official" if official else "discovery"
    confidence = "verified" if official else "unverified"
    # Media saying "expected" stays unverified even on official host if clearly speculative?
    # Keep simple: official host → verified; else discovery/unverified.
    if not official and str(news.get("provenance") or "").strip() == "official":
        provenance = "official"
        confidence = "verified"

    subject = subject_label or str(news.get("subject") or "UNKNOWN").strip() or "UNKNOWN"
    subject_key = subject_id or slugify(subject)
    short_title = default_title(event_type, subject_label or subject, hay)
    # If title already short and specific, keep a cleaned version.
    if len(title) <= 80 and any(token in lower(title) for token in ("decision", "meeting", "cpi", "nfp", "earnings", "利率", "決策")):
        short_title = title

    discovered = discovered_at or str(news.get("collectedAt") or news.get("discoveredAt") or utc_now_iso())
    status = resolve_status(event_date, reference_dt)
    event_id = make_event_id(event_type, subject_key, event_date)

    return {
        "eventId": event_id,
        "eventType": event_type,
        "title": short_title,
        "eventDate": event_date if event_date else "UNKNOWN",
        "eventTime": event_time,
        "timezone": timezone_name,
        "subject": subject,
        "source": str(news.get("source") or host_of(url) or "unknown"),
        "sourceUrl": url,
        "sourceUrls": [url],
        "discoveredAt": discovered,
        "confidence": confidence,
        "provenance": provenance,
        "status": status,
        "evidenceNewsIds": [str(news.get("id") or url)],
        "updatedAt": utc_now_iso(),
    }


def merge_key(candidate):
    """Dedup/merge identity: type + subject + date (central_bank buckets by ISO week)."""
    event_type = candidate.get("eventType") or "other"
    subject = slugify(candidate.get("subject") or "")
    date = candidate.get("eventDate") or "UNKNOWN"
    if event_type == "central_bank" and date != "UNKNOWN":
        try:
            day = datetime.strptime(date, "%Y-%m-%d")
            return f"{event_type}|{subject}|week:{day.strftime('%G-W%V')}"
        except ValueError:
            pass
    if date != "UNKNOWN":
        return f"{event_type}|{subject}|{date}"
    title_fp = re.sub(r"[^a-z0-9]+", "", lower(candidate.get("title") or ""))[:48]
    return f"{event_type}|{subject}|unknown|{title_fp}"


def calendar_same_event_allowed(left, right):
    """
    P2-069: Calendar uses the same Same-Event family/institution guard as News linking.
    Macro/central-bank must not merge with MOPS corporate/earnings; different CB subjects
    must not merge; different companies must not merge.
    """
    if not isinstance(left, dict) or not isinstance(right, dict):
        return False
    macro_types = frozenset({"central_bank", "macro_release", "policy", "market_event"})
    corp_types = frozenset({"earnings", "corporate_event"})
    left_type = str(left.get("eventType") or "other")
    right_type = str(right.get("eventType") or "other")
    if left_type in corp_types and right_type in macro_types:
        return False
    if right_type in corp_types and left_type in macro_types:
        return False
    left_subj = slugify(left.get("subject") or "")
    right_subj = slugify(right.get("subject") or "")
    if left_type == right_type and left_type in ("central_bank", "macro_release", "earnings", "corporate_event"):
        if left_subj and right_subj and left_subj != right_subj:
            return False
    # Source hint: MOPS corporate must not absorb Discovery macro calendar rows.
    left_src = lower(" ".join(str(x or "") for x in (left.get("source"), left.get("sourceUrl"), left.get("title"))))
    right_src = lower(" ".join(str(x or "") for x in (right.get("source"), right.get("sourceUrl"), right.get("title"))))
    left_mops = "mops" in left_src or "twse.com.tw" in left_src or "使用權" in left_src
    right_mops = "mops" in right_src or "twse.com.tw" in right_src or "使用權" in right_src
    left_macro = left_type in macro_types or any(
        token in left_src for token in ("central bank", "rate hike", "rate decision", "fomc", "boj", "fed")
    )
    right_macro = right_type in macro_types or any(
        token in right_src for token in ("central bank", "rate hike", "rate decision", "fomc", "boj", "fed")
    )
    if left_mops and right_macro:
        return False
    if right_mops and left_macro:
        return False
    return True


def confidence_rank(value):
    return {"verified": 0, "unverified": 1, "unknown": 2}.get(str(value or ""), 3)


def provenance_rank(value):
    return {"official": 0, "discovery": 1}.get(str(value or ""), 2)


def merge_candidates(left, right):
    """Merge two candidates for the same event. Official/verified wins."""
    a, b = left, right
    if (
        confidence_rank(b.get("confidence")),
        provenance_rank(b.get("provenance")),
    ) < (
        confidence_rank(a.get("confidence")),
        provenance_rank(a.get("provenance")),
    ):
        a, b = b, a

    out = dict(a)
    urls = []
    for url in list(a.get("sourceUrls") or []) + [a.get("sourceUrl"), b.get("sourceUrl")] + list(b.get("sourceUrls") or []):
        url = str(url or "").strip()
        if url and url not in urls:
            urls.append(url)
    out["sourceUrls"] = urls
    out["sourceUrl"] = urls[0] if urls else out.get("sourceUrl")

    evidence = []
    for eid in list(a.get("evidenceNewsIds") or []) + list(b.get("evidenceNewsIds") or []):
        eid = str(eid or "").strip()
        if eid and eid not in evidence:
            evidence.append(eid)
    out["evidenceNewsIds"] = evidence

    # Prefer concrete date over UNKNOWN.
    if out.get("eventDate") in (None, "", "UNKNOWN") and b.get("eventDate") not in (None, "", "UNKNOWN"):
        out["eventDate"] = b.get("eventDate")
        out["eventId"] = make_event_id(out.get("eventType"), slugify(out.get("subject") or ""), out.get("eventDate"))
        out["status"] = resolve_status(out.get("eventDate"), datetime.now(timezone.utc))

    # Prefer non-empty time only if already present (never invent).
    if not out.get("eventTime") and b.get("eventTime"):
        out["eventTime"] = b.get("eventTime")
    if not out.get("timezone") and b.get("timezone"):
        out["timezone"] = b.get("timezone")

    # Keep stronger confidence/provenance already on `a`.
    out["updatedAt"] = utc_now_iso()
    if provenance_rank(b.get("provenance")) < provenance_rank(out.get("provenance")):
        out["provenance"] = b.get("provenance")
    if confidence_rank(b.get("confidence")) < confidence_rank(out.get("confidence")):
        out["confidence"] = b.get("confidence")
        out["source"] = b.get("source") or out.get("source")
    return out


def dedup_merge(candidates):
    merged = {}
    order = []
    for row in candidates or []:
        if not isinstance(row, dict):
            continue
        key = merge_key(row)
        if key not in merged:
            merged[key] = row
            order.append(key)
        else:
            # P2-069: refuse coarse merges that fail Same-Event family/subject guard.
            if not calendar_same_event_allowed(merged[key], row):
                # Keep both under distinct keys derived from title fingerprint.
                alt = key + "|sep|" + re.sub(r"[^a-z0-9]+", "", lower(row.get("title") or ""))[:32]
                if alt not in merged:
                    merged[alt] = row
                    order.append(alt)
                continue
            merged[key] = merge_candidates(merged[key], row)
            # Refresh eventId after merge if date upgraded.
            merged[key]["eventId"] = make_event_id(
                merged[key].get("eventType"),
                slugify(merged[key].get("subject") or ""),
                merged[key].get("eventDate"),
            )
    return [merged[key] for key in order]


def validate_candidate(row):
    if not isinstance(row, dict):
        return False, "not_object"
    required = (
        "eventId", "eventType", "title", "eventDate", "eventTime", "timezone",
        "subject", "source", "sourceUrl", "discoveredAt", "confidence",
        "provenance", "status",
    )
    for key in required:
        if key not in row:
            return False, "missing_" + key
    if row.get("eventType") not in EVENT_TYPES:
        return False, "bad_eventType"
    if row.get("confidence") not in ("verified", "unverified", "unknown"):
        return False, "bad_confidence"
    if row.get("provenance") not in ("official", "discovery"):
        return False, "bad_provenance"
    if row.get("status") not in ("upcoming", "date-uncertain", "passed"):
        return False, "bad_status"
    if row.get("eventDate") != "UNKNOWN":
        if not re.match(r"^20\d{2}-\d{2}-\d{2}$", str(row.get("eventDate") or "")):
            return False, "bad_eventDate"
    if row.get("eventTime") not in (None, "") and not re.match(r"^\d{2}:\d{2}$", str(row.get("eventTime"))):
        return False, "bad_eventTime"
    return True, "ok"


def ensure_calendar_store(calendar_root):
    os.makedirs(calendar_root, exist_ok=True)
    os.makedirs(os.path.join(calendar_root, "by-id"), exist_ok=True)
    index_path = os.path.join(calendar_root, "index.json")
    if not os.path.isfile(index_path):
        example = os.path.join(calendar_root, "index.example.json")
        seed = read_json(example, {"schemaVersion": "1.0", "updatedAt": None, "events": {}})
        write_json(index_path, seed)
    return index_path


def load_index(calendar_root):
    index_path = ensure_calendar_store(calendar_root)
    data = read_json(index_path, {"schemaVersion": "1.0", "updatedAt": None, "events": {}})
    if not isinstance(data.get("events"), dict):
        data["events"] = {}
    return index_path, data


def persist_candidates(candidates, calendar_root=None):
    calendar_root = calendar_root or DEFAULT_CALENDAR_ROOT
    index_path, index = load_index(calendar_root)
    existing = list((index.get("events") or {}).values())
    merged = dedup_merge(existing + list(candidates or []))
    events = {}
    for row in merged:
        ok, reason = validate_candidate(row)
        if not ok:
            continue
        events[row["eventId"]] = row
        write_json(os.path.join(calendar_root, "by-id", slugify(row["eventId"]) + ".json"), row)
    index["schemaVersion"] = "1.0"
    index["updatedAt"] = utc_now_iso()
    index["events"] = events
    write_json(index_path, index)
    return index


def discover_from_news_list(news_list, calendar_root=None, reference_dt=None, persist=True):
    """Main entry: News Objects (typically Discovery) → Event Candidates."""
    reference_dt = reference_dt or datetime.now(timezone.utc)
    parsed = []
    skipped = []
    for news in news_list or []:
        candidate = parse_news_to_candidate(news, reference_dt=reference_dt)
        if candidate is None:
            skipped.append({
                "reason": "not_future_event",
                "title": (news or {}).get("title"),
                "url": (news or {}).get("url"),
            })
            continue
        ok, reason = validate_candidate(candidate)
        if not ok:
            skipped.append({"reason": reason, "title": candidate.get("title")})
            continue
        parsed.append(candidate)
    merged = dedup_merge(parsed)
    index = None
    if persist:
        index = persist_candidates(merged, calendar_root=calendar_root)
    return {
        "candidates": merged,
        "parsedCount": len(parsed),
        "mergedCount": len(merged),
        "skipped": skipped,
        "index": index,
    }


def load_news_from_discovery_run(run_dir):
    norm = os.path.join(run_dir, "normalized")
    if not os.path.isdir(norm):
        return []
    rows = []
    for name in sorted(os.listdir(norm)):
        if not name.endswith(".json"):
            continue
        row = read_json(os.path.join(norm, name))
        if isinstance(row, dict):
            rows.append(row)
    return rows


def load_news_from_fixture(path):
    payload = read_json(path, {})
    if isinstance(payload, list):
        return [row for row in payload if isinstance(row, dict)]
    if isinstance(payload, dict):
        if isinstance(payload.get("news"), list):
            return [row for row in payload["news"] if isinstance(row, dict)]
        if isinstance(payload.get("results"), list):
            # Allow raw discovery search hits shaped as news-like objects.
            out = []
            for row in payload["results"]:
                if not isinstance(row, dict):
                    continue
                out.append({
                    "title": row.get("title"),
                    "summary": row.get("snippet") or row.get("summary"),
                    "url": row.get("url"),
                    "source": row.get("source"),
                    "publishedTime": row.get("publishedTime"),
                    "subject": row.get("topicId") or row.get("subject"),
                    "id": row.get("url"),
                    "sourceId": "web-discovery-daily",
                    "provenance": row.get("provenance") or "discovery",
                    "factConfidence": row.get("factConfidence") or "unverified",
                })
            return out
    return []


def main(argv):
    fixture = None
    run_dir = None
    calendar_root = None
    no_persist = False
    i = 1
    while i < len(argv):
        if argv[i] == "--fixture" and i + 1 < len(argv):
            fixture = argv[i + 1]
            i += 2
            continue
        if argv[i] == "--run-dir" and i + 1 < len(argv):
            run_dir = argv[i + 1]
            i += 2
            continue
        if argv[i] == "--calendar-root" and i + 1 < len(argv):
            calendar_root = argv[i + 1]
            i += 2
            continue
        if argv[i] == "--no-persist":
            no_persist = True
            i += 1
            continue
        sys.stderr.write(
            "Usage: future-event-discovery.py [--fixture path] [--run-dir path] "
            "[--calendar-root path] [--no-persist]\n"
        )
        raise SystemExit(2)

    if fixture:
        news_list = load_news_from_fixture(fixture)
    elif run_dir:
        news_list = load_news_from_discovery_run(run_dir)
    else:
        sys.stderr.write("future-event-discovery requires --fixture or --run-dir\n")
        raise SystemExit(2)

    result = discover_from_news_list(
        news_list,
        calendar_root=calendar_root,
        persist=not no_persist,
    )
    print("FUTURE_EVENT_DISCOVERY_OK")
    print("parsed=" + str(result.get("parsedCount")))
    print("merged=" + str(result.get("mergedCount")))
    print("skipped=" + str(len(result.get("skipped") or [])))
    raise SystemExit(0)


if __name__ == "__main__":
    main(sys.argv)
