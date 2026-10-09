import json

from p12_eval.state import record_run


def test_state_appends_runs(tmp_path):
    p = tmp_path / "eval-state.json"
    record_run(str(p), passed=5, failed=1)
    record_run(str(p), passed=5, failed=0)
    state = json.loads(p.read_text())
    assert state["runs"][-1]["failed"] == 0
    assert len(state["runs"]) == 2
