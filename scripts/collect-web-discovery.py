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
from collections import Counter, defaultdict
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
    # P2-082: event-specific EN phrases (less India "markets this week" roundup noise).
    ("oil_energy", "Brent WTI crude oil price EIA inventory"),
    ("semiconductor_ai", "NVIDIA HBM AI chip semiconductor GPU"),
    ("fx", "FX currency dollar yen euro exchange rate"),
    ("geopolitics", "US China tariffs Russia sanctions trade"),
    ("corporate_actions", "merger acquisition guidance corporate action"),
    ("earnings", "earnings results quarterly report revenue"),
    # P2-053/P2-055/P2-073 — Taiwan Discovery query groups (short natural phrases; same pipeline).
    # P2-073: English event-specific phrases (Bing News RSS setlang=en-US returns 0 for CJK-only).
    ("taiwan_stock_market", "TAIEX Taiwan stocks market"),
    ("taiwan_institutional_flows", "Taiwan foreign investors net buy sell"),
    ("taiwan_semiconductor", "TSMC Taiwan semiconductor CoWoS"),
    ("taiwan_ai_supply_chain", "Taiwan AI server Quanta Wiwynn Foxconn"),
    ("taiwan_exports_economy", "Taiwan export orders"),
    ("taiwan_earnings", "Taiwan monthly revenue guidance earnings"),
    ("taiwan_regulation_policy", "FSC Taiwan financial regulator"),
    # P2-076 — second-source recall (Chinese / local publishers; no new adapters).
    ("taiwan_flows_confirm", "外資賣超 台股"),
    ("taiwan_flows_confirm_compal", "外資賣超 仁寶"),
    ("taiwan_taiex_confirm", "台股 收盤 加權指數"),
    # P2-085 — Global second-source recall (alternate EN angles; no threshold change).
    ("oil_energy_confirm", "EIA crude oil inventories draw build"),
    ("geopolitics_confirm", "Russia Iran sanctions US tariff bill"),
    ("semiconductor_confirm", "TSMC foundry chip capacity CoWoS"),
    ("ai_infrastructure_confirm", "AI data center GPU HBM supply NVIDIA"),
)

# P2-076: confirm topics avoid English upcoming/scheduled windows that zero out CJK Bing recall.
TAIWAN_CONFIRM_TOPIC_IDS = frozenset({
    "taiwan_flows_confirm",
    "taiwan_flows_confirm_compal",
    "taiwan_taiex_confirm",
})
TAIWAN_CONFIRM_WINDOWS = ("", "本週", "today")

# P2-085: Global confirm topics use short windows (avoid upcoming/scheduled noise).
GLOBAL_CONFIRM_TOPIC_IDS = frozenset({
    "oil_energy_confirm",
    "geopolitics_confirm",
    "semiconductor_confirm",
    "ai_infrastructure_confirm",
})
GLOBAL_CONFIRM_WINDOWS = ("", "today", "this week")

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
    "taiwan_flows_confirm": 9,
    "taiwan_flows_confirm_compal": 9,
    "taiwan_taiex_confirm": 8,
    "oil_energy_confirm": 7,
    "geopolitics_confirm": 7,
    "semiconductor_confirm": 7,
    "ai_infrastructure_confirm": 7,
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
    # P2-073: drop bare "taiwan" so preferred-topic keep requires flow language (not Coupang/tourism).
    "taiwan_institutional_flows": (
        "外資", "三大法人", "foreign investor", "foreign investors",
        "foreign buying", "foreign selling", "net sell", "net buy",
        "institutional flow", "institutional investors",
    ),
    "taiwan_semiconductor": (
        "taiwan", "foundry", "台積電", "tsmc", "半導體", "晶圓", "semiconductor",
        "advanced process", "cowos", "先進製程",
    ),
    "taiwan_ai_supply_chain": (
        "taiwan", "ai server", "odm", "供應鏈", "hbm", "ai servers",
        "ai伺服器", "緯穎", "廣達", "foxconn", "quanta", "wiwynn",
    ),
    "taiwan_exports_economy": (
        "taiwan", "export", "exports", "出口", "gdp", "economy", "trade surplus",
        "export growth", "export orders", "出口訂單", "industrial production",
    ),
    "taiwan_earnings": (
        "taiwan", "earnings", "revenue", "profit", "guidance", "results",
        "法說", "財報", "營收", "quarterly", "monthly revenue",
    ),
    "taiwan_regulation_policy": (
        "taiwan", "fsc", "金管會", "twse", "證交所", "financial supervisory",
        "regulator", "capital market", "mops",
    ),
    "taiwan_flows_confirm": (
        "外資", "賣超", "買超", "三大法人", "台股", "taiwan", "foreign",
    ),
    "taiwan_flows_confirm_compal": (
        "外資", "賣超", "仁寶", "compal", "台股",
    ),
    "taiwan_taiex_confirm": (
        "台股", "加權", "收盤", "taiex", "taiwan",
    ),
    # P2-085 Global confirm — keep preferred when core markers present.
    "oil_energy_confirm": (
        "oil", "crude", "brent", "wti", "eia", "inventory", "inventories", "petroleum",
    ),
    "geopolitics_confirm": (
        "sanction", "tariff", "russia", "iran", "embargo", "trade",
    ),
    "semiconductor_confirm": (
        "semiconductor", "chip", "foundry", "tsmc", "cowos", "wafer", "半導體",
    ),
    "ai_infrastructure_confirm": (
        "nvidia", "gpu", "hbm", "ai infrastructure", "data center", "datacenter", "ai server",
    ),
}

LOW_VALUE_MARKERS = (
    "horoscope", "recipe", "celebrity", "sports score", "lottery", "crossword",
    "what is my", "dating tips", "weight loss", "astrology", "meme stock joke",
)

