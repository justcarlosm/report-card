"""Trajectory rubric: flip + stages + budget (G2). Code grader stays the gate."""
from __future__ import annotations

from typing import Any


def grade_run(steps: list[dict[str, Any]], spec: dict[str, Any], *, flipped: bool) -> dict[str, Any]:
    kinds = [s.get("kind", "") for s in steps]
    if not flipped:
        return {"pass": False, "reason": "no-flip"}
    if "error" in kinds:
        return {"pass": False, "reason": "error-kind"}
    missing = [k for k in spec.get("required_kinds", []) if k not in kinds]
    if missing:
        return {"pass": False, "reason": f"missing-stage:{','.join(missing)}"}
    budget = spec.get("budget", 12)
    if len(steps) > budget:
        return {"pass": False, "reason": f"over-budget:{len(steps)}>{budget}"}
    return {"pass": True, "reason": "rubric-pass"}
