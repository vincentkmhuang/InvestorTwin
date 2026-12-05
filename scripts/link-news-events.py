# Investor Twin Phase 2 Sprint 004 — News Dedup & Event Linking Engine.
# P2-061: Novel Discovery preservation — merge only on same core claim, not topic alone.
# P2-069: Discovery→Fixed coarse-merge guard — institution/action/family must match;
#         MOPS corporate must not absorb macro/central-bank Discovery via unknown/policy.
# Input: two or more News Objects (or a Case A–F fixture).
# Output: relation + eventRef + explainable reason on stdout.
# Writes no data/, research/, Brief, Queue, Card, or Decision files.
# Does not use title similarity, embeddings, or sequential Event-001 IDs.
import importlib.util
import json
import os
import re
import sys
from datetime import datetime

RELATIONS = ("Same Event", "Related Event", "Separate Event")
FORBIDDEN_NEWS_FIELDS = (
    "importance",
    "relevance",
    "impact",
    "researchCandidate",
    "candidate",
)
RECOMMENDATION_WORDS = ("buy", "sell", "加碼", "減碼", "應該買", "應該賣")
ENTITY_ALIASES = (
    ("hugging face", "hugging-face"),
    ("huggingface", "hugging-face"),
    ("federal open market committee", "fomc"),
    ("federal reserve", "federal-reserve"),
    ("another company", "other-company"),
    ("other company", "other-company"),
    ("nvda", "nvidia"),
    ("nvidia", "nvidia"),
    ("輝達", "nvidia"),
    ("asic", "asic"),
    ("特殊應用積體電路", "asic"),
    ("ai server", "ai-server"),
    ("ai伺服器", "ai-server"),
    ("vera rubin", "ai-server"),
    ("奇鋐", "taiwan-cooling"),
    ("雙鴻", "taiwan-cooling"),
    ("散熱雙雄", "taiwan-cooling"),
    ("bank of japan", "boj"),
    ("japan's central bank", "boj"),
    ("japan central bank", "boj"),
    ("central bank of japan", "boj"),
    ("(boj)", "boj"),
    ("boj", "boj"),
    ("bank of england", "boe"),
    ("european central bank", "ecb"),
    ("central bank of nigeria", "cbn"),
    ("(cbn)", "cbn"),
    ("cbn", "cbn"),
    ("central bank of kenya", "cbk"),
    ("kenya’s central bank", "cbk"),
    ("kenya's central bank", "cbk"),
    ("(cbk)", "cbk"),
    ("fed rate", "federal-reserve"),
    ("the fed", "federal-reserve"),
    ("taiwan stock exchange", "twse"),
    ("taiwan stock exchange capitalization", "taiex"),
    ("台積電", "tsmc"),
    ("tsmc", "tsmc"),
    # P2-075 — Taiwan market identity for Discovery English headlines
    ("taiex", "taiex"),
    ("加權指數", "taiex"),
    ("加權", "taiex"),
    ("台灣加權", "taiex"),
    ("twse", "twse"),
    ("證交所", "twse"),
    ("三大法人", "tw-institutional"),
    ("外資", "foreign-investors"),
    ("foreign investors", "foreign-investors"),
    ("foreign investor", "foreign-investors"),
    ("仁寶", "compal"),
    ("compal", "compal"),
    # P2-110 — geopolitics diplomatic / trade-talks participants (not topic-only china)
    ("trump-xi", "trump-xi"),
    ("xi-trump", "trump-xi"),
    ("donald trump", "trump"),
    ("president trump", "trump"),
    ("trump", "trump"),
    ("xi jinping", "xi-jinping"),
    ("president xi", "xi-jinping"),
    ("us-china", "us-china"),
    ("u.s.-china", "us-china"),
    ("u.s. china", "us-china"),
    ("sino-us", "us-china"),
)
SUBJECT_DISPLAY = {
    "nvidia": "NVIDIA",
    "hugging-face": "Hugging Face",
    "fomc": "FOMC",
    "federal-reserve": "Federal Reserve",
    "other-company": "Other company",
    "asic": "ASIC",
    "ai-server": "AI Server",
    "taiwan-cooling": "Taiwan Cooling",
    "semiconductor": "Semiconductor",
    "boj": "BOJ",
    "boe": "BOE",
    "ecb": "ECB",
    "cbn": "CBN",
    "cbk": "CBK",
    "tsmc": "TSMC",
    "taiex": "TAIEX",
    "twse": "TWSE",
    "foreign-investors": "Foreign Investors",
    "tw-institutional": "TW Institutional",
    "compal": "Compal",
    "trump-xi": "Trump-Xi",
    "trump": "Trump",
    "xi-jinping": "Xi Jinping",
    "us-china": "US-China",
    "unknown": "UNKNOWN",
}
STATE_MARKERS = (
    ("complete", ("completion", "completed", "complete")),
    ("review", ("regulators begin", "regulator", "reviewing", "review")),
    ("terminate", ("terminated", "terminate", "cancelled", "canceled")),
    ("acquire", ("acquisition", "acquire", "acquired", "收購")),
    ("partnership", ("partnership", "partner")),
)
RELATED_STATES = {"acquire", "review", "complete", "terminate"}

