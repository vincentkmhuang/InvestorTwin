#!/usr/bin/env python3
"""Investor Twin — Today Workbench AI Quick-Verify Runner (D-014, Option A).

Zero external pip dependencies. Strictly READ-ONLY:
  - Reads workflows/today-workbench/skills/<skill>/SKILL.md dynamically.
  - Reads local Watch / Investment Check item + linked Research Card / Thesis / Case.
  - Runs 2-stage Gemini REST (Stage 1: Google Search Grounding; Stage 2: JSON extraction)
    OR accepts --fixture-json for deterministic offline testing.
  - Applies deterministic constitutional guardrails (4-class evidence, Watch corroboration gate,
    strict no-recommendation sanitizer).
  - NEVER writes to data/investment-checks.json, data/investor-watch.json, data/theses/,
    data/investment-cases.json, or research/. Final write requires explicit Human Gate approval.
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

VALID_CHECK_STATUSES = ("SUPPORTED", "CHALLENGED", "CHANGED", "UNKNOWN")
VALID_WATCH_ACTIONS = ("KEEP_QUIET", "CREATE_CHECK", "ESCALATE_QUEUE")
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


def load_skill_spec(root: str, skill_name: str) -> str:
    path = os.path.join(root, "workflows", "today-workbench", "skills", skill_name, "SKILL.md")
    if not os.path.isfile(path):
        return ""
    return open(path, encoding="utf-8").read().strip()


def sanitize_no_recommendation(text: str) -> str:
    s = str(text or "").strip()
    if not s:
        return ""
    zh_repl = (
        ("建議買進", "值得持續觀察"),
        ("建議賣出", "需留意假設風險"),
        ("建議加碼", "值得進一步查核"),
        ("建議減碼", "需留意風險曝險"),
        ("應該買", "值得觀察"),
        ("應該賣", "值得留意風險"),
        ("買進", "正面關注"),
        ("賣出", "風險關注"),
        ("加碼", "提高關注"),
        ("減碼", "降低風險關注"),
    )
    for src, dst in zh_repl:
        s = s.replace(src, dst)
    # Also neutralize forbidden Assessment tokens (BUY / SELL / ADD / EXIT)
    s = re.sub(r"\b(STRONG\s+BUY|BUY|SELL|ADD|EXIT|SHORT)\b", "REVIEW", s, flags=re.I)
    return s.strip()


def normalize_evidence_dict(raw) -> dict:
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


def normalize_sources(raw, grounding_sources=None) -> list:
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
            "date": date or "",
            "url": url if url.startswith(("http://", "https://")) else "",
        })
    if not out and isinstance(grounding_sources, list):
        for g in grounding_sources[:4]:
            if not isinstance(g, dict):
                continue
            title = str(g.get("title") or "").strip()
            url = str(g.get("url") or "").strip()
            if title or url:
                out.append({"source": title or "Google Grounding", "title": title or url, "date": "", "url": url})
    return out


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


def load_check_context(root: str, check_item: dict) -> dict:
    ctx = {"researchCard": None, "thesis": None, "matchingCases": []}
    ref = str(check_item.get("researchRef") or "").strip()
    if ref:
        card = load_json(os.path.join(root, "research", ref, "card.json"))
        if isinstance(card, dict):
            ctx["researchCard"] = {
                "id": ref,
                "title": card.get("title") or ref,
                "summary": card.get("summary") or "",
                "investmentThesis": card.get("investmentThesis") or "",
                "conclusion": (card.get("researchConclusion") or {}).get("conclusion") or "",
                "conclusionStatus": (card.get("researchConclusion") or {}).get("status") or "",
                "thesisId": card.get("thesisId") or "",
            }
            tid = str(card.get("thesisId") or "").strip()
            if tid:
                th = load_json(os.path.join(root, "data", "theses", f"{tid}.json"))
                if isinstance(th, dict):
                    ctx["thesis"] = {
                        "thesisId": tid,
                        "title": th.get("title") or tid,
                        "status": th.get("status") or "",
                        "thesis": th.get("thesis") or "",
                    }
    cases_store = load_json(os.path.join(root, "data", "investment-cases.json"), {})
    company_hint = str(check_item.get("relatedCompany") or "").strip().lower()
    for c in (cases_store.get("cases") or []):
        if not isinstance(c, dict):
            continue
        rids = [str(r).strip() for r in (c.get("researchIds") or [])]
        comp = c.get("company") if isinstance(c.get("company"), dict) else {}
        tk = str(comp.get("ticker") or "").strip().lower()
        nm = str(comp.get("name") or "").strip().lower()
        if (ref and ref in rids) or (company_hint and (company_hint in tk or company_hint in nm)):
            th = c.get("thesis") if isinstance(c.get("thesis"), dict) else {}
            ctx["matchingCases"].append({
                "id": c.get("id"),
                "title": c.get("title"),
                "ticker": comp.get("ticker"),
                "killCriteria": (th.get("killCriteria") or [])[:3],
                "toBeVerified": [
                    (tv.get("text") if isinstance(tv, dict) else str(tv))
                    for tv in (th.get("toBeVerified") or [])[:3]
                ],
            })
    return ctx


def load_watch_context(root: str) -> list:
    cards = []
    for p in sorted(glob.glob(os.path.join(root, "research", "*", "card.json")))[:12]:
        c = load_json(p)
        if isinstance(c, dict):
            cards.append({
                "id": c.get("id") or os.path.basename(os.path.dirname(p)),
                "title": c.get("title") or "",
                "investmentThesis": c.get("investmentThesis") or "",
            })
    return cards


def build_check_prompts(today: str, check_item: dict, ctx: dict, skill_md: str):
    ctx_json = json.dumps(ctx, ensure_ascii=False, indent=2)
    stage1 = f"""你是 Investor Twin 今日工作台的快速查證研究員（Quick Verify Associate）。今天是 {today}。
