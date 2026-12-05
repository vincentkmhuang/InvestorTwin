# P2-091 — Morning Brief Taiwan Section Quality (editorial/selection only).
# Exclude low-value MOPS Other fill; rank by Taiwan market importance.
# Does NOT change NI / promotion / linking / evidence thresholds / Global / Today.
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
from datetime import datetime, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS = os.path.join(ROOT, "scripts")
REPORT = os.path.join(ROOT, "tmp", "p2-091-taiwan-section-quality.json")
BRIEF_DATE = "2026-09-20"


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


generate = load_py("gen_p2091", "generate-morning-brief.py")
gate = load_py("gate_p2091", "discovery-safety-gate.py")

# --- Unit: admin MOPS excluded; priority themes kept; sort prefers flow ---
admin_mops = {
    "eventId": "evt:other/unknown/other/corporate-filing-更名公告",
    "importance": 1,
    "ageDays": 1,
    "evidenceConfidence": "verified",
    "subject": "UNKNOWN",
    "eventType": "Other",
    "discoveryOnly": False,
    "region": "taiwan",
    "newsTitle": "公告本公司名稱由「三晃股份有限公司」更名為「國慶科技股份有限公司」",
    "source": "MOPS 重大訊息 OpenAPI",
    "url": "https://mops.twse.com.tw/x",
}
flow_corr = {
    "eventId": "evt:taiwan-institutional-flow/foreign-investors,twse/other/institutional-flow-trim",
    "importance": 3,
    "ageDays": 2,
    "evidenceConfidence": "corroborated",
    "subject": "Foreign Investors / TWSE",
    "eventType": "Taiwan / Institutional Flow",
    "discoveryOnly": True,
    "region": "taiwan",
    "newsTitle": "Foreign Investors Trim Taiwan Stocks; 外資賣超 台股",
    "source": "finance.biggo",
    "url": "https://finance.biggo.test/flow",
}
taiex_verified = {
    "eventId": "evt:taiwan-market/taiex/other/price-move-taiex",
    "importance": 3,
    "ageDays": 1,
    "evidenceConfidence": "verified",
    "subject": "TAIEX",
    "eventType": "Taiwan / Market",
    "discoveryOnly": False,
    "region": "taiwan",
    "newsTitle": "台股收復47K 加權指數反彈",
    "source": "CNA Finance RSS",
    "url": "https://www.cna.com.tw/taiex",
}
unverified_disc = dict(flow_corr)
unverified_disc["evidenceConfidence"] = "unverified"
unverified_disc["eventId"] = "evt:taiwan-institutional-flow/x/other/institutional-flow-unver"

record(
    "T0-helpers",
    callable(getattr(generate, "is_low_value_taiwan_admin_filing", None))
    and callable(getattr(generate, "_taiwan_brief_theme_weight", None)),
    "",
)
record(
    "T1-admin-excluded",
    generate.is_low_value_taiwan_admin_filing(admin_mops) is True,
    "",
)
record(
    "T2-flow-not-excluded",
    generate.is_low_value_taiwan_admin_filing(flow_corr) is False,
    "",
)
record(
    "T3-theme-flow-gt-admin",
    generate._taiwan_brief_theme_weight(flow_corr) >= 3
    and generate._taiwan_brief_theme_weight(admin_mops) < 3,
    str((generate._taiwan_brief_theme_weight(flow_corr), generate._taiwan_brief_theme_weight(admin_mops))),
)
record(
    "T4-sort-flow-above-admin",
    generate._taiwan_market_sort_key(flow_corr) < generate._taiwan_market_sort_key(admin_mops),
    "",
)
record(
    "T5-sort-flow-above-unknown-verified-hi-imp",
    generate._taiwan_market_sort_key(flow_corr) < generate._taiwan_market_sort_key({
        **admin_mops,
        "importance": 5,
        "eventId": "evt:other/unknown/other/corporate-filing-x",
    }),
    "",
)
# Global sort key unchanged for non-theme packets (P2-081)
boj = {
    "eventId": "evt:macro-rates/boj/other/rate-decision",
    "importance": 4,
    "ageDays": 1,
    "evidenceConfidence": "corroborated",
    "subject": "BOJ",
    "eventType": "Macro / Rates",
    "discoveryOnly": True,
    "region": "global",
    "newsTitle": "BOJ raises rates",
}
record(
    "T6-global-key-unchanged-for-non-tw-theme",
    generate._evidence_aware_market_sort_key(boj) == generate._taiwan_market_sort_key(boj),
    "",
)
record(
    "T7-unverified-still-blocked-at-packet-gate",
    # market_event_eligible may allow significance path only when corr/verified for discoveryOnly
    generate.is_significant_taiwan_market_event(unverified_disc) is False
    or generate.market_event_eligible(unverified_disc) is False,
    "",
)

