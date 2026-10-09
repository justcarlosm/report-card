"""Manual harvest helper: keep log tails small enough for goldens."""

from __future__ import annotations


def tail_lines(log: str, n: int = 200) -> str:
    """Return the last n lines of a log string."""
    return "\n".join(log.splitlines()[-n:])
