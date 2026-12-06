#!/usr/bin/env python3
"""Acceptance test for D-013: Morning Brief Financial Agent Skills (Rev A8+, Option A)."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read_text(rel: str) -> str:
    return open(os.path.join(REPO_ROOT, rel), encoding="utf-8").read()


def sha256_file(path: str) -> str:
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def load_brief_module():
    path = os.path.join(REPO_ROOT, "scripts", "generate-morning-brief-ai.py")
    spec = importlib.util.spec_from_file_location("gen_brief_ai_d013", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    # 1. Verify workflows/morning-brief/ 5 Markdown specs
    spec_files = (
        "workflows/morning-brief/README.md",
        "workflows/morning-brief/skills/coverage-pulse/SKILL.md",
        "workflows/morning-brief/skills/catalyst-linker/SKILL.md",
        "workflows/morning-brief/skills/thesis-signal-detector/SKILL.md",
        "workflows/morning-brief/skills/earnings-preview-trigger/SKILL.md",
    )
    for rel in spec_files:
        full = os.path.join(REPO_ROOT, rel)
        assert os.path.isfile(full), f"Missing spec file: {rel}"
    readme = read_text("workflows/morning-brief/README.md")
    assert "Impact ≠ Recommendation" in readme and "Detect" in readme

    # 2. Load generator module & verify dynamic loaders on real workspace
    mod = load_brief_module()
    skills = mod.load_brief_skill_rules(REPO_ROOT)
    assert len(skills) == 4, f"Expected 4 dynamically loaded brief skills, got {len(skills)}"
    cards = mod.load_research_cards(REPO_ROOT)
    cases = mod.load_investment_cases(REPO_ROOT)
    theses = mod.load_theses(REPO_ROOT)
    holdings = mod.load_portfolio_holdings(REPO_ROOT)
    assert isinstance(holdings, list)
    assert any(c["id"] == "3324-ai-liquid-cooling" for c in cases), "Expected real 3324 case loaded"
    assert any(t["thesisId"] == "ai-thermal" for t in theses), "Expected real ai-thermal thesis loaded"

    # 3. Verify Stage 1 & Stage 2 prompts include skills, cases, theses, and zero Trade Ideas
    p1 = mod.build_stage1_prompt(
        "2026-12-06",
        "2026-12-06 08:00 UTC+8",
        cards,
        [],
        {},
        [],
        portfolio_holdings=[{"ticker": "3324", "name": "雙鴻", "tier": "satellite", "category": "AI 散熱", "caseId": "3324-ai-liquid-cooling"}],
        investment_cases=cases,
        theses=theses,
        skill_rules=skills,
    )
    for needle in ("coverage-pulse", "catalyst-linker", "thesis-signal-detector", "earnings-preview-trigger", "3324-ai-liquid-cooling", "ai-thermal", "Trade Ideas", "Kill Criteria"):
        assert needle in p1, f"Missing prompt1 content: {needle}"

    p2 = mod.build_stage2_prompt(
        "2026-12-06",
        "report",
        [c["id"] for c in cards],
        valid_case_ids=[c["id"] for c in cases],
        valid_thesis_ids=[t["thesisId"] for t in theses],
    )
    for needle in ("linkedVerifyPoint", "previewCheckpoints", "signalType", "thesisSignal", "3324-ai-liquid-cooling", "ai-thermal"):
        assert needle in p2, f"Missing prompt2 schema/ID: {needle}"

    # 4. End-to-end deterministic guardrail verification via fixture + --dry-run CLI
    protected_paths = [
        os.path.join(REPO_ROOT, "data", "morning-brief.json"),
        os.path.join(REPO_ROOT, "data", "investment-cases.json"),
        os.path.join(REPO_ROOT, "data", "theses", "ai-thermal.json"),
    ]
    hashes_before = {p: sha256_file(p) for p in protected_paths if os.path.isfile(p)}

    fixture = {
        "briefDate": "2026-12-06",
        "marketCoreSummary": "市場維持震盪整理，焦點轉向月營收與聯準會決議。",
        "marketTemperatureNote": "風險偏好中性偏保守。",
        "marketTable": [
            {"id": "TAIEX", "name": "台灣加權指數", "value": "40,963.46", "changeDoD": "-1,079.63 (-2.57%)", "changeDoDPercent": "-2.57%", "asOf": "2026-12-04", "source": "TWSE"}
        ],
        "macroView": {
            "dimensions": {"ratesAndCentralBanks": "靜待 FOMC 決策。"},
            "causalChain": "FOMC ➔ 美債殖利率 ➔ 科技股評價",
            "myInterpretation": "維持觀察節奏。",
        },
        "taiwanTop5": [
            {"title": "台股 11 月營收截止在即", "summary": "上市櫃即將揭露 11 月營收。", "impact": "檢驗 AI 供應鏈拉貨動能。", "source": "經濟日報", "when": "2026-12-06", "researchId": "ai-liquid-cooling"}
        ],
        "globalTop5": [
            {"title": "美聯準會下週召開會議", "summary": "市場關注點陣圖。", "impact": "牽動美債殖利率。", "source": "Reuters", "when": "2026-12-06", "researchId": "fake-card-id"}
        ],
        "upcomingEvents": [
            {
                "title": "已過去事件應被過濾",
                "when": "2026-12-01",
                "riskLevel": "high",
                "eventType": "macro_release",
                "source": "BLS",
                "whyItMatters": "過去日期不應出現。",
            },
            {
                "title": "台灣上市櫃 11 月營收公告截止（雙鴻水冷動能檢驗）",
                "when": "2026-12-10",
                "riskLevel": "medium",
                "eventType": "earnings",
                "source": "TWSE",
                "whyItMatters": "檢驗 AI 水冷營收是否續強。",
                "ticker": "3324",
                "caseId": "3324-ai-liquid-cooling",
                "researchId": "ai-liquid-cooling",
                "thesisId": "ai-thermal",
                "linkedVerifyPoint": "檢驗雙鴻水冷佔比與營收動能，建議買進前先看毛利。",
                "previewCheckpoints": [
                    "11 月營收能否維持年增 60% 以上動能",
                    "水冷板毛利率是否守住 25% 警戒線（不可建議買進）",
                ],
            },
            {
                "title": "雙鴻 12 天後活動（超過 7 天門檻，前瞻看點必須被自動切除）",
                "when": "2026-12-18",
                "riskLevel": "low",
                "eventType": "earnings",
                "source": "公司公告",
                "whyItMatters": "追蹤中長期產能進度。",
                "ticker": "3324",
                "caseId": "3324-ai-liquid-cooling",
                "previewCheckpoints": ["不應在 12 天前出現"],
            },
            {
                "title": "捏造 ID 測試事件",
                "when": "2026-12-09",
                "riskLevel": "low",
                "eventType": "earnings",
                "source": "Reuters",
                "whyItMatters": "測試幻覺過濾。",
                "ticker": "9999",
                "caseId": "non-existent-case",
                "thesisId": "non-existent-thesis",
                "previewCheckpoints": ["無效標的不應觸發前瞻"],
            },
        ],
        "watchReminder": "聚焦月營收與毛利率兌現。",
        "today3Things": [
            {
                "title": "雙鴻 Q3 毛利率降至 25.65%，逼近 Kill Criteria 25% 警戒線",
                "whyItMatters": "影響 ai-thermal 對雙鴻獲利品質假設。",
                "signalType": "kill_criteria_alert",
                "thesisSignal": "KILL_WATCH",
                "ticker": "3324",
                "caseId": "3324-ai-liquid-cooling",
                "thesisId": "ai-thermal",
                "researchId": "ai-liquid-cooling",
                "nextAction": "建議賣出前請先啟動季報覆盤查證 Q4 毛利。",
            }
        ],
    }

    with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as tf:
        json.dump(fixture, tf, ensure_ascii=False)
        fixture_path = tf.name

    try:
        proc = subprocess.run(
            [
                sys.executable,
                os.path.join(REPO_ROOT, "scripts", "generate-morning-brief-ai.py"),
                "--date",
                "2026-12-06",
                "--fixture-json",
                fixture_path,
                "--dry-run",
            ],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        assert proc.returncode == 0, f"Dry-run failed: {proc.stderr}"
        out_json_text = proc.stdout[: proc.stdout.rfind("}") + 1]
        brief = json.loads(out_json_text)
    finally:
        os.unlink(fixture_path)

    # Check read-only guarantee
    for p, h_before in hashes_before.items():
        assert sha256_file(p) == h_before, f"Read-only file was modified: {p}"

    # Check aiMeta
    assert set(brief["aiMeta"]["skillsApplied"]) == set(mod.BRIEF_SKILLS)
    assert brief["aiMeta"]["coverageStats"]["casesCount"] >= 2

    # Check hallucinated researchId stripped on globalTop5
    assert brief["revA2"]["globalTop5"]["items"][0]["researchId"] is None

    # Check upcoming events guardrails
    events = brief["revA2"]["upcomingNotes"]["items"]
    assert len(events) == 3, f"Past event should be dropped, expected 3 events got {len(events)}"
    ev_10 = next(e for e in events if e["when"] == "2026-12-10")
    assert ev_10["caseId"] == "3324-ai-liquid-cooling"
    assert ev_10["ticker"] == "3324"
    assert ev_10["previewDaysAhead"] == 4
    assert len(ev_10["previewCheckpoints"]) == 2
    assert "建議買進" not in ev_10["linkedVerifyPoint"]
    assert all("建議買進" not in p for p in ev_10["previewCheckpoints"])

    ev_18 = next(e for e in events if e["when"] == "2026-12-18")
    assert "previewCheckpoints" not in ev_18, "Event > 7 days ahead must NOT carry previewCheckpoints"

    ev_fake = next(e for e in events if e["when"] == "2026-12-09")
    assert "caseId" not in ev_fake and "thesisId" not in ev_fake and "ticker" not in ev_fake
    assert "previewCheckpoints" not in ev_fake

    # Check Today's 3 Things Kill Watch + INFERENCE + recommendation sanitization
    t3 = brief["today3Things"]
    assert len(t3) == 1
    assert t3[0]["thesisSignal"] == "KILL_WATCH"
    assert t3[0]["evidenceClass"] == "INFERENCE"
    assert t3[0]["caseId"] == "3324-ai-liquid-cooling"
    assert "建議賣出" not in t3[0]["nextAction"]

    # 5. Verify Frontend Renderer & CSS Design System Hygiene
    engine_js = read_text("js/data-engine.js")
    css = read_text("style.css")
    for token in ("brief-signal-head", "brief-today-card-danger", "brief-card-links", "brief-verify-row", "brief-preview-box"):
        assert token in engine_js, f"Missing UI class in data-engine.js: {token}"
        assert f".{token}" in css, f"Missing CSS rule: .{token}"

    assert css.count("{") == css.count("}"), "Unbalanced braces in style.css"
    root_match = re.search(r":root\s*\{(.*?)\}", css, re.DOTALL)
    assert root_match
    hex_after_root = re.findall(r":[^;{}]*#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})\b", css[root_match.end():])
    assert not hex_after_root, f"Hardcoded hex found outside :root: {hex_after_root}"
    assert engine_js.count("{") == engine_js.count("}"), "Unbalanced braces in js/data-engine.js"

    print("PASS: D-013 Morning Brief Financial Skills (Rev A8+) verified (4 specs, coverage/catalyst/thesis-signal/7-day preview gate, read-only & no-recommendation guardrails).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
