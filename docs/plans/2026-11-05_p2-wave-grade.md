# P2 Wave Grade Plan: grade follow-up-frozen rows, rule on packets, Luna re-read

> **For Hermes:** Use subagent-driven-development skill to implement this plan task-by-task.

**Goal:** Test whether surfaced needles move the judge: grade the follow-up-frozen rows, rule them, and re-read with Luna.

**Architecture:** Replay `fixtures/frozen-followup-q*.json` via `replay_wave` (pipeline `followup-frozen`, ids `p2-ff-<qid>`), grade with the P2 spec, A/B against the rr rows read-only, draft labels from full reads, human gate on pre-built reading packets, Luna re-read on confirmed rows only. No live calls, no P2 writes, no fixture changes.

**Tech Stack:** Python >=3.12, pytest 8, live Luna via p12 `.env` for Task 4 only (sourced explicitly, values never printed).

**Working directory:** `/home/cmr/dev/ai-eng/p12-eval` (baseline: 139 passed + 1 skipped; verify exact head before Task 1). P2 read-only (verify head + clean; never commit there).

**Verify baseline first:** `uv run --group dev pytest -q` green before Task 1.

**Execution status:**

| Task | Commit | Note |
|---|---|---|
| Plan | `eebc1e9` | this file |
| Task 1 (replay + grading + A/B) | `5d003d8` | 3 ff rows, `record_run` passed=3 |
| Task 2 (draft labels) | `629f88d` | 3 drafts, labels 30→33 |
| Task 3 (ruling, controller) | `419286a` | FAIL/FAIL/PASS, reasons byte-identical |
| Task 4 (Luna re-read) | `47cf2aa` | false/false/false, 3 calls 0 retries |
| rr sample-bool fix | `1096811` | rr humans true→false ×3 |
| Task 5 (closeout, this commit) | — | docs only: trials/README, README, status |

- Suite progression: 139 passed + 1 skipped at every commit
  (`5d003d8`, `629f88d`, `419286a`, `47cf2aa`, `1096811`,
  closeout verify).
- Luna pairs (ff): vs-code 0.0, vs-human 2/3 (kappa ~0).
- Moved-needle vs rr Luna wave: none — q1/q2/q3 all no-flip;
  q3 non-flip is the result (human PASS, Luna false).
- P2: `bbfec23`, master, clean/untouched throughout.

---

## Context and assumptions (verified 2026-11-05, controller recon)

- Fixtures `trials/fixtures/frozen-followup-q{1,2,3}.json` (5/8/8 docs, initial + curated-follow-up queries, `via_query` tags, P2 `bbfec23` at capture, P2_EXTRACT=1). Replay via `replay_wave` (determinism proved).
- Pipeline under grade (all reviewed, green): question-only initial + curated focused follow-ups (replace-semantics, cap 2) + per-doc delta-anchored excerpts + follow-up-first Answer ranking on ties. Live evidence (read-judged): q3 flow quoted in Answer from all 3 follow-up docs; q1 three legs linked across Answer + Evidence (False-explicit via Evidence, deviation on record); q2 suppression honestly missing.
- A/B honesty: rr rows vs ff rows share initial docs but ff adds follow-up docs — pipeline-vs-pipeline on overlapping sets, NOT identical-docs. State this in every table; do not present it as the identical-bed A/B.
- Standing record: rr rows ruled FAIL ×3 (human agrees with Luna); v1 confirmations withdrawn (abstain-inconclusive; v1 pairs soft). New rows start unjudged; labels start `draft-unconfirmed`.
- Luna pattern: model id read from `trials/judge_luna_rr_2026-11-05.json` (`judge_model` field — read it, do not trust memory); inline `P12_JUDGE_MODEL` override per `src/p12_eval/judge.py`; `.env` never modified; same evidence shape as prior waves (trail + `{verdict, flipped, report}` + question spec + P2 criterion wording).
- Gate discipline (voided-ask precedent): Task 3 presents pre-built FULL-report reading packets (controller builds them from the ff rows before asking — same packet shape as the rr/v1 packets); ruling happens only on full reads. No summaries-to-confirm, ever again.
- Caps: Tasks 1-3 zero live calls. Task 4 max 3 Luna calls + 1 retry each; transient burst → retain + single rerun with suffix (v1-round convention).

---

### Task 1: Replay ff rows + grading + A/B (no new code expected)

**Objective:** Three `p2-ff-*` rows, graded, recorded, pipeline-vs-pipeline tabled against rr rows.

**Files:**
- Create: `trials/p2-followup-frozen.jsonl` (ids `p2-ff-<qid>`, provenance pipeline `followup-frozen`, via `replay_wave` on current fixtures)
- Test: `uv run --group dev pytest tests/test_wave_replay.py -q` then full suite
- Read: `src/p12_eval/trial.py` for `grade_round` / `record_run` shapes

**Steps:**