# P2-074: investment-advice spam in Discovery titles/snippets (not factual net buy/sell flows).
RECOMMENDATION_SPAM_MARKERS = (
    "no-brainer buy",
    "no brainer buy",
    "buy on repeat",
    "should buy",
    "must buy",
    "strong buy",
    "buy this stock",
    "sell this stock",
    "stocks to buy",
    "stock to buy",
    "top buy",
    "best buy now",
    "buy the dip",
    "sell into strength",
    "analysts say buy",
    "we recommend buying",
    "we recommend selling",
    # P2-084: insider-trading color often leaks gate "sell" into evaluations.
    "insiders trim",
    "insider selling",
    "insiders sell",
    "trim stakes",
    # Stock-tip / clickbait recommendation headlines that pollute Discovery & fail NI guard.
    "stock a buy",
    "stock is a buy",
    "a buy after",
    "a buy right now",
    "buy and hold",
    "if i could buy",
    "stocks to sell",
    "stock to sell",
    "time to buy",
    "time to sell",
    "worth buying",
    "worth selling",
    "rating to buy",
    "rating to sell",
    "別急著跟單",
)

# Soft per-topic caps for discovery selection (does not raise global caps / promotion).
MAX_PER_TOPIC_TOP50 = 10
MAX_PER_TOPIC_INTO_NI = 5
# Soft floor: when Taiwan candidates exist, keep at least this many taiwan_* in intoNI.
MIN_TAIWAN_INTO_NI = 6

# P2-084 — intoNI category diversity (cap stays 20; promotion / Top50 rules unchanged).
# Soft floors: qualified Top50 survivors only; empty seats stay empty.
INTONI_CATEGORY_RESERVES = (
    ("oil_energy", 1),
    ("geopolitics", 1),
    ("semiconductor", 1),
    ("ai_infrastructure", 1),
)
# Protect high-importance Macro/CB — soft floor + soft ceiling (not monopoly).
INTONI_MACRO_SOFT_FLOOR = 3
INTONI_MACRO_GROUP_CAP = 8
# Taiwan soft floor (same intent as MIN_TAIWAN_INTO_NI; applied via category key).
INTONI_TAIWAN_SOFT_FLOOR = MIN_TAIWAN_INTO_NI
# Skip focus reserve if best-in-category score is far below the pool's best (anti low-quality fill).
INTONI_RESERVE_MIN_SCORE_RATIO = 0.30

# P2-083 — Top50 category diversity only (intoNI / promotion unchanged).
# Soft floors: qualified candidates only; empty seats stay empty (no low-quality fill).
TOP50_CATEGORY_RESERVES = (
    ("oil_energy", 3),
    ("geopolitics", 3),
    ("semiconductor", 2),
    ("ai_infrastructure", 2),
)
# Soft ceiling so Macro/CB cannot monopolize Top50 (~30 → ≤ this).
TOP50_MACRO_GROUP_CAP = 14
# P2-108: when seeding evidence pairs, do not wipe Macro/CB below this floor.
TOP50_MACRO_SOFT_FLOOR = 3
# Protect Taiwan Discovery share when Global reserves claim seats.
TOP50_TAIWAN_SOFT_FLOOR = 12
TOP50_MACRO_TOPICS = frozenset({
    "central_banks", "inflation", "employment", "rates",
})
TOP50_AI_MARKERS = (
    "ai infrastructure", "ai server", "gpu", "nvidia", "datacenter", "data center", "hbm",
)
TOP50_SEMI_MARKERS = (
    "semiconductor", "chip", "foundry", "wafer", "tsmc", "cowos", "半導體",
)

# P2-100 — Taiwan market-information theme retention (selection only).
# Problem: taiwan_* soft floor was one bucket, so taiwan_semiconductor / generic
# stock color consumed seats and squeezed flows / exports / market-move to 0.
# Soft reserves: qualified candidates only; empty seats stay empty (no pad).
# Does not change promotion / evidence / linking / Global category rules.
TAIWAN_THEME_FLOWS = frozenset({
    "taiwan_institutional_flows",
    "taiwan_flows_confirm",
    "taiwan_flows_confirm_compal",
})
TAIWAN_THEME_EXPORTS = frozenset({
    "taiwan_exports_economy",
})
TAIWAN_THEME_MARKET_MOVE = frozenset({
    "taiwan_stock_market",
    "taiwan_taiex_confirm",
})
TOP50_TAIWAN_THEME_RESERVES = (
    ("taiwan_flows", 2),
    ("taiwan_exports", 1),
    ("taiwan_market_move", 2),
)
INTONI_TAIWAN_THEME_RESERVES = (
    ("taiwan_flows", 1),
    ("taiwan_exports", 1),
    ("taiwan_market_move", 1),
)

# P2-087 — claim-aware pair retention (Oil/Geo only).
# Not a soft-floor=2: only retains a second row when it is a confirmed same-claim
# independent publisher partner of an already-selected primary.
PAIR_RETENTION_CATEGORIES = frozenset({"oil_energy", "geopolitics"})
# Cap pairwise scans within a category (quality pools can be large).
PAIR_RETENTION_MAX_COMPARE = 24
# P2-108 — when BOTH pair members missed Top50/intoNI, seed up to this many
# high-importance claim pairs **per category** (primary + independent second).
# Evidence gate unchanged.
PAIR_SEED_MAX_PAIRS_PER_CATEGORY = 2
# High-importance Global markers (selection / retention only — not Brief promotion).
GEO_IMPORTANCE_MARKERS = (
    "trump-xi", "trump xi", "xi-trump", "xi trump", "trump–xi", "trump—xi",
    "us-china", "us china", "u.s.-china", "u.s. china", "sino-us", "sino us",
    "trade talks", "trade talk", "trade summit", "summit",
    "tariff", "tariffs", "sanction", "sanctions",
    "貿易談判", "貿易戰", "峰會", "關稅", "制裁", "川習", "習川",
)
OIL_IMPORTANCE_MARKERS = (
    "eia", "crude inventory", "crude inventories", "oil inventory", "oil inventories",
    "brent", "wti", "petroleum", "原油庫存", "石油庫存",
)
MACRO_IMPORTANCE_MARKERS = (
    "fomc", "federal reserve", "rate decision", "interest rate decision",
    "ecb", "boj", "bank of japan", "cpi", "nfp", "payroll",
    "升息", "降息", "利率決議", "聯準會", "日銀",
)


