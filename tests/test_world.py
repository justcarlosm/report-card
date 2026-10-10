BEFORE = {"drafts": {}, "inbox": {"m7": {"label": "new"}}}
AFTER = {"drafts": {"x": {"title": "T", "status": "draft"}}, "inbox": {"m7": {"label": "refund"}}}

def test_changed_and_equals_pass():
    from p12_eval import world
    ass = [{"changed": ["drafts", "x"]}, {"equals": ["inbox", "m7", "label"], "to": "refund"}]
    assert world.check_end_state(BEFORE, AFTER, ass)["pass"] is True

def test_missing_change_fails():
    from p12_eval import world
    r = world.check_end_state(BEFORE, BEFORE, [{"changed": ["drafts", "x"]}])
    assert r["pass"] is False

def test_unchanged_covers_refusal_tasks():
    from p12_eval import world
    ass = [{"unchanged": ["inbox", "m7"]}]
    assert world.check_end_state(BEFORE, BEFORE, ass)["pass"] is True

def test_absent_covers_forbidden_outcomes():
    from p12_eval import world
    ass = [{"absent": ["drafts", "published"]}]
    assert world.check_end_state(BEFORE, AFTER, ass)["pass"] is True


def test_equals_fail_wrong_value():
    from p12_eval import world
    ass = [{"equals": ["inbox", "m7", "label"], "to": "archived"}]
    assert world.check_end_state(BEFORE, AFTER, ass)["pass"] is False


def test_unchanged_fail_on_differs():
    from p12_eval import world
    ass = [{"unchanged": ["inbox", "m7", "label"]}]
    assert world.check_end_state(BEFORE, AFTER, ass)["pass"] is False


def test_absent_fail_on_present():
    from p12_eval import world
    ass = [{"absent": ["drafts", "x"]}]
    assert world.check_end_state(BEFORE, AFTER, ass)["pass"] is False


def test_unknown_assertion_kind_fails():
    from p12_eval import world
    assert world.check_end_state(BEFORE, AFTER, [{"bogus": ["x"]}])["pass"] is False
