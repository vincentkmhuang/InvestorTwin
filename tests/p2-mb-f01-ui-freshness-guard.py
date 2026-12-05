# -*- coding: utf-8 -*-
"""P2-MB-F01 SPEC 1.2 §10.1 — missed/failed update must never display as FRESH (isolated)."""
from __future__ import annotations

import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_ENGINE = ROOT / "js" / "data-engine.js"
TASK_DEF = ROOT / "scripts" / "morning-brief-task.definition.json"
UPDATE_PS1 = ROOT / "scripts" / "update-morning-brief.ps1"
FRESH_PY = ROOT / "scripts" / "morning-brief-handoff-freshness.py"
POWERSHELL = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
CHROME_CANDIDATES = [
    Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Google" / "Chrome" / "Application" / "chrome.exe",
    Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Google" / "Chrome" / "Application" / "chrome.exe",
    Path(os.environ.get("LOCALAPPDATA", "")) / "Google" / "Chrome" / "Application" / "chrome.exe",
    Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Microsoft" / "Edge" / "Application" / "msedge.exe",
    Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Microsoft" / "Edge" / "Application" / "msedge.exe",
]

PROTECTED = [
    ROOT / "data" / "morning-brief.json",
    ROOT / "data" / "morning-brief-update-status.json",
    ROOT / "data" / "research-candidates-handoff.json",
]

fails = []
PROTECTED_BEFORE = {}


def record(name, ok, detail=""):
    print(("PASS" if ok else "FAIL"), name + ((" | " + detail) if detail and not ok else ""))
    if not ok:
        fails.append(name + ": " + (detail or "failed"))