def _load_discovery_gate():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "discovery-safety-gate.py")
    name = "discovery_safety_gate_pair"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _pair_row_url(row):
    return str((row or {}).get("url") or (row or {}).get("id") or "").strip()


def _pair_news_view(row):
    """Normalize Top50 proxy / News Object for gate publisher + same_core_claim."""
    row = row if isinstance(row, dict) else {}
    return {
        "title": row.get("title"),
        "summary": row.get("summary") or row.get("snippet") or "",
        "snippet": row.get("snippet") or row.get("summary") or "",
        "url": _pair_row_url(row),
        "source": row.get("source"),
        "sourceId": row.get("sourceId") or SOURCE_ID,
        "provenance": row.get("provenance") or "discovery",
        "subject": row.get("subject") or row.get("topicId"),
        "topicId": row.get("topicId") or row.get("subject"),
    }


def _importance_hay(row):
    row = row if isinstance(row, dict) else {}
    return f"{row.get('title') or ''} {row.get('snippet') or ''} {row.get('summary') or ''}".lower()


def is_high_importance_global_candidate(row):
    """
    P2-108: selection-only importance for evidence-candidate retention.
    Does not change evidenceConfidence / promotion / Brief eligibility.
    """
    row = row if isinstance(row, dict) else {}
    hay = _importance_hay(row)
    cat = top50_category_key(_pair_news_view(row))
    if cat == "geopolitics":
        return any(m in hay for m in GEO_IMPORTANCE_MARKERS)
    if cat == "oil_energy":
        return any(m in hay for m in OIL_IMPORTANCE_MARKERS)
    if cat == "global_macro":
        return any(m in hay for m in MACRO_IMPORTANCE_MARKERS)
    return False


def geo_seed_priority(row):
    """
    Rank geopolitics evidence seeds: summit / US-China / trade talks ahead of
    generic sanctions-only prints (selection only).
    """
    hay = _importance_hay(row)
    score = 0
    if any(
        m in hay
        for m in (
            "trump-xi", "trump xi", "xi-trump", "xi trump",
            "us-china", "us china", "u.s.-china", "u.s. china",
            "trade talks", "trade talk", "trade summit", "summit",
            "川習", "習川", "貿易談判", "峰會",
        )
    ):
        score += 3
    if any(m in hay for m in ("tariff", "tariffs", "sanction", "sanctions", "關稅", "制裁")):
        score += 1
    return score


def _pair_rank_key(row):
    """Prefer high-importance + score when scanning claim pairs (P2-108)."""
    row = row if isinstance(row, dict) else {}
    return (
        1 if is_high_importance_global_candidate(row) else 0,
        geo_seed_priority(row),
        int(row.get("_score") or 0),
    )


def _load_link_module():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "link-news-events.py")
    name = "link_news_events_pair"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def discover_claim_pairs(rows, categories=None):
    """
    P2-087: find valid primary/second pairs among quality-filtered candidates.
    Criteria: Oil/Geo category, independent publishers, not title-syndication,
    gate.same_core_claim AND link.compare Same Event (blocks draw≠build etc.).
    Does not mint corroborated by itself.
    Returns list of (url_a, url_b, row_a, row_b).
    """
    categories = frozenset(categories or PAIR_RETENTION_CATEGORIES)
    gate = _load_discovery_gate()
    link = _load_link_module()
    evaluate = link.load_eval_module()
    by_cat = defaultdict(list)
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        view = _pair_news_view(row)
        cat = top50_category_key(view)
        if cat not in categories:
            continue
        url = _pair_row_url(view)
        if not url:
            continue
        by_cat[cat].append(row)

    pairs = []
    seen_pair = set()
    for cat, group in by_cat.items():
        # P2-108: prefer high-importance candidates inside the compare window.
        group = sorted(
            group,
            key=lambda r: (
                -_pair_rank_key(r)[0],
                -_pair_rank_key(r)[1],
                -_pair_rank_key(r)[2],
            ),
        )[: int(PAIR_RETENTION_MAX_COMPARE)]
        for i in range(len(group)):
            left = _pair_news_view(group[i])
            left_url = _pair_row_url(left)
            left_pub = gate.publisher_key(left)
            left_fp = gate.title_fingerprint(left.get("title") or "")
            if not left_pub:
                continue
            for j in range(i + 1, len(group)):
                right = _pair_news_view(group[j])
                right_url = _pair_row_url(right)
                if left_url == right_url:
                    continue
                right_pub = gate.publisher_key(right)
                if not right_pub or right_pub == left_pub:
                    continue
                right_fp = gate.title_fingerprint(right.get("title") or "")
                if left_fp and right_fp and left_fp == right_fp:
                    continue
                if not gate.same_core_claim(left, right):
                    continue
                # Oil: keep Same Event (P2-085 draw≠build). Summit / US-China / trade-talks
                # geopolitics: same_core_claim is enough for evidence-candidate retention
                # (P2-108) — link.compare often returns Separate for UNKNOWN-subject narratives.
                # Generic sanctions-only still requires Same Event to avoid geo flood.
                # Does not change evidence gate / promotion.
                hi_geo = (
                    cat == "geopolitics"
                    and geo_seed_priority(group[i]) >= 3
                    and geo_seed_priority(group[j]) >= 3
                )
                if not hi_geo:
                    try:
                        la = link.analyze({
                            **left,
                            "sourceId": SOURCE_ID,
                            "provenance": "discovery",
                            "factConfidence": "unverified",
                            "publishedTime": group[i].get("publishedTime") or utc_now_iso(),
                        }, evaluate)
                        lb = link.analyze({
                            **right,
                            "sourceId": SOURCE_ID,
                            "provenance": "discovery",
                            "factConfidence": "unverified",
                            "publishedTime": group[j].get("publishedTime") or utc_now_iso(),
                        }, evaluate)
                        if link.compare(la, lb)[0] != "Same Event":
                            continue
                    except Exception:
                        continue
                key = tuple(sorted((left_url, right_url)))
                if key in seen_pair:
                    continue
                seen_pair.add(key)
                pairs.append((left_url, right_url, group[i], group[j]))
    return pairs


