"""Trial round grading: P4 trajectories in, round summary out (no I/O here)."""

from __future__ import annotations

import json
import sys
from typing import Any

from p12_eval.attribute import first_wrong_step
from p12_eval.grade import grade_run
from p12_eval.world import check_end_state


def dedupe_last(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Dedupe run rows by id, last occurrence wins; order follows first-seen.

    Rows without an id are kept as-is (nothing to dedupe against).
    """
    by_id: dict[Any, dict[str, Any]] = {}
    order: list[Any] = []
    anon: list[dict[str, Any]] = []
    for r in rows:
        rid = r.get("id")
        if rid is None:
            anon.append(r)
            continue
        if rid not in by_id:
            order.append(rid)
        by_id[rid] = r
    return [by_id[rid] for rid in order] + anon


def _seconds_of(run: dict[str, Any]) -> float:
    if isinstance(run.get("seconds"), (int, float)):
        return float(run["seconds"])
    cost = run.get("cost") or {}
    if isinstance(cost, dict) and isinstance(cost.get("seconds"), (int, float)):
        return float(cost["seconds"])
    return 0.0


def _flipped(run: dict[str, Any]) -> bool:
    """Flip signal: explicit bool wins, then world end-state when present, else the verdict."""
    if isinstance(run.get("flipped"), bool):
        return run["flipped"]
    world = run.get("world") or {}
    if (
        isinstance(world, dict)
        and "before" in world
        and "after" in world
        and "assertions" in world
        and isinstance(world["assertions"], list)
    ):
        try:
            return bool(
                check_end_state(world["before"], world["after"], world["assertions"])["pass"]
            )
        except Exception:
            pass
    return run.get("verdict") == "fix-pr-drafted"


def grade_round(runs: list[dict[str, Any]], spec: dict[str, Any]) -> dict[str, Any]:
    """Grade one trial round. Pure: no file or state I/O.

    Duplicate ids are deduped last-wins before any per-class math.
    """
    runs = dedupe_last(list(runs))
    by_verdict: dict[str, int] = {}
    costs: dict[str, list[float]] = {}
    labels: dict[Any, int] = {}
    order = spec.get("required_kinds", [])
    for r in runs:
        v = r.get("verdict", "unknown")
        by_verdict[v] = by_verdict.get(v, 0) + 1
        costs.setdefault(v, []).append(_seconds_of(r))
        g = grade_run(r.get("steps", []), spec, flipped=_flipped(r))
        if not g["pass"]:
            lab = first_wrong_step(r.get("steps", []), order)
            labels[lab] = labels.get(lab, 0) + 1
    cost_per = {k: (sum(v) / len(v)) for k, v in costs.items() if v}
    return {"n": len(runs), "by_verdict": by_verdict, "cost_per": cost_per, "attribution": labels}


def main(argv: list[str] | None = None) -> dict[str, Any]:
    """Thin I/O wrapper: read run JSONL/JSON files, print + return the summary.

    Recording into eval-state.json lands in Task 4; this only grades.
    """
    paths = argv if argv is not None else sys.argv[1:]
    runs: list[dict[str, Any]] = []
    for p in paths:
        with open(p, encoding="utf-8") as f:
            text = f.read().strip()
        if not text:
            continue
        if text.startswith("["):
            runs.extend(json.loads(text))
        else:
            runs.extend(json.loads(line) for line in text.splitlines() if line.strip())
    spec = {"required_kinds": ["classify", "locate", "verify"], "budget": 8}
    out = grade_round(runs, spec)
    print(json.dumps(out, indent=2, sort_keys=True))
    return out


if __name__ == "__main__":
    main()
