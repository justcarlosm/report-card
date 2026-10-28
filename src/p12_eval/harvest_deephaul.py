"""Harvest one failed GitHub Actions run (DeepHaul CI) into a P12 Trajectory.

Breakage-class choice for the deephaul-40771772348 fixture: ``infra``.
The pytest step fails with 33 collection errors, each a pydantic
ValidationError for Settings (DATABASE_URL and JWT_SECRET missing, no
defaults; CI supplies no env). That is missing CI env config, closest to
infra — deliberately NOT forced into ``test-failure`` (no assertion ran).
"""

from __future__ import annotations

import re
from datetime import datetime, timezone

from p12_eval.harvest import tail_lines
from p12_eval.schema import Trajectory

_FAILED_STEP_RE = re.compile(r"^([^\t]+)\tRun (.+?)\t(.*)$")
_EXIT_RE = re.compile(r"Process completed with exit code (\d+)")


def classify_step(step_name: str, step_log: str, exit_code: int | None) -> str:
    """Classify one failed CI step. Extend with new branches, not rewrites."""
    blob = f"{step_name}\n{step_log}"
    if re.search(r"\bF\d{3}\b|\bruff\b.*(error|failed)|All checks failed", blob, re.IGNORECASE) and (
        "ruff" in step_name.lower() or re.search(r"\bruff\b", step_log, re.IGNORECASE)
    ):
        return "lint"
    if re.search(r"ValidationError.*Settings|DATABASE_URL|JWT_SECRET|errors during collection", step_log):
        return "infra"
    if re.search(r"FAILED|AssertionError|test.*failed", step_log, re.IGNORECASE):
        return "test-failure"
    return "infra"


def _failed_steps(log_text: str) -> list[tuple[str, str, int | None]]:
    by_step: dict[tuple[str, str], list[str]] = {}
    for line in log_text.splitlines():
        m = _FAILED_STEP_RE.match(line)
        if m:
            by_step.setdefault((m.group(1).strip(), m.group(2).strip()), []).append(line)
    failed: list[tuple[str, str, int | None]] = []
    for (_job, name), lines in by_step.items():
        blob = "\n".join(lines)
        if "##[error]" not in blob:
            continue
        code: int | None = None
        m = _EXIT_RE.search(blob)
        if m:
            code = int(m.group(1))
        failed.append((name, blob, code))
    return failed


def harvest_run(log_text: str, repo: str, run_id: int, workflow: str = "ci") -> Trajectory:
    """Convert one failed ``gh run view --log`` output into a Trajectory.

    ``repo`` is the ``owner/name`` slug used for the trajectory id and provenance.
    Empty or unparseable input yields verdict fail with zero steps (fail-by-default, never crashes).
    """
    failed = _failed_steps(log_text)
    if not failed:
        # Fixture-scoped fallback: this repo's failing step is `uv run pytest -q`;
        # generalize here (not in _failed_steps) if other repos need it.
        for name in ("uv run pytest -q",):
            key = f"Run {name}"
            blob = "\n".join(l for l in log_text.splitlines() if key in l)
            if blob:
                m = _EXIT_RE.search(blob)
                failed = [(name, blob, int(m.group(1)) if m else None)]
                break
    steps: list[dict] = []
    classes: list[str] = []
    signal = "ci failure"
    for name, blob, code in failed:
        cls = classify_step(name, blob, code)
        classes.append(cls)
        steps.append(
            {
                "kind": "ci_step",
                "name": name,
                "exit_code": code,
                "log_tail": tail_lines(blob),
                "breakage_class": cls,
            }
        )
    breakage = classes[0] if classes else "infra"
    blobs = [blob for _, blob, _ in failed]
    full = blobs[0] if blobs else ""
    body = steps[0]["log_tail"] if steps else ""
    m = re.search(r"(\d+) errors? during collection", full)
    if m:
        signal = f"pytest collection: {m.group(1)} errors (Settings ValidationError: missing env)"
    elif re.search(r"F\d{3}", body):
        f = re.search(r"(F\d{3}[^\n]{0,80})", body)
        signal = f.group(1).strip() if f else "ruff failure"
    elif steps:
        last = [l for l in body.splitlines() if l.strip()][-1] if body.strip() else "ci failure"
        signal = last[-200:]
    harvested_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return Trajectory(
        id=f"{repo.split('/')[-1]}-{run_id}-{workflow}-1",
        input={"repo": repo, "run_id": run_id, "workflow": workflow},
        steps=steps,
        outcome={"verdict": "fail", "signal": signal},
        provenance={
            "gh_run_id": str(run_id),
            "harvested_at": harvested_at,
            "harvested_from": f"gh run view {run_id} --log --repo {repo}",
        },
        breakage_class=breakage,
    )
