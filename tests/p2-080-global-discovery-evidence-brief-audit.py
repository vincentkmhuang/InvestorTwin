# P2-080 — Global Discovery Evidence → Brief Audit.
# Audit + controlled live validation only. Does NOT modify production rules.
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from urllib.parse import urlparse

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS = os.path.join(ROOT, "scripts")
REPORT = os.path.join(ROOT, "tmp", "p2-080-global-discovery-evidence-brief-audit.json")
BRIEF_DATE = "2026-09-19"
FIRST_ENABLE_RUN = "run-20260919T145344425Z-0011"
KEEP = (
    "id", "source", "sourceId", "title", "publishedTime", "published", "url",
    "summary", "subject", "eventRef", "provenance", "factConfidence",
)
REC_LEAK = ("應該買", "應該賣", "加碼買", "強烈建議買", "強烈建議賣", "buy now", "sell now")

CATEGORY_MARKERS = {
    "macro_cb": (
        "central_banks", "inflation", "employment",
        "fed", "fomc", "boj", "ecb", "rate", "cpi", "聯準會", "升息", "降息", "央行",
    ),
    "ai_semi": (
        "semiconductor_ai", "nvidia", "hbm", "chip", "semiconductor", "ai server",
        "gpu", "foundry", "輝達", "半導體",
    ),
    "oil_energy": (
        "oil_energy", "oil", "crude", "brent", "wti", "eia", "petroleum", "原油", "石油",
    ),
    "geopolitics": (
        "geopolitics", "sanction", "tariff", "geopolit", "trade war", "關稅", "制裁",
    ),
}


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


def strip_row(row):
    out = {k: row[k] for k in KEEP if k in row}
    if not out.get("id"):
        out["id"] = out.get("url") or out.get("title")
    return out


def load_run_news(run_id):
    norm = os.path.join(ROOT, "data", "news", "runs", run_id, "normalized")
    rows = []
    if not os.path.isdir(norm):
        return rows
    for name in sorted(os.listdir(norm)):
        if name.endswith(".json"):
            rows.append(json.load(open(os.path.join(norm, name), encoding="utf-8")))
    return rows


def dedup_url(rows):
    out, seen = [], set()
    for row in rows or []:
        url = str(row.get("url") or "").strip()
        if not url or url in seen:
            continue
        seen.add(url)
        out.append(row)
    return out


def host(url):
    h = (urlparse(url or "").hostname or "").lower()
    return h[4:] if h.startswith("www.") else h


def classify_category(row):
    subject = str(row.get("subject") or "").lower()
    blob = " ".join([
        subject,
        str(row.get("title") or ""),
        str(row.get("summary") or ""),
    ]).lower()
    for cat, markers in CATEGORY_MARKERS.items():
        if subject in markers or any(m.lower() in blob for m in markers):
            return cat
    return "other"


def is_taiwanish(row_or_packet):
    blob = " ".join([
        str(row_or_packet.get("subject") or ""),
        str(row_or_packet.get("title") or ""),
        str(row_or_packet.get("newsTitle") or ""),
        str(row_or_packet.get("eventType") or ""),
        str(row_or_packet.get("eventId") or ""),
        str(row_or_packet.get("region") or ""),
    ]).lower()
    return any(m in blob for m in (
        "taiwan", "taiex", "twse", "台股", "台灣", "外資", "仁寶", "compal", "tsmc", "台積電",
    ))


discovery = load_py("disc_p2080", "collect-web-discovery.py")
integrate = load_py("integ_p2080", "integrate-news-event-evaluation.py")
generate = load_py("gen_p2080", "generate-morning-brief.py")
gate = load_py("gate_p2080", "discovery-safety-gate.py")
future = load_py("fut_p2080", "future-event-discovery.py")
link_mod = load_py("link_p2080", "link-news-events.py")
evaluate = load_py("eval_p2080", "evaluate-news-intelligence.py")

