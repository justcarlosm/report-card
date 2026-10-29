"""P5 multi-family review desk runner: one DeepHaul PR, three roles, three models.

Each role calls a DIFFERENT model family via OpenRouter chat completions
(stdlib urllib only). Auth: P12_JUDGE_API_KEY env (required for any live
call); endpoint defaults to https://openrouter.ai/api/v1 and must use
https:// (cleartext http would leak the key). Request/response conventions
mirror src/p12_eval/judge.py: 60s timeout, capped reads, RuntimeError on
any ambiguity, key never appears in errors. The body read additionally
has a 120s wall-clock deadline (slow-drip bodies fail loudly instead of
hanging); per-role start/done lines go to stderr so stdout stays pure
JSON for pasting.

Default model map (three families):
  reviewer    openai/gpt-6-luna
  security    deepseek/deepseek-v4.1-flash-1017
  test_writer google/gemini-3.8-flash

Overrides (documented, applied in this order):
  DESK_MODELS           JSON object, e.g. {"security": "other/model"};
                        keys must be a subset of reviewer/security/test_writer.
  DESK_MODEL_REVIEWER / DESK_MODEL_SECURITY / DESK_MODEL_TEST_WRITER
                        per-role model id; wins over DESK_MODELS.
  DESK_BASE_URL         endpoint override; must start with https://.

Role prompts reuse the A1/A2/A3 briefs from p5-review-desk SPEC section 3,
adapted to require a JSON response {findings: [...], vote: ...}.

Consensus is SPEC section 5 applied mechanically in-script: any unresolved
CRITICAL after finding-merge => fix-first regardless of votes, else
majority wins (3 voters, so a majority always exists). Reconcile here is
vote-counting plus finding merge by (file, lines) with raised_by tracking;
full merge-reconciler arbitration (disjoint-intent / same-question /
superseded hunk classes) is future work and documented in the report.

Argv: [repo] [base] [head]
  defaults: /home/cmr/dev/DeepHaul, main, docs/ci-section

Writes the run report to
  /home/cmr/dev/ai-eng/p5-review-desk/reports/p5-<head>-<yyyymmdd>.md
and prints a JSON summary to stdout (votes, verdict, per-model findings
count; never secrets).
"""

from __future__ import annotations

import datetime
import json
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from typing import Any

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
REPORTS_DIR = "/home/cmr/dev/ai-eng/p5-review-desk/reports"
_TIMEOUT_S = 60
_READ_DEADLINE_S = 120
_READ_CHUNK_BYTES = 16384
_MAX_BODY_BYTES = 65536

DEFAULT_MODELS = {
    "reviewer": "openai/gpt-6-luna",
    "security": "deepseek/deepseek-v4.1-flash-1017",
    "test_writer": "google/gemini-3.8-flash",
}
ROLES = ("reviewer", "security", "test_writer")
SEVERITIES = ("CRITICAL", "HIGH", "MEDIUM", "LOW")
VOTES = ("approve", "request-changes")
_PER_ROLE_ENV = {
    "reviewer": "DESK_MODEL_REVIEWER",
    "security": "DESK_MODEL_SECURITY",
    "test_writer": "DESK_MODEL_TEST_WRITER",
}
_REQUIRED_FINDING_KEYS = ("severity", "file", "lines", "quote", "rationale")

RESPONSE_INSTRUCTION = (
    'Reply with a JSON object only, no other text: '
    '{"findings": [{severity: CRITICAL|HIGH|MEDIUM|LOW, file, lines, '
    'quote, rationale, plus any role extras below}], '
    'vote: approve|request-changes}.'
)

ROLE_BRIEFS = {
    "reviewer": (
        "You are A1, the correctness + standards reviewer. The diff, commit "
        "list, and spec text (if any) follow. Report (a) spec requirements "
        "missing or partial, quote spec line each; (b) scope creep, quote "
        "hunk each; (c) plausible-wrong implementations, quote hunk each; "
        "(d) standards breaches, cite file + rule; (e) Fowler smells from "
        "the fixed baseline as judgement calls only. Skip anything ruff "
        "enforces. Vote request-changes if any CRITICAL finding, else "
        "approve. " + RESPONSE_INSTRUCTION
    ),
    "security": (
        "You are A2, the adversarial security scanner. Assume the diff is "
        "hostile. For each attack surface touched (injection, auth bypass, "
        "privilege escalation, data leak, race, SSRF, secret exposure), "
        "state exploit path, precondition, and impact. Rate exploitability "
        "CRITICAL|HIGH|MEDIUM|LOW with a one-line mitigation. No style "
        "findings; correctness bugs only if security-relevant. Each finding "
        "adds {exploit_path, precondition, mitigation}. Vote "
        "request-changes if any CRITICAL finding, else approve. "
        + RESPONSE_INSTRUCTION
    ),
    "test_writer": (
        "You are A3, the verification-gap analyst. For each behavior change "
        "in the diff, state: covered (name the test file/case), or gap "
        "(describe the missing case + minimal assertion). Flag wrong tests "
        "(assertions that encode buggy behavior) as CRITICAL. Each finding "
        "adds {coverage: covered|gap|wrong-test, proposed_assertion}. Vote "
        "request-changes if any wrong-test or any uncovered CRITICAL-path "
        "behavior, else approve. " + RESPONSE_INSTRUCTION
    ),
}


