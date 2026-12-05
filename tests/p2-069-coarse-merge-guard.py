# P2-069 — Discovery → Fixed Coarse-Merge Guard (linking / Same-Event only).
# Does not change Discovery queries, adapters, promotion thresholds, Brief, or Today.
from __future__ import annotations

import importlib.util
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPTS = os.path.join(ROOT, "scripts")
FIX = os.path.join(ROOT, "tests", "fixtures", "p2-069-coarse-merge-guard.json")
REPORT = os.path.join(ROOT, "tmp", "p2-069-coarse-merge-guard.json")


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


link = load_py("link_p2069", "link-news-events.py")
calendar = load_py("cal_p2069", "future-event-discovery.py")
fix = json.load(open(FIX, encoding="utf-8"))
pairs = fix["pairs"]


def event_ids_for(news):
    result = link.link({"news": news})
    return sorted({row.get("eventRef") for row in result.get("news") or [] if row.get("eventRef")})


def single_event_id(label_key):
    news = pairs[label_key]["news"]
    if len(news) == 1:
        # Analyze alone via pairing with a harmless clone that must stay Separate —
        # use canonical id from analyze path through link of [self] is not allowed (<2).
        evaluate = link.load_eval_module()
        analysis = link.analyze(news[0], evaluate)
        return link.canonical_event_id(analysis)
    ids = event_ids_for(news)
    return ids[0] if len(ids) == 1 else None


# --- A–F identity matrix ---
id_a_rows = event_ids_for(pairs["A_africa_kenya_cb"]["news"])
record("A-africa-internal-not-forced-same", len(id_a_rows) >= 1, str(id_a_rows))
# A items may be separate from each other (CBN ≠ CBK); take representative CBN id
evaluate = link.load_eval_module()
id_a = link.canonical_event_id(link.analyze(pairs["A_africa_kenya_cb"]["news"][0], evaluate))
id_b = single_event_id("B_taiwan_mops_corporate")
id_c = single_event_id("C_fed_rate_decision")
id_d = single_event_id("D_boj_rate_decision")

record("A-ne-B", id_a != id_b, f"A={id_a} B={id_b}")
record("A-ne-C", id_a != id_c, f"A={id_a} C={id_c}")
record("A-ne-D", id_a != id_d, f"A={id_a} D={id_d}")
record("B-ne-C", id_b != id_c, f"B={id_b} C={id_c}")
record("B-ne-D", id_b != id_d, f"B={id_b} D={id_d}")

# Cross-link A news with B/C/D must be Separate
for other_key, other_id_name in (
    ("B_taiwan_mops_corporate", "B"),
    ("C_fed_rate_decision", "C"),
    ("D_boj_rate_decision", "D"),
):
    mixed = [pairs["A_africa_kenya_cb"]["news"][0], pairs[other_key]["news"][0]]
    result = link.link({"news": mixed})
    rel = (result.get("links") or [{}])[0].get("relation")
    n_events = len(result.get("events") or [])
    record(
        f"A-link-ne-{other_id_name}",
        rel == "Separate Event" and n_events >= 2,
        f"rel={rel} events={n_events}",
    )

for other_key, other_id_name in (("C_fed_rate_decision", "C"), ("D_boj_rate_decision", "D")):
    mixed = [pairs["B_taiwan_mops_corporate"]["news"][0], pairs[other_key]["news"][0]]
    result = link.link({"news": mixed})
    rel = (result.get("links") or [{}])[0].get("relation")
    n_events = len(result.get("events") or [])
    record(
        f"B-link-ne-{other_id_name}",
        rel == "Separate Event" and n_events >= 2,
        f"rel={rel} events={n_events}",
    )

# E: Fixed + Discovery Fed → Same Event
e = link.link({"news": pairs["E_fed_fixed_plus_discovery"]["news"]})
e_rel = (e.get("links") or [{}])[0].get("relation")
e_ids = sorted({row.get("eventRef") for row in e.get("news") or []})
record("E-fed-fixed-discovery-same", e_rel == "Same Event" and len(e_ids) == 1, f"rel={e_rel} ids={e_ids}")

# F: Fixed + Discovery BOJ → Same Event
f = link.link({"news": pairs["F_boj_fixed_plus_discovery"]["news"]})
f_rel = (f.get("links") or [{}])[0].get("relation")
f_ids = sorted({row.get("eventRef") for row in f.get("news") or []})
record("F-boj-fixed-discovery-same", f_rel == "Same Event" and len(f_ids) == 1, f"rel={f_rel} ids={f_ids}")

# Prior guards
for key in ("fed_ne_boj", "ai_order_ne_product_launch", "tw_policy_ne_earnings", "different_companies"):
    spec = pairs[key]
    result = link.link({"news": spec["news"]})
    rel = (result.get("links") or [{}])[0].get("relation")
    n_events = len(result.get("events") or [])
    record(
        key,
        rel == "Separate Event" and n_events >= 2,
        f"rel={rel} events={n_events}",
    )

# P2-068 regression cluster
p68 = link.link({"news": pairs["p2068_mops_vs_africa"]["news"]})
p68_n = len(p68.get("events") or [])
p68_ids = {row.get("eventRef") for row in p68.get("news") or []}
mops_id = next(
    row.get("eventRef")
    for row in p68.get("news") or []
    if row.get("sourceId") == "mops-material-openapi"
)
disc_ids = {
    row.get("eventRef")
    for row in p68.get("news") or []
    if row.get("sourceId") == "web-discovery-daily"
}
record(
    "P2-068-mops-not-absorb-africa",
    p68_n >= 2 and mops_id not in disc_ids and all(i != mops_id for i in disc_ids),
    f"events={p68_n} mops={mops_id} disc={disc_ids}",
)

# Calendar Same-Event guard
for key, spec in (fix.get("calendarPairs") or {}).items():
    allowed = calendar.calendar_same_event_allowed(spec["left"], spec["right"])
    expect_separate = spec.get("expectSeparate") is True
    ok = (not allowed) if expect_separate else allowed
    record(f"calendar-{key}", ok, f"allowed={allowed} expectSeparate={expect_separate}")

# Family helpers smoke
mops_a = link.analyze(pairs["B_taiwan_mops_corporate"]["news"][0], evaluate)
cb_a = link.analyze(pairs["A_africa_kenya_cb"]["news"][0], evaluate)
record("family-mops-corporate", mops_a.get("family") == "mops-corporate", str(mops_a.get("family")))
record("family-macro-cb", cb_a.get("family") == "macro-central-bank", str(cb_a.get("family")))
record("families-incompatible", link.families_compatible(mops_a, cb_a) is False, "ok")

report = {
    "ok": not fails,
    "ids": {"A": id_a, "B": id_b, "C": id_c, "D": id_d, "E": e_ids, "F": f_ids},
    "fails": fails,
}
os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
with open(REPORT, "w", encoding="utf-8", newline="\n") as handle:
    json.dump(report, handle, ensure_ascii=False, indent=2)
print("REPORT", REPORT)
if fails:
    print("FAIL_COUNT", len(fails))
    for item in fails:
        print(" ", item)
    raise SystemExit(1)
print("P2-069 COARSE-MERGE GUARD OK")
raise SystemExit(0)
