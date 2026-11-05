# P2 Junk-Citation Fix Implementation Plan: cite only scoring docs, flip on citations

> **For Hermes:** Use subagent-driven-development skill to implement this plan task-by-task.

**Goal:** P2 reports stop citing score-0 junk: `synthesize` cites only docs with grade score >= 1, and `flipped` counts the Citations section only, proven by TDD in p2-research and by a P12-graded round-3 corpus on the same question set showing zero score-0 citations.

**Architecture:** Two-line-class change in p2-research (`synthesize.py` filters Citations to `score >= MIN_CITE_SCORE = 1`; `loop.py` counts `[` after `## Citations` for the flip). Evidence section keeps all retrieved docs (audit trail; per-run step trail already carries ids + scores). P12 side: round-3 corpus (same 3 questions, 6 runs, reports archived), code-graded with junk-citation counts compared round-2 vs round-3. No judge reruns (labels unconfirmed until the human gate). No P2 retrieval/grade changes: the defect is citation, not retrieval.

**Tech Stack:** Python >=3.12, pytest 8, live Exa via p2 `.env` (sourced explicitly, values never printed).

**Working directories:** p2 tasks in `/home/cmr/dev/ai-eng/p2-research` (canonical suite `uv run --group dev pytest -q`, 31 baseline); P12 tasks in `/home/cmr/dev/ai-eng/p12-eval` (135+1 baseline).

**Verify baselines first:** both suites green before Task 1 / Task 3 respectively.

**Execution status:** (closed 2026-11-04; task → commit-hash record)
- Task 1 (red tests, p2 `/home/cmr/dev/ai-eng/p2-research`) → `779d46a`
- Task 2 (filter + citations-only flip, p2) → `50c7a88`
- Task 2 follow-up (cited-signal alignment + pass-path pin, p2) → `fcc021e`
- Task 3 (round-3 corpus + junk comparison, p12 `/home/cmr/dev/ai-eng/p12-eval`) → `ccaaee2`
- Task 4 (human gate, controller): Carlos 2026-11-04 — all 6 round-3 drafts CONFIRMED PASS as drafted
- Task 5 (closeout, p2 README) → `925d7d6`; (closeout, p12 READMEs + label confirmations) → `bc09662`
- Done post-closeout: p2 pycache-untrack commit `5e06abe` (31 files, working files untouched)
- Final suites: p2 37 passed, p12 135 passed + 1 skipped; both repos on master

---

## Context and assumptions (verified 2026-11-04, controller recon)

- `synthesize(question, docs, grades, conts)` builds `## Evidence` (all docs with tier/score shown) then `## Citations` (all docs). `grades` already passed in; unused for filtering. Fix uses it.
- `grade()`: score = tier(primary?1:0) + recency(date>=2026-10-01?1:0). Dictionary junk scores 0; official docs that carried round-2 reports scored >= 1 (if any carrying doc scored 0, the fix flips that row False honestly; record it, do not lower the bar).
- `loop.py`: `flipped = report.count("[") >= 3 and all(c.get("winner") for c in conts)`. Evidence lines carry `[id]` brackets, so flip counts evidence, not citations. Change to the Citations section only.
- Honest consequence: reports with < 3 scoring docs now flip False (previously True via evidence brackets). That is grading working, not a regression. No concomitant threshold tuning.
- Round-2 rows carry per-doc scores in their `grade` steps, so the round-2 junk-cited baseline is computable from archives: score-0 docs appearing in Citations per report.
- Question set fixed: exact texts/ids from p12 `goldens/p2-questions.jsonl`. No new tasks mid-round.

## Proposed approach

TDD the fix in p2 (red test, implement, green, commit), then prove behavior live with a P12-graded round-3 corpus and a junk-count comparison, then human gate on the new labels, then closeout across both repos.

---

### Task 1: Failing tests for citation filtering + citations-only flip (p2-research)

**Objective:** Red tests pinning both behaviors before any implementation.

**Files:**
- Create: `tests/test_cite_filter.py`
- Test: `uv run --group dev pytest tests/test_cite_filter.py -q` (from p2-research root)

**Step 1: Write the tests**

```python
"""Citations carry only scoring docs; flip counts citations, not evidence."""
from p2_research.synthesize import synthesize, MIN_CITE_SCORE

DOCS = [
    {"id": "official", "title": "Official API", "text": "x" * 200},
    {"id": "junk", "title": "Dictionary", "text": "y" * 200},
]
GRADES = {"official": {"score": 2, "tier": "primary", "date": "2026-11-01"},
          "junk": {"score": 0, "tier": "unknown", "date": ""}}

def test_citations_exclude_zero_score():
    rep = synthesize("q?", DOCS, GRADES, [])
    cit = rep.split("## Citations")[-1]
    assert "[official]" in cit and "[junk]" not in cit

def test_evidence_keeps_all_for_audit():
    rep = synthesize("q?", DOCS, GRADES, [])
    ev = rep.split("## Evidence")[-1].split("## Citations")[0]
    assert "[official]" in ev and "[junk]" in ev

def test_boundary_score_one_cited():
    g = dict(GRADES); g["junk"] = {"score": 1, "tier": "primary", "date": ""}
    cit = synthesize("q?", DOCS, g, []).split("## Citations")[-1]
    assert "[junk]" in cit
    assert MIN_CITE_SCORE == 1

def test_empty_citations_section_present():
    g = {k: {"score": 0, "tier": "unknown", "date": ""} for k in GRADES}
    rep = synthesize("q?", DOCS, g, [])
    assert "## Citations" in rep
```

