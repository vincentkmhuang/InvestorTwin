#!/usr/bin/env python3
"""Acceptance test for Phase A Earnings Review Specifications & Deterministic Engine (D-010)."""
from __future__ import annotations

import importlib.util
import os
import re
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WF_ROOT = os.path.join(REPO_ROOT, "workflows", "earnings-review")
ENGINE_PATH = os.path.join(REPO_ROOT, "scripts", "earnings-review-engine.py")

REQUIRED_FILES = [
    "README.md",
    "agents/earnings-orchestrator.md",
    "skills/earnings-call-forensics/SKILL.md",
    "skills/thesis-trigger-check/SKILL.md",
]


def load_engine():
    spec = importlib.util.spec_from_file_location("earnings_review_engine", ENGINE_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    # 1. Structure & shared skill reuse check
    for rel in REQUIRED_FILES:
        assert os.path.isfile(os.path.join(WF_ROOT, rel)), f"Missing file: {rel}"
    assert not os.path.exists(os.path.join(WF_ROOT, "skills", "audit-xls")), "Must reuse model-builder/skills/model-audit instead of duplicating audit-xls"

    orch = open(os.path.join(WF_ROOT, "agents", "earnings-orchestrator.md"), encoding="utf-8").read()
    fm = re.match(r"^---\r?\n(.*?)\r?\n---", orch, re.DOTALL).group(1)
    assert "writes_canonical_data: false" in fm
    assert "research/_earnings_drafts/" in fm

    skill_refs = re.findall(r"^\s*-\s*(skills/[A-Za-z0-9\-/]+\.md)\s*$", fm, re.MULTILINE)
    assert len(skill_refs) == 2, f"Expected 2 local skills, got {skill_refs}"
    for ref in skill_refs:
        assert os.path.isfile(os.path.join(WF_ROOT, ref)), f"Broken skill ref: {ref}"

    shared_refs = re.findall(r"^\s*-\s*(\.\./[A-Za-z0-9\-/]+\.md)\s*$", fm, re.MULTILINE)
    assert len(shared_refs) == 1
    assert os.path.isfile(os.path.normpath(os.path.join(WF_ROOT, shared_refs[0]))), "Broken shared model-audit ref"

    # D-007 Git ignore check for research/_earnings_drafts/
    probe = subprocess.run(
        ["git", "check-ignore", "-q", "research/_earnings_drafts/3324-2026Q3-20261205/earnings-review.md"],
        cwd=REPO_ROOT,
        check=False,
    )
    assert probe.returncode == 0, "research/_earnings_drafts/ must be gitignored per D-007"

    # 2. Deterministic variance, valuation drift, and trigger tests
    eng = load_engine()
    base_case = {
        "id": "test-case",
        "title": "Test Co",
        "valuationProfile": {
            "primaryMethod": "Historical PE",
            "secondaryMethod": "Forward PE",
            "crossCheckMethod": "PB / ROE",
            "userConfirmed": True,
        },
        "valuation": {
            "marginOfSafety": 0.2,
            "currentPrice": 200.0,
            "methodInputs": {
                "Historical PE": {
                    "referenceEPS": {"value": 10.0, "sourceType": "external", "asOf": "2026-09-01"},
                    "historicalPEBear": {"value": 14.0, "sourceType": "user", "asOf": "2026-09-01"},
                    "historicalPEBase": {"value": 18.0, "sourceType": "user", "asOf": "2026-09-01"},
                    "historicalPEBull": {"value": 22.0, "sourceType": "user", "asOf": "2026-09-01"},
                },
                "Forward PE": {
                    "forwardEPS": {"value": 12.0, "sourceType": "external", "asOf": "2026-09-01"},
                    "reasonablePE": {"value": 18.0, "sourceType": "user", "asOf": "2026-09-01"},
                },
                "PB / ROE": {
                    "BVPS": {"value": 50.0, "sourceType": "external", "asOf": "2026-09-01"},
                    "ROE": {"value": 0.25, "sourceType": "external", "asOf": "2026-09-01"},
                    "reasonablePB": {"value": 3.5, "sourceType": "user", "asOf": "2026-09-01"},
                },
            },
        },
    }

    # Case A: Margin drop > 200 bps + negative FCF + WATCH_WARNING -> RE_RUN_VALUATION / CHALLENGED
    payload_warn = {
        "asOf": "2026-12-05",
        "caseId": "test-case",
        "earningsPrint": {
            "period": "2026Q3",
            "transcriptStatus": "PARTIAL_TRANSCRIPT",
            "metrics": {
                "revenue": {"actual": 100.0, "priorQuarter": 80.0, "priorYearQuarter": 60.0, "unit": "億元"},
                "grossMarginPct": {"actual": 25.65, "priorQuarter": 29.0, "priorYearQuarter": 27.0, "unit": "%"},
                "operatingMarginPct": {"actual": 13.92, "priorQuarter": 17.0, "priorYearQuarter": 15.0, "unit": "%"},
                "netIncome": {"actual": 10.8, "priorQuarter": 10.0, "priorYearQuarter": 7.0, "unit": "億元"},
                "eps": {"actual": 11.59, "priorQuarter": 11.0, "priorYearQuarter": 7.5, "unit": "元"},
            },
            "cashFlow": {"unit": "億元", "ocf": 4.92, "capex": 10.43, "cash": 52.26, "debtRatioPct": 59.26},
        },
        "baselineCase": base_case,
        "modelUpdates": {
            "methodInputs": {
                "Historical PE": {"referenceEPS": {"value": 12.0, "sourceType": "external", "asOf": "2026-12-05"}}
            }
        },
        "keyIndicatorChecks": [{"indicator": "營收成長", "status": "CONFIRMED"}],
        "invalidationChecks": [{"condition": "毛利壓力", "status": "WATCH_WARNING"}],
        "killCriteriaChecks": [{"criteria": "連兩季低於25%", "status": "NOT_TRIGGERED"}],
    }
    res_warn = eng.compute_earnings_review(payload_warn)
    gm_row = next(r for r in res_warn["earningsVariance"]["varianceTable"] if r["metric"] == "grossMarginPct")
    assert gm_row["qoqBps"] == -335.0
    assert res_warn["earningsVariance"]["cashFlowQuality"]["fcf"] == -5.51
    assert res_warn["valuationDrift"]["before"]["base"] == 180.0
    assert res_warn["valuationDrift"]["after"]["base"] == 216.0
    assert res_warn["valuationDrift"]["baseDriftPct"] == 0.2
    assert res_warn["valuationDrift"]["auditAfter"]["criticalCount"] == 0
    assert res_warn["triggerEvaluation"]["decisionTrigger"] == "RE_RUN_VALUATION"
    assert res_warn["triggerEvaluation"]["assessment"] == "CHALLENGED"

    # Case B: Triggered Kill Criteria -> TRIGGER_DECISION_REVIEW / CHANGED
    payload_kill = dict(payload_warn)
    payload_kill["killCriteriaChecks"] = [{"criteria": "毛利率連兩季 < 25%", "status": "TRIGGERED"}]
    res_kill = eng.compute_earnings_review(payload_kill)
    assert res_kill["triggerEvaluation"]["decisionTrigger"] == "TRIGGER_DECISION_REVIEW"
    assert res_kill["triggerEvaluation"]["assessment"] == "CHANGED"

    # Case C: Clean quarter, no warnings -> NO_ACTION_MONITOR / SUPPORTED
    payload_clean = {
        "asOf": "2026-12-05",
        "caseId": "test-case",
        "earningsPrint": {
            "period": "2026Q4",
            "transcriptStatus": "FULL_TRANSCRIPT",
            "metrics": {
                "revenue": {"actual": 110.0, "priorQuarter": 100.0, "priorYearQuarter": 80.0},
                "grossMarginPct": {"actual": 28.5, "priorQuarter": 28.0, "priorYearQuarter": 27.5},
                "netIncome": {"actual": 12.0, "priorQuarter": 10.8, "priorYearQuarter": 9.0},
                "eps": {"actual": 12.5, "priorQuarter": 11.5, "priorYearQuarter": 9.5},
            },
            "cashFlow": {"ocf": 10.0, "capex": 4.0},
        },
        "baselineCase": base_case,
        "keyIndicatorChecks": [{"indicator": "水冷擴散", "status": "CONFIRMED"}],
        "invalidationChecks": [{"condition": "主力名單被換", "status": "NOT_TRIGGERED"}],
        "killCriteriaChecks": [{"criteria": "毛利破底", "status": "NOT_TRIGGERED"}],
    }
    res_clean = eng.compute_earnings_review(payload_clean)
    assert res_clean["triggerEvaluation"]["decisionTrigger"] == "NO_ACTION_MONITOR"
    assert res_clean["triggerEvaluation"]["assessment"] == "SUPPORTED"

    print("PASS: Earnings Review Phase A specs, variance/drift engine, shared model-audit, and Decision Trigger verified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