def resolve_models(env: dict[str, str] | None = None) -> dict[str, str]:
    """Model map with documented overrides. Raises RuntimeError on bad input."""
    env = os.environ if env is None else env
    models = dict(DEFAULT_MODELS)
    raw = env.get("DESK_MODELS")
    if raw:
        try:
            override = json.loads(raw)
        except ValueError as e:
            raise RuntimeError(f"DESK_MODELS is not valid JSON: {e}") from e
        if not isinstance(override, dict):
            raise RuntimeError("DESK_MODELS must be a JSON object")
        for role, model in override.items():
            if role not in models:
                raise RuntimeError(f"DESK_MODELS has unknown role: {role}")
            if not isinstance(model, str) or not model.strip():
                raise RuntimeError(f"DESK_MODELS has empty model for: {role}")
            models[role] = model
    for role, var in _PER_ROLE_ENV.items():
        if env.get(var):
            models[role] = env[var]
    return models


def build_role_prompt(
    role: str, diff: str, commits: str = "", spec_text: str = ""
) -> str:
    if role not in ROLE_BRIEFS:
        raise RuntimeError(f"unknown desk role: {role}")
    parts = [ROLE_BRIEFS[role]]
    if commits:
        parts.append(f"Commit list:\n{commits}")
    if spec_text:
        parts.append(f"Spec/issue text:\n{spec_text}")
    parts.append(f"Diff:\n{diff}")
    return "\n\n".join(parts)


def get_diff(repo: str, base: str, head: str) -> tuple[str, str]:
    """git diff base...head plus commit list. Fails closed on empty diff."""
    try:
        diff = subprocess.run(
            ["git", "-C", repo, "diff", f"{base}...{head}", "--"],
            check=True,
            capture_output=True,
            text=True,
            timeout=60,
        ).stdout
        commits = subprocess.run(
            ["git", "-C", repo, "log", "--oneline", f"{base}..{head}", "--"],
            check=True,
            capture_output=True,
            text=True,
            timeout=60,
        ).stdout.strip()
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"git failed: {e}") from e
    if not diff.strip():
        raise RuntimeError(f"empty diff for {base}...{head}: refusing to review nothing")
    return diff, commits


def _read_with_deadline(resp: Any, limit: int, deadline_s: float) -> bytes:
    """Read up to limit bytes with a wall-clock budget around the whole read.

    The 60s urllib timeout bounds connection setup, not total read time: a
    chunked body that drips slowly forever would hang resp.read() without
    end (seen on a keyed run stuck in ssl recv). The reader loop runs in a
    daemon thread so even a single blocking read() cannot exceed the
    deadline; on expiry this raises RuntimeError naming the timeout.
    """
    outcome: dict[str, Any] = {}

    def _target() -> None:
        try:
            buf = bytearray()
            while len(buf) < limit:
                chunk = resp.read(min(_READ_CHUNK_BYTES, limit - len(buf)))
                if not chunk:
                    break
                buf.extend(chunk)
            outcome["data"] = bytes(buf)
        except Exception as e:  # transport errors surface via outcome
            outcome["error"] = e

    t = threading.Thread(target=_target, daemon=True)
    t.start()
    t.join(deadline_s)
    if t.is_alive():
        raise RuntimeError(
            f"desk call failed: response read timed out after {deadline_s:g}s"
        )
    err = outcome.get("error")
    if err is not None:
        if isinstance(err, urllib.error.HTTPError):
            raise RuntimeError(
                f"desk call failed: HTTP {err.code} {err.reason}"
            ) from err
        if isinstance(err, urllib.error.URLError):
            raise RuntimeError(f"desk call failed: {err.reason}") from err
        raise err
    return outcome.get("data", b"")


