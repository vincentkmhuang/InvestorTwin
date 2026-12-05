# 031-M-1 unit checks for TWSE previous-session lookback. No network.
import importlib.util
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
COLLECT = os.path.join(ROOT, "scripts", "collect-evidence.py")
spec = importlib.util.spec_from_file_location("collect_evidence", COLLECT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

fails = []


def record(name, ok, detail=""):
    status = "PASS" if ok else "FAIL"
    print(status + " " + name + ((" " + detail) if (detail and not ok) else ""))
    if not ok:
        fails.append(name + ": " + detail)


dates = mod.twse_session_dates("2026-08-27")
record(
    "lookback-order",
    dates[:3] == ["2026-08-27", "2026-08-26", "2026-08-25"]
    and "2026-08-22" not in dates
    and "2026-08-21" in dates,
    str(dates),
)

taiex_calls = []


def taiex_today_missing(day):
    taiex_calls.append(day)
    if day == "2026-08-27":
        raise ValueError("TAIEX observation date/value not found in source")
    if day == "2026-08-26":
        return {"observations": [{"date": "2026-08-26", "value": 44900.5}]}
    raise ValueError("no session")


mod.live_twse_taiex = taiex_today_missing
payload = mod.fetch_live("twse-taiex", "2026-08-27")
record(
    "previous-session-asof",
    payload["observations"][0]["date"] == "2026-08-26"
    and payload["observations"][0]["value"] == 44900.5
    and payload["observations"][0]["date"] != "2026-08-27",
    str(payload),
)
record(
    "tries-expected-first",
    taiex_calls[:2] == ["2026-08-27", "2026-08-26"],
    str(taiex_calls),
)

same_calls = []


def taiex_same_day(day):
    same_calls.append(day)
    return {"observations": [{"date": day, "value": 45100.0}]}


mod.live_twse_taiex = taiex_same_day
payload = mod.fetch_live("twse-taiex", "2026-08-27")
record(
    "same-day-wins",
    payload["observations"][0]["date"] == "2026-08-27"
    and same_calls == ["2026-08-27"],
    str(same_calls),
)

mod.live_twse_taiex = lambda day: (_ for _ in ()).throw(ValueError("TAIEX observation date/value not found in source"))
try:
    mod.fetch_live("twse-taiex", "2026-08-27")
    record("all-sessions-fail", False, "did not raise")
except Exception as exc:
    text = str(exc)
    record("all-sessions-fail", "no session in lookback" in text and "2026-08-27" in text, text)


def taiex_rewrite(day):
    return {"observations": [{"date": "2026-08-27", "value": 1.0}]}


mod.live_twse_taiex = lambda day: (
    (_ for _ in ()).throw(ValueError("missing"))
    if day == "2026-08-27"
    else {"observations": [{"date": "2026-08-26", "value": 44900.5}]}
)
payload = mod.fetch_live("twse-taiex", "2026-08-27")
record("does-not-rewrite-asof", payload["observations"][0]["date"] == "2026-08-26")

inst_calls = []


def inst_today_missing(day):
    inst_calls.append(day)
    if day == "2026-08-27":
        raise ValueError("institutional observation date/value not found in source")
    if day == "2026-08-26":
        return {
            "observations": [{
                "date": "2026-08-26",
                "value": -20.0,
                "foreign": -20.0,
                "trust": 5.0,
                "dealer": 2.0,
            }]
        }
    raise ValueError("no session")


mod.live_twse_institutional = inst_today_missing
payload = mod.fetch_live("twse-institutional", "2026-08-27")
record(
    "institutional-previous-session",
    payload["observations"][0]["date"] == "2026-08-26"
    and payload["observations"][0]["foreign"] == -20.0
    and inst_calls[0] == "2026-08-27",
    str(payload),
)

if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)
print("031-M-1 TWSE PREVIOUS SESSION UNIT OK")
raise SystemExit(0)