def sha(path: Path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def write_json(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


PROTECTED_BEFORE.update({p: sha(p) for p in PROTECTED})

EXEC_TEXT = "美國聯準會維持利率不變。財經意義：利率路徑影響科技股估值。"


def brief(date, freshness_status="FRESH", with_freshness=True):
    obj = {
        "date": date,
        "executiveSummary": EXEC_TEXT,
        "macroDecisionLens": [],
        "marketTemperature": {},
        "globalMarketAndNews": {"summary": "", "items": []},
        "taiwanMarketAndNews": {"summary": "", "items": []},
        "aiIndustryHighlights": [],
        "upcomingEvents": [],
        "today3Things": [],
        "opportunityRadar": [],
        "opportunityRadarException": False,
    }
    if with_freshness:
        obj["freshness"] = {
            "status": freshness_status,
            "briefDate": date,
            "evidenceAsOf": date,
            "handoffAsOf": date,
            "contentLagDays": 0,
            "newsPipelineStatus": "skipped_no_new_news" if freshness_status == "NO_NEW_NEWS" else "ok",
        }
    return obj


def status(ok, stage, brief_date, fresh_status=None, exit_code=None):
    return {
        "ok": ok,
        "startedAt": brief_date + "T00:00:05Z",
        "finishedAt": brief_date + "T00:05:00Z",
        "briefDate": brief_date,
        "runId": "run-" + brief_date.replace("-", "") + "T000000Z",
        "exitCode": 0 if ok else (exit_code if exit_code is not None else 1),
        "stage": stage,
        "error": None if ok else "simulated " + stage,
        "freshness": None if fresh_status is None else {"status": fresh_status, "briefDate": brief_date},
    }


# ---------------------------------------------------------------------------
# Part 1 — real update script in an isolated temp root (stub collectors).
# ---------------------------------------------------------------------------

STUB_COLLECT_EVIDENCE = """param([string]$RootPath, [string]$PythonPath, [string]$InputPath, [switch]$Live)
Write-Output 'runId=run-20260926T000000Z'
exit 0
"""
STUB_COLLECT_NEWS = """import json
print(json.dumps({"kind": "news-collect", "status": "ok"}))
"""
STUB_GENERATE = """param([string]$RootPath, [string]$PythonPath)
[System.IO.File]::WriteAllText((Join-Path $RootPath 'data\\GENERATE_CALLED'), 'x')
exit 0
"""


def setup_update_root(td: Path):
    scripts = td / "scripts"
    scripts.mkdir(parents=True)
    shutil.copy2(UPDATE_PS1, scripts / UPDATE_PS1.name)
    shutil.copy2(FRESH_PY, scripts / FRESH_PY.name)
    (scripts / "collect-evidence.ps1").write_text(STUB_COLLECT_EVIDENCE, encoding="utf-8")
    (scripts / "collect-news.py").write_text(STUB_COLLECT_NEWS, encoding="utf-8")
    (scripts / "generate-morning-brief.ps1").write_text(STUB_GENERATE, encoding="utf-8")
    write_json(td / "data" / "morning-brief.json", brief("2026-09-25"))
    write_json(td / "data" / "morning-brief-update-status.json", status(True, "complete", "2026-09-25", "FRESH"))
    write_json(td / "data" / "evidence" / "runs" / "run-20260926T000000Z" / "run.json", {"expectedAsOf": "2026-09-26"})
    write_json(
        td / "data" / "research-candidates-handoff.json",
        {
            "news": [{"id": "n1", "url": "https://example.test/n1", "title": "t", "publishedTime": "2026-09-24T12:00:00Z"}],
            "events": [{"eventId": "e1", "when": "2026-09-24", "what": "w"}],
            "links": [],
            "evaluations": [],
            "researchCandidates": [],
        },
    )
    write_json(td / "fixture.json", {})


def run_update(td: Path):
    proc = subprocess.run(
        [
            str(POWERSHELL), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
            "-File", str(td / "scripts" / UPDATE_PS1.name),
            "-RootPath", str(td),
            "-InputPath", str(td / "fixture.json"),
            "-PythonPath", sys.executable,
        ],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180,
    )
    return proc.returncode, proc.stdout + proc.stderr


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


script_states = {}

# T11 — gate STALE (exit 5): canonical Brief retained, failure status written, generate never runs.
with tempfile.TemporaryDirectory(prefix="it-mbf01-ui-t11-") as tds:
    td = Path(tds)
    setup_update_root(td)
    brief_path = td / "data" / "morning-brief.json"
    before = sha(brief_path)
    code, out = run_update(td)
    st = read_json(td / "data" / "morning-brief-update-status.json")
    record("T11-gate-stale-exit5", code == 5, "exit=%s\n%s" % (code, out[-1500:]))
    record("T11-brief-bytes-unchanged", sha(brief_path) == before, "")
    record("T11-generate-not-called", not (td / "data" / "GENERATE_CALLED").exists(), "")
    record(
        "T11-status-failure-written",
        st.get("ok") is False and st.get("stage") == "freshness_stale" and (st.get("freshness") or {}).get("status") == "STALE",
        json.dumps(st, ensure_ascii=False),
    )
    script_states["T11"] = {"brief": read_json(brief_path), "status": st}

# T13 — uncaught exception (lock path is a non-empty directory): status ok=false stage=exception.
with tempfile.TemporaryDirectory(prefix="it-mbf01-ui-t13-") as tds:
    td = Path(tds)
    setup_update_root(td)
    lock_dir = td / "data" / "morning-brief-update.lock"
    lock_dir.mkdir()
    (lock_dir / "keep.txt").write_text("x", encoding="utf-8")
    brief_path = td / "data" / "morning-brief.json"
    before = sha(brief_path)
    try:
        code, out = run_update(td)
    except subprocess.TimeoutExpired:
        code, out = None, "timeout"
    st = read_json(td / "data" / "morning-brief-update-status.json")
    record("T13-exception-nonzero-exit", code not in (None, 0), "exit=%s\n%s" % (code, out[-1500:]))
    record(
        "T13-exception-status-written",
        st.get("ok") is False and st.get("stage") == "exception" and bool(st.get("error")),
        json.dumps(st, ensure_ascii=False),
    )
    record("T13-brief-bytes-unchanged", sha(brief_path) == before, "")
    script_states["T13"] = {"brief": read_json(brief_path), "status": st}

# T14a — lock busy (exit 4): status file keeps the previous success untouched.
with tempfile.TemporaryDirectory(prefix="it-mbf01-ui-t14-") as tds:
    td = Path(tds)
    setup_update_root(td)
    write_json(td / "data" / "morning-brief-update.lock", {"pid": os.getpid(), "startedAt": "2026-09-26T00:00:00Z"})
    status_path = td / "data" / "morning-brief-update-status.json"
    before_status = sha(status_path)
    code, out = run_update(td)
    record("T14a-lock-busy-exit4", code == 4, "exit=%s\n%s" % (code, out[-800:]))
    record("T14a-lock-busy-status-untouched", sha(status_path) == before_status, "")
    script_states["T14"] = {"brief": read_json(td / "data" / "morning-brief.json"), "status": read_json(status_path)}


# ---------------------------------------------------------------------------
# Part 2 — DataEngine logic + banner in headless Chrome (file:// fixture).
# ---------------------------------------------------------------------------

task_def = read_json(TASK_DEF)
FAIL_STAGES = [
    ("collect", None, 1),
    ("freshness_stale", "STALE", 5),
    ("freshness_incomplete", "INCOMPLETE", 6),
    ("generate", "FRESH", 1),
    ("exception", None, 1),
    ("python", None, 3),
]

# 2026-09-26 08:00 Taipei == 2026-09-26T00:00Z; deadline (+30 min) == 00:30Z.
AFTER = "2026-09-26T01:00:00Z"
BEFORE = "2026-09-26T00:10:00Z"
AT_DEADLINE = "2026-09-26T00:30:00Z"

cases = [
    {"name": "T1-normal-fresh", "brief": brief("2026-09-26"), "updateStatus": status(True, "complete", "2026-09-26", "FRESH"), "now": AFTER, "render": True},
    {"name": "T2-no-new-news", "brief": brief("2026-09-26", "NO_NEW_NEWS"), "updateStatus": status(True, "complete", "2026-09-26", "NO_NEW_NEWS"), "now": AFTER, "render": True},
    {"name": "T3-missed-after-deadline", "brief": brief("2026-09-25"), "updateStatus": status(True, "complete", "2026-09-25", "FRESH"), "now": AFTER, "render": True},
    {"name": "T3b-before-deadline", "brief": brief("2026-09-25"), "updateStatus": status(True, "complete", "2026-09-25", "FRESH"), "now": BEFORE, "render": True},
    {"name": "T3b2-at-deadline", "brief": brief("2026-09-25"), "updateStatus": status(True, "complete", "2026-09-25", "FRESH"), "now": AT_DEADLINE},
    {"name": "T3c-missed-multi-day", "brief": brief("2026-09-14"), "updateStatus": status(True, "complete", "2026-09-14", "FRESH"), "now": AFTER, "render": True},
    {"name": "T4-update-failed-collect", "brief": brief("2026-09-25"), "updateStatus": status(False, "collect", "2026-09-26", None, 1), "now": AFTER, "render": True},
    {"name": "T4b-failed-masks-old-fresh-same-day", "brief": brief("2026-09-26"), "updateStatus": status(False, "generate", "2026-09-26", "FRESH", 1), "now": AFTER},
    {"name": "T5-gate-stale", "brief": brief("2026-09-25"), "updateStatus": status(False, "freshness_stale", "2026-09-26", "STALE", 5), "now": AFTER},
    {"name": "T6-gate-incomplete", "brief": brief("2026-09-25"), "updateStatus": status(False, "freshness_incomplete", "2026-09-26", "INCOMPLETE", 6), "now": AFTER},
    {"name": "T7-canonical-stale-vs-ok-status", "brief": brief("2026-09-26", "STALE"), "updateStatus": status(True, "complete", "2026-09-26", "FRESH"), "now": AFTER, "render": True},
    {"name": "T7b-canonical-incomplete-vs-ok-status", "brief": brief("2026-09-26", "INCOMPLETE"), "updateStatus": status(True, "complete", "2026-09-26", "FRESH"), "now": AFTER},
    {"name": "T8-legacy-no-freshness", "brief": brief("2026-09-26", with_freshness=False), "updateStatus": status(True, "complete", "2026-09-26"), "now": AFTER},
    {"name": "T9-status-missing", "brief": brief("2026-09-26"), "updateStatus": None, "now": AFTER},
    {"name": "T9b-brief-unavailable", "brief": None, "updateStatus": status(True, "complete", "2026-09-26", "FRESH"), "now": AFTER, "render": True},
    {"name": "T12-definition-missing-uses-fallback", "brief": brief("2026-09-25"), "updateStatus": None, "now": AFTER, "taskDefinition": None},
    {"name": "T14-old-success-run-not-executed", "brief": script_states["T14"]["brief"], "updateStatus": script_states["T14"]["status"], "now": AFTER, "render": True},
    {"name": "T14b-old-success-before-deadline", "brief": script_states["T14"]["brief"], "updateStatus": script_states["T14"]["status"], "now": BEFORE},
    {"name": "T11-ui-after-gate-stale", "brief": script_states["T11"]["brief"], "updateStatus": script_states["T11"]["status"], "now": AFTER, "render": True},
    {"name": "T13-ui-after-exception", "brief": script_states["T13"]["brief"], "updateStatus": script_states["T13"]["status"], "now": AFTER, "render": True},
]
# T10 — every failure / missed fixture, including a canonical NO_NEW_NEWS Brief that a later failure must override.
for stage, fs, ec in FAIL_STAGES:
    for brief_status in ("FRESH", "NO_NEW_NEWS"):
        cases.append({
            "name": "T10-%s-over-%s" % (stage, brief_status),
            "brief": brief("2026-09-26", brief_status),
            "updateStatus": status(False, stage, "2026-09-26", fs, ec),
            "now": AFTER,
            "t10": True,
        })
cases.append({"name": "T10-missed-over-NO_NEW_NEWS", "brief": brief("2026-09-25", "NO_NEW_NEWS"), "updateStatus": status(True, "complete", "2026-09-25", "NO_NEW_NEWS"), "now": AFTER, "t10": True})
cases.append({"name": "T10-legacy-missing-freshness", "brief": brief("2026-09-26", with_freshness=False), "updateStatus": None, "now": AFTER, "t10": True})

for c in cases:
    c.setdefault("taskDefinition", task_def)

FIXTURE = """<!doctype html>
<html><head><meta charset="utf-8"></head><body>
<div id="host"></div>
<pre id="out">PENDING</pre>
<script src="__ENGINE__"></script>
<script>
const TEMPLATE = '<section id="briefExecutiveSummary"><p class="morning-brief-date">Brief 日期：<span id="morningBriefDate">--</span></p><div id="morningExecutiveSummary"></div></section>';
const CASES = __CASES__;
const TASK_DEF = __TASK_DEF__;
const FETCH_FIXTURES = __FETCH__;
(async () => {
  const out = { cases: {}, load: {} };
  out.fallback = DataEngine.MORNING_BRIEF_SCHEDULE_FALLBACK;
  out.scheduleFromDefinition = DataEngine.morningBriefSchedule(TASK_DEF);
  out.offsets = DataEngine.MORNING_BRIEF_TZ_OFFSET_MINUTES;
  for (const c of CASES) {
    try {
      const available = !!c.brief;
      const normalized = available ? DataEngine.normalizeMorningBrief(c.brief) : DataEngine.emptyMorningBrief();
      const display = DataEngine.resolveBriefFreshnessDisplay({
        brief: normalized, available, updateStatus: c.updateStatus, taskDefinition: c.taskDefinition, now: new Date(c.now)
      });
      const row = { display };
      if (c.render) {
        document.getElementById('host').innerHTML = TEMPLATE;
        DataEngine.morningBriefHome = normalized;
        DataEngine.morningBriefAvailable = available;
        DataEngine.morningBriefUpdateStatus = c.updateStatus;
        DataEngine.morningBriefTaskDefinition = c.taskDefinition;
        DataEngine.currentTime = () => new Date(c.now);
        await DataEngine.renderMorningBrief(() => {});
        const b = document.getElementById('morningBriefFreshness');
        row.banner = b ? { hidden: b.hidden, status: b.dataset.status, reason: b.dataset.reason, text: b.textContent, cls: b.className, role: b.getAttribute('role') } : null;
        row.execText = document.getElementById('morningExecutiveSummary').textContent;
        row.dateText = document.getElementById('morningBriefDate').textContent;
      }
      out.cases[c.name] = row;
    } catch (e) {
      out.cases[c.name] = { error: String((e && e.stack) || e) };
    }
  }
  for (const [label, routes] of Object.entries(FETCH_FIXTURES)) {
    try {
      window.fetch = async (url) => {
        const key = String(url).split('?')[0];
        const body = routes[key];
        return body === undefined
          ? { ok: false, status: 404, json: async () => { throw new Error('404'); } }
          : { ok: true, status: 200, json: async () => body };
      };
      await DataEngine.loadMorningBrief();
      out.load[label] = {
        available: DataEngine.morningBriefAvailable,
        date: DataEngine.morningBriefHome && DataEngine.morningBriefHome.date,
        freshness: DataEngine.morningBriefHome && DataEngine.morningBriefHome.freshness,
        updateStatus: DataEngine.morningBriefUpdateStatus,
        hasDefinition: !!DataEngine.morningBriefTaskDefinition
      };
    } catch (e) {
      out.load[label] = { error: String((e && e.stack) || e) };
    }
  }
  document.getElementById('out').textContent = JSON.stringify(out);
})();
</script>
</body></html>
"""

FETCH = {
    "all-present": {
        "data/morning-brief.json": brief("2026-09-26", "NO_NEW_NEWS"),
        "data/morning-brief-update-status.json": status(True, "complete", "2026-09-26", "NO_NEW_NEWS"),
        "scripts/morning-brief-task.definition.json": task_def,
    },
    "status-and-definition-missing": {"data/morning-brief.json": brief("2026-09-26")},
    "brief-missing": {"data/morning-brief-update-status.json": status(True, "complete", "2026-09-26", "FRESH")},
}


def find_browser():
    for p in CHROME_CANDIDATES:
        if str(p) and p.exists():
            return p
    return None


def run_fixture():
    browser = find_browser()
    if not browser:
        return None, "no headless Chrome/Edge found"
    with tempfile.TemporaryDirectory(prefix="it-mbf01-ui-chrome-") as tds:
        td = Path(tds)
        page = td / "fixture.html"
        page.write_text(
            FIXTURE.replace("__ENGINE__", DATA_ENGINE.as_uri())
            .replace("__CASES__", json.dumps(cases, ensure_ascii=False))
            .replace("__TASK_DEF__", json.dumps(task_def, ensure_ascii=False))
            .replace("__FETCH__", json.dumps(FETCH, ensure_ascii=False)),
            encoding="utf-8",
        )
        proc = subprocess.run(
            [
                str(browser), "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                "--allow-file-access-from-files", "--user-data-dir=" + str(td / "profile"),
                "--virtual-time-budget=15000", "--dump-dom", page.as_uri(),
            ],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
        )
    m = re.search(r'<pre id="out">(.*?)</pre>', proc.stdout, re.S)
    if not m or m.group(1).strip() == "PENDING":
        return None, "fixture did not complete: " + proc.stdout[-800:] + proc.stderr[-800:]
    return json.loads(html.unescape(m.group(1))), None


ui, err = run_fixture()
record("UI-fixture-ran", ui is not None, err or "")
if ui:
    rows = ui["cases"]

    def disp(name):
        return (rows.get(name) or {}).get("display") or {}

    def banner(name):
        return (rows.get(name) or {}).get("banner") or {}

    errors = {k: v["error"] for k, v in rows.items() if "error" in v}
    record("UI-no-js-errors", not errors, json.dumps(errors, ensure_ascii=False)[:1500])

    d = disp("T1-normal-fresh")
    record("T1-fresh-status", d.get("status") == "FRESH", str(d))
    record("T1-fresh-banner-hidden", banner("T1-normal-fresh").get("hidden") is True, str(banner("T1-normal-fresh")))

    d = disp("T2-no-new-news")
    b = banner("T2-no-new-news")
    record("T2-no-new-news-status", d.get("status") == "NO_NEW_NEWS", str(d))
    record("T2-no-new-news-hint", b.get("hidden") is False and "info" in (b.get("cls") or "") and b.get("role") is None, str(b))

    d = disp("T3-missed-after-deadline")
    b = banner("T3-missed-after-deadline")
    record("T3-missed-incomplete", d.get("status") == "INCOMPLETE" and d.get("reason") == "update_not_run", str(d))
    record("T3-expected-date-derived", d.get("expectedBriefDate") == "2026-09-26" and d.get("briefDate") == "2026-09-25", str(d))
    record(
        "T3-banner-shows-dates-and-reason",
        b.get("hidden") is False and "warn" in (b.get("cls") or "")
        and "2026-09-25" in (b.get("text") or "") and "2026-09-26" in (b.get("text") or "")
        and "update_not_run" in (b.get("text") or ""),
        str(b),
    )
    record("T3-old-content-retained", "聯準會" in (rows["T3-missed-after-deadline"].get("execText") or ""), str(rows["T3-missed-after-deadline"].get("execText")))

    d = disp("T3b-before-deadline")
    record("T3b-no-early-warning", d.get("status") == "FRESH" and d.get("expectedBriefDate") == "2026-09-25", str(d))
    record("T3b-banner-hidden", banner("T3b-before-deadline").get("hidden") is True, str(banner("T3b-before-deadline")))
    d = disp("T3b2-at-deadline")
    record("T3b2-warn-from-deadline", d.get("reason") == "update_not_run" and d.get("expectedBriefDate") == "2026-09-26", str(d))

    d = disp("T3c-missed-multi-day")
    b = banner("T3c-missed-multi-day")
    record("T3c-multi-day-incomplete", d.get("status") == "INCOMPLETE" and d.get("reason") == "update_not_run" and d.get("lagDays") == 12, str(d))
    record("T3c-banner-shows-lag", "12" in (b.get("text") or "") and "2026-09-14" in (b.get("text") or ""), str(b))

    d = disp("T4-update-failed-collect")
    record("T4-failed-collect", d.get("status") == "INCOMPLETE" and d.get("reason") == "update_failed:collect", str(d))
    record("T4-banner-warn", "warn" in (banner("T4-update-failed-collect").get("cls") or ""), str(banner("T4-update-failed-collect")))
    d = disp("T4b-failed-masks-old-fresh-same-day")
    record("T4b-ok-false-not-masked-by-fresh", d.get("status") == "INCOMPLETE" and d.get("reason") == "update_failed:generate", str(d))

    d = disp("T5-gate-stale")
    record("T5-gate-stale", d.get("status") == "STALE" and d.get("reason") == "update_failed:freshness_stale", str(d))
    d = disp("T6-gate-incomplete")
    record("T6-gate-incomplete", d.get("status") == "INCOMPLETE" and d.get("reason") == "update_failed:freshness_incomplete", str(d))

    d = disp("T7-canonical-stale-vs-ok-status")
    record("T7-canonical-stale-kept", d.get("status") == "STALE" and d.get("reason") == "freshness_stale", str(d))
    record("T7-banner-warn", "warn" in (banner("T7-canonical-stale-vs-ok-status").get("cls") or ""), str(banner("T7-canonical-stale-vs-ok-status")))
    d = disp("T7b-canonical-incomplete-vs-ok-status")
    record("T7b-canonical-incomplete-kept", d.get("status") == "INCOMPLETE" and d.get("reason") == "freshness_incomplete", str(d))

    d = disp("T8-legacy-no-freshness")
    record("T8-freshness-missing", d.get("status") == "INCOMPLETE" and d.get("reason") == "freshness_missing", str(d))

    d = disp("T9-status-missing")
    record("T9-status-missing-uses-canonical", d.get("status") == "FRESH", str(d))
    d = disp("T9b-brief-unavailable")
    record("T9b-brief-unavailable", d.get("status") == "INCOMPLETE" and d.get("reason") == "brief_unavailable", str(d))
    record("T9b-banner-warn", "warn" in (banner("T9b-brief-unavailable").get("cls") or ""), str(banner("T9b-brief-unavailable")))

    t10 = {c["name"]: disp(c["name"]) for c in cases if c.get("t10")}
    bad = {k: v for k, v in t10.items() if v.get("status") in ("NO_NEW_NEWS", "FRESH")}
    record("T10-no-failure-becomes-no-new-news-or-fresh", not bad and len(t10) == len(FAIL_STAGES) * 2 + 2, json.dumps(bad, ensure_ascii=False))

    record("T11-ui-banner-stale", disp("T11-ui-after-gate-stale").get("status") == "STALE" and banner("T11-ui-after-gate-stale").get("hidden") is False, str(disp("T11-ui-after-gate-stale")))
    record("T11-ui-old-content-retained", "聯準會" in (rows["T11-ui-after-gate-stale"].get("execText") or "") and rows["T11-ui-after-gate-stale"].get("dateText") == "2026-09-25", str(rows["T11-ui-after-gate-stale"]))

    sched = ui.get("scheduleFromDefinition") or {}
    fb = ui.get("fallback") or {}
    trig = task_def.get("trigger") or {}
    sett = task_def.get("settings") or {}
    record(
        "T12-schedule-from-definition",
        sched.get("source") == "definition" and sched.get("triggerAt") == trig.get("at")
        and sched.get("expectedTimeZoneId") == trig.get("expectedTimeZoneId")
        and sched.get("executionTimeLimitMinutes") == sett.get("executionTimeLimitMinutes"),
        str(sched),
    )
    record(
        "T12-fallback-matches-definition",
        fb.get("triggerAt") == trig.get("at") and fb.get("expectedTimeZoneId") == trig.get("expectedTimeZoneId")
        and fb.get("executionTimeLimitMinutes") == sett.get("executionTimeLimitMinutes")
        and trig.get("expectedTimeZoneId") in (ui.get("offsets") or {}),
        "fallback=%s definition=%s" % (fb, {"at": trig.get("at"), "tz": trig.get("expectedTimeZoneId"), "limit": sett.get("executionTimeLimitMinutes")}),
    )
    d = disp("T12-definition-missing-uses-fallback")
    record("T12-fallback-still-detects-missed", d.get("reason") == "update_not_run" and d.get("expectedBriefDate") == "2026-09-26", str(d))

    d = disp("T13-ui-after-exception")
    record("T13-ui-exception-incomplete", d.get("status") == "INCOMPLETE" and d.get("reason") == "update_failed:exception", str(d))

    d = disp("T14-old-success-run-not-executed")
    b = banner("T14-old-success-run-not-executed")
    record("T14-old-success-not-fresh", d.get("status") == "INCOMPLETE" and d.get("reason") == "update_not_run", str(d))
    record("T14-banner-dates", "2026-09-25" in (b.get("text") or "") and "2026-09-26" in (b.get("text") or ""), str(b))
    d = disp("T14b-old-success-before-deadline")
    record("T14b-before-deadline-no-warning", d.get("status") == "FRESH", str(d))

    load = ui.get("load") or {}
    a = load.get("all-present") or {}
    record(
        "LOAD-freshness-status-definition-wired",
        a.get("available") is True and (a.get("freshness") or {}).get("status") == "NO_NEW_NEWS"
        and (a.get("updateStatus") or {}).get("stage") == "complete" and a.get("hasDefinition") is True,
        str(a),
    )
    m = load.get("status-and-definition-missing") or {}
    record("LOAD-missing-status-is-null", m.get("available") is True and m.get("updateStatus") is None and m.get("hasDefinition") is False, str(m))
    n = load.get("brief-missing") or {}
    record("LOAD-brief-missing-unavailable", n.get("available") is False, str(n))

record("SRC-no-brief-delete", re.search(r"Remove-Item[^\n]*morning-brief\.json", UPDATE_PS1.read_text(encoding="utf-8")) is None, "")
changed = [str(p.relative_to(ROOT)) for p in PROTECTED if sha(p) != PROTECTED_BEFORE[p]]
record("GUARD-production-files-unchanged", not changed, ", ".join(changed))

report = {"ok": len(fails) == 0, "fails": fails, "sprint": "P2-MB-F01-UI-freshness-guard"}
out_path = ROOT / "tmp" / "p2-mb-f01-ui-freshness-guard.json"
out_path.parent.mkdir(parents=True, exist_ok=True)
out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("REPORT", out_path)
if fails:
    print("P2-MB-F01 UI FRESHNESS GUARD FAIL")
    sys.exit(1)
print("P2-MB-F01 UI FRESHNESS GUARD OK")
sys.exit(0)
