# P2-090 — Morning Brief Final Quality Validation (audit only).
# Uses latest live production brief + handoff. NO production code changes.
from __future__ import annotations

import importlib.util
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS = os.path.join(ROOT, "scripts")
REPORT = os.path.join(ROOT, "tmp", "p2-090-morning-brief-final-quality.json")
BRIEF_PATH = os.path.join(ROOT, "data", "morning-brief.json")
HANDOFF_PATH = os.path.join(ROOT, "data", "research-candidates-handoff.json")
STATUS_PATH = os.path.join(ROOT, "data", "morning-brief-update-status.json")


def load_py(name, filename):
    path = os.path.join(SCRIPTS, filename)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fails = []


def record(name, ok, detail=""):
    status = "PASS" if ok else "FAIL"
    print(status + " " + name + ((" " + detail) if detail and not ok else ""))
    if not ok:
        fails.append(name + ": " + (detail or "failed"))


def unk(reason):
    return {"status": "UNKNOWN", "reason": reason}


generate = load_py("gen_p2090", "generate-morning-brief.py")
gate = load_py("gate_p2090", "discovery-safety-gate.py")

brief = json.load(open(BRIEF_PATH, encoding="utf-8"))
handoff = json.load(open(HANDOFF_PATH, encoding="utf-8")) if os.path.isfile(HANDOFF_PATH) else {}
status = json.load(open(STATUS_PATH, encoding="utf-8")) if os.path.isfile(STATUS_PATH) else {}

brief_date = str(brief.get("date") or "")
evals = handoff.get("evaluations") or []
events = {e.get("eventId"): e for e in (handoff.get("events") or [])}
news_by = {}
for n in handoff.get("news") or []:
    for key in (n.get("id"), n.get("url")):
        if key:
            news_by[str(key)] = n

eval_by_ref = {e.get("eventRef"): e for e in evals if e.get("eventRef")}


def news_for_event(eid):
    ev = events.get(eid) or {}
    rows = []
    for ref in ev.get("newsRefs") or []:
        row = news_by.get(str(ref))
        if row:
            rows.append(row)
    return rows


def is_discovery_news(row):
    return str(row.get("provenance") or "") == "discovery" or str(row.get("sourceId") or "") == "web-discovery-daily"


# Live packet selection from production root (same handoff/evidence)
root = ROOT
exec_packets = generate.collect_executive_events(root, brief_date)
today_packets = generate.collect_today_candidate_events(root, brief_date)
g_market = generate.collect_market_section_events(root, brief_date, region="global")
tw_market = generate.collect_market_section_events(root, brief_date, region="taiwan")
packets_all = generate._collect_event_packets(root, brief_date)

# =============================================================================
# 1. Executive Summary
# =============================================================================
exec_text = str(brief.get("executiveSummary") or "")
exec_lines = [ln.strip() for ln in exec_text.split("\n") if ln.strip() and re.match(r"^\d+\.", ln.strip())]
# Numbered Top-N event blocks?
exec_is_numbered_top = len(exec_lines) >= 1
exec_count = len(exec_lines) if exec_is_numbered_top else (1 if exec_text and "INSUFFICIENT" not in exec_text.upper() else 0)
# Personal relevance markers that should NOT drive Exec
personal_markers = ("對我的投資", "既有 Research", "Thesis", "持倉", "research-card", "Investor DNA")
exec_uses_personal = any(m in exec_text for m in personal_markers)
# Hard-pad: numbered 1..3 with empty/generic slots
exec_padded = bool(re.search(r"1\.\s*.+\n+2\.\s*.+\n+3\.\s*(暫無|不足|N/A|待補)", exec_text, re.I | re.S))
# Fallback market regime (not event Top-3)
exec_is_market_fallback = (
    len(exec_packets) == 0
    and exec_count == 1
    and not exec_is_numbered_top
)
executive_audit = {
    "packetCount": len(exec_packets),
    "numberedBlocks": len(exec_lines),
    "isMarketImportanceTop3": False,  # requires 1–3 event blocks ranked by market importance
    "usesPersonalRelevanceInstead": exec_uses_personal,
    "hardPaddedTo3": exec_padded,
    "mode": "market_inference_fallback" if exec_is_market_fallback else (
        "event_blocks" if exec_is_numbered_top else "other"
    ),
    "textPreview": exec_text[:180],
}
if exec_is_numbered_top and 1 <= len(exec_lines) <= 3 and not exec_uses_personal and not exec_padded:
    executive_audit["isMarketImportanceTop3"] = True
    executive_audit["verdict"] = "PASS"
