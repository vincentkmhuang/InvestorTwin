#!/usr/bin/env python3
"""Taiwan Stock Daily OHLCV Fetcher (Free Public Sources + Local Cache).

Zero external pip dependencies.
- Primary: Yahoo Finance public chart API (Adjusted OHLCV for Taiwan ex-dividend splits)
- Fallback: Official TWSE (listed) / TPEx (OTC) monthly daily-bar endpoints (tagged unadjusted)
- Local Cache: labs/key-price/_cache/ohlcv_<ticker>.json (12-hour TTL, gitignored per D-007)
"""
from __future__ import annotations

import datetime
import json
import os
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request

from tw_stock_catalog import CACHE_DIR, resolve_stock

TAIPEI_TZ = datetime.timezone(datetime.timedelta(hours=8))
OHLCV_TTL_SECONDS = 12 * 3600


def _http_get_json(url: str, timeout: int = 15):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0 Safari/537.36",
            "Accept": "application/json,text/plain,*/*",
        },
    )
    ctx = ssl.create_default_context()
    ctx.verify_flags &= ~getattr(ssl, "VERIFY_X509_STRICT", 0)
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
        raw = resp.read().decode("utf-8-sig", errors="replace")
        return json.loads(raw)


def _fetch_yahoo_ohlcv(symbol: str, range_str: str = "2y") -> list[dict]:
    encoded = urllib.parse.quote(symbol, safe="")
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{encoded}?range={range_str}&interval=1d&events=div%2Csplit"
    data = _http_get_json(url, timeout=15)
    chart = data.get("chart") or {}
    if chart.get("error"):
        raise RuntimeError(f"Yahoo Finance error for {symbol}: {chart['error']}")
    results = chart.get("result") or []
    if not results:
        raise RuntimeError(f"Yahoo Finance returned empty result for {symbol}")
    res0 = results[0]
    timestamps = res0.get("timestamp") or []
    ind = res0.get("indicators") or {}
    quote = (ind.get("quote") or [{}])[0]
    adj_arr = ((ind.get("adjclose") or [{}])[0]).get("adjclose") or []

    opens = quote.get("open") or []
    highs = quote.get("high") or []
    lows = quote.get("low") or []
    closes = quote.get("close") or []
    volumes = quote.get("volume") or []

    bars: list[dict] = []
    seen_dates: set[str] = set()
    for i, ts in enumerate(timestamps):
        if ts is None or i >= len(closes):
            continue
        o = opens[i] if i < len(opens) else None
        h = highs[i] if i < len(highs) else None
        l = lows[i] if i < len(lows) else None
        c = closes[i]
        v = volumes[i] if i < len(volumes) else 0
        if c is None or o is None or h is None or l is None or c <= 0:
            continue
        adj_c = adj_arr[i] if (i < len(adj_arr) and adj_arr[i] is not None and adj_arr[i] > 0) else c
        factor = float(adj_c) / float(c) if float(c) > 0 else 1.0
        # Sanity bound factor against corrupt spikes
        if factor <= 0.1 or factor >= 10.0:
            factor = 1.0
        dt = datetime.datetime.fromtimestamp(int(ts), tz=TAIPEI_TZ).strftime("%Y-%m-%d")
        if dt in seen_dates:
            continue
        seen_dates.add(dt)
        adj_o = round(float(o) * factor, 2)
        adj_h = round(float(h) * factor, 2)
        adj_l = round(float(l) * factor, 2)
        adj_cl = round(float(c) * factor, 2)
        # Ensure OHLC ordering invariants after rounding
        adj_h = max(adj_h, adj_o, adj_cl)
        adj_l = min(adj_l, adj_o, adj_cl)
        bars.append({
            "date": dt,
            "open": adj_o,
            "high": adj_h,
            "low": adj_l,
            "close": adj_cl,
            "rawClose": round(float(c), 2),
            "volume": int(v or 0),
        })
    bars.sort(key=lambda x: x["date"])
    if len(bars) < 30:
        raise RuntimeError(f"Insufficient daily bars from Yahoo Finance for {symbol} ({len(bars)} bars)")
    return bars


