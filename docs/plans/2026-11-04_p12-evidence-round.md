# P12 Evidence Round Implementation Plan: reports archived, judge re-tested with full evidence

> **For Hermes:** Use subagent-driven-development skill to implement this plan task-by-task.

**Goal:** Answer whether full evidence (report text) moves the judge: re-collect the fixed P2 question set with reports archived, then re-run Luna-with-criterion and Jev-score against human-confirmed labels on report-bearing rows.

**Architecture:** One additive `report` field on P2 trial rows (convention + gate test, no schema break: old corpora simply lack it). Same 3 questions with exact text and ids from `goldens/p2-questions.jsonl`; no new tasks mid-round. Collection is cache-off throughout (reliability leg must be fresh; capability leg needs fresh reports anyway). Judges run only on human-confirmed labels: Luna via inline `P12_JUDGE_MODEL=openai/gpt-6-luna` override (`.env` untouched, OpenRouter key + base URL from env), Jev via `trials/judge_agreement_typesafe.py` pattern with model `jev-1.13.0` passed as argv (same model as Oct 28, scores comparable). Report-only throughout, pin nothing.

**Tech Stack:** Python >=3.12, pytest 8, JSONL corpora, live keys from per-project `.env` (sourced explicitly, values never printed or committed).

**Working directory for all commands:** `/home/cmr/dev/ai-eng/p12-eval` unless stated.

**Verify baseline first:** `uv run --group dev pytest -q` Expected: 134 passed, 1 skipped.

**Execution status:** (appended at closeout with task → commit-hash record)

- Task 1 (report-field gate test, red): `1694601`
- Task 2 (round-2 corpus + drafts): `f7253ca`
- Task 3 (human gate): chat ruling by Carlos 2026-11-04, no commit
  (all 6 round-2 drafts CONFIRMED PASS; final ruling STAND BY ALL 6
  PASSES closes the criterion-threshold dispute)
- Task 4 (Sonia-with-reports): `1779bf1`
- Task 5 (Jev-with-reports): `8ff2487`
- Task 6 (closeout docs): `ac14edc` (README.md + trials/README.md;
  Information/overview, changelog, and this block uncommitted-by-design)

---

## Context and assumptions (verified 2026-11-04, controller recon)

- V2 closed (9 commits: `bc84d2f` through `f815d57`; suite 134+1). P2 corpora (`p2-stub-baseline`, `p2-live-round1`, `p2-live-round1-fresh`) carry steps/verdict/flipped/seconds but NO report text. Luna-with-criterion == Luna-without on P4 (square closed NO, two models). Jev@0.5 matches human 6/6 on P4, unpinned noise. 12 P2 labels confirmed (3 stub fail / 9 live pass); 6 P4 labels confirmed (4 pass / 2 fail... see label files for exact splits, never assume).
- P2 `research()` returns `report` text alongside steps; prior collect scripts simply did not archive it.
- Credentials: p12 `.env` holds `P12_JUDGE_API_KEY` (OpenRouter, Luna-authorized per human 2026-11-04), `P12_JUDGE_MODEL` (deepseek, do NOT change), `P12_JUDGE_BASE_URL`, plus `TYPESAFE_API_KEY` (added by human 2026-11-04). No `TYPESAFE_MODEL` in env: pass `jev-1.13.0` as argv per the existing script pattern.
- Credit caps: Task 2 max 6 Exa live runs (`P2_SEARCH_PRIMARY=exa`, `P2_CACHE=0`); Task 4 max 12 OpenRouter calls; Task 5 max 12 TypeSafe calls.
- Skill: follow `agent-evals` (fixed task set, cache-off repeats with freshness timing, honest labels, judge second column only, N + counting unit on every number, negatives recorded as fact).

## Proposed approach

Test-first on the evidence gap (gate test demands reports, collection satisfies it), collect once with reports, human confirms the new labels (controller presents, Carlos rules, as in V2), then both judges run on confirmed labels only, then closeout.

---

### Task 1: Report-field gate test (+ `.env.example` names)

**Objective:** The suite demands report text on new P2 corpora before any collection exists.

**Files:**
- Create: `tests/test_p2_reports.py`
- Modify: `.env.example` (add `TYPESAFE_API_KEY` + `TYPESAFE_MODEL` names only if absent; values never)
- Test: `uv run --group dev pytest tests/test_p2_reports.py -q`

**Step 1: Read `.env.example` and append missing names**

Names only, no values, keep existing format. Expected final names include `P12_JUDGE_API_KEY`, `P12_JUDGE_MODEL`, `P12_JUDGE_BASE_URL`, `TYPESAFE_API_KEY`, `TYPESAFE_MODEL` (add only what is absent).

