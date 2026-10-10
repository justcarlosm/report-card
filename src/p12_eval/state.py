"""Trend history for eval gate runs. Shape mirrors testing skill test-state.json."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone


def record_run(path: str, *, passed: int, failed: int, failures: list, attribution: dict | None = None) -> dict:
    state: dict = {"runs": [], "failureHistory": []}
    if os.path.exists(path):
        with open(path) as f:
            try:
                state = json.load(f)
            except json.JSONDecodeError:
                state = {"runs": [], "failureHistory": []}
    state["lastRun"] = datetime.now(timezone.utc).isoformat()
    state["runs"].append({"at": state["lastRun"], "passed": passed,
                          "failed": failed, "failures": failures})
    open_ids = {f["id"] for r in state["runs"][-10:] for f in r.get("failures", [])}
    state["failureHistory"] = sorted(open_ids)
    totals = dict(state.get("attribution") or {})
    for k, v in (attribution or {}).items():
        totals[k] = totals.get(k, 0) + v
    state["attribution"] = totals
    with open(path, "w") as f:
        json.dump(state, f, indent=2)
    return state
