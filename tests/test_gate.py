"""Regression gate: replay every seed-trajectory golden, fail on any regression.

Loads each goldens/*-seed.jsonl via load_goldens, replays via evaluate,
retries once on failure (flake guard), and asserts zero regressions.

Only *-seed.jsonl files are trajectory goldens; other goldens/
artifacts (e.g. p2-questions.jsonl question specs) are skipped by the glob.
"""

from __future__ import annotations

import glob
import os

from p12_eval.evaluate import evaluate
from p12_eval.loader import load_goldens

GOLDENS_DIR = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "goldens"))


def _golden_files() -> list[str]:
    return sorted(glob.glob(os.path.join(GOLDENS_DIR, "*-seed.jsonl")))


def test_gate_no_regressions():
    files = _golden_files()
    assert files, f"no golden files found in {GOLDENS_DIR}"
    failures: list[str] = []
    total = 0
    for path in files:
        for traj in load_goldens(path):
            total += 1
            result = evaluate(traj)
            if not result.get("pass"):
                result = evaluate(traj)  # single retry on failure
            if not result.get("pass"):
                failures.append(f"{traj.id} ({result.get('reason')})")
    assert total > 0, "no goldens loaded"
    assert not failures, (
        f"{len(failures)}/{total} goldens regressed: " + "; ".join(failures)
    )
