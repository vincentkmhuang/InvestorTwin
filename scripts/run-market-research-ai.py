#!/usr/bin/env python3
"""Investor Twin — Phase B Market Research AI Pipeline (D-008).

Zero external pip dependencies. Dynamically loads the canonical Markdown SOPs under
`workflows/market-research/` (`agents/*.md` and `skills/*/SKILL.md`) so Phase A specs
and Phase B execution share a single source of truth.

Modes:
  list-drafts : List local draft packages under research/_drafts/
  outline     : Checkpoint 1 — Build scope & outline JSON for human review
  run         : Stage 1 (Gemini + Google Search Grounding) + Stage 2 (strict JSON
                synthesis) writing ONLY to research/_drafts/<cardId>-<YYYYMMDD>/
  approve     : Human Gate — Merge an approved local draft into research/<cardId>/
                (preserving prior conclusion history), ensure Queue entry, and
                optionally update linked Thesis (Reference-only per schema.json).
"""
from __future__ import annotations

import argparse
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

DEFAULT_SKILLS = (
    "sector-value-chain",
    "competitive-moat",
    "dna-valuation-check",
    "dna-candidate-filter",
)

OPTIONAL_SKILLS = (
    "company-deep-dive",
    "counter-thesis-audit",
)

AVAILABLE_SKILLS = DEFAULT_SKILLS + OPTIONAL_SKILLS

FORBIDDEN_RECOMMENDATION_TERMS = (
    "強烈建議買進",
    "建議買進",
    "強力買進",
    "逢低買進",
    "逢低承接",
    "逢低布局",
    "建議賣出",
    "強烈賣出",
    "買進評級",
    "賣出評級",
    "持有評級",
    "目標價",
    "強烈推薦",
    "建議放空",
    "buy rating",
    "strong buy",
    "sell rating",
    "hold rating",
    "price target",
)

VALID_THESIS_STATUSES = {"active", "under_review", "challenged", "confirmed", "invalidated"}
VALID_CONFIDENCES = {"low", "medium", "high", "very_high"}
VALID_ASSESSMENTS = {"SUPPORTED", "CHALLENGED", "CHANGED", "UNKNOWN"}


def taipei_now() -> datetime.datetime:
    return datetime.datetime.now(TAIPEI_TZ)


def today_str() -> str:
    return taipei_now().strftime("%Y-%m-%d")


def load_json(path: str, default=None):
    if not path or not os.path.isfile(path):
        return default
    with open(path, encoding="utf-8-sig") as handle:
        return json.load(handle)


def write_json(path: str, payload) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def read_text(path: str) -> str:
    if not path or not os.path.isfile(path):
        return ""
    with open(path, encoding="utf-8-sig") as handle:
        return handle.read()


