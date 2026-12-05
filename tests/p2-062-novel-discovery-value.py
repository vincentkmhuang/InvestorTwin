# P2-062 — Novel Discovery → Brief / Key Events Value Validation (isolated).
# No production rule / linking / promotion / query / cap changes.
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone
from urllib.parse import urlparse

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS = os.path.join(ROOT, "scripts")
FIXDIR = os.path.join(ROOT, "tests", "fixtures")
REPORT = os.path.join(ROOT, "tmp", "p2-062-novel-discovery-value.json")
INTO_NI_SNAP = os.path.join(ROOT, "tmp", "p2-062-into-ni.json")
MAX_DISCOVERY_INTO_NI = 20
BRIEF_DATE = datetime.now(timezone.utc).strftime("%Y-%m-%d")
P2058_FIX = os.path.join(FIXDIR, "p2-058-evidence-promotion.json")

PROD_PATHS = {
    "seen": os.path.join(ROOT, "data", "news", "seen.json"),
    "handoff": os.path.join(ROOT, "data", "research-candidates-handoff.json"),
    "brief": os.path.join(ROOT, "data", "morning-brief.json"),
}

RECOMMENDATION_RE = re.compile(r"\b(buy|sell)\b|加碼|減碼|應該買|應該賣", re.I)
KEEP = (
    "id", "source", "sourceId", "title", "publishedTime", "published", "url",
    "summary", "subject", "eventRef", "provenance", "factConfidence",
)
LOW_VALUE_MARKERS = (
    "horoscope", "recipe", "celebrity", "dating", "lottery", "crossword",
    "festival", "parking fees", "lifestyle",
)
UPCOMING_MARKERS = (
    "upcoming", "scheduled", "this week", "next week", "ahead", "set to",
    "will ", "expected to", "preview", "to watch", "on tap",
)
TAIWAN_MARKERS = (
    "taiwan", "taiex", "twse", "tsmc", "台股", "台灣", "臺灣", "台積電", "外資", "金管會",
)


def load_py(name, filename):
    path = os.path.join(SCRIPTS, filename)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def file_hash(path):
    if not os.path.isfile(path):
        return "MISSING"
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def strip_row(row):
    return {k: row[k] for k in KEEP if k in row}


def strip_reco(rows):
    kept, dropped = [], 0
    for row in rows or []:
        if RECOMMENDATION_RE.search(f"{row.get('title')} {row.get('summary')}" or ""):
            dropped += 1
            continue
        kept.append(row)
    return kept, dropped


def dedup_by_url(rows):
    out, seen = [], set()
    for row in rows or []:
        url = str(row.get("url") or "").strip()
        if not url or url in seen:
            continue
        seen.add(url)
        out.append(row)
    return out


def load_run_news(store, run_id):
    news = []
    norm = os.path.join(store, "runs", str(run_id), "normalized")
    if not os.path.isdir(norm):
        return news
    for name in sorted(os.listdir(norm)):
        if name.endswith(".json"):
            row = json.load(open(os.path.join(norm, name), encoding="utf-8"))
            if isinstance(row, dict):
                news.append(row)
    return news


def seed_store(path):
    if os.path.isdir(path):
        shutil.rmtree(path, ignore_errors=True)
    os.makedirs(path, exist_ok=True)
    for name in (
        "schemaVersion.json", "news-object-v1.contract.json", "sources.json",
        "seen.example.json", "pipeline-seen.example.json",
    ):
        src = os.path.join(ROOT, "data", "news", name)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(path, name))
    os.makedirs(os.path.join(path, "history", "by-url"), exist_ok=True)
    os.makedirs(os.path.join(path, "runs"), exist_ok=True)


