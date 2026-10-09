from p12_eval.state import record_run


def test_record_run_appends_history(tmp_path):
    p = str(tmp_path / "eval-state.json")
    record_run(p, passed=19, failed=1, failures=[{"id": "x", "classification": "REGRESSION"}])
    record_run(p, passed=20, failed=0, failures=[])
    import json
    d = json.loads(open(p).read())
    assert d["runs"][-1]["failed"] == 0
    assert len(d["runs"]) == 2
    assert d["failureHistory"] == ["x"]
    record_run(p, passed=19, failed=1, failures=[{"id": "a", "classification": "NEW"}])
    d = json.loads(open(p).read())
    assert d["failureHistory"] == ["a", "x"]
