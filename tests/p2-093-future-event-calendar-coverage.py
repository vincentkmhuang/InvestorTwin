# P2-093 — Future Event Calendar Coverage Audit (read-only).
# No production code / adapter / editorial changes.
from __future__ import annotations

import importlib.util
import json
import os
import sys
from collections import Counter
from datetime import datetime, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS = os.path.join(ROOT, "scripts")
REPORT = os.path.join(ROOT, "tmp", "p2-093-future-event-calendar-coverage.json")
BRIEF_DATE = "2026-09-20"


def load_py(name, filename):
    path = os.path.join(SCRIPTS, filename)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


generate = load_py("gen_p2093", "generate-morning-brief.py")
future = load_py("fut_p2093", "future-event-discovery.py")

calendar = generate.load_calendar_events(ROOT)
key_items = generate.build_key_events(BRIEF_DATE, by_id={}, root=ROOT)
sources = json.load(open(os.path.join(ROOT, "data", "news", "sources.json"), encoding="utf-8"))
source_list = sources.get("sources") if isinstance(sources, dict) else sources
if not isinstance(source_list, list):
    source_list = []
source_ids = [s.get("sourceId") for s in source_list if isinstance(s, dict)]

# Fixed adapters present (schedule-capable hosts vs release RSS)
fixed_related = {
    "fed": [s for s in source_ids if s and "fed" in s],
    "bls_cpi": [s for s in source_ids if s and "bls-cpi" in s],
    "bls_emp": [s for s in source_ids if s and "bls-emp" in s],
    "eia": [s for s in source_ids if s and "eia" in s],
    "mops": [s for s in source_ids if s and "mops" in s],
}


def match_family(row, family):
    blob = " ".join([
        str(row.get("eventId") or ""),
        str(row.get("subject") or ""),
        str(row.get("title") or ""),
        str(row.get("eventType") or ""),
        str(row.get("sourceUrl") or ""),
    ]).lower()
    rules = {
        "fed": ("fed", "fomc", "federal reserve", "federal-reserve"),
        "boj": ("boj", "bank of japan", "日銀"),
        "ecb": ("ecb", "european central bank"),
        "bls_cpi": ("cpi", "consumer price"),
        "bls_employment": ("nfp", "nonfarm", "payrolls", "employment situation", "empsit"),
        "eia": ("eia", "crude inventory", "petroleum status", "oil inventory"),
        "tw_export": ("出口", "export orders", "taiwan export"),
        "tw_cbc": ("央行", "cbc", "central bank of the republic of china", "台灣央行"),
        "tw_macro": ("主計總處", "dgbas", "taiwan gdp", "taiwan cpi"),
        "earnings": ("earnings", "營收", "法說", "corporate_event", "corporate event"),
    }
    return any(tok in blob for tok in rules[family])


def classify_row(row):
    elig = generate.calendar_candidate_eligible(row, BRIEF_DATE)
    sel = generate.key_event_brief_selectable(row, BRIEF_DATE)
    day = generate.parse_event_date(row.get("eventDate"))
    if sel:
        layer = "in_key_events"
    elif day is not None and day < BRIEF_DATE:
        layer = "past_dated"
    elif generate.key_event_is_current_news_disguised(row):
        layer = "news_disguise"
    elif elig and not generate.key_event_has_reliable_date(row) and not generate.key_event_unknown_date_allowed(row):
        layer = "unknown_not_allowed_for_key_events"
    elif not elig:
        layer = "not_eligible"
    else:
        layer = "blocked_other"
    return {
        "eventId": row.get("eventId"),
        "eventDate": row.get("eventDate"),
        "status": row.get("status"),
        "provenance": row.get("provenance"),
        "confidence": row.get("confidence"),
        "source": row.get("source"),
        "title": (row.get("title") or "")[:80],
        "layer": layer,
        "selectable": sel,
    }