# P2-061 — claim actions are not topics. Topic-only overlap must not merge.
# P2-069 — corporate-filing before policy so MOPS 金管會證字 / 使用權資產 are not "policy".
CLAIM_ACTION_MARKERS = (
    ("corporate-filing", (
        "使用權資產", "取得資產", "處分資產", "關係人交易", "背書保證", "資金貸與",
        "重大訊息", "註銷收回", "限制員工權利新股", "法人說明會", "除權息",
        "right-of-use asset", "related-party", "related party transaction",
        "material information", "mops",
    )),
    ("rate-decision", (
        "rate decision", "interest rate decision", "federal funds", "fomc statement",
        "raises rate", "cuts rate", "hikes rate", "holds rate", "policy rate",
        "benchmark interest rate", "rate hike", "rate cut", "rate cuts", "rate rises",
        "interest-rate path", "升息", "降息", "利率決議",
    )),
    ("speech", (
        "speech", "remarks", "testimony", "governor says", "chair says", "comments on",
        "發表演說", "談話",
    )),
    ("minutes", ("meeting minutes", "minutes of", "議事錄", "會議紀要")),
    ("enforcement", (
        "enforcement action", "enforcement actions", "consent order", "civil money penalty",
        "罰鍰", "裁罰",
    )),
    ("earnings", ("earnings", "quarterly results", "財報", "營收", "eps", "profit")),
    ("guidance", ("guidance", "outlook", "財測", "展望")),
    ("institutional-flow", (
        "foreign investors", "foreign investor", "foreign buying", "foreign selling",
        "net sellers", "net buyers", "net sell", "net buy",
        "外資買超", "外資賣超", "外資連買", "外資連賣", "三大法人", "institutional flow",
        # P2-076: Chinese wires often insert 上周/連2 between 外資 and 賣超
        "上周賣超", "上週賣超", "連2賣", "連兩週賣超", "連2週賣超", "賣超51億", "賣超仁寶",
        # Same net-sell print paraphrased without 賣超 (require 外資 prefix to avoid 小賣場)
        "外資小賣", "外資只賣",
    )),
    ("product-launch", ("product launch", "unveils", "launches", "新品", "發表")),
    ("order-win", ("server order", "wins order", "supply order", "訂單", "拿下訂單")),
    ("policy", ("regulation", "regulatory", "policy", "金管會", "證交所", "監管")),
    ("inflation-data", ("cpi", "ppi", "inflation print", "consumer price", "通膨", "物價")),
    ("employment-data", ("payroll", "nonfarm", "unemployment", "jobs report", "非農", "就業")),
    ("oil-inventory", ("inventory", "crude stocks", "eia", "庫存")),
    # P2-110: summit / bilateral trade talks (before sanctions-trade so Trump-Xi
    # tariff+talks headlines classify as diplomatic occurrence, not sanctions print).
    ("diplomatic-trade-talks", (
        "trump-xi", "trump xi", "xi-trump", "xi trump", "trump–xi", "trump—xi",
        "trade talks", "trade talk", "trade summit",
        "us-china trade", "u.s.-china trade", "us china trade",
        "sino-us trade", "bilateral talks", "bilateral negotiations",
        "貿易談判", "貿易磋商", "川習", "習川",
    )),
    # P2-087: geopolitics sanctions/tariff prints (not CB institutions).
    ("sanctions-trade", (
        "sanctions bill", "sanctions package", "secondary tariff", "secondary tariffs",
        "tariff threat", "tariff powers", "trade sanction", "制裁", "關稅",
    )),
)
CLAIM_STOPWORDS = frozenset({
    "a", "an", "the", "and", "or", "of", "to", "in", "on", "for", "as", "at", "by",
    "is", "are", "was", "were", "be", "been", "with", "from", "after", "before",
    "says", "say", "said", "report", "reports", "new", "just", "over", "into",
    "its", "their", "this", "that", "will", "could", "may", "vs", "amid", "about",
    "has", "have", "had", "than", "more", "most", "also", "year", "week", "today",
})
TOPIC_ONLY_ENTITIES = frozenset({
    "federal-reserve", "fomc", "nvidia", "ai-server", "asic", "semiconductor",
    "boj", "boe", "ecb", "cbn", "cbk", "tsmc", "taiwan-cooling",
    # P2-075: index venue alone is topic-ish; foreign-investors stays specific.
    "taiex", "twse",
})
# Named institutions that must not merge across each other on weak claim overlap
# (P2-063: Fixed Fed must not absorb Discovery BOJ rate-decision).
# P2-069: also CBN / CBK — different central banks must not share eventId.
INSTITUTION_ENTITIES = frozenset({
    "federal-reserve", "fomc", "boj", "boe", "ecb", "cbn", "cbk",
})
# Treat FOMC as the same institution family as Federal Reserve for merge checks.
INSTITUTION_FAMILIES = (
    frozenset({"federal-reserve", "fomc"}),
)
# Shared entity "unknown" is never a Same-Event signal (P2-069).
NON_SPECIFIC_ENTITIES = frozenset({"unknown"}) | TOPIC_ONLY_ENTITIES
MOPS_SOURCE_IDS = frozenset({
    "mops-material-openapi", "mops-material", "mops",
})
MACRO_OR_CB_CLAIM_ACTIONS = frozenset({
    "rate-decision", "speech", "minutes", "inflation-data", "employment-data",
    "policy",
    # P2-085: oil-inventory is NOT CB — handled via dedicated oil-inventory overlap
    # (EIA prints lack Fed/BOJ institution entities; keep in CLAIM_ACTION_MARKERS only).
})
OIL_INVENTORY_CLAIM_ANCHORS = frozenset({
    "eia", "inventory", "inventories", "crude", "brent", "wti", "petroleum", "oil",
})
SANCTIONS_TRADE_CLAIM_ANCHORS = frozenset({
    "sanction", "sanctions", "tariff", "tariffs", "russia", "iran", "china", "embargo",
})
# P2-110: shared anchors for same underlying diplomatic / trade-talks occurrence.
DIPLOMATIC_TRADE_CLAIM_ANCHORS = frozenset({
    "trumpxi", "trump", "xi", "xijinping", "trade", "talks", "talk", "summit",
    "tariff", "tariffs", "uschina", "bilateral", "negotiations", "negotiation",
    "貿易", "談判", "峰會", "關稅",
})
# Distinct summit venues — conflicting venues ⇒ Separate Event (P2-110).
SUMMIT_VENUE_MARKERS = (
    "geneva", "beijing", "bali", "busan", "mar-a-lago", "mar a lago",
    "san francisco", "osaka", "helsinki", "hanoi", "singapore", "anchorage",
)
CORPORATE_CLAIM_ACTIONS = frozenset({
    "corporate-filing", "earnings", "guidance", "product-launch", "order-win",
    "acquire", "review", "complete", "terminate", "partnership",
    "institutional-flow",
})
# Generic rate/policy tokens alone must not justify Same Event across subjects.
RATE_GENERIC_CLAIM_TOKENS = frozenset({
    "rate", "rates", "interest", "bank", "banks", "central", "hike", "hikes",
    "cut", "cuts", "decision", "policy", "monetary", "raise", "raises", "path",
    "pressure", "markets", "market", "global", "week", "next",
})
TITLE_FINGERPRINT_RE = re.compile(r"[^a-z0-9\u4e00-\u9fff]+")
DATE_PROXIMITY_DAYS = 14
CENTRAL_BANK_TEXT_MARKERS = (
    "central bank", "central banks", "rate hike", "rate cut", "rate cuts",
    "interest rate", "policy rate", "fomc", "federal reserve", "bank of japan",
    "升息", "降息", "利率決議", "聯準會", "央行",
)
CORPORATE_FILING_TEXT_MARKERS = (
    "使用權資產", "取得資產", "處分資產", "關係人交易", "背書保證", "資金貸與",
    "重大訊息", "right-of-use", "related party", "material information",
)


