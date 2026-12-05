#!/usr/bin/env python3
# P2-094 — Official Schedule Evidence Intake (shared).
# Fetches official public schedule/calendar pages → Event Calendar candidates.
# Does NOT guess dates from news. Does NOT add per-institution news adapters.
# Does NOT modify Key Events editorial / promotion / linking / Discovery queries.
from __future__ import annotations

import importlib.util
import json
import os
import re
import ssl
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from html import unescape
from urllib.parse import urlparse

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_CALENDAR_ROOT = os.path.join(REPO_ROOT, "data", "events", "calendar")
USER_AGENT = "InvestorTwinOfficialScheduleBot/1.0 (+https://github.com/local/InvestorTwin)"

MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "jun": 6, "jul": 7, "aug": 8,
    "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12,
}


def utc_now_iso():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def load_future_module():
    path = os.path.join(REPO_ROOT, "scripts", "future-event-discovery.py")
    spec = importlib.util.spec_from_file_location("future_event_discovery_p2094", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def host_of(url):
    host = (urlparse(str(url or "")).hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    return host


def fetch_text(url, timeout=30):
    """Fetch official schedule page. SSL verify preferred; fallback unverified for known CA gaps."""
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/128.0.0.0 Safari/537.36 InvestorTwinOfficialScheduleBot/1.0"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }
    req = urllib.request.Request(url, headers=headers)
    errors = []
    for ctx in (ssl.create_default_context(), ssl._create_unverified_context()):
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as handle:
                raw = handle.read()
                charset = "utf-8"
                ctype = None
                try:
                    ctype = handle.headers.get_content_charset()
                except Exception:
                    ctype = None
                if ctype:
                    charset = ctype
                return raw.decode(charset, "replace"), None
        except Exception as exc:
            errors.append(str(exc))
    return None, errors[-1] if errors else "fetch_failed"


def strip_tags(html):
    text = re.sub(r"(?is)<script[^>]*>.*?</script>", " ", html or "")
    text = re.sub(r"(?is)<style[^>]*>.*?</style>", " ", text)
    text = re.sub(r"(?is)<[^>]+>", "\n", text)
    text = unescape(text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n+", "\n", text)
    return text


def parse_ymd(year, month, day):
    try:
        year_i, month_i, day_i = int(year), int(month), int(day)
        datetime(year_i, month_i, day_i)
        return f"{year_i:04d}-{month_i:02d}-{day_i:02d}"
    except (TypeError, ValueError):
        return None


def roc_to_iso(roc_year, month, day):
    """Taiwan ROC calendar year → Gregorian (ROC + 1911)."""
    try:
        return parse_ymd(int(roc_year) + 1911, month, day)
    except (TypeError, ValueError):
        return None


def make_candidate(
    *,
    event_type,
    subject,
    subject_id,
    title,
    event_date,
    source,
    source_url,
    fetched_at,
    future_mod,
    reference_dt,
):
    status = future_mod.resolve_status(event_date, reference_dt)
    event_id = future_mod.make_event_id(event_type, subject_id, event_date)
    return {
        "eventId": event_id,
        "eventType": event_type,
        "title": title,
        "eventDate": event_date if event_date else "UNKNOWN",
        "eventTime": "",
        "timezone": "",
        "subject": subject,
        "source": source,
        "sourceUrl": source_url,
        "sourceUrls": [source_url],
        "discoveredAt": fetched_at,
        "fetchedAt": fetched_at,
        "confidence": "verified",
        "provenance": "official",
        "status": status,
        "evidenceNewsIds": [source_url],
        "updatedAt": fetched_at,
        "intakeKind": "official-schedule",
    }


# ---------------------------------------------------------------------------
# Source parsers — extract only dates explicitly published on the schedule page.
# ---------------------------------------------------------------------------

def parse_fed_fomc(html, source_url, fetched_at, future_mod, reference_dt):
    """Fed FOMC calendars page: month + day-range under a year heading."""
    out = []
    ref_year = reference_dt.year
    # Split by year headings like "2026 FOMC Meetings"
    year_blocks = re.split(r"(?i)(\d{4})\s+FOMC\s+Meetings", html)
    for i in range(1, len(year_blocks), 2):
        year = year_blocks[i]
        try:
            year_i = int(year)
        except ValueError:
            continue
        # Only current + next published schedule years (no historical backfill noise).
        if year_i < ref_year or year_i > ref_year + 1:
            continue
        body = year_blocks[i + 1] if i + 1 < len(year_blocks) else ""
        body = re.split(r"(?i)\d{4}\s+FOMC\s+Meetings|Related Information", body, maxsplit=1)[0]
        for match in re.finditer(
            r'fomc-meeting__month[^>]*>\s*<strong>\s*([A-Za-z]+)\s*</strong>.*?'
            r'fomc-meeting__date[^>]*>\s*(\d{1,2})\s*[-–]\s*(\d{1,2})\*?\s*<',
            body,
            re.I | re.S,
        ):
            month_name = match.group(1).lower()
            end_day = match.group(3)
            month = MONTHS.get(month_name)
            if not month:
                continue
            event_date = parse_ymd(year, month, end_day)
            if not event_date:
                continue
            out.append(make_candidate(
                event_type="central_bank",
                subject="Fed",
                subject_id="fed",
                title="FOMC rate decision",
                event_date=event_date,
                source="Federal Reserve",
                source_url=source_url,
                fetched_at=fetched_at,
                future_mod=future_mod,
                reference_dt=reference_dt,
            ))
    return out


def parse_boj_mpm(html, source_url, fetched_at, future_mod, reference_dt):
    """BOJ Monetary Policy Meetings schedule table — use second MPM day."""
    out = []
    text = strip_tags(html)
    month_pat = (
        r"(January|February|March|April|May|June|July|August|September|October|November|December|"
        r"Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\.?"
    )
    for year_match in re.finditer(r"(?m)^(20\d{2})\s*$", text):
        year = year_match.group(1)
        start = year_match.end()
        next_year = re.search(r"(?m)^(20\d{2})\s*$", text[start:])
        body = text[start: start + next_year.start()] if next_year else text[start:start + 5000]
        for match in re.finditer(
            month_pat
            + r"\s+(\d{1,2})\s*\([^)]{0,12}\)\s*,\s*(\d{1,2})\s*\([^)]{0,12}\)",
            body,
            re.I,
        ):
            month = MONTHS.get(match.group(1).lower())
            end_day = match.group(3)
            if not month:
                continue
            event_date = parse_ymd(year, month, end_day)
            if not event_date:
                continue
            out.append(make_candidate(
                event_type="central_bank",
                subject="BOJ",
                subject_id="boj",
                title="BOJ rate decision",
                event_date=event_date,
                source="Bank of Japan",
                source_url=source_url,
                fetched_at=fetched_at,
                future_mod=future_mod,
                reference_dt=reference_dt,
            ))
    dedup = {}
    for row in out:
        dedup[row["eventDate"]] = row
    return list(dedup.values())


def parse_ecb_gc(html, source_url, fetched_at, future_mod, reference_dt):
    """ECB Governing Council calendar — monetary policy Day 2 (press conference)."""
    out = []
    text = strip_tags(html)
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    for i, line in enumerate(lines):
        m = re.match(r"^(\d{2})/(\d{2})/(20\d{2})$", line)
        if not m:
            continue
        label = lines[i + 1] if i + 1 < len(lines) else ""
        if "monetary policy meeting" not in label.lower():
            continue
        if "day 2" not in label.lower() and "press conference" not in label.lower():
            # Prefer decision/press day; skip Day 1 alone.
            continue
        event_date = parse_ymd(m.group(3), m.group(2), m.group(1))
        if not event_date:
            continue
        out.append(make_candidate(
            event_type="central_bank",
            subject="ECB",
            subject_id="ecb",
            title="ECB monetary policy decision",
            event_date=event_date,
            source="European Central Bank",
            source_url=source_url,
            fetched_at=fetched_at,
            future_mod=future_mod,
            reference_dt=reference_dt,
        ))
    dedup = {}
    for row in out:
        dedup[row["eventDate"]] = row
    return list(dedup.values())


def parse_bls_release_schedule(html, source_url, fetched_at, future_mod, reference_dt, subject, subject_id, title):
    """BLS CPI / Employment Situation release schedule tables."""
    out = []
    # Rows like: <td>November 2025</td><td>Dec. 18, 2025</td>
    for match in re.finditer(
        r"<td[^>]*>\s*([^<]{0,40}?)\s*</td>\s*"
        r"<td[^>]*>\s*((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2},\s*20\d{2})\s*</td>",
        html,
        re.I | re.S,
    ):
        release = match.group(2)
        rm = re.match(
            r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+(\d{1,2}),\s*(20\d{2})",
            release,
            re.I,
        )
        if not rm:
            continue
        month = MONTHS.get(rm.group(1).lower())
        event_date = parse_ymd(rm.group(3), month, rm.group(2)) if month else None
        if not event_date:
            continue
        out.append(make_candidate(
            event_type="macro_release",
            subject=subject,
            subject_id=subject_id,
            title=title,
            event_date=event_date,
            source="U.S. Bureau of Labor Statistics",
            source_url=source_url,
            fetched_at=fetched_at,
            future_mod=future_mod,
            reference_dt=reference_dt,
        ))
    dedup = {}
    for row in out:
        dedup[row["eventDate"]] = row
    return list(dedup.values())


def parse_eia_wpsr(html, source_url, fetched_at, future_mod, reference_dt):
    """EIA Weekly Petroleum Status Report — Release Date labels only."""
    out = []
    for match in re.finditer(
        r"Release Date:</span>\s*<span class=\"date\">\s*"
        r"((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2},\s*20\d{2})",
        html,
        re.I,
    ):
        rm = re.match(
            r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+(\d{1,2}),\s*(20\d{2})",
            match.group(1),
            re.I,
        )
        if not rm:
            continue
        month = MONTHS.get(rm.group(1).lower())
        event_date = parse_ymd(rm.group(3), month, rm.group(2)) if month else None
        if not event_date:
            continue
        out.append(make_candidate(
            event_type="macro_release",
            subject="EIA",
            subject_id="eia",
            title="EIA Weekly Petroleum Status Report",
            event_date=event_date,
            source="U.S. Energy Information Administration",
            source_url=source_url,
            fetched_at=fetched_at,
            future_mod=future_mod,
            reference_dt=reference_dt,
        ))
    dedup = {}
    for row in out:
        dedup[row["eventDate"]] = row
    return list(dedup.values())


def parse_cbc_board(html, source_url, fetched_at, future_mod, reference_dt):
    """Taiwan CBC board meeting scheduled dates (ROC year)."""
    out = []
    # Prefer explicit schedule lines in content, not the press-release dated header.
    for match in re.finditer(
        r"(?:^|>|\n)\s*(\d{2,3})年(\d{1,2})月(\d{1,2})日\s*(?:<|\n|$)",
        html,
    ):
        event_date = roc_to_iso(match.group(1), match.group(2), match.group(3))
        if not event_date:
            continue
        out.append(make_candidate(
            event_type="central_bank",
            subject="CBC",
            subject_id="cbc",
            title="CBC board meeting / rate decision",
            event_date=event_date,
            source="Central Bank of the Republic of China (Taiwan)",
            source_url=source_url,
            fetched_at=fetched_at,
            future_mod=future_mod,
            reference_dt=reference_dt,
        ))
    dedup = {}
    for row in out:
        dedup[row["eventDate"]] = row
    return list(dedup.values())


# Registry: shared intake, not per-institution news adapters.
SCHEDULE_SOURCES = (
    {
        "id": "fed_fomc",
        "label": "Fed / FOMC",
        "url": "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm",
        "parser": "fed_fomc",
    },
    {
        "id": "boj_mpm",
        "label": "BOJ",
        "url": "https://www.boj.or.jp/en/mopo/mpmsche_minu/index.htm",
        "parser": "boj_mpm",
    },
    {
        "id": "ecb_gc",
        "label": "ECB",
        "url": "https://www.ecb.europa.eu/press/calendars/mgcgc/html/index.en.html",
        "parser": "ecb_gc",
    },
    {
        "id": "bls_cpi",
        "label": "BLS CPI",
        "url": "https://www.bls.gov/schedule/news_release/cpi.htm",
        "parser": "bls_cpi",
    },
    {
        "id": "bls_empsit",
        "label": "BLS Employment",
        "url": "https://www.bls.gov/schedule/news_release/empsit.htm",
        "parser": "bls_empsit",
    },
    {
        "id": "eia_wpsr",
        "label": "EIA Inventory",
        "url": "https://www.eia.gov/petroleum/supply/weekly/",
        "parser": "eia_wpsr",
    },
    {
        "id": "cbc_board",
        "label": "Taiwan CBC",
        "url": "https://www.cbc.gov.tw/tw/cp-357-189514-82841-1.html",
        "parser": "cbc_board",
    },
)


def parse_source(parser_id, html, source_url, fetched_at, future_mod, reference_dt):
    if parser_id == "fed_fomc":
        return parse_fed_fomc(html, source_url, fetched_at, future_mod, reference_dt)
    if parser_id == "boj_mpm":
        return parse_boj_mpm(html, source_url, fetched_at, future_mod, reference_dt)
    if parser_id == "ecb_gc":
        return parse_ecb_gc(html, source_url, fetched_at, future_mod, reference_dt)
    if parser_id == "bls_cpi":
        return parse_bls_release_schedule(
            html, source_url, fetched_at, future_mod, reference_dt,
            subject="CPI", subject_id="cpi", title="CPI release",
        )
    if parser_id == "bls_empsit":
        return parse_bls_release_schedule(
            html, source_url, fetched_at, future_mod, reference_dt,
            subject="NFP", subject_id="nfp", title="Employment Situation / NFP release",
        )
    if parser_id == "eia_wpsr":
        return parse_eia_wpsr(html, source_url, fetched_at, future_mod, reference_dt)
    if parser_id == "cbc_board":
        return parse_cbc_board(html, source_url, fetched_at, future_mod, reference_dt)
    return []


def collect_official_schedule_candidates(reference_dt=None, sources=None):
    """Fetch+parse all registered official schedules. Never invent dates."""
    future_mod = load_future_module()
    reference_dt = reference_dt or datetime.now(timezone.utc)
    fetched_at = utc_now_iso()
    sources = sources or SCHEDULE_SOURCES
    candidates = []
    per_source = []
    for src in sources:
        url = src["url"]
        label = src["label"]
        entry = {
            "id": src["id"],
            "label": label,
            "url": url,
            "found": False,
            "status": "UNKNOWN",
            "fetchError": None,
            "parsedCount": 0,
            "futureCount": 0,
            "dates": [],
        }
        html, err = fetch_text(url)
        if html is None:
            entry["fetchError"] = err
            entry["status"] = "UNKNOWN"
            per_source.append(entry)
            continue
        rows = parse_source(src["parser"], html, url, fetched_at, future_mod, reference_dt)
        entry["parsedCount"] = len(rows)
        entry["dates"] = sorted({r.get("eventDate") for r in rows if r.get("eventDate")})
        future_rows = [
            r for r in rows
            if r.get("eventDate") and r.get("eventDate") != "UNKNOWN"
            and future_mod.resolve_status(r.get("eventDate"), reference_dt) == "upcoming"
        ]
        entry["futureCount"] = len(future_rows)
        if rows:
            entry["found"] = True
            entry["status"] = "ok"
            candidates.extend(rows)
        else:
            entry["status"] = "UNKNOWN"
        per_source.append(entry)
    return {
        "fetchedAt": fetched_at,
        "referenceDt": reference_dt.date().isoformat(),
        "candidates": candidates,
        "perSource": per_source,
    }


def run_official_schedule_intake(calendar_root=None, reference_dt=None, persist=True):
    """Shared intake entrypoint used by collect-news calendar stage / audits."""
    future_mod = load_future_module()
    calendar_root = calendar_root or DEFAULT_CALENDAR_ROOT
    reference_dt = reference_dt or datetime.now(timezone.utc)
    collected = collect_official_schedule_candidates(reference_dt=reference_dt)
    candidates = collected["candidates"]
    # Prefer future-event-discovery dedup so official rows merge cleanly with existing calendar.
    merged = future_mod.dedup_merge(candidates)
    persisted = False
    if persist and merged:
        future_mod.persist_candidates(merged, calendar_root=calendar_root)
        persisted = True

    return {
        "status": "ok",
        "fetchedAt": collected["fetchedAt"],
        "referenceDt": collected["referenceDt"],
        "perSource": collected["perSource"],
        "candidateCount": len(candidates),
        "mergedCount": len(merged),
        "persisted": persisted,
        "calendarRoot": str(calendar_root).replace("\\", "/"),
        "candidates": merged,
    }


def main(argv):
    persist = "--no-persist" not in argv
    calendar_root = None
    if "--calendar-root" in argv:
        idx = argv.index("--calendar-root")
        if idx + 1 < len(argv):
            calendar_root = argv[idx + 1]
    result = run_official_schedule_intake(calendar_root=calendar_root, persist=persist)
    # Compact stdout for operators / tests
    summary = {
        "status": result["status"],
        "fetchedAt": result["fetchedAt"],
        "candidateCount": result["candidateCount"],
        "mergedCount": result["mergedCount"],
        "persisted": result["persisted"],
        "perSource": [
            {
                "id": s["id"],
                "label": s["label"],
                "status": s["status"],
                "futureCount": s["futureCount"],
                "parsedCount": s["parsedCount"],
            }
            for s in result["perSource"]
        ],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
