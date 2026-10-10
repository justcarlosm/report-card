def test_collect_evidence_shape():
    from p12_eval import evidence
    ev = evidence.collect(checkout="/tmp/x", readonly=True, grader_version="evaluate-v0")
    assert ev["readonly"] is True
    assert ev["grader_version"] == "evaluate-v0"
    assert "sha" in ev


def test_resolve_sha_on_real_repo():
    from p12_eval import evidence
    ev = evidence.collect(checkout="/home/cmr/dev/ai-eng/p12-eval", readonly=True)
    assert ev["sha"] != "unknown" and len(ev["sha"]) == 40
    assert ev["grader_version"] == "evaluate-v0"