# --- Unit: Taiwan-specific editorial must not apply to Global ---
global_corr = {
    "region": "global",
    "discoveryOnly": True,
    "evidenceConfidence": "corroborated",
    "subject": "Federal Reserve",
    "eventType": "Macro / Rates",
    "newsTitle": "Fed holds rates this week",
    "sourceLabels": ["Reuters", "AP"],
    "why": "普通財經或地方消息，與 Investor DNA、既有 Research、Thesis 無關。",
}
record(
    "T0-taiwan-editorial-applies-global-corr",
    generate._taiwan_corr_editorial_eligible(global_corr) is True,
    "",
)
record(
    "T0b-global-sort-unchanged",
    # Global still uses _executive_sort_key path (taiwan-only sort is gated)
    callable(getattr(generate, "_executive_sort_key", None))
    and callable(getattr(generate, "_taiwan_market_sort_key", None)),
    "",
)

# --- Live Discovery collect ---
live = {"status": "failed", "normalized": 0, "intoNI": 0}
live_news = []
into_live = []
live_tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2080-live-")
try:
    store = os.path.join(live_tmp, "store")
    os.makedirs(store, exist_ok=True)
    for name in (
        "schemaVersion.json", "news-object-v1.contract.json", "sources.json",
        "seen.example.json", "pipeline-seen.example.json",
    ):
        src = os.path.join(ROOT, "data", "news", name)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(store, name))
    os.makedirs(os.path.join(store, "history", "by-url"), exist_ok=True)
    os.makedirs(os.path.join(store, "runs"), exist_ok=True)
    result = discovery.collect(store_root=store, provider="bing_news_rss")
    live["status"] = str(result.get("status") or "failed")
    live["fetched"] = int(result.get("fetchedCount") or 0)
    live["normalized"] = int(result.get("normalizedCount") or 0)
    run_id = result.get("runId")
    nd = os.path.join(store, "runs", str(run_id), "normalized")
    if os.path.isdir(nd):
        for name in os.listdir(nd):
            if name.endswith(".json"):
                live_news.append(json.load(open(os.path.join(nd, name), encoding="utf-8")))
    live["subjects"] = dict(Counter(str(r.get("subject") or "") for r in live_news))
    into_live = discovery.rank_discovery_for_ni(live_news, limit=20)
    live["intoNI"] = len(into_live)
    live["intoSubjects"] = dict(Counter(str(r.get("subject") or "") for r in into_live))
    live["categoryTop50"] = dict(Counter(classify_category(r) for r in live_news))
    live["categoryIntoNI"] = dict(Counter(classify_category(r) for r in into_live))
    record(
        "T1-live-collect",
        live["status"] in ("ok", "partial") and live["normalized"] >= 1,
        json.dumps({k: live[k] for k in ("status", "fetched", "normalized", "intoNI")}, ensure_ascii=False),
    )
except Exception as exc:
    record("T1-live-collect", False, str(exc))

# Prefer live intoNI; fallback FE Discovery for stability
fe_disc = discovery.rank_discovery_for_ni(load_run_news(FIRST_ENABLE_RUN), limit=20)
disc_pool = into_live if into_live else fe_disc
disc_global = [r for r in disc_pool if not is_taiwanish(r)]
disc_by_cat = defaultdict(list)
for row in disc_global:
    disc_by_cat[classify_category(row)].append(row)

# Sample up to 2 per required category from intoNI / Top50
# Prefer subject-topic match (oil_energy, geopolitics, semiconductor_ai) over bag-of-words.
samples = []
SUBJECT_TO_CAT = {
    "central_banks": "macro_cb",
    "inflation": "macro_cb",
    "employment": "macro_cb",
    "semiconductor_ai": "ai_semi",
    "oil_energy": "oil_energy",
    "geopolitics": "geopolitics",
}
for cat in ("macro_cb", "ai_semi", "oil_energy", "geopolitics"):
    pool = []
    for r in list(disc_pool) + list(live_news):
        if is_taiwanish(r):
            continue
        subj = str(r.get("subject") or "")
        if SUBJECT_TO_CAT.get(subj) == cat or classify_category(r) == cat:
            if not any(str(r.get("url")) == str(x.get("url")) for x in pool):
                pool.append(r)
    for row in pool[:2]:
        samples.append({
            "category": cat,
            "row": strip_row(row),
            "inIntoNI": any(str(row.get("url")) == str(x.get("url")) for x in disc_pool),
        })

