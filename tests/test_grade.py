P4_SPEC = {"required_kinds": ["classify", "locate", "verify"], "budget": 8}


def _steps(*kinds):
    return [{"kind": k} for k in kinds]


def test_clean_run_passes():
    from p12_eval import grade
    r = grade.grade_run(_steps("intake", "classify", "locate", "fix", "verify"), P4_SPEC, flipped=True)
    assert r == {"pass": True, "reason": "rubric-pass"}


def test_missing_stage_fails():
    from p12_eval import grade
    r = grade.grade_run(_steps("intake", "classify", "fix"), P4_SPEC, flipped=True)
    assert r["pass"] is False
    assert "verify" in r["reason"]


def test_no_flip_fails():
    from p12_eval import grade
    r = grade.grade_run(_steps("intake", "classify", "locate", "verify"), P4_SPEC, flipped=False)
    assert r["pass"] is False
    assert r["reason"] == "no-flip"


def test_over_budget_fails():
    from p12_eval import grade
    r = grade.grade_run(_steps("intake", "classify", "locate", "verify", *["fix"] * 6), P4_SPEC, flipped=True)
    assert r["pass"] is False
    assert "budget" in r["reason"]


def test_error_kind_fails():
    from p12_eval import grade
    r = grade.grade_run(_steps("intake", "classify", "error"), P4_SPEC, flipped=True)
    assert r["pass"] is False
    assert r["reason"] == "error-kind"


def test_error_beats_missing_stage():
    from p12_eval import grade
    r = grade.grade_run([{"kind": "intake"}, {"kind": "error"}], P4_SPEC, flipped=True)
    assert r["reason"] == "error-kind"


def test_null_run_fails():
    from p12_eval import grade
    r = grade.grade_run([{"kind": "intake"}], P4_SPEC, flipped=False)
    assert r["pass"] is False


def test_noncode_flip_feeds_rubric():
    from p12_eval import grade, world
    before = {"drafts": {}}
    after = {"drafts": {"x": {"title": "T"}}}
    flip = world.check_end_state(before, after, [{"changed": ["drafts", "x"]}])["pass"]
    steps = [{"kind": "intake"}, {"kind": "classify"}, {"kind": "locate"}, {"kind": "verify"}]
    assert grade.grade_run(steps, P4_SPEC, flipped=flip)["pass"] is True
