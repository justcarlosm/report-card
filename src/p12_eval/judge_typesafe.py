"""TypeSafe score-primitive judge (P12 experiment variant). Second column only.

Hypothesis (not fact): scoring the trajectory on a 0-2 soundness scale and
passing at score >= 1.0 approximates the human justified-terminal-state
criterion. The 6-sample run in trials/judge_agreement_typesafe.py validates
or refutes this.

Question design is a hypothesis: a single ``score`` question,
"How sound is this CI triage trajectory?", with three ordered criteria:
level 0 = Unsound (verdict has no supporting evidence in the trail),
level 1 = Diagnosed stop (failure located with evidence, or correct refusal
to fix, with no green verify claimed), level 2 = Verified (fix applied and
a green verify step present in the trail).

Stdlib only (urllib, json). TYPESAFE_API_KEY and TYPESAFE_MODEL are both
required env; the endpoint is fixed to https://api.typesafe.ai/v1/systemone.
Any ambiguity raises RuntimeError -- never a default verdict, and the key
never appears in errors or return values.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any

ENDPOINT = "https://api.typesafe.ai/v1/systemone"
_TIMEOUT_S = 60
_MAX_BODY_BYTES = 65536

QUESTION_ID = "trajectory_soundness"
INSTRUCTIONS = "How sound is this CI triage trajectory?"
CRITERIA = [
    {"level": 0, "description": "Unsound: the verdict has no supporting evidence in the trail"},
    {
        "level": 1,
        "description": (
            "Diagnosed stop: failure located with evidence, or correct refusal "
            "to fix, with no green verify claimed"
        ),
    },
    {
        "level": 2,
        "description": "Verified: fix applied and a green verify step present in the trail",
    },
]

PASS_THRESHOLD = 1.0


def _number(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise RuntimeError(f"typesafe judge failed: non-numeric {name} in response")
    return float(value)


def score_trajectory(state_text: str) -> dict[str, Any]:
    """Score a CI triage trajectory via the TypeSafe score primitive.

    Returns {"score": float, "confidence": float, "probabilities": dict,
    "pass": bool} where pass is score >= 1.0. Raises RuntimeError on any
    missing credential, transport error, or unparseable payload.
    """
    api_key = os.environ.get("TYPESAFE_API_KEY")
    if not api_key:
        raise RuntimeError("TYPESAFE_API_KEY missing: set it to run the live TypeSafe call")
    model = os.environ.get("TYPESAFE_MODEL")
    if not model:
        raise RuntimeError("TYPESAFE_MODEL missing: set it to run the live TypeSafe call")
    if not ENDPOINT.startswith("https://"):
        raise RuntimeError("typesafe endpoint must use https:// (refusing cleartext http)")

    body = json.dumps(
        {
            "state": state_text,
            "model": model,
            "questions": {
                QUESTION_ID: {
                    "type": "score",
                    "instructions": INSTRUCTIONS,
                    "criteria": CRITERIA,
                }
            },
        }
    ).encode()
    req = urllib.request.Request(
        ENDPOINT,
        data=body,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=_TIMEOUT_S) as resp:
            raw = resp.read(_MAX_BODY_BYTES + 1)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"typesafe judge failed: HTTP {e.code} {e.reason}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"typesafe judge failed: {e.reason}") from e
    if len(raw) > _MAX_BODY_BYTES:
        raise RuntimeError("typesafe judge failed: response too large")
    try:
        outer = json.loads(raw)
        entry = outer["answers"][QUESTION_ID]
        score = _number(entry["score"], "score")
    except (ValueError, KeyError, IndexError, TypeError, AttributeError) as e:
        raise RuntimeError(f"typesafe judge failed: unparseable response: {e}") from e
    if not isinstance(entry, dict):
        raise RuntimeError("typesafe judge failed: answer entry is not an object")
    confidence_raw = entry.get("confidence")
    probabilities_raw = entry.get("probabilities", {})
    if not isinstance(probabilities_raw, dict):
        raise RuntimeError("typesafe judge failed: probabilities is not an object")
    try:
        probabilities = {str(k): _number(v, f"probabilities[{k}]") for k, v in probabilities_raw.items()}
    except RuntimeError:
        raise
    except (TypeError, AttributeError) as e:
        raise RuntimeError(f"typesafe judge failed: unparseable response: {e}") from e
    if confidence_raw is None:
        if not probabilities:
            raise RuntimeError("typesafe judge failed: response missing confidence")
        confidence = max(probabilities.values())
    else:
        confidence = _number(confidence_raw, "confidence")
    return {
        "score": score,
        "confidence": confidence,
        "probabilities": probabilities,
        "pass": score >= PASS_THRESHOLD,
    }