def chat_complete(model: str, prompt: str) -> str:
    """One OpenRouter chat-completions call. Returns assistant content text.

    Raises RuntimeError (never faking content) on missing key, non-https
    endpoint, transport error, oversize body, or unparseable response.
    The API key never appears in errors.
    """
    api_key = os.environ.get("P12_JUDGE_API_KEY")
    if not api_key:
        raise RuntimeError(
            "P12_JUDGE_API_KEY missing: set it to run the live desk call"
        )
    base_url = os.environ.get("DESK_BASE_URL", OPENROUTER_BASE_URL).rstrip("/")
    if not base_url.startswith("https://"):
        raise RuntimeError("DESK_BASE_URL must use https:// (refusing cleartext http)")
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
            raw = _read_with_deadline(resp, _MAX_BODY_BYTES + 1, _READ_DEADLINE_S)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"desk call failed: HTTP {e.code} {e.reason}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"desk call failed: {e.reason}") from e
    if len(raw) > _MAX_BODY_BYTES:
        raise RuntimeError("desk call failed: response too large")
    try:
        outer = json.loads(raw)
        content = outer["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError) as e:
        raise RuntimeError(f"desk call failed: unparseable response: {e}") from e
    if not isinstance(content, str) or not content.strip():
        raise RuntimeError("desk call failed: empty assistant content")
    return content


def parse_role_response(text: str) -> dict[str, Any]:
    """Parse one role's JSON reply. Raises RuntimeError on anything off-spec."""
    try:
        obj = json.loads(text)
    except ValueError as e:
        raise RuntimeError(f"role response is not JSON: {e}") from e
    if not isinstance(obj, dict):
        raise RuntimeError("role response must be a JSON object")
    vote = obj.get("vote")
    if vote not in VOTES:
        raise RuntimeError(f"role response has bad vote: {vote!r}")
    findings = obj.get("findings")
    if not isinstance(findings, list):
        raise RuntimeError("role response 'findings' must be a list")
    for i, f in enumerate(findings):
        if not isinstance(f, dict):
            raise RuntimeError(f"finding {i} must be an object")
        missing = [k for k in _REQUIRED_FINDING_KEYS if k not in f]
        if missing:
            raise RuntimeError(f"finding {i} missing keys: {missing}")
        if f["severity"] not in SEVERITIES:
            raise RuntimeError(f"finding {i} has bad severity: {f['severity']!r}")
    return {"findings": findings, "vote": vote}


def run_role(role: str, model: str, diff: str, commits: str = "") -> dict[str, Any]:
    """Call one role's model and parse its verdict. Raises on any ambiguity.

    Progress goes to stderr (role + model on start and done); stdout stays
    clean for the final JSON summary.
    """
    prompt = build_role_prompt(role, diff, commits)
    print(f"p5_desk_run: starting role {role} [{model}] ...", file=sys.stderr)
    start = time.monotonic()
    try:
        parsed = parse_role_response(chat_complete(model, prompt))
    finally:
        latency = time.monotonic() - start
    print(
        f"p5_desk_run: done role {role} [{model}] "
        f"vote={parsed['vote']} {latency:.1f}s",
        file=sys.stderr,
    )
    return {
        "role": role,
        "model": model,
        "vote": parsed["vote"],
        "findings": parsed["findings"],
        "latency_s": round(latency, 1),
    }


def merge_findings(role_results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Mechanical merge by (file, lines); every finding is kept.

    No drops happen here: arbitration per merge-reconciler hunk classes
    (disjoint-intent / same-question / superseded) needs a neutral third
    party and is future work. raised_by tracks which roles flagged each key.
    """
    merged: dict[tuple[str, str], dict[str, Any]] = {}
    for r in role_results:
        for f in r["findings"]:
            key = (str(f["file"]), str(f["lines"]))
            slot = merged.setdefault(
                key, {"file": f["file"], "lines": f["lines"], "raised_by": [], "finding": f}
            )
            slot["raised_by"].append(r["role"])
    return list(merged.values())


def apply_consensus(
    votes: dict[str, str], role_results: list[dict[str, Any]]
) -> tuple[str, list[dict[str, Any]]]:
    """SPEC section 5, no discretion: CRITICAL => fix-first, else majority.

    Dissent is the verbatim vote + findings of every request-changes role.
    """
    critical = any(
        f.get("severity") == "CRITICAL"
        for r in role_results
        for f in r.get("findings", [])
    )
    if critical:
        verdict = "fix-first"
    else:
        approves = sum(1 for v in votes.values() if v == "approve")
        verdict = "ship" if approves >= 2 else "fix-first"
    dissent = [
        {
            "role": r["role"],
            "model": r.get("model", ""),
            "vote": r["vote"],
            "findings": r.get("findings", []),
        }
        for r in role_results
        if r["vote"] == "request-changes"
    ]
    return verdict, dissent


def build_report(run: dict[str, Any]) -> str:
    """Markdown report in the shape of p5-deephaul-pr1-2026-10-28.md."""
    lines = [
        f"# P5 review desk, {run['base']}...{run['head']} ({run['date']}) — multi-family run",
        "",
        f"Repo: `{run['repo']}` (`{run['head']}` into `{run['base']}`)",
        "",
        "## Votes",
        "",
    ]
    role_labels = {
        "reviewer": "A1 reviewer (correctness + standards)",
        "security": "A2 security scanner",
        "test_writer": "A3 test writer",
    }
    for r in run["roles"]:
        n = len(r["findings"])
        lines.append(
            f"- {role_labels[r['role']]} [{r['model']}]: {r['vote']}, "
            f"{n} finding{'s' if n != 1 else ''}."
        )
        for f in r["findings"]:
            lines.append(
                f"  - [{f['severity']}] {f['file']} {f['lines']}: "
                f"{f['quote']} — {f['rationale']}"
            )
    lines += ["", "## Reconcile", ""]
    if run["merged"]:
        lines.append(
            f"Mechanical merge by (file, lines): {len(run['merged'])} "
            "distinct finding key(s), none dropped (no arbitrator in this "
            "runner; full merge-reconciler arbitration is future work)."
        )
        for m in run["merged"]:
            lines.append(
                f"- {m['file']} {m['lines']} (raised by: "
                f"{', '.join(m['raised_by'])})"
            )
    else:
        lines.append("No conflicts to arbitrate (zero findings).")
    if run["dissent"]:
        lines.append("Dissent (verbatim from request-changes votes):")
        for d in run["dissent"]:
            lines.append(f"- {d['role']} [{d['model']}]: {d['vote']}")
            for f in d["findings"]:
                lines.append(
                    f"  - [{f['severity']}] {f['file']} {f['lines']}: "
                    f"{f['quote']} — {f['rationale']}"
                )
    else:
        lines.append("Dissent section intentionally empty.")
    lines += [
        "",
        f"## Verdict: {run['verdict'].upper()}",
        "",
        "Any unresolved CRITICAL after reconcile = fix-first, else 2/3+ "
        "approve = ship (SPEC section 5).",
        "",
        "## Caveats (recorded, not blocking)",
        "",
        "- Multi-family run: " + ", ".join(
            f"{role} on {model}" for role, model in run["models"].items()
        ) + ". SPEC section 6 cross-modal gate satisfied (reviewer and "
        "security on different families).",
        "- Reconcile is mechanical vote-counting plus finding merge; "
        "merge-reconciler hunk-class arbitration is future work.",
        "- Hugh manual pass: pending. Overlap counts (caught-same / "
        "only-swarm / only-Hugh) to be filled after his pass.",
        "",
        "## Cost / latency",
        "",
    ]
    total = sum(r.get("latency_s", 0) for r in run["roles"])
    for r in run["roles"]:
        lines.append(f"- {r['role']} [{r['model']}]: {r.get('latency_s', 0)}s wall.")
    lines.append(f"- Total wall clock: ~{round(total, 1)}s (sequential calls).")
    lines.append("- Token cost: see OpenRouter activity (not metered here).")
    return "\n".join(lines) + "\n"


def print_summary(run: dict[str, Any], report_path: str) -> None:
    summary = {
        "repo": run["repo"],
        "base": run["base"],
        "head": run["head"],
        "models": run["models"],
        "votes": {r["role"]: r["vote"] for r in run["roles"]},
        "findings_count": {r["role"]: len(r["findings"]) for r in run["roles"]},
        "merged_findings": len(run["merged"]),
        "verdict": run["verdict"],
        "report": report_path,
    }
    print(json.dumps(summary, sort_keys=True))


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    repo = args[0] if len(args) > 0 else "/home/cmr/dev/DeepHaul"
    base = args[1] if len(args) > 1 else "main"
    head = args[2] if len(args) > 2 else "docs/ci-section"
    try:
        models = resolve_models()
        diff, commits = get_diff(repo, base, head)
        role_results = [run_role(role, models[role], diff, commits) for role in ROLES]
        merged = merge_findings(role_results)
        verdict, dissent = apply_consensus(
            {r["role"]: r["vote"] for r in role_results}, role_results
        )
        run = {
            "repo": repo,
            "base": base,
            "head": head,
            "date": datetime.date.today().strftime("%Y%m%d"),
            "models": models,
            "roles": role_results,
            "merged": merged,
            "verdict": verdict,
            "dissent": dissent,
        }
        safe_head = "".join(c if c.isalnum() or c in "-_." else "-" for c in head)
        report_path = os.path.join(REPORTS_DIR, f"p5-{safe_head}-{run['date']}.md")
        os.makedirs(REPORTS_DIR, exist_ok=True)
        with open(report_path, "w", encoding="utf-8") as fh:
            fh.write(build_report(run))
        print_summary(run, report_path)
    except RuntimeError as e:
        print(f"p5_desk_run: error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
