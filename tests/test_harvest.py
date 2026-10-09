from p12_eval.harvest import tail_lines


def test_tail_lines_keeps_last_n():
    log = "\n".join(f"line {i}" for i in range(10))
    assert tail_lines(log, 3) == "line 7\nline 8\nline 9"


def test_tail_lines_empty_log():
    assert tail_lines("", 3) == ""


def test_tail_lines_n_larger_than_log():
    assert tail_lines("a\nb", 10) == "a\nb"


def test_tail_lines_zero_or_negative_returns_empty():
    assert tail_lines("a\nb\nc", 0) == ""
    assert tail_lines("a\nb\nc", -1) == ""
