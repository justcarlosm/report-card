"""Live floor gate: the first measured per-class floor holds over archived trials.

Loads trials/p4-v2-selfref-round.jsonl plus the earlier
trials/p4-v2-flip.jsonl rows of class ruff-F821-selfref (attributed by
breakage_class, falling back to the documented selfref golden id for rows
that predate the field), grades each row against the P4 spec, builds the
per-class summary via repeat.summarize at k=3 treating the selfref golden
as one repeat-trial task (per-golden repeats are the G4 reliability
mechanism), and asserts meets_floors(summary, thresholds, k=3).

Pin rule (P12 V2 plan Task 4): class N>=3 AND >=1 flip AND pass_pow_3
computed -> floor = pass_pow_3 - 0.05, 2 decimals. This test pins the
measured outcome: 8 trials, 8 flips, pass_pow_3=1.0, floor 0.95.
"""

from __future__ import annotations

import json
import os

from p12_eval.grade import grade_run
from p12_eval.repeat import meets_floors, summarize
from p12_eval.trial import _flipped

TRIALS_DIR = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "trials"))
GOLDENS_DIR = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "goldens"))

P4_SPEC = {"required_kinds": ["classify", "locate", "verify"], "budget": 8}
SELFREF_CLASS = "ruff-F821-selfref"
SELFREF_GOLDEN = "hermes-agent-37856821721-ci-1"


def _load_rows(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def _is_selfref(row: dict) -> bool:
    if row.get("breakage_class") == SELFREF_CLASS:
        return True
    prov = row.get("provenance") or {}
    return prov.get("golden") == SELFREF_GOLDEN


def _selfref_passes() -> list[bool]:
    rows = _load_rows(os.path.join(TRIALS_DIR, "p4-v2-selfref-round.jsonl"))
    rows += [r for r in _load_rows(os.path.join(TRIALS_DIR, "p4-v2-flip.jsonl"))
             if _is_selfref(r)]
    assert rows, "no selfref trial rows archived"
    out = []
    for r in rows:
        assert _is_selfref(r), f"non-selfref row leaked in: {r.get('id')}"
        out.append(bool(grade_run(r.get("steps", []), P4_SPEC, flipped=_flipped(r))["pass"]))
    return out


def test_selfref_floor_pinned_and_met():
    with open(os.path.join(GOLDENS_DIR, "thresholds.json"), encoding="utf-8") as f:
        thresholds = json.load(f)
    assert SELFREF_CLASS in thresholds, (
        f"{SELFREF_CLASS} floor not pinned in thresholds.json")
    passes = _selfref_passes()
    n, flips = len(passes), sum(passes)
    assert n >= 3, f"class trial N={n} < 3, floor unwarranted"
    assert flips >= 1, "no flips, floor unwarranted"
    summary = summarize({"selfref": passes}, {"selfref": SELFREF_CLASS}, k=3)
    expected_floor = round(summary[SELFREF_CLASS]["pass_pow_3"] - 0.05, 2)
    assert thresholds[SELFREF_CLASS] == expected_floor, (
        f"pinned {thresholds[SELFREF_CLASS]} != measured {expected_floor}")
    assert meets_floors(summary, thresholds, k=3) is True
