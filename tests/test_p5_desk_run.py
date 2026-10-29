"""Tests for trials/p5_desk_run.py (multi-family P5 review desk runner).

Network is fully stubbed: urllib.request.urlopen is monkeypatched, so no
live model calls happen here. Module is loaded from trials/ by path because
trials/ is not on the pytest pythonpath.
"""

import importlib.util
import io
import json
import subprocess
import urllib.request
from pathlib import Path

import pytest

MOD_PATH = Path(__file__).resolve().parents[1] / "trials" / "p5_desk_run.py"


def _load():
    spec = importlib.util.spec_from_file_location("p5_desk_run", MOD_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


desk = _load()

FAKE_KEY = "test-key-not-a-secret"


class _FakeResp:
    def __init__(self, payload: bytes):
        self._buf = io.BytesIO(payload)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self, n=-1):
        return self._buf.read(n)


def _openrouter_payload(role_obj) -> bytes:
    return json.dumps(
        {"choices": [{"message": {"content": json.dumps(role_obj)}}]}
    ).encode()


def _stub_urlopen(monkeypatch, role_obj, captured=None):
    def fake(req, timeout=None):
        if captured is not None:
            captured.append(req)
        return _FakeResp(_openrouter_payload(role_obj))

    monkeypatch.setattr(urllib.request, "urlopen", fake)


def _ok_response(vote="approve", findings=()):
    return {"findings": list(findings), "vote": vote}


def _finding(severity="MEDIUM", file="a.py", lines="1-5"):
    return {
        "severity": severity,
        "file": file,
        "lines": lines,
        "quote": "x = 1",
        "rationale": "test finding",
    }


# --- parsing ---


def test_parse_valid_response_ok():
    out = desk.parse_role_response(json.dumps(_ok_response(findings=[_finding()])))
    assert out["vote"] == "approve"
    assert len(out["findings"]) == 1
    assert out["findings"][0]["severity"] == "MEDIUM"


def test_parse_non_json_raises():
    with pytest.raises(RuntimeError):
        desk.parse_role_response("not json at all {{{")


def test_parse_missing_vote_raises():
    with pytest.raises(RuntimeError):
        desk.parse_role_response(json.dumps({"findings": []}))


def test_parse_bad_vote_raises():
    with pytest.raises(RuntimeError):
        desk.parse_role_response(
            json.dumps(_ok_response(vote="looks-good-to-me"))
        )


def test_parse_bad_severity_raises():
    with pytest.raises(RuntimeError):
        desk.parse_role_response(
            json.dumps(_ok_response(findings=[_finding(severity="URGENT")]))
        )


def test_parse_missing_finding_field_raises():
    bad = {"severity": "HIGH", "file": "a.py"}  # no lines/quote/rationale
    with pytest.raises(RuntimeError):
        desk.parse_role_response(json.dumps(_ok_response(findings=[bad])))


def test_parse_findings_not_list_raises():
    with pytest.raises(RuntimeError):
        desk.parse_role_response(json.dumps({"findings": {}, "vote": "approve"}))


# --- consensus rule (SPEC section 5) ---


def test_consensus_unanimous_approve_ship():
    verdict, dissent = desk.apply_consensus(
        {"reviewer": "approve", "security": "approve", "test_writer": "approve"},
        [],
    )
    assert verdict == "ship"
    assert dissent == []


def test_consensus_two_one_no_critical_ship_with_dissent():
    verdict, dissent = desk.apply_consensus(
        {"reviewer": "approve", "security": "request-changes", "test_writer": "approve"},
        [{"role": "security", "vote": "request-changes", "findings": [_finding()]}],
    )
    assert verdict == "ship"
    assert len(dissent) == 1
    assert dissent[0]["role"] == "security"
    # verbatim: the dissenting findings ride along untouched
    assert dissent[0]["findings"] == [_finding()]


def test_consensus_critical_forces_fix_first_despite_majority_approve():
    verdict, _ = desk.apply_consensus(
        {"reviewer": "approve", "security": "approve", "test_writer": "approve"},
        [{"role": "security", "vote": "approve", "findings": [_finding("CRITICAL")]}],
    )
    assert verdict == "fix-first"


