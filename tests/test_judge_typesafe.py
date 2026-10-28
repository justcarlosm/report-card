"""Unit tests for the TypeSafe score-primitive judge. No network: urllib stubbed."""

import io
import json
import urllib.error
import urllib.request

import pytest

from p12_eval import judge_typesafe


def _answers_body(score=None, confidence=0.9, probabilities=None, raw_entry=None):
    entry = (
        raw_entry
        if raw_entry is not None
        else {
            "score": score,
            "confidence": confidence,
            "probabilities": (
                probabilities if probabilities is not None else {"0": 0.1, "1": 0.2, "2": 0.7}
            ),
        }
    )
    return json.dumps({"answers": {"trajectory_soundness": entry}}).encode()


class _FakeResp:
    def __init__(self, payload: bytes):
        self._payload = payload

    def read(self, n: int = -1) -> bytes:
        return self._payload

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _env(monkeypatch):
    monkeypatch.setenv("TYPESAFE_API_KEY", "test-key")
    monkeypatch.setenv("TYPESAFE_MODEL", "test-model")


def _stub(monkeypatch, payload: bytes, capture: dict | None = None):
    def fake(req, timeout=None):
        if capture is not None:
            capture["request"] = req
            capture["timeout"] = timeout
        return _FakeResp(payload)

    monkeypatch.setattr(urllib.request, "urlopen", fake)


def test_shape_parsing(monkeypatch):
    _env(monkeypatch)
    capture: dict = {}
    _stub(monkeypatch, _answers_body(score=1.7, confidence=0.8), capture)
    out = judge_typesafe.score_trajectory("some state")
    assert out["score"] == pytest.approx(1.7)
    assert out["confidence"] == pytest.approx(0.8)
    assert out["probabilities"] == {"0": 0.1, "1": 0.2, "2": 0.7}
    assert out["pass"] is True
    assert capture["timeout"] == 60
    assert capture["request"].full_url == "https://api.typesafe.ai/v1/systemone"


def test_request_body_shape(monkeypatch):
    _env(monkeypatch)
    capture: dict = {}
    _stub(monkeypatch, _answers_body(score=1.0), capture)
    judge_typesafe.score_trajectory("state-text")
    body = json.loads(capture["request"].data)
    assert body["state"] == "state-text"
    assert body["model"] == "test-model"
    q = body["questions"]["trajectory_soundness"]
    assert q["type"] == "score"
    assert q["instructions"] == "How sound is this CI triage trajectory?"
    assert [c["level"] for c in q["criteria"]] == [0, 1, 2]
    assert "no supporting evidence" in q["criteria"][0]["description"]
    assert "green verify" in q["criteria"][2]["description"]


def test_auth_header_has_no_leak(monkeypatch):
    _env(monkeypatch)
    capture: dict = {}
    _stub(monkeypatch, _answers_body(score=1.0), capture)
    judge_typesafe.score_trajectory("s")
    assert capture["request"].get_header("Authorization") == "Bearer test-key"


def test_missing_key_raises(monkeypatch):
    monkeypatch.delenv("TYPESAFE_API_KEY", raising=False)
    monkeypatch.setenv("TYPESAFE_MODEL", "test-model")
    with pytest.raises(RuntimeError, match="TYPESAFE_API_KEY"):
        judge_typesafe.score_trajectory("s")


def test_missing_model_raises(monkeypatch):
    monkeypatch.setenv("TYPESAFE_API_KEY", "test-key")
    monkeypatch.delenv("TYPESAFE_MODEL", raising=False)
    with pytest.raises(RuntimeError, match="TYPESAFE_MODEL"):
        judge_typesafe.score_trajectory("s")


def test_http_error_raises(monkeypatch):
    _env(monkeypatch)

    def fake(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, 500, "boom", {}, io.BytesIO(b"err"))

    monkeypatch.setattr(urllib.request, "urlopen", fake)
    with pytest.raises(RuntimeError):
        judge_typesafe.score_trajectory("s")


def test_non_https_rejected(monkeypatch):
    _env(monkeypatch)
    monkeypatch.setattr(judge_typesafe, "ENDPOINT", "http://api.typesafe.ai/v1/systemone")
    _stub(monkeypatch, _answers_body(score=1.0))
    with pytest.raises(RuntimeError, match="https"):
        judge_typesafe.score_trajectory("s")


def test_bad_payload_missing_answers_raises(monkeypatch):
    _env(monkeypatch)
    _stub(monkeypatch, json.dumps({"oops": 1}).encode())
    with pytest.raises(RuntimeError):
        judge_typesafe.score_trajectory("s")


def test_bad_payload_missing_entry_raises(monkeypatch):
    _env(monkeypatch)
    _stub(monkeypatch, json.dumps({"answers": {}}).encode())
    with pytest.raises(RuntimeError):
        judge_typesafe.score_trajectory("s")


def test_bad_payload_non_numeric_score_raises(monkeypatch):
    _env(monkeypatch)
    _stub(monkeypatch, _answers_body(raw_entry={"score": "high", "confidence": 0.9}))
    with pytest.raises(RuntimeError):
        judge_typesafe.score_trajectory("s")


def test_bad_payload_missing_score_raises(monkeypatch):
    _env(monkeypatch)
    _stub(monkeypatch, _answers_body(raw_entry={"confidence": 0.9}))
    with pytest.raises(RuntimeError):
        judge_typesafe.score_trajectory("s")


def test_threshold_mapping(monkeypatch):
    _env(monkeypatch)
    for score, expected in [(0.4, False), (1.0, True), (2.0, True)]:
        _stub(monkeypatch, _answers_body(score=score))
        out = judge_typesafe.score_trajectory("s")
        assert out["pass"] is expected, f"score={score}"
