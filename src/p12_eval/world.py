"""End-state assertions over before/after world snapshots (G2, non-code)."""

from __future__ import annotations

from typing import Any

_MISSING = object()


def _get(snap: dict, path: list[str]) -> Any:
    cur = snap
    for p in path:
        if not isinstance(cur, dict) or p not in cur:
            return _MISSING
        cur = cur[p]
    return cur


def check_end_state(before: dict, after: dict, assertions: list[dict]) -> dict[str, Any]:
    for a in assertions:
        if "equals" in a:
            if _get(after, a["equals"]) != a.get("to"):
                return {"pass": False, "reason": f"not-equal:{'.'.join(a['equals'])}"}
        elif "changed" in a:
            if _get(before, a["changed"]) == _get(after, a["changed"]):
                return {"pass": False, "reason": f"unchanged:{'.'.join(a['changed'])}"}
        elif "unchanged" in a:
            if _get(before, a["unchanged"]) != _get(after, a["unchanged"]):
                return {"pass": False, "reason": f"changed:{'.'.join(a['unchanged'])}"}
        elif "absent" in a:
            if _get(after, a["absent"]) is not _MISSING:
                return {"pass": False, "reason": f"present:{'.'.join(a['absent'])}"}
        else:
            return {"pass": False, "reason": f"unknown-assertion:{sorted(a)}"}
    return {"pass": True, "reason": "end-state-pass"}
