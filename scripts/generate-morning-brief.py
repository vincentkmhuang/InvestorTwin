# Investor Twin 031-B — Morning Brief generator with Evidence selection.
# Reads data/evidence/. Writes data/morning-brief.json only.
# Never creates Research Cards, Queue, Thesis, Case, Decision, or Playbook.
import datetime
import json
import os
import re
import shutil
import sys

DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
CANONICAL_FIELDS = (
    "date",
    "executiveSummary",
    "macroDecisionLens",
    "marketTemperature",
    "globalMarketAndNews",
    "taiwanMarketAndNews",
    "aiIndustryHighlights",
    "upcomingEvents",
    "today3Things",
    "opportunityRadar",
    "opportunityRadarException",
)
# Handbook Market Temperature instruments (Detect).
# Gold omitted: no reliable daily FRED USD spot series in current Evidence catalog.
TEMPERATURE_KEYS = {
    "Nasdaq": "Nasdaq",
    "SPX": "S&P 500",
    "DJI": "Dow",
    "SOX": "SOX",
    "Bitcoin": "Bitcoin",
    "WTI": "WTI",
    "Brent": "Brent",
    "VIX": "VIX",
}
# Presentation-only dashboard order. Gold/US2Y stay unavailable unless Evidence exists.
# Do not add Gold/US2Y to TEMPERATURE_KEYS / INSTRUMENT_MAP (catalog tests).
TEMPERATURE_DISPLAY = (
    ("DJI", "Dow"),
    ("SPX", "S&P 500"),
    ("Nasdaq", "Nasdaq"),
    ("SOX", "SOX"),
    ("TAIEX", "TAIEX"),
    ("US2Y", "US2Y"),
    ("US10Y", "US10Y"),
    ("US30Y", "US30Y"),
    ("WTI", "WTI"),
    ("Brent", "Brent"),
    ("Gold", "Gold"),
    ("Bitcoin", "Bitcoin"),
    ("VIX", "VIX"),
)
EXEC_EMPTY = "目前沒有足夠的新事件或市場證據，形成今日的重要投資摘要。"
GLOBAL_EMPTY = "今日沒有新的全球重大投資相關事件。"
TAIWAN_EMPTY = "今日沒有新的台灣重大投資相關事件。"
INSUFFICIENT_BRIEF = "目前沒有足夠的新事件或市場證據，形成今日的重要投資摘要。"
GLOBAL_INSUFFICIENT = "目前沒有足夠的新事件或全球市場證據，形成今日的全球投資摘要。"
TAIWAN_INSUFFICIENT = "目前沒有足夠的新事件或台灣市場證據，形成今日的台灣投資摘要。"
CALENDAR_UNKNOWN_TITLE = "目前沒有可靠的下一個事件日期資料；以下僅列市場目前需要觀察的方向。"
MAX_EXEC_SIGNALS = 3
MAX_TODAY_THINGS = 3
MATERIAL_FLOW = 50.0
MARKET_STATUS_PREFIX = "市場狀態｜"
EVENT_PREFIX = "事件｜"
MAX_BRIEF_EVENTS = 3  # legacy Today-layer cap alias; market sections use MAX_MARKET_SECTION_EVENTS
MAX_MARKET_SECTION_EVENTS = 5
MAX_KEY_EVENTS = 5  # P2-050 Key Events from calendar store
MIN_EVENT_IMPORTANCE = 3
EVENT_RELEVANCE_OK = ("High", "Medium")
# Event freshness (P2-022 Step 2): keep Brief date-honest; never treat stale as "yesterday".
MAX_BRIEF_EVENT_AGE_DAYS = 7
ELEVATE_EVENT_MAX_AGE_DAYS = 2
HANDOFF_REL = os.path.join("data", "research-candidates-handoff.json")
CALENDAR_REL = os.path.join("data", "events", "calendar")
# Simple Key Events ranking — no AI. Lower = more important.
KEY_EVENT_TYPE_RANK = {
    "central_bank": 0,
    "macro_release": 1,
    "policy": 2,
    "geopolitics": 3,
    "earnings": 4,
    "corporate_event": 5,
    "market_event": 6,
    "other": 7,
}
KEY_EVENT_CONFIDENCE_RANK = {"verified": 0, "unverified": 1, "unknown": 2}
KEY_EVENT_PROVENANCE_RANK = {"official": 0, "discovery": 1}
TAIWAN_MARKERS = (
    "taiwan", "taiex", "twse", "tpex", "mops",
    "台股", "台灣", "臺灣", "台北", "臺北",
    "台積電", "三大法人", "外資",
    # P2-073: English Discovery titles often say "foreign investors" without 外資.
    "foreign investor", "foreign investors",
)

# Strong market-substance signals — not a casual "Taiwan" mention in global copy.
TAIWAN_MARKET_SUBSTANCE = (
    "taiex", "twse", "tpex", "mops",
    "台股", "台積電", "三大法人", "外資",
    "twse.com.tw", "tpex.org.tw", "fsc.gov.tw",
    "openapi.twse.com.tw", "證交所", "金管會",
    "taiwan / institutional", "institutional flow",
    # P2-073: English Discovery flow / export / AI-supply / earnings substance.
    "foreign investor", "foreign investors",
    "foreign buying", "foreign selling",
    "export orders", "export growth", "trade surplus", "出口訂單",
    "ai server", "ai servers", "ai伺服器", "供應鏈",
    "monthly revenue", "營收", "法說", "財報",
)

# P2-091: Taiwan Brief priority themes (market importance — not MOPS fill volume).
# Higher weight = rank first within the existing section cap. Does not change evidence gates.
TAIWAN_BRIEF_PRIORITY_THEMES = (
    (("三大法人", "外資", "foreign investor", "foreign investors",
      "foreign buying", "foreign selling", "institutional flow",
      "taiwan / institutional"), 5),
    (("taiex", "台股", "加權"), 4),
    (("台積電", "tsmc", "semiconductor", "cowos", "晶圓",
      "ai server", "ai servers", "ai伺服器", "供應鏈"), 4),
    (("export orders", "export growth", "trade surplus", "出口訂單", "出口"), 3),
    (("monthly revenue", "營收", "法說", "財報", "guidance", "earnings"), 3),
)

# P2-091: administrative MOPS / Other filings that must not pad Taiwan Brief to 3–5.
TAIWAN_ADMIN_FILING_MARKERS = (
    "corporate-filing",
    "更名",
    "面額",
    "函辦理",
    "名稱由",
    "股票面額",
    "公告期間",
    "par value",
    "name change",
)

# P2-064: Global CB / macro identity stays Global even when a news row
# mentions Taiwan market impact (relevance ≠ region).
_GLOBAL_MACRO_INSTITUTION_RE = re.compile(
    r"(federal[\s-]?reserve|\bfomc\b|"
    r"bank of japan|\bboj\b|"
    r"european central bank|\becb\b|"
    r"bank of england|\bboe\b|"
    r"(^|[/,])(boj|ecb|boe|fomc|federal-reserve)([/,]|$))",
    re.I,
)


def taiwan_identity_blob(packet, extra_rows=None):
    """Subject / title / source / url / eventId for Taiwan region recognition."""
    parts = [
        str(packet.get("eventId") or ""),
        str(packet.get("subject") or ""),
        str(packet.get("eventType") or ""),
        str(packet.get("what") or ""),
        str(packet.get("title") or ""),
        str(packet.get("newsTitle") or ""),
        str(packet.get("newsSummary") or ""),
        str(packet.get("source") or ""),
        str(packet.get("url") or ""),
    ]
    for row in extra_rows or []:
        if not isinstance(row, dict):
            continue
        parts.extend([
            str(row.get("source") or ""),
            str(row.get("subject") or ""),
            str(row.get("title") or ""),
            str(row.get("url") or ""),
            str(row.get("summary") or ""),
        ])
    return " ".join(parts).lower()


def has_taiwan_marker(blob):
    text = str(blob or "").lower()
    for marker in TAIWAN_MARKERS:
        if marker.lower() in text:
            return True
    return False


def has_taiwan_market_substance(blob):
    text = str(blob or "").lower()
    return any(token in text for token in TAIWAN_MARKET_SUBSTANCE)


def has_global_macro_institution(blob):
    """True when event identity names Fed / BOJ / ECB / BoE (P2-064)."""
    return bool(_GLOBAL_MACRO_INSTITUTION_RE.search(str(blob or "")))


def relevance_ok(value):
    """Accept High/Medium; reject Low and Medium-Low compounds from existing NI labels."""
    text = str(value or "").strip()
    if text in EVENT_RELEVANCE_OK:
        return True
    lowered = text.lower()
    if "medium-low" in lowered or lowered.startswith("low"):
        return False
    if "high" in lowered:
        return True
    if "medium" in lowered and "low" not in lowered:
        return True
    return False


def market_event_eligible(packet):
    """Market news layer (Executive / Global / Taiwan): importance gate + narrow exceptions."""
    try:
        importance = int(packet.get("importance"))
    except (TypeError, ValueError):
        return False
    if importance >= MIN_EVENT_IMPORTANCE:
        return True
    if is_significant_macro_rates_event(packet):
        return True
    # P2-053: Other/misclassified Taiwan market events with real substance may elevate.
    return is_significant_taiwan_market_event(packet)


def section_event_eligible(packet):
    """Today / personal gate: research-card / personal investment relevance applies here."""
    try:
        importance = int(packet.get("importance"))
    except (TypeError, ValueError):
        return False
    relevance = str(packet.get("relevance") or "").strip()
    if importance < MIN_EVENT_IMPORTANCE and "high" not in relevance.lower():
        return False
    return relevance_ok(relevance)


def is_significant_macro_rates_event(packet):
    """Official-scale Macro / Rates / FOMC. Not every macro headline."""
    try:
        importance = int(packet.get("importance"))
    except (TypeError, ValueError):
        return False
    if importance < 4:
        return False
    if str(packet.get("eventType") or "").strip() != "Macro / Rates":
        return False
    identity = " ".join([
        str(packet.get("eventId") or ""),
        str(packet.get("subject") or ""),
        str(packet.get("source") or ""),
        str(packet.get("url") or ""),
    ]).lower()
    markers = (
        "fomc",
        "federal-reserve",
        "federal reserve",
        "federalreserve.gov",
        "federal reserve press",
    )
    return any(marker in identity for marker in markers)


def is_significant_taiwan_market_event(packet):
    """
    P2-053: allow real Taiwan market events past Other/importance=1 misclassification.
    Requires Taiwan marker + market substance. Casual 'Taiwan' in global copy is not enough.
    Bare importance=1 without substance still fails market_event_eligible.
    """
    blob = taiwan_identity_blob(packet)
    if not has_taiwan_marker(blob):
        return False
    if not has_taiwan_market_substance(blob):
        return False
    if packet.get("discoveryOnly") is True:
        # P2-058: discoveryOnly meaning unchanged; Market elevation needs corroborated/verified.
        conf = str(packet.get("evidenceConfidence") or "").strip()
        if conf == "mixed_or_official":
            conf = "verified"
        if conf not in ("corroborated", "verified"):
            return False
    event_type = str(packet.get("eventType") or "").strip()
    if event_type in ("Other", "Industry", "") or event_type.startswith("Taiwan") or event_type.startswith("Company") or event_type.startswith("AI") or event_type.startswith("Semiconductor"):
        return True
    if "institutional" in event_type.lower() or "台股" in event_type:
        return True
    return has_taiwan_market_substance(blob)


def executive_event_eligible(packet):
    """Executive is market-importance ranked; research-card relevance is not a hard exclude."""
    if market_event_eligible(packet):
        return True
    return is_significant_macro_rates_event(packet)


GENERIC_WHAT_MARKERS = (
    "報導提出新的事件敘事",
    "報導提出新的事件故事",
    "細節仍待 Evidence 確認",
)

# Canonical Research Card ids only. Unmapped instruments stay unselected.
INSTRUMENT_MAP = {
    "US10Y": {
        "sections": ["macroDecisionLens", "globalMarketAndNews"],
        "priority": 100,
        "theme": "macro",
        "researchId": None,
    },
    "US30Y": {
        "sections": ["macroDecisionLens", "globalMarketAndNews"],
        "priority": 95,
        "theme": "macro",
        "researchId": None,
    },
    "SPX": {
        "sections": ["marketTemperature"],
        "priority": 72,
        "theme": "global",
        "researchId": None,
    },
    "Nasdaq": {
        "sections": ["marketTemperature"],
        "priority": 70,
        "theme": "global",
        "researchId": None,
    },
    "DJI": {
        "sections": ["marketTemperature"],
        "priority": 60,
        "theme": "global",
        "researchId": None,
    },
    "Brent": {
        "sections": ["marketTemperature"],
        "priority": 58,
        "theme": "commodity",
        "researchId": None,
    },
    "WTI": {
        "sections": ["marketTemperature"],
        "priority": 57,
        "theme": "commodity",
        "researchId": None,
    },
    "VIX": {
        "sections": ["marketTemperature"],
        "priority": 56,
        "theme": "commodity",
        "researchId": None,
    },
    "Bitcoin": {
        "sections": ["marketTemperature"],
        "priority": 54,
        "theme": "commodity",
        "researchId": None,
    },
    "SOX": {
        "sections": ["marketTemperature", "aiIndustryHighlights"],
        "priority": 90,
        "theme": "ai",
        "researchId": "hbm",
    },
    "TAIEX": {
        "sections": ["taiwanMarketAndNews", "macroDecisionLens"],
        "priority": 88,
        "theme": "taiwan",
        "researchId": None,
    },
    "TW_FOREIGN_NET": {
        "sections": ["taiwanMarketAndNews"],
        "priority": 80,
        "theme": "taiwan",
        "researchId": None,
    },
    "TW_TRUST_NET": {
        "sections": ["taiwanMarketAndNews"],
        "priority": 40,
        "theme": "taiwan",
        "researchId": None,
        "noise": True,
    },
    "TW_DEALER_NET": {
        "sections": ["taiwanMarketAndNews"],
        "priority": 25,
        "theme": "taiwan",
        "researchId": None,
        "noise": True,
    },
}
THEME_WHY = {
    # Legacy labels retained for tests that may still reference keys; not used as FACT.
    "macro": "長債利率是高估值與 AI 資產的估值約束。",
    "global": "美股指數反映全球風險偏好，不是個股研究結論。",
    "taiwan": "台股水位與外資流向會改變台灣半導體風險偏好。",
    "ai": "SOX 是半導體風險偏好，對既有 HBM 研究主題有關。",
    "commodity": "油價、波動率與 Bitcoin 是全球風險與通膨預期的市場狀態訊號。",
}
THEME_INFERENCE = {
    "macro": "在其他條件不變下，較高長債殖利率可能增加高估值／AI 資產的估值壓力。",
    "global": "美股指數水位反映風險偏好變化，但不等於個股或產業結論。",
    "taiwan": "台股水位與外資流向可能改變台灣半導體風險偏好，仍需對照個股與基本面。",
    "ai": "SOX 變動可能反映半導體風險偏好，與既有 HBM 研究主題相關但非因果證明。",
    "commodity": "油價／波動率／Bitcoin 變動可能反映風險與通膨預期，但不單獨決定投資結論。",
}
THEME_UNKNOWN = {
    "macro": "尚不足以確認殖利率變動是否導致 AI 資本支出週期轉弱。",
    "global": "尚不足以由指數 alone 推導個股或主題盈虧。",
    "taiwan": "尚不足以確認法人流向是否持續或已定調半導體週期。",
    "ai": "尚不足以由 SOX 單日／近期水位確認 HBM 供需轉折。",
    "commodity": "尚不足以由單一商品／波動指標推導總體政策路徑。",
}
THEME_LABEL = {
    "macro": "美債",
    "global": "美股",
    "taiwan": "台股",
    "ai": "半導體",
    "commodity": "商品／波動",
}


def fail(message):
    sys.stderr.write("BRIEF_GEN_FAIL\n" + message + "\n")
    raise SystemExit(2)


