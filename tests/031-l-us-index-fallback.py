# 031-L unit checks for US-index Stooq -> FRED fallback. No network.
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


CATALOG_EXPECT = (
    ("us-index-nasdaq", "NASDAQCOM", "Nasdaq", "ndq.us"),
    ("us-index-spx", "SP500", "SPX", "^spx"),
    ("us-index-dji", "DJIA", "DJI", "^dji"),
    ("us-index-sox", "NASDAQSOX", "SOX", "^sox"),
)
FRED_INDEX_IDS = {row[1] for row in CATALOG_EXPECT}


def stooq_fail(_symbol):
    raise ValueError("stooq returned HTML challenge, not CSV")


def stooq_ok(_symbol):
    return {"observations": [{"date": "2026-08-25", "value": 111.0}]}


def fred_index_ok(_series_id):
    return {"observations": [{"date": "2026-08-25", "value": 222.0}]}


def fred_stale(_series_id):
    return {"observations": [{"date": "2026-08-21", "value": 333.0}]}


def fred_fail(_series_id):
    raise ValueError("fred unavailable")


def fred_empty(_series_id):
    return {"observations": []}


def fred_yields(_series_id):
    return {"observations": [{"date": "2026-08-25", "value": 4.20}]}


def twse_fail(*_args, **_kwargs):
    raise ValueError("twse skipped")


for source_id, fred_id, instrument, stooq in CATALOG_EXPECT:
    cat = mod.SOURCE_CATALOG[source_id]
    record(
        "catalog-" + source_id,
        cat.get("fredId") == fred_id
        and cat.get("stooq") == stooq
        and cat.get("instrument") == instrument
        and cat.get("source") == "us-index",
        "unexpected catalog entry",
    )

fred_called = []


def fred_must_not(series_id):
    fred_called.append(series_id)
    return fred_index_ok(series_id)


mod.live_stooq = stooq_ok
mod.live_fred = fred_must_not
payload = mod.fetch_live("us-index-nasdaq", "2026-08-25")
record(
    "primary-wins",
    payload.get("provider") == "stooq"
    and payload["observations"][0]["value"] == 111.0
    and not fred_called,
    "fred was called or primary payload missing",
)

mod.live_stooq = stooq_fail
mod.live_fred = fred_index_ok
payload = mod.fetch_live("us-index-spx", "2026-08-25")
record(
    "fallback-fred",
    payload.get("provider") == "fred" and payload["observations"][0]["value"] == 222.0,
    "fallback did not return FRED observations",
)

mod.live_stooq = stooq_fail
mod.live_fred = fred_fail
try:
    mod.fetch_live("us-index-dji", "2026-08-25")
    record("both-fail", False, "did not raise")
except Exception as exc:
    text = str(exc)
    record("both-fail", "stooq" in text and "fred" in text, text)

mod.live_stooq = stooq_fail
mod.live_fred = fred_empty
try:
    mod.fetch_live("us-index-sox", "2026-08-25")
    record("fallback-empty", False, "empty FRED payload was treated as success")
except Exception as exc:
    record("fallback-empty", "fred" in str(exc), str(exc))

mod.live_twse_taiex = twse_fail
mod.live_twse_institutional = twse_fail


def live_fred_split(series_id):
    if series_id in FRED_INDEX_IDS:
        return fred_fail(series_id)
    return fred_yields(series_id)


mod.live_stooq = stooq_fail
mod.live_fred = live_fred_split
items = {row["sourceId"]: row for row in mod.collect_live("2026-08-25")}
for source_id in (row[0] for row in CATALOG_EXPECT):
    rec = items[source_id]
    record(
        "collect-unavail-" + source_id,
        rec["status"] == "unavailable" and rec.get("payload") is None,
        "expected unavailable with no payload",
    )


def live_fred_fallback(series_id):
    if series_id in FRED_INDEX_IDS:
        return fred_index_ok(series_id)
    return fred_yields(series_id)


mod.live_stooq = stooq_fail
mod.live_fred = live_fred_fallback
items = {row["sourceId"]: row for row in mod.collect_live("2026-08-25")}
for source_id in (row[0] for row in CATALOG_EXPECT):
    rec = items[source_id]
    payload = rec.get("payload") or {}
    record(
        "collect-fallback-" + source_id,
        rec["status"] == "ok"
        and payload.get("provider") == "fred"
        and payload.get("observations")
        and payload["observations"][0]["value"] == 222.0,
        "fallback collect did not keep FRED value",
    )

mod.live_stooq = stooq_fail
mod.live_fred = lambda series_id: fred_stale(series_id) if series_id in FRED_INDEX_IDS else fred_yields(series_id)
payload = mod.fetch_live("us-index-nasdaq", "2026-08-25")
record(
    "fallback-keeps-older-asof",
    payload.get("provider") == "fred" and payload["observations"][0]["date"] == "2026-08-21",
    "fallback rewrote asOf",
)

if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)
print("031-L FALLBACK UNIT OK")
raise SystemExit(0)