def test_consensus_critical_forces_fix_first_on_split_vote():
    verdict, _ = desk.apply_consensus(
        {"reviewer": "approve", "security": "request-changes", "test_writer": "approve"},
        [{"role": "security", "vote": "request-changes", "findings": [_finding("CRITICAL")]}],
    )
    assert verdict == "fix-first"


def test_consensus_majority_request_changes_fix_first():
    results = [
        {"role": "reviewer", "model": "m", "vote": "request-changes", "findings": []},
        {"role": "security", "model": "m", "vote": "request-changes", "findings": []},
        {"role": "test_writer", "model": "m", "vote": "approve", "findings": []},
    ]
    verdict, dissent = desk.apply_consensus(
        {r["role"]: r["vote"] for r in results},
        results,
    )
    assert verdict == "fix-first"
    assert {d["role"] for d in dissent} == {"reviewer", "security"}


# --- model map ---


def test_resolve_models_defaults():
    assert desk.resolve_models({}) == {
        "reviewer": "openai/gpt-6-luna",
        "security": "deepseek/deepseek-v4.1-flash-1017",
        "test_writer": "google/gemini-3.8-flash",
    }


def test_resolve_models_desk_models_json_override():
    env = {"DESK_MODELS": json.dumps({"security": "x/y"})}
    out = desk.resolve_models(env)
    assert out["security"] == "x/y"
    assert out["reviewer"] == "openai/gpt-6-luna"


def test_resolve_models_per_role_env_override():
    env = {"DESK_MODEL_REVIEWER": "a/b", "DESK_MODEL_TEST_WRITER": "c/d"}
    out = desk.resolve_models(env)
    assert out["reviewer"] == "a/b"
    assert out["test_writer"] == "c/d"
    assert out["security"] == "deepseek/deepseek-v4.1-flash-1017"


def test_resolve_models_bad_json_raises():
    with pytest.raises(RuntimeError):
        desk.resolve_models({"DESK_MODELS": "not-json"})


# --- transport (stubbed) ---


def test_chat_complete_posts_to_openrouter_with_bearer(monkeypatch):
    monkeypatch.setenv("P12_JUDGE_API_KEY", FAKE_KEY)
    captured = []
    _stub_urlopen(monkeypatch, _ok_response(), captured)
    text = desk.chat_complete("some/model", "hello?")
    assert json.loads(text)["vote"] == "approve"
    req = captured[0]
    assert req.full_url.startswith("https://openrouter.ai/api/v1")
    assert req.get_header("Authorization") == f"Bearer {FAKE_KEY}"
    body = json.loads(req.data.decode())
    assert body["model"] == "some/model"


def test_chat_complete_requires_key(monkeypatch):
    monkeypatch.delenv("P12_JUDGE_API_KEY", raising=False)
    with pytest.raises(RuntimeError):
        desk.chat_complete("some/model", "hi")


def test_chat_complete_error_hides_key(monkeypatch):
    monkeypatch.setenv("P12_JUDGE_API_KEY", FAKE_KEY)

    def boom(req, timeout=None):
        raise urllib.error.URLError("connection down")

    monkeypatch.setattr(urllib.request, "urlopen", boom)
    with pytest.raises(RuntimeError) as ei:
        desk.chat_complete("some/model", "hi")
    assert FAKE_KEY not in str(ei.value)


def test_run_role_end_to_end_stubbed(monkeypatch):
    monkeypatch.setenv("P12_JUDGE_API_KEY", FAKE_KEY)
    _stub_urlopen(
        monkeypatch, _ok_response(vote="request-changes", findings=[_finding("HIGH")])
    )
    out = desk.run_role("security", "deepseek/deepseek-v4.1-flash-1017", "diff text")
    assert out["role"] == "security"
    assert out["vote"] == "request-changes"
    assert out["findings"][0]["severity"] == "HIGH"
    assert out["latency_s"] >= 0


# --- report shape ---