def load_json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path, payload):
    unix = os.path.normpath(path).replace("\\", "/")
    if not unix.endswith("data/morning-brief.json"):
        fail("generator may only write data/morning-brief.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    backup = os.path.join(os.path.dirname(path), "morning-brief.backup.json")
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        loaded = load_json(tmp)
        for key in CANONICAL_FIELDS:
            if key not in loaded:
                fail("temp brief omitted canonical field: " + key)
        if os.path.isfile(path):
            shutil.copy2(path, backup)
        os.replace(tmp, path)
    finally:
        if os.path.isfile(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def card_exists(root, research_id):
    if not research_id or not isinstance(research_id, str):
        return False
    rid = research_id.strip()
    if not rid or any(part in rid for part in ("\\", "/", "..")):
        return False
    return os.path.isfile(os.path.join(root, "research", rid, "card.json"))


def resolve_research_id(root, candidate=None, existing_id=None):
    rid = existing_id if existing_id else candidate
    if rid and card_exists(root, rid):
        return rid
    return None


def is_valued(item):
    if not isinstance(item, dict):
        return False
    if item.get("value") is None:
        return False
    as_of = item.get("asOf")
    return isinstance(as_of, str) and DATE_RE.match(as_of.strip()) is not None


def is_latest(item, brief_date):
    if not is_valued(item):
        return False
    status = item.get("status")
    if status in ("unavailable", "missing"):
        return False
    if status == "stale":
        return False
    return item.get("asOf") == brief_date


def is_material_flow(item):
    try:
        value = abs(float(item.get("value")))
    except (TypeError, ValueError):
        value = 0.0
    try:
        change = abs(float(item.get("changeDoD"))) if item.get("changeDoD") is not None else 0.0
    except (TypeError, ValueError):
        change = 0.0
    return value >= MATERIAL_FLOW or change >= MATERIAL_FLOW


def latest_history_item(history_dir):
    if not os.path.isdir(history_dir):
        return None
    dated = []
    for name in os.listdir(history_dir):
        if not name.endswith(".json"):
            continue
        stamp = name[:-5]
        if DATE_RE.match(stamp):
            dated.append(stamp)
    if not dated:
        return None
    stamp = sorted(dated)[-1]
    path = os.path.join(history_dir, stamp + ".json")
    try:
        return load_json(path)
    except Exception:
        return None


def latest_run_dir(root):
    runs = os.path.join(root, "data", "evidence", "runs")
    if not os.path.isdir(runs):
        return None
    names = sorted(
        name for name in os.listdir(runs)
        if name.startswith("run-") and os.path.isdir(os.path.join(runs, name))
    )
    if not names:
        return None
    return os.path.join(runs, names[-1])


def load_run_normalized(run_dir):
    out = {}
    if not run_dir:
        return out
    folder = os.path.join(run_dir, "normalized")
    if not os.path.isdir(folder):
        return out
    for name in os.listdir(folder):
        if not name.endswith(".json"):
            continue
        try:
            row = load_json(os.path.join(folder, name))
        except Exception:
            continue
        instrument = str(row.get("instrument") or name[:-5]).strip()
        if instrument:
            out[instrument] = row
    return out


def load_evidence(root):
    history_root = os.path.join(root, "data", "evidence", "history")
    merged = {}
    if os.path.isdir(history_root):
        for instrument in os.listdir(history_root):
            item = latest_history_item(os.path.join(history_root, instrument))
            if isinstance(item, dict):
                item.setdefault("instrument", instrument)
                merged[str(item.get("instrument") or instrument)] = item
    run_items = load_run_normalized(latest_run_dir(root))
    for instrument, row in run_items.items():
        status = str(row.get("status") or "")
        # Latest collect unavailable/missing must not keep older history as "current".
        if status in ("unavailable", "missing"):
            merged[instrument] = row
            continue
        current = merged.get(instrument)
        if current is None or not is_valued(current):
            merged[instrument] = row
        elif is_valued(row) and str(row.get("asOf") or "") >= str(current.get("asOf") or ""):
            merged[instrument] = row
    return merged


def fmt_number(value, unit):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if unit == "percent":
        return f"{number:.2f}%"
    if unit == "TWD_hundred_million":
        return f"{number:.1f}億"
    if unit == "USD_per_barrel":
        return f"{number:.2f}"
    if unit == "USD":
        return f"{number:,.2f}"
    if number >= 100:
        return f"{number:,.2f}"
    return f"{number:.2f}"


def item_as_of(item):
    kind = item.get("asOfKind") or "close"
    return f"{item.get('asOf')} {kind}"


def market_status_item(title, source, research_id):
    """Honest market-status framing — not a fabricated news headline."""
    text = str(title or "").strip()
    if text and not text.startswith(MARKET_STATUS_PREFIX):
        text = MARKET_STATUS_PREFIX + text
    return {
        "title": text,
        "source": source,
        "researchId": research_id,
    }


def parse_event_date(value):
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    match = DATE_RE.match(text[:10])
    if match:
        return match.group(0)
    return None


def event_age_days(when, brief_date):
    """Calendar days between event when and Brief date. None if unparseable."""
    when_day = parse_event_date(when)
    brief_day = parse_event_date(brief_date)
    if when_day is None or brief_day is None:
        return None
    start = datetime.date.fromisoformat(when_day)
    end = datetime.date.fromisoformat(brief_day)
    return (end - start).days


def filter_upcoming_events(events, brief_date):
    """Keep only events on/after Brief date. Drop past and unparseable when."""
    kept = []
    for item in events or []:
        if not isinstance(item, dict):
            continue
        when = parse_event_date(item.get("when"))
        if when is None:
            continue
        if when < brief_date:
            continue
        kept.append(item)
    return kept


def load_handoff_payload(root):
    path = os.path.join(root, HANDOFF_REL)
    if not os.path.isfile(path):
        return None
    try:
        raw = load_json(path)
    except Exception:
        return None
    return raw if isinstance(raw, dict) else None


def _load_handoff_freshness_mod():
    """Reuse P2-MB-F01 Step 2A module — do not reimplement freshness rules."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "morning-brief-handoff-freshness.py")
    import importlib.util
    spec = importlib.util.spec_from_file_location("morning_brief_handoff_freshness", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def resolve_handoff_freshness(root, brief_date, pipeline_status=None):
    """
    Reuse Step 2A classify_handoff_freshness.
    pipeline_status: prefer caller/env; default 'ok' (content lag still drives STALE).
    """
    mod = _load_handoff_freshness_mod()
    handoff = load_handoff_payload(root) or {"news": [], "events": []}
    status = pipeline_status
    if not status:
        status = (os.environ.get("INVESTORTWIN_NEWS_PIPELINE_STATUS") or "").strip() or "ok"
    result = mod.classify_handoff_freshness(brief_date, handoff, status)
    # Canonical shape for morning-brief.json
    return {
        "status": result.get("status"),
        "briefDate": result.get("briefDate") or brief_date,
        "evidenceAsOf": brief_date,
        "handoffAsOf": result.get("handoffAsOf"),
        "contentLagDays": result.get("contentLagDays"),
        "contentMaxLagDays": result.get("contentMaxLagDays"),
        "newsPipelineStatus": result.get("newsPipelineStatus") or status,
        "notes": list(result.get("notes") or []),
    }


def classify_brief_event_class(age_days, brief_date=None):
    """
    P2-MB-F01: today | recent | background.
    MAX_BRIEF_EVENT_AGE_DAYS is eligibility only (already applied upstream).
    Today window = HANDOFF_CONTENT_MAX_LAG_DAYS from Step 2A (not age<=7).
    """
    try:
        age = int(age_days)
    except (TypeError, ValueError):
        return "background"
    try:
        mod = _load_handoff_freshness_mod()
        today_max = int(mod.HANDOFF_CONTENT_MAX_LAG_DAYS)
    except Exception:
        today_max = 1
    if age <= today_max:
        return "today"
    if age <= MAX_BRIEF_EVENT_AGE_DAYS:
        return "recent"
    return "background"


def filter_packets_by_event_class(packets, allowed):
    allowed_set = set(allowed)
    out = []
    for packet in packets or []:
        cls = packet.get("eventClass") or classify_brief_event_class(packet.get("ageDays"))
        if cls in allowed_set:
            out.append(packet)
    return out


def _first_fact_claim(evaluation):
    impact = evaluation.get("impact") if isinstance(evaluation, dict) else None
    status = impact.get("evidenceStatus") if isinstance(impact, dict) else None
    facts = status.get("FACT") if isinstance(status, dict) else None
    if isinstance(facts, list):
        for row in facts:
            if isinstance(row, dict):
                claim = str(row.get("claim") or "").strip()
                if claim:
                    return claim, str(row.get("source") or "").strip()
            else:
                claim = str(row or "").strip()
                if claim:
                    return claim, ""
    refs = evaluation.get("evidenceRefs") if isinstance(evaluation, dict) else None
    if isinstance(refs, list):
        for row in refs:
            if not isinstance(row, dict):
                continue
            if str(row.get("class") or "").upper() != "FACT":
                continue
            claim = str(row.get("claim") or "").strip()
            if claim:
                return claim, str(row.get("source") or "").strip()
    return "", ""


def _what_changed_from(evaluation, event):
    for source in (evaluation, event):
        if not isinstance(source, dict):
            continue
        block = source.get("whatChanged")
        if isinstance(block, dict) and block:
            return block
    return {}


def _claim_texts(rows):
    out = []
    for row in rows or []:
        if isinstance(row, dict):
            claim = str(row.get("claim") or "").strip()
        else:
            claim = str(row or "").strip()
        if claim:
            out.append(claim)
    return out


def _event_region(event, news_rows, source):
    """
    P2-053/P2-064: Taiwan region from event identity markers — not eventType alone.
    News-row Taiwan impact on a Global CB event must not flip region to Taiwan.
    """
    packet = {
        "eventId": event.get("eventId") if isinstance(event, dict) else "",
        "subject": event.get("subject") if isinstance(event, dict) else "",
        "eventType": event.get("eventType") if isinstance(event, dict) else "",
        "what": event.get("what") if isinstance(event, dict) else "",
        "source": source,
        "url": "",
    }
    identity_blob = taiwan_identity_blob(packet, extra_rows=None)
    full_blob = taiwan_identity_blob(packet, extra_rows=news_rows)

    # P2-064: Fed / BOJ / ECB / BoE identity stays Global.
    if has_global_macro_institution(identity_blob):
        return "global"

    # Taiwan on event identity (subject / eventId / type) → Taiwan.
    if has_taiwan_marker(identity_blob):
        return "taiwan"

    # Misclassified TW market events: news-row marker only with real TW substance.
    # Casual "Taiwan stocks react" lines on global stories stay Global.
    if has_taiwan_marker(full_blob) and has_taiwan_market_substance(full_blob):
        return "taiwan"
    return "global"


def _collect_event_packets(root, brief_date):
    """Read-only handoff packets. No relevance gate and no Brief-size cap."""
    payload = load_handoff_payload(root)
    if not payload:
        return []
    events = [row for row in (payload.get("events") or []) if isinstance(row, dict)]
    evaluations = [row for row in (payload.get("evaluations") or []) if isinstance(row, dict)]
    news = [row for row in (payload.get("news") or []) if isinstance(row, dict)]
    events_by_id = {}
    for row in events:
        eid = str(row.get("eventId") or "").strip()
        if eid:
            events_by_id[eid] = row
    news_by_id = {}
    for row in news:
        for key in (row.get("id"), row.get("url")):
            nid = str(key or "").strip()
            if nid:
                news_by_id[nid] = row

    packets = []
    for evaluation in evaluations:
        event_ref = str(evaluation.get("eventRef") or "").strip()
        if not event_ref:
            continue
        event = events_by_id.get(event_ref)
        if not event:
            continue
        when = parse_event_date(event.get("when"))
        if when is None:
            continue
        # Future events must not appear as Yesterday / historical Brief events.
        if when > brief_date:
            continue
        age = event_age_days(when, brief_date)
        if age is None or age > MAX_BRIEF_EVENT_AGE_DAYS:
            # Stale vs Brief date: do not hard-insert old fixture/events as current news.
            continue
        try:
            importance = int(evaluation.get("importance"))
        except (TypeError, ValueError):
            continue
        relevance = str(evaluation.get("relevance") or "").strip()

        # P2-058: Market Brief requires corroborated|verified.
        # discoveryOnly is NOT relaxed — unverified discovery-only still blocked.
        # Legacy rows: missing evidenceConfidence + not discoveryOnly → treat as verified
        # (pre-P2-058 official/fixed handoffs). mixed_or_official → verified.
        conf_raw = evaluation.get("evidenceConfidence")
        conf = str(conf_raw or "").strip()
        if conf == "mixed_or_official":
            conf = "verified"
        if not conf:
            if evaluation.get("discoveryOnly") is True:
                conf = "unverified"
            else:
                # Infer from news refs when flag/confidence absent on older handoffs.
                news_refs = event.get("newsRefs") or []
                discovery_hits = 0
                official_hits = 0
                for ref in news_refs:
                    item = news_by_id.get(str(ref).strip())
                    if not isinstance(item, dict):
                        continue
                    if str(item.get("provenance") or "").strip() == "discovery" or str(
                        item.get("sourceId") or ""
                    ).strip() == "web-discovery-daily":
                        discovery_hits += 1
                    else:
                        official_hits += 1
                if discovery_hits and not official_hits:
                    conf = "unverified"
                else:
                    conf = "verified"
        if conf not in ("corroborated", "verified"):
            continue

        news_rows = []
        for ref in event.get("newsRefs") or []:
            item = news_by_id.get(str(ref).strip())
            if item:
                news_rows.append(item)
        fact_claim, fact_source = _first_fact_claim(evaluation)
        subject = str(event.get("subject") or "").strip()
        what = str(event.get("what") or "").strip()
        event_type = str(event.get("eventType") or "").strip()
        what_changed = _what_changed_from(evaluation, event)
        wc_summary = str(what_changed.get("summary") or "").strip()
        # Prefer structured understanding over subject:other.
        if subject and event_type and wc_summary:
            fact_title = f"{subject}｜{event_type}｜{wc_summary}"
        elif subject and event_type and what and what.lower() not in ("other", "unknown"):
            fact_title = f"{subject}｜{event_type}｜{what}"
        elif fact_claim:
            fact_title = fact_claim
            if subject and event_type and fact_claim == what:
                fact_title = f"{subject}｜{event_type}｜{fact_claim}"
        elif subject and what:
            fact_title = f"{subject}：{what}"
            if event_type:
                fact_title = f"{fact_title}（{event_type}）"
        else:
            continue

        why = str(evaluation.get("relevanceBasis") or "").strip()
        if not why:
            impact = evaluation.get("impact") if isinstance(evaluation.get("impact"), dict) else {}
            target = str(impact.get("target") or "").strip()
            direction = str(impact.get("direction") or "").strip()
            strength = str(impact.get("strength") or "").strip()
            bits = [bit for bit in (target, direction, strength) if bit]
            why = "／".join(bits)
        if not why:
            continue

        source = fact_source
        if not source and news_rows:
            source = str(news_rows[0].get("source") or "").strip()
        if not source:
            source = "Event"
        # Production must not promote Acceptance Fixture rows as live news.
        if source.strip().lower() == "acceptance fixture":
            continue

        url = ""
        published_time = ""
        news_title = ""
        news_summary = ""
        source_labels = []
        if news_rows:
            # Official / fixed source priority for display identity.
            preferred = None
            for row in news_rows:
                prov = str(row.get("provenance") or "").strip()
                sid = str(row.get("sourceId") or "").strip()
                if prov != "discovery" and sid != "web-discovery-daily":
                    preferred = row
                    break
            chosen = preferred or news_rows[0]
            url = str(chosen.get("url") or "").strip()
            published_time = str(chosen.get("publishedTime") or "").strip()
            news_title = str(chosen.get("title") or "").strip()
            news_summary = str(chosen.get("summary") or "").strip()
            if preferred is not None:
                source = str(preferred.get("source") or source).strip() or source
            for row in news_rows:
                label = str(row.get("source") or "").strip()
                if label and label not in source_labels:
                    source_labels.append(label)

        # Candidate eligibility is intentionally ignored — Event ≠ Candidate.
        # P2-MB-F01: eventClass from age vs content window (not MAX_BRIEF_EVENT_AGE_DAYS).
        packets.append({
            "eventId": event_ref,
            "when": when,
            "ageDays": age,
            "eventClass": classify_brief_event_class(age, brief_date),
            "subject": subject,
            "what": what,
            "eventType": event_type,
            "whatChanged": what_changed,
            "importance": importance,
            "relevance": relevance,
            "why": why,
            "factTitle": fact_title,
            "newsTitle": news_title or None,
            "newsSummary": news_summary or None,
            "source": source,
            "sourceLabels": source_labels[:6],
            "url": url or None,
            "publishedTime": published_time or None,
            "region": _event_region(event, news_rows, source),
            "impact": evaluation.get("impact") if isinstance(evaluation.get("impact"), dict) else {},
            "factClaims": _claim_texts(what_changed.get("FACT")),
            "discoveryOnly": bool(evaluation.get("discoveryOnly") is True),
            "evidenceConfidence": conf,
        })
    return packets


def collect_market_section_events(root, brief_date, region=None):
    """Global / Taiwan market-news packets. Importance-ranked; no personal-relevance gate."""
    packets = []
    for packet in _collect_event_packets(root, brief_date):
        if not market_event_eligible(packet):
            continue
        if region is not None and packet.get("region") != region:
            continue
        packets.append(packet)
    # P2-091: Taiwan Brief — drop low-value admin MOPS Other; do not pad to 3–5.
    # Unverified discovery-only never reaches this list (_collect_event_packets gate).
    if region == "taiwan":
        packets = [p for p in packets if not is_low_value_taiwan_admin_filing(p)]
        # P2-105: drop Corporate Action+UNKNOWN / opaque Who-What land filings.
        packets = [p for p in packets if not is_low_information_taiwan_item(p)]
        packets = [p for p in packets if not is_low_quality_other_market_item(p)]
        packets.sort(key=_unified_market_importance_sort_key)
        packets = _dedup_packets_by_event_id(packets)
        return packets[:MAX_MARKET_SECTION_EVENTS]
    if region == "global":
        # P2-105: unified market-importance ranking + light topic diversity (post evidence gate).
        packets = [p for p in packets if not is_low_quality_other_market_item(p)]
        packets = [p for p in packets if not _is_corporate_action_unknown(p)]
        packets.sort(key=_unified_market_importance_sort_key)
        packets = _dedup_packets_by_event_id(packets)
        return _apply_light_topic_diversity(packets, MAX_MARKET_SECTION_EVENTS)
    packets = [p for p in packets if not is_low_quality_other_market_item(p)]
    packets = [p for p in packets if not _is_corporate_action_unknown(p)]
    packets.sort(key=_unified_market_importance_sort_key)
    packets = _dedup_packets_by_event_id(packets)
    return packets[:MAX_MARKET_SECTION_EVENTS]


def collect_today_candidate_events(root, brief_date):
    """Today personal-attention packets. Research-card relevance still filters here.

    P2-MB-F01 Step 2C: only today-class events may enter「今日值得注意」.
    MAX_BRIEF_EVENT_AGE_DAYS / ELEVATE_EVENT_MAX_AGE_DAYS must not invent today.
    """
    packets = []
    for packet in _collect_event_packets(root, brief_date):
        # Today unchanged vs P2-048: discovery-only never enters Today layer.
        if packet.get("discoveryOnly") is True:
            continue
        if not section_event_eligible(packet):
            continue
        cls = packet.get("eventClass") or classify_brief_event_class(packet.get("ageDays"), brief_date)
        if cls != "today":
            continue
        packets.append(packet)
    packets.sort(key=lambda row: (
        -_event_rank_score(row),
        -int(row.get("importance") or 0),
        row.get("when") or "",
        row.get("eventId") or "",
    ))
    packets = _dedup_packets_by_event_id(packets)
    return packets[:MAX_TODAY_THINGS]


def collect_evaluated_events(root, brief_date):
    """Backward-compatible Today/personal candidates (not Global/Taiwan market layer)."""
    packets = []
    for packet in _collect_event_packets(root, brief_date):
        if packet.get("discoveryOnly") is True:
            continue
        if not section_event_eligible(packet):
            continue
        packets.append(packet)
    packets.sort(key=lambda row: (
        -_event_rank_score(row),
        -int(row.get("importance") or 0),
        row.get("when") or "",
        row.get("eventId") or "",
    ))
    packets = _dedup_packets_by_event_id(packets)
    return packets[:MAX_BRIEF_EVENTS]


def _dedup_packets_by_event_id(packets):
    """Keep first occurrence of each eventId (caller should sort first when order matters)."""
    seen = set()
    out = []
    for packet in packets:
        eid = str(packet.get("eventId") or "").strip()
        if not eid or eid in seen:
            continue
        seen.add(eid)
        out.append(packet)
    return out


def _executive_type_weight(packet):
    """P2-097: macro / market-moving types outrank generic company noise."""
    event_type = str(packet.get("eventType") or "").strip()
    if is_significant_macro_rates_event(packet):
        return 3
    if (
        event_type.startswith("Macro /")
        or event_type.startswith("AI /")
        or event_type.startswith("Semiconductor /")
    ):
        return 2
    return 1


def _executive_significance_weight(packet):
    if not is_significant_macro_rates_event(packet):
        return 1
    title = str(packet.get("newsTitle") or "").lower()
    if "fomc statement" in title or "issues fomc" in title:
        return 3
    source = str(packet.get("source") or "").lower()
    if "federal reserve press" in source:
        return 2
    return 1


def _executive_sort_key(packet):
    """Legacy Exec sort (P2-097). P2-105 market sections / Exec use _unified_market_importance_sort_key."""
    importance = int(packet.get("importance") or 0)
    age = int(packet.get("ageDays") if packet.get("ageDays") is not None else 99)
    return (
        -importance,
        age,
        -_executive_type_weight(packet),
        -_executive_significance_weight(packet),
        str(packet.get("eventId") or ""),
    )


def _is_unknown_subject(packet):
    subject = str(packet.get("subject") or "").strip().upper()
    return (not subject) or subject == "UNKNOWN"


def _is_corporate_action_unknown(packet):
    """Corporate Action + UNKNOWN subject — must not dominate via raw importance=5."""
    event_type = str(packet.get("eventType") or "").strip()
    if event_type != "Corporate Action":
        return False
    return _is_unknown_subject(packet)


def _market_topic_blob(packet):
    return " ".join([
        str(packet.get("eventType") or ""),
        str(packet.get("subject") or ""),
        str(packet.get("newsTitle") or ""),
        str(packet.get("what") or ""),
        str(packet.get("factTitle") or ""),
        str(packet.get("eventId") or ""),
        str(packet.get("source") or ""),
    ]).lower()


def _market_topic_bucket(packet):
    """
    P2-105 light topic labels for Global diversity only.
    Not a hard quota; does not invent categories beyond existing event text.
    """
    blob = _market_topic_blob(packet)
    event_type = str(packet.get("eventType") or "").strip().lower()
    if (
        "us-china" in blob
        or ("trump" in blob and "xi" in blob)
        or "geopolit" in blob
        or "tariff" in blob
        or "中美" in blob
        or "川習" in blob
    ):
        return "us_china_geo"
    if (
        is_significant_macro_rates_event(packet)
        or event_type.startswith("macro / rates")
        or any(m in blob for m in ("fomc", "federal reserve", "聯準會", "殖利率", "fed "))
    ):
        return "rates_fed"
    if any(m in blob for m in ("ecb", "boj", "boe", "central bank", "央行")):
        return "central_banks"
    if (
        event_type.startswith("macro / oil")
        or any(m in blob for m in ("oil", "wti", "brent", "crude", "原油", "石油", "能源"))
    ):
        return "oil_energy"
    if (
        event_type.startswith("ai /")
        or event_type.startswith("semiconductor")
        or any(m in blob for m in ("nvidia", "tsmc", "台積", "hbm", "ai server", "半導體", "輝達"))
    ):
        return "ai_semi"
    if any(m in blob for m in ("s&p", "nasdaq", "dow", "spx", "美股", "wall street")):
        return "us_market"
    if (
        event_type.startswith("taiwan / institutional")
        or any(m in blob for m in ("外資", "三大法人", "foreign investor", "institutional flow"))
    ):
        return "taiwan_flows"
    if event_type == "corporate action" or "major corporate" in blob:
        return "major_corporate"
    if event_type.startswith("macro /"):
        return "macro_other"
    return "other"


def _market_scope_weight(packet):
    """How broad the market impact is — not personal/research relevance."""
    if _is_corporate_action_unknown(packet):
        return 0
    bucket = _market_topic_bucket(packet)
    scope = {
        "rates_fed": 6,
        "us_china_geo": 6,
        "central_banks": 5,
        "oil_energy": 5,
        "ai_semi": 5,
        "us_market": 4,
        "taiwan_flows": 4,
        "macro_other": 4,
        "major_corporate": 2,
        "other": 1,
    }.get(bucket, 1)
    if is_significant_macro_rates_event(packet):
        scope = max(scope, 6)
    theme = _taiwan_brief_theme_weight(packet)
    if theme >= 5:
        scope = max(scope, 5)
    elif theme >= 3:
        scope = max(scope, 4)
    return scope


def _who_what_why_weight(packet):
    """Scannable market-news completeness: Who / What / Why (0–3)."""
    score = 0
    if not _is_unknown_subject(packet):
        score += 1
    what = str(packet.get("newsTitle") or packet.get("what") or packet.get("factTitle") or "").strip()
    if what and not _is_generic_what(what):
        score += 1
    why = str(packet.get("why") or "").strip()
    if why:
        score += 1
    return score


def _ranking_importance(packet):
    """
    Effective importance for unified ranking only.
    Does not mutate packet / evaluation / evidenceConfidence.
    Corporate Action + UNKNOWN must not keep raw importance=5 dominance.
    """
    try:
        importance = int(packet.get("importance") or 0)
    except (TypeError, ValueError):
        importance = 0
    if _is_corporate_action_unknown(packet):
        return min(importance, 2)
    return importance


def _unified_market_importance_sort_key(packet):
    """
    P2-105: shared market-importance ranking for Global / Taiwan / Executive.
    No Today / personal / research / position relevance.
    """
    conf = str(packet.get("evidenceConfidence") or "").strip()
    if conf == "mixed_or_official":
        conf = "verified"
    conf_w = 2 if conf in ("corroborated", "verified") else 0
    age = int(packet.get("ageDays") if packet.get("ageDays") is not None else 99)
    return (
        1 if _is_corporate_action_unknown(packet) else 0,
        -_market_scope_weight(packet),
        -conf_w,
        1 if _is_unknown_subject(packet) else 0,
        -_who_what_why_weight(packet),
        -_ranking_importance(packet),
        -_taiwan_brief_theme_weight(packet),
        age,
        -_executive_type_weight(packet),
        -_executive_significance_weight(packet),
        str(packet.get("eventId") or ""),
    )


def _apply_light_topic_diversity(packets, limit=None, max_per_topic=2):
    """
    P2-105 soft topic diversity after evidence gate + market ranking.
    Never inserts a weaker packet ahead of a clearly stronger one solely for diversity:
    only defer excess same-topic items when a near-importance alternative exists.
    Does not lower evidence / promotion gates.
    """
    limit = MAX_MARKET_SECTION_EVENTS if limit is None else int(limit)
    rows = list(packets or [])
    if len(rows) <= limit:
        return rows
    selected = []
    deferred = []
    counts = {}
    remaining = list(rows)
    while remaining and len(selected) < limit:
        packet = remaining.pop(0)
        topic = _market_topic_bucket(packet)
        used = int(counts.get(topic) or 0)
        if used < max_per_topic:
            selected.append(packet)
            counts[topic] = used + 1
            continue
        alt = None
        alt_idx = None
        try:
            base_imp = int(packet.get("importance") or 0)
        except (TypeError, ValueError):
            base_imp = 0
        for idx, candidate in enumerate(remaining):
            if _market_topic_bucket(candidate) == topic:
                continue
            try:
                cand_imp = int(candidate.get("importance") or 0)
            except (TypeError, ValueError):
                cand_imp = 0
            if abs(cand_imp - base_imp) <= 1:
                alt = candidate
                alt_idx = idx
                break
        if alt is not None:
            deferred.append(packet)
            remaining.pop(alt_idx)
            selected.append(alt)
            alt_topic = _market_topic_bucket(alt)
            counts[alt_topic] = int(counts.get(alt_topic) or 0) + 1
        else:
            selected.append(packet)
            counts[topic] = used + 1
    for packet in deferred + remaining:
        if len(selected) >= limit:
            break
        selected.append(packet)
    return selected[:limit]


def is_low_information_taiwan_item(packet):
    """
    P2-105: Taiwan Brief — exclude items that cannot form basic Who / What market news,
    especially Corporate Action + UNKNOWN and opaque land/asset filings.
    Does not change evidenceConfidence / promotion.
    """
    if _is_corporate_action_unknown(packet):
        return True
    blob = taiwan_identity_blob(packet)
    opaque_asset = any(
        marker in blob
        for marker in (
            "取得不動產", "取得資產", "買土地", "地號", "機電工程承攬",
            "不動產標的", "土地之",
            # Mis-typed MOPS admin / capital actions with UNKNOWN who
            "現金增資", "停止公開發行", "認股基準", "催繳公告",
            "有價證券自民國", "股票面額", "更名",
            "注意交易資訊", "達公布注意交易", "以利投資人區別瞭解",
            "corporate-filing",
        )
    )
    # Misclassified Semiconductor land filings: opaque + UNKNOWN who → drop even if
    # eventType theme weight would otherwise keep them.
    if opaque_asset and _is_unknown_subject(packet):
        return True
    theme_w = _taiwan_brief_theme_weight(packet)
    title = str(packet.get("newsTitle") or "").strip()
    if theme_w >= 3 and title and not _is_generic_what(title) and not opaque_asset:
        return False
    who_ok = not _is_unknown_subject(packet)
    what_ok = bool(title) and not _is_generic_what(title)
    why_ok = bool(str(packet.get("why") or "").strip())
    if not who_ok and not what_ok:
        return True
    if not who_ok and not why_ok and theme_w < 3:
        return True
    return False


def is_low_quality_other_market_item(packet):
    """
    P2-105: shared Global/Taiwan quality — generic Other / empty type with weak identity
    must not fill market seats (or Exec via section finals).
    Mirrors prior Exec narrative_worthy Other gate at the shared market layer.
    """
    event_type = str(packet.get("eventType") or "").strip()
    try:
        importance = int(packet.get("importance") or 0)
    except (TypeError, ValueError):
        importance = 0
    if event_type not in ("", "Other"):
        return False
    if importance >= 4 and not _is_unknown_subject(packet):
        return False
    if importance < 4:
        return True
    return _is_unknown_subject(packet)


def _evidence_aware_market_sort_key(packet):
    """
    P2-077/P2-081: Market Brief ranking within the existing section cap.
    Prefer corroborated/verified packets with concrete subjects so Fixed
    UNKNOWN corporate filings do not crowd out same-claim Discovery landings.
    Does not change evidenceConfidence thresholds or promotion rules.
    """
    conf = str(packet.get("evidenceConfidence") or "").strip()
    if conf == "mixed_or_official":
        conf = "verified"
    conf_w = 2 if conf in ("corroborated", "verified") else 0
    subject = str(packet.get("subject") or "").strip().upper()
    unknown_penalty = 1 if (not subject or subject == "UNKNOWN") else 0
    importance = int(packet.get("importance") or 0)
    age = int(packet.get("ageDays") if packet.get("ageDays") is not None else 99)
    return (
        -conf_w,
        unknown_penalty,
        -importance,
        age,
        -_executive_type_weight(packet),
        -_executive_significance_weight(packet),
        str(packet.get("eventId") or ""),
    )


def _taiwan_brief_theme_weight(packet):
    """P2-091: Taiwan market-importance theme score for Brief ranking only."""
    blob = taiwan_identity_blob(packet)
    event_type = str(packet.get("eventType") or "").strip().lower()
    best = 0
    for markers, weight in TAIWAN_BRIEF_PRIORITY_THEMES:
        if any(marker in blob for marker in markers):
            best = max(best, weight)
    if event_type.startswith("taiwan / institutional") or "institutional" in event_type:
        best = max(best, 5)
    if event_type.startswith("semiconductor") or event_type.startswith("ai /"):
        best = max(best, 4)
    if "earnings" in event_type or "revenue" in event_type:
        best = max(best, 3)
    return best


def is_low_value_taiwan_admin_filing(packet):
    """
    P2-091: Taiwan Brief only — exclude importance=1 admin MOPS/Other filings
    that lack Taiwan market-priority themes. Do not use these to pad 3–5 seats.
    Does not change promotion / evidenceConfidence / Global selection.
    """
    try:
        importance = int(packet.get("importance") or 0)
    except (TypeError, ValueError):
        importance = 0
    if importance >= MIN_EVENT_IMPORTANCE:
        return False
    if _taiwan_brief_theme_weight(packet) >= 3:
        return False
    event_type = str(packet.get("eventType") or "").strip()
    subject = str(packet.get("subject") or "").strip().upper()
    blob = taiwan_identity_blob(packet)
    eid = str(packet.get("eventId") or "").lower()
    if importance > 1:
        return False
    if event_type not in ("Other", "Industry", ""):
        return False
    if any(marker in blob or marker in eid for marker in TAIWAN_ADMIN_FILING_MARKERS):
        return True
    # MOPS-sourced Other/UNKNOWN with no priority theme — source alone is not Brief-worthy.
    if subject in ("", "UNKNOWN") and "mops" in blob:
        return True
    return False


def _taiwan_market_sort_key(packet):
    """
    P2-091: Taiwan Brief ranking — evidence strength + Taiwan market themes.
    When no priority theme, identical to _evidence_aware_market_sort_key (P2-081 shared behavior).
    """
    base = _evidence_aware_market_sort_key(packet)
    theme_w = _taiwan_brief_theme_weight(packet)
    if theme_w <= 0:
        return base
    return (-theme_w,) + base


def _dedup_executive_events(packets):
    """Collapse one FOMC / official-rates cluster; keep other events distinct."""
    chosen = {}
    order = []
    for packet in packets:
        key = "fomc-official" if _is_fed_hike_family(packet) else str(
            packet.get("eventId") or ""
        )
        if not key:
            continue
        if key not in chosen:
            chosen[key] = packet
            order.append(key)
            continue
        if _executive_sort_key(packet) < _executive_sort_key(chosen[key]):
            prev = chosen[key]
            merged = dict(packet)
            merged["relatedCopy"] = list(prev.get("relatedCopy") or []) + list(
                packet.get("relatedCopy") or []
            )
            chosen[key] = merged
            continue
        prev = chosen[key]
        prev["relatedCopy"] = list(prev.get("relatedCopy") or []) + list(
            packet.get("relatedCopy") or []
        )
    return [chosen[key] for key in order]


def _is_generic_what(text):
    blob = str(text or "")
    return any(marker in blob for marker in GENERIC_WHAT_MARKERS)


def _event_day_label(value):
    day = parse_event_date(value)
    if not day:
        return ""
    parts = day.split("-")
    if len(parts) != 3:
        return day
    return str(int(parts[1])) + "/" + str(int(parts[2]))


def _as_of_day(item):
    row = item.get("row") if isinstance(item, dict) else {}
    return parse_event_date((row or {}).get("asOf"))


def _hike_fact_from_text(text):
    """Return 25bp / hike / None from already-collected copy."""
    blob = str(text or "")
    if not blob:
        return None
    lowered = blob.lower()
    if "預估" in blob or "即將升息" in blob or "靜待" in blob:
        if not any(token in blob for token in ("宣布升息", "升息1碼", "升息一碼")):
            return None
    confirmed = any(token in blob for token in ("宣布升息", "升息1碼", "升息一碼", "升息 1 碼"))
    confirmed = confirmed or "0.25" in blob or "25bp" in lowered or "25 bp" in lowered
    if confirmed and ("升息" in blob or "rate hike" in lowered):
        return "25bp"
    if "升息" in blob or "rate hike" in lowered:
        return "hike"
    return None


def _extract_target_range(text):
    blob = str(text or "")
    if not blob:
        return None
    patterns = (
        r"目標區間(?:升至|上調至|調整至|調升至)?\s*(\d+\.\d+)\s*%?\s*[～~\-至到]+\s*(\d+\.\d+)\s*%?",
        r"target range[^\d]{0,80}(\d+\.\d+)\s*(?:percent|%)?\s*(?:to|–|-|—)\s*(\d+\.\d+)",
        r"federal funds rate[^\d]{0,80}(\d+\.\d+)\s*(?:percent|%)?\s*(?:to|–|-|—)\s*(\d+\.\d+)",
        r"(\d+\.\d+)\s*%\s*[～~\-至]\s*(\d+\.\d+)\s*%",
    )
    for pattern in patterns:
        match = re.search(pattern, blob, re.I)
        if not match:
            continue
        low, high = match.group(1), match.group(2)
        try:
            if float(high) <= float(low):
                continue
        except ValueError:
            continue
        if "目標" in blob or "target range" in blob.lower() or "federal funds" in blob.lower() or "區間" in blob:
            return low, high
        if pattern.startswith(r"(\d+\.\d+)"):
            continue
        return low, high
    return None


def _is_fed_hike_family(packet):
    if is_significant_macro_rates_event(packet):
        return True
    blob = " ".join([
        str(packet.get("eventId") or ""),
        str(packet.get("subject") or ""),
        str(packet.get("newsTitle") or ""),
        str(packet.get("newsSummary") or ""),
        str(packet.get("source") or ""),
    ]).lower()
    if not any(token in blob or token in (packet.get("newsTitle") or "") for token in (
        "fed", "fomc", "federal", "聯準會",
    )):
        return False
    return _hike_fact_from_text(" ".join(_packet_copy_blobs(packet))) == "25bp"


def _synthesize_fed_facts(packet):
    blobs = _packet_copy_blobs(packet)
    joined = "\n".join(blobs)
    hike = None
    range_pair = None
    first_hike = "2023年以來" in joined or "3年多以來首度升息" in joined or "3年多以來首度" in joined
    ended_easing = "結束3年的降息" in joined or "結束3年" in joined
    for blob in blobs:
        hit = _hike_fact_from_text(blob)
        if hit == "25bp":
            hike = "25bp"
        elif hit == "hike" and hike is None:
            hike = "hike"
        found_range = _extract_target_range(blob)
        if found_range:
            range_pair = found_range
    if not range_pair:
        range_pair = _extract_target_range(joined)
    return {
        "hike": hike,
        "range": range_pair,
        "first_hike": first_hike,
        "ended_easing": ended_easing,
    }


def _packet_copy_blobs(packet):
    blobs = [
        str(packet.get("newsTitle") or ""),
        str(packet.get("newsSummary") or ""),
        str(packet.get("what") or ""),
    ]
    for claim in packet.get("factClaims") or []:
        blobs.append(str(claim))
    for extra in packet.get("relatedCopy") or []:
        blobs.append(str(extra))
    return [blob for blob in blobs if blob.strip()]


def _attach_related_copy(packet, news_rows):
    """Same-day official + CNA Fed hike copy, merged into one Executive event."""
    if not _is_fed_hike_family(packet) and not is_significant_macro_rates_event(packet):
        return []
    when = parse_event_date(packet.get("when"))
    found = []
    seen = set()
    for row in news_rows or []:
        if not isinstance(row, dict):
            continue
        pub = parse_event_date(row.get("publishedTime"))
        if when and pub and pub != when:
            continue
        blob = " ".join([
            str(row.get("title") or ""),
            str(row.get("summary") or ""),
        ]).strip()
        if not blob or blob in seen:
            continue
        identity = blob.lower()
        if not any(token in identity or token in blob for token in (
            "fed", "fomc", "federal reserve", "聯準會",
        )):
            continue
        official = "fomc statement" in identity or "federal reserve press" in str(row.get("source") or "").lower()
        if official or _hike_fact_from_text(blob) == "25bp" or _extract_target_range(blob):
            seen.add(blob)
            found.append(blob)
    return found


def executive_narrative_worthy(packet):
    """
    P2-097: Executive keeps real market-important events.
    Subject UNKNOWN is allowed when a concrete newsTitle exists — do not require
    research/personal subject identity. Still reject generic Other padding.
    """
    if is_significant_macro_rates_event(packet):
        return True
    if not market_event_eligible(packet):
        return False
    event_type = str(packet.get("eventType") or "").strip()
    try:
        importance = int(packet.get("importance") or 0)
    except (TypeError, ValueError):
        importance = 0
    if event_type in ("", "Other") and importance < 4:
        return False
    title = str(packet.get("newsTitle") or "").strip()
    subject = str(packet.get("subject") or "").strip()
    # Need a concrete title or a known subject — not blank UNKNOWN-only filler.
    if not title and (not subject or subject.upper() == "UNKNOWN"):
        return False
    wc = ""
    changed = packet.get("whatChanged")
    if isinstance(changed, dict):
        wc = str(changed.get("summary") or "").strip()
    if not title and _is_generic_what(wc):
        return False
    return True


def executive_what_happened(packet, brief_date=None):
    """newsTitle / explicit FACT → whatChanged → UNKNOWN. Synthesize same-event sources."""
    _ = brief_date
    day = _event_day_label(packet.get("when") or packet.get("publishedTime"))
    title = str(packet.get("newsTitle") or "").strip()
    official = "fomc statement" in title.lower() or "issues fomc" in title.lower()
    fed_event = is_significant_macro_rates_event(packet) or official or _is_fed_hike_family(packet)
    if fed_event:
        facts = _synthesize_fed_facts(packet)
        head = "Fed"
        if day:
            head += " " + day
        parts = []
        if facts.get("hike") == "25bp":
            parts.append(head + " 升息 25bp")
        elif facts.get("hike") == "hike":
            parts.append(head + " 升息")
        else:
            parts.append(head + " 發布 FOMC statement")
        if facts.get("range"):
            low, high = facts["range"]
            parts.append("聯邦基金利率目標區間升至 " + low + "%～" + high + "%")
        elif facts.get("first_hike"):
            parts.append("為 2023 年以來首度調升利率")
        return "，".join(parts)
    facts = [str(row).strip() for row in (packet.get("factClaims") or []) if str(row).strip()]
    concrete_facts = [row for row in facts if not _is_generic_what(row) and not row.startswith("新聞提及：")]
    if title and not _is_generic_what(title):
        return _one_sentence(title, 110)
    if concrete_facts:
        return _one_sentence(concrete_facts[0], 110)
    changed = packet.get("whatChanged") if isinstance(packet.get("whatChanged"), dict) else {}
    summary = str(changed.get("summary") or packet.get("what") or "").strip()
    if summary and not _is_generic_what(summary):
        return _one_sentence(summary, 110)
    return None


def executive_why_important(packet, by_id):
    """Event-specific market meaning. Do not reuse one generic sentence across events."""
    by_id = by_id or {}
    pic = market_picture(by_id)
    event_day = parse_event_date(packet.get("when"))
    event_type = str(packet.get("eventType") or "").strip()
    if is_significant_macro_rates_event(packet) or event_type == "Macro / Rates" or _is_fed_hike_family(packet):
        bits = []
        us10y = by_id.get("US10Y")
        if us10y and is_valued((us10y.get("row") if isinstance(us10y, dict) else {}) or {}):
            row = us10y.get("row") or {}
            level = fmt_number(row.get("value"), row.get("unit") or "percent")
            as_of = _as_of_day(us10y)
            stamp = _event_day_label(as_of) if as_of else ""
            piece = "US10Y 約 " + (level or "未知")
            if stamp:
                piece += "（" + stamp
                if event_day and as_of and as_of < event_day:
                    piece += "，會議前"
                piece += "）"
            bits.append(piece)
        dji = by_id.get("DJI")
        nasdaq = by_id.get("Nasdaq")
        sox = by_id.get("SOX")
        equity_bits = []
        for item, name in ((dji, "道瓊"), (nasdaq, "Nasdaq"), (sox, "SOX")):
            if not item or not is_valued((item.get("row") if isinstance(item, dict) else {}) or {}):
                continue
            as_of = _as_of_day(item)
            direction = _direction_label(change_direction(item))
            stamp = _event_day_label(as_of) if as_of else ""
            piece = name + " " + direction
            if stamp:
                piece += "（" + stamp + "）"
            equity_bits.append(piece)
        if equity_bits:
            bits.append("、".join(equity_bits))
        if not bits:
            return "屬利率政策與風險資產定價的重要市場背景；目前市場價格 Evidence 不足"
        bits.append("以上是目前可見的價格位置，不是政策已被完整定價的因果")
        return "；".join(bits)
    if event_type.startswith("AI /") or event_type.startswith("Semiconductor /"):
        sox_d = pic.get("sox_d") or "unknown"
        nq_d = pic.get("nq_d") or "unknown"
        return (
            "屬半導體／AI 供應鏈的重要產業新聞；"
            "SOX " + _direction_label(sox_d) + "、Nasdaq " + _direction_label(nq_d)
            + "，只能當成風險偏好觀察"
        )
    # P2-101: shared finance why (Oil / Fed-adjacent Discovery / Taiwan etc.)
    return _reader_finance_why(packet, meaning=None)


def executive_unknown_line(packet, what):
    """P2-101: Unknown only for missing facts — do not wrap a known event as UNKNOWN."""
    return _bare_unknown(_reader_unknown_note(packet, what=what))


def collect_executive_events(root, brief_date, section_packets=None):
    """
    P2-105: Executive = Top ≤3 from Global final ∪ Taiwan final only.
    Same market-importance ranking; no Today / personal / research / position relevance.
    Does not re-scan raw research-candidates-handoff into a separate Exec-only pool.
    When section_packets is omitted (tests / callers), derive finals via market collectors.
    No padding to 3.

    P2-MB-F01 Step 2C: Executive 今日主槽 only from today-class section finals.
    Recent/background may remain in Global/Taiwan but must not fill Exec as「今日新」.
    """
    if section_packets is None:
        section_packets = list(
            collect_market_section_events(root, brief_date, region="global")
        ) + list(
            collect_market_section_events(root, brief_date, region="taiwan")
        )
    payload = load_handoff_payload(root)
    news_rows = (
        [row for row in (payload.get("news") or []) if isinstance(row, dict)]
        if payload else []
    )
    packets = []
    seen = set()
    for packet in section_packets:
        eid = str(packet.get("eventId") or "").strip()
        if not eid or eid in seen:
            continue
        # Safety: Corporate Action + UNKNOWN must not re-enter Exec via any path.
        if _is_corporate_action_unknown(packet):
            continue
        if is_low_information_taiwan_item(packet) and packet.get("region") == "taiwan":
            continue
        cls = packet.get("eventClass") or classify_brief_event_class(
            packet.get("ageDays"), brief_date
        )
        if cls != "today":
            continue
        seen.add(eid)
        row = dict(packet)
        row["eventClass"] = cls
        row["relatedCopy"] = _attach_related_copy(row, news_rows)
        packets.append(row)
    packets = _dedup_executive_events(packets)
    packets.sort(key=_unified_market_importance_sort_key)
    return packets[:MAX_EXEC_SIGNALS]


def _event_rank_score(packet):
    """Investment relevance × evidence strength × freshness for Brief selection."""
    importance = int(packet.get("importance") or 0)
    relevance = str(packet.get("relevance") or "").strip().lower()
    rel_w = 3 if "high" in relevance else (2 if "medium" in relevance else 1)
    age = int(packet.get("ageDays") if packet.get("ageDays") is not None else 99)
    fresh_w = 3 if age <= 1 else (2 if age <= 3 else 1)
    return importance * rel_w * fresh_w


def _reportage_fact(claim):
    """Downgrade outcome-sounding claims to reportage FACT (media said X)."""
    text = str(claim or "").strip()
    if not text:
        return None
    lower = text.lower()
    outcome_markers = (
        "已經", "已確認", "營收", "訂單", "成長", "需求增加", "confirm", "confirmed",
        "revenue", "order", "grew", "growth",
    )
    if any(marker in text or marker in lower for marker in outcome_markers):
        return f"該報導提及／主張：{text}（屬報導內容，非已驗證商業結果）"
    if text.startswith("報導") or text.startswith("該報導") or "新聞提及" in text:
        return text
    return f"該報導提及：{text}"


def _event_blob(packet):
    return " ".join([
        str(packet.get("subject") or ""),
        str(packet.get("eventType") or ""),
        str(packet.get("what") or ""),
        str(packet.get("newsTitle") or ""),
        str(packet.get("factTitle") or ""),
        str(packet.get("why") or ""),
    ]).lower()


def classify_event_evidence_profile(packet):
    """Pick Evidence instruments relevant to this event (not the full market dump)."""
    blob = _event_blob(packet)
    oil_markers = ("oil", "wti", "brent", "crude", "石油", "原油", "能源")
    rates_markers = ("fed", "fomc", "rate", "rates", "yield", "利率", "聯準會", "殖利率", "macro / rates")
    ai_markers = (
        "nvidia", "asic", "ai / server", "ai server", "semiconductor", "hbm",
        "gpu", "冷卻", "散熱", "server", "半導體", "輝達",
    )
    if any(m in blob for m in oil_markers):
        return "oil", ["WTI", "Brent", "US10Y", "SPX", "Nasdaq"]
    if any(m in blob for m in rates_markers):
        # US2Y not in catalog — omit rather than invent.
        return "rates", ["US10Y", "US30Y", "Nasdaq", "SOX", "VIX"]
    if any(m in blob for m in ai_markers):
        return "ai_semi", ["SOX", "Nasdaq", "SPX", "US10Y", "TAIEX", "TW_FOREIGN_NET"]
    return "default", ["SOX", "Nasdaq", "US10Y", "TAIEX"]


def _direction_label(direction):
    return {
        "up": "上升",
        "down": "回落",
        "flat": "持平",
        "unknown": "方向 UNKNOWN",
    }.get(direction, "方向 UNKNOWN")


def _evidence_snippet(item):
    """Short FACT-ready snippet for one instrument."""
    row = item.get("row") if isinstance(item, dict) else None
    if not isinstance(row, dict):
        return None
    instrument = item.get("instrument") or row.get("instrument")
    number = fmt_number(row.get("value"), row.get("unit") or "index")
    if number is None:
        return None
    direction = change_direction(item)
    change = item_change_dod(item)
    label = _direction_label(direction)
    bit = f"{instrument}={number}"
    if change is not None:
        bit += f"（changeDoD={change}；{label}）"
    elif label != "方向 UNKNOWN":
        bit += f"（{label}）"
    return bit


def build_event_evidence_meaning(packet, by_id=None):
    """Event-conditioned Evidence meaning: support / divergence / constraint (INFERENCE only)."""
    by_id = by_id or {}
    profile, wanted = classify_event_evidence_profile(packet)
    hits = []
    for instrument in wanted:
        item = by_id.get(instrument)
        if item and is_valued(item.get("row") or {}):
            hits.append(item)
    relevant = []
    dirs = {}
    for item in hits[:6]:
        snippet = _evidence_snippet(item)
        if not snippet:
            continue
        instrument = item.get("instrument")
        direction = change_direction(item)
        dirs[instrument] = direction
        relevant.append({
            "instrument": instrument,
            "fact": snippet,
            "direction": direction,
        })

    sox_up = dirs.get("SOX") == "up"
    nasdaq_up = dirs.get("Nasdaq") == "up"
    spx_up = dirs.get("SPX") == "up"
    taiex_down = dirs.get("TAIEX") == "down"
    taiex_up = dirs.get("TAIEX") == "up"
    rates_up = dirs.get("US10Y") == "up" or dirs.get("US30Y") == "up"
    equity_up = sox_up or nasdaq_up or spx_up

    relationship = "insufficient"
    inference = "相關 Market Evidence 不足，無法形成 event-conditioned 關係解讀。"
    if profile == "ai_semi" or profile == "default":
        # Priority: divergence > same-direction support > rate constraint > soft support.
        if equity_up and taiex_down:
            relationship = "divergence"
            inference = (
                "全球 semiconductor / AI risk appetite（SOX／Nasdaq）與台股短期價格表現出現分歧；"
                "不得直接推論台股基本面已轉弱。"
            )
        elif equity_up and taiex_up:
            relationship = "support"
            inference = (
                "SOX／Nasdaq 等價格表現與 AI / semiconductor demand narrative 暫時同向；"
                "此為價格與敘事一致性觀察，非基本面確認。"
            )
        elif equity_up and rates_up:
            relationship = "constraint"
            inference = (
                "AI / semiconductor 價格表現偏強，但長天期利率仍偏高／上升，"
                "較像 demand narrative 仍強、估值則可能受利率 constraint。"
            )
        elif equity_up:
            relationship = "support"
            inference = (
                "風險資產價格表現與事件敘事暫時同向，但不足以確認持續性需求。"
            )
    elif profile == "rates":
        if rates_up and equity_up:
            relationship = "constraint"
            inference = (
                "利率上升與股價偏強並存，顯示利率約束存在卻未必已主導風險偏好；因果未證。"
            )
        elif rates_up:
            relationship = "constraint"
            inference = "長天期利率偏強，可能形成風險資產估值 constraint；非買賣訊號。"
    elif profile == "oil":
        wti_up = dirs.get("WTI") == "up"
        brent_up = dirs.get("Brent") == "up"
        if wti_up or brent_up:
            relationship = "support"
            inference = (
                "油價偏強與能源／通膨相關敘事暫時同向；不得直接寫成總體通膨已確認升溫。"
            )

    subject = str(packet.get("subject") or "").strip() or "該主題"
    investment = (
        f"目前較值得追蹤的是「{subject}」相關敘事是否能被訂單／營收／客戶驗證確認，"
        f"而不是單憑新聞或股價同向判定成長曲線已成立；非買賣建議。"
    )
    unknowns = [
        "新聞未確認實際訂單／營收影響。",
        "未確認需求是 ASP、volume 或一次性訊息驅動。",
        "事件與市場價格之間的穩定因果仍 UNKNOWN。",
    ]
    wc = packet.get("whatChanged") if isinstance(packet.get("whatChanged"), dict) else {}
    for claim in (_claim_texts(wc.get("UNKNOWN")) or [])[:2]:
        if claim and claim not in unknowns:
            unknowns.insert(0, claim)

    return {
        "profile": profile,
        "event": {
            "eventId": packet.get("eventId"),
            "subject": packet.get("subject"),
            "eventType": packet.get("eventType"),
            "title": packet.get("newsTitle") or packet.get("factTitle"),
        },
        "relevantEvidence": relevant,
        "relationship": relationship,
        "inference": inference,
        "unknown": unknowns,
        "investmentRelevance": investment,
    }


def build_event_intelligence(packet, brief_date, by_id=None):
    """Structured event interpretation for Brief (Event ≠ Candidate)."""
    by_id = by_id or {}
    what_changed = packet.get("whatChanged") if isinstance(packet.get("whatChanged"), dict) else {}
    impact = packet.get("impact") if isinstance(packet.get("impact"), dict) else {}
    status = impact.get("evidenceStatus") if isinstance(impact.get("evidenceStatus"), dict) else {}
    meaning = build_event_evidence_meaning(packet, by_id=by_id)

    evidence_rows = []
    source = str(packet.get("source") or "").strip() or None
    if source:
        evidence_rows.append({"type": "FACT", "text": f"來源為 {source} 的已評估新聞事件。"})
    title = str(packet.get("newsTitle") or "").strip()
    if title:
        evidence_rows.append({
            "type": "FACT",
            "text": f"報導標題為「{title}」（標題本身不是投資結論）。",
        })
    if packet.get("url"):
        evidence_rows.append({"type": "FACT", "text": f"url={packet.get('url')}"})
    else:
        evidence_rows.append({"type": "UNKNOWN", "text": "url 未知。"})
    if packet.get("publishedTime"):
        evidence_rows.append({"type": "FACT", "text": f"publishedTime={packet.get('publishedTime')}"})
    else:
        evidence_rows.append({"type": "UNKNOWN", "text": "publishedTime 未知。"})

    for claim in (_claim_texts(what_changed.get("FACT")) or _claim_texts(status.get("FACT")) or [])[:2]:
        framed = _reportage_fact(claim)
        if framed:
            evidence_rows.append({"type": "FACT", "text": framed})
    wc_summary = str(what_changed.get("summary") or "").strip()
    if wc_summary:
        evidence_rows.append({
            "type": "FACT",
            "text": f"報導所稱的變化：{wc_summary}（非已驗證營收／訂單結果）。",
        })
    for row in meaning.get("relevantEvidence") or []:
        evidence_rows.append({"type": "FACT", "text": row.get("fact")})

    inferences = []
    why = str(packet.get("why") or "").strip()
    if why:
        inferences.append(f"為什麼值得注意：{why}")
    if meaning.get("inference"):
        inferences.append(meaning["inference"])
    if meaning.get("investmentRelevance"):
        inferences.append(meaning["investmentRelevance"])
    for claim in (_claim_texts(what_changed.get("INFERENCE")) or _claim_texts(status.get("INFERENCE")) or [])[:1]:
        inferences.append(claim)

    unknowns = list(meaning.get("unknown") or [])
    for claim in (_claim_texts(what_changed.get("UNKNOWN")) or _claim_texts(status.get("UNKNOWN")) or [])[:2]:
        if claim and claim not in unknowns:
            unknowns.append(claim)
    if not unknowns:
        unknowns.append("目前尚無營收／訂單／財報資料確認實際商業結果。")

    when_note = when_relative_note(packet.get("when"), brief_date)
    related_ids = [row.get("instrument") for row in (meaning.get("relevantEvidence") or []) if row.get("instrument")]
    return {
        "event": {
            "eventId": packet.get("eventId"),
            "source": source,
            "title": title or None,
            "url": packet.get("url"),
            "publishedTime": packet.get("publishedTime"),
            "eventType": packet.get("eventType") or None,
            "subject": packet.get("subject") or None,
            "importance": packet.get("importance"),
            "relevance": packet.get("relevance"),
            "when": packet.get("when"),
            "whenNote": when_note,
        },
        "whatChanged": wc_summary or None,
        "evidence": evidence_rows,
        "inference": inferences,
        "unknown": unknowns,
        "investmentRelevance": meaning.get("investmentRelevance"),
        "relatedEvidence": related_ids,
        "eventEvidenceMeaning": meaning,
    }


def _reader_evidence_bits(meaning, limit=3):
    """Natural-language evidence, no changeDoD / FACT dump."""
    bits = []
    for row in (meaning.get("relevantEvidence") or [])[:limit] if isinstance(meaning, dict) else []:
        instrument = str(row.get("instrument") or "").strip()
        if not instrument:
            continue
        label = _direction_label(row.get("direction"))
        if label in ("上升", "回落", "持平"):
            bits.append(f"{instrument} {label}")
        else:
            bits.append(instrument)
        if len(bits) >= limit:
            break
    if bits:
        return bits
    return _compact_evidence_pair(meaning, limit=limit)


def _taiwan_corr_editorial_eligible(packet):
    """
    P2-079/P2-081: Discovery landings (Taiwan or Global) that already cleared
    evidenceConfidence. Editorial-only — does not change promotion or caps.
    """
    if not isinstance(packet, dict):
        return False
    region = str(packet.get("region") or "").strip()
    if region not in ("taiwan", "global"):
        return False
    if packet.get("discoveryOnly") is not True:
        return False
    conf = str(packet.get("evidenceConfidence") or "").strip()
    if conf == "mixed_or_official":
        conf = "verified"
    return conf in ("corroborated", "verified")


def _normalize_evidence_conf(packet):
    conf = str((packet or {}).get("evidenceConfidence") or "").strip()
    if conf == "mixed_or_official":
        return "verified"
    return conf


def _reader_event_label(packet):
    """
    P2-101: short readable label for Exec / Global / Taiwan cards.
    Never surface bare UNKNOWN as the headline identity.
    """
    subject = str((packet or {}).get("subject") or "").strip()
    if subject and subject.upper() != "UNKNOWN":
        return _scan_label(subject)
    event_type = str((packet or {}).get("eventType") or "").strip()
    type_map = (
        ("Macro / Oil", "能源"),
        ("Macro / Rates", "利率"),
        ("Macro / Inflation", "通膨"),
        ("Taiwan / Institutional", "台股法人"),
        ("Semiconductor", "半導體"),
        ("AI /", "AI"),
    )
    for prefix, label in type_map:
        if event_type.startswith(prefix) or prefix in event_type:
            return label
    blob = " ".join([
        str((packet or {}).get("newsTitle") or ""),
        str((packet or {}).get("eventId") or ""),
        event_type,
    ]).lower()
    if any(k in blob for k in ("fed", "fomc", "federal reserve", "聯準會")):
        return "聯準會"
    if any(k in blob for k in ("oil", "brent", "wti", "能源", "原油")):
        return "能源"
    if any(k in blob for k in ("外資", "foreign investor", "institutional")):
        return "台股法人"
    if any(k in blob for k in ("taiex", "台股", "taiwan stock")):
        return "台股"
    if event_type:
        head = event_type.split("/")[0].strip()
        if head and head.upper() != "UNKNOWN":
            return head
    return "市場"


def _concrete_what_from_packet(packet, intelligence=None):
    """P2-101: prefer concrete newsTitle / FACT over generic NI whatChanged."""
    title = str(packet.get("newsTitle") or "").strip()
    wc = ""
    if isinstance(intelligence, dict):
        wc = str(intelligence.get("whatChanged") or "").strip()
    if not wc:
        changed = packet.get("whatChanged") if isinstance(packet.get("whatChanged"), dict) else {}
        wc = str(changed.get("summary") or "").strip()
    facts = [str(row).strip() for row in (packet.get("factClaims") or []) if str(row).strip()]
    concrete_facts = [
        row for row in facts
        if not _is_generic_what(row) and not row.startswith("新聞提及：") and not row.startswith("該報導")
    ]
    if title and not _is_generic_what(title):
        return _one_sentence(title, 110)
    if concrete_facts:
        return _one_sentence(concrete_facts[0], 110)
    if wc and not _is_generic_what(wc):
        return _one_sentence(wc, 110)
    subject = str(packet.get("subject") or "").strip()
    if subject and subject.upper() != "UNKNOWN":
        return _one_sentence(subject + "相關市場事件", 110)
    return _one_sentence(title or "市場相關報導", 110)


def _reader_finance_why(packet, meaning=None):
    """
    P2-101: why this is important financial news — not personal advice,
    not a restatement of What, not research-card Low relevance.
    """
    event_type = str(packet.get("eventType") or "").strip()
    low_type = event_type.lower()
    region = str(packet.get("region") or "").strip()
    subject = str(packet.get("subject") or "").strip()
    title = str(packet.get("newsTitle") or "").strip()
    blob = " ".join([event_type, subject, title, str(packet.get("eventId") or "")]).lower()
    conf = _normalize_evidence_conf(packet)
    labels = [str(x).strip() for x in (packet.get("sourceLabels") or []) if str(x).strip()]

    if (
        "oil" in low_type
        or "energy" in low_type
        or "能源" in event_type
        or any(k in blob for k in ("oil", "brent", "wti", "能源", "原油"))
    ):
        core = "屬能源價格與通膨／成本背景的重要財經新聞"
    elif (
        is_significant_macro_rates_event(packet)
        or "rate" in low_type
        or "fed" in blob
        or "fomc" in blob
        or "聯準會" in blob
        or "central bank" in blob
    ):
        core = "屬利率政策與風險資產定價的重要市場背景"
    elif "institutional" in low_type or "外資" in event_type or "foreign investor" in blob:
        core = "屬台股外資／法人資金流向的重要市場訊號"
    elif event_type.startswith("Taiwan") or region == "taiwan" or "台股" in event_type:
        core = "屬台灣股市／產業的重要財經新聞"
    elif event_type.startswith("AI /") or "semi" in low_type or "半導體" in event_type:
        core = "屬半導體／AI 供應鏈的重要產業新聞"
    elif region == "global":
        core = "屬當日具市場重要性的全球財經新聞"
    else:
        core = "屬當日具市場重要性的財經新聞"

    # Discovery corr/verified: keep evidence-backed cue (P2-079 contract) without replacing finance why.
    # Do not join with "。" — _one_sentence truncates at the first period.
    if packet.get("discoveryOnly") is True and conf in ("corroborated", "verified"):
        if conf == "verified":
            level = "經官方或固定來源核實（verified）"
        else:
            level = "經獨立來源互相印證（corroborated，非官方核實）"
        if len(labels) >= 2:
            src_bit = "支持來源包括 " + "、".join(labels[:3])
        elif labels:
            src_bit = "主要來源為 " + labels[0]
        else:
            src_bit = "同一核心主張已跨來源對齊"
        return _clip_reader(
            core + "。" + level + " — " + src_bit + "（屬市場新聞觀察，非進出場建議）",
            220,
        )

    # Market Evidence inference belongs in Evidence note, not Why (avoid What/Why/Evidence echo).
    return core


def _clip_reader(text, max_len=200):
    """P2-101: length clip only — keep multi-clause finance why intact."""
    raw = str(text or "").strip()
    if not raw:
        return ""
    if len(raw) > max_len:
        return raw[: max_len - 1].rstrip("，,；; ") + "…"
    return raw


def _reader_unknown_note(packet, what=None):
    """P2-101: only real open questions — do not UNKNOWN-out a known headline."""
    conf = _normalize_evidence_conf(packet)
    region = str(packet.get("region") or "").strip()
    event_type = str(packet.get("eventType") or "").strip()
    what_text = str(what or "")
    bits = []
    if is_significant_macro_rates_event(packet) or "Fed" in what_text or "FOMC" in what_text or "聯準會" in what_text:
        return _one_sentence("後續利率路徑與下一次政策會議結果尚未公布", 120)
    if event_type.startswith("AI /") or event_type.startswith("Semiconductor /"):
        return _one_sentence("是否已轉成可驗證的訂單或營收成長，官方／公司尚未確認", 120)
    if "Oil" in event_type or "oil" in event_type.lower() or "能源" in event_type:
        return _one_sentence("對整體通膨與風險資產的實際傳導是否已發生，目前尚未確認", 120)
    if packet.get("discoveryOnly") is True and conf != "verified":
        if region == "taiwan":
            bits.append("官方證交所／金管會統計是否同日同額核實")
        else:
            bits.append("官方／固定來源是否同日同額核實")
    bits.append("後續發展是否延續")
    return _one_sentence("、".join(bits) + "目前仍 UNKNOWN", 130)


def _reader_evidence_note(packet, meaning=None):
    """
    P2-101: clear FACT / ESTIMATE / INFERENCE / UNKNOWN layers.
    Do not restate the What headline as another FACT line.
    """
    conf = _normalize_evidence_conf(packet)
    labels = [str(x).strip() for x in (packet.get("sourceLabels") or []) if str(x).strip()]
    parts = []
    source = str(packet.get("source") or "").strip()
    if labels:
        parts.append("FACT｜報導來源 " + "、".join(labels[:3]))
    elif source:
        parts.append("FACT｜報導來源 " + source)
    if conf == "corroborated":
        parts.append("ESTIMATE｜跨來源同核心主張（corroborated，非 verified／非 official）")
    elif conf == "verified":
        parts.append("FACT｜fixed／official 路徑已核實（verified）")
    # Market Evidence instruments
    if isinstance(meaning, dict):
        for row in (meaning.get("relevantEvidence") or [])[:3]:
            instrument = str(row.get("instrument") or "").strip()
            if not instrument:
                continue
            label = _direction_label(row.get("direction"))
            if label in ("上升", "回落", "持平"):
                parts.append("FACT｜" + instrument + " " + label)
            else:
                parts.append("FACT｜" + instrument)
        inference = str(meaning.get("inference") or "").strip()
        if inference and not _is_generic_what(inference) and len(parts) < 5:
            parts.append("INFERENCE｜" + _one_sentence(inference, 70))
    if not parts:
        return None
    return "；".join(parts[:5])


def _taiwan_corr_why(packet):
    """Evidence-supported why — not research-card Low relevance, not buy/sell advice."""
    return _reader_finance_why(packet, meaning=None)


def _taiwan_corr_unknown(packet):
    return _reader_unknown_note(packet)


def _taiwan_corr_evidence_note(packet):
    return _reader_evidence_note(packet, meaning=None)


def event_brief_item(packet, compact=False, intelligence=None):
    """P2-101 compact reader card: What / Why / Evidence / Unknown — readable, no pad."""
    meaning = None
    if intelligence and isinstance(intelligence.get("eventEvidenceMeaning"), dict):
        meaning = intelligence["eventEvidenceMeaning"]

    what = _concrete_what_from_packet(packet, intelligence)
    why_bit = _reader_finance_why(packet, meaning=meaning)
    # Dedup: do not let Why echo the What headline.
    what_key = _one_sentence(what or "", 40)
    if what_key and what_key in str(why_bit) and "corroborated" not in str(why_bit) and "verified" not in str(why_bit):
        why_bit = _reader_finance_why(
            {**packet, "newsTitle": ""},
            meaning=meaning,
        )
    unknown_bit = _reader_unknown_note(packet, what=what)
    ev_note = _reader_evidence_note(packet, meaning=meaning)
    label = _reader_event_label(packet)

    if compact:
        heading = label if str(label).startswith("【") else f"【{label}】"
        body = (
            f"{_ends_period(what)}"
            f"財經意義：{_ends_period(why_bit)}"
            + (f"Evidence：{_ends_period(ev_note)}" if ev_note else "")
            + f"尚未確認：{_ends_period(_bare_unknown(unknown_bit))}。"
        )
        # Avoid double period from _ends_period + trailing。
        body = body.replace("。。", "。")
        item_title = heading + "\n" + body
    else:
        item_title = label

    item = {
        "title": item_title,
        "source": packet.get("source"),
        "researchId": None,
        "eventRef": packet.get("eventId"),
        "kind": "event",
        "when": packet.get("when"),
        "whatHappened": what,
        "whyItMatters": why_bit,
        "evidenceNote": ev_note,
        "unknownNote": unknown_bit,
        "importance": packet.get("importance"),
        "relevance": packet.get("relevance"),
        "eventType": packet.get("eventType") or None,
        "subject": packet.get("subject") or None,
        "newsTitle": packet.get("newsTitle"),
    }
    # P2-MB-F01: distinguish today | recent | background on Global/Taiwan cards.
    event_class = packet.get("eventClass") or classify_brief_event_class(packet.get("ageDays"))
    if event_class:
        item["eventClass"] = event_class
    if packet.get("ageDays") is not None:
        item["ageDays"] = packet.get("ageDays")
    if packet.get("sourceLabels"):
        item["sourceLabels"] = list(packet.get("sourceLabels") or [])
    if packet.get("evidenceConfidence"):
        item["evidenceConfidence"] = packet.get("evidenceConfidence")
    if packet.get("url"):
        item["url"] = packet["url"]
    if packet.get("publishedTime"):
        item["publishedTime"] = packet["publishedTime"]
    if intelligence:
        item["intelligence"] = intelligence
    if meaning:
        item["eventEvidenceMeaning"] = meaning
    return item


def event_macro_lens_line(packet):
    """Investment observation for Macro Decision Lens — distinct from Executive what+why.

    Uses impact target/direction/strength plus relevance/subject/eventType already on the
    Event packet. Never restates factTitle+why. Never emits researchQuestion as Event fact.
    Returns None to omit when a honest distinct lens cannot be formed.
    """
    impact = packet.get("impact") if isinstance(packet.get("impact"), dict) else {}
    target = str(impact.get("target") or "").strip()
    direction = str(impact.get("direction") or "").strip()
    strength = str(impact.get("strength") or "").strip()
    relevance = str(packet.get("relevance") or "").strip()
    event_type = str(packet.get("eventType") or "").strip()
    subject = str(packet.get("subject") or "").strip()
    fact_title = str(packet.get("factTitle") or "").strip()
    why = str(packet.get("why") or "").strip()

    # Need a real observation angle; otherwise omit rather than duplicate Executive.
    if not target or not direction:
        return None

    core = f"對「{target}」的影響方向為 {direction}"
    qualifiers = []
    if strength:
        qualifiers.append(f"強度 {strength}")
    if relevance:
        qualifiers.append(f"relevance {relevance}")
    if qualifiers:
        core += "（" + "；".join(qualifiers) + "）"

    ctx_bits = []
    if subject:
        ctx_bits.append(subject)
    if event_type:
        ctx_bits.append(event_type)

    line = "觀察角度：" + core
    if ctx_bits:
        line += "；標的脈絡 " + "／".join(ctx_bits)
    line += "。此為投資觀察角度，非結論、非買賣建議。"

    # Dedup / honesty: must not collapse into Executive factTitle + why.
    if fact_title and fact_title in line:
        return None
    if why and why in line:
        return None
    return line


def evidence_stamp(items, unit_fallback="index", max_bits=3):
    bits = format_group(items, unit_fallback)[:max_bits]
    if not bits:
        return ""
    return "；".join(bits)


def carry_linked_items(raw_items, root):
    kept = []
    for item in raw_items or []:
        if not isinstance(item, dict):
            continue
        rid = item.get("researchId")
        if isinstance(rid, str):
            rid = rid.strip() or None
        else:
            rid = None
        if not rid or not card_exists(root, rid):
            continue
        title = str(item.get("title") or "")
        if "unavailable" in title.lower() or "missing" in title.lower():
            continue
        out = {key: value for key, value in item.items() if key != "cardRef"}
        out["researchId"] = rid
        kept.append(out)
    return kept


def radar_ids(root):
    path = os.path.join(root, "data", "opportunity-radar.json")
    ids = []
    if os.path.isfile(path):
        try:
            raw = load_json(path)
        except Exception:
            raw = None
        items = raw.get("items") if isinstance(raw, dict) else raw
        for item in items or []:
            if isinstance(item, str):
                rid = item.strip()
            elif isinstance(item, dict):
                rid = str(item.get("id") or item.get("researchId") or "").strip()
            else:
                rid = ""
            if card_exists(root, rid) and rid not in ids:
                ids.append(rid)
    return ids


def classify_evidence(root, instrument, row, brief_date):
    mapping = INSTRUMENT_MAP.get(instrument)
    decision = {
        "instrument": instrument,
        "selected": False,
        "priority": 0,
        "sections": [],
        "theme": None,
        "researchId": None,
        "latest": False,
        "reason": None,
        "row": row if isinstance(row, dict) else {},
    }
    if mapping is None:
        decision["reason"] = "unmapped"
        return decision
    if not is_valued(row):
        decision["reason"] = "not_valued"
        return decision
    status = row.get("status")
    if status in ("unavailable", "missing"):
        decision["reason"] = status
        return decision
    if mapping.get("noise") and not is_material_flow(row):
        decision["reason"] = "noise"
        return decision

    latest = is_latest(row, brief_date)
    decision["selected"] = True
    decision["priority"] = mapping["priority"]
    decision["sections"] = list(mapping["sections"])
    decision["theme"] = mapping["theme"]
    decision["researchId"] = resolve_research_id(root, mapping.get("researchId"))
    decision["latest"] = latest
    decision["reason"] = "selected" if latest else "dated"
    return decision


def select_evidence(root, evidence, brief_date):
    selected = []
    excluded = []
    for instrument in sorted(evidence.keys()):
        decision = classify_evidence(root, instrument, evidence.get(instrument) or {}, brief_date)
        if decision["selected"]:
            selected.append(decision)
        else:
            excluded.append(decision)
    selected.sort(key=lambda item: (-item["priority"], item["instrument"]))
    return selected, excluded


def selected_map(selected):
    return {item["instrument"]: item for item in selected}


def in_section(decision, section):
    return section in (decision.get("sections") or [])


def theme_items(selected, theme, latest_only=False):
    out = []
    for item in selected:
        if item.get("theme") != theme:
            continue
        if latest_only and not item.get("latest"):
            continue
        out.append(item)
    return out


def format_group(items, unit_fallback="index"):
    bits = []
    for item in items:
        row = item["row"]
        unit = row.get("unit") or unit_fallback
        number = fmt_number(row.get("value"), unit)
        if number is None:
            continue
        label = item["instrument"]
        bits.append(f"{label} {number}（{as_of_stamp(item)}）")
    return bits


def as_of_stamp(item):
    as_of = item["row"].get("asOf")
    if item.get("latest"):
        return f"asOf {as_of}"
    return f"asOf {as_of}，非最新"


def fact_instrument_line(item):
    """FACT line for one Evidence instrument — value + asOf + source only."""
    row = item.get("row") if isinstance(item.get("row"), dict) else {}
    instrument = item.get("instrument") or row.get("instrument") or "UNKNOWN"
    unit = row.get("unit") or "index"
    number = fmt_number(row.get("value"), unit)
    if number is None:
        return None
    source = str(row.get("sourceId") or "UNKNOWN").strip() or "UNKNOWN"
    as_of = str(row.get("asOf") or "UNKNOWN").strip() or "UNKNOWN"
    line = f"FACT｜{instrument}={number}（asOf {as_of}；source {source}"
    if not item.get("latest"):
        line += "；非 Brief 日最新"
    line += "）"
    change = row.get("changeDoD")
    if change is not None:
        try:
            line += f"；changeDoD={float(change):.4g}"
        except (TypeError, ValueError):
            pass
    return line


def item_change_dod(item):
    row = item.get("row") if isinstance(item.get("row"), dict) else {}
    try:
        return float(row.get("changeDoD"))
    except (TypeError, ValueError):
        return None


def change_direction(item):
    value = item_change_dod(item)
    if value is None:
        return "unknown"
    if value > 0:
        return "up"
    if value < 0:
        return "down"
    return "flat"


def pick_items(by_id, instruments):
    out = []
    for name in instruments:
        hit = by_id.get(name)
        if hit and is_valued(hit.get("row") or {}):
            out.append(hit)
    return out


def relationship_score(left_items, right_items):
    if not left_items or not right_items:
        return 0.0
    total = 0.0
    any_change = False
    for item in list(left_items) + list(right_items):
        change = item_change_dod(item)
        if change is None:
            continue
        any_change = True
        total += abs(change)
    return total if any_change else 0.5


def describe_dirs(items):
    dirs = [change_direction(item) for item in items]
    if not dirs or all(d == "unknown" for d in dirs):
        return "方向 UNKNOWN"
    known = [d for d in dirs if d != "unknown"]
    if known and all(d == "up" for d in known):
        return "上升"
    if known and all(d == "down" for d in known):
        return "回落"
    if "up" in dirs and "down" in dirs:
        return "分化"
    return "持平／混合"


def interpret_cross_relationship(name, left_items, right_items, left_label, right_label):
    """FACT/INFERENCE/UNKNOWN for paired Evidence. Never asserts unproven causation."""
    if not left_items or not right_items:
        return {
            "id": name,
            "score": 0.0,
            "text": f"UNKNOWN｜{left_label}×{right_label} 缺少一側 Evidence，無法建立關係解讀。",
            "ok": False,
        }
    score = relationship_score(left_items, right_items)
    left_dir = describe_dirs(left_items)
    right_dir = describe_dirs(right_items)
    if left_dir == "上升" and right_dir == "上升":
        inference = (
            f"INFERENCE｜{left_label}與{right_label}同期皆偏強／上升；"
            f"目前資料未顯示一方主導另一方全面惡化，因果未證。"
        )
    elif left_dir == "上升" and right_dir == "回落":
        inference = (
            f"INFERENCE｜{left_label}上升與{right_label}回落同期出現；"
            f"可能存在壓力並陳，但不足以證明因果。"
        )
    elif left_dir == "回落" and right_dir == "上升":
        inference = (
            f"INFERENCE｜{left_label}回落與{right_label}上升同期出現；"
            f"市場尚未呈現單向一致的風險偏好惡化，因果未證。"
        )
    elif left_dir == "回落" and right_dir == "回落":
        inference = (
            f"INFERENCE｜{left_label}與{right_label}同期偏弱；"
            f"風險偏好可能同步降溫，仍非因果證明。"
        )
    else:
        inference = (
            f"INFERENCE｜{left_label}（{left_dir}）與{right_label}（{right_dir}）並陳；"
            f"關係可觀察，因果未證。"
        )
    unknown = (
        f"UNKNOWN｜尚不足以確認{left_label}與{right_label}之間是否存在穩定因果，"
        f"亦不足以判定市場 regime 已改變。"
    )
    facts = []
    for item in list(left_items) + list(right_items):
        line = _short_evidence_fact(item)
        if line:
            facts.append(line)
    text = f"{left_label}×{right_label}：" + "；".join(facts) + "。" + inference + unknown
    return {"id": name, "score": score, "text": text, "ok": True, "facts": facts}


def build_cross_relationships(by_id):
    specs = [
        ("rates_equity", ["US10Y", "US30Y"], ["Nasdaq", "SPX", "SOX"], "美債利率", "美股／半導體"),
        ("sox_rates", ["SOX", "Nasdaq"], ["US10Y", "US30Y"], "半導體／Nasdaq", "美債利率"),
        ("taiwan_sox", ["TAIEX"], ["SOX"], "台股", "SOX"),
        ("oil_rates", ["WTI", "Brent"], ["US10Y"], "油價", "美債利率"),
        ("vix_equity", ["VIX"], ["Nasdaq", "SPX"], "VIX", "美股"),
        ("btc_risk", ["Bitcoin"], ["VIX", "Nasdaq"], "Bitcoin", "風險偏好（VIX／Nasdaq）"),
    ]
    out = []
    for name, left_names, right_names, left_label, right_label in specs:
        left = pick_items(by_id, left_names)[:2]
        right = pick_items(by_id, right_names)[:2]
        out.append(interpret_cross_relationship(name, left, right, left_label, right_label))
    return out


def interpret_taiwan_cross(by_id):
    taiex = pick_items(by_id, ["TAIEX"])
    sox = pick_items(by_id, ["SOX"])
    flow = pick_items(by_id, ["TW_FOREIGN_NET"])
    if not taiex:
        return "UNKNOWN｜缺少 TAIEX Evidence，無法形成台股關係解讀。"
    if not sox:
        facts = [fact_instrument_line(item) for item in taiex + flow]
        facts = [line for line in facts if line]
        return "；".join(facts) + "。UNKNOWN｜缺少 SOX Evidence，無法判斷台股與全球半導體同步程度。"
    text = interpret_cross_relationship("taiwan_sox", taiex, sox, "台股", "SOX")["text"]
    if flow:
        flow_facts = [fact_instrument_line(item) for item in flow]
        flow_facts = [line for line in flow_facts if line]
        flow_dir = describe_dirs(flow)
        if flow_facts:
            text += " " + "；".join(flow_facts) + "。"
        text += (
            f"INFERENCE｜外資流向（{flow_dir}）可作為台股風險偏好的輔助訊號，非持續性證明。"
            f"UNKNOWN｜外資單日／近期淨額是否代表持續風險偏好變化仍不明。"
        )
    else:
        text += "UNKNOWN｜缺少外資／三大法人 Evidence，流向解讀不可用。"
    return text


def interpret_global_cross(relationships):
    preferred = ["rates_equity", "vix_equity", "oil_rates", "btc_risk"]
    by_name = {row["id"]: row for row in relationships if row.get("ok")}
    bits = []
    for name in preferred:
        row = by_name.get(name)
        if row:
            bits.append(row["text"])
        if len(bits) >= 2:
            break
    if not bits:
        return "UNKNOWN｜全球跨 Evidence 關係不足，僅能參考市場狀態數值。"
    return " ".join(bits)


def interpret_constraint_lens(by_id, relationships):
    rates = pick_items(by_id, ["US10Y", "US30Y"])
    equity = pick_items(by_id, ["Nasdaq", "SPX", "SOX"])
    oil = pick_items(by_id, ["WTI", "Brent"])
    vix = pick_items(by_id, ["VIX"])
    facts = []
    for item in rates[:2] + equity[:2] + oil[:1] + vix[:1]:
        line = fact_instrument_line(item)
        if line:
            facts.append(line[5:] if line.startswith("FACT｜") else line)
    if not facts:
        return ["UNKNOWN｜缺少 Rates／Equity／Oil／VIX Evidence，無法判斷主要 constraint。"]
    rates_dir = describe_dirs(rates) if rates else "UNKNOWN"
    equity_dir = describe_dirs(equity) if equity else "UNKNOWN"
    vix_dir = describe_dirs(vix) if vix else "UNKNOWN"
    oil_dir = describe_dirs(oil) if oil else "UNKNOWN"
    if rates and equity and rates_dir == "上升" and equity_dir == "上升":
        constraint = (
            "INFERENCE｜目前最大 constraint 傾向為高／上升的長債利率；"
            "但美股／半導體同期仍偏強，顯示約束存在卻未必已主導風險偏好。"
        )
    elif rates and equity and rates_dir == "上升" and equity_dir == "回落":
        constraint = (
            "INFERENCE｜長債上升與股市回落同期，利率約束可能正在被定價；"
            "仍不足以稱為已確認的 regime 切換。"
        )
    elif rates:
        constraint = (
            "INFERENCE｜目前最清晰的估值約束來自長債利率水準"
            f"（美債方向 {rates_dir}）；這是約束條件，不是已實現的全面殺估值證明。"
        )
    else:
        constraint = "UNKNOWN｜尚不足以指出單一最大 constraint。"
    regime = (
        "UNKNOWN｜目前 Evidence 不足以確認市場 regime 是否已改變"
        f"（VIX {vix_dir}；油價 {oil_dir}）。"
    )
    lens = [
        "FACT｜Constraint 檢視：" + "；".join(facts[:6]) + "。",
        constraint,
        regime,
    ]
    return lens


def when_relative_note(when, brief_date):
    """Honest relative timing from Brief date + when. Never invent 昨天 for old events."""
    age = event_age_days(when, brief_date)
    when_day = parse_event_date(when) or "UNKNOWN"
    if age is None:
        return f"when {when_day}"
    if age == 0:
        return f"when {when_day}（Brief 當日／Today）"
    if age == 1:
        return f"when {when_day}（Brief 前一日／Previous trading day）"
    if age <= 3:
        return f"when {when_day}（Recent；距 Brief {age} 日）"
    return f"when {when_day}（Background；距 Brief {age} 日）"


def interpret_market_block(theme, items):
    """Evidence-based market interpretation with explicit labels."""
    label = THEME_LABEL.get(theme) or theme
    facts = []
    for item in items[:2]:
        line = fact_instrument_line(item)
        if line:
            facts.append(line)
    if not facts:
        return (
            f"{label}｜UNKNOWN｜沒有可用數值 Evidence 可形成市場解讀。",
            "UNKNOWN",
        )
    inference = THEME_INFERENCE.get(theme) or "市場狀態可能影響風險偏好，但因果未證。"
    unknown = THEME_UNKNOWN.get(theme) or "尚不足以形成投資結論。"
    rid = None
    for item in items:
        if item.get("researchId"):
            rid = item["researchId"]
            break
    link = f" 既有研究卡 {rid}。" if rid else ""
    text = (
        f"{label}重要變化：{'；'.join(facts)}。"
        f"INFERENCE｜{inference}{link}"
        f"UNKNOWN｜{unknown}"
    )
    return text, "INFERENCE"


def _one_sentence(text, max_len=120):
    """Presentation helper: one short sentence, no dump."""
    raw = str(text or "").strip()
    if not raw:
        return ""
    for sep in ("。", "；", "\n"):
        if sep in raw:
            raw = raw.split(sep, 1)[0].strip()
            break
    if len(raw) > max_len:
        raw = raw[: max_len - 1].rstrip("，,；; ") + "…"
    return raw


def _bare_unknown(text):
    raw = str(text or "").strip()
    for prefix in ("目前還無法確認", "目前仍無法確認", "目前未知：", "目前未知", "尚待確認：", "尚待確認"):
        if raw.startswith(prefix):
            raw = raw[len(prefix):].lstrip("：:，, ")
            break
    return raw.rstrip("。") or "關鍵結果"


def _ends_period(text):
    raw = str(text or "").strip()
    return raw if raw.endswith("。") else (raw + "。" if raw else "")


def _scan_label(subject):
    raw = str(subject or "").strip()
    if not raw:
        return "Event"
    # Prefer a short readable head (e.g. AI Server / Cooling).
    parts = [p.strip() for p in raw.replace("／", "/").split("/") if p.strip()]
    if len(parts) >= 2 and any("AI" in p or "Server" in p or "ASIC" in p for p in parts[:3]):
        return " / ".join(parts[:2])
    return parts[0] if parts else raw


def _compact_evidence_pair(meaning, limit=3):
    """Pick 1–3 Evidence facts that best illustrate the relationship."""
    rows = list(meaning.get("relevantEvidence") or []) if isinstance(meaning, dict) else []
    if not rows:
        return []
    by_name = {row.get("instrument"): row for row in rows if row.get("instrument")}
    rel = meaning.get("relationship")
    preferred = []
    if rel == "divergence":
        preferred = ["SOX", "TAIEX", "Nasdaq"]
    elif rel == "constraint":
        preferred = ["SOX", "US10Y", "Nasdaq", "US30Y"]
    elif rel == "support":
        preferred = ["SOX", "Nasdaq", "TAIEX"]
    else:
        preferred = ["SOX", "Nasdaq", "US10Y", "TAIEX"]
    picked = []
    for name in preferred:
        hit = by_name.get(name)
        if hit and hit.get("fact") and hit not in picked:
            picked.append(hit)
        if len(picked) >= limit:
            break
    if len(picked) < min(2, limit):
        for row in rows:
            if row not in picked and row.get("fact"):
                picked.append(row)
            if len(picked) >= limit:
                break
    return [row.get("fact") for row in picked[:limit] if row.get("fact")]


def _short_evidence_fact(item):
    """Scannable FACT line for Executive / Today (keeps FACT｜Instrument=)."""
    row = item.get("row") if isinstance(item.get("row"), dict) else {}
    instrument = item.get("instrument") or row.get("instrument") or "UNKNOWN"
    number = fmt_number(row.get("value"), row.get("unit") or "index")
    if number is None:
        return None
    label = _direction_label(change_direction(item))
    if label == "方向 UNKNOWN":
        return f"FACT｜{instrument}={number}"
    return f"FACT｜{instrument}={number}（{label}）"


def interpret_event_block(packet, brief_date, by_id=None):
    """P2-101 Executive: What / 財經意義 / 尚未確認 — no UNKNOWN subject, no title echo."""
    by_id = by_id or {}
    label = _reader_event_label(packet)
    what = executive_what_happened(packet, brief_date) or _concrete_what_from_packet(packet)
    if not what or _is_generic_what(what):
        return None
    why = executive_why_important(packet, by_id)
    what_key = _one_sentence(what, 36)
    if what_key and what_key in str(why) and "US10Y" not in str(why) and "corroborated" not in str(why):
        why = _reader_finance_why({**packet, "newsTitle": ""}, meaning=None)
    unknown = executive_unknown_line(packet, what)
    return (
        f"【{label}】{_ends_period(what)}"
        f"財經意義：{_ends_period(why)}"
        f"尚未確認：{_ends_period(unknown)}"
    )


def today_item(title, why, source, evidence_ids, research_id, evidence_note="", intelligence=None, next_implication=None, presentation_text=None, what_happened=None, next_action=None, evidence_lines=None):
    primary = (title or why or "").strip()
    why_text = (why or "").strip() or _one_sentence(primary, 100)
    what_text = (what_happened or presentation_text or "").strip()
    item = {
        "title": primary,
        "text": (presentation_text or what_text or why_text or primary).strip(),
        "whatHappened": what_text or None,
        "whyItMatters": why_text,
        "source": source,
        "evidence": evidence_ids,
        "researchId": research_id,
    }
    if evidence_note:
        item["evidenceNote"] = str(evidence_note).strip()
    if evidence_lines:
        item["evidenceLines"] = list(evidence_lines)[:4]
    if next_action:
        item["nextAction"] = str(next_action).strip()
    if intelligence:
        item["intelligence"] = intelligence
    if next_implication:
        item["nextResearchImplication"] = next_implication
    elif intelligence:
        meaning = intelligence.get("eventEvidenceMeaning") if isinstance(intelligence, dict) else None
        if isinstance(meaning, dict) and meaning.get("investmentRelevance"):
            item["nextResearchImplication"] = "確認需求是否能由訂單／營收證據驗證。"
        elif intelligence.get("unknown"):
            item["nextResearchImplication"] = _one_sentence(intelligence["unknown"][0], 80)
    return item


def _today_fingerprint(packet, what):
    """P2-106: Today identity — same subject-mention / same change fingerprint → one seat."""
    subject = str(packet.get("subject") or "").strip().upper()
    what_n = _one_sentence(str(what or ""), 80)
    blob = what_n.lower()
    if "主體" in what_n and "提及" in what_n:
        m = re.search(r"[（(]([^）)]+)[）)]", what_n)
        who = (m.group(1) if m else subject or "UNKNOWN").strip().upper()
        return "mention:" + who
    if subject and subject != "UNKNOWN":
        return "subj:" + subject + "|" + what_n[:48]
    eid = str(packet.get("eventId") or "").strip()
    if eid:
        # Collapse claim-* tails that share the same subject prefix path.
        head = "/".join(eid.split("/")[:3])
        return "eid:" + (head or eid)
    return "what:" + what_n[:60]


def _is_weak_today_mention(what, why, meaning=None):
    """
    P2-106: bare subject/theme mention without investment-meaning change
    must not fill Today's 3 Things.
    """
    what_s = str(what or "")
    why_s = str(why or "")
    blob = (what_s + " " + why_s).lower()
    if "主體" in what_s and "提及" in what_s:
        return True
    if "market evidence 不足" in blob or "無法形成 event-conditioned" in blob:
        return True
    if isinstance(meaning, dict) and str(meaning.get("relationship") or "") == "insufficient":
        if "提及" in what_s or "非營收" in what_s or "非訂單" in what_s:
            return True
    return False


def _today_next_action(next_imp, weak=False):
    if weak:
        return "👁️ 持續注意"
    text = str(next_imp or "")
    if any(token in text for token in ("深入研究", "開研究", "研究卡", "研究佇列")):
        return "🔬 研究"
    if any(token in text for token in ("檢查", "確認", "對照", "驗證")):
        return "🔎 檢查"
    return "👁️ 持續注意"


def _today_evidence_lines(intel, evidence_ids):
    lines = []
    if isinstance(intel, dict):
        for row in intel.get("evidence") or []:
            if not isinstance(row, dict):
                continue
            kind = str(row.get("type") or "FACT").strip().upper() or "FACT"
            text = str(row.get("text") or "").strip()
            if not text:
                continue
            lines.append(f"{kind}｜{_one_sentence(text, 70)}")
            if len(lines) >= 3:
                break
        if not lines:
            for unk in intel.get("unknown") or []:
                text = str(unk or "").strip()
                if text:
                    lines.append("UNKNOWN｜" + _one_sentence(text, 70))
                    break
    if not lines:
        for eid in evidence_ids or []:
            lines.append("FACT｜" + str(eid))
            if len(lines) >= 2:
                break
    return lines[:4]


def _today_headline(packet, what):
    subject = str(packet.get("subject") or "").strip()
    title = str(packet.get("newsTitle") or "").strip()
    if subject and subject.upper() != "UNKNOWN" and title:
        return _one_sentence(f"{subject}｜{_one_sentence(title, 48)}", 64)
    if title:
        return _one_sentence(title, 64)
    if subject and subject.upper() != "UNKNOWN":
        return _one_sentence(subject + "｜" + str(what or "投資意義變化"), 64)
    return _one_sentence(what or "今日投資意義變化", 64)


def _compact_relationship_presentation(row):
    """Kept for tests that still call it; not used to fill Executive."""
    text = str(row.get("text") or "").strip()
    return text


def _item_number(item):
    row = item.get("row") if isinstance(item.get("row"), dict) else {}
    try:
        return float(row.get("value"))
    except (TypeError, ValueError):
        return None


def has_global_market_evidence(by_id):
    return bool(pick_items(by_id, ["Nasdaq", "SOX", "SPX", "DJI", "US10Y", "US30Y"]))


def has_taiwan_market_evidence(by_id):
    return bool(pick_items(by_id, ["TAIEX", "TW_FOREIGN_NET"]))


def market_picture(by_id):
    """Directional snapshot for reader copy. Never invent missing instruments."""
    sox = pick_items(by_id, ["SOX"])
    nasdaq = pick_items(by_id, ["Nasdaq"])
    spx = pick_items(by_id, ["SPX"])
    dji = pick_items(by_id, ["DJI"])
    rates = pick_items(by_id, ["US10Y", "US30Y"])
    taiex = pick_items(by_id, ["TAIEX"])
    foreign = pick_items(by_id, ["TW_FOREIGN_NET"])
    oil = pick_items(by_id, ["WTI", "Brent"])
    vix = pick_items(by_id, ["VIX"])
    sox_d = change_direction(sox[0]) if sox else "unknown"
    nq_d = change_direction(nasdaq[0]) if nasdaq else "unknown"
    taiex_d = change_direction(taiex[0]) if taiex else "unknown"
    rates_d = describe_dirs(rates) if rates else ""
    oil_d = describe_dirs(oil) if oil else ""
    vix_d = describe_dirs(vix) if vix else ""
    net = _item_number(foreign[0]) if foreign else None
    flow_d = change_direction(foreign[0]) if foreign else "unknown"
    outflow = bool(foreign) and ((net is not None and net < 0) or flow_d == "down")
    tech_up = (sox_d == "up" or nq_d == "up") and "down" not in (sox_d, nq_d)
    tech_down = (sox_d == "down" or nq_d == "down") and "up" not in (sox_d, nq_d)
    equity_up = tech_up or (
        (change_direction(spx[0]) if spx else "unknown") == "up"
        or (change_direction(dji[0]) if dji else "unknown") == "up"
    )
    return {
        "sox": sox, "nasdaq": nasdaq, "spx": spx, "dji": dji, "rates": rates,
        "taiex": taiex, "foreign": foreign, "oil": oil, "vix": vix,
        "sox_d": sox_d, "nq_d": nq_d, "taiex_d": taiex_d,
        "rates_d": rates_d, "oil_d": oil_d, "vix_d": vix_d,
        "outflow": outflow, "inflow": bool(foreign) and not outflow and (
            (net is not None and net > MATERIAL_FLOW) or flow_d == "up"
        ),
        "tech_up": tech_up, "tech_down": tech_down, "equity_up": equity_up,
        "rates_constraint": bool(rates) and rates_d in ("上升", "持平／混合"),
        "taiwan_divergence": bool(taiex and sox) and taiex_d == "down" and sox_d == "up",
        "oil_pressure": bool(oil) and oil_d == "上升",
        "vix_stress": bool(vix) and vix_d == "上升",
    }


def compose_temperature_note(by_id):
    pic = market_picture(by_id)
    if pic["tech_up"]:
        head = "科技股風險偏好仍強"
    elif pic["tech_down"]:
        head = "科技股風險偏好轉弱"
    elif pic["equity_up"]:
        head = "全球股市風險偏好仍在"
    elif has_global_market_evidence(by_id) or has_taiwan_market_evidence(by_id):
        head = "主要股市尚未形成單向行情"
    else:
        return None
    tails = []
    if pic["rates"] and (pic["rates_constraint"] or pic["rates_d"] == "上升"):
        tails.append("利率")
    if pic["oil_pressure"]:
        tails.append("能源價格")
    if tails:
        return head + "，但" + "與".join(tails) + "形成估值約束。"
    return head + "。"


def compose_global_market_summary(by_id, owned=None):
    """2–4 sentence global market summary. Must not copy Executive's rates-constraint essay."""
    owned = owned or set()
    pic = market_picture(by_id)
    if not (pic["nasdaq"] or pic["sox"] or pic["rates"] or pic["spx"] or pic["dji"]):
        return None
    sentences = []
    if pic["tech_up"] and pic["equity_up"]:
        sentences.append("目前資料顯示，美股主要指數與半導體同步偏強，全球風險偏好仍在。")
    elif pic["tech_up"]:
        sentences.append("目前資料顯示，全球行情仍由科技與半導體帶動。")
    elif pic["tech_down"]:
        sentences.append("目前資料顯示，美股科技與半導體轉弱，全球風險偏好降溫。")
    elif pic["sox"] and pic["nasdaq"] and pic["sox_d"] != pic["nq_d"] and "unknown" not in (pic["sox_d"], pic["nq_d"]):
        sentences.append("目前資料顯示，美股科技與半導體走勢出現分歧。")
    else:
        sentences.append("目前資料顯示，全球主要股市可觀察，但尚未形成單向一致的行情。")
    if "rates_constraint" in owned:
        sentences.append("值得注意的是，這比較像既有強勢的延續，而不是新的寬鬆或恐慌行情。")
    elif pic["rates_d"] == "上升":
        sentences.append("值得注意的是，長天期利率仍高，全球行情仍要對照估值約束。")
    else:
        sentences.append("值得注意的是，這仍是市場狀態觀察，不是已經確認的新趨勢。")
    sentences.append("目前還無法確認這波全球方向能否延續。")
    return "".join(sentences)


def compose_taiwan_market_summary(by_id, owned=None):
    """2–4 sentence Taiwan summary. Owns divergence / flow, not the US rates essay."""
    _ = owned
    pic = market_picture(by_id)
    if not pic["taiex"] and not pic["foreign"]:
        return None
    sentences = []
    if pic["taiwan_divergence"]:
        sentences.append("目前資料顯示，台股與美國半導體走勢出現分歧，台股回落、海外半導體仍強。")
    elif pic["taiex"] and pic["taiex_d"] == "up":
        sentences.append("目前資料顯示，台股價格走高。")
    elif pic["taiex"] and pic["taiex_d"] == "down":
        sentences.append("目前資料顯示，台股價格回落。")
    elif pic["taiex"]:
        sentences.append("目前資料顯示，台股價格可觀察，但尚未形成清楚方向。")
    if pic["outflow"]:
        sentences.append("值得注意的是外資流向轉弱，這比較像跨市場風險偏好落差，而不是已經證實的台灣基本面轉弱。")
        sentences.append("目前還無法確認外資轉弱是短期調節，或已形成持續性改變。")
    elif pic["inflow"]:
        sentences.append("外資維持淨流入，風險偏好尚未明顯轉弱。目前還無法確認台股與海外半導體的相對強弱是否會延續。")
    else:
        sentences.append("目前還無法確認台股與海外半導體的相對強弱是否會延續。")
    return "".join(sentences)


def interpret_market_exec_block(by_id):
    """One Executive market reading in flowing Chinese. Never 'no news today'."""
    pic = market_picture(by_id)
    if not has_global_market_evidence(by_id) and not has_taiwan_market_evidence(by_id):
        return None, None
    if pic["rates"] and (pic["sox"] or pic["nasdaq"]):
        if pic["tech_up"] or (pic["sox_d"] != "down" and pic["nq_d"] != "down"):
            text = (
                "科技股與半導體仍強，但長天期利率仍是高估值科技股的主要約束。"
                "這比較像估值受到利率壓力，而不是 AI 投資邏輯已經反轉。"
                "是否形成新的市場 regime，目前還無法確認。"
            )
            return text, "rates_constraint"
        text = (
            "風險資產與長天期利率同時可觀察，市場還沒有單向的風險偏好結論。"
            "利率約束可能正在被定價，但目前還無法確認這已是市場轉向。"
        )
        return text, "rates_constraint"
    if pic["taiwan_divergence"]:
        text = (
            "台股回落，同時美國半導體仍偏強。"
            "這比較像跨市場強弱分歧，還不是已經確認的台灣風險偏好轉向。"
            "這份分歧會延續或只是短期落後，目前還無法確認。"
        )
        return text, "taiwan_divergence"
    return (
        "現有市場證據可觀察，但沒有形成單一向的投資結論。"
        "目前還無法確認是否已形成新的市場 regime。"
    ), "market_state"


def compose_global_section(by_id, event_items, owned=None):
    if event_items:
        return "今日全球重大投資相關事件如下。", event_items, "event"
    summary = compose_global_market_summary(by_id, owned=owned)
    if summary:
        return summary, [], "market-summary"
    return GLOBAL_INSUFFICIENT, [], "insufficient"


def compose_taiwan_section(by_id, event_items, owned=None):
    if event_items:
        return "今日台灣重大投資相關事件如下。", event_items, "event"
    summary = compose_taiwan_market_summary(by_id, owned=owned)
    if summary:
        return summary, [], "market-summary"
    return TAIWAN_INSUFFICIENT, [], "insufficient"


def build_executive_summary(selected, elevate_packets=None, brief_date=None, relationships=None):
    """Reader-first: events from Global∪Taiwan finals, else one market inference. Never pad to 3."""
    elevate_packets = elevate_packets or []
    _ = relationships
    by_id = selected_map(selected)
    ranked_events = sorted(
        elevate_packets,
        key=_unified_market_importance_sort_key,
    )[:MAX_EXEC_SIGNALS]
    blocks = []
    used_what = set()
    used_why = set()
    if ranked_events and brief_date:
        for packet in ranked_events:
            what = executive_what_happened(packet, brief_date)
            why = executive_why_important(packet, by_id)
            text = interpret_event_block(packet, brief_date, by_id=by_id)
            if not text:
                continue
            what_key = _one_sentence(what or "", 80)
            why_key = _one_sentence(why or "", 80)
            if what_key and what_key in used_what:
                continue
            if why_key and why_key in used_why:
                continue
            used_what.add(what_key)
            used_why.add(why_key)
            blocks.append(text)
            if len(blocks) >= MAX_EXEC_SIGNALS:
                break
        if blocks:
            lines = [f"{index}. {text}" for index, text in enumerate(blocks, start=1)]
            return "\n\n".join(lines), blocks
    if not selected:
        return INSUFFICIENT_BRIEF, []
    text, kind = interpret_market_exec_block(by_id)
    _ = kind
    if text:
        return text, [text]
    return INSUFFICIENT_BRIEF, []


def _today_prose(what, why, next_imp):
    return (
        _ends_period(what)
        + _ends_period(why)
        + ("接下來，" + next_imp.rstrip("。") + "。" if next_imp else "")
    )


def build_today_things(selected, elevate_packets=None, brief_date=None, interpretation_blocks=None, relationships=None):
    """0–3 attention items. Events first; no pad; not Executive Top-3 copy."""
    things = []
    by_id = selected_map(selected)
    elevate_packets = elevate_packets or []
    exec_text = "\n".join(str(x) for x in (interpretation_blocks or []))
    _ = relationships
    pic = market_picture(by_id)

    if elevate_packets and brief_date:
        ranked = sorted(
            elevate_packets,
            key=lambda row: (-_event_rank_score(row), -int(row.get("importance") or 0)),
        )
        seen = set()
        for packet in ranked:
            intel = build_event_intelligence(packet, brief_date, by_id=by_id)
            meaning = intel.get("eventEvidenceMeaning") or {}
            label = _scan_label(packet.get("subject") or packet.get("newsTitle") or "Event")
            what = _one_sentence(
                intel.get("whatChanged") or f"{label}相關討論升溫",
                90,
            )
            why = _one_sentence(
                meaning.get("inference")
                or packet.get("why")
                or "與既有研究方向相關，今天要判斷是否提高投資注意力。",
                100,
            )
            # P2-106: bare subject mention ≠ investment meaning change.
            if _is_weak_today_mention(what, why, meaning=meaning):
                continue
            fp = _today_fingerprint(packet, what)
            if not fp or fp in seen:
                continue
            seen.add(fp)
            next_imp = "確認這則消息是否改變既有持倉或研究假設的機率，而不是把標題當成結論。"
            prose = _today_prose(
                what,
                "對我的投資來說，這比較像需要對照既有研究假設，而不是已經完成的進出場結論。",
                next_imp,
            )
            if why and why not in prose:
                prose = _today_prose(
                    what,
                    "對我的投資來說，" + why.rstrip("。") + "。",
                    next_imp,
                )
            if prose == exec_text or (exec_text and prose in exec_text):
                prose = _today_prose(
                    what,
                    "今天要記住的是這對既有研究假設意味什麼，而不是把報導標題當成結果。",
                    next_imp,
                )
            evidence_ids = list(intel.get("relatedEvidence") or [])[:3]
            if packet.get("eventId"):
                evidence_ids = [packet["eventId"]] + evidence_ids
            evidence_ids = [eid for eid in evidence_ids if eid]
            headline = _today_headline(packet, what)
            item = today_item(
                headline, why, packet.get("source") or "Event",
                evidence_ids, None,
                intelligence=intel, next_implication=next_imp,
                presentation_text=prose,
                what_happened=what,
                next_action=_today_next_action(next_imp),
                evidence_lines=_today_evidence_lines(intel, evidence_ids),
            )
            item["readerProse"] = prose
            item["todayFingerprint"] = fp
            if packet.get("eventId"):
                item["eventRef"] = packet.get("eventId")
            things.append(item)
            if len(things) >= MAX_TODAY_THINGS:
                break
        if things:
            return things[:MAX_TODAY_THINGS]
        # All event candidates were weak/dup — fall through to market attention (0–2), never pad.

    if pic["rates"] and (pic["sox"] or pic["nasdaq"]):
        prose = (
            "科技股仍強，但利率尚未退讓。"
            "這代表目前更值得觀察的是估值能否承受利率環境，而不是急著判斷 AI 趨勢反轉。"
            "接下來看長天期利率與科技股是否持續背離。"
        )
        if prose not in exec_text and exec_text not in prose:
            item = today_item(
                prose, "估值能否承受利率環境，比急著判斷趨勢反轉更重要。",
                "Market", ["US10Y", "SOX"], None,
                next_implication="看長天期利率與科技股是否持續背離。",
                presentation_text=prose,
                what_happened="科技股仍強，但利率尚未退讓。",
                next_action="👁️ 持續注意",
                evidence_lines=["FACT｜US10Y", "FACT｜SOX"],
            )
            item["title"] = "利率 vs 科技股｜估值約束"
            item["readerProse"] = prose
            item["todayFingerprint"] = "market:rates-tech"
            things.append(item)
    if pic["taiwan_divergence"] or pic["outflow"]:
        prose = (
            "台股與海外半導體不同步，且外資轉弱。"
            "這比較像跨市場風險偏好落差，不是已經證實的台灣基本面轉弱。"
            "接下來看外資是否連續流出。"
        )
        if prose not in exec_text and exec_text not in prose:
            item = today_item(
                prose, "跨市場分歧與外資流向，不是已證實的基本面轉弱。",
                "Market", ["TAIEX", "TW_FOREIGN_NET"], None,
                next_implication="看外資是否連續流出。",
                presentation_text=prose,
                what_happened="台股與海外半導體不同步，且外資轉弱。",
                next_action="👁️ 持續注意",
                evidence_lines=["FACT｜TAIEX", "FACT｜TW_FOREIGN_NET"],
            )
            item["title"] = "台股／外資｜跨市場分歧"
            item["readerProse"] = prose
            item["todayFingerprint"] = "market:taiwan-flow"
            things.append(item)
    return things[:MAX_TODAY_THINGS]


def build_macro_lens(selected, elevate_packets=None, brief_date=None, relationships=None, owned=None, executive_packets=None):
    """Next layer after Executive: what the macro backdrop means now. Do not copy Executive."""
    _ = brief_date
    _ = relationships
    owned = owned or set()
    by_id = selected_map(selected)
    pic = market_picture(by_id)
    exec_rows = executive_packets if executive_packets is not None else (elevate_packets or [])
    has_fomc = any(is_significant_macro_rates_event(row) for row in exec_rows)
    observations = []
    if pic["rates"]:
        if has_fomc:
            observations.append(
                "【利率】限制。政策利率已被上調，接下來要看長天期利率與風險資產是否跟著重估，"
                "而不是把會議當日行情直接當成新 regime。"
            )
        elif "rates_constraint" in owned or (pic["rates_d"] == "上升" and pic["tech_up"]):
            observations.append("【利率】限制。長天期利率仍是主要估值約束，目前還無法確認這已是 regime 改變。")
        elif pic["rates_d"] == "上升" and pic["tech_down"]:
            observations.append("【利率】限制。利率上升與股市回落同期，約束可能正在被定價。")
        elif pic["rates_d"] == "回落":
            observations.append("【利率】偏支持。長天期利率回落，估值壓力可能暫時緩解。")
        else:
            observations.append("【利率】中性。利率可觀察，但還不能單獨決定風險資產方向。")
    if pic["oil"]:
        if pic["oil_pressure"]:
            observations.append("【能源】偏限制。油價偏強，是通膨與風險偏好的背景壓力。")
        elif pic["oil_d"] == "回落":
            observations.append("【能源】偏支持。油價回落，通膨背景壓力暫時減輕。")
        else:
            observations.append("【能源】中性。油價可觀察，還不足以單獨解釋股市。")
    if pic["vix"]:
        if pic["vix_stress"] and pic["vix_d"] == "上升":
            vix_val = _item_number(pic["vix"][0]) if pic["vix"] else None
            if vix_val is not None and vix_val >= 25:
                observations.append("【波動】限制。波動升至偏高，風險偏好轉弱的機率上升。")
            else:
                observations.append("【波動】中性。波動略升但仍低，尚未進入恐慌。")
        elif pic["vix_d"] == "回落":
            observations.append("【波動】偏支持。波動回落，顯示市場尚未進入避險。")
        else:
            observations.append("【波動】中性。波動仍低，還不足以定義市場狀態。")
    if not observations:
        observations.append("【宏觀】目前缺少足夠的利率與風險資產證據，無法形成約束判斷。")
    return observations[:3]


def load_calendar_events(root):
    """Read Event Candidates from data/events/calendar/index.json (P2-050)."""
    if not root:
        return []
    index_path = os.path.join(root, CALENDAR_REL, "index.json")
    if not os.path.isfile(index_path):
        return []
    try:
        payload = load_json(index_path)
    except Exception:
        return []
    if not isinstance(payload, dict):
        return []
    events = payload.get("events")
    if isinstance(events, dict):
        rows = list(events.values())
    elif isinstance(events, list):
        rows = events
    else:
        return []
    return [row for row in rows if isinstance(row, dict)]


def key_event_proximity_days(event_date, brief_date):
    """Days from Brief date to event. Date-uncertain → after all dated rows (not interleaved)."""
    day = parse_event_date(event_date)
    brief_day = parse_event_date(brief_date)
    if day is None or brief_day is None:
        # P2-092: UNKNOWN dates sort after every dated upcoming event.
        return 10_000
    return (datetime.date.fromisoformat(day) - datetime.date.fromisoformat(brief_day)).days


def key_event_sort_key(candidate, brief_date):
    """
    Proximity + type + confidence + provenance. No AI ranking.
    P2-092: near dated first; UNKNOWN-date watches before far-dated low-type noise.
    """
    proximity = key_event_proximity_days(candidate.get("eventDate"), brief_date)
    if proximity < 0:
        proximity = 10_000
    event_type = str(candidate.get("eventType") or "other")
    confidence = str(candidate.get("confidence") or "unknown")
    provenance = str(candidate.get("provenance") or "discovery")
    type_rank = KEY_EVENT_TYPE_RANK.get(event_type, 9)
    has_date = key_event_has_reliable_date(candidate)
    if has_date:
        if proximity <= 60:
            bucket = 0
        elif proximity <= 90 and type_rank <= 5:
            bucket = 1
        else:
            # Far-dated or low-type noise — behind UNKNOWN-date central_bank watches.
            bucket = 3
    else:
        bucket = 2
    return (
        bucket,
        proximity if has_date else 0,
        type_rank,
        KEY_EVENT_CONFIDENCE_RANK.get(confidence, 9),
        KEY_EVENT_PROVENANCE_RANK.get(provenance, 9),
        str(candidate.get("eventId") or ""),
    )


def calendar_candidate_eligible(candidate, brief_date):
    """Keep upcoming / date-uncertain only; drop passed and past-dated rows."""
    if not isinstance(candidate, dict):
        return False
    status = str(candidate.get("status") or "").strip()
    if status == "passed":
        return False
    event_date = candidate.get("eventDate")
    day = parse_event_date(event_date)
    brief_day = parse_event_date(brief_date)
    if day is not None and brief_day is not None and day < brief_day:
        return False
    if status in ("upcoming", "date-uncertain"):
        return True
    # Missing status: dated on/after Brief → keep; UNKNOWN date → date-uncertain.
    if day is None:
        return str(event_date or "").strip().upper() in ("", "UNKNOWN")
    return day >= brief_day


# P2-092: current-news headlines must not be presented as calendar upcoming events.
_KEY_EVENT_NEWS_DISGUISE_MARKERS = (
    "rebounds", "rebound", "bounces", "bounce", "jolts", "jolt",
    "slips", "surges", "falls as", "rises as",
    "ahead of", "as taiwan", "stock index",
    "yen ahead", "markets focus on",
)


def key_event_has_reliable_date(candidate):
    return parse_event_date((candidate or {}).get("eventDate")) is not None


def key_event_is_current_news_disguised(candidate):
    """True when title is a news narrative, not a calendar schedule label."""
    title = str((candidate or {}).get("title") or "").strip().lower()
    if not title:
        return False
    if any(marker in title for marker in _KEY_EVENT_NEWS_DISGUISE_MARKERS):
        return True
    return False


def key_event_unknown_date_allowed(candidate):
    """
    P2-092: UNKNOWN-date rows may appear with when=UNKNOWN for high-value watches only.
    Do not use generic corporate/earnings/policy fillers to pad to 5.
    """
    if key_event_is_current_news_disguised(candidate):
        return False
    event_type = str((candidate or {}).get("eventType") or "").strip()
    if event_type == "central_bank":
        return True
    provenance = str((candidate or {}).get("provenance") or "").strip()
    confidence = str((candidate or {}).get("confidence") or "").strip()
    # Official schedule evidence without a parseable day (e.g. BLS CPI page).
    if (
        provenance == "official"
        and confidence == "verified"
        and event_type in ("macro_release", "central_bank", "policy")
    ):
        return True
    return False


def key_event_brief_selectable(candidate, brief_date):
    """Calendar-eligible + Brief quality (dated future, or allowed UNKNOWN-date watch)."""
    if not calendar_candidate_eligible(candidate, brief_date):
        return False
    if key_event_is_current_news_disguised(candidate):
        return False
    if key_event_has_reliable_date(candidate):
        return True
    return key_event_unknown_date_allowed(candidate)


def format_key_event_when(candidate):
    """Date only unless eventTime already present — never invent time or guess a day."""
    day = parse_event_date(candidate.get("eventDate"))
    if day is None:
        return "UNKNOWN"
    time_text = str(candidate.get("eventTime") or "").strip()
    if time_text:
        tz = str(candidate.get("timezone") or "").strip()
        stamp = f"{day} {time_text}"
        return f"{stamp} {tz}".strip() if tz else stamp
    return day


def key_event_why(candidate):
    confidence = str(candidate.get("confidence") or "unknown")
    provenance = str(candidate.get("provenance") or "discovery")
    event_type = str(candidate.get("eventType") or "other")
    if provenance == "official" and confidence == "verified":
        return (
            f"官方來源已確認日程（verified）。類型：{event_type}。"
            "接下來值得注意的事件，不是新聞列表。"
        )
    return (
        f"來源為 Discovery／媒體發現（{provenance}／{confidence}），尚未官方確認；"
        "不得當成已確認事實。類型："
        f"{event_type}。接下來值得注意的事件。"
    )


def calendar_to_key_event_item(candidate):
    confidence = str(candidate.get("confidence") or "unknown")
    provenance = str(candidate.get("provenance") or "discovery")
    verified = provenance == "official" and confidence == "verified"
    title = str(candidate.get("title") or "").strip()
    if not title:
        return None
    if not verified:
        if "尚未官方確認" not in title:
            title = f"{title}（尚未官方確認）"
    status = str(candidate.get("status") or "").strip()
    has_date = key_event_has_reliable_date(candidate)
    if status == "date-uncertain" or not has_date:
        date_status = "unconfirmed"
    elif verified:
        date_status = "confirmed"
    else:
        date_status = "unconfirmed"
    when = format_key_event_when(candidate)
    source = candidate.get("source")
    if source is None or str(source).strip() == "":
        source = "UNKNOWN"
    return {
        "title": title,
        "when": when,
        "whyItMatters": key_event_why(candidate),
        "kind": "calendar-event",
        "dateStatus": date_status,
        "confidence": confidence,
        "provenance": provenance,
        "eventType": str(candidate.get("eventType") or "other"),
        "eventId": str(candidate.get("eventId") or ""),
        "source": source,
        "sourceUrl": candidate.get("sourceUrl"),
        "researchId": None,
    }


def build_key_events_fallback(by_id=None):
    """Legacy watchlist when Calendar Store is empty."""
    pic = market_picture(by_id or {})
    events = [{
        "title": CALENDAR_UNKNOWN_TITLE,
        "when": "",
        "whyItMatters": "Fed、CPI、Employment、EIA 與重要公司日程尚未接入可驗證的事件日曆，因此日期尚未確認。",
        "kind": "calendar-unknown",
        "dateStatus": "unconfirmed",
        "source": None,
        "researchId": None,
    }]
    watches = []
    if pic["rates"] and (pic["sox"] or pic["nasdaq"]):
        watches.append({
            "title": "長天期利率與科技股是否持續背離",
            "when": "持續觀察",
            "whyItMatters": "日期尚未確認。用來判斷利率約束是否開始壓過風險偏好。",
            "kind": "watch",
            "dateStatus": "unconfirmed",
            "source": None,
            "researchId": None,
        })
    if pic["taiwan_divergence"] or pic["outflow"]:
        watches.append({
            "title": "外資是否連續流出",
            "when": "持續觀察",
            "whyItMatters": "日期尚未確認。用來判斷台股落後是短期調節，或風險偏好已改變。",
            "kind": "watch",
            "dateStatus": "unconfirmed",
            "source": None,
            "researchId": None,
        })
    if pic["oil_pressure"]:
        watches.append({
            "title": "油價高檔是否變成通膨敘事",
            "when": "持續觀察",
            "whyItMatters": "日期尚未確認。油價偏強仍是背景壓力，不是已經證實的通膨轉向。",
            "kind": "watch",
            "dateStatus": "unconfirmed",
            "source": None,
            "researchId": None,
        })
    events.extend(watches[:3])
    return events


def build_key_events(brief_date, previous=None, by_id=None, root=None):
    """What to Watch from Calendar Store (P2-050/P2-092). No carry-forward or guessed dates."""
    _ = previous
    calendar_rows = load_calendar_events(root)
    if not calendar_rows:
        return build_key_events_fallback(by_id=by_id)

    # P2-092: single ranked list — near dated first, then allowed UNKNOWN-date watches,
    # then far-dated noise. Never invent dates; never pad with generic UNKNOWN fillers
    # (those fail key_event_brief_selectable).
    selectable = [row for row in calendar_rows if key_event_brief_selectable(row, brief_date)]
    selectable.sort(key=lambda row: key_event_sort_key(row, brief_date))

    items = []
    seen_ids = set()
    seen_titles = set()
    unknown_date_added = 0
    # Soft cap: do not flood Brief with UNKNOWN-date rows after near-term dated events.
    max_unknown_date = 2

    for row in selectable:
        if len(items) >= MAX_KEY_EVENTS:
            break
        is_unknown_date = not key_event_has_reliable_date(row)
        if is_unknown_date:
            if unknown_date_added >= max_unknown_date:
                continue
        event_id = str(row.get("eventId") or "").strip()
        if event_id and event_id in seen_ids:
            continue
        item = calendar_to_key_event_item(row)
        if item is None:
            continue
        if not item.get("title") or not item.get("when") or not item.get("source") or not item.get("confidence"):
            continue
        title_key = str(item.get("title") or "").strip().lower()
        if title_key in seen_titles:
            continue
        if event_id:
            seen_ids.add(event_id)
        seen_titles.add(title_key)
        items.append(item)
        if is_unknown_date:
            unknown_date_added += 1

    return items


def previous_valued_history(root, instrument, as_of):
    """Latest valued history row with asOf strictly before the current observation."""
    if not root or not instrument or not as_of:
        return None
    history_dir = os.path.join(root, "data", "evidence", "history", instrument)
    if not os.path.isdir(history_dir):
        return None
    dated = []
    for name in os.listdir(history_dir):
        if not name.endswith(".json"):
            continue
        stamp = name[:-5]
        if DATE_RE.match(stamp) and stamp < as_of:
            dated.append(stamp)
    if not dated:
        return None
    path = os.path.join(history_dir, sorted(dated)[-1] + ".json")
    try:
        row = load_json(path)
    except Exception:
        return None
    if not isinstance(row, dict) or not is_valued(row):
        return None
    return row


def _parse_temperature_number(value):
    """Parse Evidence numeric / signed / percent-tagged strings; None if unreliable."""
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip()
    if not text or text.upper() == "UNKNOWN":
        return None
    text = text.replace(",", "").rstrip("%").strip()
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def evidence_change_dod_percent(row):
    """Prefer explicit Evidence percentage fields when present on the same observation."""
    if not isinstance(row, dict):
        return None
    for key in ("changeDoDPercent", "changePercent", "pctChangeDoD", "pctChange"):
        if row.get(key) is None:
            continue
        parsed = _parse_temperature_number(row.get(key))
        if parsed is not None:
            return parsed
    return None


def resolve_temperature_changes(root, instrument, row):
    """Return (changeDoD, changeDoDPercent). Prefer Evidence; else same-series prior."""
    if not isinstance(row, dict):
        return None, None

    change = _parse_temperature_number(row.get("changeDoD")) if row.get("changeDoD") is not None else None
    percent = evidence_change_dod_percent(row)
    prior_value = (
        _parse_temperature_number(row.get("priorValue"))
        if row.get("priorValue") is not None
        else None
    )

    as_of = str(row.get("asOf") or "").strip()
    current = _parse_temperature_number(row.get("value"))

    if (change is None or percent is None) and DATE_RE.match(as_of):
        if prior_value is None or change is None:
            prior_row = previous_valued_history(root, instrument, as_of)
            if prior_row is not None and prior_value is None:
                prior_value = _parse_temperature_number(prior_row.get("value"))

    if change is None and current is not None and prior_value is not None:
        change = current - prior_value

    if percent is None and change is not None and prior_value not in (None, 0):
        percent = (change / prior_value) * 100.0

    return change, percent


def resolve_temperature_change_dod(root, instrument, row):
    """Prefer Evidence changeDoD; else current − prior same-series observation."""
    change, _percent = resolve_temperature_changes(root, instrument, row)
    return change


def fmt_change_dod(change, unit):
    """Signed display string for Temperature. None → caller writes UNKNOWN."""
    try:
        number = float(change)
    except (TypeError, ValueError):
        return None
    if unit == "percent":
        return f"{number:+.2f}"
    if unit == "TWD_hundred_million":
        return f"{number:+.1f}億"
    if abs(number) >= 100:
        return f"{number:+,.2f}"
    return f"{number:+.2f}"


def fmt_change_dod_percent(percent):
    """Signed percent display for Temperature. None → caller writes UNKNOWN."""
    try:
        number = float(percent)
    except (TypeError, ValueError):
        return None
    return f"{number:+.2f}%"


def build_market_temperature(by_id, root=None):
    """Detect dashboard: value + changeDoD + changeDoDPercent + asOf."""
    temperature = {}
    unknown_row = {
        "value": "UNKNOWN",
        "changeDoD": "UNKNOWN",
        "changeDoDPercent": "UNKNOWN",
        "asOf": "UNKNOWN",
    }
    for instrument, label in TEMPERATURE_DISPLAY:
        hit = by_id.get(instrument)
        row = (hit.get("row") if isinstance(hit, dict) else None) or {}
        if hit and is_valued(row):
            unit = row.get("unit") or "index"
            number = fmt_number(row.get("value"), unit)
            as_of = str(row.get("asOf") or "").strip() or "UNKNOWN"
            if number is None:
                temperature[label] = dict(unknown_row)
            else:
                change, percent = resolve_temperature_changes(root, instrument, row)
                change_text = fmt_change_dod(change, unit)
                percent_text = fmt_change_dod_percent(percent)
                temperature[label] = {
                    "value": number,
                    "changeDoD": change_text if change_text is not None else "UNKNOWN",
                    "changeDoDPercent": percent_text if percent_text is not None else "UNKNOWN",
                    "asOf": as_of,
                }
        else:
            temperature[label] = dict(unknown_row)
    return temperature


def taiwan_snapshot_items(by_id):
    """Deprecated for the reader layer; market summary replaces snapshot dumps."""
    _ = by_id
    return []


def load_latest_run_meta(root):
    run_dir = latest_run_dir(root)
    if not run_dir:
        return None
    path = os.path.join(run_dir, "run.json")
    if not os.path.isfile(path):
        return None
    try:
        raw = load_json(path)
    except Exception:
        return None
    return raw if isinstance(raw, dict) else None


def resolve_run_date(root):
    meta = load_latest_run_meta(root)
    if not meta:
        fail("no Evidence run found; Brief date must come from this run, not max Evidence asOf")
    expected = meta.get("expectedAsOf")
    if isinstance(expected, str) and DATE_RE.match(expected.strip()):
        return expected.strip()
    fail("Evidence run missing expectedAsOf")


# Rev A2 Morning Brief 基本規格：固定 10 項市場指標（label, evidence instrument, 中文名稱）。
REVA2_MARKET_TABLE_SPEC = (
    ("Dow", "DJI", "道瓊工業指數"),
    ("S&P 500", "SPX", "S&P 500指數"),
    ("Nasdaq", "Nasdaq", "Nasdaq指數"),
    ("SOX", "SOX", "SOX 費城半導體指數"),
    ("TAIEX", "TAIEX", "台灣加權指數"),
    ("WTI", "WTI", "WTI 西德州原油期貨"),
    ("Brent", "Brent", "Brent 布蘭特原油期貨"),
    ("Gold", "Gold", "黃金現貨"),
    ("Bitcoin", "Bitcoin", "幣安交易所Bitcoin價格"),
    ("US10Y", "US10Y", "美國 10 年期公債殖利率"),
)
REVA2_MISSING = "找不到可靠資料／待確認"
REVA2_INTERPRETATION_DISCLAIMER = "僅作資訊整理，不構成投資建議"


def _reva2_is_missing(value):
    if value is None:
        return True
    text = str(value).strip()
    if not text:
        return True
    return text.upper() == "UNKNOWN"


def _reva2_display(value):
    if _reva2_is_missing(value):
        return REVA2_MISSING
    return str(value).strip()


def _reva2_source(hit):
    row = hit.get("row") if isinstance(hit, dict) else None
    if not isinstance(row, dict):
        return REVA2_MISSING
    source = row.get("sourceId") or row.get("source")
    return _reva2_display(source)


def build_reva2_market_table(temperature, by_id):
    """固定 10 項指標；缺漏或 UNKNOWN 明確標示，不猜補。"""
    temperature = temperature if isinstance(temperature, dict) else {}
    by_id = by_id if isinstance(by_id, dict) else {}
    rows = []
    for label, instrument, name in REVA2_MARKET_TABLE_SPEC:
        snapshot = temperature.get(label) if isinstance(temperature.get(label), dict) else {}
        value = _reva2_display(snapshot.get("value"))
        change = _reva2_display(snapshot.get("changeDoD"))
        as_of = _reva2_display(snapshot.get("asOf"))
        source = _reva2_source(by_id.get(instrument))
        missing = (
            value == REVA2_MISSING
            or change == REVA2_MISSING
            or as_of == REVA2_MISSING
            or source == REVA2_MISSING
        )
        rows.append({
            "id": label,
            "name": name,
            "value": value,
            "changeDoD": change,
            "asOf": as_of,
            "source": source,
            "missing": missing,
        })
    return rows


def build_reva2_market_core_summary(summary, table_rows):
    """以既有摘要為一段話重點；資料不完整時明確說明缺漏。"""
    text = str(summary or "").strip()
    if not text:
        text = EXEC_EMPTY
    missing_names = [
        row.get("name") for row in (table_rows or [])
        if isinstance(row, dict) and row.get("missing")
    ]
    if missing_names:
        text = (
            text.rstrip("。")
            + "。市場資訊表缺漏："
            + "、".join(missing_names)
            + "（找不到可靠資料／待確認，未猜補）。"
        )
    return text


def build_reva2_macro_view(lens):
    """保留既有宏觀觀點，並標示「我的判讀」（非投資建議）。"""
    observations = list(lens) if isinstance(lens, list) else []
    if observations:
        body = "".join(str(item).strip() for item in observations if str(item).strip())
    else:
        body = "目前缺少足夠的利率與風險資產證據，無法形成約束判斷。"
    interpretation = (
        "我的判讀："
        + body
        + "（"
        + REVA2_INTERPRETATION_DISCLAIMER
        + "）"
    )
    return {
        "observations": observations,
        "myInterpretation": interpretation,
    }


def build_reva2_news_item(item):
    if not isinstance(item, dict):
        return {
            "title": REVA2_MISSING,
            "source": REVA2_MISSING,
            "when": REVA2_MISSING,
            "summary": REVA2_MISSING,
            "impact": REVA2_MISSING,
        }
    title = item.get("newsTitle") or item.get("title")
    source = item.get("source")
    when = item.get("publishedTime") or item.get("when")
    summary = item.get("whatHappened") or item.get("summary")
    impact = item.get("whyItMatters") or item.get("impact")
    return {
        "title": _reva2_display(title),
        "source": _reva2_display(source),
        "when": _reva2_display(when),
        "summary": _reva2_display(summary),
        "impact": _reva2_display(impact),
    }


def build_reva2_news_top5(items, empty_note):
    rows = [build_reva2_news_item(item) for item in (items or [])[:5]]
    note = None
    if not rows:
        note = empty_note or REVA2_MISSING
    return {"items": rows, "note": note}


def build_reva2_upcoming_notes(events):
    items = []
    for event in (events or []):
        if not isinstance(event, dict):
            continue
        items.append({
            "title": _reva2_display(event.get("title")),
            "when": _reva2_display(event.get("when")),
            "whyItMatters": _reva2_display(event.get("whyItMatters")),
            "eventType": _reva2_display(event.get("eventType")),
            "source": _reva2_display(event.get("source")),
            "dateStatus": _reva2_display(event.get("dateStatus")),
        })
    note = None
    if not items:
        note = "目前沒有可靠的後續事件、財報、央行會議或數據公布提醒。"
    return {"items": items, "note": note}


def build_reva2(summary, temperature, by_id, lens, global_items, taiwan_items, events):
    """每日財經新聞統整指令（Rev A2）六大核心結構。"""
    market_table = build_reva2_market_table(temperature, by_id)
    return {
        "spec": "每日財經新聞統整指令（Rev A2）",
        "marketCoreSummary": build_reva2_market_core_summary(summary, market_table),
        "marketTable": market_table,
        "macroView": build_reva2_macro_view(lens),
        "taiwanTop5": build_reva2_news_top5(taiwan_items, TAIWAN_INSUFFICIENT),
        "globalTop5": build_reva2_news_top5(global_items, GLOBAL_INSUFFICIENT),
        "upcomingNotes": build_reva2_upcoming_notes(events),
    }


def build_brief(root, evidence, previous):
    date = resolve_run_date(root)
    valued = [item for item in evidence.values() if is_valued(item)]
    if not valued:
        fail("no valued Evidence asOf found")
    # P2-MB-F01 Step 2C: reuse Step 2A classify — do not invent a second freshness system.
    freshness = resolve_handoff_freshness(root, date)
    selected, excluded = select_evidence(root, evidence, date)
    by_id = selected_map(selected)

    temperature = build_market_temperature(by_id, root=root)

    # P2-045B/P2-105: market-news layer — Global/Taiwan finals first; Exec derives from them.
    # STALE/INCOMPLETE: still collect honestly; Exec/Today today-class filter prevents fake「今日」.
    market_global_packets = collect_market_section_events(root, date, region="global")
    market_taiwan_packets = collect_market_section_events(root, date, region="taiwan")
    today_packets = collect_today_candidate_events(root, date)
    elevate_packets = list(today_packets)
    executive_packets = collect_executive_events(
        root,
        date,
        section_packets=list(market_global_packets) + list(market_taiwan_packets),
    )

    relationships = build_cross_relationships(by_id)
    summary, exec_blocks = build_executive_summary(
        selected,
        elevate_packets=executive_packets,
        brief_date=date,
        relationships=relationships,
    )
    owned = set()
    if executive_packets or market_global_packets or market_taiwan_packets:
        owned.add("event")
    else:
        _text, kind = interpret_market_exec_block(by_id)
        if kind:
            owned.add(kind)

    lens = build_macro_lens(
        selected,
        elevate_packets=elevate_packets,
        brief_date=date,
        relationships=relationships,
        owned=owned,
        executive_packets=executive_packets,
    )

    global_event_items = []
    for packet in market_global_packets:
        intel = build_event_intelligence(packet, date, by_id=by_id)
        global_event_items.append(event_brief_item(
            packet,
            compact=True,
            intelligence=intel,
        ))
    global_summary, global_items, _global_mode = compose_global_section(
        by_id, global_event_items, owned=owned,
    )

    taiwan_event_items = []
    for packet in market_taiwan_packets:
        intel = build_event_intelligence(packet, date, by_id=by_id)
        taiwan_event_items.append(event_brief_item(
            packet,
            compact=True,
            intelligence=intel,
        ))
    taiwan_summary, taiwan_items, _taiwan_mode = compose_taiwan_section(
        by_id, taiwan_event_items, owned=owned,
    )

    sox = by_id.get("SOX")
    ai_items = []
    # Prefer narrative carry-forward; keep one SOX Evidence link for 031-B, not a quote wall.
    if sox and in_section(sox, "aiIndustryHighlights"):
        number = fmt_number(sox["row"].get("value"), "index")
        if number is not None:
            ai_items.append({
                "title": f"SOX {number}（{as_of_stamp(sox)}）",
                "researchId": sox.get("researchId"),
            })

    prev = previous if isinstance(previous, dict) else {}
    carried_ai = []
    ai_items.extend(carried_ai)

    events = build_key_events(date, previous=prev, by_id=by_id, root=root)
    seen_titles = set()
    deduped_ai = []
    for item in ai_items:
        key = (item.get("title"), item.get("researchId"))
        if key in seen_titles:
            continue
        seen_titles.add(key)
        deduped_ai.append(item)

    things = build_today_things(
        selected,
        elevate_packets=elevate_packets,
        brief_date=date,
        interpretation_blocks=exec_blocks,
        relationships=relationships,
    )
    temperature_note = compose_temperature_note(by_id)

    rev_a2 = build_reva2(
        summary,
        temperature,
        by_id,
        lens,
        global_items,
        taiwan_items,
        events,
    )

    return {
        "date": date,
        "freshness": freshness,
        "executiveSummary": summary,
        "macroDecisionLens": lens,
        "marketTemperature": temperature,
        "marketTemperatureNote": temperature_note,
        "globalMarketAndNews": {"summary": global_summary, "items": global_items},
        "taiwanMarketAndNews": {"summary": taiwan_summary, "items": taiwan_items},
        "aiIndustryHighlights": deduped_ai,
        "upcomingEvents": events,
        "today3Things": things,
        "opportunityRadar": radar_ids(root),
        "opportunityRadarException": False,
        "revA2": rev_a2,
        "_selection": {
            "selected": [item["instrument"] for item in selected],
            "excluded": [item["instrument"] for item in excluded],
            "events": [
                packet["eventId"]
                for packet in (market_global_packets + market_taiwan_packets)
            ],
            "todayEvents": [packet["eventId"] for packet in elevate_packets],
            "executiveEvents": [packet["eventId"] for packet in executive_packets],
            "freshnessStatus": freshness.get("status") if isinstance(freshness, dict) else None,
        },
    }


def main(argv):
    root = os.getcwd()
    args = argv[1:]
    i = 0
    while i < len(args):
        if args[i] == "--root" and i + 1 < len(args):
            root = args[i + 1]
            i += 2
            continue
        fail("unknown argument: " + args[i])
    root = os.path.abspath(root)
    dest = os.path.join(root, "data", "morning-brief.json")
    previous = load_json(dest) if os.path.isfile(dest) else {}
    evidence = load_evidence(root)
    brief = build_brief(root, evidence, previous)
    selection = brief.pop("_selection", {})
    for key in CANONICAL_FIELDS:
        if key not in brief:
            fail("generator omitted canonical field: " + key)
    # freshness is additive canonical (SPEC §7.5); required for honesty, not in legacy CANONICAL_FIELDS.
    if not isinstance(brief.get("freshness"), dict) or not brief["freshness"].get("status"):
        fail("generator omitted canonical freshness")
    write_json(dest, brief)
    print("BRIEF_GEN_OK")
    print("date=" + brief["date"])
    print("runDate=" + brief["date"])
    print("freshness.status=" + str(brief["freshness"].get("status") or ""))
    print("freshness.handoffAsOf=" + str(brief["freshness"].get("handoffAsOf") or ""))
    print("dest=" + dest)
    print("instruments=" + ",".join(sorted(evidence.keys())))
    print("selected=" + ",".join(selection.get("selected") or []))
    print("excluded=" + ",".join(selection.get("excluded") or []))
    print("events=" + ",".join(selection.get("events") or []))
    print("executiveEvents=" + ",".join(selection.get("executiveEvents") or []))
    print("todayEvents=" + ",".join(selection.get("todayEvents") or []))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
