# P2-049 — Future Event Discovery Foundation (isolated).
# Does not wire Morning Brief / Today / NI evaluation / fixed adapters.
# Does not enable production Daily Discovery mass runs.
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import sys
import tempfile
from datetime import datetime, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS = os.path.join(ROOT, "scripts")
FIXTURE = os.path.join(ROOT, "tests", "fixtures", "p2-049-future-event-discovery.json")


def load_py(name, filename):
    path = os.path.join(SCRIPTS, filename)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fails = []


def record(name, ok, detail=""):
    status = "PASS" if ok else "FAIL"
    print(status + " " + name + ((" " + detail) if (detail and not ok) else ""))
    if not ok:
        fails.append(name + ": " + (detail or "failed"))


fed = load_py("future_event_discovery", "future-event-discovery.py")


def seed_calendar(root):
    cal = os.path.join(root, "data", "events", "calendar")
    os.makedirs(os.path.join(cal, "by-id"), exist_ok=True)
    for name in ("schemaVersion.json", "event-candidate-v1.contract.json", "index.example.json"):
        src = os.path.join(ROOT, "data", "events", "calendar", name)
        shutil.copy2(src, os.path.join(cal, name))
    return cal


tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2049-")
try:
    cal = seed_calendar(tmp)
    news = fed.load_news_from_fixture(FIXTURE)
    record("T1-fixture-loaded", len(news) >= 8, str(len(news)))

    ref = datetime(2026, 9, 17, 12, 0, 0, tzinfo=timezone.utc)
    result = fed.discover_from_news_list(news, calendar_root=cal, reference_dt=ref, persist=True)
    cands = result.get("candidates") or []
    by_subject = {}
    for row in cands:
        key = str(row.get("subject") or "").lower()
        by_subject.setdefault(key, []).append(row)

    record("T2-candidates-produced", len(cands) >= 5, str(len(cands)))

    # BOJ media report → unverified discovery
    boj_disc = None
    for row in cands:
        title = str(row.get("title") or "").lower()
        subject = str(row.get("subject") or "").lower()
        if "boj" in subject or "boj" in title or "bank of japan" in subject:
            if row.get("provenance") == "discovery" or "market-wire" in str(row.get("sourceUrl") or ""):
                boj_disc = row
            if boj_disc is None:
                boj_disc = row
    # After merge with official BOJ page, BOJ should be verified/official if merged.
    boj_merged = None
    for row in cands:
        blob = (str(row.get("subject") or "") + " " + str(row.get("title") or "")).lower()
        if "boj" in blob or "bank of japan" in blob:
            boj_merged = row
            break
    record(
        "T3-boj-detected",
        boj_merged is not None and boj_merged.get("eventType") == "central_bank",
        str(boj_merged),
    )
    record(
        "T4-boj-official-merge-verified",
        boj_merged is not None
        and boj_merged.get("provenance") == "official"
        and boj_merged.get("confidence") == "verified"
        and "boj.or.jp" in str(boj_merged.get("sourceUrl") or "")
        and len(boj_merged.get("sourceUrls") or []) >= 2,
        str(boj_merged),
    )
    record(
        "T5-boj-date-resolved",
        boj_merged is not None
        and str(boj_merged.get("eventDate") or "") in ("2026-09-18", "2026-09-17")
        and boj_merged.get("eventTime") in ("", None),
        str(boj_merged),
    )

    def has_type_subject(event_type, needle):
        for row in cands:
            blob = (str(row.get("subject") or "") + " " + str(row.get("title") or "")).lower()
            if row.get("eventType") == event_type and needle in blob:
                return row
        return None

    pboc = has_type_subject("central_bank", "pboc") or has_type_subject("central_bank", "people")
    ecb = has_type_subject("central_bank", "ecb")
    cpi = has_type_subject("macro_release", "cpi")
    nfp = has_type_subject("macro_release", "nfp") or has_type_subject("macro_release", "payroll")
    earnings = next((row for row in cands if row.get("eventType") == "earnings"), None)

    record("T6-pboc-same-mechanism", pboc is not None and pboc.get("confidence") == "unverified", str(pboc))
    record("T7-ecb-same-mechanism", ecb is not None and ecb.get("eventType") == "central_bank", str(ecb))
    record(
        "T8-cpi-official-host-verified",
        cpi is not None and cpi.get("provenance") == "official" and cpi.get("confidence") == "verified",
        str(cpi),
    )
    record("T9-nfp-detected", nfp is not None and nfp.get("eventType") == "macro_release", str(nfp))
    record("T10-earnings-detected", earnings is not None, str(earnings))

    # Lifestyle + past hike should not create upcoming calendar noise as verified future.
    titles = [str(row.get("title") or "") for row in cands]
    record(
        "T11-low-value-and-past-filtered",
        not any("dating" in t.lower() for t in titles)
        and not any("raised interest rates to 1.25" in t.lower() for t in titles),
        str(titles),
    )

    # Schema validation
    schema_ok = True
    details = []
    for row in cands:
        ok, reason = fed.validate_candidate(row)
        if not ok:
            schema_ok = False
            details.append(reason)
    record("T12-event-candidate-schema", schema_ok and len(cands) >= 1, str(details))

    # Persist layout
    index = json.loads(open(os.path.join(cal, "index.json"), encoding="utf-8").read())
    record(
        "T13-calendar-store-written",
        isinstance(index.get("events"), dict) and len(index.get("events") or {}) == len(cands),
        str(len(index.get("events") or {})),
    )

    # Date-uncertain for "this week" without weekday
    uncertain = [row for row in cands if row.get("status") == "date-uncertain"]
    record("T14-date-uncertain-allowed", len(uncertain) >= 1, str([(r.get("title"), r.get("eventDate")) for r in uncertain]))

    # No per-institution adapter files
    scripts = os.listdir(SCRIPTS)
    banned = [name for name in scripts if name.lower() in (
        "collect-boj.py", "collect-pboc.py", "collect-ecb.py", "collect-boj-calendar.py",
    ) or name.lower().startswith("collect-boj") or name.lower().startswith("collect-pboc")]
    record("T15-no-institution-adapters", banned == [], str(banned))

    # Brief / Today / NI evaluate / fixed adapters untouched by this feature markers
    brief = open(os.path.join(ROOT, "scripts", "generate-morning-brief.py"), encoding="utf-8").read()
    today_gate = "future-event-discovery" not in brief and "event-candidate-v1" not in brief
    evaluate = open(os.path.join(ROOT, "scripts", "evaluate-news-intelligence.py"), encoding="utf-8").read()
    fed_adapter = open(os.path.join(ROOT, "scripts", "collect-fed-press-rss.py"), encoding="utf-8").read()
    record(
        "T16-no-brief-today-ni-fixed-coupling",
        today_gate
        and "future-event-discovery" not in evaluate
        and "future-event" not in fed_adapter.lower(),
        "unexpected coupling",
    )

    # Dedup: media + official BOJ → one event
    boj_count = sum(
        1 for row in cands
        if "boj" in (str(row.get("subject") or "") + str(row.get("title") or "")).lower()
        or "bank of japan" in (str(row.get("subject") or "") + str(row.get("title") or "")).lower()
    )
    record("T17-boj-dedup-single", boj_count == 1, str(boj_count))

finally:
    shutil.rmtree(tmp, ignore_errors=True)

# Contract file exists in repo
contract_path = os.path.join(ROOT, "data", "events", "calendar", "event-candidate-v1.contract.json")
record("T18-repo-calendar-foundation", os.path.isfile(contract_path), contract_path)

if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)
print("P2-049 FUTURE EVENT DISCOVERY FOUNDATION OK")
raise SystemExit(0)
