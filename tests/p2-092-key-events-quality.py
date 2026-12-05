# P2-092 — Morning Brief Key Events Quality (date reliability).
# Key Events editorial only. No NI / promotion / linking / Discovery query changes.
from __future__ import annotations

import importlib.util
import json
import os
import sys
from datetime import datetime, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS = os.path.join(ROOT, "scripts")
REPORT = os.path.join(ROOT, "tmp", "p2-092-key-events-quality.json")
BRIEF_DATE = "2026-09-20"
BRIEF_PATH = os.path.join(ROOT, "data", "morning-brief.json")


def load_py(name, filename):
    path = os.path.join(SCRIPTS, filename)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fails = []


def record(name, ok, detail=""):
    status = "PASS" if ok else "FAIL"
    print(status + " " + name + ((" " + detail) if detail and not ok else ""))
    if not ok:
        fails.append(name + ": " + (detail or "failed"))


generate = load_py("gen_p2092", "generate-morning-brief.py")

# --- Unit ---
boj_dated = {
    "eventId": "cal:central_bank/boj/2026-09-25",
    "eventType": "central_bank",
    "title": "BOJ rate decision",
    "eventDate": "2026-09-25",
    "confidence": "verified",
    "provenance": "official",
    "status": "upcoming",
    "source": "Bank of Japan",
    "sourceUrl": "https://www.boj.or.jp/en/mopo/mpmsche_minu/index.htm",
}
boj_unknown = {
    "eventId": "cal:central_bank/boj/unknown",
    "eventType": "central_bank",
    "title": "BOJ rate decision",
    "eventDate": "UNKNOWN",
    "confidence": "unverified",
    "provenance": "discovery",
    "status": "date-uncertain",
    "source": "finance.biggo",
    "sourceUrl": "https://finance.biggo.com/x",
}
fed_news = {
    "eventId": "cal:central_bank/fed/unknown",
    "eventType": "central_bank",
    "title": "TAIEX rebounds ahead of US Federal Reserve rate decision",
    "eventDate": "UNKNOWN",
    "confidence": "unverified",
    "provenance": "discovery",
    "status": "date-uncertain",
    "source": "Taiwan News",
    "sourceUrl": "https://www.taiwannews.com.tw/x",
}
corp_unknown = {
    "eventId": "cal:corporate_event/otc/unknown",
    "eventType": "corporate_event",
    "title": "Major corporate event",
    "eventDate": "UNKNOWN",
    "confidence": "unverified",
    "provenance": "discovery",
    "status": "date-uncertain",
    "source": "MOPS 重大訊息 OpenAPI",
    "sourceUrl": "https://mops.twse.com.tw/x",
}
past_fed = {
    "eventId": "cal:central_bank/fed/2026-09-16",
    "eventType": "central_bank",
    "title": "Fed rate decision",
    "eventDate": "2026-09-16",
    "confidence": "unverified",
    "provenance": "discovery",
    "status": "upcoming",
    "source": "InvestingCube",
    "sourceUrl": "https://investingcube.test/x",
}

record("T0-helpers", callable(getattr(generate, "key_event_brief_selectable", None)), "")
record(
    "T1-dated-ok",
    generate.key_event_brief_selectable(boj_dated, BRIEF_DATE) is True
    and generate.format_key_event_when(boj_dated) == "2026-09-25",
    "",
)
record(
    "T2-unknown-when-label",
    generate.format_key_event_when(boj_unknown) == "UNKNOWN"
    and generate.calendar_to_key_event_item(boj_unknown).get("when") == "UNKNOWN",
    "",
)
record(
    "T3-boj-unknown-allowed",
    generate.key_event_brief_selectable(boj_unknown, BRIEF_DATE) is True,
    "",
)
record(
    "T4-news-disguise-blocked",
    generate.key_event_is_current_news_disguised(fed_news) is True
    and generate.key_event_brief_selectable(fed_news, BRIEF_DATE) is False,
    "",
)
record(
    "T5-corp-unknown-not-pad",
    generate.key_event_brief_selectable(corp_unknown, BRIEF_DATE) is False,
    "",
)
record(
    "T6-past-dated-excluded",
    generate.key_event_brief_selectable(past_fed, BRIEF_DATE) is False,
    "",
)
record(
    "T7-no-guess-empty-date",
    generate.format_key_event_when({"eventDate": ""}) == "UNKNOWN"
    and generate.format_key_event_when({"eventDate": None}) == "UNKNOWN",
    "",
)
item_fields = generate.calendar_to_key_event_item(boj_unknown)
record(
    "T8-required-fields",
    item_fields.get("title")
    and item_fields.get("when")
    and item_fields.get("source")
    and item_fields.get("confidence"),
    str(item_fields),
)

# --- Live production ---
before_brief = json.load(open(BRIEF_PATH, encoding="utf-8")) if os.path.isfile(BRIEF_PATH) else {}
before_keys = list(before_brief.get("upcomingEvents") or [])

after_keys = generate.build_key_events(BRIEF_DATE, by_id={}, root=ROOT)

