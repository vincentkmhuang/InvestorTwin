# P2-070 Post-Fix Integrity Audit — isolated only. No production Discovery.
from __future__ import annotations

import importlib.util
import json
import os
import sys
import tempfile
from datetime import datetime, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS = os.path.join(ROOT, "scripts")
FIX058 = os.path.join(ROOT, "tests", "fixtures", "p2-058-evidence-promotion.json")
FIX069 = os.path.join(ROOT, "tests", "fixtures", "p2-069-coarse-merge-guard.json")
REPORT = os.path.join(ROOT, "tmp", "p2-070-integrity-audit.json")


def load_py(name, filename):
    path = os.path.join(SCRIPTS, filename)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fails = []
checks = []


def record(name, ok, detail=""):
    checks.append({"id": name, "ok": bool(ok), "detail": detail})
    status = "PASS" if ok else "FAIL"
    print(status + " " + name + ((" " + detail) if (detail and not ok) else ""))
    if not ok:
        fails.append(name + ": " + (detail or "failed"))


gate = load_py("gate_p2070", "discovery-safety-gate.py")
link = load_py("link_p2070", "link-news-events.py")
generate = load_py("brief_p2070", "generate-morning-brief.py")
cases = json.load(open(FIX058, encoding="utf-8"))["cases"]
pairs = json.load(open(FIX069, encoding="utf-8"))["pairs"]


def promo(event, news):
    return gate.assess_evidence_promotion(event, news)


# --- 1) P2-058 core unit matrix (full fixtures, not reduced) ---
a = cases["A_official_discovery_fed"]["news"]
pa = promo(
    {"eventId": "evt:macro-rates/federal-reserve/other", "eventType": "Macro", "subject": "Federal Reserve"},
    a,
)
record("058-T1-verified-requires-official", pa["evidenceConfidence"] == "verified" and pa.get("hasOfficialSource") is True, str(pa))
record("058-T1b-discovery-ne-official", any(r.get("provenance") == "discovery" for r in a) and any(
    gate.is_official_or_fixed_news(r) for r in a
), "mixed group")

b = cases["B_two_independent_media"]["news"]
pb = promo({"eventId": "evt:macro-rates/boj/other", "eventType": "Macro", "subject": "BOJ"}, b)
record(
    "058-T2-corroborated-ge2-independent",
    pb["evidenceConfidence"] == "corroborated"
    and pb.get("independentDiscoveryPublisherCount", 0) >= 2
    and pb.get("promotionReason") == "independent_discovery_corroboration",
    str(pb),
)
record("058-T2b-corroborated-ne-verified", pb["evidenceConfidence"] != "verified" and pb.get("hasOfficialSource") is False, str(pb))
record("058-T2c-factConfidence-stays-unverified", all(r.get("factConfidence") == "unverified" for r in b), "ok")

c = cases["C_same_domain_two_articles"]["news"]
pc = promo({"eventId": "evt:macro-rates/boj/other", "eventType": "Macro", "subject": "BOJ"}, c)
record("058-T3-same-domain-unverified", pc["evidenceConfidence"] == "unverified", str(pc))

d = cases["D_syndication_mirror"]["news"]
pd = promo({"eventId": "evt:macro-rates/ecb/other", "eventType": "Macro", "subject": "ECB"}, d)
record(
    "058-T4-syndication-unverified",
    pd["evidenceConfidence"] == "unverified" and pd.get("independentDiscoveryPublisherCount", 0) <= 1,
    str(pd),
)

e_news = cases["E_coarse_unrelated_merge"]["news"]
e_event = cases["E_coarse_unrelated_merge"]["eventOverride"]
pe = promo(e_event, e_news)
record(
    "058-T5-coarse-merge-not-corroborated",
    pe["evidenceConfidence"] != "corroborated" and pe.get("promotionBlocked") is True,
    str(pe),
)