請使用 Google Search 查核以下 Investment Check 問題，嚴格遵守下方技能規格書，輸出繁體中文客觀查核報告。

### 技能規格書（Single Source of Truth）
{skill_md}

### 待檢查項目（Investment Check）
- 問題：{check_item.get('question') or '--'}
- 觸發事件：{check_item.get('triggerTitle') or check_item.get('triggerEventRef') or '--'}
- 指定相關公司／持股：{check_item.get('relatedCompany') or '未指定（請勿猜測未指定之持股）'}
- 已連結 Research Card：{check_item.get('researchRef') or '尚未連結'}

### 本機關聯研究背景（唯讀）
{ctx_json}

### 要求
1. 嚴格區分 FACT（附日期與主流／官方來源）、ESTIMATE、INFERENCE、UNKNOWN。
2. 不可輸出買賣建議（禁止出現 BUY / SELL / ADD / EXIT / 買進 / 賣出 / 加碼 / 減碼）與自動目標價。
3. 若公開證據不足以證實或反駁，請誠實判定建議狀態為 UNKNOWN。
"""
    stage2_tpl = """請將下方查證報告嚴格轉換為單一純 JSON 物件（無 Markdown 包裹、無多餘說明）：
{
  "suggestedStatus": "SUPPORTED | CHALLENGED | CHANGED | UNKNOWN",
  "summary": "2-3 句客觀查證總結（無買賣建議）",
  "evidence": {
    "FACT": ["客觀已查核事實（附來源與日期）"],
    "ESTIMATE": ["明示出處之估計或指引"],
    "INFERENCE": ["基於事實與研究背景之推論"],
    "UNKNOWN": ["目前公開資料仍無法確認的缺口"]
  },
  "sources": [
    {"source": "媒體或官方機構", "title": "報導或公告標題", "date": "YYYY-MM-DD", "url": "https://..."}
  ],
  "suggestedNote": "1-2 句可直接供投資人審閱寫入 Assessment 的紀錄（禁止 BUY/SELL/ADD/EXIT）",
  "recommendedNextStep": "非交易性下一步建議（如：維持觀察 / 連結研究卡進 Queue / 啟動季報覆盤）"
}

### 查證報告原文
"""
    return stage1, stage2_tpl


def build_watch_prompts(today: str, watch_item: dict, cards_ctx: list, skill_md: str):
    cards_json = json.dumps(cards_ctx, ensure_ascii=False, indent=2)
    stage1 = f"""你是 Investor Twin 今日工作台的靜音證據查核員（Watch Evidence Scanner）。今天是 {today}。
