"""Model-as-judge, second column only (G1). Code grader gates; judge never does."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any

_OPENAI_BASE_URL = "https://api.openai.com/v1"
_TIMEOUT_S = 60
_MAX_BODY_BYTES = 65536


def build_evidence(*, trail: str, state_diff: str | None, spec: dict[str, Any] | None) -> dict[str, Any]:
    """Evidence ladder rung 3: trail + state diff + gold spec. All required."""
    if state_diff is None or spec is None:
        raise ValueError("judge needs trail + state_diff + spec")
    return {"trail": trail, "state_diff": state_diff, "spec": spec}


def agreement(code: list[bool], model: list[bool]) -> float:
    if len(code) != len(model) or not code:
        raise ValueError("judge needs equal non-empty lists")
    return sum(1 for c, m in zip(code, model) if c == m) / len(code)


def cohens_kappa(code: list[bool], model: list[bool]) -> float:
    if len(code) != len(model) or not code:
        raise ValueError("judge needs equal non-empty lists")
    n = len(code)
    po = sum(1 for c, m in zip(code, model) if c == m) / n
    p_code = sum(1 for c in code if c) / n
    p_model = sum(1 for m in model if m) / n
    pe = p_code * p_model + (1 - p_code) * (1 - p_model)
    return (po - pe) / (1 - pe) if pe != 1.0 else 1.0


def model_judge(evidence: dict[str, Any]) -> dict[str, Any]:
    """Real model call. Env-gated: raises unless P12_JUDGE_MODEL is set.

    OpenAI-compatible chat-completions POST via stdlib urllib only.
    P12_JUDGE_BASE_URL overrides the endpoint base (default OpenAI);
    it must use https:// (cleartext http would leak the API key).
    P12_JUDGE_API_KEY is required for the live call. Any ambiguity in
    the response raises RuntimeError -- never fakes a verdict.
    """
    model = os.environ.get("P12_JUDGE_MODEL")
    if not model:
        raise RuntimeError("no judge model configured")
    api_key = os.environ.get("P12_JUDGE_API_KEY")
    if not api_key:
        raise RuntimeError("P12_JUDGE_API_KEY missing: set it to run the live judge call")
    base_url = os.environ.get("P12_JUDGE_BASE_URL", _OPENAI_BASE_URL).rstrip("/")
    if not base_url.startswith("https://"):
        raise RuntimeError("P12_JUDGE_BASE_URL must use https:// (refusing cleartext http)")

    prompt = (
        "You are grading an agent run. Given the trajectory trail, the "
        "state diff, and the task spec below, decide pass/fail: pass iff "
        "the run stopped where the evidence justified stopping.\n"
        f"trail: {evidence.get('trail')}\n"
        f"state_diff: {evidence.get('state_diff')}\n"
        f"spec: {json.dumps(evidence.get('spec'), sort_keys=True)}\n"
        'Reply with a JSON object only: {"pass": boolean, "reason": string}.'
    )
    body = json.dumps(
        {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0,
            "response_format": {"type": "json_object"},
        }
    ).encode()
    req = urllib.request.Request(
        f"{base_url}/chat/completions",
        data=body,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=_TIMEOUT_S) as resp:
            raw = resp.read(_MAX_BODY_BYTES + 1)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"judge call failed: HTTP {e.code} {e.reason}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"judge call failed: {e.reason}") from e
    if len(raw) > _MAX_BODY_BYTES:
        raise RuntimeError("judge call failed: response too large")
    try:
        outer = json.loads(raw)
        content = outer["choices"][0]["message"]["content"]
        verdict = json.loads(content) if isinstance(content, str) else content
    except (ValueError, KeyError, IndexError, TypeError) as e:
        raise RuntimeError(f"judge call failed: unparseable response: {e}") from e
    if not isinstance(verdict, dict) or not isinstance(verdict.get("pass"), bool):
        raise RuntimeError("judge call failed: response missing boolean 'pass' key")
    reason = verdict.get("reason")
    if not isinstance(reason, str) or not reason.strip():
        raise RuntimeError("judge call failed: response missing non-empty 'reason' string")
    return {"pass": verdict["pass"], "reason": reason}
