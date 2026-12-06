#!/usr/bin/env python3
"""Taiwan Stock Catalog Resolver (TWSE Listed + TPEx OTC).

Zero external pip dependencies.
- Fetches official TWSE OpenAPI & TPEx OpenAPI stock rosters and caches locally for 7 days
- Resolves ticker codes ('2330', '3324', '3324.TWO') OR Chinese company names ('台積電', '雙鴻')
- Includes a curated built-in fallback roster so offline / sandbox tests always work seamlessly
"""
from __future__ import annotations

import datetime
import json
import os
import re
import ssl
import time
import urllib.error
import urllib.request

LAB_ROOT = os.path.dirname(os.path.abspath(__file__))
CACHE_DIR = os.path.join(LAB_ROOT, "_cache")
CATALOG_CACHE_PATH = os.path.join(CACHE_DIR, "tw_catalog.json")
CATALOG_TTL_SECONDS = 7 * 24 * 3600

TWSE_OPENAPI_URL = "https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_AVG_ALL"
TPEX_OPENAPI_URL = "https://www.tpex.org.tw/openapi/v1/tpex_mainboard_quotes"

# Curated fallback roster covering major TWSE / TPEx stocks & ETFs
BUILTIN_CATALOG: list[dict[str, str]] = [
    {"ticker": "2330", "name": "台積電", "market": "TWSE"},
    {"ticker": "2317", "name": "鴻海", "market": "TWSE"},
    {"ticker": "2454", "name": "聯發科", "market": "TWSE"},
    {"ticker": "2308", "name": "台達電", "market": "TWSE"},
    {"ticker": "2382", "name": "廣達", "market": "TWSE"},
    {"ticker": "3231", "name": "緯創", "market": "TWSE"},
    {"ticker": "6669", "name": "緯穎", "market": "TWSE"},
    {"ticker": "2376", "name": "技嘉", "market": "TWSE"},
    {"ticker": "3017", "name": "奇鋐", "market": "TWSE"},
    {"ticker": "6805", "name": "富世達", "market": "TWSE"},
    {"ticker": "2345", "name": "智邦", "market": "TWSE"},
    {"ticker": "2303", "name": "聯電", "market": "TWSE"},
    {"ticker": "3711", "name": "日月光投控", "market": "TWSE"},
    {"ticker": "3008", "name": "大立光", "market": "TWSE"},
    {"ticker": "3034", "name": "聯詠", "market": "TWSE"},
    {"ticker": "2379", "name": "瑞昱", "market": "TWSE"},
    {"ticker": "2327", "name": "國巨", "market": "TWSE"},
    {"ticker": "2357", "name": "華碩", "market": "TWSE"},
    {"ticker": "2383", "name": "台光電", "market": "TWSE"},
    {"ticker": "2368", "name": "金像電", "market": "TWSE"},
    {"ticker": "3661", "name": "世芯-KY", "market": "TWSE"},
    {"ticker": "4958", "name": "臻鼎-KY", "market": "TWSE"},
    {"ticker": "5871", "name": "中租-KY", "market": "TWSE"},
    {"ticker": "2412", "name": "中華電", "market": "TWSE"},
    {"ticker": "2881", "name": "富邦金", "market": "TWSE"},
    {"ticker": "2882", "name": "國泰金", "market": "TWSE"},
    {"ticker": "2891", "name": "中信金", "market": "TWSE"},
    {"ticker": "2603", "name": "長榮", "market": "TWSE"},
    {"ticker": "2059", "name": "川湖", "market": "TWSE"},
    {"ticker": "3653", "name": "健策", "market": "TWSE"},
    {"ticker": "2449", "name": "京元電子", "market": "TWSE"},
    {"ticker": "3533", "name": "嘉澤", "market": "TWSE"},
    {"ticker": "0050", "name": "元大台灣50", "market": "TWSE"},
    {"ticker": "0056", "name": "元大高股息", "market": "TWSE"},
    {"ticker": "00878", "name": "國泰永續高股息", "market": "TWSE"},
    {"ticker": "3324", "name": "雙鴻", "market": "OTC"},
    {"ticker": "3363", "name": "上詮", "market": "OTC"},
    {"ticker": "5274", "name": "信驊", "market": "OTC"},
    {"ticker": "3529", "name": "力旺", "market": "OTC"},
    {"ticker": "6488", "name": "環球晶", "market": "OTC"},
    {"ticker": "8069", "name": "元太", "market": "OTC"},
    {"ticker": "6274", "name": "台燿", "market": "OTC"},
    {"ticker": "3105", "name": "穩懋", "market": "OTC"},
    {"ticker": "3293", "name": "鈊象", "market": "OTC"},
    {"ticker": "6515", "name": "穎崴", "market": "TWSE"},
    {"ticker": "3163", "name": "波若威", "market": "OTC"},
    {"ticker": "4979", "name": "華星光", "market": "OTC"},
    {"ticker": "3081", "name": "聯亞", "market": "OTC"},
]