**Step 2: Write the failing test**

```python
"""New P2 corpora must archive report text (evidence round)."""
import json
import glob
import os

def test_round2_rows_carry_reports():
    path = "trials/p2-live-round2.jsonl"
    assert os.path.exists(path), "round-2 corpus not collected yet"
    rows = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
    assert len(rows) == 6, f"expected 3 capability + 3 reliability rows, got {len(rows)}"
    for r in rows:
        rep = r.get("report")
        assert isinstance(rep, str) and len(rep) >= 200, f"row {r.get('id')}: report missing or stub-short"
        assert r.get("provenance", {}).get("mode") == "live-fresh-cacheoff", f"row {r.get('id')}: must be cache-off fresh"
```

**Step 3: Run to verify failure**

Run: `uv run --group dev pytest tests/test_p2_reports.py -q`
Expected: FAIL (file absent). Confirm missing-file failure, not import error.

**Step 4: Commit the red test**

```bash
git branch --show-current
git status --short
git add tests/test_p2_reports.py .env.example
git commit -m "test(p12): round-2 rows must carry archived report text (red)"
```

Omit `.env.example` from `git add` if it needed no change.

---

### Task 2: Round-2 collection with reports (6 runs, cache-off) + drafts

**Objective:** Report-bearing corpus: same 3 questions, capability 3x + q1 reliability 3x, all fresh, graded, recorded, draft-labeled. Makes the Task 1 test green.

**Files:**
- Create: `trials/p2-live-round2.jsonl` (6 rows, same shape as round-1 rows PLUS `report` full text)
- Modify: `eval-state.json` (via `record_run` only), `trials/human-labels-p2.json` (append 6 drafts, see below)
- Test: full suite (Task 1 test must go green)

**Step 1: Credential boolean pre-check**

Run: `set -a; source /home/cmr/dev/ai-eng/p2-research/.env; set +a; python3 -c "import os; print('tavily:', bool(os.environ.get('TAVILY_API_KEY')), 'exa:', bool(os.environ.get('EXA_API_KEY')))"`
Values never printed. If neither present: STOP, report BLOCKED (human exports keys where the secret lives). Archive nothing.

**Step 2: Collect (throwaway scratch script, never commit)**

Read exact question texts from `goldens/p2-questions.jsonl` (q1/q2/q3). Scratch script calls `research(q, live=True)` for q1, q2, q3 once each + q1 three more times. Run: `cd /home/cmr/dev/ai-eng/p2-research && set -a; source .env; set +a; P2_SEARCH_PRIMARY=exa P2_CACHE=0 PYTHONPATH=src uv run python /home/cmr/.hermes/cache/scratch/p2_round2_collect.py`. Hard cap 6 live runs in-script. One transient retry per failed call max; persistent failure records verdict `error` with report null (never invented text). Each row: same keys as round-1 rows + `report` (full text from the research return) + provenance `{mode: live-fresh-cacheoff, search_primary: exa, at: iso}`. Ids `p2-r2-<qid>-r1`, q1 extras `p2-r2-<q1id>-fresh1..3`. EVERY run must take seconds (order of the 3-9s round-1 fresh runs); any run under 1s is flagged as suspected cache leak and recorded honestly. Assert per-row report length >= 200 chars before writing (fail loudly, never archive report-less rows).

**Step 3: Grade + record + draft labels**

`grade_round` with the P2 spec, print summary. `record_run` into `eval-state.json` (existing shape). Append 6 draft labels to `trials/human-labels-p2.json` (`draft-unconfirmed`, criterion `justified-terminal-state`, honest human_pass judgment now that reports exist to read). Leave the 12 confirmed labels untouched.

**Step 4: Verify and commit**

Run: `uv run --group dev pytest -q` Expected: green including the new reports test (135+ passed + 1 skipped, exact count reported).

```bash
git add trials/p2-live-round2.jsonl trials/human-labels-p2.json eval-state.json tests/test_p2_reports.py
git commit -m "data(p12): P2 round-2 corpus with archived reports, graded + recorded"
```

`tests/test_p2_reports.py` is already committed red; re-adding is harmless if unchanged, required if Task 2 adjusts it (record any adjustment in the body). Body carries grade_round summary, per-run seconds proving freshness, provider note.

---

### Task 3: HUMAN GATE (controller, not a subagent)

Controller presents the 6 round-2 draft labels + report grounding to Carlos; Carlos confirms/fails; implementer records the verdict in a later task only after ruling. No subagent dispatch for this task. If Carlos fails any row, the reason is recorded verbatim.

---

### Task 4: Luna-with-criterion over confirmed round-2 labels (max 12 calls)

