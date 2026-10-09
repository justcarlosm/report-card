import pytest

from p12_eval.loader import GoldenError, load_goldens


def test_loader_rejects_bad_line_with_location(tmp_path):
    p = tmp_path / "bad.jsonl"
    p.write_text(
        '{"id": "ok", "input": {}, "steps": [], "outcome": {}, "provenance": {}}\nnot json\n'
    )
    with pytest.raises(GoldenError) as e:
        load_goldens(str(p))
    assert "line 2" in str(e.value)


def test_loader_loads_valid_file(tmp_path):
    p = tmp_path / "good.jsonl"
    p.write_text(
        '{"id": "a", "input": {}, "steps": [], "outcome": {}, "provenance": {}}\n'
        '\n'
        '{"id": "b", "input": {}, "steps": [], "outcome": {}, "provenance": {}}\n'
    )
    goldens = load_goldens(str(p))
    assert [g.id for g in goldens] == ["a", "b"]