def family_audit(family, label, worth_default, notes):
    rows = [r for r in calendar if match_family(r, family)]
    classified = [classify_row(r) for r in rows]
    future_dated = [
        c for c in classified
        if generate.parse_event_date(c["eventDate"])
        and generate.parse_event_date(c["eventDate"]) >= BRIEF_DATE
    ]
    unknown = [c for c in classified if str(c["eventDate"] or "").upper() in ("", "UNKNOWN")]
    past = [
        c for c in classified
        if generate.parse_event_date(c["eventDate"])
        and generate.parse_event_date(c["eventDate"]) < BRIEF_DATE
    ]
    in_key = [c for c in classified if c["selectable"]]

    reliable_future = len(future_dated) >= 1 and any(
        c.get("provenance") == "official" or c.get("confidence") == "verified"
        for c in future_dated
    )
    # Discovery-dated future counts as "has a date" but not reliable official
    has_any_future_date = len(future_dated) >= 1

    if reliable_future:
        gap_kind = "covered_reliable"
    elif has_any_future_date:
        gap_kind = "有事件但日期來自 Discovery（非官方可靠）"
    elif past and unknown:
        gap_kind = "有事件但日期過期 + 有候選但日期 UNKNOWN"
    elif past:
        gap_kind = "有事件但日期過期"
    elif unknown and in_key:
        gap_kind = "有候選但日期 UNKNOWN（已進 Key Events）"
    elif unknown:
        gap_kind = "有候選但日期 UNKNOWN（未進 / 被擋）"
    elif not rows:
        if family in ("fed", "bls_cpi", "bls_employment", "eia"):
            gap_kind = "有其他可靠來源（Fixed RSS）但沒有接進 forward calendar"
        elif family.startswith("tw_"):
            gap_kind = "沒有 calendar（detector 亦無台灣央行/出口）"
        elif family == "ecb":
            gap_kind = "沒有 calendar（detector/host 有，prod 無命中）"
        else:
            gap_kind = "沒有 calendar"
    else:
        gap_kind = "有 calendar 但沒有接（未進 Key Events）"

    # Refine fixed-source note
    fixed_note = None
    if family == "fed":
        fixed_note = "Fixed fed-press-rss exists; Sep20 normalized=0; RSS is press not FOMC schedule page"
    elif family == "bls_cpi":
        fixed_note = "Fixed bls-cpi-rss exists; Sep20 normalized=0; release announcements ≠ forward schedule"
    elif family == "bls_employment":
        fixed_note = "Fixed bls-empsit-rss exists; Sep20 normalized=0; not schedule calendar"
    elif family == "eia":
        fixed_note = "Fixed eia-*-rss exist; Sep20 normalized=0; Today-in-Energy/press ≠ weekly inventory calendar"
    elif family.startswith("tw_"):
        fixed_note = "No CBC/export/DGBAS subject patterns in future-event-discovery.py"
    elif family == "ecb":
        fixed_note = "Detector+OFFICIAL_HOST ecb.europa.eu exist; no prod calendar hits"
    elif family == "boj":
        fixed_note = "Detector+OFFICIAL_HOST boj.or.jp exist; prod rows are discovery-only"
    elif family == "earnings":
        fixed_note = "MOPS Fixed feeds corporate/earnings UNKNOWN into calendar; P2-092 blocks Key Events pad"

    sources_seen = sorted({str(c.get("source") or "") for c in classified if c.get("source")})
    if not sources_seen and fixed_note:
        sources_seen = ["(none in calendar)"]

    return {
        "family": family,
        "label": label,
        "A_reliableFutureDate": bool(reliable_future),
        "A_anyFutureDateInCalendar": has_any_future_date,
        "B_sources": sources_seen or ["NONE"],
        "B_fixedNote": fixed_note,
        "C_inCalendar": len(rows) >= 1,
        "C_calendarCount": len(rows),
        "D_inKeyEvents": len(in_key) >= 1,
        "D_keyEventSamples": [
            {"eventId": c["eventId"], "when": c["eventDate"], "title": c["title"]}
            for c in in_key
        ],
        "E_blockerLayer": gap_kind,
        "E_rowLayers": Counter(c["layer"] for c in classified),
        "F_worthFilling": worth_default,
        "notes": notes,
        "rows": classified,
    }