1. Pre-checks (else STOP): P2 head + clean recorded (expect `bbfec23` — state actual); fixtures present with 5/8/8 docs.
2. Replay (zero live calls):
```bash
for q in q1 q2 q3; do
  python3 trials/replay_p2.py trials/fixtures/frozen-followup-$q.json p2-ff-$q followup-frozen
done
```
(Wave entry is `replay_wave`, but the CLI dispatches `replay_fixture` — check `__main__` first: the quality review noted no wave CLI entry. If the CLI cannot dispatch the wave, invoke via `python3 -c "from trials.replay_p2 import replay_wave, ..."`. Do NOT add a CLI in this round — out of scope, bank it. Record which invocation was used.)
3. Sanity: ids, `followup:true` frozen retrieves present (2/3/2 queries), `## Answer` present, pipeline tag, thousandths seconds. Answer doc ids in order printed (proves follow-up docs rank into top-3: expect 2026-07-28 spec / sunpeak / deep-dive on q3).
4. `grade_round` P2 spec over the new file + read-only re-grade of `p2-retrieval-round.jsonl`; print the pipeline-vs-pipeline table (verdicts/flipped, junk-cited, chrome markers per Answer, Answer first-line heads, follow-up doc presence in top-3). Every number from outputs only, N + units.
5. `record_run` for the new file only. Old files byte-untouched (verify via `git status`).
6. Full suite green (expect 139+1; report exact). Master check. Commit explicit paths (`trials/p2-followup-frozen.jsonl` + `eval-state.json` via record_run) with table numbers in the body.

---

### Task 2: Draft labels for the 3 ff rows

**Objective:** Three honest draft labels from FULL reads, `draft-unconfirmed`.

**Files:**
- Modify: `trials/human-labels-p2.json` (append 3; existing 30 byte-untouched — verify count 30→33 + spot-check)
- Test: full suite green

**Steps:**

1. Read all three reports IN FULL. Judge each against the P2 criterion wording (quote it in the commit body — same criterion string as the rr drafts).
2. Decide fresh with the read-judged evidence in hand: q3 flow quoted in Answer (proven in live evidence); q1 legs linked across Answer + Evidence (False-explicit via Evidence — state which side this pushes and why); q2 suppression missing (expect FAIL, but judge the row as written, not the expectation).
3. Append 3 labels, source `draft-unconfirmed`, human_pass + 1-2 sentence reasons naming evidence. No fence-sitting.
4. Suite green, master check, explicit-paths commit.

**Depends on:** Task 1 rows.

---

### Task 3: HUMAN GATE on pre-built packets (controller, not a subagent)

Controller builds full-report reading packets (same shape as rr/v1 packets) BEFORE asking; Carlos rules pass/fail per row on full reads; closeout records (labels → confirmed with byte-identical reasons unless amended). No dispatch. Task 4 waits on the verbatim ruling.

---

### Task 4: Luna re-read of confirmed rows (max 3 calls + 1 retry each)

**Objective:** Did surfacing move the judge? ONLY on Task 3-confirmed labels (ruling pasted by controller).

**Files:**
- Create: `trials/judge_luna_ff_2026-11-05.json` (burst file + single `b`-suffix rerun on transient, per convention)
- Test: `tests/test_judge_live.py` unaffected

**Steps:** model id from the rr judge file; inline override; `.env` untouched; same evidence shape; per-sample bools + reasons, vs-code/vs-human pairs, moved-needle vs the rr Luna wave per question (rr was false/false/false — any flip is the needle-moving event this whole season built toward), explicit non-conclusion at N=3, pin nothing. Suite green, master check, explicit-paths commit.

**Depends on:** Task 3 ruling in implementer context. Without it: STOP, BLOCKED.

---

### Task 5: Closeout (docs + execution record)

**Files (p12 commit):** `trials/README.md` (rows provenance, grading table with the overlapping-sets caveat, drafts, ruling, Luna re-read), `README.md` (only if it tracks rounds — check, else skip with reason).
**Files (this plan):** fill Execution status below.
**Uncommitted-by-design:** overview line + changelog entry (controller, after the p12 commit lands).

**Steps:** numbers from committed outputs only; both suites green (p12 exact; p2 verified clean/untouched); both master; explicit-paths commit; controller writes overview/changelog/plan-status.

---

## Anti-patterns for this round

- Live P2 runs anywhere in this round (frozen rows only; the capture already paid).
- Summaries-to-confirm at the gate (packets first, ruling second — voided-ask precedent).
- Judging on draft labels (Task 4 needs the verbatim Task 3 ruling).
- New questions (same 3, exact text).
- Exceeding 3 Luna calls + 1 retry each, or switching models without approval (confounds moved-needle).
- Touching fixtures, old rows/labels, eval-state history, or P2 (new files + appends only).

## Out of scope (named, not built)

- Wave CLI entry for `__main__` (banked; Task 1 records the invocation used).
- P2 code changes of any kind.
- F821-suppression research (q2 honest miss rides along).
- Criterion revision (this round feeds it the decisive evidence).