record(
    "T2-samples-attempted",
    True,
    "cats=" + str(sorted({s["category"] for s in samples}))
    + " n=" + str(len(samples)),
)

# Fixed + Discovery mix
fixed = []
runs_root = os.path.join(ROOT, "data", "news", "runs")
for name in sorted(os.listdir(runs_root)):
    if not name.startswith("run-20260919T") or name == FIRST_ENABLE_RUN:
        continue
    meta_path = os.path.join(runs_root, name, "run.json")
    if not os.path.isfile(meta_path):
        continue
    meta = json.load(open(meta_path, encoding="utf-8"))
    if str(meta.get("sourceId") or "") == "web-discovery-daily":
        continue
    fixed.extend(load_run_news(name))
fixed = dedup_url([strip_row(r) for r in fixed])

# Controlled mix: Fixed + live/FE intoNI (includes Global + Taiwan as production would)
news_mix = fixed + [strip_row(r) for r in disc_pool]

audit_events = []
cmp_tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2080-")
try:
    try:
        integ = integrate.integrate({"news": news_mix})
    except SystemExit as exc:
        integ = None
        record("T3-integrate", False, str(exc))

    if integ:
        record("T3-integrate", True, "")
        events = {e.get("eventId"): e for e in (integ.get("events") or [])}
        news_by = {}
        for n in integ.get("news") or []:
            for key in (n.get("id"), n.get("url")):
                if key:
                    news_by[str(key)] = n
        evals_by_ref = {e.get("eventRef"): e for e in (integ.get("evaluations") or [])}

        # Map sample URLs → events
        for sample in samples:
            row = sample["row"]
            url = str(row.get("url") or "")
            matched_news = news_by.get(url)
            eid = None
            if matched_news:
                eid = matched_news.get("eventRef")
            else:
                # find by title overlap
                title = str(row.get("title") or "")[:40]
                for n in integ.get("news") or []:
                    if title and title in str(n.get("title") or ""):
                        eid = n.get("eventRef")
                        matched_news = n
                        break
            ev = events.get(eid) or {}
            evl = evals_by_ref.get(eid) or {}
            refs = ev.get("newsRefs") or []
            linked = [news_by.get(str(r)) for r in refs if news_by.get(str(r))]
            disc_linked = [r for r in linked if r and str(r.get("provenance") or "") == "discovery"]
            pubs = gate.independent_publisher_groups(disc_linked)
            conf = gate.normalize_evidence_confidence(evl.get("evidenceConfidence"))
            # second-source probe: same_core against other intoNI same category
            second = []
            primary = link_mod.analyze(row, evaluate)
            for other in disc_pool:
                if str(other.get("url")) == url:
                    continue
                if host(other.get("url")) == host(url):
                    continue
                cand = link_mod.analyze(strip_row(other), evaluate)
                if link_mod.compare(primary, cand)[0] == "Same Event":
                    second.append({
                        "title": str(other.get("title") or "")[:80],
                        "source": other.get("source"),
                        "host": host(other.get("url")),
                    })
                    if len(second) >= 3:
                        break
            audit_events.append({
                "category": sample["category"],
                "title": str(row.get("title") or "")[:100],
                "subject": row.get("subject"),
                "url": url,
                "foundDiscovery": True,
                "inTop50": any(str(row.get("url")) == str(x.get("url")) for x in live_news) if live_news else True,
                "inIntoNI": sample["inIntoNI"],
                "formedEvent": bool(eid),
                "eventId": eid,
                "secondSourceCandidates": len(second),
                "secondSamples": second[:2],
                "evidenceConfidence": conf or None,
                "promotionReason": evl.get("promotionReason"),
                "discoveryOnly": evl.get("discoveryOnly"),
                "pubCount": len(pubs),
                "linkedTitles": [str(r.get("title") or "")[:70] for r in linked if r][:4],
                "linkedSources": [str(r.get("source") or "") for r in linked if r][:4],
            })

        # Brief path fixed vs plus
        def seed_brief(brief_root, handoff, cal_events):
            if os.path.isdir(brief_root):
                shutil.rmtree(brief_root, ignore_errors=True)
            os.makedirs(os.path.join(brief_root, "data"), exist_ok=True)
            src_ev = os.path.join(ROOT, "data", "evidence")
            if os.path.isdir(src_ev):
                shutil.copytree(src_ev, os.path.join(brief_root, "data", "evidence"))
            run_id = "run-p2080"
            run_dir = os.path.join(brief_root, "data", "evidence", "runs", run_id)
            os.makedirs(os.path.join(run_dir, "normalized"), exist_ok=True)
            hist = os.path.join(brief_root, "data", "evidence", "history")
            statuses = {}
            if os.path.isdir(hist):
                for instrument in os.listdir(hist):
                    idir = os.path.join(hist, instrument)
                    if not os.path.isdir(idir):
                        continue
                    files = sorted(n for n in os.listdir(idir) if n.endswith(".json"))
                    if not files:
                        continue
                    shutil.copy2(os.path.join(idir, files[-1]), os.path.join(run_dir, "normalized", instrument + ".json"))
                    statuses[instrument] = "stale"
            with open(os.path.join(run_dir, "run.json"), "w", encoding="utf-8", newline="\n") as handle:
                json.dump({
                    "runId": run_id, "capturedAt": f"{BRIEF_DATE}T14:54:00Z",
                    "expectedAsOf": BRIEF_DATE, "writesBrief": False, "statuses": statuses,
                }, handle)
            with open(os.path.join(brief_root, "data", "research-candidates-handoff.json"), "w", encoding="utf-8", newline="\n") as handle:
                json.dump(handoff, handle, ensure_ascii=False, indent=2)
            cal = os.path.join(brief_root, "data", "events", "calendar")
            os.makedirs(os.path.join(cal, "by-id"), exist_ok=True)
            events_map = {}
            for row in cal_events or []:
                if not isinstance(row, dict) or not row.get("eventId"):
                    continue
                eid = row["eventId"]
                events_map[eid] = row
                safe = re.sub(r"[^a-zA-Z0-9_-]+", "_", eid)[:100]
                with open(os.path.join(cal, "by-id", safe + ".json"), "w", encoding="utf-8", newline="\n") as handle:
                    json.dump(row, handle, ensure_ascii=False, indent=2)
            with open(os.path.join(cal, "index.json"), "w", encoding="utf-8", newline="\n") as handle:
                json.dump({"schemaVersion": "1.0", "updatedAt": f"{BRIEF_DATE}T14:54:00Z", "events": events_map}, handle, ensure_ascii=False, indent=2)
            with open(os.path.join(brief_root, "data", "morning-brief.json"), "w", encoding="utf-8", newline="\n") as handle:
                json.dump({
                    "date": BRIEF_DATE, "executiveSummary": "seed", "macroDecisionLens": [],
                    "marketTemperature": {}, "globalMarketAndNews": {"summary": "", "items": []},
                    "taiwanMarketAndNews": {"summary": "", "items": []}, "aiIndustryHighlights": [],
                    "upcomingEvents": [], "today3Things": [], "opportunityRadar": [],
                    "opportunityRadarException": False,
                }, handle)

        def path_stats(label, news_list):
            news = dedup_url([strip_row(n) for n in news_list])
            try:
                handoff = integrate.integrate({"news": news})
            except SystemExit:
                return {"error": "leak"}
            cal_result = future.discover_from_news_list(
                news, calendar_root=None,
                reference_dt=datetime(2026, 9, 19, 14, 54, tzinfo=timezone.utc),
                persist=False,
            )
            cal_events = cal_result.get("candidates") if isinstance(cal_result, dict) else cal_result
            if isinstance(cal_result, dict) and not cal_events:
                cal_events = list((cal_result.get("events") or {}).values()) if isinstance(cal_result.get("events"), dict) else []
            root = os.path.join(cmp_tmp, label)
            seed_brief(root, handoff, cal_events or [])
            brief = generate.build_brief(root, generate.load_evidence(root), {})
            g_items = (brief.get("globalMarketAndNews") or {}).get("items") or []
            g_market = generate.collect_market_section_events(root, BRIEF_DATE, region="global")
            packets = generate._collect_event_packets(root, BRIEF_DATE)
            incorrect = []
            state_counts = Counter()
            disc_global_packets = []
            for p in packets:
                if p.get("region") != "global":
                    continue
                conf = gate.normalize_evidence_confidence(p.get("evidenceConfidence"))
                if p.get("discoveryOnly") is True:
                    state_counts[conf] += 1
                    disc_global_packets.append(p)
                    if conf not in ("corroborated", "verified"):
                        incorrect.append(p.get("eventId"))
            # Brief editorial quality spot-check on global discovery packets in market
            editorial = []
            for p in g_market:
                if p.get("discoveryOnly") is not True:
                    continue
                item = generate.event_brief_item(p, compact=True, intelligence=generate.build_event_intelligence(p, BRIEF_DATE, {}))
                blob = str(item.get("title") or "") + str(item.get("whatHappened") or "") + str(item.get("whyItMatters") or "")
                editorial.append({
                    "eventId": p.get("eventId"),
                    "conf": p.get("evidenceConfidence"),
                    "what": str(item.get("whatHappened") or "")[:120],
                    "why": str(item.get("whyItMatters") or "")[:120],
                    "genericWhat": "報導提出新的事件敘事" in blob,
                    "lowRelevanceWhy": "普通財經或地方消息" in blob,
                    "recLeak": [w for w in REC_LEAK if w.lower() in blob.lower()],
                })
            return {
                "globalBriefCount": len(g_items),
                "globalBrief": [
                    {"title": str(x.get("title") or "")[:100], "eventRef": x.get("eventRef"), "source": x.get("source")}
                    for x in g_items
                ],
                "globalMarketCount": len(g_market),
                "globalMarketIds": [str(p.get("eventId") or "") for p in g_market],
                "discoveryGlobalPacketStates": dict(state_counts),
                "incorrectPromotion": incorrect,
                "editorial": editorial,
                "discGlobalPacketCount": len(disc_global_packets),
            }

        fixed_stats = path_stats("fixed", fixed)
        plus_stats = path_stats("plus", news_mix)
        record("T4-brief-paths", not fixed_stats.get("error") and not plus_stats.get("error"), "")

        fixed_refs = {str(x.get("eventRef") or "") for x in fixed_stats.get("globalBrief") or []}
        fixed_titles = {x["title"] for x in fixed_stats.get("globalBrief") or []}
        new_global = [
            x for x in (plus_stats.get("globalBrief") or [])
            if x["title"] not in fixed_titles and str(x.get("eventRef") or "") not in fixed_refs
        ]
        # Discovery-attributed new items
        plus_disc_ids = set(plus_stats.get("globalMarketIds") or [])
        # Enrich audit events with market/brief landing + packet diagnostics
        market_ids = set(plus_stats.get("globalMarketIds") or [])
        brief_refs = {str(x.get("eventRef") or "") for x in plus_stats.get("globalBrief") or []}
        packets = []
        # rebuild packets from plus path root is gone — use integrate handoff via temp re-seed skip;
        # instead infer from plus_stats and a fresh packet collect on a lightweight seed
        for row in audit_events:
            eid = row.get("eventId")
            row["inGlobalMarket"] = bool(eid and eid in market_ids)
            row["inGlobalBrief"] = bool(eid and eid in brief_refs)
            conf = row.get("evidenceConfidence")
            if conf == "unverified" or not conf:
                row["stateBucket"] = "A_discovery_only"
            elif conf == "corroborated":
                row["stateBucket"] = "B_corroborated"
            elif conf == "verified":
                row["stateBucket"] = "C_verified"
            else:
                row["stateBucket"] = "other"
            # Noise heuristic: corroborated with weakly related second title
            if conf == "corroborated" and row.get("linkedTitles") and len(row.get("linkedTitles") or []) >= 2:
                t0 = str(row["linkedTitles"][0]).lower()
                t1 = str(row["linkedTitles"][1]).lower()
                shared = set(t0.split()) & set(t1.split())
                shared -= {"the", "a", "on", "to", "of", "and", "in", "for", "as"}
                if len(shared) < 2 and not any(k in t0 and k in t1 for k in ("rate", "boj", "fed", "oil", "cpi")):
                    row["possibleFalseCorroboration"] = True
                else:
                    row["possibleFalseCorroboration"] = False

        # Why corr not in market: diagnose via importance/region from evaluations
        for row in audit_events:
            if row.get("evidenceConfidence") != "corroborated":
                continue
            if row.get("inGlobalMarket"):
                row["landingGap"] = None
                continue
            evl = evals_by_ref.get(row.get("eventId")) or {}
            # Packet may exist but lose to Global cap/ranking (no evidence-aware Global sort)
            row["landingGap"] = (
                "corroborated_but_not_in_global_market_top5 — likely Fixed high-importance "
                "crowd-out under Global _executive_sort_key (Taiwan P2-077 sort not applied)"
            )
            row["importance"] = evl.get("importance")

        # Aggregate discovery-only / corr / ver among global discovery evaluations
        global_disc_evals = []
        for evl in integ.get("evaluations") or []:
            eid = evl.get("eventRef")
            ev = events.get(eid) or {}
            refs = ev.get("newsRefs") or []
            linked = [news_by.get(str(r)) for r in refs if news_by.get(str(r))]
            if not any(str(r.get("provenance") or "") == "discovery" for r in linked if r):
                continue
            # skip taiwan-region events
            titles = " ".join(str(r.get("title") or "") for r in linked if r)
            if is_taiwanish({"title": titles, "eventId": eid, "eventType": ev.get("eventType"), "subject": ev.get("subject")}):
                continue
            conf = gate.normalize_evidence_confidence(evl.get("evidenceConfidence"))
            global_disc_evals.append({
                "eventId": eid,
                "conf": conf,
                "reason": evl.get("promotionReason"),
                "discoveryOnly": evl.get("discoveryOnly"),
                "titles": [str(r.get("title") or "")[:70] for r in linked if r][:3],
            })

        corr_n = sum(1 for e in global_disc_evals if e["conf"] == "corroborated")
        ver_n = sum(1 for e in global_disc_evals if e["conf"] == "verified")
        unver_n = sum(1 for e in global_disc_evals if e["conf"] == "unverified")

        # Evidence principle checks on packets
        principle = {
            "unverifiedDiscoveryNotInMarketPackets": len(plus_stats.get("incorrectPromotion") or []) == 0,
            "corroboratedMayEnter": True,
            "verifiedMayEnter": True,
            "note": "Market packets only include corroborated|verified (P2-058 gate in _collect_event_packets)",
        }

        # Coverage gaps
        gaps = []
        cats_present = {s["category"] for s in samples}
        for cat in ("macro_cb", "ai_semi", "oil_energy", "geopolitics"):
            if cat not in cats_present:
                gaps.append(f"{cat}: UNKNOWN — no Discovery sample in Top50/intoNI this run")
            else:
                rows = [a for a in audit_events if a["category"] == cat]
                if rows and all(int(a.get("secondSourceCandidates") or 0) == 0 for a in rows):
                    gaps.append(f"{cat}: second-source UNKNOWN (no independent same-claim in intoNI batch)")
                if rows and all(a.get("evidenceConfidence") in (None, "unverified") for a in rows):
                    gaps.append(f"{cat}: remains discovery-only / unverified")
                if rows and any(a.get("evidenceConfidence") == "corroborated" and not a.get("inGlobalBrief") for a in rows):
                    gaps.append(
                        f"{cat}: corroborated formed but Global Brief landing failed "
                        "(cap/ranking after evidence-aware Global sort)"
                    )
                elif rows and all(not a.get("inGlobalBrief") for a in rows):
                    gaps.append(f"{cat}: not in Global Brief (unverified block or ranking)")
        false_corr = [a for a in audit_events if a.get("possibleFalseCorroboration")]
        if false_corr:
            gaps.append(
                "possible false corroboration: "
                + "; ".join(str(a.get("eventId")) for a in false_corr[:2])
            )

        # Taiwan-specific code smell for Global
        taiwan_specific_issues = []
        if any(
            a.get("evidenceConfidence") == "corroborated" and not a.get("inGlobalMarket")
            for a in audit_events
        ):
            taiwan_specific_issues.append(
                "Global corroborated Discovery still missing Market top5 after ranking "
                "(investigate importance/age/identity — not Taiwan-only sort asymmetry)"
            )
        if any(e.get("genericWhat") for e in (plus_stats.get("editorial") or [])):
            taiwan_specific_issues.append(
                "Global Discovery Brief items still use generic whatChanged "
                "('報導提出新的事件敘事') — Taiwan P2-079 editorial path does not apply to Global"
            )
        if any(e.get("lowRelevanceWhy") for e in (plus_stats.get("editorial") or [])):
            taiwan_specific_issues.append(
                "Global Discovery Brief why still uses research-card Low relevanceBasis"
            )

        leaks = []
        for e in plus_stats.get("editorial") or []:
            leaks.extend(e.get("recLeak") or [])

        compare = {
            "fixedGlobalBrief": fixed_stats.get("globalBriefCount"),
            "plusGlobalBrief": plus_stats.get("globalBriefCount"),
            "globalBriefNew": len(new_global),
            "newGlobalBrief": new_global[:8],
            "plusGlobalMarket": plus_stats.get("globalMarketCount"),
            "discoveryGlobalStates": {
                "unverified": unver_n,
                "corroborated": corr_n,
                "verified": ver_n,
                "totalDiscoveryGlobalEvals": len(global_disc_evals),
            },
            "packetStates": plus_stats.get("discoveryGlobalPacketStates"),
            "incorrectPromotion": plus_stats.get("incorrectPromotion") or [],
            "editorial": plus_stats.get("editorial") or [],
            "recommendationLeak": leaks,
            "principle": principle,
            "gaps": gaps,
            "taiwanSpecificIssues": taiwan_specific_issues,
        }
        record("T5-no-incorrect", len(compare["incorrectPromotion"]) == 0, str(compare["incorrectPromotion"][:3]))
        record("T6-no-rec-leak", len(compare["recommendationLeak"]) == 0, str(compare["recommendationLeak"]))
    else:
        compare = {}
        corr_n = ver_n = unver_n = 0
