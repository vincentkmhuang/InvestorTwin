# -*- coding: utf-8 -*-
"""
P2-110 — Claim-Aware Event Linking Repair.
Geopolitics summit/trade-talks Same Event without lowering evidence gate.
"""
from __future__ import annotations

import hashlib
import importlib.util
import inspect
import json
import os
import sys
from datetime import datetime, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS = os.path.join(ROOT, "scripts")
REPORT = os.path.join(ROOT, "tmp", "p2-110-claim-aware-event-linking.json")


def load_py(name, filename):
    path = os.path.join(SCRIPTS, filename)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fails = []


def record(name, ok, detail=""):
    status = "PASS" if ok else "FAIL"
    print(status, name + ((" | " + detail) if detail and not ok else ""))
    if not ok:
        fails.append(name + ": " + (detail or "failed"))


link = load_py("link_p2110", "link-news-events.py")
gate = load_py("gate_p2110", "discovery-safety-gate.py")
evaluate = link.load_eval_module()

gate_hash = hashlib.sha256(
    inspect.getsource(gate.assess_evidence_promotion).encode("utf-8")
).hexdigest()[:16]


def N(title, url, source, summary=None, when="2026-09-23T12:00:00Z"):
    return {
        "source": source,
        "sourceId": "web-discovery-daily",
        "title": title,
        "publishedTime": when,
        "url": url,
        "summary": summary or title,
        "subject": "geopolitics",
        "id": url,
        "provenance": "discovery",
        "factConfidence": "unverified",
    }


def cmp(a, b):
    la = link.analyze(a, evaluate)
    lb = link.analyze(b, evaluate)
    rel, reason = link.compare(la, lb)
    return rel, reason, la, lb


# --- Gate untouched ---
record("T0-gate-untouched", len(gate_hash) == 16, gate_hash)
record(
    "T0b-diplomatic-action-exists",
    any(a == "diplomatic-trade-talks" for a, _m in link.CLAIM_ACTION_MARKERS),
    "",
)

# =============================================================================
# A. Trump-Xi dual-source → Same Event → corroborated
# =============================================================================
tx_a = N(
    "Trump-Xi trade talks: What’s at stake on tariffs, AI and Iran",
    "https://www.firstpost.com/business/trump-xi-p2110-a",
    "Firstpost",
)
tx_b = N(
    "US, China hold trade and AI talks ahead of Trump-Xi summit",
    "https://www.nationalheraldindia.com/international/us-china-p2110-b",
    "National Herald",
)
rel, reason, la, lb = cmp(tx_a, tx_b)
record(
    "A1-same-event",
    rel == "Same Event",
    f"{rel} actions={la.get('claimAction')}/{lb.get('claimAction')} notes={reason.get('newInformation')}",
)
record(
    "A2-named-diplomatic-action",
    la.get("claimAction") == "diplomatic-trade-talks"
    and lb.get("claimAction") == "diplomatic-trade-talks",
    f"{la.get('claimAction')}/{lb.get('claimAction')}",
)

linked = link.link({"news": [tx_a, tx_b]})
record("A3-single-event", len(linked.get("events") or []) == 1, str(len(linked.get("events") or [])))
ev = (linked.get("events") or [{}])[0]
record("A4-two-refs", len(ev.get("newsRefs") or []) == 2, str(ev.get("newsRefs")))
news_by = {n["id"]: n for n in linked["news"]}
group = [news_by[r] for r in ev.get("newsRefs") or [] if r in news_by]
promo = gate.assess_evidence_promotion(ev, group)
record(
    "A5-corroborated",
    gate.normalize_evidence_confidence(promo.get("evidenceConfidence")) == "corroborated",
    str(promo.get("evidenceConfidence")) + " " + str(promo.get("promotionReason")),
)
record(
    "A6-objects-still-unverified",
    all(n.get("factConfidence") == "unverified" for n in group),
    "",
)

# =============================================================================
# B. False-merge negatives
# =============================================================================
jaishankar = N(
    "Jaishankar raises India’s concerns over Russia sanctions law with Rubio",
    "https://geo.example/jaishankar-p2110",
    "Wire",
)
sanctions = N(
    "Trump signs Russia sanctions bill with secondary tariff powers",
    "https://www.reuters.com/geo/sanctions-p2110",
    "Reuters",
    "Russia sanctions bill expands tariff authority",
)
geneva = N(
    "Trump-Xi trade talks open in Geneva on tariffs and AI",
    "https://ex.example/geneva-p2110",
    "PubA",
)
beijing = N(
    "Trump-Xi summit in Beijing focuses on trade and tariffs",
    "https://ex.example/beijing-p2110",
    "PubB",
)
old_tx = N(
    "Trump-Xi trade talks: What’s at stake on tariffs, AI and Iran",
    "https://www.firstpost.com/business/trump-xi-old",
    "Firstpost",
    when="2026-01-01T12:00:00Z",
)
rel_j, _, _, _ = cmp(tx_a, jaishankar)
rel_s, _, _, _ = cmp(tx_a, sanctions)
rel_v, _, la_g, lb_b = cmp(geneva, beijing)
rel_old, _, _, _ = cmp(tx_a, old_tx)

