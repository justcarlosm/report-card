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

    def read(self, n: int = -1) -> bytes:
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


def _env(monkeypatch, base=None):
    monkeypatch.setenv("P12_JUDGE_MODEL", "test-model")
    monkeypatch.setenv("P12_JUDGE_API_KEY", "test-key")
    if base is not None:
        monkeypatch.setenv("P12_JUDGE_BASE_URL", base)
    else:
        monkeypatch.delenv("P12_JUDGE_BASE_URL", raising=False)


def test_request_url_default(monkeypatch):
    _env(monkeypatch)
    capture: dict = {}
    _stub_urlopen(monkeypatch, _chat_body('{"pass": true, "reason": "ok"}'), capture)
    judge.model_judge({"trail": "t", "state_diff": "d", "spec": {}})
    assert capture["request"].full_url == "https://api.openai.com/v1/chat/completions"


def test_request_url_override(monkeypatch):
    _env(monkeypatch, base="https://proxy.example.com/v1/")
    capture: dict = {}
    _stub_urlopen(monkeypatch, _chat_body('{"pass": true, "reason": "ok"}'), capture)
    judge.model_judge({"trail": "t", "state_diff": "d", "spec": {}})
    assert capture["request"].full_url == "https://proxy.example.com/v1/chat/completions"


def test_auth_header(monkeypatch):
    _env(monkeypatch)
    capture: dict = {}
    _stub_urlopen(monkeypatch, _chat_body('{"pass": true, "reason": "ok"}'), capture)
    judge.model_judge({"trail": "t", "state_diff": "d", "spec": {}})
    assert capture["request"].get_header("Authorization") == "Bearer test-key"


def test_request_body_shape(monkeypatch):
    _env(monkeypatch)
    capture: dict = {}
    _stub_urlopen(monkeypatch, _chat_body('{"pass": true, "reason": "ok"}'), capture)
    judge.model_judge({"trail": "t", "state_diff": "d", "spec": {"k": 1}})
    body = json.loads(capture["request"].data)
    assert body["model"] == "test-model"
    assert body["messages"][0]["role"] == "user"
    content = body["messages"][0]["content"]
    assert "t" in content and "d" in content and '"k": 1' in content


def test_urlerror_raises(monkeypatch):
    _env(monkeypatch)

    def fake(req, timeout=None):
        raise urllib.error.URLError("dns boom")

    monkeypatch.setattr(urllib.request, "urlopen", fake)
    with pytest.raises(RuntimeError):
        judge.model_judge({"trail": "t", "state_diff": "d", "spec": {}})


def test_missing_reason_raises(monkeypatch):
    _env(monkeypatch)
    _stub_urlopen(monkeypatch, _chat_body('{"pass": true}'))
    with pytest.raises(RuntimeError):
        judge.model_judge({"trail": "t", "state_diff": "d", "spec": {}})


def test_empty_reason_raises(monkeypatch):
    _env(monkeypatch)
    _stub_urlopen(monkeypatch, _chat_body('{"pass": true, "reason": "  "}'))
    with pytest.raises(RuntimeError):
        judge.model_judge({"trail": "t", "state_diff": "d", "spec": {}})


def test_non_bool_pass_raises(monkeypatch):
    _env(monkeypatch)
    _stub_urlopen(monkeypatch, _chat_body('{"pass": "yes", "reason": "x"}'))
    with pytest.raises(RuntimeError):
        judge.model_judge({"trail": "t", "state_diff": "d", "spec": {}})


def test_missing_choices_raises(monkeypatch):
    _env(monkeypatch)
    _stub_urlopen(monkeypatch, json.dumps({"oops": 1}).encode())
    with pytest.raises(RuntimeError):
        judge.model_judge({"trail": "t", "state_diff": "d", "spec": {}})


def test_oversize_body_raises(monkeypatch):
    _env(monkeypatch)
    big = _chat_body(json.dumps({"pass": True, "reason": "x" * 70000}))
    assert len(big) > 65536
    _stub_urlopen(monkeypatch, big)
    with pytest.raises(RuntimeError, match="too large"):
        judge.model_judge({"trail": "t", "state_diff": "d", "spec": {}})


def test_http_base_url_raises(monkeypatch):
    _env(monkeypatch, base="http://proxy.example.com/v1")
    _stub_urlopen(monkeypatch, _chat_body('{"pass": true, "reason": "ok"}'))
    with pytest.raises(RuntimeError, match="https"):
        judge.model_judge({"trail": "t", "state_diff": "d", "spec": {}})
