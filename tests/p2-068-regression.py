# P2-068 regression — Discovery must not coarse-merge into Taiwan MOPS corporate.
# Linking-only check; does not modify production rules or re-run First-Enable.
from __future__ import annotations

import importlib.util
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS = os.path.join(ROOT, "scripts")
FIX = os.path.join(ROOT, "tests", "fixtures", "p2-069-coarse-merge-guard.json")
REPORT = os.path.join(ROOT, "tmp", "p2-068-regression.json")


def load_py(name, filename):
    path = os.path.join(SCRIPTS, filename)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fails = []


def record(name, ok, detail=""):
    status = "PASS" if ok else "FAIL"
    print(status + " " + name + ((" " + detail) if (detail and not ok) else ""))
    if not ok:
        fails.append(name + ": " + (detail or "failed"))


link = load_py("link_p2068r", "link-news-events.py")
pairs = json.load(open(FIX, encoding="utf-8"))["pairs"]
news = pairs["p2068_mops_vs_africa"]["news"]
result = link.link({"news": news})
events = result.get("events") or []
by_source = {}
for row in result.get("news") or []:
    by_source.setdefault(row.get("sourceId"), []).append(row.get("eventRef"))

mops_refs = set(by_source.get("mops-material-openapi") or [])
disc_refs = set(by_source.get("web-discovery-daily") or [])
record("separate-event-count", len(events) >= 2, f"events={len(events)}")
record("no-shared-eventref", mops_refs.isdisjoint(disc_refs), f"mops={mops_refs} disc={disc_refs}")
record(
    "mops-is-corporate-filing",
    any((e.get("claimAction") == "corporate-filing") for e in events),
    str([(e.get("claimAction"), e.get("eventId", "")[:60]) for e in events]),
)

# Live handoff cluster replay when present (read-only)
handoff_path = os.path.join(ROOT, "data", "research-candidates-handoff.json")
if os.path.isfile(handoff_path):
    handoff = json.load(open(handoff_path, encoding="utf-8"))
    live = [
        {k: n[k] for k in n if k not in (
            "eventRef", "importance", "relevance", "impact", "researchCandidate", "candidate",
        )}
        for n in (handoff.get("news") or [])
        if (
            (n.get("sourceId") == "mops-material-openapi" and "使用權資產" in str(n.get("title") or ""))
            or (
                n.get("sourceId") == "web-discovery-daily"
                and any(
                    token in str(n.get("title") or "")
                    for token in ("CBN", "Kenya", "central banks diverge")
                )
            )
        )
    ]
    if len(live) >= 2:
        live_result = link.link({"news": live})
        live_mops = {
            row.get("eventRef")
            for row in live_result.get("news") or []
            if row.get("sourceId") == "mops-material-openapi"
        }
        live_disc = {
            row.get("eventRef")
            for row in live_result.get("news") or []
            if row.get("sourceId") == "web-discovery-daily"
        }
        record(
            "live-handoff-cluster-separated",
            live_mops.isdisjoint(live_disc) and len(live_result.get("events") or []) >= 2,
            f"events={len(live_result.get('events') or [])} mops={live_mops} disc={live_disc}",
        )

report = {"ok": not fails, "fails": fails, "fixtureEvents": len(events)}
os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)
print("REPORT", REPORT)
if fails:
    print("FAIL_COUNT", len(fails))
    for item in fails:
        print(" ", item)
    raise SystemExit(1)
print("P2-068 REGRESSION OK")
raise SystemExit(0)
