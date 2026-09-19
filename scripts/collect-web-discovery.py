#!/usr/bin/env python3
# P2-047 — Daily Broad Financial News Discovery v1.
# Theme-based search → title/time/source/URL/snippet → local filters → News Object v1
# (provenance=discovery, factConfidence=unverified). No full-text. No NI/Brief/Today edits.
# Search provider: Bing News RSS (no API key) or fixture. Optional SERPAPI if key present.
from __future__ import annotations

import hashlib
import html
import importlib.util
import json
import os
import re
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import parse_qs, unquote, urlparse

SOURCE_ID = "web-discovery-daily"
SOURCE_LABEL = "Web Discovery Daily"
USER_AGENT = "InvestorTwin-Discovery/047 (personal; non-commercial)"
BING_NEWS_RSS = "https://www.bing.com/news/search"

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_STORE_ROOT = os.path.join(REPO_ROOT, "data", "news")

MAX_SNIPPET_CHARS = 400
MAX_PER_QUERY = 8
MAX_CANDIDATES = 50
MAX_AGE_DAYS = 14

TOPIC_GROUPS = (
    ("central_banks", "central bank monetary policy interest rate decision"),
    ("inflation", "inflation CPI PPI consumer prices"),
    ("employment", "employment payrolls unemployment labor market"),
    ("rates", "bond yields interest rates treasury"),
    ("oil_energy", "oil energy crude EIA petroleum"),
    ("semiconductor_ai", "semiconductor AI infrastructure chips"),
    ("fx", "FX currency dollar yen euro exchange rate"),
    ("geopolitics", "geopolitics trade sanctions tariffs"),
    ("corporate_actions", "merger acquisition guidance corporate action"),
    ("earnings", "earnings results quarterly report revenue"),
    # P2-053 — minimal Taiwan Discovery query groups (same pipeline; no new adapter).
    ("taiwan_stock_market", "Taiwan stock market TAIEX"),
    ("taiwan_institutional_flows", "Taiwan foreign institutional investor flows"),
    ("taiwan_semiconductor", "Taiwan semiconductor foundry"),
    ("taiwan_ai_supply_chain", "Taiwan AI supply chain servers"),
    ("taiwan_exports_economy", "Taiwan exports economy GDP"),
    ("taiwan_earnings", "Taiwan listed company earnings guidance"),
    ("taiwan_regulation_policy", "Taiwan financial regulation policy FSC TWSE"),
)

TIME_WINDOWS = ("today", "this week", "upcoming", "scheduled")

TOPIC_WEIGHT = {
    "central_banks": 10,
    "inflation": 9,
    "employment": 9,
    "rates": 8,
    "oil_energy": 7,
    "semiconductor_ai": 7,
    "fx": 6,
    "geopolitics": 7,
    "corporate_actions": 6,
    "earnings": 6,
    "taiwan_stock_market": 9,
    "taiwan_institutional_flows": 9,
    "taiwan_semiconductor": 8,
    "taiwan_ai_supply_chain": 8,
    "taiwan_exports_economy": 7,
    "taiwan_earnings": 7,
    "taiwan_regulation_policy": 7,
    "other": 2,
}

TOPIC_KEYWORDS = {
    "central_banks": (
        "fed", "fomc", "ecb", "boj", "pboc", "bank of japan", "central bank",
        "rate decision", "monetary policy", "聯準會", "日銀", "歐洲央行",
    ),
    "inflation": ("cpi", "ppi", "inflation", "consumer price", "通膨", "物價"),
    "employment": ("payroll", "nfp", "unemployment", "jobs report", "employment", "就業", "非農"),
    "rates": ("yield", "treasury", "bond", "interest rate", "殖利率", "公債"),
    "oil_energy": ("oil", "crude", "brent", "wti", "eia", "petroleum", "原油", "石油"),
    "semiconductor_ai": (
        "semiconductor", "chip", "nvidia", "hbm", "ai infrastructure", "foundry", "半導體",
    ),
    "fx": ("fx", "forex", "dollar", "yen", "euro", "currency", "匯率", "匯市"),
    "geopolitics": ("sanction", "tariff", "geopolit", "trade war", "embargo", "制裁", "關稅"),
    "corporate_actions": ("merger", "acquisition", "m&a", "guidance", "takeover", "收購", "合併"),
    "earnings": ("earnings", "results", "revenue", "eps", "quarterly", "財報", "營收"),
    "taiwan_stock_market": (
        "taiwan", "taiex", "twse", "tpex", "台股", "台灣", "臺灣", "加權",
    ),
    "taiwan_institutional_flows": (
        "外資", "三大法人", "投信", "自營", "foreign investor", "institutional", "taiwan",
    ),
    "taiwan_semiconductor": (
        "taiwan", "foundry", "台積電", "tsmc", "半導體", "晶圓", "semiconductor",
    ),
    "taiwan_ai_supply_chain": (
        "taiwan", "ai server", "odm", "供應鏈", "先進封裝", "cowoos", "hbm",
    ),
    "taiwan_exports_economy": (
        "taiwan", "export", "出口", "gdp", "economy", "景氣", "外銷",
    ),
    "taiwan_earnings": (
        "taiwan", "earnings", "guidance", "法說", "財報", "營收", "listed",
    ),
    "taiwan_regulation_policy": (
        "taiwan", "fsc", "金管會", "twse", "證交所", "regulation", "policy", "mops",
    ),
}