elif exec_is_market_fallback and not exec_uses_personal and not exec_padded:
    # Honest fallback, but does NOT meet Top-3 market-news requirement
    executive_audit["verdict"] = "PARTIAL"
    executive_audit["note"] = (
        "0 executive-eligible events → market-inference fallback; "
        "does not pad to 3; not personal-relevance driven; NOT market-news Top 3"
    )
else:
    executive_audit["verdict"] = "FAIL"

record(
    "T1-exec-no-personal-no-pad",
    not exec_uses_personal and not exec_padded,
    "",
)

# =============================================================================
# 2. Market Temperature
# =============================================================================
mt = brief.get("marketTemperature") or {}
required = ["Dow", "S&P 500", "Nasdaq", "SOX", "TAIEX"]
fields = ("value", "changeDoD", "changeDoDPercent", "asOf")
temp_rows = {}
temp_ok = True
for label in required:
    row = mt.get(label) or {}
    temp_rows[label] = {f: row.get(f) for f in fields}
    for f in fields:
        if row.get(f) in (None, ""):
            temp_ok = False
gold = mt.get("Gold") or {}
gold_unknown = all(str(gold.get(f) or "").upper() == "UNKNOWN" for f in fields)
temperature_audit = {
    "requiredComplete": temp_ok,
    "rows": temp_rows,
    "gold": {f: gold.get(f) for f in fields},
    "goldCorrectlyUnknown": gold_unknown,
    "verdict": "PASS" if temp_ok and gold_unknown else ("FAIL" if not temp_ok else "PASS"),
}
record("T2-market-temperature", temp_ok and gold_unknown, "")

# =============================================================================
# 3. Global Market & News
# =============================================================================
g_items = (brief.get("globalMarketAndNews") or {}).get("items") or []
g_count = len(g_items)
g_imps = [int(x.get("importance") or 0) for x in g_items]
g_sorted = g_imps == sorted(g_imps, reverse=True) if g_imps else True
g_sources = []
g_conf = []
g_disc = []
for it in g_items:
    eid = it.get("eventRef")
    evl = eval_by_ref.get(eid) or {}
    conf = gate.normalize_evidence_confidence(evl.get("evidenceConfidence") or it.get("evidenceConfidence"))
    rows = news_for_event(eid)
    disc = bool(evl.get("discoveryOnly") is True) or (any(is_discovery_news(r) for r in rows) and not any(not is_discovery_news(r) for r in rows))
    fixed = any(not is_discovery_news(r) for r in rows)
    g_conf.append(conf)
    g_disc.append(disc)
    g_sources.append({
        "eventRef": eid,
        "conf": conf,
        "discoveryOnly": disc,
        "hasFixed": fixed,
        "source": it.get("source"),
        "importance": it.get("importance"),
        "relevance": it.get("relevance"),
        "templated": ("【UNKNOWN】" in str(it.get("title") or "")) or ("目前資料顯示" in str(it.get("title") or "")),
        "title": (it.get("newsTitle") or it.get("title") or "")[:80],
    })
