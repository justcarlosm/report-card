"""Model-as-judge, second column only (G1). Code grader gates; judge never does."""

from __future__ import annotations

import os
from typing import Any


def build_evidence(*, trail: str, state_diff: str | None, spec: dict[str, Any] | None) -> dict[str, Any]:
    """Evidence ladder rung 3: trail + state diff + gold spec. All required."""
    if state_diff is None or spec is None:
        raise ValueError("judge needs trail + state_diff + spec")
    return {"trail": trail, "state_diff": state_diff, "spec": spec}


def agreement(code: list[bool], model: list[bool]) -> float:
    if len(code) != len(model) or not code:
        raise ValueError("judge needs equal non-empty lists")
    return sum(1 for c, m in zip(code, model) if c == m) / len(code)


def cohens_kappa(code: list[bool], model: list[bool]) -> float:
    if len(code) != len(model) or not code:
        raise ValueError("judge needs equal non-empty lists")
    n = len(code)
    po = sum(1 for c, m in zip(code, model) if c == m) / n
    p_code = sum(1 for c in code if c) / n
    p_model = sum(1 for m in model if m) / n
    pe = p_code * p_model + (1 - p_code) * (1 - p_model)
    return (po - pe) / (1 - pe) if pe != 1.0 else 1.0


def model_judge(evidence: dict[str, Any]) -> dict[str, Any]:
    """Real model call. Env-gated: raises unless P12_JUDGE_MODEL is set."""
    if not os.environ.get("P12_JUDGE_MODEL"):
        raise RuntimeError("no judge model configured")
    raise NotImplementedError("model wiring lands with first calibrated judge run")
