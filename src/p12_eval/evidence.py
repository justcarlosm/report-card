"""Run evidence: what the grader wall looked like for one run (G8)."""

from __future__ import annotations

import subprocess

GRADER_VERSION = "evaluate-v0"


def resolve_sha(checkout: str) -> str:
    try:
        out = subprocess.run(["git", "-C", checkout, "rev-parse", "HEAD"], capture_output=True, text=True, timeout=30)
        if out.returncode != 0:
            return "unknown"
        return out.stdout.strip() or "unknown"
    except Exception:
        return "unknown"


def collect(*, checkout: str, readonly: bool, grader_version: str = GRADER_VERSION) -> dict:
    return {"sha": resolve_sha(checkout), "checkout": checkout, "readonly": readonly, "grader_version": grader_version}