def _create_ssl_context() -> ssl.SSLContext:
    """Create verified TLS context compatible with Taiwan TWCA/TWSE/TPEx certs on Python 3.13+."""
    ctx = ssl.create_default_context()
    # Python 3.13+/OpenSSL 3.5 enables VERIFY_X509_STRICT by default, which rejects
    # valid TWSE/TPEx certs missing the Subject Key Identifier extension.
    ctx.verify_flags &= ~getattr(ssl, "VERIFY_X509_STRICT", 0)
    return ctx


def _is_stock_or_etf_code(code: str) -> bool:
    """Accept 4-digit TW stocks (e.g. 2330, 6188) and ETFs (0050, 00878, 00631L), excluding warrants."""
    if re.match(r"^[1-9][0-9]{3}$", code):
        return True
    if re.match(r"^00[0-9]{2,4}[A-Z]?$", code):
        return True
    return False


def _http_get_json(url: str, timeout: int = 15):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) KeyPriceLab/1.0",
            "Accept": "application/json",
        },
    )
    ctx = _create_ssl_context()
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
        raw = resp.read().decode("utf-8-sig", errors="replace")
        return json.loads(raw)


def _with_yahoo_symbol(entry: dict[str, str]) -> dict[str, str]:
    tk = str(entry.get("ticker") or "").strip().upper()
    mkt = "OTC" if str(entry.get("market") or "").upper() == "OTC" else "TWSE"
    suffix = ".TWO" if mkt == "OTC" else ".TW"
    return {
        "ticker": tk,
        "name": str(entry.get("name") or tk).strip(),
        "market": mkt,
        "yahooSymbol": f"{tk}{suffix}",
    }


def _fetch_live_catalog() -> list[dict[str, str]]:
    merged: dict[str, dict[str, str]] = {}
    for row in BUILTIN_CATALOG:
        item = _with_yahoo_symbol(row)
        merged[item["ticker"]] = item

    # 1. Official TWSE OpenAPI
    try:
        twse_rows = _http_get_json(TWSE_OPENAPI_URL, timeout=12)
        if isinstance(twse_rows, list):
            for row in twse_rows:
                if not isinstance(row, dict):
                    continue
                code = str(row.get("Code") or "").strip().upper()
                name = str(row.get("Name") or "").strip()
                if code and name and _is_stock_or_etf_code(code):
                    merged[code] = _with_yahoo_symbol({"ticker": code, "name": name, "market": "TWSE"})
    except Exception:
        pass

    # 2. Official TPEx OpenAPI
    try:
        tpex_rows = _http_get_json(TPEX_OPENAPI_URL, timeout=15)
        if isinstance(tpex_rows, list):
            for row in tpex_rows:
                if not isinstance(row, dict):
                    continue
                code = str(row.get("SecuritiesCompanyCode") or "").strip().upper()
                name = str(row.get("CompanyName") or "").strip()
                if code and name and _is_stock_or_etf_code(code):
                    merged[code] = _with_yahoo_symbol({"ticker": code, "name": name, "market": "OTC"})
    except Exception:
        pass

    return sorted(merged.values(), key=lambda x: x["ticker"])


