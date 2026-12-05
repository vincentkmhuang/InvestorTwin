#!/usr/bin/env python3
"""Investor Twin — Phase B Model Builder AI Pipeline & Human Gate Runner (D-009).

Zero external pip dependencies.
- Dynamically loads canonical Phase A Markdown specs from `workflows/model-builder/`
- Enforces deterministic math via `scripts/model-builder-engine.py` (NO LLM mental math)
- Optional local `.xlsx` export via `scripts/export-valuation-xlsx.py` (zero pip deps)
- Enforces Human Gate: `--mode run` writes ONLY to `research/_model_drafts/`;
  `--mode approve` blocks on CRITICAL audit errors before merging into `data/investment-cases.json`.
"""
from __future__ import annotations

import argparse
import datetime
import glob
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


def load_sibling_module(filename: str, mod_name: str):
    path = os.path.join(SCRIPTS_DIR, filename)
    spec = importlib.util.spec_from_file_location(mod_name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ENGINE = load_sibling_module("model-builder-engine.py", "model_builder_engine_mod")
XLSX_EXPORTER = load_sibling_module("export-valuation-xlsx.py", "export_valuation_xlsx_mod")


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
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def read_text(path: str) -> str:
    if not path or not os.path.isfile(path):
        return ""
    with open(path, encoding="utf-8-sig") as handle:
        return handle.read()


def write_text(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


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
    if not s or not re.match(r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,79}$", s) or ".." in s:
        raise ValueError(f"Invalid {label}: {s!r}")
    return s


def slugify_case_id(ticker: str, card_id: str | None = None, name: str | None = None) -> str:
    base = f"{ticker}-{card_id}" if (ticker and card_id) else (ticker or card_id or name or "case")
    cleaned = re.sub(r"[^a-zA-Z0-9\-]+", "-", str(base).strip().lower()).strip("-")
    cleaned = re.sub(r"-{2,}", "-", cleaned)
    return (cleaned or f"case-{taipei_now().strftime('%Y%m%d%H%M%S')}")[:56]


def load_model_builder_specs(root: str) -> dict[str, str]:
    wf_root = os.path.join(root, "workflows", "model-builder")
    orch = read_text(os.path.join(wf_root, "agents", "valuation-orchestrator.md"))
    fqb = read_text(os.path.join(wf_root, "skills", "financial-quality-bridge", "SKILL.md"))
    mmv = read_text(os.path.join(wf_root, "skills", "multi-method-valuation", "SKILL.md"))
    aud = read_text(os.path.join(wf_root, "skills", "model-audit", "SKILL.md"))
    if not (orch and fqb and mmv and aud):
        raise FileNotFoundError("Missing workflows/model-builder/ Markdown specifications")
    return {"orchestrator": orch, "quality": fqb, "valuation": mmv, "audit": aud}


def call_gemini(api_key: str, model: str, body: dict, label: str, timeout: int = 150, retries: int = 2) -> dict:
    url = f"{GEMINI_API_BASE}/{urllib.parse.quote(model, safe='')}:generateContent?key={urllib.parse.quote(api_key, safe='')}"
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    last_exc = None
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=ssl.create_default_context()) as resp:
                return json.loads(resp.read().decode("utf-8", errors="replace"))
        except urllib.error.HTTPError as exc:
            err = ""
            try:
                err = exc.read().decode("utf-8", errors="replace")[:400]
            except Exception:
                pass
            if exc.code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(2.5 * (attempt + 1))
                last_exc = RuntimeError(f"{label} HTTP {exc.code}: {err}")
                continue
            raise RuntimeError(f"{label} HTTP {exc.code}: {err}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_exc = exc
            if attempt < retries:
                time.sleep(2.5 * (attempt + 1))
                continue
            raise RuntimeError(f"{label} network error: {exc}") from exc
    raise last_exc


def extract_candidate_text(resp: dict) -> str:
    candidates = resp.get("candidates") or []
    if not candidates:
        raise RuntimeError("Gemini returned no candidates")
    parts = ((candidates[0].get("content") or {}).get("parts")) or []
    text = "\n".join(str(p.get("text") or "") for p in parts if isinstance(p, dict) and p.get("text")).strip()
    if not text:
        raise RuntimeError("Gemini returned empty text")
    return text


def parse_json_text(raw: str) -> dict:
    t = str(raw or "").strip()
    if t.startswith("```"):
        t = re.sub(r"^```(?:json)?\s*", "", t, flags=re.I)
        t = re.sub(r"\s*```$", "", t)
    s, e = t.find("{"), t.rfind("}")
    if s >= 0 and e > s:
        t = t[s : e + 1]
    return json.loads(t)


def sanitize_no_recommendation(text: str) -> str:
    cleaned = str(text or "")
    for term in ENGINE.FORBIDDEN_RECOMMENDATION_TERMS:
        cleaned = re.sub(re.escape(term), "[已移除投資建議字眼]", cleaned, flags=re.I)
    return cleaned


def build_outline(
    root: str,
    company_name: str,
    ticker: str,
    card_id: str | None = None,
    thesis_id: str | None = None,
    primary_method: str = "Historical PE",
    secondary_method: str = "Forward PE",
    cross_method: str = "DCF",
    margin_of_safety: float = 0.2,
    currency: str = "TWD",
    exchange: str = "TWSE",
) -> dict:
    load_model_builder_specs(root)
    resolved_thesis = thesis_id
    if card_id and not resolved_thesis:
        c = load_json(os.path.join(root, "research", card_id, "card.json"), {})
        if isinstance(c, dict) and c.get("thesisId"):
            resolved_thesis = c.get("thesisId")
    case_id = validate_safe_id(slugify_case_id(ticker, card_id, company_name), "caseId")
    return {
        "caseId": case_id,
        "title": f"{company_name} — {card_id or ticker}",
        "company": {
            "name": company_name,
            "ticker": ticker,
            "exchange": exchange,
            "currency": currency,
        },
        "researchIds": [card_id] if card_id else [],
        "thesisId": resolved_thesis or None,
        "valuationProfile": {
            "companyType": "Growth Company",
            "primaryMethod": primary_method if primary_method in ENGINE.ALL_VALUATION_METHODS else "Historical PE",
            "secondaryMethod": secondary_method if secondary_method in ENGINE.ALL_VALUATION_METHODS else "Forward PE",
            "crossCheckMethod": cross_method if cross_method in ENGINE.ALL_VALUATION_METHODS else "DCF",
            "userConfirmed": True,
        },
        "marginOfSafety": float(margin_of_safety),
        "asOf": today_str(),
        "specSource": "workflows/model-builder/agents/valuation-orchestrator.md",
    }


def build_offline_mock_inputs(outline: dict) -> dict:
    as_of = outline.get("asOf") or today_str()
    comp = outline.get("company") or {}
    return {
        "asOf": as_of,
        "case": {
            "id": outline["caseId"],
            "title": outline.get("title") or outline["caseId"],
            "status": "draft",
            "company": comp,
            "origin": {"source": "Model Builder Phase B", "createdAt": as_of, "updatedAt": as_of},
            "researchIds": outline.get("researchIds") or [],
            "thesisId": outline.get("thesisId"),
            "valuationProfile": outline.get("valuationProfile"),
            "valuation": {
                "marginOfSafety": outline.get("marginOfSafety", 0.2),
                "currentPrice": 180.0,
                "methodInputs": {
                    "Forward PE": {
                        "forwardEPS": {"value": 12.0, "sourceType": "external", "researchId": None, "period": "FY+1E (mock)", "asOf": as_of},
                        "reasonablePE": {"value": 16.0, "sourceType": "user", "researchId": None, "period": "Mid-cycle", "asOf": as_of},
                        "reasonablePEBear": {"value": 13.0, "sourceType": "user", "researchId": None, "period": "Bear", "asOf": as_of},
                        "reasonablePEBull": {"value": 20.0, "sourceType": "user", "researchId": None, "period": "Bull", "asOf": as_of},
                    },
                    "Historical PE": {
                        "referenceEPS": {"value": 10.5, "sourceType": "external", "researchId": None, "period": "TTM (mock)", "asOf": as_of},
                        "historicalPEBear": {"value": 13.0, "sourceType": "user", "researchId": None, "period": "Bear", "asOf": as_of},
                        "historicalPEBase": {"value": 17.0, "sourceType": "user", "researchId": None, "period": "Base", "asOf": as_of},
                        "historicalPEBull": {"value": 22.0, "sourceType": "user", "researchId": None, "period": "Bull", "asOf": as_of},
                    },
                    "PB / ROE": {
                        "BVPS": {"value": 55.0, "sourceType": "external", "researchId": None, "period": "Latest Q", "asOf": as_of},
                        "ROE": {"value": 0.22, "sourceType": "external", "researchId": None, "period": "TTM", "asOf": as_of},
                        "reasonablePB": {"value": 3.2, "sourceType": "user", "researchId": None, "period": "Base", "asOf": as_of},
                    },
                    "DCF": {
                        "freeCashFlow": {"value": 8.0, "sourceType": "user", "researchId": None, "period": "Normalized FCF/sh", "asOf": as_of},
                        "growthRate": {"value": 0.12, "sourceType": "user", "researchId": None, "period": "5Y CAGR", "asOf": as_of},
                        "discountRate": {"value": 0.1, "sourceType": "user", "researchId": None, "period": "WACC", "asOf": as_of},
                        "terminalGrowthRate": {"value": 0.03, "sourceType": "user", "researchId": None, "period": "Terminal g", "asOf": as_of},
                    },
                },
            },
        },
        "financialHistory": [
            {"period": "2024", "unit": "TWD 億元", "netIncome": 10.0, "eps": 9.5, "ocf": 12.0, "capex": 4.0},
            {"period": "2025", "unit": "TWD 億元", "netIncome": 11.2, "eps": 10.5, "ocf": 13.5, "capex": 5.0},
        ],
        "sensitivity": {
            "peGrid": {"epsValues": [9.5, 10.5, 12.0, 14.0], "peValues": [12.0, 15.0, 18.0, 22.0]},
            "dcfGrid": {"freeCashFlow": 8.0, "growthRate": 0.12, "waccValues": [0.09, 0.1, 0.11], "terminalGrowthValues": [0.02, 0.03, 0.04]},
        },
    }


def render_brief_markdown(output_data: dict, commentary: str = "") -> str:
    case = output_data["case"]
    val = case["valuation"]
    fvs = val["methodFairValues"]
    rev = output_data.get("reverseValuation") or {}
    audit = output_data.get("audit") or {}
    lines = [
        f"# {case.get('title') or case.get('id')} — 估值建模與稽核草稿包",
        "",
        "> **治理聲明**：所有公式與敏感度均由確定性引擎 `scripts/model-builder-engine.py` 計算（零 LLM 心算）。僅呈現「假設條件 → 區間對照」，不構成投資建議（Impact ≠ Recommendation）。",
        f"> - **asOf**：`{output_data.get('asOf')}`｜**參考市價**：`{val.get('currentPrice')}`｜**稽核狀態**：`{audit.get('status')}`（`{audit.get('criticalCount', 0)} CRITICAL` / `{audit.get('warnCount', 0)} WARN`）",
        "",
        "## 一、多重估值區間對照",
        "",
        "| 方法 | Bear | Base | Bull |",
        "|---|---:|---:|---:|",
    ]
    for m in ENGINE.ALL_VALUATION_METHODS:
        fv = fvs.get(m) or {}
        if any(fv.get(k) is not None for k in ("bear", "base", "bull")):
            lines.append(f"| `{m}` | {fv.get('bear') or '--'} | **{fv.get('base') or '--'}** | {fv.get('bull') or '--'} |")
    lines += [
        "",
        f"- 主方法（`{(case.get('valuationProfile') or {}).get('primaryMethod')}`）安全邊際參考線 `buyUnder`：**{val.get('buyUnder')}**（安全邊際 `{(val.get('marginOfSafety') or 0)*100:.0f}%`）",
        "",
        "## 二、現價反推隱含預期（Reverse Valuation）",
        f"- 隱含 Trailing P/E：`{rev.get('impliedTrailingPE')}`｜隱含 Forward P/E：`{rev.get('impliedForwardPE')}`｜基準倍數隱含 EPS：`{rev.get('impliedEPSAtBasePE')}`｜DCF 隱含 5Y FCF CAGR：`{rev.get('impliedDcf5yFcfCagr')}`",
        "",
        "## 三、獨立模型稽核（`model-audit`）",
    ]
    if not (audit.get("findings") or []):
        lines.append("- 全數 10 項數學與治理規則 `PASS`。")
    else:
        for f in audit["findings"]:
            lines.append(f"- `[{f['severity']}] {f['rule']}`：{f['message']}")
    if commentary:
        lines += ["", "## 四、公開財報查核摘要", sanitize_no_recommendation(commentary)]
    return "\n".join(lines).rstrip() + "\n"


def run_model_to_draft(root: str, outline: dict, model: str, offline_mock: bool = False) -> dict:
    specs = load_model_builder_specs(root)
    case_id = validate_safe_id(str(outline.get("caseId") or ""), "caseId")
    as_of = today_str()
    outline["asOf"] = as_of
    commentary = ""

    if offline_mock:
        inputs_payload = build_offline_mock_inputs(outline)
        commentary = "離線驗證模式產出之模擬公開財務數據，僅供系統端到端檢核。"
    else:
        api_key = resolve_api_key(root)
        if not api_key:
            raise PermissionError("MISSING_API_KEY")
        prompt = f"""你是 Investor Twin 的 Valuation Orchestrator。請使用 Google Search Grounding 查詢目標公司最新公開合法財報數據（MOPS / IR / 公開財報資料庫），組裝供確定性 Python 引擎計算的結構化輸入 JSON。
今天日期：{as_of}（台北時間）。

【規格書】
{specs["orchestrator"]}
{specs["quality"]}
{specs["valuation"]}

【人類已核准之建模大綱】
{json.dumps(outline, ensure_ascii=False, indent=2)}

重要規則：
1. 嚴禁猜補數據；查不到之數字填 null，絕不可為了湊數字編造。
2. 所有估值倍數必須為正數，DCF 必須滿足 discountRate > terminalGrowthRate，CapEx 填正數。
3. 嚴禁輸出買進／賣出／強烈推薦／目標價等字眼。

請只輸出單一合法 JSON，格式：
{{
  "commentary": "繁體中文簡明公開財報與現金流品質判讀（附 FACT/ESTIMATE/ASSUMPTION 標籤）",
  "inputsPayload": {{
    "asOf": "{as_of}",
    "case": {{
      "id": "{case_id}",
      "title": {json.dumps(outline.get("title") or case_id, ensure_ascii=False)},
      "status": "draft",
      "company": {json.dumps(outline.get("company") or {}, ensure_ascii=False)},
      "origin": {{"source": "Model Builder Phase B", "createdAt": "{as_of}", "updatedAt": "{as_of}"}},
      "researchIds": {json.dumps(outline.get("researchIds") or [], ensure_ascii=False)},
      "thesisId": {json.dumps(outline.get("thesisId"))},
      "valuationProfile": {json.dumps(outline.get("valuationProfile") or {}, ensure_ascii=False)},
      "valuation": {{
        "marginOfSafety": {outline.get("marginOfSafety", 0.2)},
        "currentPrice": 0,
        "methodInputs": {{
          "Forward PE": {{"forwardEPS": {{"value": null, "sourceType": "external", "period": "", "asOf": "{as_of}"}}, "reasonablePE": {{"value": null, "sourceType": "user", "period": "", "asOf": "{as_of}"}}}},
          "Historical PE": {{"referenceEPS": {{"value": null, "sourceType": "external", "period": "", "asOf": "{as_of}"}}, "historicalPEBear": {{"value": null, "sourceType": "user", "period": "", "asOf": "{as_of}"}}, "historicalPEBase": {{"value": null, "sourceType": "user", "period": "", "asOf": "{as_of}"}}, "historicalPEBull": {{"value": null, "sourceType": "user", "period": "", "asOf": "{as_of}"}}}},
          "PB / ROE": {{"BVPS": {{"value": null, "sourceType": "external", "period": "", "asOf": "{as_of}"}}, "ROE": {{"value": null, "sourceType": "external", "period": "", "asOf": "{as_of}"}}, "reasonablePB": {{"value": null, "sourceType": "user", "period": "", "asOf": "{as_of}"}}}},
          "DCF": {{"freeCashFlow": {{"value": null, "sourceType": "user", "period": "", "asOf": "{as_of}"}}, "growthRate": {{"value": null, "sourceType": "user", "period": "", "asOf": "{as_of}"}}, "discountRate": {{"value": 0.1, "sourceType": "user", "period": "WACC", "asOf": "{as_of}"}}, "terminalGrowthRate": {{"value": 0.03, "sourceType": "user", "period": "g", "asOf": "{as_of}"}}}}
        }}
      }}
    }},
    "financialHistory": [
      {{"period": "2024", "unit": "TWD 億元", "netIncome": null, "eps": null, "ocf": null, "capex": null}}
    ],
    "sensitivity": {{
      "peGrid": {{"epsValues": [], "peValues": [12, 15, 18, 22]}}
    }}
  }}
}}
"""
        resp = call_gemini(
            api_key,
            model,
            {
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "tools": [{"google_search": {}}],
                "generationConfig": {"temperature": 0.15},
            },
            label="model-builder-stage1-grounded",
            timeout=180,
        )
        parsed = parse_json_text(extract_candidate_text(resp))
        commentary = sanitize_no_recommendation(parsed.get("commentary") or "")
        inputs_payload = parsed.get("inputsPayload") or {}

    # Deterministic calculation & independent audit (NEVER trust LLM math)
    output_data = ENGINE.compute_full_model(inputs_payload)
    brief_md = render_brief_markdown(output_data, commentary=commentary)
    output_data["audit"] = ENGINE.audit_case_valuation(
        output_data["case"],
        diagnostics=output_data.get("diagnostics"),
        text_blobs=[brief_md],
    )

    draft_id = f"{case_id}-{as_of.replace('-', '')}"
    draft_dir = os.path.join(root, "research", "_model_drafts", draft_id)
    if os.path.isdir(draft_dir) and os.path.isfile(os.path.join(draft_dir, "approved.json")):
        draft_id = f"{case_id}-{as_of.replace('-', '')}-{taipei_now().strftime('%H%M%S')}"
        draft_dir = os.path.join(root, "research", "_model_drafts", draft_id)

    os.makedirs(draft_dir, exist_ok=True)
    write_json(os.path.join(draft_dir, "model-inputs.draft.json"), inputs_payload)
    write_json(os.path.join(draft_dir, "valuation-output.draft.json"), output_data)
    write_json(os.path.join(draft_dir, "model-audit.draft.json"), output_data["audit"])
    write_json(os.path.join(draft_dir, "case-patch.draft.json"), output_data["case"])
    write_text(os.path.join(draft_dir, "valuation-brief.md"), brief_md)

    return {
        "draftId": draft_id,
        "caseId": case_id,
        "draftDir": f"research/_model_drafts/{draft_id}",
        "asOf": as_of,
        "auditStatus": output_data["audit"]["status"],
        "criticalCount": output_data["audit"]["criticalCount"],
        "warnCount": output_data["audit"]["warnCount"],
    }


def list_drafts(root: str) -> list[dict]:
    base = os.path.join(root, "research", "_model_drafts")
    if not os.path.isdir(base):
        return []
    out = []
    for name in sorted(os.listdir(base), reverse=True):
        ddir = os.path.join(base, name)
        if not os.path.isdir(ddir):
            continue
        case_patch = load_json(os.path.join(ddir, "case-patch.draft.json"), {}) or {}
        audit = load_json(os.path.join(ddir, "model-audit.draft.json"), {}) or {}
        approved = load_json(os.path.join(ddir, "approved.json"), None)
        xlsx_files = sorted(glob.glob(os.path.join(ddir, "*.xlsx")))
        val = case_patch.get("valuation") or {}
        profile = case_patch.get("valuationProfile") or {}
        out.append({
            "draftId": name,
            "caseId": case_patch.get("id") or name,
            "title": case_patch.get("title") or name,
            "ticker": (case_patch.get("company") or {}).get("ticker") or "",
            "thesisId": case_patch.get("thesisId"),
            "primaryMethod": profile.get("primaryMethod") or "",
            "base": val.get("base"),
            "buyUnder": val.get("buyUnder"),
            "currentPrice": val.get("currentPrice"),
            "auditStatus": audit.get("status") or "UNKNOWN",
            "criticalCount": audit.get("criticalCount", 0),
            "warnCount": audit.get("warnCount", 0),
            "findings": audit.get("findings") or [],
            "approved": bool(approved),
            "approvedAt": (approved or {}).get("approvedAt") if isinstance(approved, dict) else None,
            "xlsxFile": os.path.relpath(xlsx_files[0], root).replace("\\", "/") if xlsx_files else None,
            "briefPreview": read_text(os.path.join(ddir, "valuation-brief.md"))[:4500],
        })
    return out


def export_draft_xlsx(root: str, draft_id: str) -> dict:
    safe_id = validate_safe_id(draft_id, "draftId")
    ddir = os.path.join(root, "research", "_model_drafts", safe_id)
    out_json_path = os.path.join(ddir, "valuation-output.draft.json")
    if not os.path.isfile(out_json_path):
        raise FileNotFoundError(f"valuation-output.draft.json not found in {safe_id}")
    data = load_json(out_json_path)
    ticker = ((data.get("case") or {}).get("company") or {}).get("ticker") or safe_id
    safe_ticker = re.sub(r"[^a-zA-Z0-9_-]+", "", str(ticker)) or "model"
    xlsx_path = os.path.join(ddir, f"{safe_ticker}-valuation-model.xlsx")
    XLSX_EXPORTER.build_workbook_from_output(data, xlsx_path)
    return {
        "draftId": safe_id,
        "xlsxPath": os.path.relpath(xlsx_path, root).replace("\\", "/"),
        "sizeBytes": os.path.getsize(xlsx_path),
    }


def approve_draft(root: str, draft_id: str, apply_thesis: bool = False) -> dict:
    safe_id = validate_safe_id(draft_id, "draftId")
    ddir = os.path.join(root, "research", "_model_drafts", safe_id)
    patch_path = os.path.join(ddir, "case-patch.draft.json")
    if not os.path.isfile(patch_path):
        raise FileNotFoundError(f"case-patch.draft.json not found in {safe_id}")

    case_patch = load_json(patch_path)
    brief = read_text(os.path.join(ddir, "valuation-brief.md"))
    audit = ENGINE.audit_case_valuation(case_patch, text_blobs=[brief])
    if audit["criticalCount"] > 0:
        raise ValueError(f"CRITICAL audit errors block approval: {audit['findings']}")

    cases_path = os.path.join(root, "data", "investment-cases.json")
    store = load_json(cases_path, {"schemaVersion": "1.0", "updated": today_str(), "cases": []})
    cases = list(store.get("cases") or [])
    case_id = validate_safe_id(str(case_patch.get("id") or ""), "caseId")
    as_of = today_str()

    # Merge or append without touching unrelated cases
    idx = next((i for i, c in enumerate(cases) if isinstance(c, dict) and c.get("id") == case_id), None)
    if idx is not None:
        merged = dict(cases[idx])
        for k, v in case_patch.items():
            if v is not None:
                merged[k] = v
        if isinstance(merged.get("origin"), dict):
            merged["origin"]["updatedAt"] = as_of
        cases[idx] = merged
        created_new = False
    else:
        cases.append(case_patch)
        created_new = True

    store["updated"] = as_of
    store["cases"] = cases
    write_json(cases_path, store)

    thesis_updated = False
    thesis_id = case_patch.get("thesisId")
    if apply_thesis and thesis_id:
        safe_tid = validate_safe_id(str(thesis_id), "thesisId")
        t_path = os.path.join(root, "data", "theses", f"{safe_tid}.json")
        t_obj = load_json(t_path, None)
        if isinstance(t_obj, dict):
            # Reference-only per data/theses/schema.json: linkedDecision is string ID only
            t_obj["linkedDecision"] = case_id
            t_obj["updatedAt"] = as_of
            write_json(t_path, t_obj)
            thesis_updated = True

    stamp = {
        "approvedAt": taipei_now().isoformat(timespec="seconds"),
        "draftId": safe_id,
        "caseId": case_id,
        "createdNewCase": created_new,
        "thesisUpdated": thesis_updated,
        "thesisId": thesis_id if thesis_updated else None,
        "auditStatus": audit["status"],
    }
    write_json(os.path.join(ddir, "approved.json"), stamp)
    return stamp


def main() -> int:
    parser = argparse.ArgumentParser(description="Investor Twin Model Builder Phase B Runner")
    parser.add_argument("--root", default=REPO_ROOT)
    parser.add_argument("--mode", required=True, choices=("list-drafts", "audit-cases", "outline", "run", "export-xlsx", "approve"))
    parser.add_argument("--company", default="")
    parser.add_argument("--ticker", default="")
    parser.add_argument("--card-id", default="")
    parser.add_argument("--thesis-id", default="")
    parser.add_argument("--primary-method", default="Historical PE")
    parser.add_argument("--secondary-method", default="Forward PE")
    parser.add_argument("--cross-method", default="DCF")
    parser.add_argument("--mos", type=float, default=0.2)
    parser.add_argument("--currency", default="TWD")
    parser.add_argument("--exchange", default="TWSE")
    parser.add_argument("--outline-file", default="")
    parser.add_argument("--draft-id", default="")
    parser.add_argument("--apply-thesis", action="store_true")
    parser.add_argument("--model", default="")
    parser.add_argument("--offline-mock", action="store_true")
    args = parser.parse_args()

    root = os.path.abspath(args.root)
    model = resolve_model(root, args.model or None)

    try:
        if args.mode == "list-drafts":
            print(json.dumps({"ok": True, "drafts": list_drafts(root)}, ensure_ascii=False))
            return 0
        if args.mode == "audit-cases":
            store = load_json(os.path.join(root, "data", "investment-cases.json"), {"cases": []})
            reports = [ENGINE.audit_case_valuation(c) for c in (store.get("cases") or [])]
            print(json.dumps({"ok": True, "asOf": today_str(), "reports": reports}, ensure_ascii=False))
            return 0
        if args.mode == "outline":
            if not args.company.strip() and not args.ticker.strip():
                raise ValueError("--company or --ticker is required")
            ol = build_outline(
                root,
                company_name=args.company.strip() or args.ticker.strip(),
                ticker=args.ticker.strip(),
                card_id=args.card_id.strip() or None,
                thesis_id=args.thesis_id.strip() or None,
                primary_method=args.primary_method,
                secondary_method=args.secondary_method,
                cross_method=args.cross_method,
                margin_of_safety=args.mos,
                currency=args.currency,
                exchange=args.exchange,
            )
            print(json.dumps({"ok": True, "outline": ol}, ensure_ascii=False))
            return 0
        if args.mode == "run":
            if args.outline_file:
                ol = load_json(args.outline_file)
            else:
                ol = build_outline(
                    root,
                    company_name=args.company.strip() or args.ticker.strip(),
                    ticker=args.ticker.strip(),
                    card_id=args.card_id.strip() or None,
                    thesis_id=args.thesis_id.strip() or None,
                    primary_method=args.primary_method,
                    secondary_method=args.secondary_method,
                    cross_method=args.cross_method,
                    margin_of_safety=args.mos,
                    currency=args.currency,
                    exchange=args.exchange,
                )
            res = run_model_to_draft(root, ol, model=model, offline_mock=args.offline_mock)
            print(json.dumps({"ok": True, "result": res}, ensure_ascii=False))
            return 0
        if args.mode == "export-xlsx":
            if not args.draft_id.strip():
                raise ValueError("--draft-id is required")
            res = export_draft_xlsx(root, args.draft_id.strip())
            print(json.dumps({"ok": True, "export": res}, ensure_ascii=False))
            return 0
        if args.mode == "approve":
            if not args.draft_id.strip():
                raise ValueError("--draft-id is required")
            res = approve_draft(root, args.draft_id.strip(), apply_thesis=bool(args.apply_thesis))
            print(json.dumps({"ok": True, "approval": res}, ensure_ascii=False))
            return 0
    except PermissionError as exc:
        if "MISSING_API_KEY" in str(exc):
            print(json.dumps({"ok": False, "error": "missing_api_key", "message": "未設定 GEMINI_API_KEY"}, ensure_ascii=False))
            return 10
        print(json.dumps({"ok": False, "error": "permission_error", "message": str(exc)}, ensure_ascii=False))
        return 1
    except Exception as exc:
        print(json.dumps({"ok": False, "error": "runner_error", "message": str(exc)}, ensure_ascii=False))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
