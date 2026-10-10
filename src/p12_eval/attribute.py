"""First-wrong-step attribution (G3)."""

from __future__ import annotations

from typing import Any


def first_wrong_step(steps: list[dict[str, Any]], order: list[str]) -> str | None:
    """Label the first stage where a failing run diverges.

    Labels any absent stage even if the run stopped early by design
    (e.g. DIAGNOSE stop has no fix/verify) — the label is per failing
    run against the full order, early-stop runs get their stop stage
    as the label, which is countable.
    """
    kinds = [s.get("kind", "") for s in steps]
    if "error" in kinds:
        return "error"
    for want in order:
        if want not in kinds:
            return want
    return None
