"""Tests for the DeepHaul harvest adapter (P12 Trajectory from a GH Actions log)."""

from __future__ import annotations

from pathlib import Path

FIXTURE = Path(__file__).resolve().parents[1] / "trials" / "fixtures" / "deephaul-40771772348.log"

REPO = "justcarlosm/deephaul"
RUN_ID = 40771772348


def _load_fixture() -> str:
    return FIXTURE.read_text(encoding="utf-8", errors="replace")


def test_fixture_parses_to_failed_trajectory():
    from p12_eval.harvest_deephaul import harvest_run

    traj = harvest_run(_load_fixture(), repo=REPO, run_id=RUN_ID)
    assert traj.input["repo"] == REPO
    assert traj.input["run_id"] == RUN_ID
    assert traj.outcome["verdict"] == "fail"
    assert len(traj.steps) == 1
    assert traj.steps[0]["name"] == "uv run pytest -q"
    assert traj.steps[0]["exit_code"] == 2
    assert traj.steps[0]["log_tail"].strip()
    assert traj.breakage_class == "infra"


def test_empty_and_garbage_input_never_crash():
    """Pin fail-by-default: empty/garbage input yields fail with zero steps."""
    from p12_eval.harvest_deephaul import harvest_run

    for log_text in ("", "hello\nworld\n"):
        traj = harvest_run(log_text, repo=REPO, run_id=RUN_ID)
        assert traj.outcome["verdict"] == "fail"
        assert traj.steps == []


def test_ruff_snippet_classifies_lint():
    from p12_eval.harvest_deephaul import classify_step

    snippet = "gateway/config.py:389:5: F821 Undefined name `BasePlatformAdapter`\n"
    assert classify_step("Run uv run ruff check .", snippet, 1) == "lint"


def test_pytest_step_mentioning_fcode_is_not_lint():
    """Pin fix: bare F-code in a non-ruff step must not shadow test-failure."""
    from p12_eval.harvest_deephaul import classify_step

    log = "gateway/config.py:389:5: F821 Undefined name `BasePlatformAdapter`\nFAILED tests/test_x.py::test_y - assert 1 == 2\n"
    assert classify_step("Run uv run pytest -q", log, 1) == "test-failure"


def test_ruff_invocation_in_log_classifies_lint():
    """Pin fix: ruff invoked in the log still counts as lint without ruff in the name."""
    from p12_eval.harvest_deephaul import classify_step

    log = "$ uv run ruff check .\ngateway/config.py:389:5: F821 Undefined name\nAll checks failed\n"
    assert classify_step("Run lint", log, 1) == "lint"


def test_fallback_exit_code_scoped_to_step_blob():
    """Pin fix: fallback must not attach another step's exit code."""
    from p12_eval.harvest_deephaul import harvest_run

    log = "\n".join(
        [
            "test\tRun something else\t2026-10-28T21:25:20Z Process completed with exit code 7.",
            "test\tRun uv run pytest -q\t2026-10-28T21:25:15Z some pytest output",
            "test\tRun uv run pytest -q\t2026-10-28T21:25:16Z more pytest output",
        ]
    )
    traj = harvest_run(log, repo=REPO, run_id=RUN_ID)
    assert len(traj.steps) == 1
    assert traj.steps[0]["exit_code"] is None


def test_signal_comes_from_stored_tail_when_summary_scrolls_by():
    """Pin contract: signal is a verbatim substring of the stored tail, even
    when the error-count summary scrolled above the tail window."""
    from p12_eval.evaluate import evaluate
    from p12_eval.harvest_deephaul import harvest_run

    head = "test\tRun uv run pytest -q\t2026-10-28T21:25:19Z !!!!!!!!!!!!!!! Interrupted: 33 errors during collection !!!!!!!!!!!!!!!"
    filler = [f"test\tRun uv run pytest -q\t2026-10-28T21:25:19Z filler output line {i}" for i in range(250)]
    tail = "test\tRun uv run pytest -q\t2026-10-28T21:25:20Z ##[error]Process completed with exit code 2."
    traj = harvest_run("\n".join([head, *filler, tail]), repo=REPO, run_id=RUN_ID)
    assert traj.outcome["signal"] in traj.steps[0]["log_tail"]
    assert evaluate(traj)["pass"] is True


def test_multiword_job_name_step_is_found():
    """Pin fix: job names with spaces (e.g. 'build / test') must still parse."""
    from p12_eval.harvest_deephaul import _failed_steps

    log = "\n".join(
        [
            "build / test\tRun uv run pytest -q\t2026-10-28T21:25:15Z some output",
            "build / test\tRun uv run pytest -q\t2026-10-28T21:25:20Z ##[error]Process completed with exit code 1.",
        ]
    )
    failed = _failed_steps(log)
    assert len(failed) == 1
    assert failed[0][0] == "uv run pytest -q"
    assert failed[0][2] == 1


def test_harvested_fixture_evaluates_green():
    """Contract: goldens are green at harvest — signal is a verbatim tail substring."""
    from p12_eval.evaluate import evaluate
    from p12_eval.harvest_deephaul import harvest_run

    traj = harvest_run(_load_fixture(), repo=REPO, run_id=RUN_ID)
    assert traj.outcome["signal"] in traj.steps[0]["log_tail"]
    assert evaluate(traj)["pass"] is True
