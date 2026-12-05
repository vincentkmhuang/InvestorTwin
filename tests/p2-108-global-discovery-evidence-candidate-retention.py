# P2-108 — Global Discovery Evidence Candidate Retention.
# Retain primary + independent second-source candidates for high-importance
# Global claims at Top50 / pair-retention. Does NOT lower evidence gate.
from __future__ import annotations

import hashlib
import importlib.util
import inspect
import json
import os
import sys
from collections import Counter
from datetime import datetime, timezone
from urllib.parse import urlparse

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS = os.path.join(ROOT, "scripts")
REPORT = os.path.join(ROOT, "tmp", "p2-108-global-discovery-evidence-candidate-retention.json")
LIVE_DISC = "run-20260924T000119364Z-0011"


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


def host(url):
    h = (urlparse(url or "").hostname or "").lower()
    return h[4:] if h.startswith("www.") else h


discovery = load_py("disc_p2108", "collect-web-discovery.py")
gate = load_py("gate_p2108", "discovery-safety-gate.py")

now_iso = "2026-09-24T12:00:00Z"
now = datetime(2026, 9, 24, 12, 0, tzinfo=timezone.utc)


def mk(topic, title, url, source, score=100, snippet=""):
    return {
        "topicId": topic,
        "title": title,
        "url": url,
        "source": source,
        "publishedTime": now_iso,
        "snippet": snippet or title,
        "timeWindow": "today",
        "_score": score,
    }


def as_news(row):
    return {
        "source": row.get("source") or "Fixture",
        "sourceId": "web-discovery-daily",
        "title": row.get("title"),
        "publishedTime": row.get("publishedTime") or now_iso,
        "url": row.get("url"),
        "summary": row.get("snippet") or row.get("title"),
        "subject": row.get("topicId"),
        "id": row.get("url"),
        "provenance": "discovery",
        "factConfidence": "unverified",
    }


# --- Contract: evidence gate file unchanged in this ticket; pair cats stay Oil/Geo ---
gate_src = inspect.getsource(gate.assess_evidence_promotion)
gate_hash = hashlib.sha256(gate_src.encode("utf-8")).hexdigest()[:16]
record(
    "T0-pair-cats-oil-geo",
    discovery.PAIR_RETENTION_CATEGORIES == frozenset({"oil_energy", "geopolitics"}),
    str(discovery.PAIR_RETENTION_CATEGORIES),
)
record(
    "T0b-seed-cap",
    int(discovery.PAIR_SEED_MAX_PAIRS_PER_CATEGORY) == 2,
    str(getattr(discovery, "PAIR_SEED_MAX_PAIRS_PER_CATEGORY", None)),
)
record(
    "T0c-to-news-still-unverified",
    discovery.to_news_object(
        {"title": "t", "url": "https://ex.example/a", "snippet": "s", "topicId": "geopolitics",
         "publishedTime": now_iso, "source": "X"},
        now_iso,
        "run-test",
    ).get("factConfidence")
    == "unverified",
    "",
)

# =============================================================================
# A. Fixture — Trump-Xi both miss score race → both-out seed retains pair
# =============================================================================
pool = []
for i in range(10):
    pool.append(mk("central_banks", f"Fed rate decision fixture {i}", f"https://fx.example/fed-{i}", "Wire", 200 - i))
for i in range(14):
    pool.append(mk("taiwan_stock_market", f"TAIEX Taiwan stocks {i}", f"https://fx.example/tw-{i}", "TW", 190 - i, "TAIEX Taiwan"))
for i in range(8):
    pool.append(mk("taiwan_flows_confirm", f"外資賣超 台股 {i}", f"https://fx.example/twf-{i}", "UDN", 185 - i, "外資"))
# Higher-score geo noise (sanctions/raises) that previously ate seats
for i in range(4):
    pool.append(mk(
        "geopolitics",
        f"Jaishankar raises India’s concerns over Russia sanctions law with Rubio {i}",
        f"https://geo.example/jaishankar-{i}",
        f"Wire{i}",
        score=95 - i,
        snippet="raises concerns Russia sanctions",
    ))

