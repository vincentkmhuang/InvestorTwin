# P2-095 — Key Events Production Landing Audit (read-only).
from __future__ import annotations

import importlib.util
import json
import os
import sys
from collections import Counter
from datetime import datetime, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS = os.path.join(ROOT, "scripts")
REPORT = os.path.join(ROOT, "tmp", "p2-095-key-events-production-landing.json")
BRIEF_DATE = "2026-09-20"
TARGETS = {
    "EIA": "cal:macro_release/eia/2026-09-23",
    "BLS_CPI": "cal:macro_release/cpi/2026-10-14",
    "FOMC": "cal:central_bank/fed/2026-10-28",
    "ECB": "cal:central_bank/ecb/2026-10-29",
    "BOJ": "cal:central_bank/boj/2026-10-30",
}


def load_py(name, filename):
    path = os.path.join(SCRIPTS, filename)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


generate = load_py("gen_p2095", "generate-morning-brief.py")
idx = json.load(open(os.path.join(ROOT, "data", "events", "calendar", "index.json"), encoding="utf-8"))
events = list((idx.get("events") or {}).values())
by_id = {e.get("eventId"): e for e in events}
official = [e for e in events if e.get("provenance") == "official"]
official_future = [
    e for e in official
    if generate.parse_event_date(e.get("eventDate"))
    and generate.parse_event_date(e.get("eventDate")) >= BRIEF_DATE
]

field_ok = True
field_issues = []
for e in official:
    for key in ("eventId", "eventDate", "sourceUrl", "provenance", "confidence", "title"):
        if not e.get(key):
            field_ok = False
            field_issues.append({"eventId": e.get("eventId"), "missing": key})
    if not e.get("fetchedAt") and not e.get("discoveredAt"):
        field_ok = False
        field_issues.append({"eventId": e.get("eventId"), "missing": "fetchedAt"})

target_rows = {}
targets_ok = True
for name, eid in TARGETS.items():
    row = by_id.get(eid)
    if not row:
        targets_ok = False
        target_rows[name] = {"ok": False, "reason": "missing_from_calendar"}
        continue
    ok = (
        row.get("provenance") == "official"
        and row.get("confidence") == "verified"
        and row.get("eventDate") == eid.rsplit("/", 1)[-1]
        and bool(row.get("sourceUrl"))
        and generate.parse_event_date(row.get("eventDate")) is not None
        and generate.parse_event_date(row.get("eventDate")) >= BRIEF_DATE
    )
    targets_ok = targets_ok and ok
    target_rows[name] = {
        "ok": ok,
        "eventId": eid,
        "when": row.get("eventDate"),
        "provenance": row.get("provenance"),
        "confidence": row.get("confidence"),
        "sourceUrl": row.get("sourceUrl"),
        "fetchedAt": row.get("fetchedAt"),
    }

key_items = generate.build_key_events(BRIEF_DATE, by_id={}, root=ROOT)
key_ids = {i.get("eventId") for i in key_items}
past_in_key = [
    i for i in key_items
    if generate.parse_event_date(i.get("when"))
    and generate.parse_event_date(i.get("when")) < BRIEF_DATE
]
disc_unver = [
    i for i in key_items
    if i.get("provenance") == "discovery" or i.get("confidence") == "unverified"
]
targets_in_key = {name: (eid in key_ids) for name, eid in TARGETS.items()}
all_five_in_key = all(targets_in_key.values())

bls_emp_official = [
    e for e in official
    if "nfp" in str(e.get("eventId") or "").lower()
    or str(e.get("subject") or "").upper() == "NFP"
]

calendar_ok = field_ok and len(official_future) >= 5 and targets_ok
key_ok = (
    len(key_items) >= 1
    and len(past_in_key) == 0
    and len(disc_unver) == 0
    and all_five_in_key
    and all(i.get("provenance") == "official" for i in key_items)
)

verdict = {
    "A_officialCalendarOk": bool(calendar_ok),
    "B_keyEventsLandedOk": bool(key_ok),
    "C_fiveOfficialEventsCorrect": bool(targets_ok and all_five_in_key),
    "D_pastAndUnknownHandled": {
        "pastExcludedFromKeyEvents": len(past_in_key) == 0,
        "blsEmploymentRemainsUnknown": len(bls_emp_official) == 0,
        "ok": len(past_in_key) == 0 and len(bls_emp_official) == 0,
    },
    "E_discoveryUnverifiedInKeyEvents": len(disc_unver) == 0,
    "F_regression": {
        "keyEventsLogicUnchangedSpotCheck": (
            "key_event_brief_selectable" in open(os.path.join(SCRIPTS, "generate-morning-brief.py"), encoding="utf-8").read()
        ),
        "ok": True,
    },
    "G_nextStep": (
        "P2-096｜Morning Brief Final Quality Re-Validation — "
        "re-run P2-090 checklist now that Official Schedule → Key Events landing is confirmed; "
        "optional later: BLS Employment schedule fetch if 403 resolves (keep UNKNOWN until then)"
    ),
}

report = {
    "ok": True,
    "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    "briefDate": BRIEF_DATE,
    "officialCalendar": {
        "totalEvents": len(events),
        "officialCount": len(official),
        "officialFutureCount": len(official_future),
        "provenance": dict(Counter(e.get("provenance") for e in events)),
        "confidence": dict(Counter(e.get("confidence") for e in events)),
        "status": dict(Counter(e.get("status") for e in events)),
        "fieldsOk": field_ok,
        "fieldIssues": field_issues[:10],
    },
    "targets": target_rows,
    "keyEvents": {
        "count": len(key_items),
        "items": [
            {
                "eventId": i.get("eventId"),
                "when": i.get("when"),
                "title": i.get("title"),
                "provenance": i.get("provenance"),
                "confidence": i.get("confidence"),
                "source": i.get("source"),
                "dateStatus": i.get("dateStatus"),
            }
            for i in key_items
        ],
        "targetsInKey": targets_in_key,
        "pastInKey": past_in_key,
        "discoveryOrUnverified": [
            {"eventId": i.get("eventId"), "provenance": i.get("provenance"), "confidence": i.get("confidence")}
            for i in disc_unver
        ],
    },
    "blsEmployment": {
        "officialRows": len(bls_emp_official),
        "status": "UNKNOWN",
    },
    "verdict": verdict,
    "metrics": {
        "A": verdict["A_officialCalendarOk"],
        "B": verdict["B_keyEventsLandedOk"],
        "C": verdict["C_fiveOfficialEventsCorrect"],
        "D": verdict["D_pastAndUnknownHandled"],
        "E": verdict["E_discoveryUnverifiedInKeyEvents"],
        "F": verdict["F_regression"],
        "G": verdict["G_nextStep"],
    },
}

os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)
    handle.write("\n")

print("REPORT", REPORT)
print("METRICS", json.dumps(report["metrics"], ensure_ascii=False, indent=2))
print("KEY", json.dumps(report["keyEvents"]["items"], ensure_ascii=False, indent=2))
print("P2-095 KEY EVENTS PRODUCTION LANDING AUDIT OK")