def _fixture_run():
    roles = [
        {
            "role": "reviewer",
            "model": "openai/gpt-6-luna",
            "vote": "approve",
            "findings": [],
            "latency_s": 1.0,
        },
        {
            "role": "security",
            "model": "deepseek/deepseek-v4.1-flash-1017",
            "vote": "request-changes",
            "findings": [_finding("HIGH", "b.py", "10-12")],
            "latency_s": 2.0,
        },
        {
            "role": "test_writer",
            "model": "google/gemini-3.8-flash",
            "vote": "approve",
            "findings": [],
            "latency_s": 1.5,
        },
    ]
    return {
        "repo": "/home/cmr/dev/DeepHaul",
        "base": "main",
        "head": "docs/ci-section",
        "date": "20261028",
        "models": {r["role"]: r["model"] for r in roles},
        "roles": roles,
        "merged": [
            {
                "file": "b.py",
                "lines": "10-12",
                "raised_by": ["security"],
                "finding": _finding("HIGH", "b.py", "10-12"),
            }
        ],
        "verdict": "ship",
        "dissent": [
            {
                "role": "security",
                "model": "deepseek/deepseek-v4.1-flash-1017",
                "vote": "request-changes",
                "findings": [_finding("HIGH", "b.py", "10-12")],
            }
        ],
    }


def test_report_shape_smoke():
    report = desk.build_report(_fixture_run())
    for section in (
        "## Votes",
        "## Reconcile",
        "## Verdict: SHIP",
        "## Caveats",
        "## Cost / latency",
    ):
        assert section in report, f"missing section: {section}"
    # dissent preserved verbatim
    assert "request-changes" in report
    assert "deepseek/deepseek-v4.1-flash-1017" in report
    assert "b.py" in report


def test_summary_has_no_secrets(monkeypatch, capsys):
    monkeypatch.setenv("P12_JUDGE_API_KEY", FAKE_KEY)
    run = _fixture_run()
    desk.print_summary(run, report_path="/tmp/x.md")
    out = capsys.readouterr().out
    summary = json.loads(out)
    assert summary["verdict"] == "ship"
    assert summary["votes"]["security"] == "request-changes"
    assert summary["findings_count"] == {
        "reviewer": 0,
        "security": 1,
        "test_writer": 0,
    }
    assert FAKE_KEY not in out
    assert "P12_JUDGE_API_KEY" not in out


# --- diff fail-closed ---


def _git(repo: Path, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def test_get_diff_fail_closed_on_empty(tmp_path):
    repo = tmp_path / "r"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "--allow-empty", "-m", "x")
    with pytest.raises(RuntimeError):
        desk.get_diff(str(repo), "HEAD", "HEAD")


def test_get_diff_returns_text_on_real_change(tmp_path):
    repo = tmp_path / "r"
    repo.mkdir()
    _git(repo, "init")
    (repo / "f.txt").write_text("one\n")
    _git(repo, "add", ".")
    _git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-m", "one")
    (repo / "f.txt").write_text("two\n")
    _git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-am", "two")
    diff, commits = desk.get_diff(str(repo), "HEAD~1", "HEAD")
    assert "two" in diff
    assert "two" in commits


# --- read deadline + progress (hung keyed run) ---


def test_chat_complete_slow_drip_read_deadline(monkeypatch):
    """A body that drips forever must fail loudly, not hang."""
    import time as _time

    monkeypatch.setenv("P12_JUDGE_API_KEY", FAKE_KEY)
    monkeypatch.setattr(desk, "_READ_DEADLINE_S", 0.2, raising=False)

    class _SlowDripResp:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self, n=-1):
            # models the stuck ssl recv: drips, never finishes
            _time.sleep(60)
            return b"x" * (n if n and n > 0 else 1)

    monkeypatch.setattr(
        urllib.request, "urlopen", lambda req, timeout=None: _SlowDripResp()
    )
    with pytest.raises(RuntimeError, match="timed out"):
        desk.chat_complete("some/model", "hi")


def test_run_role_progress_to_stderr_stdout_clean(monkeypatch, capsys):
    monkeypatch.setenv("P12_JUDGE_API_KEY", FAKE_KEY)
    _stub_urlopen(monkeypatch, _ok_response())
    out = desk.run_role("reviewer", "openai/gpt-6-luna", "diff text")
    assert out["role"] == "reviewer"
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "reviewer" in captured.err
    assert "openai/gpt-6-luna" in captured.err
