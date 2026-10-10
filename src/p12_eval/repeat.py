"""Repeat-trial reliability math: pass@k and pass^k over per-task trials."""

from __future__ import annotations

from itertools import combinations


def pass_at_k(results: list[bool], k: int) -> float:
    """Share of k-sized trial subsets containing at least one pass."""
    if len(results) < k or k <= 0:
        return 0.0
    subs = list(combinations(results, k))
    return sum(1 for s in subs if any(s)) / len(subs)


def pass_pow_k(results: list[bool], k: int) -> float:
    """Share of k-sized trial subsets where every trial passes."""
    if len(results) < k or k <= 0:
        return 0.0
    subs = list(combinations(results, k))
    return sum(1 for s in subs if all(s)) / len(subs)


def summarize(
    trials: dict[str, list[bool]],
    classes: dict[str, str],
    k: int,
) -> dict[str, dict[str, float]]:
    """Per-class means of pass@k / pass^k over tasks, rounded to 4 decimals."""
    by_class: dict[str, list[str]] = {}
    for task_id, cls in classes.items():
        if task_id in trials:
            by_class.setdefault(cls, []).append(task_id)
    out: dict[str, dict[str, float]] = {}
    for cls, task_ids in by_class.items():
        at = sum(pass_at_k(trials[t], k) for t in task_ids) / len(task_ids)
        pw = sum(pass_pow_k(trials[t], k) for t in task_ids) / len(task_ids)
        out[cls] = {"tasks": len(task_ids), f"pass_at_{k}": round(at, 4), f"pass_pow_{k}": round(pw, 4)}
    return out


def cost_per_pass(costs: dict[str, list[float]], passes: dict[str, list[bool]], classes: dict[str, str]) -> dict:
    """Total seconds per passing trial by class, rounded to 2 decimals.

    Classes with zero passing trials report None (infinite cost made
    explicit). Tasks without a class land in the "unclassified" bucket.
    """
    totals: dict = {}
    for tid, cs in costs.items():
        cls = classes.get(tid, "unclassified")
        ps = passes.get(tid, [])
        slot = totals.setdefault(cls, {"spent": 0.0, "flips": 0})
        slot["spent"] += sum(cs)
        slot["flips"] += sum(1 for p in ps if p)
    return {c: (round(v["spent"] / v["flips"], 2) if v["flips"] else None) for c, v in totals.items()}


def meets_floors(summary: dict, floors: dict[str, float], k: int) -> bool:
    key = f"pass_pow_{k}"
    return all(v.get(key, 0.0) >= floors.get(cls, 0.0) for cls, v in summary.items())