g_has_fixed = any(s.get("hasFixed") for s in g_sources)
g_has_disc = any(s.get("discoveryOnly") for s in g_sources)
g_corr_used = all(
    s["conf"] in ("corroborated", "verified")
    for s in g_sources
    if s.get("discoveryOnly")
) if any(s.get("discoveryOnly") for s in g_sources) else True
g_all_safe_conf = all(
    (not s.get("discoveryOnly")) or s["conf"] in ("corroborated", "verified")
    for s in g_sources
)
# Count band 3–5 preferred; 1–2 without padding is acceptable under no-hard-pad rule
g_in_band = 3 <= g_count <= 5
global_audit = {
    "count": g_count,
    "inPreferredBand3to5": g_in_band,
    "importanceSortedDesc": g_sorted,
    "hasFixed": g_has_fixed,
    "hasDiscovery": g_has_disc,
    "corrVerifiedUsedCorrectly": g_corr_used and g_all_safe_conf,
    "items": g_sources,
    "templatedCount": sum(1 for s in g_sources if s.get("templated")),
    "verdict": (
        "PASS" if g_in_band and g_sorted and (g_has_fixed or g_has_disc) and g_corr_used
        else "PARTIAL" if g_count >= 1 and g_count < 3 and g_corr_used and g_all_safe_conf
        else "FAIL"
    ),
}
# Live market packets corroborate evidence safety for Global
unver_in_g = [
    p.get("eventId") for p in g_market
    if p.get("discoveryOnly") is True
    and gate.normalize_evidence_confidence(p.get("evidenceConfidence")) == "unverified"
]

# =============================================================================
# 4. Taiwan Market & News
# =============================================================================
tw_items = (brief.get("taiwanMarketAndNews") or {}).get("items") or []
tw_count = len(tw_items)
tw_imps = [int(x.get("importance") or 0) for x in tw_items]
tw_sources = []
for it in tw_items:
    eid = it.get("eventRef")
    evl = eval_by_ref.get(eid) or {}
    conf = gate.normalize_evidence_confidence(evl.get("evidenceConfidence"))
    rows = news_for_event(eid)
    disc = bool(evl.get("discoveryOnly") is True) or (
        any(is_discovery_news(r) for r in rows) and not any(not is_discovery_news(r) for r in rows)
    )
    tw_sources.append({
        "eventRef": eid,
        "conf": conf,
        "discoveryOnly": disc,
        "hasFixed": any(not is_discovery_news(r) for r in rows),
        "source": it.get("source"),
        "importance": it.get("importance"),
        "relevance": it.get("relevance"),
        "eventType": it.get("eventType"),
        "title": (it.get("newsTitle") or it.get("title") or "")[:80],
    })
tw_low_value = sum(
    1 for s in tw_sources
    if int(s.get("importance") or 0) <= 1 and str(s.get("eventType") or "").startswith("Other")
)
tw_has_disc = any(s.get("discoveryOnly") for s in tw_sources)
tw_has_fixed = any(s.get("hasFixed") for s in tw_sources)
# Hard-stuff: filling 3–5 with low-importance Other filings when no high-importance Taiwan news
tw_hard_stuff = tw_count >= 3 and tw_low_value == tw_count and tw_low_value >= 3
taiwan_audit = {
    "count": tw_count,
    "inPreferredBand3to5": 3 <= tw_count <= 5,
    "hasFixed": tw_has_fixed,
    "hasTaiwanDiscovery": tw_has_disc,
    "allLowImportanceOther": tw_low_value == tw_count and tw_count > 0,
    "hardStuffedLowValue": tw_hard_stuff,
    "items": tw_sources,
    "verdict": (
        "FAIL" if tw_hard_stuff
        else "PARTIAL" if tw_has_fixed and not tw_has_disc and tw_low_value >= tw_count // 2
        else "PASS" if 3 <= tw_count <= 5 and tw_has_fixed and not tw_hard_stuff
        else "UNKNOWN"
    ),
    "note": (
        "All Taiwan Brief items are Fixed MOPS corporate filings (importance=1 Other); "
        "not Taiwan-market-importance ranked news; Discovery landed 0"
        if tw_hard_stuff or (tw_low_value == tw_count)
        else None
    ),
}

