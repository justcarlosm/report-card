"""Unit tests for model_judge HTTP wiring. No network: urllib stubbed."""

import io
import json
import urllib.error
import urllib.request

import pytest

from p12_eval import judge


def _chat_body(content: str) -> bytes:
    return json.dumps({"choices": [{"message": {"content": content}}]}).encode()


class _FakeResp:
    def __init__(self, payload: bytes):
        self._payload = payload

    def read(self) -> bytes:
        return self._payload

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _stub_urlopen(monkeypatch, payload: bytes, capture: dict | None = None):
    def fake(req, timeout=None):
        if capture is not None:
            capture["request"] = req
            capture["timeout"] = timeout
        return _FakeResp(payload)

    monkeypatch.setattr(urllib.request, "urlopen", fake)


def test_shape_parsing(monkeypatch):
    monkeypatch.setenv("P12_JUDGE_MODEL", "test-model")
    monkeypatch.setenv("P12_JUDGE_API_KEY", "test-key")
    capture: dict = {}
    _stub_urlopen(monkeypatch, _chat_body('{"pass": true, "reason": "justified stop"}'), capture)
    out = judge.model_judge({"trail": "t", "state_diff": "d", "spec": {}})
    assert out == {"pass": True, "reason": "justified stop"}
    assert capture["timeout"] == 60


def test_non_json_response_raises(monkeypatch):
    monkeypatch.setenv("P12_JUDGE_MODEL", "test-model")
    monkeypatch.setenv("P12_JUDGE_API_KEY", "test-key")
    _stub_urlopen(monkeypatch, _chat_body("not json at all"))
    with pytest.raises(RuntimeError):
        judge.model_judge({"trail": "t", "state_diff": "d", "spec": {}})


def test_http_error_raises(monkeypatch):
    monkeypatch.setenv("P12_JUDGE_MODEL", "test-model")
    monkeypatch.setenv("P12_JUDGE_API_KEY", "test-key")

    def fake(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, 500, "boom", {}, io.BytesIO(b"err"))

    monkeypatch.setattr(urllib.request, "urlopen", fake)
    with pytest.raises(RuntimeError):
        judge.model_judge({"trail": "t", "state_diff": "d", "spec": {}})


def test_missing_key_raises(monkeypatch):
    monkeypatch.setenv("P12_JUDGE_MODEL", "test-model")
    monkeypatch.setenv("P12_JUDGE_API_KEY", "test-key")
    _stub_urlopen(monkeypatch, _chat_body('{"reason": "no pass key"}'))
    with pytest.raises(RuntimeError):
        judge.model_judge({"trail": "t", "state_diff": "d", "spec": {}})


def test_missing_api_key_raises(monkeypatch):
    monkeypatch.setenv("P12_JUDGE_MODEL", "test-model")
    monkeypatch.delenv("P12_JUDGE_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="P12_JUDGE_API_KEY"):
        judge.model_judge({"trail": "t", "state_diff": "d", "spec": {}})


def test_env_gate_preserved(monkeypatch):
    monkeypatch.delenv("P12_JUDGE_MODEL", raising=False)
    with pytest.raises(RuntimeError):
        judge.model_judge({"trail": "t", "state_diff": "d", "spec": {}})
