"""Failure classification: PASS / REGRESSION / STALE / FLAKE / NEW."""

from __future__ import annotations


def classify(eval_pass: bool, golden_modified: bool, code_modified: bool, known_flake: bool) -> str:
    if eval_pass:
        return "PASS"
    if known_flake:
        return "FLAKE"
    if golden_modified and not code_modified:
        return "STALE"
    if code_modified:
        return "REGRESSION"
    return "NEW"