# =============================================================================
# 5. Macro Decision Lens
# =============================================================================
macro = brief.get("macroDecisionLens") or []
macro_text = "\n".join(str(x) for x in macro)
# Soft inference language present
has_hedge = any(k in macro_text for k in ("可能", "偏支持", "偏限制", "顯示", "背景"))
# Causal-as-FACT smell: "導致", "已確認通膨", "因為…所以市場必然"
causal_fact_smell = bool(re.search(r"(已確認|必然導致|因此市場已經|因果已證)", macro_text))
# Lens items are plain strings — no explicit FACT/INFERENCE tags in production output
explicit_tags = any(str(x).strip().startswith(("FACT", "INFERENCE", "UNKNOWN")) or "【FACT】" in str(x) for x in macro)
# Data support: rates/oil/vix language aligned with temperature
mt_us10 = (mt.get("US10Y") or {}).get("changeDoD")
mt_wti = (mt.get("WTI") or {}).get("changeDoD")
mt_vix = (mt.get("VIX") or {}).get("changeDoD")
data_supported = bool(macro) and ("利率" in macro_text or "能源" in macro_text or "波動" in macro_text)
macro_audit = {
    "itemCount": len(macro),
    "items": macro,
    "dataSupported": data_supported,
    "explicitFactInferenceTags": explicit_tags,
    "hedgedInferenceLanguage": has_hedge,
    "causalWrittenAsFact": causal_fact_smell,
    "evidenceSnapshot": {"US10Y_changeDoD": mt_us10, "WTI_changeDoD": mt_wti, "VIX_changeDoD": mt_vix},
    "verdict": (
        "PASS" if data_supported and has_hedge and not causal_fact_smell
        else "PARTIAL" if data_supported and not causal_fact_smell
        else "FAIL"
    ),
    "note": (
        "Lens lines are reader prose without explicit FACT/INFERENCE labels; "
        "hedging language present; no causal-as-FACT detected"
        if data_supported and not causal_fact_smell
        else None
    ),
}

# =============================================================================
# 6. Key Events
# =============================================================================
key = brief.get("upcomingEvents") or []
key_rows = []
future_ok = 0
unconfirmed = 0
empty_when = 0
for it in key:
    when = str(it.get("when") or "").strip()
    title = str(it.get("title") or "")
    unconf = "尚未官方確認" in title or "unknown" in str(it.get("eventId") or "").lower()
    if unconf:
        unconfirmed += 1
    if not when:
        empty_when += 1
    # Future relative to brief_date
    is_future = bool(when and when >= brief_date)
    if is_future:
        future_ok += 1
    key_rows.append({
        "eventId": it.get("eventId"),
        "title": title[:100],
        "when": when or None,
        "unconfirmed": unconf,
        "isFutureDated": is_future,
        "source": it.get("source"),
    })
has_fed = any("fed" in str(r.get("eventId") or "").lower() or "fed" in str(r.get("title") or "").lower() for r in key_rows)
has_boj = any("boj" in str(r.get("eventId") or "").lower() or "boj" in str(r.get("title") or "").lower() for r in key_rows)
# Separated from market news: key events use calendar ids
separated = all(str(r.get("eventId") or "").startswith("cal:") for r in key_rows) if key_rows else True
# Hard pad: filled to MAX with empty-when unconfirmed generics
key_hard_pad = len(key) >= 5 and empty_when == len(key) and unconfirmed == len(key)
key_audit = {
    "count": len(key),
    "futureDatedCount": future_ok,
    "emptyWhenCount": empty_when,
    "unconfirmedCount": unconfirmed,
    "hasFed": has_fed,
    "hasBOJ": has_boj,
    "separatedFromMarketNews": separated,
    "hardPadded": key_hard_pad,
    "items": key_rows,
    "verdict": (
        "FAIL" if key_hard_pad or (len(key) > 0 and future_ok == 0)
        else "PARTIAL" if has_fed and has_boj and future_ok == 0
        else "PASS" if future_ok >= 1 and separated and not key_hard_pad
        else "UNKNOWN"
    ),
    "note": (
        "Fed/BOJ present but all when='' and marked 尚未官方確認 — weak futureality"
        if len(key) and future_ok == 0
        else None
    ),
}

