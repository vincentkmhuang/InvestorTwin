#!/usr/bin/env python3
"""Investor Twin — Research Queue Pre-Screen Runner (D-015, Option A).

Zero external pip dependencies. Strictly READ-ONLY:
  - Dynamically loads workflows/research-queue/skills/pre-queue-screen/SKILL.md
    AND reuses workflows/market-research/skills/dna-candidate-filter/SKILL.md.
  - Checks existing data/research-queue.json & research/*/card.json for duplicates.
  - Runs 2-stage Gemini REST (Stage 1: Google Search Grounding; Stage 2: JSON extraction)
    OR accepts --fixture-json for deterministic offline testing.
  - Enforces deterministic guardrails:
      * Company violating Handbook 4.5 exclusion -> forced verdict = "REJECT".
      * Validated enums, 4-class evidence separation, sanitized slug, zero BUY/SELL text.
  - NEVER mutates data/research-queue.json or research/. Writing requires explicit Human Gate click.
"""
from __future__ import annotations

import datetime
import glob
import json
import os
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_MODEL = "gemini-3.8-flash"
GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
TAIPEI_TZ = datetime.timezone(datetime.timedelta(hours=8))

VALID_VERDICTS = ("ADMIT", "BORDERLINE", "REJECT")
VALID_INPUT_TYPES = ("company", "theme")
VALID_DNA_STATUS = ("PASS", "BORDERLINE", "FAIL", "UNKNOWN")
EVIDENCE_CLASSES = ("FACT", "ESTIMATE", "INFERENCE", "UNKNOWN")


def taipei_today() -> str:
    return datetime.datetime.now(TAIPEI_TZ).strftime("%Y-%m-%d")


def load_json(path: str, default=None):
    if not path or not os.path.isfile(path):
        return default
    with open(path, encoding="utf-8-sig") as handle:
        return json.load(handle)


def load_env_file(root: str) -> dict:
    out = {}
    for fn in (".env.local", ".env"):
        p = os.path.join(root, fn)
        if not os.path.isfile(p):
            continue
        try:
            for raw in open(p, encoding="utf-8-sig"):
                line = raw.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k, v = k.strip(), v.strip().strip('"').strip("'")
                if k and v and k not in out:
                    out[k] = v
        except OSError:
            continue
    return out


def resolve_api_key(root: str) -> str:
    env_key = str(os.environ.get("GEMINI_API_KEY") or "").strip()
    if env_key:
        return env_key
    return str(load_env_file(root).get("GEMINI_API_KEY") or "").strip()


def resolve_model(root: str, cli_model: str | None = None) -> str:
    if cli_model and cli_model.strip():
        return cli_model.strip()
    env_m = str(os.environ.get("GEMINI_MODEL") or "").strip()
    if env_m:
        return env_m
    return str(load_env_file(root).get("GEMINI_MODEL") or DEFAULT_MODEL).strip() or DEFAULT_MODEL


def read_if_exists(path: str) -> str:
    if not os.path.isfile(path):
        return ""
    return open(path, encoding="utf-8").read().strip()


def sanitize_no_recommendation(text: str) -> str:
    s = str(text or "").strip()
    if not s:
        return ""
    for src, dst in (
        ("建議買進", "值得投入研究"),
        ("建議賣出", "建議留意風險"),
        ("建議加碼", "值得深入追蹤"),
        ("建議減碼", "需留意風險"),
        ("買進", "正面觀察"),
        ("賣出", "風險觀察"),
        ("加碼", "提高關注"),
        ("減碼", "審慎觀察"),
    ):
        s = s.replace(src, dst)
    s = re.sub(r"\b(STRONG\s+BUY|BUY|SELL|ADD|EXIT|SHORT)\b", "REVIEW", s, flags=re.I)
    return s.strip()


def normalize_slug(raw: str, fallback_topic: str) -> str:
    base = str(raw or "").strip().lower()
    base = re.sub(r"[^a-z0-9\-]+", "-", base).strip("-")
    if not base:
        fb = re.sub(r"[^a-z0-9\-]+", "-", str(fallback_topic or "").strip().lower()).strip("-")
        base = fb or ("topic-" + datetime.datetime.now(TAIPEI_TZ).strftime("%Y%m%d%H%M"))
    return base[:48].strip("-")


def normalize_evidence(raw) -> dict:
    src = raw if isinstance(raw, dict) else {}
    out = {}
    for cls in EVIDENCE_CLASSES:
        rows = src.get(cls) if isinstance(src.get(cls), list) else []
        cleaned = []
        for item in rows[:4]:
            txt = sanitize_no_recommendation(str(item or "").strip())
            if txt and txt not in ("--", "無", "None", "null"):
                cleaned.append(txt)
        out[cls] = cleaned
    return out