def _parse_roc_date(roc_str: str) -> str | None:
    parts = str(roc_str or "").strip().replace("-", "/").split("/")
    if len(parts) != 3:
        return None
    try:
        y = int(parts[0])
        if y < 1900:
            y += 1911
        m = int(parts[1])
        d = int(parts[2])
        return f"{y:04d}-{m:02d}-{d:02d}"
    except ValueError:
        return None


def _clean_num(val) -> float | None:
    s = str(val or "").replace(",", "").strip()
    if not s or s in ("--", "-", "X0.00"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _month_starts(months_back: int = 14) -> list[datetime.date]:
    now = datetime.datetime.now(TAIPEI_TZ).date()
    y, m = now.year, now.month
    out = []
    for _ in range(months_back):
        out.append(datetime.date(y, m, 1))
        m -= 1
        if m == 0:
            m = 12
            y -= 1
    out.reverse()
    return out


def _fetch_twse_fallback(ticker: str, months_back: int = 14) -> list[dict]:
    bars: list[dict] = []
    seen: set[str] = set()
    for md in _month_starts(months_back):
        url = f"https://www.twse.com.tw/rwd/zh/afterTrading/STOCK_DAY?date={md.strftime('%Y%m%d')}&stockNo={urllib.parse.quote(ticker)}&response=json"
        try:
            payload = _http_get_json(url, timeout=10)
            for row in (payload.get("data") or []):
                if not isinstance(row, list) or len(row) < 7:
                    continue
                dt = _parse_roc_date(row[0])
                vol = _clean_num(row[1])
                o = _clean_num(row[3])
                h = _clean_num(row[4])
                l = _clean_num(row[5])
                c = _clean_num(row[6])
                if not dt or dt in seen or None in (o, h, l, c) or c <= 0:
                    continue
                seen.add(dt)
                bars.append({
                    "date": dt,
                    "open": round(o, 2),
                    "high": round(h, 2),
                    "low": round(l, 2),
                    "close": round(c, 2),
                    "rawClose": round(c, 2),
                    "volume": int(vol or 0),
                })
        except Exception:
            continue
        time.sleep(0.25)
    bars.sort(key=lambda x: x["date"])
    if len(bars) < 30:
        raise RuntimeError(f"TWSE fallback returned insufficient bars ({len(bars)}) for {ticker}")
    return bars


def _fetch_tpex_fallback(ticker: str, months_back: int = 14) -> list[dict]:
    bars: list[dict] = []
    seen: set[str] = set()
    for md in _month_starts(months_back):
        url = f"https://www.tpex.org.tw/www/zh-tw/afterTrading/tradingStock?date={md.strftime('%Y/%m/%d')}&code={urllib.parse.quote(ticker)}&response=json"
        try:
            payload = _http_get_json(url, timeout=10)
            tables = payload.get("tables") or []
            rows = (tables[0].get("data") if tables and isinstance(tables[0], dict) else None) or payload.get("aaData") or []
            for row in rows:
                if not isinstance(row, list) or len(row) < 7:
                    continue
                dt = _parse_roc_date(row[0])
                vol_lots = _clean_num(row[1])  # TPEx reports in thousand shares (張)
                o = _clean_num(row[3])
                h = _clean_num(row[4])
                l = _clean_num(row[5])
                c = _clean_num(row[6])
                if not dt or dt in seen or None in (o, h, l, c) or c <= 0:
                    continue
                seen.add(dt)
                bars.append({
                    "date": dt,
                    "open": round(o, 2),
                    "high": round(h, 2),
                    "low": round(l, 2),
                    "close": round(c, 2),
                    "rawClose": round(c, 2),
                    "volume": int((vol_lots or 0) * 1000),
                })
        except Exception:
            continue
        time.sleep(0.25)
    bars.sort(key=lambda x: x["date"])
    if len(bars) < 30:
        raise RuntimeError(f"TPEx fallback returned insufficient bars ({len(bars)}) for {ticker}")
    return bars


def fetch_stock_ohlcv(
    query: str,
    cache_dir: str | None = None,
    force_refresh: bool = False,
    allow_network: bool = True,
) -> dict:
    """Resolve Taiwan stock query and fetch ~2 years of daily OHLCV with local caching."""
    stock = resolve_stock(query, cache_dir=cache_dir, allow_network=allow_network)
    ticker = stock["ticker"]
    cdir = cache_dir or CACHE_DIR
    cache_path = os.path.join(cdir, f"ohlcv_{ticker}.json")

    if not force_refresh and os.path.isfile(cache_path):
        try:
            with open(cache_path, encoding="utf-8-sig") as fh:
                cached = json.load(fh)
            fetched_ts = float(cached.get("fetchedAtEpoch") or 0)
            if isinstance(cached.get("bars"), list) and len(cached["bars"]) >= 30 and (time.time() - fetched_ts) < OHLCV_TTL_SECONDS:
                if isinstance(cached.get("stock"), dict) and stock.get("name") and stock["name"] != ticker:
                    cached["stock"]["name"] = stock["name"]
                cached["fromCache"] = True
                return cached
        except Exception:
            pass

    if not allow_network:
        raise RuntimeError(f"離線模式且本機尚無 {ticker} 快取日K資料")

    errors: list[str] = []
    bars: list[dict] | None = None
    source_label = ""
    price_adjusted = False
    resolved_market = stock["market"]
    resolved_symbol = stock["yahooSymbol"]

    # Try primary Yahoo symbol, then alternate (.TW <-> .TWO) in case a ticker was OTC/TWSE swapped
    alt_market = "OTC" if resolved_market == "TWSE" else "TWSE"
    alt_symbol = f"{ticker}{'.TWO' if alt_market == 'OTC' else '.TW'}"

    for sym, mkt in ((resolved_symbol, resolved_market), (alt_symbol, alt_market)):
        try:
            bars = _fetch_yahoo_ohlcv(sym, range_str="2y")
            resolved_symbol = sym
            resolved_market = mkt
            source_label = f"Yahoo Finance 公開還原權息日K（{sym}）"
            price_adjusted = True
            break
        except Exception as exc:
            errors.append(f"Yahoo({sym}): {exc}")

    # Official TWSE / TPEx fallback if Yahoo unavailable
    if bars is None:
        try:
            if resolved_market == "OTC":
                bars = _fetch_tpex_fallback(ticker, months_back=14)
                source_label = f"TPEx 櫃買中心官方日K（{ticker}，未還原除權息）"
            else:
                bars = _fetch_twse_fallback(ticker, months_back=14)
                source_label = f"TWSE 證交所官方日K（{ticker}，未還原除權息）"
            price_adjusted = False
        except Exception as exc:
            errors.append(f"Official({resolved_market}): {exc}")

    if bars is None:
        raise RuntimeError("無法取得免費公開日K資料：" + " | ".join(errors))

    stock_out = {
        "ticker": ticker,
        "name": stock["name"],
        "market": resolved_market,
        "yahooSymbol": resolved_symbol,
    }
    payload = {
        "stock": stock_out,
        "fetchedAt": datetime.datetime.now(TAIPEI_TZ).isoformat(timespec="seconds"),
        "fetchedAtEpoch": time.time(),
        "sourceLabel": source_label,
        "priceAdjusted": price_adjusted,
        "fromCache": False,
        "barsCount": len(bars),
        "bars": bars,
    }
    try:
        os.makedirs(cdir, exist_ok=True)
        with open(cache_path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(payload, fh, ensure_ascii=False)
    except OSError:
        pass
    return payload
