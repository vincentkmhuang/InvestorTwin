# -*- coding: utf-8 -*-
"""
Regression verdict for suites that re-run other test files (P0 test-quality fix).

Each regression item gets exactly one status, counted separately:
  PASS     child exited 0 and its own verdict (if any) has no WAIVED or planned SKIPPED.
  FAIL     child failed and no contract below covers the failure.
  WAIVED   env-only live Fed RSS waiver: every failing item visible in the child
           output is a live Fed check (FED_LIVE_CHECKS) or a regression wrapper,
           AND an independent probe of the Fed feed (same fetch as the collector)
           confirms the feed is unavailable right now.
  SKIPPED  planned    — not re-run by the suite's contract (valid prior report: JSON
                        object with ok=true and no fails).
           incomplete — timed out, external source unverifiable, or a child suite
                        that itself ended incomplete.
A child suite that exits 0 with planned SKIPPED items is itself SKIPPED planned here
(never PASS); its planned items and reasons are kept in the item's `childPlanned`.
Every item whose child printed a verdict line keeps those counts in `child`.
Retries (live Fed RSS flake signature, original suite contract) are counted
separately as `retried`; the first failed run stays in the item's `retry` record.

Suite exit policy: any FAIL -> 1; else any incomplete SKIPPED -> 2; else 0.
Residual limit: nested suites keep only the tail of their own children's output,
so a failure hidden beyond that tail cannot be seen here; the probe requirement
keeps WAIVED from applying while the Fed feed is reachable.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
from datetime import datetime

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

FED_LIVE_CHECKS = frozenset({"T10-live-rss-smoke-bootstrap", "T10b-live-recollect-skip"})
FED_SIGNATURE = re.compile(r"press_all\.xml|federalreserve\.gov", re.I)
WRAPPER_NAME = re.compile(r"^(?:R|D|REG)-|-regression$", re.I)
# Real assertions whose names look like wrappers (p2-026 checks sources.json).
NOT_WRAPPER = frozenset({"T11-news-collect-regression"})
FAIL_LINE = re.compile(r"(?m)^\s*FAIL ([A-Za-z0-9][\w.+-]*)")
SUMMARY_ENTRY = re.compile(r";\s+([A-Za-z0-9][\w.+-]*):\s")
VERDICT_LINE = re.compile(
    r"(?m)^REGRESSION_VERDICT PASS=(\d+) FAIL=(\d+) WAIVED=(\d+) SKIPPED=(\d+) "
    r"\(planned=(\d+) incomplete=(\d+)(?: retried=(\d+))?\)\s*$"
)
PLANNED_LINE = re.compile(r"(?m)^SKIPPED (\S+) \[planned\] (.*?)\s*$")

_fed_probe = None


def fed_rss_flake_signature(text):
    """Original P2-050/053/055 live Fed RSS flake signature; callers pass the same output tail as before."""
    blob = str(text or "")
    if "press_all.xml" in blob and ("404" in blob or "Not Found" in blob):
        return True
    return "T10b-live-recollect-skip" in blob and "federalreserve.gov" in blob


def probe_fed_feed():
    """Return (available, detail) for the live Fed press feed. Cached per process."""
    global _fed_probe
    if _fed_probe is None:
        try:
            path = os.path.join(ROOT, "scripts", "collect-fed-press-rss.py")
            spec = importlib.util.spec_from_file_location("regression_verdict_fed_probe", path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            text = mod.http_get_text(mod.DEFAULT_FEED_URL, timeout=30)
            status = getattr(mod.http_get_text, "last_status", None)
            has_items = "<item" in (text or "")
            _fed_probe = (status in (None, 200) and has_items, "http=%s items=%s" % (status, has_items))
        except Exception as exc:
            _fed_probe = (False, ("%s: %s" % (type(exc).__name__, exc))[:200])
    return _fed_probe


def failure_tokens(text):
    blob = str(text or "")
    tokens = set(FAIL_LINE.findall(blob))
    for line in blob.splitlines():
        if line.lstrip().startswith("FAIL "):
            tokens.update(SUMMARY_ENTRY.findall(line))
    return tokens


def live_fed_waiver(text):
    """Return (waived, reason) under the env-only live Fed RSS contract."""
    tokens = failure_tokens(text)
    fed = sorted(tokens & FED_LIVE_CHECKS)
    if not fed or not FED_SIGNATURE.search(str(text or "")):
        return False, "no live Fed check failure in child output"
    unrelated = sorted(t for t in tokens - FED_LIVE_CHECKS if t in NOT_WRAPPER or not WRAPPER_NAME.search(t))
    if unrelated:
        return False, "failures unrelated to live Fed RSS: " + ", ".join(unrelated[:10])
    available, probe = probe_fed_feed()
    if available:
        return False, "live Fed signature present but Fed feed reachable now (" + probe + ")"
    wrappers = len(tokens) - len(fed)
    return True, "live Fed checks %s failed; Fed feed unavailable (%s); other failing items: %d regression wrapper(s)" % (
        ",".join(fed), probe, wrappers)


def child_verdict(stdout):
    found = VERDICT_LINE.findall(str(stdout or ""))
    if not found:
        return None
    keys = ("PASS", "FAIL", "WAIVED", "SKIPPED", "planned", "incomplete", "retried")
    return dict(zip(keys, (int(v or 0) for v in found[-1])))


def child_planned_items(stdout):
    """Planned SKIPPED lines printed by a child ledger: [{"name", "reason"}]."""
    return [{"name": n, "reason": r[:200]} for n, r in PLANNED_LINE.findall(str(stdout or ""))]


def is_ledger_suite(rel):
    try:
        with open(os.path.join(ROOT, rel), encoding="utf-8", errors="replace") as handle:
            return "RegressionLedger" in handle.read()
    except OSError:
        return False


def run_child(rel, timeout=None):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    try:
        return subprocess.run(
            [sys.executable, "-X", "utf8", os.path.join(ROOT, rel)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return None


class RegressionLedger:
    def __init__(self, record):
        self._record = record
        self.counts = {"PASS": 0, "FAIL": 0, "WAIVED": 0, "SKIPPED": 0}
        self.planned = 0
        self.incomplete = 0
        self.retried = 0
        self.items = []
        self._retry = None
        self._child_retried = 0
        self._child = None
        self._child_planned = None

    def _add(self, status, name, reason):
        self.counts[status] += 1
        item = {"name": name, "status": status, "reason": reason}
        if self._retry is not None:
            item["retry"] = dict(self._retry, finalStatus=status)
            print("RETRIED %s first_exit=%s retry=%s final=%s" % (
                name, self._retry["firstExit"], self._retry.get("retryOutcome"), status))
        if self._child_retried:
            item["childRetried"] = self._child_retried
        if self._child is not None:
            item["child"] = dict(self._child)
        if self._child_planned is not None:
            item.update(self._child_planned)
        self.items.append(item)

    def passed(self, name, reason=""):
        self._add("PASS", name, reason)
        self._record(name, True, reason)

    def failed(self, name, detail):
        self._add("FAIL", name, str(detail)[:300])
        self._record(name, False, detail)

    def waived(self, name, reason):
        self._add("WAIVED", name, reason)
        print("WAIVED " + name + " " + reason)

    def skipped(self, name, reason, planned):
        self._add("SKIPPED", name, reason)
        if planned:
            self.planned += 1
        else:
            self.incomplete += 1
        print("SKIPPED " + name + " [" + ("planned" if planned else "incomplete") + "] " + reason)

    def check(self, name, rel, *, waive_live_fed=False, retry_live_fed=False, timeout=None, tail=800, extra=None):
        """Run tests/<rel> and record one status. extra(proc, text) may return (status, reason) for
        suite-specific contracts; status is 'FAIL', 'WAIVED' or 'SKIPPED' (incomplete).
        retry_live_fed: retry once when the last `tail` chars match fed_rss_flake_signature."""
        try:
            self._check(name, rel, waive_live_fed, retry_live_fed, timeout, tail, extra)
        finally:
            self._retry = None
            self._child_retried = 0
            self._child = None
            self._child_planned = None

    def _check(self, name, rel, waive_live_fed, retry_live_fed, timeout, tail, extra):
        def attempt(note):
            try:
                proc = run_child(rel, timeout)
            except Exception as exc:
                if self._retry is not None:
                    self._retry["retryOutcome"] = "error"
                self.failed(name, "could not run child: " + str(exc)[:200])
                return None
            if proc is None:
                if self._retry is not None:
                    self._retry["retryExit"] = "timeout"
                    self._retry["retryOutcome"] = "timeout"
                self.skipped(name, "timeout after %ss%s; child did not complete" % (timeout, note), planned=False)
            return proc

        proc = attempt("")
        if proc is None:
            return
        text = (proc.stdout or "") + "\n" + (proc.stderr or "")
        if proc.returncode != 0 and retry_live_fed and fed_rss_flake_signature(text[-tail:]):
            self.retried += 1
            self._retry = {
                "trigger": "live Fed RSS flake signature in last %d chars" % tail,
                "firstExit": proc.returncode,
                "firstTail": text[-300:],
            }
            print("RETRY %s first_exit=%s (live Fed RSS flake signature)" % (name, proc.returncode))
            proc = attempt(" on retry")
            if proc is None:
                return
            text = (proc.stdout or "") + "\n" + (proc.stderr or "")
            self._retry["retryExit"] = proc.returncode
            self._retry["retryOutcome"] = "pass" if proc.returncode == 0 else "fail"
        verdict = child_verdict(proc.stdout)
        if verdict and verdict["retried"]:
            self._child_retried = verdict["retried"]
        planned = []
        if verdict is not None:
            self._child = verdict
            planned = child_planned_items(proc.stdout)
            if verdict["planned"] or planned:
                self._child_planned = {"childPlanned": planned}
                if len(planned) != verdict["planned"]:
                    # Failure tails of grandchildren can carry their own SKIPPED lines.
                    self._child_planned["childPlannedNote"] = "found %d planned lines for child planned=%d" % (
                        len(planned), verdict["planned"])
        if proc.returncode == 0:
            if verdict and verdict["WAIVED"]:
                self.waived(name, "child passed with WAIVED=%d (see child output)" % verdict["WAIVED"])
            elif verdict and verdict["planned"]:
                listed = "; ".join("%s (%s)" % (p["name"], p["reason"][:80]) for p in planned[:5])
                self.skipped(name, "child exited 0 but did not run everything: planned SKIPPED=%d of PASS=%d%s" % (
                    verdict["planned"], verdict["PASS"], (" -- " + listed) if listed else ""), planned=True)
            else:
                self.passed(name, "child retried=%d" % self._child_retried if self._child_retried else "")
            return
        if proc.returncode == 2 and verdict and verdict["FAIL"] == 0 and verdict["incomplete"]:
            self.skipped(name, "child suite incomplete (incomplete=%d)" % verdict["incomplete"], planned=False)
            return
        reason = ""
        if extra is not None:
            decided = extra(proc, text)
            if decided and decided[0] == "SKIPPED":
                self.skipped(name, decided[1], planned=False)
                return
            if decided and decided[0] == "WAIVED":
                self.waived(name, decided[1])
                return
            if decided:
                reason = decided[1]
        if waive_live_fed and not reason:
            ok, reason = live_fed_waiver(text)
            if ok:
                self.waived(name, reason)
                return
            reason = "waiver not applied, " + reason
        first = ""
        if self._retry is not None:
            first = "first_exit=%s retry_exit=%s " % (self._retry["firstExit"], proc.returncode)
        if verdict is None:
            if is_ledger_suite(rel):
                first += "aborted before REGRESSION_VERDICT (ledger suite) "
            else:
                first += "no REGRESSION_VERDICT (non-ledger suite) "
        self.failed(name, "exit=%s %s%s\n%s" % (proc.returncode, first, reason, text[-tail:]))

    def report_contract(self, name, rel_report):
        """Planned skip of a long live suite: the prior report must be a JSON object with ok=true and no fails."""
        path = os.path.join(ROOT, rel_report)
        if not os.path.isfile(path):
            self.failed(name, "prior report missing: " + rel_report)
            return
        try:
            with open(path, encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, ValueError) as exc:
            self.failed(name, "prior report invalid JSON: %s (%s)" % (rel_report, str(exc)[:160]))
            return
        if not isinstance(data, dict):
            self.failed(name, "prior report is not a JSON object: " + rel_report)
            return
        ok = data.get("ok")
        if not isinstance(ok, bool):
            self.failed(name, "prior report has no boolean ok: %s (ok=%r)" % (rel_report, ok))
            return
        fails = data.get("fails")
        if not ok:
            count = len(fails) if isinstance(fails, list) else "?"
            self.failed(name, "prior report ok=false: %s (fails=%s)" % (rel_report, count))
            return
        if fails is not None and not isinstance(fails, list):
            self.failed(name, "prior report ok=true but fails is not a list: %s (%s=%s)" % (
                rel_report, type(fails).__name__, str(fails)[:120]))
            return
        if fails:
            self.failed(name, "prior report ok=true but fails not empty: %s (%s)" % (rel_report, str(fails)[:160]))
            return
        stamp = datetime.fromtimestamp(os.path.getmtime(path)).strftime("%Y-%m-%d %H:%M")
        self.skipped(name, "not re-run in this session; valid prior report " + rel_report + " (" + stamp + ", ok=true)",
                     planned=True)

    def snapshot(self):
        """Current verdict as a dict, without printing the REGRESSION_VERDICT line."""
        def notable(i):
            child = i.get("child") or {}
            return (i["status"] != "PASS" or "retry" in i or "childRetried" in i or "childPlanned" in i
                    or any(child.get(k) for k in ("FAIL", "WAIVED", "SKIPPED", "retried")))
        return {
            "counts": dict(self.counts),
            "skippedPlanned": self.planned,
            "skippedIncomplete": self.incomplete,
            "retried": self.retried,
            "items": [i for i in self.items if notable(i)],
        }

    def summary(self):
        print("REGRESSION_VERDICT PASS=%d FAIL=%d WAIVED=%d SKIPPED=%d (planned=%d incomplete=%d retried=%d)" % (
            self.counts["PASS"], self.counts["FAIL"], self.counts["WAIVED"], self.counts["SKIPPED"],
            self.planned, self.incomplete, self.retried))
        return self.snapshot()

    def exit_if_incomplete(self, suite):
        if self.incomplete:
            print(suite + " INCOMPLETE (skipped incomplete=%d)" % self.incomplete)
            raise SystemExit(2)
