from p12_eval.classify import classify


def test_classify_regression_when_code_changed():
    assert classify(eval_pass=False, golden_modified=False, code_modified=True, known_flake=False) == "REGRESSION"


def test_classify_stale_when_golden_edited_but_eval_fails():
    assert classify(eval_pass=False, golden_modified=True, code_modified=False, known_flake=False) == "STALE"


def test_classify_flake():
    assert classify(eval_pass=False, golden_modified=False, code_modified=False, known_flake=True) == "FLAKE"


def test_classify_pass():
    assert classify(eval_pass=True, golden_modified=False, code_modified=False, known_flake=False) == "PASS"


def test_classify_new_when_nothing_changed():
    assert classify(eval_pass=False, golden_modified=False, code_modified=False, known_flake=False) == "NEW"


def test_classify_code_wins_when_both_modified():
    assert classify(eval_pass=False, golden_modified=True, code_modified=True, known_flake=False) == "REGRESSION"