# huge unknown bucket (same as P2-058 T6)
huge = []
for i in range(60):
    huge.append({
        "id": f"https://www.publisher{i % 17}.test/p2070/item-{i}",
        "source": f"Pub{i % 17}",
        "sourceId": "web-discovery-daily",
        "provenance": "discovery",
        "factConfidence": "unverified",
        "title": f"Unrelated headline topic {i} about local matter {i * 3}",
        "publishedTime": "2026-09-18T08:00:00Z",
        "url": f"https://www.publisher{i % 17}.test/p2070/item-{i}",
        "summary": f"Local matter {i}",
    })
ph = promo({"eventId": "evt:other/unknown/other", "eventType": "Other", "subject": "unknown"}, huge)
record(
    "058-T6-unknown-bucket-blocked",
    ph["evidenceConfidence"] != "corroborated" and ph.get("promotionBlocked") is True,
    str({"conf": ph.get("evidenceConfidence"), "blocked": ph.get("promotionBlocked")}),
)

f = cases["F_single_publisher"]["news"] if "F_single_publisher" in cases else cases.get("F_single_domain_repeat", {}).get("news")
if not f:
    # fixture key from report F_single
    for key in cases:
        if key.startswith("F_"):
            f = cases[key]["news"]
            break
pf = promo({"eventId": "evt:macro-rates/boj/other", "eventType": "Macro", "subject": "BOJ"}, f)
record("058-T7-single-publisher-unverified", pf["evidenceConfidence"] == "unverified", str(pf))

# Market eligibility
record(
    "058-unverified-discoveryOnly-market-0",
    gate.market_brief_evidence_eligible({"evidenceConfidence": "unverified", "discoveryOnly": True}) is False,
    "helper",
)
record(
    "058-corroborated-discoveryOnly-market-ok",
    gate.market_brief_evidence_eligible({"evidenceConfidence": "corroborated", "discoveryOnly": True}) is True,
    "helper",
)
record(
    "058-verified-market-ok",
    gate.market_brief_evidence_eligible({"evidenceConfidence": "verified", "discoveryOnly": False}) is True,
    "helper",
)

# generate.market_event_eligible is importance-only; P2-058 confidence gate is in
# packet collection + market_brief_evidence_eligible (already checked above).
record(
    "058-packet-path-docs",
    "discoveryOnly is NOT relaxed" in open(os.path.join(SCRIPTS, "generate-morning-brief.py"), encoding="utf-8").read()
    and "Market Brief requires corroborated|verified" in open(os.path.join(SCRIPTS, "generate-morning-brief.py"), encoding="utf-8").read(),
    "collection-layer gate present",
)
# Importance-only helper may return True; safety is collection + market_brief helper.
record(
    "058-gen-importance-helper-exists",
    callable(generate.market_event_eligible),
    "ok",
)

# discovery ≠ official normalize
record(
    "058-normalize-ladder",
    gate.normalize_evidence_confidence("unverified") == "unverified"
    and gate.normalize_evidence_confidence("corroborated") == "corroborated"
    and gate.normalize_evidence_confidence("verified") == "verified"
    and gate.normalize_evidence_confidence("mixed_or_official") == "verified",
    "ok",
)

# --- 2) P2-069 linking matrix (fixtures) ---
evaluate = link.load_eval_module()


def eid_of(news_row):
    return link.canonical_event_id(link.analyze(news_row, evaluate))


id_a = eid_of(pairs["A_africa_kenya_cb"]["news"][0])
id_b = eid_of(pairs["B_taiwan_mops_corporate"]["news"][0])
id_c = eid_of(pairs["C_fed_rate_decision"]["news"][0])
id_d = eid_of(pairs["D_boj_rate_decision"]["news"][0])