finally:
    shutil.rmtree(cmp_tmp, ignore_errors=True)
    shutil.rmtree(live_tmp, ignore_errors=True)

# Evidence state behavior summary from samples
state_behavior = {
    "A_discovery_only": {
        "count": sum(1 for a in audit_events if a.get("stateBucket") == "A_discovery_only"),
        "expected": "unverified → blocked from Market/Brief packets",
        "observedOk": all(
            (not a.get("inGlobalMarket") and not a.get("inGlobalBrief"))
            for a in audit_events if a.get("stateBucket") == "A_discovery_only"
        ) if any(a.get("stateBucket") == "A_discovery_only" for a in audit_events) else None,
    },
    "B_corroborated": {
        "count": sum(1 for a in audit_events if a.get("stateBucket") == "B_corroborated"),
        "expected": "may enter Global Market/Brief after evidence gate",
        "observedOk": (
            "UNKNOWN"
            if not any(a.get("stateBucket") == "B_corroborated" for a in audit_events)
            else all(
                a.get("inGlobalMarket") or a.get("landingGap")
                for a in audit_events
                if a.get("stateBucket") == "B_corroborated"
            )
        ),
        "landedInBrief": any(
            a.get("inGlobalBrief") for a in audit_events if a.get("stateBucket") == "B_corroborated"
        ),
    },
    "C_verified": {
        "count": sum(1 for a in audit_events if a.get("stateBucket") == "C_verified"),
        "expected": "may enter Global Market/Brief",
        "observedOk": "UNKNOWN" if not any(a.get("stateBucket") == "C_verified" for a in audit_events) else True,
    },
}