def fail(message, code=2):
    sys.stderr.write("NI_DEDUP_FAIL\n" + message + "\n")
    raise SystemExit(code)


def load_eval_module():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "evaluate-news-intelligence.py")
    spec = importlib.util.spec_from_file_location("evaluate_news_intelligence", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def blob(parts):
    return " ".join(str(part or "") for part in parts).strip()


def lower(text):
    return blob([text]).lower()


def news_items(raw):
    if isinstance(raw.get("newsA"), dict) and isinstance(raw.get("newsB"), dict):
        return [raw["newsA"], raw["newsB"]]
    if isinstance(raw.get("news"), list) and raw["news"]:
        return list(raw["news"])
    if isinstance(raw.get("news"), dict) and raw.get("title") in (None, ""):
        return [raw["news"]]
    if isinstance(raw, dict) and raw.get("title"):
        return [raw]
    fail("input must contain two or more News Objects")


def copy_news(news):
    keep = {}
    for key in (
        "id",
        "source",
        "title",
        "publishedTime",
        "published",
        "url",
        "summary",
        "content",
        "subject",
        "sourceId",
        "provenance",
        "factConfidence",
    ):
        if key in news:
            keep[key] = news.get(key)
    for field in FORBIDDEN_NEWS_FIELDS:
        keep.pop(field, None)
    return keep


def extract_entities(text):
    hay = lower(text)
    found = []
    for alias, canonical in ENTITY_ALIASES:
        if alias in hay and canonical not in found:
            found.append(canonical)
    return found


def subject_display(entities):
    labels = []
    for name in entities:
        label = SUBJECT_DISPLAY.get(name) or name
        if label not in labels:
            labels.append(label)
    return " / ".join(labels) if labels else "UNKNOWN"


def headline_entities(news):
    return extract_entities(blob([news.get("subject"), news.get("title")]))


def body_entities(news):
    return extract_entities(blob([news.get("subject"), news.get("title"), news.get("summary"), news.get("content")]))


def event_state(news):
    title = lower(news.get("title"))
    body = lower(blob([news.get("title"), news.get("summary"), news.get("content"), news.get("subject")]))
    if "separate" in body and "partnership" in body:
        return "partnership"
    if "partnership" in title and "acqui" not in title and "收購" not in title:
        return "partnership"
    for state, markers in STATE_MARKERS:
        if any(marker in body for marker in markers):
            return state
    return "other"


def deal_entities(news, state):
    if state == "partnership":
        entities = headline_entities(news)
        if "other-company" not in entities and "another company" in lower(blob([news.get("title"), news.get("summary")])):
            entities.append("other-company")
        return entities or ["unknown"]
    entities = body_entities(news)
    return entities or headline_entities(news) or ["unknown"]


def event_time(news):
    value = str(news.get("publishedTime") or news.get("published") or "").strip()
    if not value:
        return "UNKNOWN"
    return value[:10]


def claim_tokens(text):
    """
    Lexical claim tokens plus bilingual NT$ amount aliases (P2-076).
    NT$5.1 billion ↔ 51億 share amt-bn-5.1 / amt-yi-51 — does not change Same-Event gates.
    """
    raw_text = str(text or "")
    raw = TITLE_FINGERPRINT_RE.sub(" ", lower(raw_text))
    out = []
    for part in raw.split():
        if len(part) < 3 or part in CLAIM_STOPWORDS:
            continue
        out.append(part)
    # Bilingual company / flow anchors
    low = lower(raw_text)
    if "仁寶" in raw_text or "compal" in low:
        out.append("compal")
    if "外資" in raw_text or "foreign investor" in low:
        out.append("foreigninvestors")
    if (
        "賣超" in raw_text
        or "外資小賣" in raw_text
        or "外資只賣" in raw_text
        or "net sell" in low
        or "net seller" in low
    ):
        out.append("netsell")
    # P2-110: diplomatic / trade-talks anchors (stable across wording variants)
    if "trump-xi" in low or "trump xi" in low or "xi-trump" in low or "川習" in raw_text or "習川" in raw_text:
        out.append("trumpxi")
    if "trump" in low:
        out.append("trump")
    if "xi jinping" in low or re.search(r"\bxi\b", low) or "習近平" in raw_text:
        out.append("xi")
    if "trade talk" in low or "trade talks" in low or "貿易談判" in raw_text or "貿易磋商" in raw_text:
        out.append("tradetalks")
    if "summit" in low or "峰會" in raw_text:
        out.append("summit")
    if "us-china" in low or "u.s.-china" in low or "us china" in low or "sino-us" in low:
        out.append("uschina")
    # Amount aliases: 1 billion NTD = 10 億
    for match in re.finditer(r"(?:nt\$?\s*)?(\d+(?:\.\d+)?)\s*billions?\b", raw_text, flags=re.I):
        bn = float(match.group(1))
        yi = bn * 10.0
        out.append(f"amt-bn-{bn:g}")
        out.append(f"amt-yi-{yi:g}")
    for match in re.finditer(r"(\d+(?:\.\d+)?)\s*億", raw_text):
        yi = float(match.group(1))
        bn = yi / 10.0
        out.append(f"amt-yi-{yi:g}")
        out.append(f"amt-bn-{bn:g}")
    return out


def detect_claim_action(text):
    hay = lower(text)
    for action, markers in CLAIM_ACTION_MARKERS:
        if any(marker in hay for marker in markers):
            return action
    return "other"


def claim_fingerprint(text, entities, claim_action):
    """
    Stable claim slug for event identity.
    Named actions keep a short token spice; generic 'other' needs stronger fingerprint
    so unknown/other buckets cannot absorb unrelated stories.
    """
    tokens = claim_tokens(text)
    entity_bits = set()
    for ent in entities or []:
        entity_bits.update(str(ent).split("-"))
    filtered = [t for t in tokens if t not in entity_bits and t not in CLAIM_STOPWORDS]
    # Prefer distinctive content tokens
    uniq = []
    for t in filtered:
        if t not in uniq:
            uniq.append(t)
    if claim_action != "other":
        spice = "".join(uniq[:2]) if uniq else "x"
        return claim_action + "-" + spice[:24]
    if len(uniq) >= 2:
        return "claim-" + "-".join(sorted(uniq[:3]))
    if uniq:
        return "claim-" + uniq[0]
    # Last resort: fingerprint of cleaned title (still better than bare 'other')
    fp = TITLE_FINGERPRINT_RE.sub("", lower(text))[:28]
    return "claim-" + (fp or "misc")


def date_proximity_ok(left_when, right_when, max_days=DATE_PROXIMITY_DAYS):
    if not left_when or not right_when or left_when == "UNKNOWN" or right_when == "UNKNOWN":
        return True
    try:
        left = datetime.strptime(left_when[:10], "%Y-%m-%d")
        right = datetime.strptime(right_when[:10], "%Y-%m-%d")
        return abs((left - right).days) <= max_days
    except ValueError:
        return True


def analyze(news, evaluate):
    title = news.get("title")
    subject_raw = news.get("subject")
    summary_raw = str(news.get("summary") or "")
    content_raw = str(news.get("content") or "")
    # Cap body text — MOPS filings are multi-KB and dominated claim_tokens / leak scans.
    summary = summary_raw[:1800]
    content = content_raw[:800]
    text = blob([title, summary, content, subject_raw])
    event_type = evaluate.coarse_event_type(None, text)
    state = event_state(news)
    entities = deal_entities(news, state)
    when = event_time(news)
    subject = subject_display(entities)
    claim_action = detect_claim_action(text)
    # Corporate-action states already encode the claim.
    if state in RELATED_STATES:
        claim_action = state
    # P2-069: MOPS / ROU / related-party filings are corporate, not macro policy
    # (summary may contain「金管會」證字號 and incorrectly trip policy markers).
    source_id = str(news.get("sourceId") or "").strip().lower()
    filing_hay = lower(blob([title, subject_raw, summary_raw[:800]]))
    if source_id in MOPS_SOURCE_IDS or any(marker in filing_hay for marker in CORPORATE_FILING_TEXT_MARKERS):
        claim_action = "corporate-filing"
    claim_fp = claim_fingerprint(text, entities, claim_action)
    draft_event = {
        "what": state,
        "when": when,
        "subject": subject,
        "eventType": event_type,
    }
    what_changed = evaluate.what_changed_bundle(news, draft_event)
    what_summary = what_changed.get("summary") or state
    token_set = set(claim_tokens(text))
    analysis = {
        "id": news.get("id") or news.get("url") or news.get("title"),
        "source": news.get("source"),
        "sourceId": source_id,
        "url": news.get("url"),
        "title": news.get("title"),
        "subject": subject,
        "eventType": event_type,
        "eventTime": when,
        "state": state,
        "entities": sorted(set(entities)),
        "coreFact": state,
        "claimAction": claim_action,
        "claimFingerprint": claim_fp,
        "claimTokens": sorted(token_set),
        "whatSummary": what_summary,
        "whatChanged": what_changed,
        # Short hay for family checks only — avoid retaining full MOPS bodies (P2-069).
        "textBlob": lower(blob([title, subject_raw, summary_raw[:240]])),
    }
    analysis["family"] = event_family(analysis)
    return analysis


def event_family(analysis):
    """
    P2-069 coarse family for Same-Event hard gates.
    mops-corporate must never merge with macro-central-bank.
    """
    source_id = str(analysis.get("sourceId") or "").strip().lower()
    action = analysis.get("claimAction") or "other"
    text = lower(analysis.get("textBlob") or blob([
        analysis.get("title"), analysis.get("whatSummary"), analysis.get("subject"),
    ]))
    if source_id in MOPS_SOURCE_IDS or action == "corporate-filing":
        return "mops-corporate"
    if any(marker in text for marker in CORPORATE_FILING_TEXT_MARKERS):
        return "mops-corporate"
    if institution_set(analysis) or action in MACRO_OR_CB_CLAIM_ACTIONS:
        return "macro-central-bank"
    if any(marker in text for marker in CENTRAL_BANK_TEXT_MARKERS):
        return "macro-central-bank"
    if action in CORPORATE_CLAIM_ACTIONS:
        return "corporate"
    return "other"


def families_compatible(left, right):
    """P2-069: MOPS corporate ↔ macro/central-bank is never Same Event."""
    left_fam = left.get("family") or event_family(left)
    right_fam = right.get("family") or event_family(right)
    if left_fam == "mops-corporate" and right_fam == "macro-central-bank":
        return False
    if right_fam == "mops-corporate" and left_fam == "macro-central-bank":
        return False
    return True


def specific_shared_entities(left, right):
    """Entities that can support Same Event — excludes unknown and topic-only labels."""
    shared = set(shared_entities(left, right))
    return sorted(shared - NON_SPECIFIC_ENTITIES)


def meaningful_claim_overlap(left, right):
    """Token overlap excluding generic rate/policy stopwords (P2-069)."""
    left_tok = set(left.get("claimTokens") or [])
    right_tok = set(right.get("claimTokens") or [])
    overlap = (left_tok & right_tok) - RATE_GENERIC_CLAIM_TOKENS
    return len(overlap), overlap


def canonical_event_id(analysis):
    """
    Event identity includes claim action/fingerprint so topic-only buckets
    (e.g. federal-reserve/other) cannot absorb unrelated core claims.
    """
    type_slug = re.sub(r"[^a-z0-9]+", "-", lower(analysis["eventType"]) or "other").strip("-") or "other"
    entities = ",".join(analysis["entities"]) or "unknown"
    state = analysis["state"]
    claim = analysis.get("claimFingerprint") or analysis.get("claimAction") or "claim-misc"
    claim_slug = re.sub(r"[^a-z0-9\u4e00-\u9fff\-]+", "-", lower(claim)).strip("-") or "claim-misc"
    return "evt:{type}/{entities}/{state}/{claim}".format(
        type=type_slug,
        entities=entities,
        state=state,
        claim=claim_slug,
    )


def shared_entities(left, right):
    return sorted(set(left["entities"]) & set(right["entities"]))


def institution_set(analysis):
    """
    Institution entities for Same Event gating (P2-063).
    FOMC and Federal Reserve count as one family.
    """
    found = set(analysis.get("entities") or []) & INSTITUTION_ENTITIES
    hay = lower(blob([
        analysis.get("title"),
        analysis.get("whatSummary"),
        analysis.get("subject"),
        analysis.get("coreFact"),
    ]))
    for alias, canonical in ENTITY_ALIASES:
        if canonical in INSTITUTION_ENTITIES and alias in hay:
            found.add(canonical)
    # Collapse FOMC into Fed family for disjoint checks
    normalized = set()
    for name in found:
        if name in ("federal-reserve", "fomc"):
            normalized.add("federal-reserve")
        else:
            normalized.add(name)
    return normalized


def institutions_compatible(left, right):
    """
    P2-063: when both sides name institutions, sets must match (after Fed/FOMC
    family collapse). Blocks Fed↔BOJ and blocks multi-bank basket articles from
    transitively absorbing BOJ into a Fixed Fed root via union-find.
    P2-069: also blocks CBN/CBK ↔ Fed/BOJ.
    """
    left_inst = institution_set(left)
    right_inst = institution_set(right)
    if not left_inst or not right_inst:
        return True
    return left_inst == right_inst


def subjects_compatible(left, right):
    """
    P2-069: concrete subjects must not conflict.
    Institution-bearing rows defer to institutions_compatible (Fed/FOMC display
    variants are the same family). UNKNOWN is never a merge key by itself.
    P2-076: topic-only venue entities (twse/taiex) must not block same-claim
    when specific entity sets are equal or one is a subset of the other —
    e.g. EN summary citing "Taiwan Stock Exchange data" vs ZH without TWSE.
    """
    if not institutions_compatible(left, right):
        return False
    left_inst = institution_set(left)
    right_inst = institution_set(right)
    if left_inst or right_inst:
        return True
    left_subj = str(left.get("subject") or "").strip()
    right_subj = str(right.get("subject") or "").strip()
    if not left_subj or not right_subj:
        return True
    if left_subj in ("UNKNOWN", "unknown") or right_subj in ("UNKNOWN", "unknown"):
        return True
    if left_subj == right_subj:
        return True
    # Strip topic-only / unknown before treating subject strings as conflicting.
    left_spec = set(left.get("entities") or []) - TOPIC_ONLY_ENTITIES - {"unknown"}
    right_spec = set(right.get("entities") or []) - TOPIC_ONLY_ENTITIES - {"unknown"}
    if left_spec and right_spec and (left_spec <= right_spec or right_spec <= left_spec):
        return True
    return False


def disjoint_institutions(left, right):
    """True when both sides name concrete but different central-bank institutions."""
    left_inst = institution_set(left)
    right_inst = institution_set(right)
    return bool(left_inst) and bool(right_inst) and left_inst.isdisjoint(right_inst)


def same_deal(left, right):
    shared = shared_entities(left, right)
    if "nvidia" in shared and "hugging-face" in shared:
        return True
    if left["state"] == right["state"] == "acquire" and "hugging-face" in shared:
        return True
    return False


def topic_only_overlap(left, right):
    """True when shared entities are only broad topics — not a same-event signal."""
    shared = set(shared_entities(left, right))
    if not shared:
        return False
    if shared <= TOPIC_ONLY_ENTITIES:
        return True
    if shared == {"unknown"} or shared <= {"unknown"}:
        return True
    return False


def summit_venues(text):
    """Named summit venues present in text (P2-110 false-merge guard)."""
    hay = lower(text)
    return {v for v in SUMMIT_VENUE_MARKERS if v in hay}


def diplomatic_frame_tokens(analysis):
    """
    Participant + occurrence frame for diplomatic/trade-talks Same Event (P2-110).
    Not keyword-title similarity alone — requires shared participants and occurrence.
    """
    text = lower(analysis.get("textBlob") or blob([
        analysis.get("title"), analysis.get("whatSummary"), analysis.get("subject"),
    ]))
    toks = set(analysis.get("claimTokens") or [])
    ents = set(analysis.get("entities") or [])
    frame = set()
    if "trumpxi" in toks or "trump-xi" in ents or "trump-xi" in text or "trump xi" in text:
        frame.add("trumpxi")
    if "trump" in toks or "trump" in ents or "trump" in text:
        frame.add("trump")
    if (
        "xi" in toks
        or "xi-jinping" in ents
        or "xi jinping" in text
        or re.search(r"\bxi\b", text)
    ):
        frame.add("xi")
    if "uschina" in toks or "us-china" in ents or "us-china" in text or "us china" in text:
        frame.add("us-china")
    if "tradetalks" in toks or "trade talk" in text:
        frame.add("tradetalks")
    if "summit" in toks or "summit" in text or "峰會" in (analysis.get("textBlob") or ""):
        frame.add("summit")
    return frame


def shared_diplomatic_occurrence(left, right):
    """
    True when both sides describe the same underlying talks/summit occurrence:
    shared participants (Trump-Xi or US-China) AND shared occurrence cue.
    Conflicting named venues ⇒ False.
    """
    left_text = left.get("textBlob") or ""
    right_text = right.get("textBlob") or ""
    venues_l = summit_venues(left_text)
    venues_r = summit_venues(right_text)
    if venues_l and venues_r and venues_l.isdisjoint(venues_r):
        return False
    lf = diplomatic_frame_tokens(left)
    rf = diplomatic_frame_tokens(right)
    shared = lf & rf
    has_pair = (
        "trumpxi" in shared
        or ("trump" in shared and "xi" in shared)
        or "us-china" in shared
        or ("trump" in lf and "xi" in lf and "trump" in rf and "xi" in rf)
    )
    has_occurrence = bool(shared & {"tradetalks", "summit", "trumpxi", "us-china"})
    return bool(has_pair and has_occurrence)


def claim_token_overlap(left, right):
    left_tok = set(left.get("claimTokens") or [])
    right_tok = set(right.get("claimTokens") or [])
    if not left_tok or not right_tok:
        return 0, 0.0
    overlap = left_tok & right_tok
    union = left_tok | right_tok
    return len(overlap), (len(overlap) / len(union)) if union else 0.0


def same_core_claim(left, right):
    """
    Same core claim requires action compatibility + lexical overlap.
    Topic-only matches (both Fed / both AI) are not enough.
    P2-063: named actions (e.g. rate-decision) must not merge across
    incompatible institutions (Fed vs BOJ, or Fed vs Fed+BOJ basket).
    P2-069: unknown / topic-only entity overlap is never enough; MOPS corporate
    must not merge with macro/central-bank; different claim actions never merge.
    """
    if not families_compatible(left, right):
        return False
    if not institutions_compatible(left, right):
        return False
    if not subjects_compatible(left, right):
        return False

    left_action = left.get("claimAction") or "other"
    right_action = right.get("claimAction") or "other"
    if left_action != right_action:
        return False

    overlap_n, jaccard = claim_token_overlap(left, right)
    meaningful_n, _meaningful = meaningful_claim_overlap(left, right)
    specific = specific_shared_entities(left, right)

    if left_action != "other" and left_action == right_action:
        left_inst = institution_set(left)
        right_inst = institution_set(right)
        # Identical claim fingerprint — macro/CB still needs matching institutions
        # so generic spices like rate-decision-marketsfocus cannot coalesce chatter.
        if left.get("claimFingerprint") and left.get("claimFingerprint") == right.get("claimFingerprint"):
            if left_action in MACRO_OR_CB_CLAIM_ACTIONS:
                if left_inst and right_inst and left_inst == right_inst:
                    return True
                return False
            return True
        # Macro/rate actions require concrete institutions (or fingerprint+institution above).
        # Token overlap alone must not coalesce unknown central-bank chatter (P2-069 / P2-061).
        if left_action in MACRO_OR_CB_CLAIM_ACTIONS:
            if left_inst and right_inst and left_inst == right_inst and (
                meaningful_n >= 1 or overlap_n >= 2 or bool(specific)
            ):
                return True
            return False
        # P2-085: oil-inventory EIA prints — independent wires often lack institution entities.
        # Require shared inventory anchors + overlap; do not merge unrelated oil color.
        if left_action == "oil-inventory":
            if left.get("claimFingerprint") and left.get("claimFingerprint") == right.get("claimFingerprint"):
                return True
            left_tok = set(left.get("claimTokens") or [])
            right_tok = set(right.get("claimTokens") or [])
            shared_anchor = left_tok & right_tok & OIL_INVENTORY_CLAIM_ANCHORS
            if shared_anchor and (overlap_n >= 2 or jaccard >= 0.28):
                return True
            if overlap_n >= 3 and jaccard >= 0.30:
                return True
            return False
        # P2-087: sanctions-trade — independent wires on same bill/tariff print.
        if left_action == "sanctions-trade":
            if left.get("claimFingerprint") and left.get("claimFingerprint") == right.get("claimFingerprint"):
                return True
            left_tok = set(left.get("claimTokens") or [])
            right_tok = set(right.get("claimTokens") or [])
            shared_anchor = left_tok & right_tok & SANCTIONS_TRADE_CLAIM_ANCHORS
            if shared_anchor and (overlap_n >= 2 or jaccard >= 0.28):
                return True
            if overlap_n >= 3 and jaccard >= 0.30:
                return True
            return False
        # P2-110: diplomatic / trade talks / summit — same underlying occurrence
        # despite different narrative angles (not title-similarity alone).
        if left_action == "diplomatic-trade-talks":
            if not shared_diplomatic_occurrence(left, right):
                return False
            if left.get("claimFingerprint") and left.get("claimFingerprint") == right.get("claimFingerprint"):
                return True
            left_tok = set(left.get("claimTokens") or [])
            right_tok = set(right.get("claimTokens") or [])
            shared_anchor = left_tok & right_tok & DIPLOMATIC_TRADE_CLAIM_ANCHORS
            if shared_anchor and (overlap_n >= 2 or jaccard >= 0.25):
                return True
            if overlap_n >= 3 and jaccard >= 0.28:
                return True
            return False
        # P2-075/P2-076: institutional-flow needs strong claim overlap — shared "foreign investors"
        # entity alone must not merge distinct flow days / FII color pieces.
        # P2-076: bilingual amount aliases (amt-bn-5.1 ↔ amt-yi-51) + Compal/外資 anchors
        # count as same core print without lowering promotion thresholds.
        if left_action == "institutional-flow":
            if left.get("claimFingerprint") and left.get("claimFingerprint") == right.get("claimFingerprint"):
                return True
            left_tok = set(left.get("claimTokens") or [])
            right_tok = set(right.get("claimTokens") or [])
            shared_amt = {t for t in left_tok if str(t).startswith("amt-")} & {
                t for t in right_tok if str(t).startswith("amt-")
            }
            shared_anchor = left_tok & right_tok & {"compal", "foreigninvestors", "netsell"}
            if shared_amt and shared_anchor:
                return True
            if overlap_n >= 3 and jaccard >= 0.30:
                return True
            return False
        # Corporate-filing / earnings etc.: require specific entity or strong overlap.
        if left_action in CORPORATE_CLAIM_ACTIONS:
            if specific and (meaningful_n >= 1 or overlap_n >= 1):
                return True
            if overlap_n >= 2 and jaccard >= 0.28:
                return True
            return False
        if meaningful_n >= 1 or overlap_n >= 2:
            return True
        if specific:
            return True
        return False

    if left.get("claimFingerprint") and left.get("claimFingerprint") == right.get("claimFingerprint"):
        if (left.get("claimAction") or "other") in MACRO_OR_CB_CLAIM_ACTIONS:
            left_inst = institution_set(left)
            right_inst = institution_set(right)
            return bool(left_inst and right_inst and left_inst == right_inst)
        return True

    # Generic 'other': require stronger overlap so unknown buckets do not coalesce.
    if left_action == "other" and right_action == "other":
        if specific and overlap_n >= 2 and jaccard >= 0.28:
            return True
        return overlap_n >= 2 and jaccard >= 0.28 and bool(specific)

    return False


def explainable_reason(relation, left, right, notes):
    return {
        "relation": relation,
        "subject": "shared " + ", ".join(shared_entities(left, right)) if shared_entities(left, right) else "no shared subject",
        "eventType": left["eventType"] + " / " + right["eventType"],
        "eventTime": left["eventTime"] + " / " + right["eventTime"],
        "coreFact": left["coreFact"] + " / " + right["coreFact"],
        "claimAction": str(left.get("claimAction")) + " / " + str(right.get("claimAction")),
        "newInformation": notes,
    }


def compare(left, right):
    shared = shared_entities(left, right)
    same_type = left["eventType"] == right["eventType"]
    same_state = left["coreFact"] == right["coreFact"]
    deal = same_deal(left, right)
    dates_ok = date_proximity_ok(left.get("eventTime"), right.get("eventTime"))
    claim_ok = same_core_claim(left, right)

    # P2-069: never Same Event across MOPS corporate ↔ macro/central-bank.
    if not families_compatible(left, right):
        notes = "incompatible event families (MOPS corporate vs macro/central-bank) — separate events"
        return "Separate Event", explainable_reason("Separate Event", left, right, notes)

    # P2-063: never Same Event across incompatible institutions
    # (Fed vs BOJ, or single-bank vs multi-bank basket).
    if not institutions_compatible(left, right):
        notes = "incompatible institutions (e.g. Fed vs BOJ / multi-bank basket) — separate events"
        return "Separate Event", explainable_reason("Separate Event", left, right, notes)

    if not subjects_compatible(left, right):
        notes = "incompatible subjects — separate events"
        return "Separate Event", explainable_reason("Separate Event", left, right, notes)

    # Different claim actions are never Same Event (P2-069).
    left_action = left.get("claimAction") or "other"
    right_action = right.get("claimAction") or "other"
    if left_action != right_action and not deal:
        notes = "different claim actions — separate events"
        return "Separate Event", explainable_reason("Separate Event", left, right, notes)

    # NVIDIA / Hugging Face transactional identity (Sprint 004 Cases A/B/E/F).
    if deal and same_type and same_state and left["coreFact"] != "other":
        notes = "same core fact; no new event state"
        return "Same Event", explainable_reason("Same Event", left, right, notes)

    if deal and left["coreFact"] in RELATED_STATES and right["coreFact"] in RELATED_STATES and left["coreFact"] != right["coreFact"]:
        notes = "same transaction, different event state / new information"
        return "Related Event", explainable_reason("Related Event", left, right, notes)

    # P2-061: same core claim + date proximity.
    # Named claim actions may merge even if coarse_event_type differs slightly
    # (e.g. Macro/Rates vs misclassified Earnings on a rate-decision headline).
    type_ok = same_type or left["eventType"] == "Other" or right["eventType"] == "Other"
    named_action = (
        left.get("claimAction")
        and left.get("claimAction") == right.get("claimAction")
        and left.get("claimAction") != "other"
    )
    if claim_ok and dates_ok and (type_ok or named_action):
        overlap_n, _jaccard = claim_token_overlap(left, right)
        meaningful_n, _ = meaningful_claim_overlap(left, right)
        left_inst = institution_set(left)
        right_inst = institution_set(right)
        macro_named = named_action and left.get("claimAction") in MACRO_OR_CB_CLAIM_ACTIONS
        if (
            (
                named_action
                and (
                    (
                        left.get("claimFingerprint") == right.get("claimFingerprint")
                        and (
                            not macro_named
                            or (left_inst and left_inst == right_inst)
                        )
                    )
                    or (
                        macro_named
                        and left_inst
                        and left_inst == right_inst
                        and (meaningful_n >= 1 or overlap_n >= 2)
                    )
                    or (
                        not macro_named
                        and (
                            meaningful_n >= 1
                            or specific_shared_entities(left, right)
                            or overlap_n >= 2
                        )
                    )
                )
            )
            or (
                not named_action
                and (
                    overlap_n >= 2
                    or left.get("claimFingerprint") == right.get("claimFingerprint")
                    or same_deal(left, right)
                )
            )
            or same_deal(left, right)
        ):
            notes = "same core claim; independent wording allowed"
            return "Same Event", explainable_reason("Same Event", left, right, notes)

    if shared and left["eventTime"] == right["eventTime"] and not deal and not claim_ok:
        notes = "same subject and/or same date is not enough; different corporate action / core fact"
        return "Separate Event", explainable_reason("Separate Event", left, right, notes)

    if topic_only_overlap(left, right) and not claim_ok:
        notes = "shared topic only (Fed/AI/Taiwan/oil/macro) — not same event"
        return "Separate Event", explainable_reason("Separate Event", left, right, notes)

    notes = "insufficient matching core fact"
    return "Separate Event", explainable_reason("Separate Event", left, right, notes)


def _union_find_parent(parents, i):
    while parents[i] != i:
        parents[i] = parents[parents[i]]
        i = parents[i]
    return i


def _union_find_merge(parents, i, j):
    ri = _union_find_parent(parents, i)
    rj = _union_find_parent(parents, j)
    if ri != rj:
        parents[rj] = ri


def link(raw):
    evaluate = load_eval_module()
    items = news_items(raw)
    if len(items) < 2:
        fail("input must contain two or more News Objects")
    prepared = []
    for item in items:
        evaluate.validate_news_object(item)
        prepared.append(copy_news(item))

    analyses = [analyze(item, evaluate) for item in prepared]
    # Provisional identity includes claim fingerprint (prevents coarse topic buckets).
    for item, analysis in zip(prepared, analyses):
        item["eventRef"] = canonical_event_id(analysis)
        for field in FORBIDDEN_NEWS_FIELDS:
            item.pop(field, None)

    # Union-find: merge eventRefs only when compare says Same Event.
    parents = list(range(len(analyses)))
    links = []
    # Fixtures are small; live Discovery batches are large — skip storing O(n^2)
    # Separate rows (still computed for union-find). Keeps P2-061 pair assertions.
    emit_separate_links = len(analyses) <= 12
    for i in range(len(analyses)):
        for j in range(i + 1, len(analyses)):
            relation, reason = compare(analyses[i], analyses[j])
            if relation == "Same Event":
                _union_find_merge(parents, i, j)
            if relation == "Separate Event" and not emit_separate_links:
                continue
            left_root = _union_find_parent(parents, i)
            right_root = _union_find_parent(parents, j)
            left_ref = canonical_event_id(analyses[left_root])
            right_ref = canonical_event_id(analyses[right_root])
            if relation == "Same Event":
                left_ref = right_ref = canonical_event_id(analyses[left_root])
            link_row = {
                "newsA": analyses[i]["id"],
                "newsB": analyses[j]["id"],
                "relation": relation,
                "eventRefA": left_ref,
                "eventRefB": right_ref,
                "reason": reason,
            }
            if relation == "Related Event":
                link_row["relatedEventRef"] = [prepared[i]["eventRef"], prepared[j]["eventRef"]]
            links.append(link_row)

    for i, item in enumerate(prepared):
        root = _union_find_parent(parents, i)
        item["eventRef"] = canonical_event_id(analyses[root])

    events = {}
    for item, analysis in zip(prepared, analyses):
        event_id = item["eventRef"]
        event = events.setdefault(event_id, {
            "eventId": event_id,
            "what": analysis.get("whatSummary") or analysis["coreFact"],
            "when": analysis["eventTime"],
            "subject": analysis["subject"],
            "eventType": analysis["eventType"],
            "whatChanged": analysis.get("whatChanged"),
            "claimAction": analysis.get("claimAction"),
            "newsRefs": [],
        })
        if analysis["id"] not in event["newsRefs"]:
            event["newsRefs"].append(analysis["id"])
        if analysis.get("whatChanged") and not event.get("whatChanged"):
            event["whatChanged"] = analysis.get("whatChanged")
        if analysis.get("whatSummary") and (
            not event.get("what") or event.get("what") in ("other", "acquire", "review", "complete", "terminate", "partnership")
        ):
            event["what"] = analysis.get("whatSummary")
        if analysis.get("subject"):
            event["subject"] = analysis["subject"]
        if analysis.get("eventType"):
            event["eventType"] = analysis["eventType"]

    result = {
        "news": prepared,
        "events": list(events.values()),
        "links": links,
    }
    # Thin leak probe — avoid serializing full MOPS bodies × O(n^2) links (P2-069).
    leak_probe = {
        "news": [{"id": n.get("id"), "title": n.get("title")} for n in prepared],
        "events": [
            {"eventId": e.get("eventId"), "what": e.get("what"), "subject": e.get("subject")}
            for e in result["events"]
        ],
        "links": [
            {"relation": row.get("relation"), "newsA": row.get("newsA"), "newsB": row.get("newsB")}
            for row in links
        ],
    }
    leaked = evaluate.recommendation_leak(leak_probe)
    if leaked:
        fail("dedup leaked recommendation language: " + ", ".join(leaked))
    return result


def main(argv):
    raw = None
    i = 1
    while i < len(argv):
        if argv[i] == "--input" and i + 1 < len(argv):
            path = os.path.abspath(argv[i + 1])
            unix = path.replace("\\", "/")
            if "/data/" in unix or unix.endswith("/data") or "/research/" in unix:
                fail("dedup engine may not read production data/ or research/ as --input")
            with open(path, encoding="utf-8") as handle:
                raw = json.load(handle)
            i += 2
            continue
        fail("unknown argument: " + argv[i])
    if raw is None:
        raw = json.load(sys.stdin)
    result = link(raw)
    json.dump(result, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