**Objective:** Test whether full evidence moves Luna on research output. Runs ONLY after Task 3 ruling; implementer reads the ruling from the task context (controller pastes it), never assumes confirmation.

**Files:**
- Create: `trials/judge_luna_round2_*.json` (exact name records date)
- Test: `tests/test_judge_live.py` still passes (shape-only)

**Steps:**

1. Credential check (booleans only, `.env` untouched). If no `P12_JUDGE_API_KEY`: STOP, BLOCKED.
2. Over CONFIRMED round-2 labels only (controller states which ids + human_pass in context): evidence per row = trail (steps JSON) + state_diff (JSON of `{verdict, flipped, report}` WITH report text now) + spec (row question spec + human_criterion field, same P2 wording as the V2 rerun). Model inline override `P12_JUDGE_MODEL=openai/gpt-6-luna`, base URL + key from env. Max 12 calls. Retry-once-then-`judge-error`, never a verdict.
3. Record: model id, N, per-sample bools, vs-code and vs-human pairs, comparison to the trail-only P2 subset (did reports move the needle: fewer `report:null`-artifact fails?), explicit non-conclusion, pin nothing.
4. Suite green, master check, commit explicit paths: `git add trials/judge_luna_round2_*.json` (+ `trials/human-labels-p2.json` ONLY if source flips from draft to confirmed happened in this task) with message `docs(p12): Luna round-2 with full evidence (report only)`.

**Depends on:** Task 3 ruling pasted into implementer context by the controller.

---

### Task 5: Jev-score over round-2 rows with reports (max 12 calls)

**Objective:** First Jev run on research output with full evidence + threshold table vs confirmed labels. Runs after Task 3 ruling; may run after Task 4 (independent files, but keep sequential to avoid same-file contention... they touch different files: Task 4 writes `judge_luna_round2_*`, Task 5 writes `judge_typesafe_round2_*` + shared `human-labels-p2.json` source flips. To avoid contention, Task 5 does NOT touch labels; Task 4 owns label source flips).

**Files:**
- Create: `trials/judge_typesafe_round2_*.json`
- Test: `tests/test_judge_typesafe.py` still passes (mocked, unaffected)

**Steps:**

1. Credential check (booleans only): `TYPESAFE_API_KEY` present; model passed as argv `jev-1.13.0` (same as Oct 28, comparable). If no key: STOP, BLOCKED (human holds it).
2. Mirror `trials/judge_agreement_typesafe.py` over CONFIRMED round-2 labels (ids from controller context): state_text = JSON of `{steps, outcome-ish {verdict, flipped}, report}` WITH report text. Record that state_text shape differs from Oct 28 (which was steps+outcome only). Max 12 calls, retry-once-then-error.
3. Threshold table 0.5/1.0/1.5 vs human AND vs code on round-2 confirmed labels (pure computation over the new scores). Overfitting warning, pin nothing. Also restate Oct 28 P4 table for comparison (archived, zero new calls).
4. Suite green, master check, commit explicit paths: `git add trials/judge_typesafe_round2_*.json` with message `docs(p12): Jev round-2 with reports (report only)`.

**Depends on:** Task 3 ruling pasted into implementer context by the controller.

---

### Task 6: Closeout docs + changelog + execution record

**Objective:** Siblings agree with what landed.

**Files:**
- Modify: `README.md` (evidence-round section: report archiving, Luna-with-reports outcome, Jev round-2 outcome, new provisional list), `trials/README.md` (round-2 provenance + both judge sections)
- Modify (uncommitted-by-design): `/home/cmr/Information/Projects/ai-eng/p12-overview.md` (append section 11), `/home/cmr/Information/changelog/2026-11-0X-p12-evidence.md` (per skill sections, revert hashes reverse order, date = closeout day America/Mexico_City)
- Modify (no commit): this plan file (execution-status block)
- Test: full suite green

**Steps:** Numbers from committed outputs only, N + counting unit everywhere, no calibration claims. Commit explicit paths (`README.md`, `trials/README.md`) with message `docs(p12): evidence-round closeout`. Report Information/plan files as uncommitted-by-design with paths.

---

## Anti-patterns for this round

- Re-collecting with cache on and calling it fresh (every run proves freshness with seconds or gets flagged).
- Judging on draft labels (Tasks 4-5 run on confirmed labels only; the ruling comes from the controller context, never assumed).
- Changing `.env` model config to suit the experiment (inline overrides only; human owns the config).
- Fitting Jev thresholds to round-2 and calling it calibration (table + warning, pin nothing).
- Adding new questions mid-round (same 3, exact text; new tasks are a future round).
