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
    assert len(traj.steps) >= 1
    assert traj.breakage_class == "infra"


def test_ruff_snippet_classifies_lint():
    from p12_eval.harvest_deephaul import classify_step

    snippet = "gateway/config.py:389:5: F821 Undefined name `BasePlatformAdapter`\n"
    assert classify_step("Run uv run ruff check .", snippet, 1) == "lint"