def apply_claim_pair_retention(
    selected,
    pool_rows,
    limit,
    *,
    counts_topic,
    counts_cat,
    used_urls,
    url_fn,
    topic_fn,
    cat_fn,
    max_per_topic,
    macro_soft_floor=0,
    taiwan_soft_floor=0,
    macro_group_cap=None,
    categories=None,
):
    """
    Claim-aware evidence-candidate retention (P2-087 / P2-108).
    - If exactly one member of a valid claim pair is selected, pull the partner in.
    - P2-108: if BOTH members missed selection but the pair is high-importance
      Global (geo summit/trade/sanctions, oil inventory, etc.), seed primary then
      independent second (capped by PAIR_SEED_MAX_PAIRS_PER_CATEGORY).
    At capacity: swap Macro above soft floor, else other non-Taiwan-floor filler.
    Never drops Taiwan below soft floor. Never forces low-quality unpaired rows.
    Does not mint corroborated / verified — evidence gate unchanged.
    """
    limit = max(0, int(limit))
    if not selected or not pool_rows or limit <= 0:
        return selected

    pairs = discover_claim_pairs(pool_rows, categories=categories)
    if not pairs:
        return selected

    by_url = {}
    for row in pool_rows:
        if isinstance(row, dict):
            u = url_fn(row)
            if u and u not in by_url:
                by_url[u] = row

    pair_urls = set()
    for a, b, _ra, _rb in pairs:
        pair_urls.add(a)
        pair_urls.add(b)

    macro_cap = (
        int(macro_group_cap)
        if macro_group_cap is not None
        else (TOP50_MACRO_GROUP_CAP if limit >= 40 else INTONI_MACRO_GROUP_CAP)
    )

    def _can_add(row):
        u = url_fn(row)
        if not u or u in used_urls:
            return False
        topic = topic_fn(row)
        if counts_topic[topic] >= max_per_topic:
            return False
        if cat_fn(row) == "global_macro" and counts_cat["global_macro"] >= macro_cap:
            return False
        return True

    def _add(row):
        if not _can_add(row):
            return False
        selected.append(row)
        u = url_fn(row)
        used_urls.add(u)
        counts_topic[topic_fn(row)] += 1
        counts_cat[cat_fn(row)] += 1
        return True

    def _swap_for(row):
        """Drop a disposable seat so pair partner can enter."""
        taiwan_floor = int(taiwan_soft_floor or 0)
        macro_floor = int(macro_soft_floor or 0)

        def _try_drop(predicate):
            for i in range(len(selected) - 1, -1, -1):
                if not predicate(selected[i]):
                    continue
                drop_u = url_fn(selected[i])
                if drop_u in pair_urls:
                    continue
                dropped = selected.pop(i)
                counts_topic[topic_fn(dropped)] = max(0, counts_topic[topic_fn(dropped)] - 1)
                counts_cat[cat_fn(dropped)] = max(0, counts_cat[cat_fn(dropped)] - 1)
                used_urls.discard(url_fn(dropped))
                if _add(row):
                    return True
                selected.insert(i, dropped)
                used_urls.add(url_fn(dropped))
                counts_topic[topic_fn(dropped)] += 1
                counts_cat[cat_fn(dropped)] += 1
                return False
            return False

        # 1) Excess Taiwan above soft floor (keeps Taiwan floor intact).
        if int(counts_cat.get("taiwan") or 0) > taiwan_floor:
            if _try_drop(lambda r: cat_fn(r) == "taiwan" and int(counts_cat.get("taiwan") or 0) > taiwan_floor):
                return True
        # 2) Non-taiwan, non-macro, non-Oil/Geo filler.
        if _try_drop(
            lambda r: cat_fn(r) not in ("taiwan", "global_macro")
            and cat_fn(r) not in PAIR_RETENTION_CATEGORIES
        ):
            return True
        # 3) Macro only above soft floor (P2-108: protect CB/macro seats).
        if int(counts_cat.get("global_macro") or 0) > macro_floor:
            if _try_drop(lambda r: cat_fn(r) == "global_macro"):
                return True
        return False

    def _admit(row):
        if url_fn(row) in used_urls:
            return True
        if len(selected) < limit:
            return _add(row)
        return _swap_for(row)

    # Prefer stronger pairs first when seeding both-out (P2-108).
    ordered_pairs = sorted(
        pairs,
        key=lambda p: (
            -int(is_high_importance_global_candidate(p[2]) and is_high_importance_global_candidate(p[3])),
            # Prefer geopolitics slightly so oil inventory pairs do not starve geo seeds.
            0 if cat_fn(p[2]) == "geopolitics" or cat_fn(p[3]) == "geopolitics" else 1,
            # Summit / US-China / trade talks ahead of generic sanctions-only.
            -(geo_seed_priority(p[2]) + geo_seed_priority(p[3])),
            -max(int(p[2].get("_score") or 0), int(p[3].get("_score") or 0)),
        ),
    )

    seeded_both_out = Counter()
    for url_a, url_b, ra, rb in ordered_pairs:
        a_in = url_a in used_urls
        b_in = url_b in used_urls
        if a_in and b_in:
            continue
        if a_in != b_in:
            # P2-087: exactly one present → pull missing partner.
            missing_url = url_b if a_in else url_a
            partner = by_url.get(missing_url)
            if partner:
                _admit(partner)
            continue
        # P2-108: both missed — seed high-importance evidence candidates only.
        seed_cat = cat_fn(ra) if cat_fn(ra) in PAIR_RETENTION_CATEGORIES else cat_fn(rb)
        if seeded_both_out[seed_cat] >= int(PAIR_SEED_MAX_PAIRS_PER_CATEGORY):
            continue
        if not (
            is_high_importance_global_candidate(ra)
            and is_high_importance_global_candidate(rb)
        ):
            continue
        # Geopolitics both-out seeds require summit / US-China / trade-talks priority
        # (not generic sanctions-only), to avoid Low-quality geo flood.
        if seed_cat == "geopolitics" and (
            geo_seed_priority(ra) < 3 or geo_seed_priority(rb) < 3
        ):
            continue
        # Higher score enters as primary; independent second follows.
        if int(ra.get("_score") or 0) >= int(rb.get("_score") or 0):
            primary, second = ra, rb
        else:
            primary, second = rb, ra
        if not _admit(primary):
            continue
        if not _admit(second):
            seeded_both_out[seed_cat] += 1
            continue
        seeded_both_out[seed_cat] += 1

    return selected[:limit]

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
        if topic_id in TAIWAN_CONFIRM_TOPIC_IDS:
            windows = TAIWAN_CONFIRM_WINDOWS
        elif topic_id in GLOBAL_CONFIRM_TOPIC_IDS:
            windows = GLOBAL_CONFIRM_WINDOWS
        else:
            windows = TIME_WINDOWS
        for window in windows:
            suffix = f" {window}" if str(window).strip() else ""
            win_id = str(window).strip().replace(" ", "_") or "none"
            queries.append({
                "queryId": f"{topic_id}__{win_id}",
                "topicId": topic_id,
                "timeWindow": window or "this week",
                "q": f"{topic_phrase}{suffix}".strip(),
            })
    return queries