請使用 Google Search 查核以下 Investor Watch 個人疑問，判斷近期公開主流來源／官方公告是否出現「實質可核實的新 Evidence」。

### 技能規格書（Single Source of Truth）
{skill_md}

### 待查核觀察項目（Investor Watch — 本質為 UNKNOWN，非既成事實）
- Watch 主題：{watch_item.get('watchTheme') or '--'}
- 原始觀察：{watch_item.get('rawObservation') or '--'}
- 注意方向：{watch_item.get('attentionDirection') or '--'}
- 既有驗證備註：{watch_item.get('verificationNote') or '--'}

### 本機既有研究卡背景（唯讀）
{cards_json}

### 嚴格紅線
1. 唯有找到官方公告／財報／法說，或至少兩家主流權威媒體證實實質進展，才可回報 hasMaterialEvidence = true；若只有傳聞、舊聞或找不到新證據，必須回報 hasMaterialEvidence = false 並建議保持安靜。
2. 嚴禁輸出買賣建議（BUY/SELL/ADD/EXIT/買進/賣出）。
"""
    stage2_tpl = """請將下方靜音查核報告嚴格轉換為單一純 JSON 物件（無 Markdown 包裹、無多餘說明）：
{
  "hasMaterialEvidence": false,
  "quietVerdict": "1 句明確結論（無新證據時寫明：尚無重大新 Evidence，建議維持安靜觀察）",
  "evidence": {
    "FACT": [],
    "ESTIMATE": [],
    "INFERENCE": [],
    "UNKNOWN": []
  },
  "sources": [
    {"source": "媒體或官方機構", "title": "標題", "date": "YYYY-MM-DD", "url": "https://..."}
  ],
  "suggestedVerificationNote": "含查核日期之精簡驗證備註（禁止 BUY/SELL/ADD/EXIT）",
  "suggestedAction": "KEEP_QUIET | CREATE_CHECK | ESCALATE_QUEUE"
}

