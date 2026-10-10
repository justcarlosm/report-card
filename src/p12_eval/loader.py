"""Golden file loader with line-pinned errors."""

from __future__ import annotations

from p12_eval.schema import Trajectory


class GoldenError(ValueError):
    """Raised when a golden JSONL file cannot be loaded."""


def load_goldens(path: str) -> list[Trajectory]:
    """Load golden trajectories from a JSONL file.

    Blank lines are skipped. Any parse/validation failure is wrapped
    in a GoldenError pinned to the file and 1-based line number.
    """
    goldens: list[Trajectory] = []
    with open(path, encoding="utf-8") as f:
        for n, raw in enumerate(f, start=1):
            if not raw.strip():
                continue
            try:
                goldens.append(Trajectory.from_jsonl(raw))
            except Exception as e:
                raise GoldenError(f"{path} line {n}: {e}") from e
    return goldens


def golden_set(golden_id: str, sets: dict[str, str]) -> str:
    """Set membership for one golden. Unknown ids default to dev (never reported)."""
    return sets.get(golden_id, "dev")