LOW_VALUE_MARKERS = (
    "horoscope", "recipe", "celebrity", "sports score", "lottery", "crossword",
    "what is my", "dating tips", "weight loss", "astrology", "meme stock joke",
)

FIXED_SOURCE_HOSTS = (
    "federalreserve.gov",
    "www.federalreserve.gov",
    "bls.gov",
    "www.bls.gov",
    "eia.gov",
    "www.eia.gov",
    "nvidianews.nvidia.com",
    "blogs.nvidia.com",
    "feeds.feedburner.com",
    "www.fsc.gov.tw",
    "fsc.gov.tw",
    "openapi.twse.com.tw",
    "www.twse.com.tw",
)

TAG_RE = re.compile(r"<[^>]+>")
TITLE_FINGERPRINT_RE = re.compile(r"[^a-z0-9\u4e00-\u9fff]+")


def utc_now_iso():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def make_run_id(when=None):
    mod = sys.modules.get("news_collect_run_id")
    if mod is None:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "news-collect-run-id.py")
        spec = importlib.util.spec_from_file_location("news_collect_run_id", path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["news_collect_run_id"] = mod
        spec.loader.exec_module(mod)
    return mod.make_run_id(when)


def load_contract_module():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "news-object-contract.py")
    spec = importlib.util.spec_from_file_location("news_object_contract", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_json(path, default=None):
    if not os.path.isfile(path):
        return default
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def write_json(path, obj):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write("\n")


def ensure_runtime_state(store_root):
    seen_path = os.path.join(store_root, "seen.json")
    hist_path = os.path.join(store_root, "history", "by-url", "index.json")
    if not os.path.isfile(seen_path):
        example = os.path.join(store_root, "seen.example.json")
        seed = read_json(example, {"schemaVersion": "1.0", "byUrl": {}, "byGuid": {}})
        write_json(seen_path, seed)
    if not os.path.isfile(hist_path):
        example = os.path.join(store_root, "history", "by-url", "index.example.json")
        seed = read_json(example, {"schemaVersion": "1.0", "entries": {}})
        write_json(hist_path, seed)
    return seen_path, hist_path


def strip_html(text):
    value = html.unescape(str(text or ""))
    value = TAG_RE.sub(" ", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value


def clip_snippet(text, limit=MAX_SNIPPET_CHARS):
    value = strip_html(text)
    if len(value) <= limit:
        return value
    return value[: max(0, limit - 1)].rstrip() + "…"


def normalize_url(url):
    value = html.unescape(str(url or "")).strip()
    if not value:
        return ""
    # Unwrap Bing redirect links to the real article URL (metadata only).
    parsed = urlparse(value)
    if "bing.com" in (parsed.netloc or "").lower() and "url=" in value:
        qs = parse_qs(parsed.query)
        target = qs.get("url") or []
        if target:
            value = unquote(target[0])
    value = value.split("#", 1)[0].strip()
    if value.startswith("http://"):
        value = "https://" + value[len("http://"):]
    return value


def title_fingerprint(title):
    text = str(title or "").lower().strip()
    text = TITLE_FINGERPRINT_RE.sub("", text)
    return text[:160]


def parse_published(value, fallback_iso=None):
    raw = str(value or "").strip()
    if not raw or raw.upper() == "UNKNOWN":
        return fallback_iso or "UNKNOWN"
    try:
        if re.match(r"^\d{4}-\d{2}-\d{2}", raw):
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        else:
            dt = parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    except (TypeError, ValueError, IndexError, OverflowError):
        return raw


def source_from_host(url, explicit=None):
    label = strip_html(explicit or "")
    if label:
        return label[:120]
    host = (urlparse(url).hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    return host or "unknown"


def normalize_source_label(label, url=""):
    text = strip_html(label)
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s+on\s+MSN$", "", text, flags=re.I).strip()
    if not text:
        return source_from_host(url)
    # Prefer publisher name over tracking hosts.
    lower = text.lower()
    if lower in ("msn", "bing", "google news"):
        return source_from_host(url, text)
    return text[:120]


def build_queries():
    queries = []
    for topic_id, topic_phrase in TOPIC_GROUPS:
        for window in TIME_WINDOWS:
            queries.append({
                "queryId": f"{topic_id}__{window.replace(' ', '_')}",
                "topicId": topic_id,
                "timeWindow": window,
                "q": f"{topic_phrase} {window}",
            })
    return queries


def classify_topic(title, snippet, preferred=None):
    hay = f"{title} {snippet}".lower()
    if preferred and preferred in TOPIC_KEYWORDS:
        keys = TOPIC_KEYWORDS[preferred]
        if any(k in hay for k in keys):
            return preferred
    best = preferred or "other"
    best_hits = 0
    for topic_id, keys in TOPIC_KEYWORDS.items():
        hits = sum(1 for k in keys if k in hay)
        if hits > best_hits:
            best = topic_id
            best_hits = hits
    if best_hits == 0 and preferred:
        return preferred
    return best if best_hits else (preferred or "other")


def is_low_value(title, snippet):
    hay = f"{title} {snippet}".lower()
    if not str(title or "").strip():
        return True
    if any(marker in hay for marker in LOW_VALUE_MARKERS):
        return True
    # Pure market ticker spam without event language.
    if re.fullmatch(r"[A-Z]{1,5}\s*[+\-]?\d+(\.\d+)?%?", str(title or "").strip()):
        return True
    return False


def is_fixed_source_url(url):
    host = (urlparse(url).hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    for allowed in FIXED_SOURCE_HOSTS:
        base = allowed[4:] if allowed.startswith("www.") else allowed
        if host == base or host.endswith("." + base):
            return True
    return False


def age_days(published_iso, now=None):
    now = now or datetime.now(timezone.utc)
    raw = str(published_iso or "").strip()
    if not raw or raw.upper() == "UNKNOWN":
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        delta = now - dt.astimezone(timezone.utc)
        return max(0, int(delta.total_seconds() // 86400))
    except (TypeError, ValueError):
        return None


def prefilter_score(row, now=None):
    topic = row.get("topicId") or "other"
    weight = TOPIC_WEIGHT.get(topic, 2)
    age = age_days(row.get("publishedTime"), now=now)
    if age is None:
        fresh = 1
    elif age <= 1:
        fresh = 5
    elif age <= 3:
        fresh = 4
    elif age <= 7:
        fresh = 3
    elif age <= MAX_AGE_DAYS:
        fresh = 2
    else:
        fresh = 0
    upcoming_bonus = 2 if row.get("timeWindow") in ("upcoming", "scheduled", "this week") else 0
    return weight * 10 + fresh * 3 + upcoming_bonus


def local_name(tag):
    if not tag:
        return ""
    if "}" in tag:
        return tag.rsplit("}", 1)[-1]
    return tag


def child_text(node, names):
    wanted = set(names)
    for child in list(node):
        if local_name(child.tag) in wanted:
            text = (child.text or "").strip()
            if text:
                return text
    return ""


def parse_bing_rss(xml_text, query_meta):
    root = ET.fromstring(xml_text)
    out = []
    for item in root.findall(".//item"):
        title = strip_html(child_text(item, ("title",)))
        link = normalize_url(child_text(item, ("link", "guid")))
        snippet = clip_snippet(child_text(item, ("description", "summary")))
        published = parse_published(child_text(item, ("pubDate", "published", "updated")))
        source = normalize_source_label(child_text(item, ("Source", "source", "creator")), link)
        if not title or not link:
            continue
        out.append({
            "queryId": query_meta.get("queryId"),
            "topicId": query_meta.get("topicId"),
            "timeWindow": query_meta.get("timeWindow"),
            "title": title,
            "url": link,
            "source": source,
            "publishedTime": published,
            "snippet": snippet or title,
        })
        if len(out) >= MAX_PER_QUERY:
            break
    return out


def http_get_text(url, timeout=25):
    ctx = ssl.create_default_context()
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, context=ctx, timeout=timeout) as resp:
        http_get_text.last_status = getattr(resp, "status", None)
        return resp.read().decode("utf-8", "replace")


http_get_text.last_status = None


def search_bing_news(query_meta):
    params = urllib.parse.urlencode({
        "q": query_meta["q"],
        "format": "rss",
        "setlang": "en-US",
    })
    url = BING_NEWS_RSS + "?" + params
    xml_text = http_get_text(url)
    if "<rss" not in xml_text.lower():
        raise ValueError("Bing News response is not RSS")
    return parse_bing_rss(xml_text, query_meta), {"provider": "bing_news_rss", "requestUrl": url}


def search_serpapi_news(query_meta, api_key):
    params = urllib.parse.urlencode({
        "engine": "google",
        "tbm": "nws",
        "q": query_meta["q"],
        "api_key": api_key,
        "num": MAX_PER_QUERY,
    })
    url = "https://serpapi.com/search.json?" + params
    raw = http_get_text(url)
    payload = json.loads(raw)
    out = []
    for row in payload.get("news_results") or []:
        title = strip_html(row.get("title") or "")
        link = normalize_url(row.get("link") or "")
        snippet = clip_snippet(row.get("snippet") or row.get("title") or "")
        source = normalize_source_label(row.get("source") or "", link)
        published = parse_published(row.get("date") or row.get("publishedAt"))
        if not title or not link:
            continue
        out.append({
            "queryId": query_meta.get("queryId"),
            "topicId": query_meta.get("topicId"),
            "timeWindow": query_meta.get("timeWindow"),
            "title": title,
            "url": link,
            "source": source,
            "publishedTime": published,
            "snippet": snippet or title,
        })
        if len(out) >= MAX_PER_QUERY:
            break
    return out, {"provider": "serpapi_google_news", "requestUrl": "https://serpapi.com/search.json"}


def load_fixture_results(fixture_path):
    payload = read_json(fixture_path, {})
    if not isinstance(payload, dict):
        raise ValueError("fixture must be a JSON object")
    rows = payload.get("results") or []
    out = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        title = strip_html(row.get("title") or "")
        link = normalize_url(row.get("url") or "")
        snippet = clip_snippet(row.get("snippet") or row.get("summary") or title)
        source = normalize_source_label(row.get("source") or "", link)
        published = parse_published(row.get("publishedTime") or row.get("published"))
        topic_id = str(row.get("topicId") or "other").strip() or "other"
        out.append({
            "queryId": row.get("queryId") or topic_id,
            "topicId": topic_id,
            "timeWindow": row.get("timeWindow") or "this week",
            "title": title,
            "url": link,
            "source": source,
            "publishedTime": published,
            "snippet": snippet or title,
        })
    return out, {
        "provider": "fixture",
        "fixturePath": fixture_path,
        "queryCount": len(payload.get("queries") or build_queries()),
    }


def resolve_provider(fixture_path=None):
    if fixture_path:
        return "fixture"
    if os.environ.get("SERPAPI_API_KEY"):
        return "serpapi"
    return "bing_news_rss"


def fetch_all_results(fixture_path=None, provider=None):
    provider = provider or resolve_provider(fixture_path)
    if provider == "fixture":
        if not fixture_path:
            raise ValueError("fixture provider requires fixture_path")
        return load_fixture_results(fixture_path)

    queries = build_queries()
    collected = []
    meta = {"provider": provider, "queries": [], "errors": []}
    api_key = os.environ.get("SERPAPI_API_KEY")
    for query_meta in queries:
        try:
            if provider == "serpapi":
                rows, info = search_serpapi_news(query_meta, api_key)
            else:
                rows, info = search_bing_news(query_meta)
            collected.extend(rows)
            meta["queries"].append({
                "queryId": query_meta["queryId"],
                "q": query_meta["q"],
                "hitCount": len(rows),
                "provider": info.get("provider"),
            })
        except Exception as exc:
            meta["errors"].append({
                "queryId": query_meta["queryId"],
                "message": str(exc),
            })
    meta["rawHitCount"] = len(collected)
    return collected, meta


def filter_candidates(raw_rows, seen_by_url=None, now=None):
    """Local dedup / normalize / classify / low-value / fixed-source / freshness / prefilter."""
    now = now or datetime.now(timezone.utc)
    seen_by_url = seen_by_url if isinstance(seen_by_url, dict) else {}
    seen_urls = set()
    seen_titles = set()
    kept = []
    rejected = []

    for row in raw_rows:
        title = strip_html(row.get("title") or "")
        url = normalize_url(row.get("url") or "")
        snippet = clip_snippet(row.get("snippet") or "")
        source = normalize_source_label(row.get("source") or "", url)
        published = parse_published(row.get("publishedTime"), fallback_iso=None)
        topic = classify_topic(title, snippet, preferred=row.get("topicId"))
        fingerprint = title_fingerprint(title)

        if not title or not url:
            rejected.append({"reason": "missing_title_or_url", "title": title, "url": url})
            continue
        if url in seen_by_url or url in seen_urls:
            rejected.append({"reason": "url_dedup", "url": url})
            continue
        if fingerprint and fingerprint in seen_titles:
            rejected.append({"reason": "title_dedup", "title": title})
            continue
        if is_low_value(title, snippet):
            rejected.append({"reason": "low_value", "title": title})
            continue
        if is_fixed_source_url(url):
            rejected.append({"reason": "fixed_source_duplicate", "url": url})
            continue
        age = age_days(published, now=now)
        if age is not None and age > MAX_AGE_DAYS:
            rejected.append({"reason": "stale", "title": title, "ageDays": age})
            continue

        item = {
            "queryId": row.get("queryId"),
            "topicId": topic,
            "timeWindow": row.get("timeWindow"),
            "title": title,
            "url": url,
            "source": source,
            "publishedTime": published if published else utc_now_iso(),
            "snippet": snippet or title,
        }
        item["_score"] = prefilter_score(item, now=now)
        kept.append(item)
        seen_urls.add(url)
        if fingerprint:
            seen_titles.add(fingerprint)

    kept.sort(key=lambda row: (-int(row.get("_score") or 0), row.get("publishedTime") or "", row.get("url") or ""))
    selected = kept[:MAX_CANDIDATES]
    for row in kept[MAX_CANDIDATES:]:
        rejected.append({"reason": "prefilter_cap", "title": row.get("title"), "url": row.get("url")})
    for row in selected:
        row.pop("_score", None)
    return selected, rejected


def to_news_object(row, collected_at, run_id):
    summary = clip_snippet(row.get("snippet") or row.get("title") or "")
    news = {
        "source": row.get("source") or SOURCE_LABEL,
        "title": row.get("title"),
        "publishedTime": row.get("publishedTime") or collected_at,
        "url": row.get("url"),
        "summary": summary,
        "subject": row.get("topicId") or None,
        "eventRef": None,
        "id": row.get("url"),
        "sourceId": SOURCE_ID,
        "collectedAt": collected_at,
        "collectRunId": run_id,
        "provenance": "discovery",
        "factConfidence": "unverified",
    }
    return news


def news_filename(url):
    digest = hashlib.sha1(url.encode("utf-8")).hexdigest()[:16]
    return digest + ".json"


def collect(fixture_path=None, store_root=None, provider=None, feed_url=None):
    """Discovery collect entry. feed_url ignored (theme search, not a fixed feed)."""
    _ = feed_url
    store_root = store_root or DEFAULT_STORE_ROOT
    started_at = utc_now_iso()
    run_id = make_run_id()
    run_dir = os.path.join(store_root, "runs", run_id)
    raw_dir = os.path.join(run_dir, "raw")
    norm_dir = os.path.join(run_dir, "normalized")
    os.makedirs(raw_dir, exist_ok=True)
    os.makedirs(norm_dir, exist_ok=True)

    errors = []
    status = "ok"
    provider_name = resolve_provider(fixture_path) if provider is None else provider
    raw_rows = []
    search_meta = {}
    selected = []
    rejected = []
    normalized = []
    skipped_seen_count = 0

    seen_path, hist_path = ensure_runtime_state(store_root)
    seen = read_json(seen_path, {"schemaVersion": "1.0", "byUrl": {}, "byGuid": {}})
    history = read_json(hist_path, {"schemaVersion": "1.0", "entries": {}})
    contract = load_contract_module()

    try:
        raw_rows, search_meta = fetch_all_results(fixture_path=fixture_path, provider=provider_name)
        write_json(os.path.join(raw_dir, "search-hits.json"), {
            "provider": search_meta.get("provider") or provider_name,
            "fetchedAt": started_at,
            "hitCount": len(raw_rows),
            "hits": raw_rows,
            "meta": search_meta,
        })
    except Exception as exc:
        status = "failed"
        errors.append({"stage": "search", "message": str(exc), "provider": provider_name})

    if status != "failed":
        selected, rejected = filter_candidates(raw_rows, seen_by_url=seen.get("byUrl") or {})
        for row in selected:
            url = row["url"]
            if url in (seen.get("byUrl") or {}):
                skipped_seen_count += 1
                rejected.append({"reason": "seen_url", "url": url})
                continue
            try:
                news = to_news_object(row, started_at, run_id)
                contract.validate_news_object_v1(news, require_collect_url=True)
                contract.assert_discovery_provenance(news)
                canonical = contract.normalize_news_object_v1(news, require_collect_url=True)
                # Guarantee discovery markers survive normalize.
                canonical["provenance"] = "discovery"
                canonical["factConfidence"] = "unverified"
                if "content" in canonical:
                    del canonical["content"]
                write_json(os.path.join(norm_dir, news_filename(url)), canonical)
                normalized.append(canonical)
                seen.setdefault("byUrl", {})[url] = {
                    "sourceId": SOURCE_ID,
                    "collectRunId": run_id,
                    "collectedAt": started_at,
                    "provenance": "discovery",
                }
                history.setdefault("entries", {})[url] = {
                    "url": url,
                    "title": canonical.get("title"),
                    "source": canonical.get("source"),
                    "sourceId": SOURCE_ID,
                    "publishedTime": canonical.get("publishedTime"),
                    "collectRunId": run_id,
                    "provenance": "discovery",
                    "factConfidence": "unverified",
                }
            except Exception as exc:
                errors.append({"stage": "normalize", "message": str(exc), "url": url})
                status = "failed" if not normalized else "partial"

    write_json(seen_path, seen)
    write_json(hist_path, history)
    write_json(os.path.join(run_dir, "discovery-filter.json"), {
        "selectedCount": len(normalized),
        "rejectedCount": len(rejected),
        "rejected": rejected[:200],
        "maxCandidates": MAX_CANDIDATES,
    })

    finished_at = utc_now_iso()
    run = {
        "runId": run_id,
        "sourceId": SOURCE_ID,
        "status": status if status != "partial" else ("ok" if normalized else "failed"),
        "startedAt": started_at,
        "finishedAt": finished_at,
        "provider": search_meta.get("provider") or provider_name,
        "fetchedCount": len(raw_rows),
        "normalizedCount": len(normalized),
        "skippedSeenCount": skipped_seen_count,
        "rejectedCount": len(rejected),
        "errorCount": len(errors),
        "errors": errors,
        "writesBrief": False,
        "writesEvidence": False,
        "fullTextStored": False,
        "maxCandidates": MAX_CANDIDATES,
        "queryGroupCount": len(TOPIC_GROUPS),
        "timeWindowCount": len(TIME_WINDOWS),
    }
    if status == "partial":
        run["status"] = "ok" if normalized else "failed"
    write_json(os.path.join(run_dir, "run.json"), run)
    return run


def main(argv):
    fixture_path = None
    store_root = None
    provider = None
    i = 1
    while i < len(argv):
        if argv[i] == "--fixture" and i + 1 < len(argv):
            fixture_path = argv[i + 1]
            i += 2
            continue
        if argv[i] == "--store-root" and i + 1 < len(argv):
            store_root = argv[i + 1]
            i += 2
            continue
        if argv[i] == "--provider" and i + 1 < len(argv):
            provider = argv[i + 1]
            i += 2
            continue
        sys.stderr.write("Usage: collect-web-discovery.py [--fixture path] [--store-root path] [--provider fixture|bing_news_rss|serpapi]\n")
        raise SystemExit(2)
    run = collect(fixture_path=fixture_path, store_root=store_root, provider=provider)
    print("DISCOVERY_COLLECT_" + ("OK" if run.get("status") == "ok" else "FAIL"))
    print("runId=" + str(run.get("runId")))
    print("provider=" + str(run.get("provider")))
    print("fetched=" + str(run.get("fetchedCount")))
    print("normalized=" + str(run.get("normalizedCount")))
    print("rejected=" + str(run.get("rejectedCount")))
    if run.get("status") != "ok":
        raise SystemExit(1)
    raise SystemExit(0)


if __name__ == "__main__":
    main(sys.argv)