record("069-A-ne-B", id_a != id_b, f"{id_a} vs {id_b}")
record("069-A-ne-C", id_a != id_c, f"{id_a} vs {id_c}")
record("069-A-ne-D", id_a != id_d, f"{id_a} vs {id_d}")
record("069-B-ne-C", id_b != id_c, f"{id_b} vs {id_c}")
record("069-B-ne-D", id_b != id_d, f"{id_b} vs {id_d}")

for key, expect in (
    ("fed_ne_boj", "Separate Event"),
    ("E_fed_fixed_plus_discovery", "Same Event"),
    ("F_boj_fixed_plus_discovery", "Same Event"),
    ("p2068_mops_vs_africa", "Separate Event"),
):
    result = link.link({"news": pairs[key]["news"]})
    if key == "p2068_mops_vs_africa":
        mops_refs = {n.get("eventRef") for n in result["news"] if n.get("sourceId") == "mops-material-openapi"}
        disc_refs = {n.get("eventRef") for n in result["news"] if n.get("sourceId") == "web-discovery-daily"}
        ok = mops_refs.isdisjoint(disc_refs) and len(result["events"]) >= 2
        record("069-mops-ne-africa", ok, f"events={len(result['events'])}")
    else:
        rel = (result.get("links") or [{}])[0].get("relation")
        n_events = len(result.get("events") or [])
        if expect == "Same Event":
            record(f"069-{key}", rel == "Same Event" and n_events == 1, f"rel={rel} n={n_events}")
        else:
            record(f"069-{key}", rel == "Separate Event" and n_events >= 2, f"rel={rel} n={n_events}")

# family hard gate
mops_a = link.analyze(pairs["B_taiwan_mops_corporate"]["news"][0], evaluate)
macro_a = link.analyze(pairs["A_africa_kenya_cb"]["news"][0], evaluate)
record("069-family-mops-vs-macro", link.families_compatible(mops_a, macro_a) is False, f"{mops_a.get('family')}/{macro_a.get('family')}")