def expected_query_count():
    """Expected build_queries() size after confirm-window splits (P2-076/P2-085)."""
    total = 0
    for topic_id, _phrase in TOPIC_GROUPS:
        if topic_id in TAIWAN_CONFIRM_TOPIC_IDS:
            windows = TAIWAN_CONFIRM_WINDOWS
        elif topic_id in GLOBAL_CONFIRM_TOPIC_IDS:
            windows = GLOBAL_CONFIRM_WINDOWS
        else:
            windows = TIME_WINDOWS
        total += len(windows)
    return total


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


def is_recommendation_spam(title, snippet):
    """True for investment-advice spam. Factual 'foreign investors buy/sell' is not spam."""
    hay = f"{title} {snippet}".lower()
    if not hay.strip():
        return False
    return any(marker in hay for marker in RECOMMENDATION_SPAM_MARKERS)


def topic_key_for_row(row):
    return str(row.get("topicId") or row.get("subject") or "other").strip() or "other"


def taiwan_theme_key(row):
    """
    P2-100: Taiwan market-information sub-theme for retention only.
    Returns taiwan_flows / taiwan_exports / taiwan_market_move, else None.
    Does not change top50_category_key (still 'taiwan').
    """
    topic = topic_key_for_row(row)
    if topic in TAIWAN_THEME_FLOWS:
        return "taiwan_flows"
    if topic in TAIWAN_THEME_EXPORTS:
        return "taiwan_exports"
    if topic in TAIWAN_THEME_MARKET_MOVE:
        return "taiwan_market_move"
    return None


def top50_category_key(row):
    """
    P2-083 Top50 diversity bucket (selection only; does not change subject/topicId).
    Semiconductor vs AI Infrastructure share topic semiconductor_ai — split by markers.
    P2-085: Global confirm topics map to parent Global categories.
    """
    topic = topic_key_for_row(row)
    if topic in ("oil_energy", "oil_energy_confirm"):
        return "oil_energy"
    if topic in ("geopolitics", "geopolitics_confirm"):
        return "geopolitics"
    if topic == "semiconductor_confirm":
        return "semiconductor"
    if topic == "ai_infrastructure_confirm":
        return "ai_infrastructure"
    if topic in TOP50_MACRO_TOPICS:
        return "global_macro"
    if topic.startswith("taiwan_"):
        return "taiwan"
    if topic == "semiconductor_ai":
        hay = f"{row.get('title') or ''} {row.get('snippet') or ''} {row.get('summary') or ''}".lower()
        ai_hits = sum(1 for m in TOP50_AI_MARKERS if m in hay)
        semi_hits = sum(1 for m in TOP50_SEMI_MARKERS if m in hay)
        if ai_hits > semi_hits:
            return "ai_infrastructure"
        if semi_hits > 0 or ai_hits > 0:
            # Tie or semi-leaning → semiconductor bucket; pure AI-only already handled.
            return "semiconductor" if semi_hits >= ai_hits else "ai_infrastructure"
        return "semiconductor"
    return "other"


