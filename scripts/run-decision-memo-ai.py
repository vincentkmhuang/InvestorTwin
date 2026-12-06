#!/usr/bin/env python3
"""Investor Twin — Pre-Decision Memo & Playbook Readiness Audit Runner (D-017).

Zero external pip dependencies. STRICTLY READ-ONLY:
- Never modifies data/investment-cases.json, data/theses/*.json, or research/<id>/
- Reuses `scripts/model-builder-engine.py` (`compute_model_bundle`) for deterministic
  valuation, safety-margin positioning, staleness check (> 90 days), and 10-rule model-audit
- Loads canonical spec `workflows/model-builder/skills/decision-memo-audit/SKILL.md`
- Enforces deterministic readiness gate (`BLOCKED_FIX_MODEL` / `NEEDS_VERIFICATION` /
  `READY_FOR_HUMAN_DECISION`) that LLM output cannot override
- Strips any recommendation language (Impact ≠ Recommendation) and returns a structured
  inline Human Gate draft for optional pre-fill into Decision / Position Playbook forms
"""
from __future__ import annotations

import argparse
import datetime
import importlib.util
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
SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_MODEL = "gemini-3.8-flash"
GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
TAIPEI_TZ = datetime.timezone(datetime.timedelta(hours=8))
STALE_DAYS_THRESHOLD = 90


