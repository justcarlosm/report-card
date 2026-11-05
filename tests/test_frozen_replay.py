"""Frozen P2 replay determinism proof (synthesis round, Task 1).

Replays one archived doc set twice in-process through trials/replay_p2.py
and asserts the rows are identical ignoring wall-clock fields. Also asserts
the row shape: frozen retrieve steps (kind=retrieve, frozen=true, doc_ids)
plus a full report. Fixtures absent -> FAIL (no skipping: missing-file
behavior is the red state).
"""
import copy
import json
import os
import sys

FIXTURE = "trials/fixtures/frozen-docs-q1.json"

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "trials"))


def _load_fixture():
    assert os.path.exists(FIXTURE), f"frozen fixture not captured yet: {FIXTURE}"
    with open(FIXTURE, encoding="utf-8") as f:
        return json.load(f)


def _scrub(row):
    row = copy.deepcopy(row)
    row.pop("seconds", None)
    prov = row.get("provenance", {})
    prov.pop("at", None)
    return row


def test_frozen_replay_is_deterministic():
    import replay_p2

    fix = _load_fixture()
    row1 = _scrub(replay_p2.replay_fixture(FIXTURE, "det-a", "template"))
    row2 = _scrub(replay_p2.replay_fixture(FIXTURE, "det-b", "template"))
    row2["id"] = "det-a"  # id is caller-supplied; ignore for determinism
    assert row1 == row2, "same fixture replayed twice diverged"


def test_frozen_row_shape():
    import replay_p2

    fix = _load_fixture()
    row = replay_p2.replay_fixture(FIXTURE, "shape-1", "template")
    retrieves = [s for s in row["steps"] if s.get("kind") == "retrieve"]
    assert retrieves, "row carries no retrieve steps"
    assert retrieves == [
        s for s in row["steps"] if s.get("kind") == "retrieve" and s.get("frozen") is True
    ], "every retrieve step must be flagged frozen:true"
    for s in retrieves:
        assert isinstance(s.get("doc_ids"), list) and s["doc_ids"], (
            f"frozen retrieve step for query {s.get('query')!r} carries no doc_ids"
        )
    assert [s["query"] for s in retrieves] == fix["queries"], (
        "frozen retrieve steps must mirror the fixture query list"
    )
    assert isinstance(row.get("report"), str) and len(row["report"]) >= 200, (
        "row report missing or stub-short"
    )
    assert row["provenance"]["mode"] == "frozen-replay"
    assert row["provenance"]["fixture"] == os.path.basename(FIXTURE)
