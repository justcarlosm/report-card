import pytest

from p12_eval import repeat


def test_pass_at_k_and_pow_k():
    assert repeat.pass_at_k([True, False, False], 1) == pytest.approx(1 / 3)
    assert repeat.pass_at_k([False, False, False], 3) == 0.0
    assert repeat.pass_pow_k([True, True, True], 3) == 1.0
    assert repeat.pass_pow_k([True, True, False], 2) == pytest.approx(1 / 3)
    assert repeat.pass_pow_k([True, False, False], 2) == 0.0


def test_summarize_by_class():
    trials = {"a": [True, True, True], "b": [True, False, False]}
    classes = {"a": "refusal", "b": "action"}
    s = repeat.summarize(trials, classes, k=3)
    assert s["refusal"]["pass_at_3"] == 1.0
    assert s["refusal"]["pass_pow_3"] == 1.0
    assert s["action"]["pass_at_3"] == 1.0
    assert s["action"]["pass_pow_3"] == 0.0
