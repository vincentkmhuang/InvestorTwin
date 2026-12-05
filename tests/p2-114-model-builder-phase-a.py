#!/usr/bin/env python3
"""Acceptance test for Phase A Model Builder Specifications & Deterministic Engine (D-009)."""
from __future__ import annotations

import importlib.util
import os
import re
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WF_ROOT = os.path.join(REPO_ROOT, "workflows", "model-builder")
ENGINE_PATH = os.path.join(REPO_ROOT, "scripts", "model-builder-engine.py")

REQUIRED_FILES = [
    "README.md",
    "agents/valuation-orchestrator.md",
    "skills/financial-quality-bridge/SKILL.md",
    "skills/multi-method-valuation/SKILL.md",
    "skills/model-audit/SKILL.md",
]


def load_engine():
    spec = importlib.util.spec_from_file_location("model_builder_engine", ENGINE_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    # 1. Spec files & Parking Lot check
    for rel in REQUIRED_FILES:
        assert os.path.isfile(os.path.join(WF_ROOT, rel)), f"Missing spec: {rel}"
    assert not os.path.exists(os.path.join(WF_ROOT, "skills", "lbo-model")), "lbo-model must stay excluded (Parking Lot)"

    orch = open(os.path.join(WF_ROOT, "agents", "valuation-orchestrator.md"), encoding="utf-8").read()
    fm_match = re.match(r"^---\r?\n(.*?)\r?\n---", orch, re.DOTALL)
    assert fm_match, "Missing YAML frontmatter in valuation-orchestrator.md"
    fm = fm_match.group(1)
    assert "writes_canonical_cases: false" in fm
    assert "research/_model_drafts/" in fm

    skill_refs = re.findall(r"^\s*-\s*(skills/[A-Za-z0-9\-/]+\.md)\s*$", fm, re.MULTILINE)
    assert len(skill_refs) == 3, f"Expected 3 local skills, got {skill_refs}"
    for ref in skill_refs:
        assert os.path.isfile(os.path.join(WF_ROOT, ref)), f"Broken skill ref: {ref}"

    shared_refs = re.findall(r"^\s*-\s*(\.\./[A-Za-z0-9\-/]+\.md)\s*$", fm, re.MULTILINE)
    assert len(shared_refs) == 1
    assert os.path.isfile(os.path.normpath(os.path.join(WF_ROOT, shared_refs[0]))), "Broken shared skill ref"

    # D-007 Git ignore check for research/_model_drafts/ (including optional future .xlsx)
    for probe_path in (
        "research/_model_drafts/3324-20261205/valuation-brief.md",
        "research/_model_drafts/3324-20261205/3324-model.xlsx",
    ):
        probe = subprocess.run(["git", "check-ignore", "-q", probe_path], cwd=REPO_ROOT, check=False)
        assert probe.returncode == 0, f"{probe_path} must be gitignored per D-007"

    # 2. Deterministic Engine math verification (all 8 methods + reverse valuation + sensitivity + quality bridge)
    eng = load_engine()
    sample_payload = {
        "asOf": "2026-12-05",
        "case": {
            "id": "unit-test-case",
            "title": "Unit Test Co",
            "valuationProfile": {
                "companyType": "Growth Hardware",
                "primaryMethod": "Historical PE",
                "secondaryMethod": "Forward PE",
                "crossCheckMethod": "DCF",
                "userConfirmed": True,
            },
            "valuation": {
                "marginOfSafety": 0.2,
                "currentPrice": 600.0,
                "methodInputs": {
                    "Forward PE": {
                        "forwardEPS": {"value": 45.0, "sourceType": "research", "asOf": "2026-12-05"},
                        "reasonablePE": {"value": 18.0, "sourceType": "user", "asOf": "2026-12-05"},
                    },
                    "Historical PE": {
                        "referenceEPS": {"value": 40.0, "sourceType": "external", "asOf": "2026-12-05"},
                        "historicalPEBear": {"value": 12.0, "sourceType": "user", "asOf": "2026-12-05"},
                        "historicalPEBase": {"value": 18.0, "sourceType": "user", "asOf": "2026-12-05"},
                        "historicalPEBull": {"value": 24.0, "sourceType": "user", "asOf": "2026-12-05"},
                    },
                    "PB / ROE": {
                        "BVPS": {"value": 100.0, "sourceType": "external", "asOf": "2026-12-05"},
                        "ROE": {"value": 0.30, "sourceType": "external", "asOf": "2026-12-05"},
                        "reasonablePB": {"value": 6.0, "sourceType": "user", "asOf": "2026-12-05"},
                    },
                    "DCF": {
                        "freeCashFlow": {"value": 30.0, "sourceType": "external", "asOf": "2026-12-05"},
                        "growthRate": {"value": 0.15, "sourceType": "user", "asOf": "2026-12-05"},
                        "discountRate": {"value": 0.10, "sourceType": "user", "asOf": "2026-12-05"},
                        "terminalGrowthRate": {"value": 0.03, "sourceType": "user", "asOf": "2026-12-05"},
                    },
                    "EV/EBITDA": {
                        "EBITDA": {"value": 60.0, "sourceType": "external", "asOf": "2026-12-05"},
                        "reasonableEVEBITDA": {"value": 12.0, "sourceType": "user", "asOf": "2026-12-05"},
                        "netDebt": {"value": -20.0, "sourceType": "external", "asOf": "2026-12-05"},
                        "sharesOutstanding": {"value": 1.0, "sourceType": "external", "asOf": "2026-12-05"},
                    },
                    "EV/Sales": {
                        "revenue": {"value": 350.0, "sourceType": "external", "asOf": "2026-12-05"},
                        "reasonableEVSales": {"value": 2.0, "sourceType": "user", "asOf": "2026-12-05"},
                        "netDebt": {"value": -20.0, "sourceType": "external", "asOf": "2026-12-05"},
                        "sharesOutstanding": {"value": 1.0, "sourceType": "external", "asOf": "2026-12-05"},
                    },
                    "Dividend Discount": {
                        "DPS": {"value": 12.0, "sourceType": "external", "asOf": "2026-12-05"},
                        "dividendGrowthRate": {"value": 0.05, "sourceType": "user", "asOf": "2026-12-05"},
                        "requiredReturn": {"value": 0.09, "sourceType": "user", "asOf": "2026-12-05"},
                    },
                    "NAV": {
                        "assetValue": {"value": 200.0, "sourceType": "external", "asOf": "2026-12-05"},
                        "liabilities": {"value": 80.0, "sourceType": "external", "asOf": "2026-12-05"},
                        "sharesOutstanding": {"value": 1.0, "sourceType": "external", "asOf": "2026-12-05"},
                    },
                },
            },
        },
        "financialHistory": [
            {"period": "2025", "netIncome": 26.0, "ocf": 32.0, "capex": 12.0, "cash": 50.0, "totalDebt": 30.0},
        ],
        "sensitivity": {
            "peGrid": {"epsValues": [35.0, 40.0, 45.0], "peValues": [14.0, 18.0, 22.0]},
            "dcfGrid": {
                "freeCashFlow": 30.0,
                "growthRate": 0.15,
                "waccValues": [0.09, 0.10, 0.11],
                "terminalGrowthValues": [0.02, 0.03, 0.04],
            },
        },
    }
    res = eng.compute_full_model(sample_payload)
    fvs = res["case"]["valuation"]["methodFairValues"]
    assert fvs["Forward PE"]["base"] == 810.0
    assert fvs["Historical PE"]["bear"] == 480.0 and fvs["Historical PE"]["base"] == 720.0 and fvs["Historical PE"]["bull"] == 960.0
    assert fvs["PB / ROE"]["base"] == 600.0
    assert fvs["EV/EBITDA"]["base"] == 740.0
    assert fvs["EV/Sales"]["base"] == 720.0
    assert fvs["Dividend Discount"]["base"] == 315.0
    assert fvs["NAV"]["base"] == 120.0
    assert fvs["DCF"]["base"] is not None and fvs["DCF"]["bear"] < fvs["DCF"]["base"] < fvs["DCF"]["bull"]
    assert res["case"]["valuation"]["buyUnder"] == 576.0  # 720 * 0.8

    # Quality bridge check
    qb = res["financialQualityBridge"][0]["computed"]
    assert qb["fcf"] == 20.0 and qb["netDebt"] == -20.0 and qb["capexSignFlag"] == "OK"

    # Reverse valuation consistency check (re-plug implied DCF growth back into DCF)
    rev = res["reverseValuation"]
    assert rev["impliedTrailingPE"] == 15.0
    ig = rev["impliedDcf5yFcfCagr"]
    assert ig is not None
    check_fv, _ = eng.compute_dcf_per_share(30.0, ig, 0.10, 0.03)
    assert abs(check_fv - 600.0) < 0.5, f"Reverse DCF mismatch: {check_fv}"

    # 3. Audit catches CRITICAL bugs (negative PE, WACC <= tg, forbidden recommendation text)
    bad_case = {
        "id": "bad-case",
        "valuationProfile": {"primaryMethod": "Forward PE", "userConfirmed": True},
        "valuation": {
            "marginOfSafety": 0.2,
            "methodInputs": {
                "Forward PE": {"forwardEPS": {"value": 10}, "reasonablePE": {"value": -2}},
                "DCF": {"freeCashFlow": {"value": 10}, "growthRate": {"value": 0.1}, "discountRate": {"value": 0.05}, "terminalGrowthRate": {"value": 0.06}},
            },
            "methodFairValues": {"Forward PE": {"base": -20}},
        },
    }
    bad_audit = eng.audit_case_valuation(bad_case, text_blobs=["強烈建議買進，目標價 500 元"])
    assert bad_audit["status"] == "CRITICAL_FAIL"
    rules = {f["rule"] for f in bad_audit["findings"]}
    assert {"R1_POSITIVE_INPUT", "R1_NON_NEGATIVE_FV", "R3_DCF_DENOMINATOR", "R10_NO_RECOMMENDATION"}.issubset(rules)

    print("PASS: Model Builder Phase A specs, deterministic 8-method engine, reverse valuation, and model-audit verified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