### 查核報告原文
"""
    return stage1, stage2_tpl


def normalize_check_draft(raw: dict, check_item: dict, today: str, model: str, grounding=None) -> dict:
    status = str(raw.get("suggestedStatus") or "UNKNOWN").strip().upper()
    if status not in VALID_CHECK_STATUSES:
        status = "UNKNOWN"
    evidence = normalize_evidence_dict(raw.get("evidence"))
    sources = normalize_sources(raw.get("sources"), grounding)
    # Conservative guardrail: if no FACT and no ESTIMATE, cannot claim SUPPORTED/CHALLENGED/CHANGED
    if status != "UNKNOWN" and not evidence["FACT"] and not evidence["ESTIMATE"]:
        status = "UNKNOWN"
    summary = sanitize_no_recommendation(raw.get("summary") or "目前公開資料尚不足以形成明確結論，建議維持 UNKNOWN 並持續追蹤。")
    note = sanitize_no_recommendation(raw.get("suggestedNote") or summary)
    next_step = sanitize_no_recommendation(raw.get("recommendedNextStep") or "維持觀察，待更多公開 Evidence 補齊後再決定是否升級研究。")
    return {
        "ok": True,
        "mode": "check",
        "skill": "investment-check-verifier",
        "checkId": check_item.get("id"),
        "researchRef": check_item.get("researchRef") or None,
        "asOf": today,
        "model": model,
        "readOnlyDraft": True,
        "suggestedStatus": status,
        "summary": summary,
        "evidence": evidence,
        "sources": sources,
        "suggestedNote": note,
        "recommendedNextStep": next_step,
    }


def normalize_watch_draft(raw: dict, watch_item: dict, today: str, model: str, grounding=None) -> dict:
    has_ev = bool(raw.get("hasMaterialEvidence"))
    evidence = normalize_evidence_dict(raw.get("evidence"))
    sources = normalize_sources(raw.get("sources"), grounding)
    action = str(raw.get("suggestedAction") or "KEEP_QUIET").strip().upper()
    if action not in VALID_WATCH_ACTIONS:
        action = "KEEP_QUIET"

    # Deterministic corroboration gate: cannot claim material evidence with zero FACT and zero sources!
    if has_ev and (not evidence["FACT"] or not sources):
        has_ev = False
        action = "KEEP_QUIET"

    if not has_ev:
        action = "KEEP_QUIET"
        verdict = sanitize_no_recommendation(
            raw.get("quietVerdict") or f"截至 {today} 公開來源查核，尚無足以證實或推翻此觀察之重大新 Evidence，建議維持安靜。"
        )
        ver_note = sanitize_no_recommendation(
            raw.get("suggestedVerificationNote") or f"[{today} 公開查核] 尚無重大新 Evidence，維持安靜觀察（非 FACT）。"
        )
    else:
        verdict = sanitize_no_recommendation(raw.get("quietVerdict") or "發現可核實之新 Evidence 候選，請人工審閱後決定是否升級。")
        ver_note = sanitize_no_recommendation(
            raw.get("suggestedVerificationNote") or f"[{today} 公開查核] {verdict}"
        )
    return {
        "ok": True,
        "mode": "watch",
        "skill": "watch-evidence-scanner",
        "watchId": watch_item.get("id"),
        "asOf": today,
        "model": model,
        "readOnlyDraft": True,
        "hasMaterialEvidence": has_ev,
        "quietVerdict": verdict,
        "evidence": evidence,
        "sources": sources,
        "suggestedVerificationNote": ver_note,
        "suggestedAction": action,
    }


def emit_json(payload: dict) -> None:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


def main(argv: list[str]) -> int:
    root = REPO_ROOT
    mode = ""
    item_id = ""
    fixture_json = None
    cli_model = None

    i = 1
    while i < len(argv):
        arg = argv[i]
        if arg in ("check", "watch") and not mode:
            mode = arg
            i += 1
        elif arg == "--root" and i + 1 < len(argv):
            root = os.path.abspath(argv[i + 1])
            i += 2
        elif arg == "--mode" and i + 1 < len(argv):
            mode = argv[i + 1].strip().lower()
            i += 2
        elif arg == "--id" and i + 1 < len(argv):
            item_id = argv[i + 1].strip()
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

    if mode not in ("check", "watch") or not item_id:
        emit_json({"ok": False, "error": "invalid_args", "message": "Usage: run-today-verify-ai.py <check|watch> --id <id>"})
        return 2

    today = taipei_today()
    model = resolve_model(root, cli_model)

    if mode == "check":
        store = load_json(os.path.join(root, "data", "investment-checks.json"), {})
        target = next((r for r in (store.get("items") or []) if isinstance(r, dict) and str(r.get("id") or "") == item_id), None)
        if not target:
            emit_json({"ok": False, "error": "not_found", "message": f"Investment Check not found: {item_id}"})
            return 1
        skill_md = load_skill_spec(root, "investment-check-verifier")
        ctx = load_check_context(root, target)
        stage1, stage2_tpl = build_check_prompts(today, target, ctx, skill_md)
    else:
        store = load_json(os.path.join(root, "data", "investor-watch.json"), {})
        target = next((r for r in (store.get("items") or []) if isinstance(r, dict) and str(r.get("id") or "") == item_id), None)
        if not target:
            emit_json({"ok": False, "error": "not_found", "message": f"Investor Watch not found: {item_id}"})
            return 1
        skill_md = load_skill_spec(root, "watch-evidence-scanner")
        cards_ctx = load_watch_context(root)
        stage1, stage2_tpl = build_watch_prompts(today, target, cards_ctx, skill_md)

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
                "message": "尚未設定 GEMINI_API_KEY（請於本機 .env.local 設定金鑰，或直接使用頁內手動表單填寫）。",
            })
            return 10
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
            grounded_report = extract_text(r1)
            grounding = extract_grounding(r1)
            r2 = call_gemini_api(
                api_key,
                model,
                {
                    "contents": [{"role": "user", "parts": [{"text": stage2_tpl + grounded_report}]}],
                    "generationConfig": {"temperature": 0.0, "responseMimeType": "application/json"},
                },
                timeout=60,
            )
            raw_ai = parse_json_text(extract_text(r2))
        except Exception as exc:
            emit_json({"ok": False, "error": "ai_verify_failed", "message": f"AI 查證呼叫失敗：{exc}"})
            return 1

    if mode == "check":
        draft = normalize_check_draft(raw_ai, target, today, model, grounding)
    else:
        draft = normalize_watch_draft(raw_ai, target, today, model, grounding)

    emit_json(draft)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