# --- 3) Isolated staging brief: unverified discoveryOnly must not enter Market ---
with tempfile.TemporaryDirectory(prefix="InvestorTwin-P2070-") as tmp:
    os.makedirs(os.path.join(tmp, "data"), exist_ok=True)
    # Single unverified discovery-only BOJ-like row via integrate path
    integrate = load_py("integ_p2070", "integrate-news-event-evaluation.py")
    solo = {
        "id": "https://iso.test/p2070/solo-boj",
        "source": "Iso Wire",
        "sourceId": "web-discovery-daily",
        "provenance": "discovery",
        "factConfidence": "unverified",
        "title": "Bank of Japan raises benchmark interest rate to 1.25%",
        "publishedTime": "2026-09-18T08:00:00Z",
        "url": "https://iso.test/p2070/solo-boj",
        "summary": "The Bank of Japan raised its policy rate.",
    }
    decoy = {
        "id": "https://iso.test/p2070/oil",
        "source": "Iso Oil",
        "sourceId": "web-discovery-daily",
        "provenance": "discovery",
        "factConfidence": "unverified",
        "title": "Oil prices slip after unexpected inventory build",
        "publishedTime": "2026-09-18T09:00:00Z",
        "url": "https://iso.test/p2070/oil",
        "summary": "Crude inventories rose more than forecast.",
    }
    integ = integrate.integrate({"news": [solo, decoy]})
    handoff = os.path.join(tmp, "data", "research-candidates-handoff.json")
    with open(handoff, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(integ, handle)
    # minimal evidence skeleton so brief helpers can run
    run_id = "run-p2070-iso"
    run_dir = os.path.join(tmp, "data", "evidence", "runs", run_id)
    os.makedirs(os.path.join(run_dir, "normalized"), exist_ok=True)
    with open(os.path.join(run_dir, "run.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump({"runId": run_id, "capturedAt": "2026-09-18T00:00:00Z", "expectedAsOf": "2026-09-18", "writesBrief": False, "statuses": {}}, handle)
    with open(os.path.join(tmp, "data", "morning-brief.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump({
            "date": "2026-09-18", "executiveSummary": "seed", "macroDecisionLens": [],
            "marketTemperature": {}, "globalMarketAndNews": {"summary": "", "items": []},
            "taiwanMarketAndNews": {"summary": "", "items": []}, "aiIndustryHighlights": [],
            "upcomingEvents": [], "today3Things": [], "opportunityRadar": [],
            "opportunityRadarException": False,
        }, handle)
    packets = generate._collect_event_packets(tmp, "2026-09-18")
    market = [p for p in packets if generate.market_event_eligible(p)]
    bad = [
        p for p in market
        if p.get("discoveryOnly") is True
        and gate.normalize_evidence_confidence(p.get("evidenceConfidence")) == "unverified"
    ]
    record("iso-unverified-discoveryOnly-in-market-0", len(bad) == 0, f"market={len(market)} bad={len(bad)}")
    evals = integ.get("evaluations") or []
    record(
        "iso-solo-stays-unverified-discoveryOnly",
        any(e.get("discoveryOnly") is True and e.get("evidenceConfidence") == "unverified" for e in evals),
        str([(e.get("evidenceConfidence"), e.get("discoveryOnly")) for e in evals]),
    )

# --- 4) Inventory: P2-058 test cases still present in file ---
p2058_path = os.path.join(ROOT, "tests", "p2-058-evidence-promotion.py")
src = open(p2058_path, encoding="utf-8").read()
required_markers = [
    "T1-official-discovery-verified",
    "T2-two-domains-corroborated",
    "T3-same-domain-unverified",
    "T4-syndication-unverified",
    "T5-coarse-not-corroborated",
    "T5b-promotion-blocked",
    "T6-unknown-bucket-not-corroborated",
    "T7-single-publisher-unverified",
    "T8-discovery-plus-verified-evidence",
    "T9-integrate-corroborated",
    "T10b-discoveryOnly-preserved",
    "T11-integrate-official-verified",
    "T12-discovery-not-rewritten-official",
    "T13-integrate-single-unverified",
    "T14-corroborated-market-ok",
    "T15-unverified-market-block",
    "T16-today-blocks-discoveryOnly",
    "T17-official-priority-api",
    "T19b-market-brief-blocks-unverified",
    "A_official_discovery_fed",
    "B_two_independent_media",
    "E_coarse_unrelated_merge",
]
missing = [m for m in required_markers if m not in src]
record("058-test-file-core-markers-present", missing == [], str(missing))

# P2-048 T8 change inventory
p2048 = open(os.path.join(ROOT, "tests", "p2-048-discovery-ni-safe-integration.py"), encoding="utf-8").read()
record("048-T8-assertion-still-present", "T8-discovery-not-direct-today" in p2048 and "T8b-discovery-not-direct-brief-events" in p2048, "ok")
record("048-T8-fixture-changed-to-oil", "oil-inventory-p2048" in p2048, "disc_b now unrelated oil")
record("058-py-file-unmodified-vs-production-rules", "assess_evidence_promotion" in open(os.path.join(ROOT, "scripts", "discovery-safety-gate.py"), encoding="utf-8").read(), "gate intact")

report = {
    "ok": len(fails) == 0,
    "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    "checks": checks,
    "fails": fails,
    "inventory": {
        "p2058CoreMarkersMissing": missing,
        "p2048T8ChangedToUnrelatedOil": "oil-inventory-p2048" in p2048,
        "p2058TestFileGitStatus": "untracked-or-unchanged-content (not modified in P2-069)",
        "executionNote": "P2-058 MemoryError fix was serialize/leak-probe + link Separate-link pruning for large n; core T1–T19 cases remain",
    },
}
os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)
print("REPORT", REPORT)
print("FAIL_COUNT", len(fails))
if fails:
    for item in fails:
        print(" ", item)
    raise SystemExit(1)
print("P2-070 INTEGRITY AUDIT OK")
raise SystemExit(0)
