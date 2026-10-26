"""Golden trajectory schema v2 (backward compatible with v1 lines)."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any

SCHEMA_VERSION = 2


@dataclass
class Trajectory:
    id: str
    input: dict[str, Any]
    steps: list[dict[str, Any]]
    outcome: dict[str, Any]
    provenance: dict[str, Any] = field(default_factory=dict)
    breakage_class: str = ""
    trial: int = 1
    evidence: dict[str, Any] = field(default_factory=dict)
    cost: dict[str, Any] = field(default_factory=dict)
    world: dict[str, Any] = field(default_factory=dict)
    schema_version: int = SCHEMA_VERSION

    def to_jsonl(self) -> str:
        return json.dumps(asdict(self), sort_keys=True)

    @classmethod
    def from_jsonl(cls, line: str) -> "Trajectory":
        data = json.loads(line)
        return cls(
            id=data["id"],
            input=data["input"],
            steps=data["steps"],
            outcome=data["outcome"],
            provenance=data.get("provenance", {}),
            breakage_class=data.get("breakage_class", ""),
            trial=data.get("trial", 1),
            evidence=data.get("evidence", {}),
            cost=data.get("cost", {}),
            world=data.get("world", {}),
            schema_version=data.get("schema_version", SCHEMA_VERSION),
        )