def load_catalog(cache_dir: str | None = None, allow_network: bool = True, force_refresh: bool = False) -> list[dict[str, str]]:
    cdir = cache_dir or CACHE_DIR
    cache_path = os.path.join(cdir, "tw_catalog.json")

    if not force_refresh and os.path.isfile(cache_path):
        try:
            with open(cache_path, encoding="utf-8-sig") as fh:
                cached = json.load(fh)
            fetched_ts = float(cached.get("fetchedAtEpoch") or 0)
            items = cached.get("items")
            if isinstance(items, list) and len(items) >= 30 and (time.time() - fetched_ts) < CATALOG_TTL_SECONDS:
                return items
        except Exception:
            pass

    if allow_network:
        items = _fetch_live_catalog()
        if len(items) > len(BUILTIN_CATALOG):
            try:
                os.makedirs(cdir, exist_ok=True)
                with open(cache_path, "w", encoding="utf-8", newline="\n") as fh:
                    json.dump(
                        {
                            "fetchedAt": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec="seconds"),
                            "fetchedAtEpoch": time.time(),
                            "count": len(items),
                            "items": items,
                        },
                        fh,
                        ensure_ascii=False,
                        indent=2,
                    )
            except OSError:
                pass
            return items

    return [_with_yahoo_symbol(x) for x in BUILTIN_CATALOG]


def search_stocks(query: str, limit: int = 12, cache_dir: str | None = None, allow_network: bool = True) -> list[dict[str, str]]:
    q = str(query or "").strip()
    catalog = load_catalog(cache_dir=cache_dir, allow_network=allow_network)
    if not q:
        featured = {"2330", "3324", "2382", "3017", "2308", "2454", "3363", "6805", "2317", "0050"}
        out = [x for x in catalog if x["ticker"] in featured]
        return out[:limit]

    q_clean = re.sub(r"\.(TW|TWO)$", "", q, flags=re.I).strip()
    q_up = q_clean.upper()

    exact_ticker = []
    exact_name = []
    prefix_match = []
    contains_match = []
    for item in catalog:
        tk = item["ticker"]
        nm = item["name"]
        if tk == q_up:
            exact_ticker.append(item)
        elif nm == q_clean:
            exact_name.append(item)
        elif tk.startswith(q_up) or nm.startswith(q_clean):
            prefix_match.append(item)
        elif q_up in tk or q_clean in nm:
            contains_match.append(item)

    return (exact_ticker + exact_name + prefix_match + contains_match)[:limit]


def resolve_stock(query: str, cache_dir: str | None = None, allow_network: bool = True) -> dict[str, str]:
    raw = str(query or "").strip()
    if not raw:
        raise ValueError("請輸入台股股號或公司簡稱（例如：2330、台積電、3324、雙鴻）")

    explicit_market = None
    if re.search(r"\.TWO$", raw, flags=re.I):
        explicit_market = "OTC"
    elif re.search(r"\.TW$", raw, flags=re.I):
        explicit_market = "TWSE"

    cleaned = re.sub(r"\.(TW|TWO)$", "", raw, flags=re.I).strip()
    # Handle inputs like "2330 台積電" or "台積電 (2330)"
    code_m = re.search(r"\b([0-9]{4,6}[A-Z]?)\b", cleaned.upper())
    lookup_key = code_m.group(1) if code_m else cleaned

    matches = search_stocks(lookup_key, limit=5, cache_dir=cache_dir, allow_network=allow_network)
    if matches:
        chosen = dict(matches[0])
        if explicit_market:
            chosen["market"] = explicit_market
            chosen["yahooSymbol"] = f"{chosen['ticker']}{'.TWO' if explicit_market == 'OTC' else '.TW'}"
        return chosen

    # If user typed a valid-looking Taiwan ticker code not in fallback cache, allow direct fetch
    if re.match(r"^[0-9]{4,6}[A-Z]?$", lookup_key):
        mkt = explicit_market or "TWSE"
        return _with_yahoo_symbol({"ticker": lookup_key, "name": lookup_key, "market": mkt})

    raise ValueError(f"找不到符合「{raw}」的台股代號或公司名稱，請改輸入 4 碼台股股號（如 2330、3324）。")
