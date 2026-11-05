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

# goldens/*.jsonl files that are not trajectory corpora: question specs and
# other non-trajectory artifacts the gate must skip loudly, not silently.
NON_TRAJECTORY_ALLOWLIST = frozenset({"p2-questions.jsonl"})


def _golden_files() -> list[str]:
    return sorted(glob.glob(os.path.join(GOLDENS_DIR, "*-seed.jsonl")))


def test_gate_golden_names_explicit():
    """Every goldens/*.jsonl is either a *-seed.jsonl trajectory golden or an
    allowlisted non-trajectory artifact, so a misnamed future golden fails
    loudly instead of being silently skipped by the gate glob."""
    import fnmatch

    files = sorted(glob.glob(os.path.join(GOLDENS_DIR, "*.jsonl")))
    assert files, f"no jsonl files found in {GOLDENS_DIR}"
    stray = [os.path.basename(p) for p in files
             if not fnmatch.fnmatch(os.path.basename(p), "*-seed.jsonl")
             and os.path.basename(p) not in NON_TRAJECTORY_ALLOWLIST]
    assert not stray, (
        f"goldens/*.jsonl outside *-seed glob and allowlist: {stray}; "
        "rename to *-seed.jsonl or extend NON_TRAJECTORY_ALLOWLIST")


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