def load_model_engine():
    path = os.path.join(SCRIPTS_DIR, "model-builder-engine.py")
    spec = importlib.util.spec_from_file_location("model_builder_engine_memo", path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


MB_ENGINE = load_model_engine()

EXTRA_FORBIDDEN_TERMS = (
    "買進評級",
    "賣出評級",
    "持有評級",
    "建議進場",
    "建議出場",
    "建議加碼",
    "建議減碼",
    "建議買入",
    "建議賣出",
    "sell rating",
    "hold rating",
)


def taipei_now() -> datetime.datetime:
    return datetime.datetime.now(TAIPEI_TZ)


def today_str() -> str:
    return taipei_now().strftime("%Y-%m-%d")


def load_json(path: str, default=None):
    if not path or not os.path.isfile(path):
        return default
    with open(path, encoding="utf-8-sig") as handle:
        return json.load(handle)


def read_text(path: str) -> str:
    if not path or not os.path.isfile(path):
        return ""
    with open(path, encoding="utf-8-sig") as handle:
        return handle.read()


def load_env_file(root: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for fn in (".env.local", ".env"):
        p = os.path.join(root, fn)
        if not os.path.isfile(p):
            continue
        try:
            with open(p, encoding="utf-8-sig") as handle:
                for raw in handle:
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
    return str(os.environ.get("GEMINI_API_KEY") or load_env_file(root).get("GEMINI_API_KEY") or "").strip()


def resolve_model(root: str, cli_model: str | None = None) -> str:
    if cli_model and cli_model.strip():
        return cli_model.strip()
    return str(os.environ.get("GEMINI_MODEL") or load_env_file(root).get("GEMINI_MODEL") or DEFAULT_MODEL).strip() or DEFAULT_MODEL


def validate_safe_id(val: str, label: str) -> str:
    s = str(val or "").strip()
    if not s or not re.match(r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,89}$", s) or ".." in s:
        raise ValueError(f"Invalid {label}: {s!r}")
    return s


def load_decision_memo_spec(root: str) -> str:
    path = os.path.join(root, "workflows", "model-builder", "skills", "decision-memo-audit", "SKILL.md")
    text = read_text(path)
    if not text:
        raise FileNotFoundError("Missing workflows/model-builder/skills/decision-memo-audit/SKILL.md")
    return text


def sanitize_no_recommendation(text: str) -> tuple[str, list[str]]:
    cleaned = str(text or "")
    hits: list[str] = []
    for term in tuple(MB_ENGINE.FORBIDDEN_RECOMMENDATION_TERMS) + EXTRA_FORBIDDEN_TERMS:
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


def parse_date_safe(raw: str | None) -> datetime.date | None:
    if not raw:
        return None
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", str(raw))
    if not m:
        return None
    try:
        return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def load_full_case_context(root: str, case_id: str) -> dict:
    safe_id = validate_safe_id(case_id, "caseId")
    store = load_json(os.path.join(root, "data", "investment-cases.json"), {"cases": []}) or {}
    case_obj = next((c for c in (store.get("cases") or []) if isinstance(c, dict) and c.get("id") == safe_id), None)
    if not case_obj:
        raise FileNotFoundError(f"Investment Case not found: {safe_id}")

    card_id = (case_obj.get("researchIds") or [None])[0]
    card_obj = load_json(os.path.join(root, "research", card_id, "card.json"), None) if card_id else None
    notes_raw = load_json(os.path.join(root, "research", card_id, "notes.json"), {"notes": []}) if card_id else {"notes": []}
    notes_list = (notes_raw.get("notes") if isinstance(notes_raw, dict) else notes_raw) or []

    thesis_id = case_obj.get("thesisId") or (card_obj.get("thesisId") if isinstance(card_obj, dict) else None)
    thesis_obj = load_json(os.path.join(root, "data", "theses", f"{thesis_id}.json"), None) if thesis_id else None

    latest_earnings = None
    er_base = os.path.join(root, "research", "_earnings_drafts")
    if os.path.isdir(er_base):
        for name in sorted(os.listdir(er_base), reverse=True):
            if not name.startswith(safe_id):
                continue
            eo = load_json(os.path.join(er_base, name, "earnings-output.draft.json"), None)
            if isinstance(eo, dict):
                trig = eo.get("triggerEvaluation") or {}
                latest_earnings = {
                    "draftId": name,
                    "period": eo.get("period"),
                    "asOf": eo.get("asOf"),
                    "assessment": trig.get("assessment"),
                    "decisionTrigger": trig.get("decisionTrigger"),
                    "triggeredCount": trig.get("triggeredCount", 0),
                    "warningCount": trig.get("warningCount", 0),
                }
                break

    return {
        "case": case_obj,
        "cardId": card_id,
        "card": card_obj,
        "recentNotes": notes_list[-5:] if isinstance(notes_list, list) else [],
        "thesisId": thesis_id,
        "thesis": thesis_obj,
        "latestEarnings": latest_earnings,
    }


def evaluate_deterministic_readiness(case_obj: dict, as_of: str) -> dict:
    """Deterministic mathematical, model-audit, staleness, and Playbook completeness gate."""
    bundle = MB_ENGINE.compute_full_model({"asOf": as_of, "case": case_obj})
    profile = case_obj.get("valuationProfile") or {}
    val = case_obj.get("valuation") or {}
    comp_val = ((bundle.get("case") or {}).get("valuation")) or {}
    prim_name = profile.get("primaryMethod") or ""
    audit = bundle.get("audit") or {}

    bear = comp_val.get("bear")
    base = comp_val.get("base")
    bull = comp_val.get("bull")
    buy_under = comp_val.get("buyUnder")
    current_price = comp_val.get("currentPrice")
    mos = comp_val.get("marginOfSafety")

    discount_to_base_pct = None
    if isinstance(current_price, (int, float)) and isinstance(base, (int, float)) and base > 0:
        discount_to_base_pct = round((current_price - base) / base, 4)

    if not isinstance(current_price, (int, float)) or not isinstance(buy_under, (int, float)) or buy_under <= 0:
        price_status = "UNPRICED"
    elif current_price <= buy_under:
        price_status = "BELOW_BUY_UNDER"
    elif current_price <= buy_under * 1.10:
        price_status = "NEAR_BUY_UNDER_10PCT"
    else:
        price_status = "ABOVE_BUY_UNDER"

    # Valuation staleness check (> 90 days)
    today_d = parse_date_safe(as_of) or taipei_now().date()
    origin_date = parse_date_safe((case_obj.get("origin") or {}).get("updatedAt"))
    input_dates: list[datetime.date] = []
    for method_map in (val.get("methodInputs") or {}).values():
        if isinstance(method_map, dict):
            for field_obj in method_map.values():
                if isinstance(field_obj, dict):
                    d = parse_date_safe(field_obj.get("asOf"))
                    if d:
                        input_dates.append(d)
    latest_val_date = max([d for d in ([origin_date] + input_dates) if d], default=None)
    days_since_update = (today_d - latest_val_date).days if latest_val_date else None
    is_stale = bool(days_since_update is not None and days_since_update > STALE_DAYS_THRESHOLD)

    # Playbook & Thesis completeness audit
    pb = case_obj.get("positionPlaybook") or {}
    case_th = case_obj.get("thesis") or {}
    entry_triggers = [x for x in (pb.get("entryTriggers") or []) if str(x or "").strip()]
    monitoring_items = [x for x in (pb.get("monitoringItems") or []) if x]
    kill_criteria = [x for x in (case_th.get("killCriteria") or []) if str(x or "").strip()]
    open_to_verify = []
    for item in (case_th.get("toBeVerified") or []):
        if isinstance(item, dict):
            if str(item.get("status") or "open").lower() not in ("verified", "resolved", "closed"):
                open_to_verify.append(item.get("text") or str(item))
        elif str(item or "").strip():
            open_to_verify.append(str(item))

    blocking_issues: list[str] = []
    warnings: list[str] = []

    if audit.get("criticalCount", 0) > 0:
        blocking_issues.append(f"model-audit 存在 {audit.get('criticalCount')} 項 CRITICAL 錯誤，請先修正模型參數。")
    if not profile.get("userConfirmed"):
        blocking_issues.append("valuationProfile.userConfirmed 尚未經人工確認。")
    if base is None:
        blocking_issues.append(f"主估值方法（{prim_name or '未指定'}）尚未算出有效 Base 估值。")

    if is_stale:
        warnings.append(f"估值基準距今已 {days_since_update} 天（超過 {STALE_DAYS_THRESHOLD} 天門檻），建議先確認最新財報與現價。")
    if not kill_criteria:
        warnings.append("尚未設定可量化的 Kill Criteria（失效警戒線）。")
    if not entry_triggers:
        warnings.append("Position Playbook 尚未設定分批進場觸發條件（Entry Triggers）。")
    if not monitoring_items:
        warnings.append("Position Playbook 尚未設定持續追蹤指標（Monitoring Items）。")
    if pb.get("targetPosition") is None or pb.get("initialPosition") is None:
        warnings.append("尚未填寫 Target Position 或 Initial Position 上限比例。")
    if open_to_verify:
        warnings.append(f"尚有 {len(open_to_verify)} 項待驗證問題（toBeVerified）未結案。")
    if price_status == "ABOVE_BUY_UNDER":
        warnings.append(f"目前現價（{current_price}）高於安全邊際 Buy Under（{buy_under}），左側安全邊際尚未出現。")

    if blocking_issues:
        readiness_status = "BLOCKED_FIX_MODEL"
    elif warnings:
        readiness_status = "NEEDS_VERIFICATION"
    else:
        readiness_status = "READY_FOR_HUMAN_DECISION"

    return {
        "readinessStatus": readiness_status,
        "valuation": {
            "primaryMethod": prim_name or "--",
            "bear": bear,
            "base": base,
            "bull": bull,
            "buyUnder": buy_under,
            "currentPrice": current_price,
            "marginOfSafety": mos,
            "discountToBasePct": discount_to_base_pct,
            "priceVsBuyUnderStatus": price_status,
        },
        "modelAudit": {
            "status": audit.get("status") or "UNKNOWN",
            "criticalCount": audit.get("criticalCount", 0),
            "warnCount": audit.get("warnCount", 0),
        },
        "staleness": {
            "latestValuationDate": latest_val_date.isoformat() if latest_val_date else None,
            "daysSinceUpdate": days_since_update,
            "isStale": is_stale,
            "thresholdDays": STALE_DAYS_THRESHOLD,
        },
        "playbookCompleteness": {
            "hasTargetPosition": pb.get("targetPosition") is not None,
            "hasInitialPosition": pb.get("initialPosition") is not None,
            "entryTriggersCount": len(entry_triggers),
            "monitoringItemsCount": len(monitoring_items),
            "killCriteriaCount": len(kill_criteria),
            "openToBeVerifiedCount": len(open_to_verify),
        },
        "blockingIssues": blocking_issues,
        "warnings": warnings,
    }


def call_gemini(api_key: str, model: str, body: dict, label: str, timeout: int = 120, retries: int = 2) -> dict:
    url = f"{GEMINI_API_BASE}/{urllib.parse.quote(model, safe='')}:generateContent?key={urllib.parse.quote(api_key, safe='')}"
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    last_exc = None
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=ssl.create_default_context()) as resp:
                return json.loads(resp.read().decode("utf-8", errors="replace"))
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


def extract_candidate_text(resp: dict) -> str:
    cands = resp.get("candidates") or []
    if not cands:
        raise RuntimeError("Gemini returned no candidates")
    parts = ((cands[0].get("content") or {}).get("parts")) or []
    txt = "\n".join(str(p.get("text") or "") for p in parts if isinstance(p, dict) and p.get("text")).strip()
    if not txt:
        raise RuntimeError("Gemini returned empty text")
    return txt


def parse_json_text(raw: str) -> dict:
    t = str(raw or "").strip()
    if t.startswith("```"):
        t = re.sub(r"^```(?:json)?\s*", "", t, flags=re.I)
        t = re.sub(r"\s*```$", "", t)
    s, e = t.find("{"), t.rfind("}")
    if s >= 0 and e > s:
        t = t[s : e + 1]
    return json.loads(t)


def run_decision_memo_audit(root: str, case_id: str, model: str, offline_mock: bool = False) -> dict:
    spec_text = load_decision_memo_spec(root)
    ctx = load_full_case_context(root, case_id)
    case_obj = ctx["case"]
    as_of = today_str()

    det = evaluate_deterministic_readiness(case_obj, as_of)
    val = det["valuation"]
    pb_existing = case_obj.get("positionPlaybook") or {}
    card_id = ctx["cardId"] or ""
    case_title = case_obj.get("title") or case_obj.get("id")

    if offline_mock:
        buy_under_str = f"{val['buyUnder']}" if val["buyUnder"] is not None else "安全邊際區間"
        ai_part = {
            "executiveSummary": (
                f"[FACT] {case_title} 目前主估值（{val['primaryMethod']}）Base 為 {val['base']}、Buy Under 為 {val['buyUnder']}、"
                f"現價為 {val['currentPrice']}（位階：{val['priceVsBuyUnderStatus']}）；"
                f"確定性前置檢查判定為 {det['readinessStatus']}（離線驗證草稿，未修改任何正式資料）。"
            ),
            "preMortemRisks": [
                {
                    "risk": "主力成長產品毛利率因良率爬坡或二供競爭而結構性低於模型假設，導致獲利與估值倍數雙殺。",
                    "evidenceClass": "INFERENCE",
                    "earlyWarningSignal": "單季毛利率季減超過 200 bps 或法說會下修毛利指引。",
                },
                {
                    "risk": "大客戶資本支出節奏遞延，使產能利用率下降並放大高資本支出折舊負擔。",
                    "evidenceClass": "INFERENCE",
                    "earlyWarningSignal": "營業現金流（OCF）連續兩季顯著低於稅後淨利且存貨天數拉長。",
                },
            ],
            "playbookAuditFindings": det["warnings"] or ["核心估值稽核與 Playbook 欄位結構完整，仍請人工覆核倉位上限與失效條件。"],
            "draftDecision": {
                "judgment": (
                    f"維持紀律觀察，待現價接近或低於 Buy Under（{buy_under_str}）且核心待驗證項釐清後再行人工評估"
                    if val["priceVsBuyUnderStatus"] == "ABOVE_BUY_UNDER"
                    else f"進入左側條件式評估清單（Buy Under {buy_under_str}），待人工確認安全邊際與未結驗證項"
                ),
                "reason": (
                    f"[FACT] 主估值 Base={val['base']} / Buy Under={val['buyUnder']} / 現價={val['currentPrice']}，"
                    f"model-audit={det['modelAudit']['status']}；[INFERENCE] 須以分批紀律與 Kill Criteria 控制下檔風險。"
                ),
                "status": "watch" if det["readinessStatus"] != "READY_FOR_HUMAN_DECISION" else "active",
            },
            "draftPlaybook": {
                "targetPosition": pb_existing.get("targetPosition") or "",
                "initialPosition": pb_existing.get("initialPosition") or "",
                "entryTriggers": list(pb_existing.get("entryTriggers") or []) or [
                    f"現價回落至 Buy Under（{buy_under_str}）以下且基本面無觸發 Kill Criteria",
                    "最新季報毛利率與營業現金流通過 D-010 事後覆盤檢核",
                ],
                "monitoringItems": [
                    f"季報毛利率與 OCF/NI 現金流轉換追蹤{(' | ' + card_id) if card_id else ''}",
                    f"大客戶拉貨與二供競爭動態檢核{(' | ' + card_id) if card_id else ''}",
                ],
            },
        }
    else:
        api_key = resolve_api_key(root)
        if not api_key:
            raise PermissionError("MISSING_API_KEY")

        prompt = f"""你是 Investor Twin 的決策前總檢夥伴（Decision Memo Audit，D-017）。
今天日期：{as_of}（台北時間）。

【技能規格書】
{spec_text}

【確定性前置把關結果（禁止修改數字或推翻 readinessStatus）】
{json.dumps(det, ensure_ascii=False, indent=2)}

【完整個案脈絡】
- Investment Case：{json.dumps(case_obj, ensure_ascii=False)}
- 連結 Research Card：{json.dumps(ctx["card"], ensure_ascii=False)}
- 研究卡近期筆記：{json.dumps(ctx["recentNotes"], ensure_ascii=False)}
- 連結 Thesis：{json.dumps(ctx["thesis"], ensure_ascii=False)}
- 最近季報覆盤：{json.dumps(ctx["latestEarnings"], ensure_ascii=False)}

請嚴格遵守 Impact ≠ Recommendation（絕不輸出買進／賣出／加碼／減碼／目標價指令），輸出單一合法 JSON：
{{
  "executiveSummary": "2–3 句整合研究卡、Thesis、安全邊際與模型稽核的中性摘要（附 [FACT]/[INFERENCE] 標籤）",
  "preMortemRisks": [
    {{"risk": "事前驗屍風險情境（假設兩年後虧損 30% 最可能原因）", "evidenceClass": "FACT|INFERENCE|UNKNOWN", "earlyWarningSignal": "具體早期預警指標"}}
  ],
  "playbookAuditFindings": ["2–4 條針對現有 Position Playbook、Kill Criteria 與 toBeVerified 的具體體檢意見"],
  "draftDecision": {{
    "judgment": "中性、條件式的立場草稿（供人類編輯，嚴禁買賣建議字眼）",
    "reason": "結合安全邊際、證據狀態與風險前提的依據草稿",
    "status": "watch | active"
  }},
  "draftPlaybook": {{
    "targetPosition": "沿用既有數字或留空（不替使用者決定倉位）",
    "initialPosition": "沿用既有數字或留空（不替使用者決定倉位）",
    "entryTriggers": ["2–3 條可量化之左側進場檢核條件"],
    "monitoringItems": ["2–3 條持續追蹤指標（若連結研究卡可採 '文字 | {card_id}' 格式）"]
  }}
}}
"""
        resp = call_gemini(
            api_key,
            model,
            {
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
            },
            label="decision-memo-audit",
            timeout=120,
        )
        ai_part = parse_json_text(extract_candidate_text(resp))

    rec_hits: list[str] = []
    ai_part = sanitize_nested(ai_part, rec_hits)

    return {
        "caseId": case_obj.get("id"),
        "title": case_title,
        "cardId": ctx["cardId"],
        "thesisId": ctx["thesisId"],
        "asOf": as_of,
        "readOnly": True,
        "specSource": "workflows/model-builder/skills/decision-memo-audit/SKILL.md",
        "deterministicAudit": det,
        "latestEarnings": ctx["latestEarnings"],
        "executiveSummary": ai_part.get("executiveSummary") or "",
        "preMortemRisks": ai_part.get("preMortemRisks") or [],
        "playbookAuditFindings": ai_part.get("playbookAuditFindings") or [],
        "draftDecision": ai_part.get("draftDecision") or {},
        "draftPlaybook": ai_part.get("draftPlaybook") or {},
        "recommendationTermsSanitized": sorted(set(rec_hits)),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Investor Twin Pre-Decision Memo & Playbook Audit (Read-Only)")
    parser.add_argument("--root", default=REPO_ROOT)
    parser.add_argument("--case-id", required=True)
    parser.add_argument("--model", default="")
    parser.add_argument("--offline-mock", action="store_true")
    args = parser.parse_args()

    root = os.path.abspath(args.root)
    model = resolve_model(root, args.model or None)
    try:
        memo = run_decision_memo_audit(root, args.case_id.strip(), model=model, offline_mock=args.offline_mock)
        print(json.dumps({"ok": True, "memo": memo}, ensure_ascii=False))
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


if __name__ == "__main__":
    sys.exit(main())
