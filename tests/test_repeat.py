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


def test_cost_per_pass():
    from p12_eval import repeat
    costs = {"a": [10.0, 12.0, 11.0], "b": [5.0, 5.0, 5.0]}
    passes = {"a": [True, False, False], "b": [True, True, True]}
    classes = {"a": "action", "b": "refusal"}
    c = repeat.cost_per_pass(costs, passes, classes)
    assert c["action"] == pytest.approx(33.0)
    assert c["refusal"] == pytest.approx(5.0)


def test_k_guards_return_zero():
    from p12_eval import repeat
    assert repeat.pass_at_k([True], 0) == 0.0
    assert repeat.pass_pow_k([True], 0) == 0.0
    assert repeat.pass_at_k([True, True], 3) == 0.0
    assert repeat.pass_pow_k([True, True], 3) == 0.0


def test_summarize_includes_task_count():
    from p12_eval import repeat
    s = repeat.summarize({"a": [True]}, {"a": "x"}, k=1)
    assert s["x"]["tasks"] == 1


def test_gate_fails_below_class_floor():
    from p12_eval import repeat
    summary = {"action": {"tasks": 4, "pass_at_3": 0.9, "pass_pow_3": 0.5}}
    floors = {"action": 0.7}
    assert repeat.meets_floors(summary, floors, k=3) is False


def test_gate_passes_at_floor():
    from p12_eval import repeat
    summary = {"action": {"tasks": 4, "pass_at_3": 0.9, "pass_pow_3": 0.7}}
    assert repeat.meets_floors(summary, {"action": 0.7}, k=3) is True