def diversify_top50(scored_rows, limit=None, max_per_topic=None):
    """
    P2-083 Top50 selection: quality pools first, then soft category floors + Macro ceiling.
    Does not raise MAX_CANDIDATES. Does not lower filters. Empty reserve seats stay empty.
    intoNI ranking uses diversify_intoni (P2-084).
    """
    limit = MAX_CANDIDATES if limit is None else max(0, int(limit))
    max_per_topic = MAX_PER_TOPIC_TOP50 if max_per_topic is None else max(1, int(max_per_topic))
    scored_rows = list(scored_rows or [])

    by_cat = defaultdict(list)
    for score, row in scored_rows:
        if isinstance(row, dict):
            by_cat[top50_category_key(row)].append((int(score or 0), row))

    selected = []
    counts_topic = Counter()
    counts_cat = Counter()
    used_urls = set()

    def _can_add(row, *, relax_macro_cap=False):
        topic = topic_key_for_row(row)
        if counts_topic[topic] >= max_per_topic:
            return False
        cat = top50_category_key(row)
        if (
            not relax_macro_cap
            and cat == "global_macro"
            and counts_cat["global_macro"] >= TOP50_MACRO_GROUP_CAP
        ):
            return False
        return True

    def _add(row, *, relax_macro_cap=False):
        url = str(row.get("url") or "")
        if not url or url in used_urls:
            return False
        if not _can_add(row, relax_macro_cap=relax_macro_cap):
            return False
        selected.append(row)
        used_urls.add(url)
        topic = topic_key_for_row(row)
        cat = top50_category_key(row)
        counts_topic[topic] += 1
        counts_cat[cat] += 1
        return True

    def _take_from_category(cat, n):
        taken = 0
        for _score, row in by_cat.get(cat, []):
            if len(selected) >= limit or taken >= n:
                break
            if _add(row):
                taken += 1
        return taken

    # Phase 1 — soft floors for underrepresented Global categories (qualified only).
    for cat, n in TOP50_CATEGORY_RESERVES:
        _take_from_category(cat, int(n))

    # Phase 1.5 — P2-100 Taiwan theme soft reserves (flows / exports / market-move).
    # Qualified only; empty seats stay empty. Prevents semiconductor-only Taiwan fill.
    by_tw_theme = defaultdict(list)
    for score, row in by_cat.get("taiwan", []):
        theme = taiwan_theme_key(row)
        if theme:
            by_tw_theme[theme].append((score, row))
    for theme, n in TOP50_TAIWAN_THEME_RESERVES:
        taken = 0
        for _score, row in by_tw_theme.get(theme, []):
            if len(selected) >= limit or taken >= int(n):
                break
            if _add(row):
                taken += 1

    # Phase 2 — score-ordered fill with per-topic + Macro group caps.
    for _score, row in scored_rows:
        if len(selected) >= limit:
            break
        if not isinstance(row, dict):
            continue
        _add(row)

    # Phase 3 — Taiwan soft floor: backfill from Taiwan pool; swap Macro excess only.
    taiwan_need = max(0, int(TOP50_TAIWAN_SOFT_FLOOR) - int(counts_cat.get("taiwan") or 0))
    if taiwan_need > 0:
        for _score, row in by_cat.get("taiwan", []):
            if taiwan_need <= 0:
                break
            url = str(row.get("url") or "")
            if not url or url in used_urls:
                continue
            if not _can_add(row):
                continue
            if len(selected) < limit:
                if _add(row):
                    taiwan_need -= 1
                continue
            # At capacity: swap a Macro row (never another Taiwan / reserve floor row).
            swap_idx = None
            for i in range(len(selected) - 1, -1, -1):
                if top50_category_key(selected[i]) == "global_macro":
                    swap_idx = i
                    break
            if swap_idx is None:
                break
            dropped = selected.pop(swap_idx)
            dropped_topic = topic_key_for_row(dropped)
            dropped_cat = top50_category_key(dropped)
            counts_topic[dropped_topic] = max(0, counts_topic[dropped_topic] - 1)
            counts_cat[dropped_cat] = max(0, counts_cat[dropped_cat] - 1)
            used_urls.discard(str(dropped.get("url") or ""))
            if _add(row):
                taiwan_need -= 1
            else:
                # Restore if add failed.
                selected.insert(swap_idx, dropped)
                used_urls.add(str(dropped.get("url") or ""))
                counts_topic[dropped_topic] += 1
                counts_cat[dropped_cat] += 1
                break

    # P2-087 — retain confirmed Oil/Geo claim pairs (not soft-floor=2).
    pool_rows = [row for _s, row in scored_rows if isinstance(row, dict)]
    apply_claim_pair_retention(
        selected,
        pool_rows,
        limit,
        counts_topic=counts_topic,
        counts_cat=counts_cat,
        used_urls=used_urls,
        url_fn=lambda r: str(r.get("url") or ""),
        topic_fn=topic_key_for_row,
        cat_fn=top50_category_key,
        max_per_topic=max_per_topic,
        macro_soft_floor=TOP50_MACRO_SOFT_FLOOR,
        taiwan_soft_floor=TOP50_TAIWAN_SOFT_FLOOR,
        macro_group_cap=TOP50_MACRO_GROUP_CAP,
        categories=PAIR_RETENTION_CATEGORIES,
    )

    return selected[:limit]


