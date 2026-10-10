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


def test_record_run_stores_attribution_counts(tmp_path):
    from p12_eval import state
    p = str(tmp_path / "s.json")
    st = state.record_run(p, passed=1, failed=2, failures=[], attribution={"locate": 2})
    assert st["attribution"] == {"locate": 2}
    st2 = state.record_run(p, passed=2, failed=0, failures=[], attribution={"locate": 1, "verify": 1})
    assert st2["attribution"] == {"locate": 3, "verify": 1}
