P4_ORDER = ["intake", "classify", "locate", "fix", "verify", "emit", "pr"]


def test_first_wrong_step_is_first_missing_stage():
    from p12_eval import attribute
    steps = [{"kind": "intake"}, {"kind": "classify"}, {"kind": "fix"}]
    assert attribute.first_wrong_step(steps, P4_ORDER) == "locate"


def test_error_kind_is_first_wrong():
    from p12_eval import attribute
    steps = [{"kind": "intake"}, {"kind": "error"}]
    assert attribute.first_wrong_step(steps, P4_ORDER) == "error"


def test_clean_run_has_no_wrong_step():
    from p12_eval import attribute
    steps = [{"kind": k} for k in P4_ORDER]
    assert attribute.first_wrong_step(steps, P4_ORDER) is None
