"""Wave replay determinism proof (wave-harness Task 2).

Replays one frozen-followup fixture twice in-process through
trials/replay_p2.py::replay_wave and asserts the rows are identical
ignoring wall-clock fields. Also asserts the wave row shape: initial +
follow-up frozen retrieve steps (kind=retrieve, frozen=true, doc_ids,
followup flag) plus a full report. Missing replay_wave is the red state.
"""
import copy
import json
import os
import sys

FIXTURE = "trials/fixtures/frozen-followup-q1.json"

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "trials"))


def _load_fixture():
    assert os.path.exists(FIXTURE), f"follow-up fixture not captured yet: {FIXTURE}"
    with open(FIXTURE, encoding="utf-8") as f:
        return json.load(f)


def _scrub(row):
    row = copy.deepcopy(row)
    row.pop("seconds", None)
    prov = row.get("provenance", {})
    prov.pop("at", None)
    return row


def test_wave_replay_is_deterministic():
    import replay_p2

    _load_fixture()
    row1 = _scrub(replay_p2.replay_wave(FIXTURE, "det-a", "followup-frozen"))
    row2 = _scrub(replay_p2.replay_wave(FIXTURE, "det-b", "followup-frozen"))
    row2["id"] = "det-a"  # id is caller-supplied; ignore for determinism
    assert row1 == row2, "same wave fixture replayed twice diverged"


def test_wave_row_shape():
    import replay_p2

    fix = _load_fixture()
    row = replay_p2.replay_wave(FIXTURE, "shape-1", "followup-frozen")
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
    # First query is the initial question; the rest are follow-ups.
    assert retrieves[0].get("followup") is False, "initial retrieve must be followup:false"
    for s in retrieves[1:]:
        assert s.get("followup") is True, (
            f"follow-up retrieve step for query {s.get('query')!r} must be followup:true"
        )
    assert isinstance(row.get("report"), str) and len(row["report"]) >= 200, (
        "row report missing or stub-short"
    )
    assert any(s.get("kind") == "synthesize" for s in row["steps"]), (
        "row carries no synthesize step"
    )
    assert row["provenance"]["mode"] == "frozen-replay"
    assert row["provenance"]["fixture"] == os.path.basename(FIXTURE)
    assert row["provenance"]["pipeline"] == "followup-frozen"
