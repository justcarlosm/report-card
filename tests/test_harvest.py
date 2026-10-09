from p12_eval.harvest import tail_lines


def test_tail_lines_keeps_last_n():
    log = "\n".join(f"line {i}" for i in range(10))
    assert tail_lines(log, 3) == "line 7\nline 8\nline 9"
