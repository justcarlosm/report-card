"""Golden trajectory schema v1: JSONL-serializable CI failure trajectory."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any

SCHEMA_VERSION = 1


@dataclass
class Trajectory:
    id: str
    input: dict[str, Any]
    steps: list[dict[str, Any]]
    outcome: dict[str, Any]
    provenance: dict[str, Any] = field(default_factory=dict)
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
            schema_version=data.get("schema_version", SCHEMA_VERSION),
        )
