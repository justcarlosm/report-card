def test_collect_evidence_shape():
    from p12_eval import evidence
    ev = evidence.collect(checkout="/tmp/x", readonly=True, grader_version="evaluate-v0")
    assert ev["readonly"] is True
    assert ev["grader_version"] == "evaluate-v0"
    assert "sha" in ev