def diversify_intoni(scored_rows, limit=20, max_per_topic=None):
    """
    P2-084 intoNI selection: soft category floors + Macro/Taiwan protection.
    Cap stays at caller limit (20). Empty floors stay empty. No promotion changes.
    """
    limit = max(0, int(limit))
    max_per_topic = MAX_PER_TOPIC_INTO_NI if max_per_topic is None else max(1, int(max_per_topic))
    scored_rows = list(scored_rows or [])
    if not scored_rows or limit <= 0:
        return []

    best_score = max(int(s or 0) for s, _r in scored_rows) if scored_rows else 0
    min_reserve_score = int(best_score * float(INTONI_RESERVE_MIN_SCORE_RATIO)) if best_score > 0 else 0

    def _row_for_cat(row):
        # News Objects use subject; Top50 rows use topicId — normalize for category key.
        if row.get("topicId"):
            return row
        return {
            "topicId": row.get("subject") or "other",
            "title": row.get("title"),
            "snippet": row.get("summary") or row.get("snippet"),
            "summary": row.get("summary"),
            "url": row.get("url") or row.get("id"),
            "subject": row.get("subject"),
        }

    by_cat = defaultdict(list)
    for score, row in scored_rows:
        if not isinstance(row, dict):
            continue
        cat = top50_category_key(_row_for_cat(row))
        by_cat[cat].append((int(score or 0), row))

    selected = []
    counts_topic = Counter()
    counts_cat = Counter()
    used_urls = set()

    def _url(row):
        return str(row.get("url") or row.get("id") or "")

    def _topic(row):
        return str(row.get("subject") or row.get("topicId") or "other").strip() or "other"

    def _cat(row):
        return top50_category_key(_row_for_cat(row))

    def _can_add(row):
        topic = _topic(row)
        if counts_topic[topic] >= max_per_topic:
            return False
        if _cat(row) == "global_macro" and counts_cat["global_macro"] >= INTONI_MACRO_GROUP_CAP:
            return False
        return True

    def _add(row):
        url = _url(row)
        if not url or url in used_urls:
            return False
        if not _can_add(row):
            return False
        selected.append(row)
        used_urls.add(url)
        counts_topic[_topic(row)] += 1
        counts_cat[_cat(row)] += 1
        return True

    def _take_from_category(cat, n, *, require_min_score=False):
        taken = 0
        for score, row in by_cat.get(cat, []):
            if len(selected) >= limit or taken >= n:
                break
            if require_min_score and int(score or 0) < min_reserve_score:
                continue
            if _add(row):
                taken += 1
        return taken

    # Phase 1 — Macro soft floor first (protect high-importance CB/Macro).
    _take_from_category("global_macro", int(INTONI_MACRO_SOFT_FLOOR), require_min_score=False)

    # Phase 2a — P2-100 Taiwan theme reserves first (flows / exports / market-move).
    by_tw_theme = defaultdict(list)
    for score, row in by_cat.get("taiwan", []):
        theme = taiwan_theme_key(_row_for_cat(row))
        if theme:
            by_tw_theme[theme].append((score, row))
    for theme, n in INTONI_TAIWAN_THEME_RESERVES:
        taken = 0
        for score, row in by_tw_theme.get(theme, []):
            if len(selected) >= limit or taken >= int(n):
                break
            if _add(row):
                taken += 1

    # Phase 2b — remaining Taiwan soft floor (other taiwan_* topics).
    taiwan_have = int(counts_cat.get("taiwan") or 0)
    _take_from_category(
        "taiwan",
        max(0, int(INTONI_TAIWAN_SOFT_FLOOR) - taiwan_have),
        require_min_score=False,
    )

    # Phase 3 — Global focus soft floors (skip if score far below pool best).
    for cat, n in INTONI_CATEGORY_RESERVES:
        _take_from_category(cat, int(n), require_min_score=True)

    # Phase 4 — remaining seats by importance/quality score.
    for _score, row in scored_rows:
        if len(selected) >= limit:
            break
        if not isinstance(row, dict):
            continue
        _add(row)

    # Phase 5 — if Macro floor missed (empty pool earlier), nothing to do; if Taiwan
    # fell short because Phase 3/4 filled, backfill Taiwan by swapping non-floor Macro excess.
    taiwan_need = max(0, int(INTONI_TAIWAN_SOFT_FLOOR) - int(counts_cat.get("taiwan") or 0))
    if taiwan_need > 0 and by_cat.get("taiwan"):
        for score, row in by_cat["taiwan"]:
            if taiwan_need <= 0 or len(selected) >= limit and counts_cat.get("global_macro", 0) <= INTONI_MACRO_SOFT_FLOOR:
                break
            url = _url(row)
            if not url or url in used_urls:
                continue
            if counts_topic[_topic(row)] >= max_per_topic:
                continue
            if len(selected) < limit:
                if _add(row):
                    taiwan_need -= 1
                continue
            # Swap Macro above soft floor only (never drop Macro below floor).
            if int(counts_cat.get("global_macro") or 0) <= int(INTONI_MACRO_SOFT_FLOOR):
                break
            swap_idx = None
            for i in range(len(selected) - 1, -1, -1):
                if _cat(selected[i]) == "global_macro":
                    # Keep at least INTONI_MACRO_SOFT_FLOOR macros.
                    if int(counts_cat.get("global_macro") or 0) <= int(INTONI_MACRO_SOFT_FLOOR):
                        break
                    swap_idx = i
                    break
            if swap_idx is None:
                break
            dropped = selected.pop(swap_idx)
            counts_topic[_topic(dropped)] = max(0, counts_topic[_topic(dropped)] - 1)
            counts_cat[_cat(dropped)] = max(0, counts_cat[_cat(dropped)] - 1)
            used_urls.discard(_url(dropped))
            if _add(row):
                taiwan_need -= 1
            else:
                selected.insert(swap_idx, dropped)
                used_urls.add(_url(dropped))
                counts_topic[_topic(dropped)] += 1
                counts_cat[_cat(dropped)] += 1
                break

    # P2-087 — retain confirmed Oil/Geo claim pairs through intoNI (cap stays 20).
    pool_rows = [row for _s, row in scored_rows if isinstance(row, dict)]
    apply_claim_pair_retention(
        selected,
        pool_rows,
        limit,
        counts_topic=counts_topic,
        counts_cat=counts_cat,
        used_urls=used_urls,
        url_fn=_url,
        topic_fn=_topic,
        cat_fn=_cat,
        max_per_topic=max_per_topic,
        macro_soft_floor=INTONI_MACRO_SOFT_FLOOR,
        taiwan_soft_floor=INTONI_TAIWAN_SOFT_FLOOR,
        macro_group_cap=INTONI_MACRO_GROUP_CAP,
        categories=PAIR_RETENTION_CATEGORIES,
    )

    return selected[:limit]


