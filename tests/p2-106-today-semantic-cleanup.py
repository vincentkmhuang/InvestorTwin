# -*- coding: utf-8 -*-
"""P2-106 Today's 3 Things dedup + weak-mention filter."""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = str(Path(__file__).resolve().parents[1])
spec = importlib.util.spec_from_file_location(
    "generate", os.path.join(ROOT, "scripts", "generate-morning-brief.py")
)
generate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generate)

fails = []


def record(name, ok, detail=""):
    print(("PASS" if ok else "FAIL"), name, detail if not ok else "")
    if not ok:
        fails.append(name)


# Live: no NVIDIA mention triple
brief = json.loads(
    Path(ROOT, "data", "morning-brief.json").read_text(encoding="utf-8")
)
today = brief.get("today3Things") or []
fps = [str(x.get("todayFingerprint") or x.get("whatHappened") or "") for x in today]
nvidia = [
    x for x in today
    if "主體" in str(x.get("whatHappened") or "") and "提及" in str(x.get("whatHappened") or "")
]
record("T1-live-no-nvidia-mention-triple", len(nvidia) == 0, str(len(nvidia)))
record("T2-live-no-hard-pad", len(today) <= 3, str(len(today)))
record("T3-live-unique-fingerprints", len(fps) == len(set(fps)), str(fps))
exec_text = str(brief.get("executiveSummary") or "")
today_blob = json.dumps(today, ensure_ascii=False)
record(
    "T4-live-not-exec-copy",
    "美PMI" not in today_blob and "Top 1" not in today_blob,
    today_blob[:120],
)

# Unit: three NVIDIA mention packets → 0 today event seats (fall through ok)
packets = []
for i, eid in enumerate(
    (
        "evt:other/nvidia/other/claim-a",
        "evt:other/nvidia/other/claim-b",
        "evt:other/nvidia/partnership/claim-c",
    )
):
    packets.append(
        {
            "eventId": eid,
            "subject": "NVIDIA",
            "newsTitle": f"NVIDIA mention {i}",
            "importance": 3,
            "relevance": "High",
            "why": "與既有研究方向相關",
            "source": "NVIDIA Newsroom RSS",
            "region": "global",
            "ageDays": 0,
            "when": "2026-09-24",
            "eventType": "Other",
            "whatChanged": {"summary": "報導新增主體／主題提及（NVIDIA），非營收或訂單確認"},
            "evidenceConfidence": "verified",
            "discoveryOnly": False,
        }
    )


class FakeIntel:
    pass


# Monkeypatch build_event_intelligence for unit isolation
_orig = generate.build_event_intelligence


def _fake_intel(packet, brief_date, by_id=None):
    return {
        "whatChanged": "報導新增主體／主題提及（NVIDIA），非營收或訂單確認",
        "relatedEvidence": ["SOX"],
        "unknown": ["關鍵事實 UNKNOWN"],
        "eventEvidenceMeaning": {
            "relationship": "insufficient",
            "inference": "相關 Market Evidence 不足，無法形成 event-conditioned 關係解讀",
        },
    }


generate.build_event_intelligence = _fake_intel
try:
    things = generate.build_today_things(
        [],
        elevate_packets=packets,
        brief_date="2026-09-24",
        interpretation_blocks=["exec unrelated"],
    )
finally:
    generate.build_event_intelligence = _orig

record(
    "T5-weak-mentions-not-padded",
    not any("主體" in str(x.get("whatHappened") or "") for x in things),
    str([x.get("whatHappened") for x in things]),
)
record("T6-helpers-exist", callable(generate._today_fingerprint) and callable(generate._is_weak_today_mention))

# Fingerprint collapse
fp1 = generate._today_fingerprint(packets[0], "報導新增主體／主題提及（NVIDIA），非營收或訂單確認")
fp2 = generate._today_fingerprint(packets[1], "報導新增主體／主題提及（NVIDIA），非營收或訂單確認")
record("T7-fingerprint-same-mention", fp1 == fp2 == "mention:NVIDIA", str((fp1, fp2)))

# UI helpers present
engine = Path(ROOT, "js", "data-engine.js").read_text(encoding="utf-8")
record("T8-ui-dedupe", "dedupeTodayItems" in engine and "appendTodayAttentionCard" in engine)
record("T9-ui-weak-filter", "isWeakTodayMention" in engine)

if fails:
    raise SystemExit(1)
print("P2-106 TODAY SEMANTIC OK")
raise SystemExit(0)