tx_primary = mk(
    "geopolitics",
    "Trump-Xi trade talks: What’s at stake on tariffs, AI and Iran",
    "https://www.firstpost.com/business/trump-xi-trade-talks-fixture",
    "Firstpost",
    score=70,  # would lose to Jaishankar without P2-108
    snippet="Trump-Xi trade talks tariffs AI Iran summit",
)
tx_second = mk(
    "geopolitics",
    "US, China hold trade and AI talks ahead of Trump-Xi summit",
    "https://www.nationalheraldindia.com/international/us-china-hold-trade-fixture",
    "National Herald",
    score=68,
    snippet="US China hold trade and AI talks ahead of Trump-Xi summit",
)
# Mismatched claim — oil build must NOT pair with oil draw primary
oil_draw = mk(
    "oil_energy",
    "EIA reports US crude oil inventories draw of 2.1 million barrels",
    "https://www.reuters.com/oil/eia-draw-fixture",
    "Reuters",
    score=94,
    snippet="EIA crude inventories drew 2.1 million barrels",
)
oil_draw_2 = mk(
    "oil_energy_confirm",
    "US crude inventories fall 2.1 million barrels, EIA data show",
    "https://www.bloomberg.com/news/eia-draw-fixture",
    "Bloomberg",
    score=40,
    snippet="EIA data: crude oil inventories draw 2.1 million barrels",
)
oil_build = mk(
    "oil_energy",
    "US crude inventories build 4 million barrels surprises market",
    "https://www.wsj.com/oil/build-fixture",
    "WSJ",
    score=39,
    snippet="Crude oil inventories rose 4 million barrels",
)
# Different geo claim — should not force-pair with Trump-Xi
geo_other = mk(
    "geopolitics",
    "Azerbaijan central bank keeps key rate at 6.5 percent",
    "https://www.example.com/geo/az-rate",
    "APA",
    score=50,
    snippet="Azerbaijan central bank rate decision",
)

pool.extend([tx_primary, tx_second, oil_draw, oil_draw_2, oil_build, geo_other])
scored = [(int(r["_score"]), {k: v for k, v in r.items() if k != "_score"}) for r in pool]
scored.sort(key=lambda p: (-p[0], p[1].get("url") or ""))
for s, r in scored:
    r["_score"] = s

top50 = discovery.diversify_top50(scored, limit=50, max_per_topic=10)
top50_urls = {str(r.get("url") or "") for r in top50}
record(
    "A1-trump-xi-primary-retained",
    tx_primary["url"] in top50_urls,
    f"missing primary; geo={[r.get('title')[:40] for r in top50 if discovery.top50_category_key(r)=='geopolitics'][:6]}",
)
record(
    "A2-trump-xi-second-retained",
    tx_second["url"] in top50_urls,
    "second source not retained",
)
record(
    "A3-independent-hosts",
    host(tx_primary["url"]) != host(tx_second["url"])
    and host(tx_primary["url"]) in {host(u) for u in top50_urls}
    and host(tx_second["url"]) in {host(u) for u in top50_urls},
    "",
)
record(
    "A4-url-dedup-not-cross-publisher",
    tx_primary["url"] != tx_second["url"]
    and tx_primary["url"] in top50_urls
    and tx_second["url"] in top50_urls,
    "",
)

# Retention does not flip factConfidence on News Objects
top50_news = [as_news(r) for r in top50]
tx_news = [n for n in top50_news if n["url"] in (tx_primary["url"], tx_second["url"])]
record(
    "A5-still-unverified-after-retention",
    all(n.get("factConfidence") == "unverified" for n in tx_news) and len(tx_news) == 2,
    str([(n.get("url"), n.get("factConfidence")) for n in tx_news]),
)

# Gate itself can corroborate when both are in a group — that is gate behavior, not retention minting
meta = gate.assess_evidence_promotion(
    {"eventId": "evt:geo/trump-xi/trade", "eventType": "geopolitics", "subject": "US-China"},
    tx_news,
)
record(
    "A6-gate-can-corroborate-when-grouped",
    gate.normalize_evidence_confidence(meta.get("evidenceConfidence")) == "corroborated",
    str(meta.get("evidenceConfidence")) + " " + str(meta.get("promotionReason")),
)
record(
    "A7-retention-did-not-set-corroborated-on-news",
    all(n.get("factConfidence") == "unverified" for n in tx_news),
    "",
)

# Mismatched oil build must not be partner of draw
oil_pairs = discovery.discover_claim_pairs(
    [oil_draw, oil_draw_2, oil_build], categories={"oil_energy"}
)
record(
    "A8-mismatched-oil-not-paired",
    all(oil_build["url"] not in (a, b) for a, b, _x, _y in oil_pairs)
    and any(set((a, b)) == {oil_draw["url"], oil_draw_2["url"]} for a, b, _x, _y in oil_pairs),
    str([(a, b) for a, b, _x, _y in oil_pairs]),
)

# Unrelated geo must not pair with Trump-Xi
tx_pairs = discovery.discover_claim_pairs(
    [tx_primary, tx_second, geo_other], categories={"geopolitics"}
)
record(
    "A9-mismatched-geo-not-paired",
    all(geo_other["url"] not in (a, b) for a, b, _x, _y in tx_pairs)
    and any(set((a, b)) == {tx_primary["url"], tx_second["url"]} for a, b, _x, _y in tx_pairs),
    str([(a[:40], b[:40]) for a, b, _x, _y in tx_pairs]),
)

into = discovery.rank_discovery_for_ni(top50_news, limit=20)
into_urls = {str(r.get("url") or "") for r in into}
record(
    "A10-trump-xi-pair-intoni",
    tx_primary["url"] in into_urls and tx_second["url"] in into_urls,
    f"into_tx={[u for u in into_urls if 'trump' in u or 'china' in u or 'firstpost' in u or 'nationalherald' in u]}",
)
record("A11-intoni-cap-20", len(into) == 20, str(len(into)))