families = [
    family_audit(
        "fed", "Fed / FOMC", True,
        "Need official FOMC meeting dates; Discovery past/news-disguise only",
    ),
    family_audit(
        "boj", "BOJ", True,
        "Key Events keeps UNKNOWN watch; still no official forward date",
    ),
    family_audit(
        "ecb", "ECB", True,
        "No production calendar rows despite shared detector",
    ),
    family_audit(
        "bls_cpi", "BLS CPI", True,
        "No forward CPI schedule; Fixed CPI RSS is post-release oriented",
    ),
    family_audit(
        "bls_employment", "BLS Employment / NFP", True,
        "No forward Employment schedule in calendar",
    ),
    family_audit(
        "eia", "EIA crude / inventory", True,
        "No weekly inventory calendar coverage",
    ),
    family_audit(
        "tw_export", "Taiwan exports", False,
        "Nice-to-have; not in current Future Event detector scope",
    ),
    family_audit(
        "tw_cbc", "Taiwan CBC", True,
        "Material for Taiwan Brief Key watch; no detector/calendar",
    ),
    family_audit(
        "tw_macro", "Taiwan macro stats", False,
        "Secondary vs CBC/Fed/BLS; no coverage today",
    ),
    family_audit(
        "earnings", "Earnings / corporate", False,
        "MOPS UNKNOWN correctly blocked from Key Events; do not pad",
    ),
]

# Aggregate stats
prov = Counter(r.get("provenance") for r in calendar)
official_urls = sum(
    1 for r in calendar
    if future.is_official_url(r.get("sourceUrl") or "")
)

worth = [f for f in families if f["F_worthFilling"]]
not_worth = [f for f in families if not f["F_worthFilling"]]

verdict = {
    "A_maxGap": (
        "Official forward calendars missing for Fed/FOMC, BOJ, ECB, BLS CPI/Employment, EIA inventory "
        "— production calendar is 100% discovery/unverified; zero official schedule URLs"
    ),
    "B_rootCause": (
        "Future Event Discovery only extracts candidates from collected news text; "
        "Fixed Fed/BLS/EIA adapters are release/press RSS (often empty; not schedule pages); "
        "no per-institution calendar ingest (by design); "
        "Discovery-extracted dates are often article/meeting-day residue that go past_dated by Brief day; "
        "P2-092 correctly blocks news-disguise and UNKNOWN pad — leaving almost no Key Events"
    ),
    "C_worthFilling": [f["label"] for f in worth],
    "D_notWorthFilling": [f["label"] for f in not_worth],
    "E_minimalNextStep": (
        "P2-094｜Official Schedule Evidence Intake (no new CB adapters): "
        "ingest verifiable forward dates from existing official schedule pages/feeds "
        "(Fed FOMC calendar, BOJ, ECB, BLS release schedule, EIA weekly) "
        "into Event Calendar with provenance=official — without guessing dates or relaxing Key Events gates"
    ),
    "F_readyNext": True,
}

report = {
    "ok": True,
    "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    "briefDate": BRIEF_DATE,
    "inventory": {
        "calendarCount": len(calendar),
        "provenance": dict(prov),
        "officialSourceUrls": official_urls,
        "keyEventsCount": len(key_items),
        "keyEvents": [
            {"eventId": i.get("eventId"), "when": i.get("when"), "source": i.get("source")}
            for i in key_items
        ],
        "detectorSubjects": [s[1] for s in future.SUBJECT_PATTERNS],
        "officialHosts": list(future.OFFICIAL_HOSTS),
        "fixedRelatedAdapters": fixed_related,
    },
    "families": families,
    "verdict": verdict,
    "metrics": {
        "A": verdict["A_maxGap"],
        "B": verdict["B_rootCause"],
        "C": verdict["C_worthFilling"],
        "D": verdict["D_notWorthFilling"],
        "E": verdict["E_minimalNextStep"],
        "F": verdict["F_readyNext"],
    },
}

os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)
    handle.write("\n")

print("REPORT", REPORT)
print("INVENTORY", json.dumps(report["inventory"], ensure_ascii=False, indent=2))
print("FAMILIES")
for f in families:
    print(
        f["label"],
        "| reliable?", f["A_reliableFutureDate"],
        "| cal", f["C_inCalendar"],
        "| key", f["D_inKeyEvents"],
        "|", f["E_blockerLayer"],
        "| worth", f["F_worthFilling"],
    )
print("METRICS", json.dumps(report["metrics"], ensure_ascii=False, indent=2))
print("P2-093 FUTURE EVENT CALENDAR COVERAGE AUDIT OK")