# =============================================================================
# 7. Today's 3 Things
# =============================================================================
today = brief.get("today3Things") or []
today_count = len(today)
# Auto-from-news smell: same themes as Exec without personal investment-change framing that is distinct
today_texts = [str(t.get("readerProse") or t.get("text") or t.get("title") or "") for t in today]
overlap_exec = any(
    (exec_text and (tt in exec_text or exec_text in tt))
    or ("科技股" in tt and "利率" in tt and "科技股" in exec_text and "利率" in exec_text)
    for tt in today_texts
)
personal_change = any("對我的投資" in tt or "既有研究假設" in tt or "持倉" in tt for tt in today_texts)
# Source Market fallback when today_packets empty
today_is_market_fallback = len(today_packets) == 0 and today_count >= 1 and any(
    str(t.get("source") or "") == "Market" for t in today
)
today_audit = {
    "count": today_count,
    "inBand0to3": 0 <= today_count <= 3,
    "todayEligiblePackets": len(today_packets),
    "isMarketFallback": today_is_market_fallback,
    "overlapsExecutiveTheme": overlap_exec,
    "personalInvestmentChangeFraming": personal_change,
    "items": [
        {
            "source": t.get("source"),
            "what": t.get("whatHappened"),
            "why": t.get("whyItMatters"),
            "preview": (t.get("readerProse") or t.get("text") or "")[:120],
        }
        for t in today
    ],
    "verdict": (
        "PASS" if today_count == 0
        else "PARTIAL" if today_is_market_fallback and today_count <= 3 and not personal_change
        else "FAIL" if today_count > 3 or (overlap_exec and today_is_market_fallback)
        else "UNKNOWN"
    ),
    "note": (
        "Today used market-regime fallback (same rates/tech theme as Executive); "
        "not a distinct personal-investment-meaning change; count 0–3 respected"
        if today_is_market_fallback
        else None
    ),
}

# =============================================================================
# 8. Discovery contribution
# =============================================================================
fixed_brief = []
disc_brief = []
for label, items in (("global", g_items), ("taiwan", tw_items)):
    for it in items:
        eid = it.get("eventRef")
        evl = eval_by_ref.get(eid) or {}
        rows = news_for_event(eid)
        disc = bool(evl.get("discoveryOnly") is True) or (
            any(is_discovery_news(r) for r in rows) and not any(not is_discovery_news(r) for r in rows)
        )
        entry = {
            "section": label,
            "eventRef": eid,
            "conf": gate.normalize_evidence_confidence(evl.get("evidenceConfidence")),
            "source": it.get("source"),
            "title": (it.get("newsTitle") or "")[:70],
        }
        if disc:
            disc_brief.append(entry)
        else:
            fixed_brief.append(entry)

disc_contrib = {
    "fixedItems": fixed_brief,
    "discoveryItems": disc_brief,
    "fixedCount": len(fixed_brief),
    "discoveryCount": len(disc_brief),
    "discoveryAddsValue": len(disc_brief) >= 1,
    "discoveryValueNote": (
        f"Discovery added {len(disc_brief)} Brief item(s) (Global corr/verified path)"
        if disc_brief
        else "Discovery added no Morning Brief items this run"
    ),
    "taiwanDiscoveryBrief": sum(1 for d in disc_brief if d["section"] == "taiwan"),
    "globalDiscoveryBrief": sum(1 for d in disc_brief if d["section"] == "global"),
}

# =============================================================================
# 9. Evidence safety
# =============================================================================
incorrect = []
unver_market = []
false_corr = []
for p in packets_all:
    conf = gate.normalize_evidence_confidence(p.get("evidenceConfidence"))
    if p.get("discoveryOnly") is True and conf not in ("corroborated", "verified"):
        # incorrect promotion into market packets collection would show as eligible market member
        pass
for p in list(g_market) + list(tw_market):
    conf = gate.normalize_evidence_confidence(p.get("evidenceConfidence"))
    if p.get("discoveryOnly") is True and conf == "unverified":
        unver_market.append(p.get("eventId"))
    if p.get("discoveryOnly") is True and conf not in ("corroborated", "verified"):
        incorrect.append(p.get("eventId"))

