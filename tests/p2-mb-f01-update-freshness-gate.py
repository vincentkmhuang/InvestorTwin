# -*- coding: utf-8 -*-
"""P2-MB-F01 Step 2B — Daily Update Freshness Gate (isolated)."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRESH_PY = ROOT / "scripts" / "morning-brief-handoff-freshness.py"
UPDATE_PS1 = ROOT / "scripts" / "update-morning-brief.ps1"

fails = []


def record(name, ok, detail=""):
    print(("PASS" if ok else "FAIL"), name + ((" | " + detail) if detail and not ok else ""))
    if not ok:
        fails.append(name + ": " + (detail or "failed"))


def handoff(day, future=None):
    payload = {
        "news": [
            {
                "id": "n-" + day,
                "url": "https://example.test/" + day,
                "title": "t",
                "publishedTime": day + "T12:00:00Z",
            }
        ],
        "events": [{"eventId": "e-" + day, "when": day, "what": "w"}],
        "links": [],
        "evaluations": [],
        "researchCandidates": [],
    }
    if future:
        payload["events"].append(
            {"eventId": "e-fut", "when": future, "what": "future"}
        )
    return payload


def run_cli(brief_date, handoff_obj, pipeline_status):
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "research-candidates-handoff.json"
        path.write_text(json.dumps(handoff_obj, ensure_ascii=False, indent=2), encoding="utf-8")
        proc = subprocess.run(
            [
                sys.executable,
                str(FRESH_PY),
                "--handoff",
                str(path),
                "--brief-date",
                brief_date,
                "--pipeline-status",
                pipeline_status,
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if proc.returncode != 0:
            return None, proc.stderr
        return json.loads(proc.stdout), None


# A. FRESH → allow generate
obj, err = run_cli("2026-09-26", handoff("2026-09-26"), "ok")
record(
    "A-fresh-allow-generate",
    obj and obj.get("status") == "FRESH" and obj.get("allowGenerate") is True,
    str(obj) if obj else err,
)

# B. NO_NEW_NEWS → allow, status retained
obj, err = run_cli("2026-09-26", handoff("2026-09-25"), "skipped_no_new_news")
record(
    "B-no-new-news-allow-retain-status",
    obj
    and obj.get("status") == "NO_NEW_NEWS"
    and obj.get("allowGenerate") is True
    and obj.get("newsPipelineStatus") == "skipped_no_new_news",
    str(obj) if obj else err,
)

# C. STALE → block
obj, err = run_cli("2026-09-26", handoff("2026-09-24"), "ok")
record(
    "C-stale-block-generate",
    obj and obj.get("status") == "STALE" and obj.get("allowGenerate") is False,
    str(obj) if obj else err,
)

# D. INCOMPLETE → block
obj, err = run_cli("2026-09-26", handoff("2026-09-26"), "failed")
record(
    "D-incomplete-block-generate",
    obj and obj.get("status") == "INCOMPLETE" and obj.get("allowGenerate") is False,
    str(obj) if obj else err,
)

# E. 09/26 reproduction
obj, err = run_cli(
    "2026-09-26",
    handoff("2026-09-24", future="2026-10-01"),
    "skipped_no_new_news",
)
record(
    "E-20260926-reproduction-stale-block",
    obj
    and obj.get("status") == "STALE"
    and obj.get("handoffAsOf") == "2026-09-24"
    and obj.get("contentLagDays") == 2
    and obj.get("allowGenerate") is False,
    str(obj) if obj else err,
)

# F. update script contract markers
src = UPDATE_PS1.read_text(encoding="utf-8")
record("F-gate-stage-marker", "DAILY_UPDATE_FRESHNESS_GATE" in src, "")
record("F-block-stale-exit5", "freshness_stale" in src and "Code 5" in src, "")
record("F-block-incomplete-exit6", "freshness_incomplete" in src and "Code 6" in src, "")
record("F-preserve-canonical-comment", "canonical Brief preserved" in src, "")
record("F-status-writes-freshness", "Freshness" in src and "freshness =" in src, "")
record(
    "F-no-remove-morning-brief",
    re.search(r"Remove-Item[^\n]*morning-brief\.json", src) is None,
    "",
)

# Prior US day still allows
obj, err = run_cli("2026-09-26", handoff("2026-09-25"), "ok")
record(
    "G-prior-us-day-fresh-allow",
    obj and obj.get("status") == "FRESH" and obj.get("allowGenerate") is True,
    str(obj) if obj else err,
)

report = {
    "ok": len(fails) == 0,
    "fails": fails,
    "sprint": "P2-MB-F01-Step2B",
}
out = ROOT / "tmp" / "p2-mb-f01-update-freshness-gate.json"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("REPORT", out)
if fails:
    print("P2-MB-F01 STEP2B UPDATE FRESHNESS GATE FAIL")
    sys.exit(1)
print("P2-MB-F01 STEP2B UPDATE FRESHNESS GATE OK")
sys.exit(0)