Plus a loop-level test (in the same file, importing `research` with stubbed retrieve? NO network mocking maze: instead test the flip-count rule directly). Simplest honest pin: build a report via synthesize with 3+ evidence docs but 1 cited doc and assert the loop's flip rule applied to the citations section is False. Since the flip rule lives inline in `research`, extract it: add module-level function `is_flipped(report, contradictions)` in loop.py? That IS an implementation change... For red-test purity, Task 1 tests synthesize only (4 tests above) plus documents the flip change as Task 2 with its own test added there (test-first within the task: write test, see fail, implement). State that handoff explicitly in the commit body.

**Step 2: Run, expect FAIL (3 of 4 fail; empty-section passes already)**

**Step 3: Commit red**

```bash
git branch --show-current
git add tests/test_cite_filter.py
git commit -m "test(p2): citations carry only scoring docs (red)"
```

---

### Task 2: Implement filter + citations-only flip (p2-research)

**Objective:** Green suite with the defect fixed and the flip honest.

**Files:**
- Modify: `src/p2_research/synthesize.py` (add `MIN_CITE_SCORE = 1`; Citations lists only docs with `grades.get(id, {}).get("score", 0) >= MIN_CITE_SCORE`; Evidence unchanged)
- Modify: `src/p2_research/loop.py` (`flipped = report.split("## Citations")[-1].count("[") >= 3 and ...`, rest unchanged)
- Modify: `tests/test_cite_filter.py` (add flip-rule test FIRST and watch it fail: synthesize a 3-evidence/1-citation report, assert citations-section count < 3)
- Test: full `uv run --group dev pytest -q` (31 baseline + new, all green)

**Steps:** test-first for the flip rule (add test, run, FAIL), implement both changes, run full suite green. Confirm existing tests still pass unmodified (especially `test_live_query.py` question-first order and flipped-behavior tests; if any existing test asserted the old cite-everything/flip-counts-all behavior, update it minimally and record the change + reason in the commit body, never silently).

**Commit:**

```bash
git add src/p2_research/synthesize.py src/p2_research/loop.py tests/test_cite_filter.py
git commit -m "fix(p2): cite only scoring docs, flip counts citations section"
```

Body: behavior consequence note (reports with <3 scoring docs now flip False honestly) + any updated-test record.

---

### Task 3: Round-3 corpus + junk-count comparison (p12-eval)

**Objective:** Behavior proof live: same questions, new pipeline, zero score-0 citations, comparison numbers archived.

**Files:**
- Create: `trials/p2-live-round3.jsonl` (6 rows: q1/q2/q3 x1 + q1 x3 fresh, same shape + report as round-2)
- Modify: `eval-state.json` (record_run only), `trials/human-labels-p2.json` (6 drafts appended, draft-unconfirmed)
- Test: full suite green

**Steps:**

1. Boolean credential pre-check (p2 `.env`); absent → STOP, BLOCKED.
2. Throwaway scratch script (never commit): `research(q, live=True)` q1/q2/q3 once each + q1 x3 more. Run from p2-research with `P2_SEARCH_PRIMARY=exa P2_CACHE=0 PYTHONPATH=src`. Cap 6. Retry-once-then-`error`. Provenance `{mode: live-fresh-cacheoff, pipeline: cite-filter-v1, search_primary: exa}`. Freshness: every run seconds-scale or flagged.
3. Compute the comparison from archives (no eyeballing): for each round-2 and round-3 row, junk-cited = cited doc ids with grade score 0 (scores from the row's `grade` step; citations parsed after `## Citations` in the row's report). Print per-row + totals. Expect round-3 totals 0; record actual (if any carrying doc scored 0 and now flips False, that row is the honest-consequence case: name it).
4. `grade_round` P2 spec, print summary. `record_run`. 6 draft labels (read the reports; honest human_pass).
5. Suite green (expect 135+1). Master check. Commit explicit paths: `git add trials/p2-live-round3.jsonl trials/human-labels-p2.json eval-state.json` with message `data(p12): P2 round-3 post-fix corpus, junk-count comparison` + body (grade summary, junk totals round-2 vs round-3, honest-consequence rows if any, timings).

---

### Task 4: HUMAN GATE (controller, not a subagent)

Controller presents round-3 drafts + junk comparison to Carlos; Carlos rules; closeout records. No dispatch.

---

### Task 5: Closeout (both repos)

**Objective:** Fix + proof documented where each lives.

**Files (p2-research commit):** `README.md` (one-line behavior note: citations carry score>=1 docs; flip counts Citations) — only if README describes synthesis/citations today (check; if not, skip README rather than adding a new section).
**Files (p12-eval commit):** `README.md` (round-3 section: junk totals before/after, grade numbers), `trials/README.md` (round-3 provenance).
**Files (uncommitted-by-design):** overview section 12, `~/Information/changelog/2026-11-0X-p2-cite-filter.md` (both repos' files tables, revert hashes), this plan's execution-status block.

**Steps:** Numbers from committed outputs only. Two commits (one per repo, explicit paths). Suite green in both repos. Report Information/plan files with paths.

---

## Anti-patterns for this round

- Lowering MIN_CITE_SCORE to keep flips green (the bar is the point; flips lost honestly are signal).
- Filtering the Evidence section too (audit trail stays; the trail already carries scores).
- Touching retrieve/grade/scoring (defect is citation, out of scope).
- Rerunning judges on unconfirmed labels (no judge calls this round at all).