def normalize_sources(raw, grounding=None) -> list:
    out = []
    seen = set()
    for item in (raw if isinstance(raw, list) else [])[:6]:
        if not isinstance(item, dict):
            continue
        source = str(item.get("source") or "").strip()
        title = str(item.get("title") or "").strip()
        date = str(item.get("date") or "").strip()
        url = str(item.get("url") or "").strip()
        if not (source or title or url):
            continue
        key = (source.lower(), title.lower(), url.lower())
        if key in seen:
            continue
        seen.add(key)
        out.append({
            "source": source or title or "Public Source",
            "title": title or source,
            "date": date,
            "url": url if url.startswith(("http://", "https://")) else "",
        })
    if not out and isinstance(grounding, list):
        for g in grounding[:4]:
            if isinstance(g, dict) and (g.get("title") or g.get("url")):
                out.append({
                    "source": str(g.get("title") or "Google Grounding"),
                    "title": str(g.get("title") or g.get("url") or ""),
                    "date": "",
                    "url": str(g.get("url") or ""),
                })
    return out


def load_existing_inventory(root: str) -> dict:
    q_store = load_json(os.path.join(root, "data", "research-queue.json"), {})
    queue_ids = [
        str(row.get("id") or "").strip()
        for row in (q_store.get("items") or [])
        if isinstance(row, dict) and str(row.get("id") or "").strip()
    ]
    cards = []
    for p in sorted(glob.glob(os.path.join(root, "research", "*", "card.json"))):
        c = load_json(p)
        if isinstance(c, dict):
            cards.append({
                "id": str(c.get("id") or os.path.basename(os.path.dirname(p))).strip(),
                "title": str(c.get("title") or "").strip(),
            })
    return {"queueIds": queue_ids, "cards": cards}


def find_existing_match(topic: str, slug: str, inv: dict) -> dict:
    needle = topic.strip().lower()
    slug_l = slug.strip().lower()
    matched_card = None
    for c in inv.get("cards") or []:
        cid = c["id"].lower()
        ctitle = c["title"].lower()
        if cid == slug_l or (needle and (needle in ctitle or needle == cid)):
            matched_card = c
            break
    in_queue = slug_l in [q.lower() for q in (inv.get("queueIds") or [])] or (
        matched_card is not None and matched_card["id"].lower() in [q.lower() for q in (inv.get("queueIds") or [])]
    )
    return {"alreadyInQueue": in_queue, "existingCard": matched_card}