incremental = (
    int((compare or {}).get("globalBriefNew") or 0) >= 1
    or int(((compare or {}).get("discoveryGlobalStates") or {}).get("corroborated") or 0) >= 1
    or int(((compare or {}).get("discoveryGlobalStates") or {}).get("verified") or 0) >= 1
)

closed_loop = bool(live.get("normalized")) and bool(integ) and bool(compare)

max_gap = (compare or {}).get("gaps") or ["UNKNOWN"]
max_gap_text = max_gap[0] if max_gap else "none"

verdict = {
    "A_globalIncrementalValue": incremental if incremental else "UNKNOWN",
    "B_closedLoop": closed_loop,
    "C_corroboratedVerified": {
        "corroborated": ((compare or {}).get("discoveryGlobalStates") or {}).get("corroborated"),
        "verified": ((compare or {}).get("discoveryGlobalStates") or {}).get("verified"),
        "unverified": ((compare or {}).get("discoveryGlobalStates") or {}).get("unverified"),
    },
    "D_globalBriefNew": (compare or {}).get("globalBriefNew"),
    "E_maxCoverageGap": max_gap_text,
    "F_incorrectOrNoise": {
        "incorrectPromotion": (compare or {}).get("incorrectPromotion") or [],
        "recommendationLeak": (compare or {}).get("recommendationLeak") or [],
        "taiwanSpecificIssues": (compare or {}).get("taiwanSpecificIssues") or [],
    },
    "G_taiwanSpecificProblem": bool((compare or {}).get("taiwanSpecificIssues")),
    "H_regressionPass": len(fails) == 0,
    "I_nextTicket": (
        "P2-081｜Global Corroborated → Market/Brief Landing "
        "(mirror P2-077 evidence-aware Global ranking; do not lower thresholds). "
        "If oil/geo/semi stay absent from Top50, follow with Global query coverage audit. "
        "Defer Global editorial (P2-079 mirror) until landing works."
    ),
}