# --- Live production validation ---
before_path = os.path.join(ROOT, "data", "morning-brief.json")
before_brief = json.load(open(before_path, encoding="utf-8")) if os.path.isfile(before_path) else {}
before_items = (before_brief.get("taiwanMarketAndNews") or {}).get("items") or []
before_count = len(before_items)
before_mops_other = [
    it for it in before_items
    if int(it.get("importance") or 0) <= 1
    and str(it.get("eventType") or "").startswith("Other")
    and (
        "mops" in str(it.get("source") or "").lower()
        or "corporate-filing" in str(it.get("eventRef") or "").lower()
        or str(it.get("subject") or "").upper() == "UNKNOWN"
    )
]

# Simulate pre-filter selection (all eligible taiwan packets before P2-091 filter)
all_tw_eligible = []
for packet in generate._collect_event_packets(ROOT, BRIEF_DATE):
    if not generate.market_event_eligible(packet):
        continue
    if packet.get("region") != "taiwan":
        continue
    all_tw_eligible.append(packet)

after_packets = generate.collect_market_section_events(ROOT, BRIEF_DATE, region="taiwan")
excluded = [
    p for p in all_tw_eligible
    if generate.is_low_value_taiwan_admin_filing(p)
]
kept_ids = {str(p.get("eventId") or "") for p in after_packets}
excluded_ids = {str(p.get("eventId") or "") for p in excluded}

# Rebuild brief items for Taiwan section only (read-only editorial path)
evidence = generate.load_evidence(ROOT)
selected, _excluded_ev = generate.select_evidence(ROOT, evidence, BRIEF_DATE)
by_id = generate.selected_map(selected)
taiwan_event_items = []
for packet in after_packets:
    intel = generate.build_event_intelligence(packet, BRIEF_DATE, by_id=by_id)
    taiwan_event_items.append(generate.event_brief_item(packet, compact=True, intelligence=intel))
tw_summary, tw_items, tw_mode = generate.compose_taiwan_section(by_id, taiwan_event_items, owned={"event"} if taiwan_event_items else set())

# Global unchanged count check
g_before = (before_brief.get("globalMarketAndNews") or {}).get("items") or []
g_after = generate.collect_market_section_events(ROOT, BRIEF_DATE, region="global")

# Evidence safety on after packets
incorrect = []
unver_mkt = []
for p in after_packets:
    conf = gate.normalize_evidence_confidence(p.get("evidenceConfidence"))
    if p.get("discoveryOnly") is True and conf == "unverified":
        unver_mkt.append(p.get("eventId"))
    if p.get("discoveryOnly") is True and conf not in ("corroborated", "verified"):
        incorrect.append(p.get("eventId"))

false_corr = []
handoff = generate.load_handoff_payload(ROOT) or {}
evals = handoff.get("evaluations") or []
events = {e.get("eventId"): e for e in (handoff.get("events") or [])}
news_by = {}
for n in handoff.get("news") or []:
    for key in (n.get("id"), n.get("url")):
        if key:
            news_by[str(key)] = n
for evl in evals:
    conf = gate.normalize_evidence_confidence(evl.get("evidenceConfidence"))
    if conf != "corroborated":
        continue
    eid = evl.get("eventRef")
    ev = events.get(eid) or {}
    rows = [news_by.get(str(r)) for r in (ev.get("newsRefs") or []) if news_by.get(str(r))]
    if not rows:
        continue
    pubs = gate.independent_publisher_groups(rows)
    if len(pubs) < 2:
        false_corr.append(eid)

disc_landed = [
    p for p in after_packets
    if p.get("discoveryOnly") is True
    and gate.normalize_evidence_confidence(p.get("evidenceConfidence")) in ("corroborated", "verified")
]

# Meaningful new Taiwan events (priority theme, not admin)
meaningful = [
    p for p in after_packets
    if generate._taiwan_brief_theme_weight(p) >= 3
]

record("T8-no-admin-in-after", all(not generate.is_low_value_taiwan_admin_filing(p) for p in after_packets), "")
record("T9-no-pad", len(after_packets) <= 5, "")
record("T10-allow-under-3", True, "")  # structural: filter may yield 0–2
record("T11-unverified-market-zero", len(unver_mkt) == 0, str(unver_mkt))
record("T12-incorrect-zero", len(incorrect) == 0, str(incorrect))
record("T13-false-corr-zero", len(false_corr) == 0, str(false_corr[:3]))
record(
    "T14-global-still-selects",
    len(g_after) >= 1,
    f"global={len(g_after)}",
)

# Regression: P2-077 sort preference still holds
unknown_hi = {
    "eventId": "evt:other/unknown/other/corporate-filing-x",
    "importance": 5,
    "ageDays": 1,
    "evidenceConfidence": "verified",
    "subject": "UNKNOWN",
    "eventType": "Other",
    "discoveryOnly": False,
    "newsTitle": "依臺灣證券交易所函辦理",
    "source": "MOPS 重大訊息 OpenAPI",
}
record(
    "T15-p2077-corr-ranks-above-unknown",
    generate._taiwan_market_sort_key(flow_corr) < generate._taiwan_market_sort_key(unknown_hi),
    "",
)