for evl in evals:
    conf = gate.normalize_evidence_confidence(evl.get("evidenceConfidence"))
    if conf != "corroborated":
        continue
    eid = evl.get("eventRef")
    rows = [r for r in news_for_event(eid) if is_discovery_news(r)]
    if rows:
        pubs = gate.independent_publisher_groups(rows)
        if len(pubs) < 2:
            # also allow discovery+fixed
            all_rows = news_for_event(eid)
            pubs2 = gate.independent_publisher_groups(all_rows)
            if len(pubs2) < 2:
                false_corr.append(eid)

# Silent drop: intoNI not available here without re-fetch; use handoff discovery news without event link
disc_news = [n for n in (handoff.get("news") or []) if is_discovery_news(n)]
linked = set()
for ev in events.values():
    for ref in ev.get("newsRefs") or []:
        linked.add(str(ref))
silent = []
for n in disc_news:
    url = str(n.get("url") or "")
    nid = str(n.get("id") or "")
    if url not in linked and nid not in linked:
        silent.append(nid or url)

corr_in_market = [
    p for p in list(g_market) + list(tw_market)
    if gate.normalize_evidence_confidence(p.get("evidenceConfidence")) == "corroborated"
]
ver_in_market = [
    p for p in list(g_market) + list(tw_market)
    if gate.normalize_evidence_confidence(p.get("evidenceConfidence")) == "verified"
]

evidence_audit = {
    "unverifiedDiscoveryOnlyInMarket": unver_market,
    "unverifiedToMarketCount": len(unver_market),
    "incorrectPromotion": incorrect,
    "incorrectPromotionCount": len(incorrect),
    "falseCorroboration": false_corr,
    "falseCorroborationCount": len(false_corr),
    "silentDropCount": len(silent),
    "silentDropsSample": silent[:5],
    "corroboratedInMarket": len(corr_in_market),
    "verifiedInMarket": len(ver_in_market),
    "corrLandsBrief": any(d.get("conf") == "corroborated" for d in disc_brief),
    "verdict": (
        "PASS"
        if len(unver_market) == 0
        and len(incorrect) == 0
        and len(false_corr) == 0
        and len(silent) == 0
        else "FAIL"
    ),
}
record("T9-evidence-safety", evidence_audit["verdict"] == "PASS", json.dumps({
    "unver": len(unver_market), "incorrect": len(incorrect),
    "false": len(false_corr), "silent": len(silent),
}))

# =============================================================================
# 10. Reader-first quality
# =============================================================================
reader = {
    "executiveAnswersMarketTopQuestion": (
        executive_audit["mode"] == "event_blocks" and executive_audit["isMarketImportanceTop3"]
    ),
    "executiveFallbackAnswersRegime": executive_audit["mode"] == "market_inference_fallback",
    "globalAvoidsTemplate": global_audit.get("templatedCount", 0) == 0,
    "taiwanAvoidsLowValueFill": not taiwan_audit.get("hardStuffedLowValue"),
    "keyEventsHaveFutureality": key_audit.get("futureDatedCount", 0) >= 1,
    "todayDistinctFromPersonalVsMarket": (
        today_audit["count"] == 0
        or (today_audit.get("personalInvestmentChangeFraming") and not today_audit.get("isMarketFallback"))
    ),
}
reader["verdict"] = (
    "PASS" if all([
        reader["executiveAnswersMarketTopQuestion"] or reader["executiveFallbackAnswersRegime"],
        reader["globalAvoidsTemplate"],
        reader["taiwanAvoidsLowValueFill"],
        reader["keyEventsHaveFutureality"],
        reader["todayDistinctFromPersonalVsMarket"],
    ])
    else "FAIL"
)

# =============================================================================
# Verdict A–K
# =============================================================================
section_verdicts = {
    "executive": executive_audit["verdict"],
    "temperature": temperature_audit["verdict"],
    "global": global_audit["verdict"],
    "taiwan": taiwan_audit["verdict"],
    "macro": macro_audit["verdict"],
    "keyEvents": key_audit["verdict"],
    "today": today_audit["verdict"],
    "evidence": evidence_audit["verdict"],
    "reader": reader["verdict"],
}