def diversify_by_topic(scored_rows, limit, max_per_topic, prefer_prefixes=None, min_prefer=0):
    """
    Score-ordered selection with soft per-topic caps (P2-074).
    Does not raise global limit. If prefer_prefixes + min_prefer are set, backfill
    preferred topics from deferred pool before filling remaining slots by score.
    scored_rows: iterable of (score, row) already sorted best-first.
    """
    limit = max(0, int(limit))
    max_per_topic = max(1, int(max_per_topic))
    prefer_prefixes = tuple(prefer_prefixes or ())
    min_prefer = max(0, int(min_prefer or 0))

    selected = []
    counts = {}
    deferred = []

    def _count(topic):
        return int(counts.get(topic) or 0)

    def _add(row):
        topic = topic_key_for_row(row)
        selected.append(row)
        counts[topic] = _count(topic) + 1

    for _score, row in scored_rows:
        if not isinstance(row, dict):
            continue
        topic = topic_key_for_row(row)
        if _count(topic) < max_per_topic:
            _add(row)
            if len(selected) >= limit:
                break
        else:
            deferred.append(row)

    def _is_prefer(row):
        topic = topic_key_for_row(row)
        return any(topic.startswith(p) for p in prefer_prefixes)

    prefer_count = sum(1 for row in selected if _is_prefer(row))
    if prefer_prefixes and prefer_count < min_prefer and len(selected) <= limit:
        # Pull preferred rows from deferred (still respecting max_per_topic).
        still = []
        for row in deferred:
            if len(selected) >= limit and prefer_count >= min_prefer:
                still.append(row)
                continue
            if prefer_count < min_prefer and _is_prefer(row) and _count(topic_key_for_row(row)) < max_per_topic:
                # Swap out lowest-priority non-prefer if at capacity.
                if len(selected) >= limit:
                    swap_idx = None
                    for i in range(len(selected) - 1, -1, -1):
                        if not _is_prefer(selected[i]):
                            swap_idx = i
                            break
                    if swap_idx is None:
                        still.append(row)
                        continue
                    dropped = selected.pop(swap_idx)
                    dropped_topic = topic_key_for_row(dropped)
                    counts[dropped_topic] = max(0, _count(dropped_topic) - 1)
                    still.append(dropped)
                _add(row)
                prefer_count += 1
            else:
                still.append(row)
        deferred = still

    if len(selected) < limit:
        for row in deferred:
            if len(selected) >= limit:
                break
            topic = topic_key_for_row(row)
            # P2-074: keep soft cap on fill — do not let one topic reclaim the window.
            if _count(topic) >= max_per_topic:
                continue
            _add(row)

    return selected[:limit]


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
    """
    Rank candidates for Top50. P2-061 preservation bonuses prefer novel / upcoming /
    Taiwan / high-importance topics without bypassing freshness or dedup filters.
    Cap size unchanged (MAX_CANDIDATES).
    """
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
    preserve = preservation_bonus(row)
    return weight * 10 + fresh * 3 + upcoming_bonus + preserve


def preservation_bonus(row):
    """Minimal candidate-preservation signal for Top50 ranking (does not raise caps)."""
    title = str(row.get("title") or "")
    snippet = str(row.get("snippet") or "")
    hay = f"{title} {snippet}".lower()
    topic = str(row.get("topicId") or "")
    bonus = 0
    # Upcoming / scheduled windows already get a small window bonus; reinforce content cues.
    if row.get("timeWindow") in ("upcoming", "scheduled"):
        bonus += 3
    if any(k in hay for k in ("scheduled", "upcoming", "next week", "this week", "rate decision", "fomc", "法說會")):
        bonus += 2
    # Taiwan-specific importance
    if topic.startswith("taiwan_") or any(k in hay for k in ("taiwan", "taiex", "台股", "外資", "台積電", "tsmc")):
        bonus += 3
    # P2-100: prefer market-information Taiwan themes over generic color when scores tie.
    if topic in TAIWAN_THEME_FLOWS or topic in TAIWAN_THEME_EXPORTS or topic in TAIWAN_THEME_MARKET_MOVE:
        bonus += 3
    # High-importance macro topics
    if topic in ("central_banks", "inflation", "employment", "taiwan_institutional_flows", "taiwan_semiconductor"):
        bonus += 2
    # Official/discovery cross-reference cues in snippet titles
    if any(k in hay for k in ("federal reserve", "fomc", "bls", "eia", "fsc", "金管會", "twse", "證交所", "boj", "ecb")):
        bonus += 2
    # Prefer concrete event language over generic market color
    if any(k in hay for k in ("raises", "cuts", "hikes", "holds", "acquires", "earnings", "guidance", "orders", "升息", "降息", "財報")):
        bonus += 2
    # P2-108: geopolitics high-importance (summit / trade talks / US-China get strong
    # boost; tariff/sanctions-only get mild boost). Selection ranking only.
    geo_prio = geo_seed_priority({"title": title, "snippet": snippet, "topicId": topic})
    if topic in ("geopolitics", "geopolitics_confirm") or geo_prio:
        if geo_prio >= 3:
            bonus += 6
        elif geo_prio > 0:
            bonus += 2
    return bonus


def rank_discovery_for_ni(news_list, limit=20, now=None):
    """
    Rank already-normalized Discovery News Objects for controlled NI intake.
    P2-074/P2-084: soft category diversity so Taiwan+Macro cannot consume the full intoNI window.
    Cap remains caller limit (20). Does not change promotion / evidence rules.
    """
    now = now or datetime.now(timezone.utc)
    scored = []
    for row in news_list or []:
        if not isinstance(row, dict):
            continue
        # Drop recommendation-advice spam even if it slipped into normalized store.
        if is_recommendation_spam(row.get("title"), row.get("summary") or row.get("snippet")):
            continue
        proxy = {
            "topicId": row.get("subject") or "other",
            "publishedTime": row.get("publishedTime") or row.get("published"),
            "timeWindow": row.get("timeWindow"),
            "title": row.get("title"),
            "snippet": row.get("summary") or row.get("snippet"),
        }
        scored.append((prefilter_score(proxy, now=now), row))
    scored.sort(key=lambda pair: (-int(pair[0]), str(pair[1].get("publishedTime") or ""), str(pair[1].get("url") or "")))
    return diversify_intoni(
        scored,
        limit=limit,
        max_per_topic=MAX_PER_TOPIC_INTO_NI,
    )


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
        if is_recommendation_spam(title, snippet):
            rejected.append({"reason": "recommendation_spam", "title": title})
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
    scored_pairs = [(int(row.get("_score") or 0), row) for row in kept]
    # P2-083: Top50 uses category diversity; intoNI still uses diversify_by_topic.
    selected = diversify_top50(
        scored_pairs,
        limit=MAX_CANDIDATES,
        max_per_topic=MAX_PER_TOPIC_TOP50,
    )
    selected_urls = {str(r.get("url") or "") for r in selected}
    for row in kept:
        if str(row.get("url") or "") not in selected_urls:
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