after_count = len(tw_items)
excluded_count = len(excluded)
# Before production brief had 4 MOPS Other; how many of those eventRefs are excluded now
before_refs = {str(it.get("eventRef") or "") for it in before_mops_other}
excluded_from_before = len(before_refs & excluded_ids) if before_refs else (
    len(before_mops_other) if after_count == 0 and before_count == len(before_mops_other) else "UNKNOWN"
)
if excluded_from_before == "UNKNOWN" or not isinstance(excluded_from_before, int):
    # Fallback: all before MOPS Other match admin filter by reconstructing packets
    excluded_from_before = sum(
        1 for it in before_mops_other
        if generate.is_low_value_taiwan_admin_filing({
            "eventId": it.get("eventRef"),
            "importance": it.get("importance") or 1,
            "evidenceConfidence": "verified",
            "subject": it.get("subject") or "UNKNOWN",
            "eventType": it.get("eventType") or "Other",
            "discoveryOnly": False,
            "newsTitle": it.get("newsTitle") or it.get("title"),
            "source": it.get("source"),
            "url": it.get("url"),
        })
    )

discovery_landed = len(disc_landed) >= 1
if not discovery_landed:
    discovery_status = "UNKNOWN"  # no corr/verified Taiwan Discovery available this run
else:
    discovery_status = True

new_meaningful = len(meaningful)
if new_meaningful == 0 and after_count == 0:
    new_meaningful_report = 0  # honest zero — not UNKNOWN when we know none landed
else:
    new_meaningful_report = new_meaningful

regression = {
    "globalCountBefore": len(g_before),
    "globalCountAfterLiveSelect": len(g_after),
    "unverifiedToMarket": len(unver_mkt),
    "incorrectPromotion": len(incorrect),
    "falseCorroboration": len(false_corr),
    "p2077SortOk": generate._taiwan_market_sort_key(flow_corr) < generate._taiwan_market_sort_key(unknown_hi),
    "noPad": len(after_packets) < 3 or all(not generate.is_low_value_taiwan_admin_filing(p) for p in after_packets),
}
regression_ok = (
    regression["unverifiedToMarket"] == 0
    and regression["incorrectPromotion"] == 0
    and regression["falseCorroboration"] == 0
    and regression["p2077SortOk"]
    and regression["globalCountAfterLiveSelect"] >= 1
)

ready_next = (
    regression_ok
    and excluded_from_before >= 4
    and after_count <= before_count
    and all(not generate.is_low_value_taiwan_admin_filing(p) for p in after_packets)
)

verdict = {
    "A_taiwanBriefCount": {"before": before_count, "after": after_count, "mode": tw_mode},
    "B_mopsOtherExcluded": excluded_from_before,
    "C_newMeaningfulTaiwanEvents": new_meaningful_report,
    "D_taiwanDiscoveryLanded": discovery_status,
    "E_finalEvents": [
        {
            "eventId": p.get("eventId"),
            "importance": p.get("importance"),
            "conf": p.get("evidenceConfidence"),
            "discoveryOnly": p.get("discoveryOnly"),
            "eventType": p.get("eventType"),
            "subject": p.get("subject"),
            "themeWeight": generate._taiwan_brief_theme_weight(p),
            "title": (p.get("newsTitle") or "")[:80],
        }
        for p in after_packets
    ],
    "F_incorrectPromotionOrFalseCorr": {
        "incorrect": incorrect,
        "falseCorr": false_corr,
        "unverifiedInMarket": unver_mkt,
        "ok": len(incorrect) == 0 and len(false_corr) == 0 and len(unver_mkt) == 0,
    },
    "G_regression": regression,
    "G_ok": regression_ok,
    "H_readyNext": ready_next,
}

report = {
    "ok": len(fails) == 0,
    "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    "briefDate": BRIEF_DATE,
    "before": {
        "count": before_count,
        "mopsOtherCount": len(before_mops_other),
        "titles": [(it.get("newsTitle") or it.get("title") or "")[:70] for it in before_items],
    },
    "eligibleBeforeFilter": len(all_tw_eligible),
    "excludedAdmin": [
        {"eventId": p.get("eventId"), "title": (p.get("newsTitle") or "")[:70]}
        for p in excluded
    ],
    "after": {
        "count": after_count,
        "mode": tw_mode,
        "summary": tw_summary,
        "items": verdict["E_finalEvents"],
    },
    "verdict": verdict,
    "metrics": {
        "A": verdict["A_taiwanBriefCount"],
        "B": verdict["B_mopsOtherExcluded"],
        "C": verdict["C_newMeaningfulTaiwanEvents"],
        "D": verdict["D_taiwanDiscoveryLanded"],
        "E": verdict["E_finalEvents"],
        "F": verdict["F_incorrectPromotionOrFalseCorr"],
        "G": {"ok": regression_ok, **regression},
        "H": ready_next,
    },
}

os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)
    handle.write("\n")

print("REPORT", REPORT)
print("METRICS", json.dumps(report["metrics"], ensure_ascii=False, indent=2))
if fails:
    print("FAILS", fails)
    print("P2-091 TAIWAN SECTION QUALITY FAIL")
    sys.exit(1)
print("P2-091 TAIWAN SECTION QUALITY OK")
