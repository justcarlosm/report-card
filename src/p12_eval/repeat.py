"""Repeat-trial reliability math: pass@k and pass^k over per-task trials."""

from __future__ import annotations

from itertools import combinations


def pass_at_k(results: list[bool], k: int) -> float:
    """Share of k-sized trial subsets containing at least one pass."""
    if k <= 0:
        raise ValueError("k must be >= 1")
    n = len(results)
    if n == 0:
        return 0.0
    kk = min(k, n)
    subs = list(combinations(results, kk))
    return sum(1 for s in subs if any(s)) / len(subs)


def pass_pow_k(results: list[bool], k: int) -> float:
    """Share of k-sized trial subsets where every trial passes."""
    if k <= 0:
        raise ValueError("k must be >= 1")
    n = len(results)
    if n == 0:
        return 0.0
    kk = min(k, n)
    subs = list(combinations(results, kk))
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
        out[cls] = {f"pass_at_{k}": round(at, 4), f"pass_pow_{k}": round(pw, 4)}
    return out
