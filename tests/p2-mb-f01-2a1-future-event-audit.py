# -*- coding: utf-8 -*-
"""
P2-MB-F01 Step 2A.1 — Future-event contamination audit (read-only vs production logic).
Does not modify production modules; only loads and evaluates current compute_handoff_as_of.
briefDate is injected from each fixture (same call shape as the Daily Update gate),
so results do not depend on the wall clock. Any failed assertion exits 1.
"""
from __future__ import annotations

import copy
import importlib.util
import json
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures"
REQUIRED_EXPECT = ("handoffAsOf", "contentLagDays", "status")


def load_fresh():
    path = ROOT / "scripts" / "morning-brief-handoff-freshness.py"
    spec = importlib.util.spec_from_file_location("mb_f01_audit", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def to_day(value):
    text = str(value or "").strip()[:10]
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def event_day(event):
    if not isinstance(event, dict):
        return None
    return to_day(event.get("when") or event.get("eventDate") or event.get("asOf"))


def run_case(mod, fixture_path):
    data = json.loads(Path(fixture_path).read_text(encoding="utf-8"))
    brief = data["briefDate"]
    brief_day = to_day(brief)
    handoff = data["handoff"]
    pipe = data.get("pipelineStatus") or "ok"
    expect = data.get("expect") or {}
    details = []
    future_failed = False

    def check(ok, message, future=False):
        nonlocal future_failed
        if not ok:
            details.append(message)
            if future:
                future_failed = True

    missing = [key for key in REQUIRED_EXPECT if key not in expect]
    check(not missing, f"fixture expect missing {missing}")
    check(brief_day is not None, f"invalid briefDate={brief}")

    as_of = mod.compute_handoff_as_of(handoff, brief_date=brief)
    classified = mod.classify_handoff_freshness(brief, handoff, pipe)
    future_days = sorted(
        {d.isoformat() for d in (event_day(e) for e in handoff.get("events") or []) if d and brief_day and d > brief_day}
    )

    # handoffAsOf
    if "handoffAsOf" in expect:
        check(as_of == expect["handoffAsOf"], f"handoffAsOf want={expect['handoffAsOf']} got={as_of}")
        check(
            classified.get("handoffAsOf") == expect["handoffAsOf"],
            f"classify.handoffAsOf want={expect['handoffAsOf']} got={classified.get('handoffAsOf')}",
        )

    # Future-event exclusion
    as_of_day = to_day(as_of)
    check(
        as_of_day is not None and brief_day is not None and as_of_day <= brief_day,
        f"CONTAMINATED handoffAsOf={as_of} later than briefDate={brief}",
        future=True,
    )
    check(as_of not in future_days, f"CONTAMINATED handoffAsOf={as_of} equals future event day", future=True)
    if "handoffAsOfMustNotBe" in expect:
        check(as_of != expect["handoffAsOfMustNotBe"], f"CONTAMINATED handoffAsOf={as_of}", future=True)
    if brief_day is not None:
        probe_day = (brief_day + timedelta(days=5)).isoformat()
        probe = copy.deepcopy(handoff)
        probe.setdefault("events", []).append(
            {"eventId": "evt-audit-future-probe", "when": probe_day, "what": "audit future probe"}
        )
        probe_as_of = mod.compute_handoff_as_of(probe, brief_date=brief)
        probe_status = mod.classify_handoff_freshness(brief, probe, pipe).get("status")
        check(
            probe_as_of == as_of,
            f"CONTAMINATED future probe {probe_day} changed handoffAsOf {as_of}->{probe_as_of}",
            future=True,
        )
        check(
            probe_status == classified.get("status"),
            f"CONTAMINATED future probe {probe_day} changed status {classified.get('status')}->{probe_status}",
            future=True,
        )

    # Status classification
    if "status" in expect:
        check(classified.get("status") == expect["status"], f"status want={expect['status']} got={classified.get('status')}")
    if "statusMustNotBe" in expect:
        check(
            classified.get("status") != expect["statusMustNotBe"],
            f"statusMustNotBe={expect['statusMustNotBe']} got={classified.get('status')}",
        )
    if "contentLagDays" in expect:
        check(
            classified.get("contentLagDays") == expect["contentLagDays"],
            f"lag want={expect['contentLagDays']} got={classified.get('contentLagDays')}",
        )

    return {
        "id": data.get("id"),
        "ok": not details,
        "briefDate": brief,
        "handoffAsOf": as_of,
        "futureEventDays": future_days,
        "status": classified.get("status"),
        "contentLagDays": classified.get("contentLagDays"),
        "futureEventContamination": future_failed,
        "details": details,
        "expectReason": expect.get("reason"),
    }


def main():
    mod = load_fresh()
    fixtures = [
        FIX / "p2-mb-f01-2a1-future-event-contamination.json",
        FIX / "p2-mb-f01-2a1-past-current-event.json",
        FIX / "p2-mb-f01-2a1-news-stale-plus-future-calendar.json",
    ]
    results = []
    for path in fixtures:
        row = run_case(mod, path)
        results.append(row)
        label = "PASS" if row["ok"] else "FAIL"
        print(
            f"{label} {row['id']} | briefDate={row['briefDate']} handoffAsOf={row['handoffAsOf']} "
            f"status={row['status']} lag={row['contentLagDays']} futureEvents={row['futureEventDays']}"
            + ((" | " + "; ".join(row["details"])) if row["details"] else "")
        )

    passed = sum(1 for r in results if r["ok"])
    failed = len(results) - passed
    contamination = any(r["futureEventContamination"] for r in results)
    report = {
        "ok": failed == 0,
        "passed": passed,
        "failed": failed,
        "futureEventContamination": contamination,
        "needsStep2AFix": contamination,
        "results": results,
    }
    out = ROOT / "tmp" / "p2-mb-f01-2a1-future-event-audit.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("REPORT", out)
    print("FUTURE_EVENT_CONTAMINATION", contamination)
    print("NEEDS_STEP_2A_FIX", contamination)
    print(f"SUMMARY PASS={passed} FAIL={failed}")
    if failed:
        print("P2-MB-F01 STEP2A1 FUTURE EVENT AUDIT FAIL")
        return 1
    print("P2-MB-F01 STEP2A1 FUTURE EVENT AUDIT OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