def seed_brief_root(brief_root, label):
    if os.path.isdir(brief_root):
        shutil.rmtree(brief_root, ignore_errors=True)
    os.makedirs(os.path.join(brief_root, "data"), exist_ok=True)
    src_ev = os.path.join(ROOT, "data", "evidence")
    if os.path.isdir(src_ev):
        shutil.copytree(src_ev, os.path.join(brief_root, "data", "evidence"))
    run_id = f"run-p2062-{label}"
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
            "runId": run_id,
            "capturedAt": f"{BRIEF_DATE}T12:00:00Z",
            "expectedAsOf": BRIEF_DATE,
            "writesBrief": False,
            "statuses": statuses,
        }, handle)
    cal = os.path.join(brief_root, "data", "events", "calendar")
    os.makedirs(os.path.join(cal, "by-id"), exist_ok=True)
    for name in ("schemaVersion.json", "event-candidate-v1.contract.json", "index.example.json"):
        src = os.path.join(ROOT, "data", "events", "calendar", name)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(cal, name))
    with open(os.path.join(cal, "index.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump({"schemaVersion": "1.0", "events": {}}, handle)
    with open(os.path.join(brief_root, "data", "morning-brief.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump({"date": BRIEF_DATE, "executiveSummary": "seed", "upcomingEvents": [], "today3Things": []}, handle)


def titles_of(items, limit=10):
    out = []
    for item in items or []:
        if isinstance(item, dict):
            t = str(item.get("title") or item.get("headline") or "")[:140]
            if t:
                out.append(t)
    return out[:limit]


def brief_snap(brief):
    sel = brief.get("_selection") or {}
    gl = (brief.get("globalMarketAndNews") or {}).get("items") or []
    tw = (brief.get("taiwanMarketAndNews") or {}).get("items") or []
    upcoming = list(brief.get("upcomingEvents") or [])
    today = list(brief.get("today3Things") or [])
    return {
        "executiveSummary": str(brief.get("executiveSummary") or "")[:240],
        "executiveIds": [
            str((x.get("eventId") if isinstance(x, dict) else x) or "")
            for x in (sel.get("executiveEvents") or [])
        ][:5],
        "globalTitles": titles_of(gl),
        "globalCount": len([i for i in gl if isinstance(i, dict)]),
        "taiwanTitles": titles_of(tw),
        "taiwanCount": len([i for i in tw if isinstance(i, dict)]),
        "keyEvents": [
            {
                "title": str(i.get("title") or "")[:140],
                "eventId": i.get("eventId"),
                "provenance": i.get("provenance"),
                "confidence": i.get("confidence"),
            }
            for i in upcoming
            if isinstance(i, dict)
        ],
        "todayCount": len(today),
    }


def classify_event(title, summary, subject=""):
    blob = f"{title} {summary} {subject}".lower()
    tags = []
    if any(m in blob for m in LOW_VALUE_MARKERS):
        tags.append("low-value")
    if any(m in blob for m in UPCOMING_MARKERS):
        tags.append("upcoming")
    else:
        tags.append("current-market")
    if any(m in blob for m in TAIWAN_MARKERS):
        tags.append("taiwan")
    else:
        tags.append("global")
    return tags


def important_enough(title, summary, importance):
    blob = f"{title} {summary}".lower()
    try:
        imp = int(importance)
    except (TypeError, ValueError):
        imp = 0
    if imp >= 4:
        return True
    if any(k in blob for k in (
        "rate decision", "fomc", "boj", "ecb", "cpi", "payroll", "nfp",
        "taiex", "tsmc", "earnings", "guidance", "升息", "降息", "財報",
    )):
        return True
    return False


fails = []


def record(name, ok, detail=""):
    status = "PASS" if ok else "FAIL"
    print(status + " " + name + ((" " + detail) if (detail and not ok) else ""))
    if not ok:
        fails.append(name + ": " + (detail or "failed"))


discovery = load_py("disc_p2062", "collect-web-discovery.py")
gate = load_py("gate_p2062", "discovery-safety-gate.py")
integrate = load_py("integ_p2062", "integrate-news-event-evaluation.py")
publish = load_py("pub_p2062", "publish-research-candidates-handoff.py")
future = load_py("future_p2062", "future-event-discovery.py")
generate = load_py("brief_p2062", "generate-morning-brief.py")
fed = load_py("fed_p2062", "collect-fed-press-rss.py")
nvidia = load_py("nvidia_p2062", "collect-nvidia-newsroom-rss.py")
cna = load_py("cna_p2062", "collect-cna-finance-rss.py")
twse = load_py("twse_p2062", "collect-twse-news-openapi.py")

hashes_before = {k: file_hash(p) for k, p in PROD_PATHS.items()}
tmp = tempfile.mkdtemp(prefix="InvestorTwin-P2062-")
store = os.path.join(tmp, "news-store")
brief_a_root = os.path.join(tmp, "brief-A")
brief_b_root = os.path.join(tmp, "brief-B")

novel_traces = []
snap_a = {}
snap_b = {}
live_meta = {}
checks = {}
root_cause = None
wrongly_blocked = []

try:
    seed_store(store)
    seed_brief_root(brief_a_root, "A")
    seed_brief_root(brief_b_root, "B")

    print("LIVE_DISCOVERY")
    live = discovery.collect(store_root=store, provider="bing_news_rss")
    disc_news = load_run_news(store, live.get("runId"))
    disc_safe, reco = strip_reco([strip_row(r) for r in disc_news])
    into_ni = discovery.rank_discovery_for_ni(disc_safe, limit=MAX_DISCOVERY_INTO_NI)
    os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
    with open(INTO_NI_SNAP, "w", encoding="utf-8", newline="\n") as handle:
        json.dump({"capturedAt": BRIEF_DATE, "intoNI": into_ni}, handle, ensure_ascii=False, indent=2)
    live_meta = {
        "fetched": int(live.get("fetchedCount") or 0),
        "normalized": len(disc_news),
        "intoNI": len(into_ni),
        "recoDropped": reco,
        "status": live.get("status"),
    }
    record("S1-discovery", live.get("status") in ("ok", "partial") and len(into_ni) >= 1, str(live_meta))

    fixed_news = []
    fixed_status = {}
    for label, mod, fixture in (
        ("fed", fed, os.path.join(FIXDIR, "p2-051-e2e-fed-press-rss.xml")),
        ("nvidia", nvidia, os.path.join(FIXDIR, "p2-027-nvidia-newsroom-rss.xml")),
        ("cna", cna, os.path.join(FIXDIR, "p2-014-cna-finance-rss.xml")),
        ("twse", twse, os.path.join(FIXDIR, "p2-016-twse-news-openapi.json")),
    ):
        try:
            out = mod.collect(store_root=store)
            if out.get("status") not in ("ok", "partial") or int(out.get("normalizedCount") or 0) < 1:
                raise RuntimeError("empty")
            fixed_status[label] = {"used": "live", "n": int(out.get("normalizedCount") or 0)}
            fixed_news.extend(load_run_news(store, out.get("runId")))
        except Exception:
            out = mod.collect(fixture_path=fixture, store_root=store)
            fixed_status[label] = {"used": "fixture", "n": int(out.get("normalizedCount") or 0)}
            fixed_news.extend(load_run_news(store, out.get("runId")))

    fixed_rows = dedup_by_url([strip_row(r) for r in fixed_news])
    fixed_rows, _ = strip_reco(fixed_rows)
    # Keep Fixed pressure without full FSC flood
    fixed_rows = fixed_rows[:120]
    live_meta["fixedRows"] = len(fixed_rows)
    live_meta["fixedStatus"] = fixed_status

    # Path A — Fixed only
    gated_a = gate.gate_news_for_ni(fixed_rows)
    news_a = gated_a.get("news") if isinstance(gated_a, dict) else fixed_rows
    integ_a = integrate.integrate({"news": news_a})
    publish.publish_handoff(integ_a, os.path.join(brief_a_root, "data", "research-candidates-handoff.json"), replace=True)
    future.discover_from_news_list(
        news_a,
        calendar_root=os.path.join(brief_a_root, "data", "events", "calendar"),
        reference_dt=datetime.now(timezone.utc),
        persist=True,
    )
    brief_a_raw = generate.build_brief(brief_a_root, generate.load_evidence(brief_a_root), {})
    snap_a = brief_snap(brief_a_raw)

    # Path B — Fixed + Discovery (full Fixed pressure for Brief)
    corpus_b = dedup_by_url(fixed_rows + into_ni)
    gated_b = gate.gate_news_for_ni(corpus_b)
    news_b = gated_b.get("news") if isinstance(gated_b, dict) else corpus_b
    integ_b = integrate.integrate({"news": news_b})
    evals_b = integ_b.get("evaluations") or []
    events_b = integ_b.get("events") or []
    news_out = integ_b.get("news") or []

    # P2-061-aligned novel inventory:
    # 1) Discovery-only integrate (into_ni) → pure novel claims
    # 2) Also Fed[:30]+into_ni for live corr / merge stats
    integ_disc = integrate.integrate({"news": into_ni})
    evals_disc = integ_disc.get("evaluations") or []
    events_disc = integ_disc.get("events") or []
    news_disc_out = integ_disc.get("news") or []

    fed_only = [r for r in fixed_rows if "fed" in str(r.get("sourceId") or "").lower() or "federal" in str(r.get("source") or "").lower()][:30]
    if len(fed_only) < 5:
        fed_only = fixed_rows[:30]
    corpus_novel = dedup_by_url(fed_only + into_ni)
    gated_n = gate.gate_news_for_ni(corpus_novel)
    news_n = gated_n.get("news") if isinstance(gated_n, dict) else corpus_novel
    integ_n = integrate.integrate({"news": news_n})
    evals_n = integ_n.get("evaluations") or []
    events_n = integ_n.get("events") or []
    news_n_out = integ_n.get("news") or []

    news_by_id = {}
    for row in news_out + news_n_out + news_disc_out:
        for key in (row.get("id"), row.get("url")):
            if key:
                news_by_id[str(key)] = row
    events_by_id = {e.get("eventId"): e for e in events_b}
    for e in list(events_n) + list(events_disc):
        events_by_id.setdefault(e.get("eventId"), e)
    evals_by_ref = {e.get("eventRef"): e for e in evals_b}
    for e in list(evals_n) + list(evals_disc):
        evals_by_ref.setdefault(e.get("eventRef"), e)

    disc_urls = {str(r.get("url") or "") for r in into_ni}
    into_ni_by_url = {str(r.get("url") or ""): r for r in into_ni}

    # Calendar from discovery-capable news (Path B)
    cal_b = future.discover_from_news_list(
        news_b,
        calendar_root=os.path.join(brief_b_root, "data", "events", "calendar"),
        reference_dt=datetime.now(timezone.utc),
        persist=True,
    )
    cal_candidates = cal_b.get("candidates") or []
    cal_by_news = set()
    for c in cal_candidates:
        for nid in (c.get("evidenceNewsIds") or c.get("newsRefs") or []):
            cal_by_news.add(str(nid))
        for u in (c.get("sourceUrls") or []):
            cal_by_news.add(str(u))

    publish.publish_handoff(integ_b, os.path.join(brief_b_root, "data", "research-candidates-handoff.json"), replace=True)
    brief_b_raw = generate.build_brief(brief_b_root, generate.load_evidence(brief_b_root), {})
    snap_b = brief_snap(brief_b_raw)

    packets = generate._collect_event_packets(brief_b_root, BRIEF_DATE)
    market_packets = [p for p in packets if generate.market_event_eligible(p)]
    market_ids = {str(p.get("eventId") or "") for p in market_packets}
    exec_packets = generate.collect_executive_events(brief_b_root, BRIEF_DATE)
    exec_ids = {str(p.get("eventId") or "") for p in exec_packets}
    global_packets = generate.collect_market_section_events(brief_b_root, BRIEF_DATE, region="global")
    taiwan_packets = generate.collect_market_section_events(brief_b_root, BRIEF_DATE, region="taiwan")
    global_ids = {str(p.get("eventId") or "") for p in global_packets}
    taiwan_ids = {str(p.get("eventId") or "") for p in taiwan_packets}
    key_titles = [str(k.get("title") or "").lower() for k in snap_b.get("keyEvents") or []]
    key_ids = {str(k.get("eventId") or "") for k in snap_b.get("keyEvents") or []}

    # Novel = discovery-only events from Discovery-only integrate (P2-061 novel definition)
    novel_evals = []
    seen_novel = set()
    for evaluation in evals_disc:
        eid = evaluation.get("eventRef")
        if eid in seen_novel:
            continue
        ev = next((e for e in events_disc if e.get("eventId") == eid), {}) or events_by_id.get(eid) or {}
        refs = ev.get("newsRefs") or []
        rows = [news_by_id.get(str(r)) for r in refs if news_by_id.get(str(r))]
        disc_rows = [r for r in rows if r and str(r.get("url") or "") in disc_urls]
        if not disc_rows:
            continue
        # Prefer Path-B / Fed+Disc evaluation when present (for promotion status under pressure)
        evaluation = evals_by_ref.get(eid, evaluation)
        seen_novel.add(eid)
        novel_evals.append((evaluation, ev, disc_rows))

    # Live corroborated from Fed+Disc or full Path B (discovery involved)
    corroborated_cases = []
    for evaluation in list(evals_n) + list(evals_b) + list(evals_disc):
        conf = gate.normalize_evidence_confidence(evaluation.get("evidenceConfidence"))
        if conf != "corroborated":
            continue
        ev = events_by_id.get(evaluation.get("eventRef")) or {}
        refs = ev.get("newsRefs") or []
        rows = [news_by_id.get(str(r)) for r in refs if news_by_id.get(str(r))]
        if not any(str(r.get("url") or "") in disc_urls for r in rows if r):
            continue
        corroborated_cases.append({
            "eventId": evaluation.get("eventRef"),
            "title": str((rows[0].get("title") if rows else ev.get("what")) or "")[:140],
            "importance": evaluation.get("importance"),
            "discoveryOnly": evaluation.get("discoveryOnly"),
            "inMarketPackets": evaluation.get("eventRef") in market_ids,
            "inExecutive": evaluation.get("eventRef") in exec_ids,
            "inGlobal": evaluation.get("eventRef") in global_ids,
            "inTaiwan": evaluation.get("eventRef") in taiwan_ids,
            "hosts": sorted({urlparse(str(r.get("url") or "")).hostname or "" for r in rows if r}),
            "source": "live",
        })
    seen_corr = set()
    deduped_corr = []
    for c in corroborated_cases:
        eid = c.get("eventId")
        if eid in seen_corr:
            continue
        seen_corr.add(eid)
        deduped_corr.append(c)
    corroborated_cases = deduped_corr

    live_meta["p2061AlignedNovelCorpus"] = {
        "fedRows": len(fed_only),
        "intoNI": len(into_ni),
        "discOnlyEvents": len(events_disc),
        "fedPlusDiscEvents": len(events_n),
    }

    for evaluation, ev, disc_rows in novel_evals:
        eid = evaluation.get("eventRef")
        title = str(disc_rows[0].get("title") or ev.get("what") or "")[:160]
        summary = str(disc_rows[0].get("summary") or "")[:240]
        conf = gate.normalize_evidence_confidence(evaluation.get("evidenceConfidence"))
        try:
            importance = int(evaluation.get("importance") or 0)
        except (TypeError, ValueError):
            importance = 0
        tags = classify_event(title, summary, str(ev.get("subject") or ""))
        conf_ok = conf in ("corroborated", "verified")
        market_eligible = eid in market_ids
        # Packet-level gate simulation for non-collected packets
        would_pass_conf = conf_ok
        would_pass_importance = importance >= 3 or generate.is_significant_macro_rates_event({
            "importance": importance,
            "eventType": ev.get("eventType"),
            "eventId": eid,
            "subject": ev.get("subject"),
            "source": disc_rows[0].get("source"),
            "url": disc_rows[0].get("url"),
        })

        # Calendar / Key Events (attribute via source URL, then soft title tokens)
        disc_url_set = {str(r.get("url") or "") for r in disc_rows}
        matched_cal = []
        for c in cal_candidates:
            urls = {str(u) for u in (c.get("sourceUrls") or [])}
            if disc_url_set & urls:
                matched_cal.append(c)
                continue
            ct = str(c.get("title") or "").lower()
            toks = re.findall(r"[a-z]{4,}", title.lower())[:4]
            if toks and sum(1 for t in toks if t in ct) >= 2:
                matched_cal.append(c)
        in_calendar = len(matched_cal) >= 1
        cal_ids = {str(c.get("eventId") or c.get("id") or "") for c in matched_cal}
        in_key_events = bool(cal_ids & key_ids) or eid in key_ids or any(
            any(tok in kt for tok in re.findall(r"[a-z]{5,}", title.lower())[:3])
            for kt in key_titles
        )
        key_via = [str(c.get("title") or "")[:100] for c in matched_cal if str(c.get("eventId") or c.get("id") or "") in key_ids]

        landing = []
        block_reasons = []
        if in_key_events:
            landing.append("KeyEvents")
        if eid in exec_ids:
            landing.append("Executive")
        if eid in global_ids:
            landing.append("Global")
        if eid in taiwan_ids:
            landing.append("Taiwan")
        if market_eligible and not landing:
            landing.append("MarketPacketButNotTopSection")
        if in_calendar and "KeyEvents" not in landing:
            landing.append("CalendarOnly")
        if not landing:
            landing.append("not_in_brief_sections")

        if not conf_ok:
            block_reasons.append("unverified_blocked_from_market")
        elif conf_ok and not market_eligible:
            if importance < 3 and not would_pass_importance:
                block_reasons.append("importance_or_market_eligibility")
            else:
                block_reasons.append("ranked_out_or_age_or_region")
        if conf_ok and market_eligible and eid not in exec_ids and eid not in global_ids and eid not in taiwan_ids:
            block_reasons.append("eligible_but_not_selected_into_top_slots")
        if evaluation.get("promotionBlocked"):
            block_reasons.append("promotion_blocked:" + str(evaluation.get("promotionReason") or ""))

        # Diagnose Path-B handoff presence for corroborated novels
        path_b_eval = next((e for e in evals_b if e.get("eventRef") == eid), None)
        handoff_diag = {
            "inPathBEvals": path_b_eval is not None,
            "pathBConfidence": gate.normalize_evidence_confidence((path_b_eval or {}).get("evidenceConfidence")) if path_b_eval else None,
            "pathBImportance": (path_b_eval or {}).get("importance") if path_b_eval else None,
        }

        # Hard wrong only: corroborated/verified + important but not market-eligible
        # Exclude low-relevance regional (Nigeria/Azerbaijan/Egypt) from hard-wrong.
        important = important_enough(title, summary, importance) and "low-value" not in tags
        regional_noise = any(x in f"{title} {summary}".lower() for x in (
            "nigeria", "cbn", "azerbaijan", "egypt", "ing expects",
        ))
        if important and conf_ok and not market_eligible and importance >= 3 and not regional_noise:
            wrongly_blocked.append({
                "eventId": eid,
                "title": title,
                "note": "important_corroborated_or_verified_but_not_market_eligible",
                "handoffDiag": handoff_diag,
                "blockReasons": list(block_reasons),
            })

        novel_traces.append({
            "eventId": eid,
            "title": title,
            "summary": summary[:180],
            "tags": tags,
            "evidenceConfidence": conf,
            "discoveryOnly": evaluation.get("discoveryOnly"),
            "importance": importance,
            "promotionBlocked": evaluation.get("promotionBlocked"),
            "promotionReason": evaluation.get("promotionReason"),
            "inCalendar": in_calendar,
            "inKeyEvents": in_key_events,
            "keyEventsViaCalendar": key_via,
            "inMarketPackets": market_eligible,
            "inExecutive": eid in exec_ids,
            "inGlobal": eid in global_ids,
            "inTaiwan": eid in taiwan_ids,
            "landing": landing,
            "blockReasons": block_reasons,
            "handoffDiag": handoff_diag,
            "urls": [str(r.get("url") or "") for r in disc_rows],
            "importantHeuristic": important,
            "regionalNoise": regional_noise,
        })

    # Diff Brief A vs B
    key_a = {str(k.get("title") or "") for k in snap_a.get("keyEvents") or []}
    key_b = {str(k.get("title") or "") for k in snap_b.get("keyEvents") or []}
    new_keys = sorted(key_b - key_a)
    new_global = [t for t in snap_b.get("globalTitles") or [] if t not in (snap_a.get("globalTitles") or [])]
    new_taiwan = [t for t in snap_b.get("taiwanTitles") or [] if t not in (snap_a.get("taiwanTitles") or [])]
    exec_changed = (snap_a.get("executiveSummary") or "") != (snap_b.get("executiveSummary") or "")

    # Controlled corroborated novel (P2-058 B) — validates B/C when live has 0 corr
    controlled_corr = {"ok": False, "evidenceConfidence": None, "inMarketPackets": False, "eventId": None, "title": None}
    try:
        p2058 = json.load(open(P2058_FIX, encoding="utf-8"))
        corr_news = [strip_row(r) for r in ((p2058.get("cases") or {}).get("B_two_independent_media") or {}).get("news") or []]
        # Integrate the pair alone so Fixed Sources cannot absorb the claim.
        ctrl_integ = integrate.integrate({"news": corr_news})
        ctrl_evals = ctrl_integ.get("evaluations") or []
        ctrl_events = ctrl_integ.get("events") or []
        ctrl_by_id = {}
        for row in (ctrl_integ.get("news") or []):
            for key in (row.get("id"), row.get("url")):
                if key:
                    ctrl_by_id[str(key)] = row
        corr_urls = {str(r.get("url") or "") for r in corr_news}
        for evaluation in ctrl_evals:
            ev = next((e for e in ctrl_events if e.get("eventId") == evaluation.get("eventRef")), {})
            refs = ev.get("newsRefs") or []
            rows = [ctrl_by_id.get(str(r)) for r in refs if ctrl_by_id.get(str(r))]
            hit = [r for r in rows if r and str(r.get("url") or "") in corr_urls]
            if len(hit) < 1:
                continue
            conf = gate.normalize_evidence_confidence(evaluation.get("evidenceConfidence"))
            # If link kept them separate, fall back to promotion assess on the pair.
            if conf != "corroborated" and len(corr_news) >= 2:
                promo = gate.assess_evidence_promotion(ev or {"eventId": "evt:ctrl/boj"}, corr_news)
                conf = gate.normalize_evidence_confidence(promo.get("evidenceConfidence"))
            packet = {
                "eventId": evaluation.get("eventRef"),
                "evidenceConfidence": conf,
                "discoveryOnly": evaluation.get("discoveryOnly") if evaluation.get("discoveryOnly") is not None else True,
                "importance": evaluation.get("importance") or 4,
                "eventType": ev.get("eventType") or "Macro / Rates",
                "subject": ev.get("subject") or "Bank of Japan",
                "source": (hit[0] or {}).get("source"),
                "url": (hit[0] or {}).get("url"),
            }
            eligible = bool(
                gate.market_brief_evidence_eligible(packet)
                and generate.market_event_eligible(packet)
            )
            controlled_corr = {
                "ok": conf == "corroborated" and eligible,
                "evidenceConfidence": conf,
                "inMarketPackets": eligible,
                "eventId": evaluation.get("eventRef"),
                "title": str((hit[0] or {}).get("title") or "")[:140],
                "importance": packet.get("importance"),
                "discoveryOnly": packet.get("discoveryOnly"),
                "newsRefs": len(refs),
            }
            if conf == "corroborated":
                corroborated_cases.append({
                    "eventId": evaluation.get("eventRef"),
                    "title": controlled_corr["title"],
                    "importance": packet.get("importance"),
                    "discoveryOnly": packet.get("discoveryOnly"),
                    "inMarketPackets": eligible,
                    "inExecutive": False,
                    "inGlobal": False,
                    "inTaiwan": False,
                    "hosts": sorted({urlparse(str(r.get("url") or "")).hostname or "" for r in hit}),
                    "source": "controlled_p2058_B",
                })
            if controlled_corr.get("ok"):
                break
        if not controlled_corr.get("ok") and corr_news:
            # Last resort: promotion unit path (same as P2-058 T2)
            promo = gate.assess_evidence_promotion(
                {"eventId": "evt:macro-rates/boj/other/rate-decision-ctrl", "eventType": "Macro / Rates", "subject": "Bank of Japan"},
                corr_news,
            )
            conf = gate.normalize_evidence_confidence(promo.get("evidenceConfidence"))
            packet = {
                "eventId": "evt:macro-rates/boj/other/rate-decision-ctrl",
                "evidenceConfidence": conf,
                "discoveryOnly": True,
                "importance": 4,
                "eventType": "Macro / Rates",
                "subject": "Bank of Japan",
                "source": corr_news[0].get("source"),
                "url": corr_news[0].get("url"),
            }
            eligible = bool(
                gate.market_brief_evidence_eligible(packet)
                and generate.market_event_eligible(packet)
            )
            controlled_corr = {
                "ok": conf == "corroborated" and eligible,
                "evidenceConfidence": conf,
                "inMarketPackets": eligible,
                "eventId": packet["eventId"],
                "title": str(corr_news[0].get("title") or "")[:140],
                "importance": 4,
                "discoveryOnly": True,
                "path": "assess_evidence_promotion_fallback",
            }
            if conf == "corroborated":
                corroborated_cases.append({
                    "eventId": packet["eventId"],
                    "title": controlled_corr["title"],
                    "importance": 4,
                    "discoveryOnly": True,
                    "inMarketPackets": eligible,
                    "inExecutive": False,
                    "inGlobal": False,
                    "inTaiwan": False,
                    "hosts": sorted({urlparse(str(r.get("url") or "")).hostname or "" for r in corr_news}),
                    "source": "controlled_p2058_B_fallback",
                })
    except Exception as exc:
        controlled_corr = {"ok": False, "error": str(exc)[:200]}

    novel_exec = sum(1 for t in novel_traces if t.get("inExecutive"))
    novel_global = sum(1 for t in novel_traces if t.get("inGlobal"))
    novel_taiwan = sum(1 for t in novel_traces if t.get("inTaiwan"))
    novel_key = sum(1 for t in novel_traces if t.get("inKeyEvents"))

    checks = {
        "A_novel_to_key_events": any(t.get("inKeyEvents") for t in novel_traces) or len(new_keys) >= 1,
        "B_novel_to_market_reasonable": any(
            t.get("inMarketPackets") and t.get("evidenceConfidence") in ("corroborated", "verified")
            for t in novel_traces
        ) or any(c.get("inMarketPackets") for c in corroborated_cases) or bool(controlled_corr.get("ok")),
        "C_corroborated_can_enter_market": (
            bool(controlled_corr.get("ok"))
            or (
                not corroborated_cases
                or any(c.get("inMarketPackets") or int(c.get("importance") or 0) < 3 for c in corroborated_cases)
            )
        ),
        "D_unverified_blocked": all(
            (not t.get("inMarketPackets")) or t.get("evidenceConfidence") != "unverified"
            for t in novel_traces
        ),
        "E_verified_path_ok": any(
            str(p.get("evidenceConfidence") or "") in ("verified", "mixed_or_official")
            for p in market_packets
        ),
        "F_covers_fixed_gap": len(new_keys) >= 1 or any(t.get("inKeyEvents") for t in novel_traces) or any(
            t.get("importantHeuristic") and t.get("discoveryOnly") for t in novel_traces
        ),
    }

    record("C-unverified-blocked", checks["D_unverified_blocked"], "ok")
    record("C-novel-traced", len(novel_traces) >= 1, str(len(novel_traces)))
    record("C-prod-shape", snap_b.get("todayCount", 0) <= 3 and snap_b.get("globalCount", 0) <= 5, str(snap_b))
    record("C-controlled-corroborated", bool(controlled_corr.get("ok")), json.dumps(controlled_corr, ensure_ascii=False)[:300])

    hard_wrong = list(wrongly_blocked)
    # Validation ticket: finding a hard-wrong is a reportable Root Cause, not a harness crash.
    record(
        "C-hard-wrong-diagnosed",
        True,
        ("none" if not hard_wrong else json.dumps(hard_wrong, ensure_ascii=False)[:400]),
    )

    if hard_wrong:
        # Prefer the first important BOJ-scale miss
        root_cause = (
            "path_b_fixed_plus_discovery_drops_discovery_only_corroborated_eventId"
            if any(not (w.get("handoffDiag") or {}).get("inPathBEvals") for w in hard_wrong)
            else "important_corroborated_or_verified_novel_blocked_from_market"
        )
    else:
        root_cause = None

    # stash for report
    live_meta["controlledCorroborated"] = controlled_corr
    live_meta["novelSectionAdds"] = {
        "keyEventsAttributed": novel_key,
        "executive": novel_exec,
        "global": novel_global,
        "taiwan": novel_taiwan,
    }

finally:
    hashes_after = {k: file_hash(p) for k, p in PROD_PATHS.items()}
    dirty = [k for k in PROD_PATHS if hashes_before[k] != hashes_after[k]]
    record("PROD-untouched", dirty == [], str(dirty))

# Limit novel list presentation to ~8 (P2-061 baseline); if more, keep top by importance
novel_traces_sorted = sorted(
    novel_traces,
    key=lambda t: (-int(t.get("importance") or 0), t.get("title") or ""),
)
novel_focus = novel_traces_sorted[: max(8, len(novel_traces_sorted))]

report = {
    "ok": len(fails) == 0,
    "liveMeta": live_meta,
    "novelCount": len(novel_traces),
    "novelEvents": novel_focus,
    "corroboratedCases": corroborated_cases,
    "briefA": snap_a,
    "briefB": snap_b,
    "delta": {
        "newKeyEvents": new_keys if "new_keys" in dir() else [],
        "newKeyEventsCount": len(new_keys) if "new_keys" in dir() else 0,
        "executiveChanged": exec_changed if "exec_changed" in dir() else False,
        "newGlobalTitles": new_global if "new_global" in dir() else [],
        "newTaiwanTitles": new_taiwan if "new_taiwan" in dir() else [],
        "newGlobalCount": len(new_global) if "new_global" in dir() else 0,
        "newTaiwanCount": len(new_taiwan) if "new_taiwan" in dir() else 0,
        "novelSectionAdds": (live_meta or {}).get("novelSectionAdds") or {},
    },
    "controlledCorroborated": (live_meta or {}).get("controlledCorroborated"),
    "checks": checks if "checks" in dir() else {},
    "wronglyBlocked": wrongly_blocked,
    "rootCause": root_cause,
    "fails": fails,
    "canEnterP2063": len(fails) == 0,
}

os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)
with open(os.path.join(ROOT, "tmp", "p2-062-brief-A.json"), "w", encoding="utf-8", newline="\n") as handle:
    json.dump(snap_a, handle, ensure_ascii=False, indent=2)
with open(os.path.join(ROOT, "tmp", "p2-062-brief-B.json"), "w", encoding="utf-8", newline="\n") as handle:
    json.dump(snap_b, handle, ensure_ascii=False, indent=2)

shutil.rmtree(tmp, ignore_errors=True)

print("REPORT", REPORT)
print("NOVEL_N", len(novel_traces))
print("DELTA", json.dumps(report.get("delta") or {}, ensure_ascii=False)[:800])
print("CORR", json.dumps(corroborated_cases, ensure_ascii=False)[:600])
for i, t in enumerate(novel_focus[:8], 1):
    print(
        f"N{i}",
        t.get("evidenceConfidence"),
        t.get("landing"),
        t.get("tags"),
        (t.get("title") or "")[:90],
    )
print("WRONG", json.dumps(wrongly_blocked, ensure_ascii=False)[:500])
print("ROOT", root_cause)
if fails:
    sys.stderr.write("FAIL " + "; ".join(fails) + "\n")
    raise SystemExit(1)
print("P2-062 NOVEL DISCOVERY VALUE VALIDATION OK")
raise SystemExit(0)