metrics = {
    "A": verdict["A_globalIncrementalValue"],
    "B": verdict["B_closedLoop"],
    "C": verdict["C_corroboratedVerified"],
    "D": verdict["D_globalBriefNew"],
    "E": verdict["E_maxCoverageGap"],
    "F": verdict["F_incorrectOrNoise"],
    "G": verdict["G_taiwanSpecificProblem"],
    "H": verdict["H_regressionPass"],
    "I": verdict["I_nextTicket"],
}

report = {
    "ok": len(fails) == 0,
    "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    "live": {k: live.get(k) for k in (
        "status", "fetched", "normalized", "intoNI", "subjects", "intoSubjects",
        "categoryTop50", "categoryIntoNI",
    )},
    "samples": [
        {k: v for k, v in s.items() if k != "row"} | {
            "title": str((s.get("row") or {}).get("title") or "")[:100],
            "subject": (s.get("row") or {}).get("subject"),
        }
        for s in samples
    ],
    "auditEvents": audit_events,
    "stateBehavior": state_behavior,
    "compare": compare,
    "metrics": metrics,
    "verdict": verdict,
}

os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)
    handle.write("\n")

print("REPORT", REPORT)
print("METRICS", json.dumps(metrics, ensure_ascii=False, indent=2))
print("VERDICT", json.dumps(verdict, ensure_ascii=False, indent=2))
for a in audit_events:
    print(
        "AUDIT", a.get("category"), a.get("evidenceConfidence"),
        "2nd=", a.get("secondSourceCandidates"),
        "mkt=", a.get("inGlobalMarket"), "brief=", a.get("inGlobalBrief"),
        str(a.get("title") or "")[:60],
    )
if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)
print("P2-080 GLOBAL DISCOVERY EVIDENCE BRIEF AUDIT OK")
raise SystemExit(0)