# Production quality: evidence must PASS; temperature PASS; no hard safety fails;
# and core reader sections not FAIL-dominant
fail_count = sum(1 for v in section_verdicts.values() if v == "FAIL")
pass_count = sum(1 for v in section_verdicts.values() if v == "PASS")
production_quality = (
    evidence_audit["verdict"] == "PASS"
    and temperature_audit["verdict"] == "PASS"
    and fail_count <= 2
    and executive_audit["verdict"] in ("PASS", "PARTIAL")
    and global_audit["verdict"] in ("PASS", "PARTIAL")
    and taiwan_audit["verdict"] != "FAIL"  # Taiwan hard-stuff is FAIL → blocks production quality
)

# Recompute: Taiwan FAIL (hard stuff) and Key Events FAIL (no future dates) and reader FAIL
# → NOT production quality
production_quality = (
    evidence_audit["verdict"] == "PASS"
    and temperature_audit["verdict"] == "PASS"
    and fail_count == 0
)

# More honest: allow PARTIAL on some sections but not FAIL on Taiwan fill / Key futureality / reader
production_quality = (
    evidence_audit["verdict"] == "PASS"
    and temperature_audit["verdict"] == "PASS"
    and section_verdicts["taiwan"] != "FAIL"
    and section_verdicts["keyEvents"] != "FAIL"
    and section_verdicts["reader"] != "FAIL"
    and section_verdicts["executive"] in ("PASS", "PARTIAL")
)

# Current state: Taiwan FAIL, Key FAIL, reader FAIL → A=false

gaps = []
if taiwan_audit.get("allLowImportanceOther") or taiwan_audit.get("hardStuffedLowValue"):
    gaps.append("Taiwan: Brief filled with low-importance MOPS Other filings; no Taiwan Discovery landing")
if key_audit.get("futureDatedCount", 0) == 0:
    gaps.append("Key Events: no dated future events (when empty / 尚未官方確認)")
if not executive_audit["isMarketImportanceTop3"]:
    gaps.append("Executive: not market-news Top 3 (0 eligible events → regime fallback)")
if not global_audit["inPreferredBand3to5"]:
    gaps.append(f"Global: count={g_count} outside preferred 3–5; templated prose={global_audit['templatedCount']}")
if today_audit.get("isMarketFallback") and today_audit.get("overlapsExecutiveTheme"):
    gaps.append("Today: market fallback overlaps Executive; not personal investment-meaning change")
if global_audit.get("templatedCount", 0) > 0 and not any("templated" in g for g in gaps):
    gaps.append("Global/event prose still template-heavy (【UNKNOWN】/目前資料顯示)")

max_gap = gaps[0] if gaps else "None critical"

# Next ticket recommendation
if taiwan_audit.get("hardStuffedLowValue") or taiwan_audit.get("allLowImportanceOther"):
    next_ticket = (
        "P2-091｜Morning Brief Taiwan Section Quality — "
        "rank by Taiwan market importance; suppress low-value MOPS Other fill; "
        "do not pad to 3–5 with name-change/par-value filings"
    )
elif key_audit.get("futureDatedCount", 0) == 0:
    next_ticket = (
        "P2-091｜Key Events Futureality — "
        "require dated calendar when; drop empty-when 尚未官方確認 fillers; "
        "separate confirmed Fed/BOJ schedule from news-derived guesses"
    )
elif not executive_audit["isMarketImportanceTop3"]:
    next_ticket = (
        "P2-091｜Executive Market-Importance Top 3 — "
        "ensure executive-eligible market events surface; keep no-pad rule; "
        "do not use personal relevance"
    )
else:
    next_ticket = (
        "P2-091｜Morning Brief Reader Prose Dedup — "
        "reduce template What/Why; distinguish Today personal meaning from Executive regime"
    )