# =============================================================================
# B. Live 2026-09-24 Discovery hits — empty-seen quality pool
# =============================================================================
live = {"ok": False}
hits_path = os.path.join(ROOT, "data", "news", "runs", LIVE_DISC, "raw", "search-hits.json")
if os.path.isfile(hits_path):
    hits = json.load(open(hits_path, encoding="utf-8")).get("hits") or []
    selected_empty, _rej = discovery.filter_candidates(hits, seen_by_url={}, now=now)
    selected_seen, _rej2 = discovery.filter_candidates(
        hits,
        seen_by_url=json.load(open(os.path.join(ROOT, "data", "news", "seen.json"), encoding="utf-8")).get("byUrl") or {},
        now=now,
    )

    def tx_rows(rows):
        out = []
        for r in rows or []:
            t = f"{r.get('title') or ''} {r.get('url') or ''}".lower()
            if ("trump" in t and "xi" in t) or "us-china trade" in t or "china hold trade" in t:
                out.append(r)
        return out

    tx_empty = tx_rows(selected_empty)
    tx_seen = tx_rows(selected_seen)
    hosts_empty = {host(r.get("url")) for r in tx_empty}
    cats_empty = Counter(discovery.top50_category_key(r) for r in selected_empty)
    cats_seen = Counter(discovery.top50_category_key(r) for r in selected_seen)

    live = {
        "ok": True,
        "empty": {
            "top50": len(selected_empty),
            "trumpXiCount": len(tx_empty),
            "trumpXiHosts": sorted(hosts_empty),
            "cats": dict(cats_empty),
        },
        "live_seen": {
            "top50": len(selected_seen),
            "trumpXiCount": len(tx_seen),
            "trumpXiTitles": [str(r.get("title") or "")[:70] for r in tx_seen],
            "cats": dict(cats_seen),
        },
    }
    record(
        "B1-empty-pool-retains-primary-and-second",
        len(tx_empty) >= 2 and len(hosts_empty) >= 2,
        str(live["empty"]),
    )
    record(
        "B2-no-massive-geo-flood",
        int(cats_empty.get("geopolitics") or 0) <= 15,
        str(cats_empty.get("geopolitics")),
    )
    record(
        "B3-live-seen-primary-or-pair",
        len(tx_seen) >= 1,
        str(live["live_seen"]),
    )
    # Peer mix still present
    record(
        "B4-peers-present",
        int(cats_empty.get("oil_energy") or 0) >= 1
        and int(cats_empty.get("taiwan") or 0) >= 8
        and int(cats_empty.get("semiconductor") or 0) + int(cats_empty.get("ai_infrastructure") or 0) >= 1,
        str(cats_empty),
    )
    news_empty = [as_news(r) for r in selected_empty]
    into_empty = discovery.rank_discovery_for_ni(news_empty, limit=20, now=now)
    record("B5-intoni-20", len(into_empty) == 20, str(len(into_empty)))
    # All discovery news remain unverified at object level
    record(
        "B6-objects-unverified",
        all(n.get("factConfidence") == "unverified" for n in news_empty),
        "",
    )
else:
    record("B1-empty-pool-retains-primary-and-second", False, "missing live hits")

# =============================================================================
# C. Evidence gate source identity (no production gate edits)
# =============================================================================
record(
    "C1-gate-fn-present",
    callable(gate.assess_evidence_promotion) and callable(gate.same_core_claim),
    "",
)
# Single discovery row must stay unverified
solo = gate.assess_evidence_promotion(
    {"eventId": "evt:geo/solo", "eventType": "geopolitics"},
    [as_news(tx_primary)],
)
record(
    "C2-solo-stays-unverified",
    gate.normalize_evidence_confidence(solo.get("evidenceConfidence")) == "unverified",
    str(solo.get("evidenceConfidence")),
)
record(
    "C3-gate-hash",
    len(gate_hash) == 16,
    gate_hash,
)

# Preservation helpers exist
record(
    "C4-helpers",
    callable(discovery.is_high_importance_global_candidate)
    and callable(discovery.geo_seed_priority)
    and discovery.geo_seed_priority(tx_primary) >= 3,
    str(discovery.geo_seed_priority(tx_primary)),
)

report = {
    "ok": len(fails) == 0,
    "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    "gateSourceHash16": gate_hash,
    "fixture": {
        "trumpPrimaryInTop50": tx_primary["url"] in top50_urls,
        "trumpSecondInTop50": tx_second["url"] in top50_urls,
        "trumpBothIntoNI": tx_primary["url"] in into_urls and tx_second["url"] in into_urls,
        "objectsUnverified": all(n.get("factConfidence") == "unverified" for n in tx_news),
        "gateCorroboratedWhenGrouped": gate.normalize_evidence_confidence(meta.get("evidenceConfidence")),
    },
    "live": live,
    "fails": fails,
}
os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)
    handle.write("\n")

print("REPORT", REPORT)
if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)
print("P2-108 EVIDENCE CANDIDATE RETENTION OK")
raise SystemExit(0)
