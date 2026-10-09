"""eval-state.json trend history."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone


def record_run(path: str, passed: int, failed: int) -> dict:
    state: dict = {"runs": []}
    if os.path.exists(path):
        with open(path) as f:
            try:
                state = json.load(f)
            except json.JSONDecodeError:
                state = {"runs": []}
    state.setdefault("runs", [])
    run = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "passed": passed,
        "failed": failed,
    }
    state["runs"].append(run)
    state["lastRun"] = run["timestamp"]
    state["failureHistory"] = [r["failed"] for r in state["runs"][-10:]]
    with open(path, "w") as f:
        json.dump(state, f, indent=2)
    return state