def write_text(path: str, content: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(content)


def load_env_file(root: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for filename in (".env.local", ".env"):
        path = os.path.join(root, filename)
        if not os.path.isfile(path):
            continue
        try:
            with open(path, encoding="utf-8-sig") as handle:
                for raw_line in handle:
                    line = raw_line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    key, val = line.split("=", 1)
                    key = key.strip()
                    val = val.strip().strip('"').strip("'")
                    if key and val and key not in out:
                        out[key] = val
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
    env_model = str(os.environ.get("GEMINI_MODEL") or "").strip()
    if env_model:
        return env_model
    return str(load_env_file(root).get("GEMINI_MODEL") or DEFAULT_MODEL).strip() or DEFAULT_MODEL


def slugify_card_id(raw: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9\-]+", "-", str(raw or "").strip().lower()).strip("-")
    cleaned = re.sub(r"-{2,}", "-", cleaned)
    if not cleaned:
        cleaned = f"research-{taipei_now().strftime('%Y%m%d%H%M%S')}"
    return cleaned[:48]


def validate_safe_id(value: str, label: str) -> str:
    val = str(value or "").strip()
    if not val or not re.match(r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,79}$", val) or ".." in val:
        raise ValueError(f"Invalid {label}: {val!r}")
    return val


def load_workflow_specs(root: str, selected_skills: list[str] | None = None) -> dict[str, str]:
    """Load canonical Phase A Markdown specs from workflows/market-research/."""
    wf_root = os.path.join(root, "workflows", "market-research")
    specs = {
        "orchestrator": read_text(os.path.join(wf_root, "agents", "research-orchestrator.md")),
        "synthesizer": read_text(os.path.join(wf_root, "agents", "card-synthesizer.md")),
    }
    if not specs["orchestrator"] or not specs["synthesizer"]:
        raise FileNotFoundError("Missing workflows/market-research/agents/*.md specifications")
    chosen = [s for s in (selected_skills or list(DEFAULT_SKILLS)) if s in AVAILABLE_SKILLS]
    if not chosen:
        chosen = list(DEFAULT_SKILLS)
    skill_blocks = []
    for sk in chosen:
        text = read_text(os.path.join(wf_root, "skills", sk, "SKILL.md"))
        if not text:
            raise FileNotFoundError(f"Missing skill specification: workflows/market-research/skills/{sk}/SKILL.md")
        skill_blocks.append(f"=== SKILL: {sk} ===\n{text}")
    specs["skills_bundle"] = "\n\n".join(skill_blocks)
    specs["selected_skills"] = chosen
    return specs


def load_existing_context(root: str, card_id: str | None = None, thesis_id: str | None = None, topic: str | None = None) -> dict:
    ctx = {
        "existingCard": None,
        "existingThesis": None,
        "allTheses": [],
    }
    theses_dir = os.path.join(root, "data", "theses")
    if os.path.isdir(theses_dir):
        for p in sorted(glob.glob(os.path.join(theses_dir, "*.json"))):
            if os.path.basename(p).lower() == "schema.json":
                continue
            row = load_json(p)
            if isinstance(row, dict) and row.get("thesisId"):
                ctx["allTheses"].append({
                    "thesisId": row.get("thesisId"),
                    "title": row.get("title"),
                    "subject": row.get("subject"),
                    "status": row.get("status"),
                    "confidence": row.get("confidence"),
                    "thesis": row.get("thesis"),
                    "keyIndicators": row.get("keyIndicators") or [],
                    "invalidationConditions": row.get("invalidationConditions") or [],
                })

    if card_id:
        card_path = os.path.join(root, "research", card_id, "card.json")
        card = load_json(card_path)
        if isinstance(card, dict):
            ctx["existingCard"] = card
            if not thesis_id and card.get("thesisId"):
                thesis_id = str(card.get("thesisId")).strip()

    if thesis_id:
        thesis_path = os.path.join(root, "data", "theses", f"{thesis_id}.json")
        th = load_json(thesis_path)
        if isinstance(th, dict):
            ctx["existingThesis"] = th
    elif topic:
        low_topic = topic.lower()
        for th in ctx["allTheses"]:
            hay = f"{th.get('thesisId','')} {th.get('title','')} {th.get('subject','')} {th.get('thesis','')}".lower()
            if any(tok and tok in hay for tok in re.split(r"[\s/、，,]+", low_topic) if len(tok) >= 2):
                ctx["existingThesis"] = load_json(os.path.join(theses_dir, f"{th['thesisId']}.json"))
                break
    return ctx


def call_gemini(api_key: str, model: str, body: dict, label: str, timeout: int = 120, retries: int = 2) -> dict:
    url = f"{GEMINI_API_BASE}/{urllib.parse.quote(model, safe='')}:generateContent?key={urllib.parse.quote(api_key, safe='')}"
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    last_exc = None
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=ssl.create_default_context()) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                return json.loads(raw)
        except urllib.error.HTTPError as exc:
            err_body = ""
            try:
                err_body = exc.read().decode("utf-8", errors="replace")[:400]
            except Exception:
                pass
            if exc.code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(2.5 * (attempt + 1))
                last_exc = RuntimeError(f"{label} HTTP {exc.code}: {err_body}")
                continue
            raise RuntimeError(f"{label} HTTP {exc.code}: {err_body}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_exc = exc
            if attempt < retries:
                time.sleep(2.5 * (attempt + 1))
                continue
            raise RuntimeError(f"{label} network error: {exc}") from exc
    raise last_exc


def extract_candidate_text(response: dict) -> str:
    candidates = response.get("candidates") or []
    if not candidates:
        raise RuntimeError("Gemini returned no candidates")
    parts = ((candidates[0].get("content") or {}).get("parts")) or []
    texts = [str(p.get("text") or "") for p in parts if isinstance(p, dict) and p.get("text")]
    out = "\n".join(texts).strip()
    if not out:
        raise RuntimeError("Gemini returned empty text")
    return out


def extract_grounding_sources(response: dict, limit: int = 15) -> list[dict]:
    candidates = response.get("candidates") or []
    if not candidates:
        return []
    gm = candidates[0].get("groundingMetadata") or {}
    chunks = gm.get("groundingChunks") or []
    out = []
    seen = set()
    for ch in chunks:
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


def parse_json_text(raw_text: str) -> dict:
    text = str(raw_text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.I)
        text = re.sub(r"\s*```$", "", text)
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        text = text[start : end + 1]
    return json.loads(text)


def sanitize_no_recommendation(text: str) -> tuple[str, list[str]]:
    cleaned = str(text or "")
    hits = []
    for term in FORBIDDEN_RECOMMENDATION_TERMS:
        if re.search(re.escape(term), cleaned, flags=re.I):
            hits.append(term)
            cleaned = re.sub(re.escape(term), "[已移除投資建議字眼]", cleaned, flags=re.I)
    return cleaned, hits


def sanitize_nested(obj, hits_acc: list[str]):
    if isinstance(obj, str):
        cleaned, hits = sanitize_no_recommendation(obj)
        hits_acc.extend(hits)
        return cleaned
    if isinstance(obj, list):
        return [sanitize_nested(x, hits_acc) for x in obj]
    if isinstance(obj, dict):
        return {k: sanitize_nested(v, hits_acc) for k, v in obj.items()}
    return obj


def generate_outline(root: str, topic: str, card_id: str | None, thesis_id: str | None, skills: list[str], model: str, offline_mock: bool = False) -> dict:
    specs = load_workflow_specs(root, skills)
    ctx = load_existing_context(root, card_id=card_id, thesis_id=thesis_id, topic=topic)
    resolved_thesis_id = thesis_id or (ctx["existingThesis"].get("thesisId") if ctx["existingThesis"] else None)
    resolved_card_id = card_id or (ctx["existingCard"].get("id") if ctx["existingCard"] else slugify_card_id(topic))
    as_of = today_str()

    if offline_mock:
        existing_q = (ctx["existingCard"] or {}).get("questions") or []
        return {
            "cardId": resolved_card_id,
            "title": (ctx["existingCard"] or {}).get("title") or topic,
            "topic": topic,
            "thesisId": resolved_thesis_id,
            "asOf": as_of,
            "skills": specs["selected_skills"],
            "questions": existing_q[:4] or [
                f"{topic} 是否已從題材走向可驗證的實質營收或官方指引（L4）？",
                f"{topic} 價值鏈的高毛利壁壘與潛在技術替代風險為何？",
                f"{topic} 相關台股樣本公司中，哪些嚴格符合 Investor DNA（Handbook 4.3/4.5）門檻？",
            ],
            "companies": {
                "usGlobal": ["NVIDIA (NVDA)"],
                "taiwan": ["台積電 (2330)"],
            },
            "contextNote": "Offline mock outline generated for deterministic verification.",
            "specSource": "workflows/market-research/agents/research-orchestrator.md",
        }

    api_key = resolve_api_key(root)
    if not api_key:
        raise PermissionError("MISSING_API_KEY")

    prompt = f"""你正在執行 Investor Twin 的 Checkpoint 1（研究範圍與大綱提案）。
今天日期：{as_of}（台北時間）。

【最高規則與流程規格書】
{specs["orchestrator"]}

【輸入主題與既有脈絡】
- 使用者主題：{topic}
- 建議 cardId：{resolved_card_id}
- 既有研究卡：{json.dumps(ctx["existingCard"], ensure_ascii=False)}
- 既有對應 Thesis：{json.dumps(ctx["existingThesis"], ensure_ascii=False)}
- 本次預計啟用 Skills：{json.dumps(specs["selected_skills"], ensure_ascii=False)}

請嚴格輸出單一合法 JSON（不要多餘前言），格式如下：
{{
  "cardId": "小寫英文與連字號 slug（若為既有卡片沿用原 id）",
  "title": "繁體中文研究卡標題",
  "topic": "原始研究主題",
  "thesisId": "既有 thesisId 或 null",
  "asOf": "{as_of}",
  "skills": {json.dumps(specs["selected_skills"], ensure_ascii=False)},
  "questions": ["3 到 4 個具體、可由公開一手資料檢核的核心研究問題"],
  "companies": {{
    "usGlobal": ["2 到 4 家美股／海外源頭或標竿公司（含代號）"],
    "taiwan": ["4 到 7 家台股核心供應鏈與對照公司（含代號）"]
  }},
  "contextNote": "簡述如何銜接既有卡片或既有 Thesis 的驗證指標與失效條件（繁體中文，2 句內）"
}}
"""
    resp = call_gemini(
        api_key,
        model,
        {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
        },
        label="market-research-outline",
    )
    outline = parse_json_text(extract_candidate_text(resp))
    outline["cardId"] = validate_safe_id(slugify_card_id(outline.get("cardId") or resolved_card_id), "cardId")
    outline["asOf"] = as_of
    outline["skills"] = [s for s in (outline.get("skills") or specs["selected_skills"]) if s in AVAILABLE_SKILLS] or specs["selected_skills"]
    outline["specSource"] = "workflows/market-research/agents/research-orchestrator.md"
    return outline


def build_optional_section_instructions(selected_skills: list[str]) -> str:
    extra_lines: list[str] = []
    if "company-deep-dive" in selected_skills:
        extra_lines.append(
            "- 延伸章節《單公司商業模式與長期體質深拆（company-deep-dive）》："
            "依 `company-deep-dive` 規格書針對核心公司拆解產品營收主軸（L1–L4）、大客戶／供應商集中度與議價能力、"
            "10 年財務體質與資本配置（ROE/ROIC、OCF/NI、FCF、CapEx 紀律）及法說會指引兌現度；嚴禁評級與目標價。"
        )
    if "counter-thesis-audit" in selected_skills:
        extra_lines.append(
            "- 延伸章節《反方壓力測試與可證偽 Kill Criteria 審計（counter-thesis-audit）》："
            "依 `counter-thesis-audit` 規格書扮演魔鬼代言人，建構 2–3 條反方最強論述（Bear Case Steelman）、"
            "檢核技術替代／二供威脅／景氣下修壓力與財務治理紅旗，並列出 3–5 條具體可公開驗證的 Kill Criteria 對應既有 Thesis。"
        )
    if not extra_lines:
        return ""
    return "\n本次另已勾選進階選用技能，請務必於六大章節之後追加以下獨立延伸章節：\n" + "\n".join(extra_lines) + "\n"


def build_offline_mock_draft(outline: dict) -> tuple[str, dict]:
    as_of = outline.get("asOf") or today_str()
    card_id = outline["cardId"]
    title = outline.get("title") or card_id
    thesis_id = outline.get("thesisId")
    questions = outline.get("questions") or [f"{title} 是否有公開可驗證的 L4 實質營收貢獻？"]
    selected_skills = [s for s in (outline.get("skills") or list(DEFAULT_SKILLS)) if s in AVAILABLE_SKILLS] or list(DEFAULT_SKILLS)

    optional_md_blocks: list[str] = []
    if "company-deep-dive" in selected_skills:
        optional_md_blocks.append(
            "## 七、單公司商業模式與長期體質深拆（company-deep-dive｜選用）\n"
            "- 營收主軸、客戶／供應商集中度與 10 年資本配置：`[UNSOURCED]`（離線測試模式，嚴禁評級與目標價）。\n"
        )
    if "counter-thesis-audit" in selected_skills:
        optional_md_blocks.append(
            "## 八、反方壓力測試與可證偽 Kill Criteria 審計（counter-thesis-audit｜選用）\n"
            "- Bear Case Steelman、技術替代／二供風險、財務治理紅旗與 Kill Criteria：`[UNKNOWN]`（待即時公開來源查核）。\n"
        )
    optional_md = ("\n" + "\n".join(optional_md_blocks)) if optional_md_blocks else ""

    brief_md = f"""# {title}（`{card_id}`）— 研究草稿包（Offline Verification Draft）

> **治理聲明**：本草稿僅供 Human Gate 審核，不構成投資建議（Impact ≠ Recommendation）。
> - **asOf**：`{as_of}`
> - **掛接 Thesis**：`{thesis_id or "none"}`
> - **啟用 Skills**：`{", ".join(selected_skills)}`

## 一、研究結論摘要
- Q1：`[UNKNOWN]` 離線測試草稿，尚未執行即時網路公開來源查核（`[UNSOURCED]`）。

## 二、產業價值鏈與台美傳導查核
- `[UNKNOWN]` 待即時模式補查 L1–L4 一手資料。

## 三、競爭格局與護城河動態
- `[UNKNOWN]` 待補核主要玩家護城河與失效風險。

## 四、Investor DNA 基本面與估值檢核
- P/E River / P/B River / Bollinger Bands ±2：`[UNSOURCED]`。

## 五、Investor DNA 資格篩選結果
- 依 Handbook 4.3 / 4.5 採 `PASS / FAIL / UNVERIFIED` 三值判定，目前為 `UNVERIFIED`。

## 六、待補證據清單
- 請於具備 `GEMINI_API_KEY` 時以即時模式執行 Google Search Grounding 蒐證。
{optional_md}"""
    structured = {
        "cardUpdate": {
            "id": card_id,
            "thesisId": thesis_id,
            "title": title,
            "summary": f"{title} 離線測試草稿摘要（待即時公開來源蒐證）。",
            "investmentThesis": f"待確認 {title} 是否具備長期可驗證之基本面與供應鏈暴露。",
            "tags": [title, "Market Research Draft"],
            "questions": questions,
            "status": "researching",
            "updated": as_of,
            "researchConclusion": {
                "conclusion": f"Q1 uncertain：離線測試草稿尚未執行即時公開來源查核，所有數值標記 [UNSOURCED]。asOf {as_of}。",
                "status": "uncertain",
                "asOf": as_of,
            },
            "draftMeta": {
                "requiresHumanApproval": True,
                "previousConclusionPreserved": True,
                "evidenceClassesUsed": ["UNKNOWN"],
            },
        },
        "notesAppend": {
            "notes": [
                {
                    "date": as_of,
                    "text": f"[Offline Mock] {title} 草稿結構驗證筆記，尚未連結真實財報數據（[UNSOURCED]）。",
                }
            ]
        },
        "sourcesAppend": {
            "sources": [
                {
                    "title": f"MOPS 公開資訊觀測站（待即時查詢，asOf {as_of}）",
                    "url": "https://mops.twse.com.tw/",
                }
            ]
        },
        "timelineAppend": {
            "timeline": [
                {
                    "date": as_of,
                    "event": f"建立 {title} 本機研究草稿包（離線驗證模式，無實質財務數據）",
                }
            ]
        },
        "thesisAssessment": {
            "thesisId": thesis_id,
            "cardId": card_id,
            "assessedAsOf": as_of,
            "assessment": "UNKNOWN",
            "suggestedThesisStatus": "under_review",
            "suggestedConfidence": "low",
            "confidenceRationale": "離線測試模式未蒐集一手證據，維持 under_review 與 low。",
            "invalidationConditionsCheck": [],
            "schemaComplianceNote": "Reference-only per data/theses/schema.json.",
        },
    }
    return brief_md, structured


def run_research_to_draft(root: str, outline: dict, model: str, offline_mock: bool = False) -> dict:
    card_id = validate_safe_id(slugify_card_id(outline.get("cardId") or outline.get("topic") or ""), "cardId")
    outline["cardId"] = card_id
    as_of = today_str()
    outline["asOf"] = as_of
    selected_skills = [s for s in (outline.get("skills") or list(DEFAULT_SKILLS)) if s in AVAILABLE_SKILLS] or list(DEFAULT_SKILLS)
    outline["skills"] = selected_skills
    specs = load_workflow_specs(root, selected_skills)
    ctx = load_existing_context(root, card_id=card_id, thesis_id=outline.get("thesisId"), topic=outline.get("topic") or outline.get("title"))

    grounding_sources: list[dict] = []
    if offline_mock:
        brief_md, structured = build_offline_mock_draft(outline)
    else:
        api_key = resolve_api_key(root)
        if not api_key:
            raise PermissionError("MISSING_API_KEY")

        optional_sections = build_optional_section_instructions(selected_skills)
        stage1_prompt = f"""你是 Investor Twin 的 Research Orchestrator，正在執行已由人類核准的 Checkpoint 1《研究計畫大綱》。
今天日期：{as_of}（台北時間）。

【主控代理規格書】
{specs["orchestrator"]}

【本次啟用的 Skills 規格書】
{specs["skills_bundle"]}

【人類已核准之研究大綱】
{json.dumps(outline, ensure_ascii=False, indent=2)}

【既有卡片與假設脈絡】
- 既有卡片：{json.dumps(ctx["existingCard"], ensure_ascii=False)}
- 既有 Thesis：{json.dumps(ctx["existingThesis"], ensure_ascii=False)}

請啟動 Google Search Grounding 查詢公開一手來源（MOPS／財報／官方 IR／法說會／公開資料庫），撰寫繁體中文完整研究報告 `research-brief.md`，嚴格包含六大章節：
1. 研究結論摘要（逐題回答大綱 questions 並標示狀態）
2. 產業價值鏈與台美供應鏈傳導查核（含 L1–L4 分級表）
3. 競爭格局與護城河動態（含反面威脅與失效風險）
4. Investor DNA 基本面與估值檢核表（查不到的指標一律標 [UNSOURCED]，離群值標 [OUTLIER]）
5. Investor DNA 資格篩選結果（Handbook 4.3 / 4.5 三值判定 PASS / FAIL / UNVERIFIED，嚴禁買賣建議）
6. 待補證據清單（Open UNKNOWNs）與下一輪追蹤指標
{optional_sections}
所有關鍵陳述必須附 [FACT] / [ESTIMATE] / [INFERENCE] / [UNKNOWN] 標籤與日期，絕不猜補數字，絕不輸出買賣建議或目標價。
"""
        s1_resp = call_gemini(
            api_key,
            model,
            {
                "contents": [{"role": "user", "parts": [{"text": stage1_prompt}]}],
                "tools": [{"google_search": {}}],
                "generationConfig": {"temperature": 0.2},
            },
            label="market-research-stage1-grounded",
            timeout=180,
        )
        brief_md = extract_candidate_text(s1_resp)
        grounding_sources = extract_grounding_sources(s1_resp, limit=15)

        stage2_prompt = f"""你是 Investor Twin 的 Card Synthesizer。請將下方已完成查核的 `research-brief.md` 精準轉譯為嚴格 JSON（不得捏造上游報告沒提到的新數字）。

【Card Synthesizer 規格書】
{specs["synthesizer"]}

【核准大綱】
{json.dumps(outline, ensure_ascii=False)}

【既有 Thesis（若存在）】
{json.dumps(ctx["existingThesis"], ensure_ascii=False)}

【上游查核報告（Single Source of Truth）】
{brief_md}

【Grounding 來源清單參考】
{json.dumps(grounding_sources, ensure_ascii=False)}

請只輸出單一合法 JSON，結構必須嚴格包含以下 5 個頂層鍵：
{{
  "cardUpdate": {{
    "id": "{card_id}",
    "thesisId": {json.dumps(outline.get("thesisId"))},
    "title": "卡片標題",
    "summary": "1-2 句中性摘要",
    "investmentThesis": "承接既有假設或本次核心觀察命題（非買賣建議）",
    "tags": ["3-6 個簡潔中文標籤"],
    "questions": {json.dumps(outline.get("questions") or [], ensure_ascii=False)},
    "status": "researching",
    "updated": "{as_of}",
    "researchConclusion": {{
      "conclusion": "逐題簡明結論，區分 FACT 與 uncertain/UNKNOWN，不報牌",
      "status": "supported | challenged | changed | uncertain",
      "asOf": "{as_of}"
    }},
    "draftMeta": {{
      "requiresHumanApproval": true,
      "previousConclusionPreserved": true,
      "evidenceClassesUsed": ["FACT", "ESTIMATE", "INFERENCE", "UNKNOWN"]
    }}
  }},
  "notesAppend": {{
    "notes": [{{"date": "{as_of}", "text": "條列一手事證與未揭露邊界"}}]
  }},
  "sourcesAppend": {{
    "sources": [{{"title": "來源機構與文件標題 (類型, YYYY-MM-DD)", "url": "https://..."}}]
  }},
  "timelineAppend": {{
    "timeline": [{{"date": "YYYY-MM-DD", "event": "具明確日期的一手關鍵事件"}}]
  }},
  "thesisAssessment": {{
    "thesisId": {json.dumps(outline.get("thesisId"))},
    "cardId": "{card_id}",
    "assessedAsOf": "{as_of}",
    "assessment": "SUPPORTED | CHALLENGED | CHANGED | UNKNOWN",
    "suggestedThesisStatus": "active | under_review | challenged | confirmed | invalidated",
    "suggestedConfidence": "low | medium | high | very_high",
    "confidenceRationale": "衡量證據品質、數量、獨立性與驗證程度",
    "invalidationConditionsCheck": [
      {{"condition": "...", "status": "not_triggered | partially_triggered | triggered | unknown", "evidenceSummary": "..."}}
    ],
    "schemaComplianceNote": "Reference-only per data/theses/schema.json."
  }}
}}
"""
        s2_resp = call_gemini(
            api_key,
            model,
            {
                "contents": [{"role": "user", "parts": [{"text": stage2_prompt}]}],
                "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"},
            },
            label="market-research-stage2-json",
            timeout=150,
        )
        structured = parse_json_text(extract_candidate_text(s2_resp))

    # Guardrail: sanitize any accidental recommendation language
    rec_hits: list[str] = []
    brief_md, brief_hits = sanitize_no_recommendation(brief_md)
    rec_hits.extend(brief_hits)
    structured = sanitize_nested(structured, rec_hits)

    # Ensure grounding sources are preserved if Stage 2 omitted sources
    sources_obj = structured.get("sourcesAppend") or {"sources": []}
    if not sources_obj.get("sources") and grounding_sources:
        sources_obj["sources"] = grounding_sources
    structured["sourcesAppend"] = sources_obj

    date_compact = as_of.replace("-", "")
    draft_id = f"{card_id}-{date_compact}"
    draft_dir = os.path.join(root, "research", "_drafts", draft_id)
    if os.path.isdir(draft_dir) and os.path.isfile(os.path.join(draft_dir, "approved.json")):
        draft_id = f"{card_id}-{date_compact}-{taipei_now().strftime('%H%M%S')}"
        draft_dir = os.path.join(root, "research", "_drafts", draft_id)

    os.makedirs(draft_dir, exist_ok=True)
    write_text(os.path.join(draft_dir, "research-brief.md"), brief_md.rstrip() + "\n")
    write_json(os.path.join(draft_dir, "outline.json"), outline)
    write_json(os.path.join(draft_dir, "card-update.draft.json"), structured.get("cardUpdate") or {})
    write_json(os.path.join(draft_dir, "notes-append.draft.json"), structured.get("notesAppend") or {"notes": []})
    write_json(os.path.join(draft_dir, "sources-append.draft.json"), structured.get("sourcesAppend") or {"sources": []})
    write_json(os.path.join(draft_dir, "timeline-append.draft.json"), structured.get("timelineAppend") or {"timeline": []})
    write_json(os.path.join(draft_dir, "thesis-assessment.draft.json"), structured.get("thesisAssessment") or {})
    write_json(
        os.path.join(draft_dir, "audit.json"),
        {
            "draftId": draft_id,
            "cardId": card_id,
            "generatedAt": taipei_now().isoformat(timespec="seconds"),
            "model": "offline-mock" if offline_mock else model,
            "skills": selected_skills,
            "recommendationTermsSanitized": sorted(set(rec_hits)),
            "writesCanonicalResearch": False,
        },
    )

    return {
        "draftId": draft_id,
        "cardId": card_id,
        "draftDir": f"research/_drafts/{draft_id}",
        "asOf": as_of,
        "recommendationTermsSanitized": sorted(set(rec_hits)),
        "assessment": (structured.get("thesisAssessment") or {}).get("assessment", "UNKNOWN"),
    }


def list_drafts(root: str) -> list[dict]:
    drafts_root = os.path.join(root, "research", "_drafts")
    if not os.path.isdir(drafts_root):
        return []
    out = []
    for name in sorted(os.listdir(drafts_root), reverse=True):
        ddir = os.path.join(drafts_root, name)
        if not os.path.isdir(ddir):
            continue
        card_draft = load_json(os.path.join(ddir, "card-update.draft.json"), {}) or {}
        thesis_draft = load_json(os.path.join(ddir, "thesis-assessment.draft.json"), {}) or {}
        approved = load_json(os.path.join(ddir, "approved.json"), None)
        brief_text = read_text(os.path.join(ddir, "research-brief.md"))
        out.append({
            "draftId": name,
            "cardId": card_draft.get("id") or name,
            "title": card_draft.get("title") or name,
            "thesisId": card_draft.get("thesisId") or thesis_draft.get("thesisId"),
            "asOf": (card_draft.get("researchConclusion") or {}).get("asOf") or card_draft.get("updated") or "",
            "conclusionStatus": (card_draft.get("researchConclusion") or {}).get("status") or "uncertain",
            "conclusion": (card_draft.get("researchConclusion") or {}).get("conclusion") or "",
            "assessment": thesis_draft.get("assessment") or "UNKNOWN",
            "suggestedThesisStatus": thesis_draft.get("suggestedThesisStatus") or "",
            "suggestedConfidence": thesis_draft.get("suggestedConfidence") or "",
            "approved": bool(approved),
            "approvedAt": (approved or {}).get("approvedAt") if isinstance(approved, dict) else None,
            "briefPreview": brief_text[:4000],
        })
    return out


def approve_draft(root: str, draft_id: str, apply_thesis: bool = False, add_queue: bool = True) -> dict:
    safe_draft_id = validate_safe_id(draft_id, "draftId")
    draft_dir = os.path.join(root, "research", "_drafts", safe_draft_id)
    if not os.path.isdir(draft_dir):
        raise FileNotFoundError(f"Draft not found: {safe_draft_id}")

    card_draft = load_json(os.path.join(draft_dir, "card-update.draft.json"))
    if not isinstance(card_draft, dict) or not card_draft.get("id"):
        raise ValueError("Invalid card-update.draft.json in draft directory")

    card_id = validate_safe_id(str(card_draft["id"]), "cardId")
    target_dir = os.path.join(root, "research", card_id)
    os.makedirs(target_dir, exist_ok=True)
    as_of = today_str()

    # 1. Merge card.json (preserve prior conclusion history per Handbook 7.4)
    card_path = os.path.join(target_dir, "card.json")
    existing_card = load_json(card_path, None)
    clean_draft = {k: v for k, v in card_draft.items() if k != "draftMeta"}

    archived_note = None
    if isinstance(existing_card, dict):
        merged = dict(existing_card)
        old_conc = existing_card.get("researchConclusion")
        new_conc = clean_draft.get("researchConclusion")
        if isinstance(old_conc, dict) and old_conc.get("conclusion") and old_conc != new_conc:
            hist = list(merged.get("researchConclusionHistory") or [])
            hist.append(old_conc)
            merged["researchConclusionHistory"] = hist
            archived_note = {
                "date": old_conc.get("asOf") or existing_card.get("updated") or as_of,
                "text": f"[Archived Prior Conclusion] ({old_conc.get('status', 'uncertain')}) {old_conc.get('conclusion')}",
            }
        for key in ("thesisId", "title", "summary", "investmentThesis", "status", "updated", "researchConclusion"):
            if clean_draft.get(key) not in (None, ""):
                merged[key] = clean_draft[key]
        # Union tags & questions without losing human entries
        merged_tags = list(dict.fromkeys([*(existing_card.get("tags") or []), *(clean_draft.get("tags") or [])]))
        if merged_tags:
            merged["tags"] = merged_tags
        merged_q = list(dict.fromkeys([*(existing_card.get("questions") or []), *(clean_draft.get("questions") or [])]))
        merged["questions"] = merged_q
        merged["updated"] = clean_draft.get("updated") or as_of
        final_card = merged
        created_new = False
    else:
        final_card = clean_draft
        final_card["updated"] = final_card.get("updated") or as_of
        created_new = True

    write_json(card_path, final_card)

    # 2. Merge notes.json (dedup)
    notes_path = os.path.join(target_dir, "notes.json")
    existing_notes_raw = load_json(notes_path, {"notes": []})
    existing_notes = existing_notes_raw.get("notes") if isinstance(existing_notes_raw, dict) else (existing_notes_raw if isinstance(existing_notes_raw, list) else [])
    draft_notes_raw = load_json(os.path.join(draft_dir, "notes-append.draft.json"), {"notes": []})
    incoming_notes = draft_notes_raw.get("notes") if isinstance(draft_notes_raw, dict) else []
    notes_combined = list(existing_notes)
    if archived_note:
        notes_combined.append(archived_note)
    seen_notes = {(str(n.get("date") or ""), str(n.get("text") or "")) for n in notes_combined if isinstance(n, dict)}
    for n in incoming_notes or []:
        if not isinstance(n, dict) or not n.get("text"):
            continue
        key = (str(n.get("date") or as_of), str(n.get("text")))
        if key not in seen_notes:
            seen_notes.add(key)
            notes_combined.append({"date": key[0], "text": key[1]})
    write_json(notes_path, {"notes": notes_combined})

    # 3. Merge sources.json (dedup)
    sources_path = os.path.join(target_dir, "sources.json")
    existing_sources_raw = load_json(sources_path, {"sources": []})
    existing_sources = existing_sources_raw.get("sources") if isinstance(existing_sources_raw, dict) else (existing_sources_raw if isinstance(existing_sources_raw, list) else [])
    draft_sources_raw = load_json(os.path.join(draft_dir, "sources-append.draft.json"), {"sources": []})
    incoming_sources = draft_sources_raw.get("sources") if isinstance(draft_sources_raw, dict) else []
    sources_combined = list(existing_sources)
    seen_sources = {(str(s.get("title") or ""), str(s.get("url") or "")) for s in sources_combined if isinstance(s, dict)}
    for s in incoming_sources or []:
        if not isinstance(s, dict) or not (s.get("title") or s.get("url")):
            continue
        key = (str(s.get("title") or s.get("url")), str(s.get("url") or ""))
        if key not in seen_sources:
            seen_sources.add(key)
            sources_combined.append({"title": key[0], "url": key[1]})
    write_json(sources_path, {"sources": sources_combined})

    # 4. Merge timeline.json (dedup & chronological)
    timeline_path = os.path.join(target_dir, "timeline.json")
    existing_tl_raw = load_json(timeline_path, {"timeline": []})
    existing_tl = existing_tl_raw.get("timeline") if isinstance(existing_tl_raw, dict) else (existing_tl_raw if isinstance(existing_tl_raw, list) else [])
    draft_tl_raw = load_json(os.path.join(draft_dir, "timeline-append.draft.json"), {"timeline": []})
    incoming_tl = draft_tl_raw.get("timeline") if isinstance(draft_tl_raw, dict) else []
    tl_combined = list(existing_tl)
    seen_tl = {(str(t.get("date") or ""), str(t.get("event") or "")) for t in tl_combined if isinstance(t, dict)}
    for t in incoming_tl or []:
        if not isinstance(t, dict) or not t.get("event"):
            continue
        key = (str(t.get("date") or as_of), str(t.get("event")))
        if key not in seen_tl:
            seen_tl.add(key)
            tl_combined.append({"date": key[0], "event": key[1]})
    tl_combined.sort(key=lambda x: str(x.get("date") or ""))
    write_json(timeline_path, {"timeline": tl_combined})

    # 5. Ensure Research Queue (Card-centric {id, addedFrom})
    queue_added = False
    if add_queue:
        queue_path = os.path.join(root, "data", "research-queue.json")
        queue_obj = load_json(queue_path, {"items": []})
        if not isinstance(queue_obj, dict):
            queue_obj = {"items": []}
        items = list(queue_obj.get("items") or [])
        if not any(isinstance(it, dict) and it.get("id") == card_id for it in items):
            items.append({"id": card_id, "addedFrom": "Market Research Workflow"})
            queue_obj["items"] = items
            write_json(queue_path, queue_obj)
            queue_added = True

    # 6. Optional Thesis update (strict Reference-only per data/theses/schema.json)
    thesis_updated = False
    thesis_draft = load_json(os.path.join(draft_dir, "thesis-assessment.draft.json"), {}) or {}
    target_thesis_id = thesis_draft.get("thesisId") or final_card.get("thesisId")
    if apply_thesis and target_thesis_id:
        safe_tid = validate_safe_id(str(target_thesis_id), "thesisId")
        thesis_path = os.path.join(root, "data", "theses", f"{safe_tid}.json")
        thesis_obj = load_json(thesis_path, None)
        if isinstance(thesis_obj, dict):
            linked = list(thesis_obj.get("linkedResearch") or [])
            if not any(isinstance(r, dict) and r.get("researchId") == card_id for r in linked):
                linked.append({"researchId": card_id})
            thesis_obj["linkedResearch"] = linked
            sug_status = str(thesis_draft.get("suggestedThesisStatus") or "").strip()
            if sug_status in VALID_THESIS_STATUSES:
                thesis_obj["status"] = sug_status
            sug_conf = str(thesis_draft.get("suggestedConfidence") or "").strip()
            if sug_conf in VALID_CONFIDENCES:
                thesis_obj["confidence"] = sug_conf
            thesis_obj["updatedAt"] = as_of
            write_json(thesis_path, thesis_obj)
            thesis_updated = True

    # 7. Record approval audit stamp in draft dir
    approval_record = {
        "approvedAt": taipei_now().isoformat(timespec="seconds"),
        "draftId": safe_draft_id,
        "cardId": card_id,
        "createdNewCard": created_new,
        "queueAdded": queue_added,
        "thesisUpdated": thesis_updated,
        "thesisId": target_thesis_id if thesis_updated else None,
    }
    write_json(os.path.join(draft_dir, "approved.json"), approval_record)
    return approval_record


def main() -> int:
    parser = argparse.ArgumentParser(description="Investor Twin Market Research Workflow Runner (Phase B)")
    parser.add_argument("--root", default=REPO_ROOT)
    parser.add_argument("--mode", required=True, choices=("list-drafts", "outline", "run", "approve"))
    parser.add_argument("--topic", default="")
    parser.add_argument("--card-id", default="")
    parser.add_argument("--thesis-id", default="")
    parser.add_argument("--skills", default=",".join(AVAILABLE_SKILLS))
    parser.add_argument("--outline-file", default="")
    parser.add_argument("--draft-id", default="")
    parser.add_argument("--apply-thesis", action="store_true")
    parser.add_argument("--no-queue", action="store_true")
    parser.add_argument("--model", default="")
    parser.add_argument("--offline-mock", action="store_true")
    args = parser.parse_args()

    root = os.path.abspath(args.root)
    model = resolve_model(root, args.model or None)
    skills = [s.strip() for s in str(args.skills or "").split(",") if s.strip()]

    try:
        if args.mode == "list-drafts":
            print(json.dumps({"ok": True, "drafts": list_drafts(root)}, ensure_ascii=False))
            return 0

        if args.mode == "outline":
            if not args.topic.strip() and not args.card_id.strip():
                raise ValueError("--topic or --card-id is required for outline mode")
            topic = args.topic.strip() or args.card_id.strip()
            outline = generate_outline(
                root,
                topic=topic,
                card_id=args.card_id.strip() or None,
                thesis_id=args.thesis_id.strip() or None,
                skills=skills,
                model=model,
                offline_mock=args.offline_mock,
            )
            print(json.dumps({"ok": True, "outline": outline}, ensure_ascii=False))
            return 0

        if args.mode == "run":
            if args.outline_file:
                outline = load_json(args.outline_file)
                if not isinstance(outline, dict):
                    raise ValueError(f"Invalid outline file: {args.outline_file}")
            else:
                if not args.topic.strip() and not args.card_id.strip():
                    raise ValueError("--outline-file or --topic/--card-id is required for run mode")
                outline = generate_outline(
                    root,
                    topic=args.topic.strip() or args.card_id.strip(),
                    card_id=args.card_id.strip() or None,
                    thesis_id=args.thesis_id.strip() or None,
                    skills=skills,
                    model=model,
                    offline_mock=args.offline_mock,
                )
            res = run_research_to_draft(root, outline, model=model, offline_mock=args.offline_mock)
            print(json.dumps({"ok": True, "result": res}, ensure_ascii=False))
            return 0

        if args.mode == "approve":
            if not args.draft_id.strip():
                raise ValueError("--draft-id is required for approve mode")
            res = approve_draft(
                root,
                draft_id=args.draft_id.strip(),
                apply_thesis=bool(args.apply_thesis),
                add_queue=not bool(args.no_queue),
            )
            print(json.dumps({"ok": True, "approval": res}, ensure_ascii=False))
            return 0

    except PermissionError as exc:
        if "MISSING_API_KEY" in str(exc):
            print(json.dumps({"ok": False, "error": "missing_api_key", "message": "未設定 GEMINI_API_KEY（請先執行 scripts/set-gemini-key.ps1 或設定 .env.local）"}, ensure_ascii=False))
            return 10
        print(json.dumps({"ok": False, "error": "permission_error", "message": str(exc)}, ensure_ascii=False))
        return 1
    except Exception as exc:
        print(json.dumps({"ok": False, "error": "runner_error", "message": str(exc)}, ensure_ascii=False))
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
