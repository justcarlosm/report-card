from p12_eval.schema import Trajectory, SCHEMA_VERSION


def test_trajectory_jsonl_round_trip():
    t = Trajectory(
        id="hermes-agent-12345-lint-1",
        input={"repo": "hermes-agent", "workflow": "lint.yml", "run_id": "12345"},
        steps=[{"kind": "ci_step", "name": "lint", "exit_code": 1, "log_tail": "error: no-unused-vars at src/x.ts:12"}],
        outcome={"verdict": "fail", "signal": "exit_code != 0"},
        provenance={"harvested_from": "gh run view 12345 --log", "harvested_at": "2026-10-07"},
    )
    line = t.to_jsonl()
    t2 = Trajectory.from_jsonl(line)
    assert t2.id == t.id
    assert t2.outcome == t.outcome
    assert t2.schema_version == SCHEMA_VERSION


def test_v2_fields_default_to_empty():
    t = Trajectory.from_jsonl('{"id": "x", "input": {}, "steps": [], "outcome": {}}')
    assert t.breakage_class == ""
    assert t.trial == 1
    assert t.evidence == {}
    assert t.cost == {}

def test_v2_fields_round_trip():
    t = Trajectory(id="x", input={}, steps=[], outcome={}, breakage_class="missing-import", trial=2, evidence={"sha": "abc"}, cost={"seconds": 12.5})
    t2 = Trajectory.from_jsonl(t.to_jsonl())
    assert t2.breakage_class == "missing-import"
    assert t2.trial == 2
    assert t2.evidence == {"sha": "abc"}
    assert t2.cost == {"seconds": 12.5}


def test_world_round_trip():
    world = {"before": {"files": {}}, "after": {"files": {}}, "assertions": ["x"]}
    t = Trajectory(id="w", input={}, steps=[], outcome={}, world=world)
    t2 = Trajectory.from_jsonl(t.to_jsonl())
    assert t2.world == world


def test_world_defaults_to_empty():
    t = Trajectory.from_jsonl('{"id": "x", "input": {}, "steps": [], "outcome": {}}')
    assert t.world == {}
