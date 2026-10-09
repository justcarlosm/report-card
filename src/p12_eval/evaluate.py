"""Objective evaluator: substring/signal match, no judge."""

from __future__ import annotations

from typing import Any

from p12_eval.schema import Trajectory


def evaluate(traj: Trajectory) -> dict[str, Any]:
    outcome = traj.outcome or {}
    verdict = outcome.get("verdict")
    signal = outcome.get("signal", "")
    steps = traj.steps or []

    if verdict == "fail":
        if signal == "exit_code != 0":
            if any(s.get("exit_code", 0) != 0 for s in steps):
                return {"pass": True, "reason": "exit-nonzero-match"}
            return {"pass": False, "reason": "signal-mismatch"}
        tails = [str(s.get("log_tail", "")) for s in steps]
        if signal and any(signal in t for t in tails):
            return {"pass": True, "reason": "signal-match"}
        return {"pass": False, "reason": "signal-mismatch"}

    if verdict == "pass":
        if any(s.get("exit_code", 0) != 0 for s in steps):
            return {"pass": False, "reason": "still-failing"}
        return {"pass": True, "reason": "green"}

    return {"pass": False, "reason": "unknown-verdict"}
