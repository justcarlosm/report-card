P4_SPEC = {"required_kinds": ["classify", "locate", "verify"], "budget": 8}


def _steps(*kinds):
    return [{"kind": k} for k in kinds]


def test_clean_run_passes():
    from p12_eval import grade
    assert grade.grade_run(_steps("intake", "classify", "locate", "fix", "verify"), P4_SPEC, flipped=True)["pass"] is True


def test_missing_stage_fails():
    from p12_eval import grade
    r = grade.grade_run(_steps("intake", "classify", "fix"), P4_SPEC, flipped=True)
    assert r["pass"] is False
    assert "verify" in r["reason"]


def test_no_flip_fails():
    from p12_eval import grade
    assert grade.grade_run(_steps("intake", "classify", "locate", "verify"), P4_SPEC, flipped=False)["pass"] is False


def test_over_budget_fails():
    from p12_eval import grade
    r = grade.grade_run(_steps("intake", "classify", "locate", "verify", *["fix"] * 6), P4_SPEC, flipped=True)
    assert r["pass"] is False
    assert "budget" in r["reason"]


def test_error_kind_fails():
    from p12_eval import grade
    r = grade.grade_run(_steps("intake", "classify", "error"), P4_SPEC, flipped=True)
    assert r["pass"] is False