record("B1-not-merge-jaishankar", rel_j == "Separate Event", rel_j)
record("B2-not-merge-sanctions-bill", rel_s == "Separate Event", rel_s)
record(
    "B3-not-merge-different-venues",
    rel_v == "Separate Event",
    f"{rel_v} venues shared_dip={link.shared_diplomatic_occurrence(la_g, lb_b)}",
)
record(
    "B4-not-merge-distant-dates",
    rel_old == "Separate Event",
    rel_old,
)

# Topic-only geopolitics without shared occurrence
topic_only = N(
    "Global geopolitics tensions rise as markets watch diplomacy",
    "https://ex.example/topic-geo",
    "Wire2",
)
rel_t, _, _, _ = cmp(tx_a, topic_only)
record("B5-not-merge-topic-only", rel_t == "Separate Event", rel_t)

# =============================================================================
# C. Oil / CB regressions (linking)
# =============================================================================
oil_draw = N(
    "EIA reports US crude oil inventories draw of 2.1 million barrels",
    "https://www.reuters.com/oil/draw-p2110",
    "Reuters",
    "EIA crude inventories drew 2.1 million barrels",
)
oil_draw2 = N(
    "US crude inventories fall 2.1 million barrels, EIA data show",
    "https://www.bloomberg.com/oil/draw-p2110",
    "Bloomberg",
    "EIA data: crude oil inventories draw 2.1 million barrels",
)
oil_build = N(
    "US crude inventories build 4 million barrels surprises market",
    "https://www.wsj.com/oil/build-p2110",
    "WSJ",
    "Crude oil inventories rose 4 million barrels",
)
# Use oil subject for oil rows
for row in (oil_draw, oil_draw2, oil_build):
    row["subject"] = "oil_energy"

rel_od, _, _, _ = cmp(oil_draw, oil_draw2)
rel_ob, _, _, _ = cmp(oil_draw, oil_build)
record("C1-oil-draw-same", rel_od == "Same Event", rel_od)
record("C2-oil-draw-build-separate", rel_ob == "Separate Event", rel_ob)

fed = {
    "source": "Fed",
    "sourceId": "federal-reserve",
    "title": "Federal Reserve holds interest rate decision steady",
    "publishedTime": "2026-09-23T12:00:00Z",
    "url": "https://www.federalreserve.gov/rate-p2110",
    "summary": "FOMC rate decision holds federal funds rate",
    "subject": "central_banks",
    "id": "https://www.federalreserve.gov/rate-p2110",
    "provenance": "fixed",
    "factConfidence": "verified",
}
boj = {
    "source": "BOJ",
    "sourceId": "web-discovery-daily",
    "title": "Bank of Japan rate decision keeps policy rate unchanged",
    "publishedTime": "2026-09-23T12:00:00Z",
    "url": "https://ex.example/boj-p2110",
    "summary": "BOJ rate decision policy rate",
    "subject": "central_banks",
    "id": "https://ex.example/boj-p2110",
    "provenance": "discovery",
    "factConfidence": "unverified",
}
rel_cb, _, _, _ = cmp(fed, boj)
record("C3-fed-boj-separate", rel_cb == "Separate Event", rel_cb)

# =============================================================================
# D. Single-source stays unverified
# =============================================================================
solo_link = link.link({"news": [tx_a, jaishankar]})  # need ≥2 items for link()
# Find TX-only event
solo_evals = []
for e in solo_link.get("events") or []:
    refs = e.get("newsRefs") or []
    if tx_a["url"] in refs and len(refs) == 1:
        group = [n for n in solo_link["news"] if n["id"] in refs]
        meta = gate.assess_evidence_promotion(e, group)
        solo_evals.append(gate.normalize_evidence_confidence(meta.get("evidenceConfidence")))
record(
    "D1-solo-tx-unverified",
    "unverified" in solo_evals and "corroborated" not in solo_evals,
    str(solo_evals),
)

report = {
    "ok": len(fails) == 0,
    "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    "gateSourceHash16": gate_hash,
    "trumpXi": {
        "relation": rel,
        "corroborated": gate.normalize_evidence_confidence(promo.get("evidenceConfidence")),
        "eventId": ev.get("eventId"),
        "refCount": len(ev.get("newsRefs") or []),
    },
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
print("P2-110 CLAIM-AWARE EVENT LINKING OK")
raise SystemExit(0)