dated_n = sum(1 for i in after_keys if str(i.get("when") or "") not in ("", "UNKNOWN") and i.get("when") != "持續觀察")
unknown_n = sum(1 for i in after_keys if str(i.get("when") or "").upper() == "UNKNOWN")
guessed = []
# Guess = when is a YYYY-MM-DD not present on the calendar row's eventDate
cal_rows = {str(r.get("eventId") or ""): r for r in generate.load_calendar_events(ROOT)}
for item in after_keys:
    eid = str(item.get("eventId") or "")
    when = str(item.get("when") or "")
    row = cal_rows.get(eid) or {}
    row_date = generate.parse_event_date(row.get("eventDate"))
    if when and when != "UNKNOWN" and generate.parse_event_date(when):
        if row_date is None or row_date != when:
            # Item when must equal calendar eventDate (no Brief invention)
            if row_date != generate.parse_event_date(when):
                guessed.append({"eventId": eid, "when": when, "calendarDate": row.get("eventDate")})

news_as_upcoming = [
    i for i in after_keys
    if generate.key_event_is_current_news_disguised({
        "title": str(i.get("title") or "").replace("（尚未官方確認）", ""),
        "eventType": i.get("eventType"),
    })
]

# Pad check: no generic corporate/earnings UNKNOWN fillers
pad_fillers = [
    i for i in after_keys
    if str(i.get("when") or "").upper() == "UNKNOWN"
    and str(i.get("eventType") or "") in ("corporate_event", "earnings", "policy", "market_event", "other")
]

required_ok = all(
    i.get("title") and i.get("when") and i.get("source") and i.get("confidence")
    for i in after_keys
    if i.get("kind") == "calendar-event"
)

record("T9-live-required-fields", required_ok or len(after_keys) == 0, "")
record("T10-no-guess", len(guessed) == 0, str(guessed[:3]))
record("T11-no-news-as-upcoming", len(news_as_upcoming) == 0, str([i.get("title") for i in news_as_upcoming]))
record("T12-no-unknown-pad-fillers", len(pad_fillers) == 0, str([i.get("eventId") for i in pad_fillers]))
record("T13-under-max", len(after_keys) <= 5, str(len(after_keys)))

# Fed/BOJ special check
fed_after = [i for i in after_keys if "fed" in (str(i.get("eventId") or "") + str(i.get("title") or "")).lower()]
boj_after = [i for i in after_keys if "boj" in (str(i.get("eventId") or "") + str(i.get("title") or "")).lower()]
fed_before = [i for i in before_keys if "fed" in (str(i.get("eventId") or "") + str(i.get("title") or "")).lower()]
boj_before = [i for i in before_keys if "boj" in (str(i.get("eventId") or "") + str(i.get("title") or "")).lower()]

# Regression soft: Taiwan/Global selection untouched (spot-check helpers still exist)
record(
    "T14-tw-global-helpers-intact",
    callable(getattr(generate, "collect_market_section_events", None))
    and callable(getattr(generate, "is_low_value_taiwan_admin_filing", None)),
    "",
)

incorrect = {
    "guessedDates": guessed,
    "newsAsUpcoming": [i.get("eventId") for i in news_as_upcoming],
    "unknownPadFillers": [i.get("eventId") for i in pad_fillers],
}
regression_ok = (
    len(guessed) == 0
    and len(news_as_upcoming) == 0
    and len(pad_fillers) == 0
    and len(after_keys) <= 5
    and required_ok
)

ready = regression_ok and all(
    str(i.get("when") or "") not in ("",)
    for i in after_keys
    if i.get("kind") == "calendar-event"
)

verdict = {
    "A_before": [
        {
            "eventId": i.get("eventId"),
            "title": (i.get("title") or "")[:80],
            "when": i.get("when"),
            "source": i.get("source"),
            "confidence": i.get("confidence"),
        }
        for i in before_keys
    ],
    "B_after": [
        {
            "eventId": i.get("eventId"),
            "title": (i.get("title") or "")[:80],
            "when": i.get("when"),
            "source": i.get("source"),
            "confidence": i.get("confidence"),
            "dateStatus": i.get("dateStatus"),
            "eventType": i.get("eventType"),
        }
        for i in after_keys
    ],
    "C_reliableDateCount": dated_n,
    "D_unknownDateCount": unknown_n,
    "E_guessedDates": False if len(guessed) == 0 else guessed,
    "F_currentNewsAsUpcoming": False if len(news_as_upcoming) == 0 else [i.get("title") for i in news_as_upcoming],
    "G_incorrectOrRegression": {"ok": regression_ok, **incorrect},
    "H_readyNext": ready,
    "fedBoj": {
        "beforeFed": len(fed_before),
        "beforeBoj": len(boj_before),
        "afterFed": len(fed_after),
        "afterBoj": len(boj_after),
        "afterFedWhen": [i.get("when") for i in fed_after],
        "afterBojWhen": [i.get("when") for i in boj_after],
    },
}

report = {
    "ok": len(fails) == 0,
    "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    "briefDate": BRIEF_DATE,
    "verdict": verdict,
    "metrics": {
        "A": verdict["A_before"],
        "B": verdict["B_after"],
        "C": verdict["C_reliableDateCount"],
        "D": verdict["D_unknownDateCount"],
        "E": verdict["E_guessedDates"],
        "F": verdict["F_currentNewsAsUpcoming"],
        "G": verdict["G_incorrectOrRegression"],
        "H": verdict["H_readyNext"],
    },
}

os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)
    handle.write("\n")

print("REPORT", REPORT)
print("METRICS", json.dumps(report["metrics"], ensure_ascii=False, indent=2))
if fails:
    print("FAILS", fails)
    print("P2-092 KEY EVENTS QUALITY FAIL")
    sys.exit(1)
print("P2-092 KEY EVENTS QUALITY OK")