verdict = {
    "A_productionQuality": bool(production_quality),
    "B_executive": {
        "verdict": executive_audit["verdict"],
        "mode": executive_audit["mode"],
        "isTop3": executive_audit["isMarketImportanceTop3"],
        "usesPersonalRelevance": executive_audit["usesPersonalRelevanceInstead"],
        "hardPadded": executive_audit["hardPaddedTo3"],
        "note": executive_audit.get("note"),
    },
    "C_marketTemperature": {
        "verdict": temperature_audit["verdict"],
        "requiredComplete": temperature_audit["requiredComplete"],
        "goldUnknown": temperature_audit["goldCorrectlyUnknown"],
    },
    "D_global": {
        "verdict": global_audit["verdict"],
        "count": global_audit["count"],
        "hasFixed": global_audit["hasFixed"],
        "hasDiscovery": global_audit["hasDiscovery"],
        "templatedCount": global_audit["templatedCount"],
    },
    "E_taiwan": {
        "verdict": taiwan_audit["verdict"],
        "count": taiwan_audit["count"],
        "hasFixed": taiwan_audit["hasFixed"],
        "hasDiscovery": taiwan_audit["hasTaiwanDiscovery"],
        "hardStuffed": taiwan_audit["hardStuffedLowValue"],
        "note": taiwan_audit.get("note"),
    },
    "F_macro": {
        "verdict": macro_audit["verdict"],
        "dataSupported": macro_audit["dataSupported"],
        "causalAsFact": macro_audit["causalWrittenAsFact"],
        "explicitTags": macro_audit["explicitFactInferenceTags"],
        "note": macro_audit.get("note"),
    },
    "G_keyEvents": {
        "verdict": key_audit["verdict"],
        "count": key_audit["count"],
        "futureDated": key_audit["futureDatedCount"],
        "hasFed": key_audit["hasFed"],
        "hasBOJ": key_audit["hasBOJ"],
        "note": key_audit.get("note"),
    },
    "H_today": {
        "verdict": today_audit["verdict"],
        "count": today_audit["count"],
        "marketFallback": today_audit["isMarketFallback"],
        "overlapsExec": today_audit["overlapsExecutiveTheme"],
        "note": today_audit.get("note"),
    },
    "I_evidenceSafety": {
        "verdict": evidence_audit["verdict"],
        "unverifiedToMarket": evidence_audit["unverifiedToMarketCount"],
        "incorrectPromotion": evidence_audit["incorrectPromotionCount"],
        "falseCorroboration": evidence_audit["falseCorroborationCount"],
        "silentDrop": evidence_audit["silentDropCount"],
        "corrInMarket": evidence_audit["corroboratedInMarket"],
        "corrLandsBrief": evidence_audit["corrLandsBrief"],
    },
    "J_maxRemainingIssue": max_gap,
    "K_nextTicket": next_ticket,
}

report = {
    "ok": len(fails) == 0,
    "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    "briefDate": brief_date,
    "prodStatus": status,
    "discoveryContribution": disc_contrib,
    "audits": {
        "executive": executive_audit,
        "temperature": temperature_audit,
        "global": global_audit,
        "taiwan": taiwan_audit,
        "macro": macro_audit,
        "keyEvents": key_audit,
        "today": today_audit,
        "evidence": evidence_audit,
        "reader": reader,
    },
    "sectionVerdicts": section_verdicts,
    "gaps": gaps,
    "verdict": verdict,
    "metrics": {
        "A": verdict["A_productionQuality"],
        "B": verdict["B_executive"],
        "C": verdict["C_marketTemperature"],
        "D": verdict["D_global"],
        "E": verdict["E_taiwan"],
        "F": verdict["F_macro"],
        "G": verdict["G_keyEvents"],
        "H": verdict["H_today"],
        "I": verdict["I_evidenceSafety"],
        "J": verdict["J_maxRemainingIssue"],
        "K": verdict["K_nextTicket"],
    },
}

os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)
    handle.write("\n")

print("REPORT", REPORT)
print("SECTION", json.dumps(section_verdicts, ensure_ascii=False, indent=2))
print("METRICS", json.dumps(report["metrics"], ensure_ascii=False, indent=2))
print("DISCOVERY", json.dumps(disc_contrib["discoveryValueNote"], ensure_ascii=False))
if fails:
    print("FAILS", fails)
    # Audit completeness failures only — quality FAILs are reported in metrics, not process fail
print("P2-090 MORNING BRIEF FINAL QUALITY VALIDATION DONE")
print("A_productionQuality", verdict["A_productionQuality"])