def call_gemini_api(api_key: str, model: str, body: dict, timeout: int = 90) -> dict:
    url = f"{GEMINI_API_BASE}/{urllib.parse.quote(model, safe='')}:generateContent?key={urllib.parse.quote(api_key, safe='')}"
    req = urllib.request.Request(
        url,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    for attempt in range(2):
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=ssl.create_default_context()) as resp:
                return json.loads(resp.read().decode("utf-8", errors="replace"))
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")[:400]
            if exc.code in (429, 500, 502, 503, 504) and attempt == 0:
                time.sleep(2.0)
                continue
            raise RuntimeError(f"Gemini HTTP {exc.code}: {err_body}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            if attempt == 0:
                time.sleep(2.0)
                continue
            raise RuntimeError(f"Gemini network error: {exc}") from exc
    raise RuntimeError("Gemini call failed")


def extract_text(resp: dict) -> str:
    cands = resp.get("candidates") or []
    if not cands:
        raise RuntimeError("Gemini returned no candidates")
    parts = ((cands[0].get("content") or {}).get("parts")) or []
    txt = "\n".join(str(p.get("text") or "") for p in parts if isinstance(p, dict) and p.get("text")).strip()
    if not txt:
        raise RuntimeError("Gemini returned empty text")
    return txt


def extract_grounding(resp: dict, limit: int = 6) -> list:
    cands = resp.get("candidates") or []
    if not cands:
        return []
    gm = cands[0].get("groundingMetadata") or {}
    out = []
    seen = set()
    for ch in (gm.get("groundingChunks") or []):
        web = (ch.get("web") if isinstance(ch, dict) else None) or {}
        uri = str(web.get("uri") or "").strip()
        title = str(web.get("title") or "").strip()
        key = uri or title
        if not key or key in seen:
            continue
        seen.add(key)
        out.append({"title": title or uri, "url": uri})
        if len(out) >= limit:
            break
    return out


def parse_json_text(raw: str) -> dict:
    text = str(raw or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.I)
        text = re.sub(r"\s*```$", "", text)
    s = text.find("{")
    e = text.rfind("}")
    if s >= 0 and e > s:
        text = text[s : e + 1]
    return json.loads(text)


def build_prompts(today: str, topic: str, inv: dict, screen_md: str, dna_md: str):
    existing_str = ", ".join(f"{c['title']} ({c['id']})" for c in (inv.get("cards") or [])) or "無"
    stage1 = f"""你是 Investor Twin 研究佇列的入列前快篩分析員（Pre-Queue DNA Screener）。今天是 {today}。
請使用 Google Search 針對使用者提出的研究主題或標的進行「30 秒入列前快篩」，判斷是否值得投入研究時間、是否誤踩 Investor DNA 排除紅線，並定錨 2–3 個具體可證偽的核心研究問題。

### 主技能規格書（pre-queue-screen）
{screen_md}

### 複用之 Investor DNA 門檻規則（dna-candidate-filter）
{dna_md[:2400]}

### 使用者欲評估之主題／標的
- 輸入內容：{topic}
- 本機既有研究卡清單：{existing_str}

### 嚴格要求
1. 這是「是否值得列入研究佇列」的資格快篩，嚴禁輸出買進／賣出／加碼／減碼或目標價。
2. 嚴格區分 FACT / ESTIMATE / INFERENCE / UNKNOWN；查無公開數據請誠實標註 UNKNOWN，絕不猜補。
"""
    stage2_tpl = """請將下方入列快篩報告嚴格轉換為單一純 JSON 物件（無 Markdown 包裹、無多餘說明）：
{
  "inputType": "company | theme",
  "verdict": "ADMIT | BORDERLINE | REJECT",
  "suggestedSlug": "lowercase-kebab-case-id",
  "suggestedTitle": "繁體中文研究卡標題",
  "dnaGate": {
    "exclusionTriggered": false,
    "exclusionReasons": [],
    "summary": "1-2 句 Investor DNA 4.3/4.5 快篩結論",
    "candidateFlags": [
      {"name": "公司名", "ticker": "代號", "dnaStatus": "PASS | BORDERLINE | FAIL | UNKNOWN", "note": "簡短理由"}
    ]
  },
  "structuralGrowthCheck": "2-3 句結構性成長 vs 短線題材初判",
  "proposedQuestions": [
    "具體可證偽的核心研究問題 1",
    "具體可證偽的核心研究問題 2"
  ],
  "evidence": {
    "FACT": [],
    "ESTIMATE": [],
    "INFERENCE": [],
    "UNKNOWN": []
  },
  "sources": [
    {"source": "來源", "title": "標題", "date": "YYYY-MM-DD", "url": "https://..."}
  ]
}

### 快篩報告原文
"""
    return stage1, stage2_tpl


def normalize_screen_draft(raw: dict, topic: str, inv: dict, today: str, model: str, grounding=None) -> dict:
    input_type = str(raw.get("inputType") or "theme").strip().lower()
    if input_type not in VALID_INPUT_TYPES:
        input_type = "theme"
    verdict = str(raw.get("verdict") or "BORDERLINE").strip().upper()
    if verdict not in VALID_VERDICTS:
        verdict = "BORDERLINE"

    raw_dna = raw.get("dnaGate") if isinstance(raw.get("dnaGate"), dict) else {}
    excl_triggered = bool(raw_dna.get("exclusionTriggered"))
    excl_reasons = [
        sanitize_no_recommendation(str(r).strip())
        for r in (raw_dna.get("exclusionReasons") or [])
        if str(r or "").strip()
    ][:4]
    if excl_reasons:
        excl_triggered = True

    # Deterministic Handbook 4.5 Hard Exclusion Gate for single-company screens
    if input_type == "company" and excl_triggered:
        verdict = "REJECT"

    cand_flags = []
    for cf in (raw_dna.get("candidateFlags") or [])[:6]:
        if not isinstance(cf, dict):
            continue
        nm = str(cf.get("name") or "").strip()
        tk = str(cf.get("ticker") or "").strip().upper()
        st = str(cf.get("dnaStatus") or "UNKNOWN").strip().upper()
        if st not in VALID_DNA_STATUS:
            st = "UNKNOWN"
        if nm or tk:
            cand_flags.append({
                "name": nm or tk,
                "ticker": tk,
                "dnaStatus": st,
                "note": sanitize_no_recommendation(cf.get("note") or ""),
            })

    slug = normalize_slug(raw.get("suggestedSlug"), topic)
    title = sanitize_no_recommendation(raw.get("suggestedTitle") or topic) or topic
    growth = sanitize_no_recommendation(raw.get("structuralGrowthCheck") or "尚待進一步蒐集公開資料驗證結構性成長動能。")
    dna_summary = sanitize_no_recommendation(raw_dna.get("summary") or "已完成初步 Investor DNA 排除條件與體質掃描。")
    questions = []
    for q in (raw.get("proposedQuestions") or [])[:4]:
        qt = sanitize_no_recommendation(str(q or "").strip())
        if qt:
            questions.append(qt)
    if not questions:
        questions = [f"{title} 是否具備 3–5 年實質營收與獲利轉化，而不僅為短線題材？"]

    dup = find_existing_match(topic, slug, inv)
    return {
        "ok": True,
        "skill": "pre-queue-screen",
        "reusedSkills": ["dna-candidate-filter"],
        "topic": topic,
        "asOf": today,
        "model": model,
        "readOnlyDraft": True,
        "inputType": input_type,
        "verdict": verdict,
        "suggestedSlug": slug,
        "suggestedTitle": title,
        "alreadyInQueue": dup["alreadyInQueue"],
        "existingCard": dup["existingCard"],
        "dnaGate": {
            "exclusionTriggered": excl_triggered,
            "exclusionReasons": excl_reasons,
            "summary": dna_summary,
            "candidateFlags": cand_flags,
        },
        "structuralGrowthCheck": growth,
        "proposedQuestions": questions,
        "evidence": normalize_evidence(raw.get("evidence")),
        "sources": normalize_sources(raw.get("sources"), grounding),
    }


def emit_json(payload: dict) -> None:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


def main(argv: list[str]) -> int:
    root = REPO_ROOT
    topic = ""
    fixture_json = None
    cli_model = None

    i = 1
    while i < len(argv):
        arg = argv[i]
        if arg == "--root" and i + 1 < len(argv):
            root = os.path.abspath(argv[i + 1])
            i += 2
        elif arg == "--topic" and i + 1 < len(argv):
            topic = argv[i + 1].strip()
            i += 2
        elif arg == "--fixture-json" and i + 1 < len(argv):
            fixture_json = os.path.abspath(argv[i + 1])
            i += 2
        elif arg == "--model" and i + 1 < len(argv):
            cli_model = argv[i + 1].strip()
            i += 2
        else:
            emit_json({"ok": False, "error": "invalid_args", "message": f"Unknown argument: {arg}"})
            return 2

    if not topic:
        emit_json({"ok": False, "error": "missing_topic", "message": "請先輸入想快篩的公司名稱、代號或產業主題。"})
        return 2

    today = taipei_today()
    model = resolve_model(root, cli_model)
    inv = load_existing_inventory(root)
    screen_md = read_if_exists(os.path.join(root, "workflows", "research-queue", "skills", "pre-queue-screen", "SKILL.md"))
    dna_md = read_if_exists(os.path.join(root, "workflows", "market-research", "skills", "dna-candidate-filter", "SKILL.md"))

    grounding = []
    if fixture_json:
        raw_ai = load_json(fixture_json)
        if not isinstance(raw_ai, dict):
            emit_json({"ok": False, "error": "invalid_fixture", "message": "Invalid fixture JSON"})
            return 2
        grounding = raw_ai.get("_groundingSources") or []
    else:
        api_key = resolve_api_key(root)
        if not api_key:
            emit_json({
                "ok": False,
                "error": "missing_api_key",
                "message": "尚未設定 GEMINI_API_KEY（請於本機 .env.local 設定，或直接按「加入佇列」手動新增）。",
            })
            return 10
        stage1, stage2_tpl = build_prompts(today, topic, inv, screen_md, dna_md)
        try:
            r1 = call_gemini_api(
                api_key,
                model,
                {
                    "contents": [{"role": "user", "parts": [{"text": stage1}]}],
                    "tools": [{"google_search": {}}],
                    "generationConfig": {"temperature": 0.15},
                },
                timeout=120,
            )
            report = extract_text(r1)
            grounding = extract_grounding(r1)
            r2 = call_gemini_api(
                api_key,
                model,
                {
                    "contents": [{"role": "user", "parts": [{"text": stage2_tpl + report}]}],
                    "generationConfig": {"temperature": 0.0, "responseMimeType": "application/json"},
                },
                timeout=60,
            )
            raw_ai = parse_json_text(extract_text(r2))
        except Exception as exc:
            emit_json({"ok": False, "error": "screen_failed", "message": f"DNA 入列快篩呼叫失敗：{exc}"})
            return 1

    draft = normalize_screen_draft(raw_ai, topic, inv, today, model, grounding)
    emit_json(draft)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
