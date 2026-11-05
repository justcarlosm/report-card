P4_SPEC = {"required_kinds": ["classify", "locate", "verify"], "budget": 8}


def test_trial_grades_mixed_verdicts():
    from p12_eval import trial

    runs = [
        {"id": "a", "steps": [{"kind": "classify"}, {"kind": "locate"}, {"kind": "verify"}], "verdict": "fix-skipped", "seconds": 41.0},
        {"id": "b", "steps": [{"kind": "classify"}, {"kind": "locate"}, {"kind": "fix"}, {"kind": "verify"}], "verdict": "fix-pr-drafted", "seconds": 55.0},
    ]
    out = trial.grade_round(runs, P4_SPEC)
    assert out["n"] == 2
    assert out["by_verdict"]["fix-skipped"] == 1
    assert out["by_verdict"]["fix-pr-drafted"] == 1
    assert out["cost_per"]["fix-pr-drafted"] == 55.0


def test_dedupe_last_wins_by_id():
    from p12_eval import trial

    rows = [
        {"id": "a", "verdict": "fix-skipped", "seconds": 10.0, "steps": []},
        {"id": "b", "verdict": "fix-skipped", "seconds": 20.0, "steps": []},
        {"id": "a", "verdict": "fix-pr-drafted", "seconds": 30.0, "steps": []},
    ]
    dd = trial.dedupe_last(rows)
    assert [r["id"] for r in dd] == ["a", "b"]
    assert dd[0]["verdict"] == "fix-pr-drafted"


def test_grade_round_dedupes_before_math():
    from p12_eval import trial

    runs = [
        {"id": "a", "steps": [{"kind": "classify"}], "verdict": "fix-skipped", "seconds": 10.0},
        {"id": "a", "steps": [{"kind": "classify"}, {"kind": "locate"}, {"kind": "fix"}, {"kind": "verify"}], "verdict": "fix-pr-drafted", "seconds": 55.0},
    ]
    out = trial.grade_round(runs, P4_SPEC)
    assert out["n"] == 1
    assert out["by_verdict"] == {"fix-pr-drafted": 1}
    assert out["cost_per"]["fix-pr-drafted"] == 55.0


def test_world_bearing_run_uses_end_state_for_flip():
    from p12_eval import trial

    world = {
        "before": {"draft": {"headline": "Old headline that runs too long for the spec", "body": "same"}},
        "after": {"draft": {"headline": "Short headline", "body": "same"}},
        "assertions": [{"changed": ["draft", "headline"]}, {"unchanged": ["draft", "body"]}],
    }
    steps = [{"kind": "classify"}, {"kind": "locate"}, {"kind": "verify"}]
    passing = {"id": "w1", "steps": steps, "verdict": "fix-skipped", "seconds": 5.0, "world": world}
    out = trial.grade_round([passing], P4_SPEC)
    assert out["n"] == 1
    assert out["attribution"] == {}

    failing_world = dict(world, after=world["before"])
    failing = {"id": "w2", "steps": steps, "verdict": "fix-pr-drafted", "seconds": 5.0, "world": failing_world}
    out2 = trial.grade_round([failing], P4_SPEC)
    assert out2["attribution"] != {}


def test_flipped_honors_explicit_bool():
    from p12_eval.trial import _flipped

    assert _flipped({"verdict": "report-missing", "flipped": True}) is True
    assert _flipped({"verdict": "report-emitted", "flipped": False}) is False


def test_p2_row_grades_citation_spec():
    from p12_eval import trial

    spec = {"required_kinds": ["plan", "retrieve", "grade", "synthesize"], "budget": 8}
    steps = [{"kind": "plan"}, {"kind": "retrieve"}, {"kind": "grade"}, {"kind": "synthesize"}]
    row = {"id": "p2-stub-1", "verdict": "report-emitted", "flipped": True, "steps": steps, "seconds": 0.1}
    out = trial.grade_round([row], spec)
    assert out["by_verdict"] == {"report-emitted": 1}
    assert out["attribution"] == {}


def test_dropped_synthesize_fails_missing_stage():
    from p12_eval.grade import grade_run

    steps = [{"kind": "plan"}, {"kind": "retrieve"}, {"kind": "grade"}]
    g = grade_run(steps, {"required_kinds": ["plan", "retrieve", "grade", "synthesize"], "budget": 8}, flipped=True)
    assert g["pass"] is False
    assert g["reason"] == "missing-stage:synthesize"
