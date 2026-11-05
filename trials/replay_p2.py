"""Frozen P2 replay harness (synthesis round).

Loads an archived doc set from trials/fixtures/frozen-docs-q{N}.json and runs
the pure path grade -> detect -> synthesize over the frozen docs, emitting a
trial row shaped like the round-3 rows plus report + provenance.

Retrieval is NOT re-run: each fixture query becomes a retrieve step flagged
frozen:true (retrieval happened once at capture; the row is honest about
reuse). Row grading against the P2 spec happens in tests/consumers, NOT here.

p2 is src-layout, not installed: sys.path-insert to the p2-research src tree
(documented here); p2 code is never copied into p12.
"""
from __future__ import annotations

import datetime
import json
import os
import sys
import time

sys.path.insert(0, "/home/cmr/dev/ai-eng/p2-research/src")

from p2_research.contradict import detect  # noqa: E402
from p2_research.grade import grade  # noqa: E402
from p2_research.intake import intake  # noqa: E402
from p2_research.plan_hops import plan_hops  # noqa: E402
from p2_research.synthesize import synthesize  # noqa: E402


def replay_fixture(fixture_path: str, row_id: str, pipeline: str) -> dict:
    """Replay one frozen fixture. row_id and pipeline are caller-supplied."""
    t0 = time.time()
    with open(fixture_path, encoding="utf-8") as f:
        fix = json.load(f)
    if fix.get("error"):
        raise ValueError(f"fixture {fixture_path} is marked incomplete: {fix['error']}")

    spec = intake(fix["question"])
    hops = plan_hops(spec["question"], spec["max_hops"])
    docs = fix["docs"]
    qids = fix.get("query_doc_ids", {})

    steps = [{"kind": "plan", "hops": hops}]
    for q in fix["queries"]:
        steps.append({"kind": "retrieve", "query": q, "doc_ids": qids.get(q, []), "frozen": True})
    grades = grade(docs)
    steps.append({"kind": "grade", "scores": {k: v["score"] for k, v in grades.items()}})
    conts = detect(docs, grades)
    for c in conts:
        steps.append({"kind": "contradict", "topic": c["topic"], "pair": c["pair"], "winner": c["winner"]})
    report = synthesize(spec["question"], docs, grades, conts)
    steps.append({"kind": "synthesize", "cited": report.split("## Citations")[-1].count("[") >= 3})
    flipped = report.split("## Citations")[-1].count("[") >= 3 and all(c.get("winner") for c in conts)
    return {
        "id": row_id,
        "verdict": "report-emitted" if flipped else "missing",
        "flipped": flipped,
        "steps": steps,
        "seconds": round(time.time() - t0, 3),
        "breakage_class": "research",
        "report": report,
        "provenance": {
            "mode": "frozen-replay",
            "fixture": os.path.basename(fixture_path),
            "pipeline": pipeline,
            "at": datetime.datetime.now(datetime.UTC).isoformat(),
        },
    }


def replay_wave(fixture_path: str, row_id: str, pipeline: str) -> dict:
    """Replay one frozen follow-up wave fixture.

    Fixture shape: {question, queries: [question, *followups], query_doc_ids,
    docs (each carrying an archived via_query tag)}. Retrieval is NOT re-run:
    each fixture query becomes a retrieve step flagged frozen:true, with
    followup:false on the initial question and followup:true on the rest
    (derived by value comparison against the fixture question, never recomputed). via_query tags are restored
    as archived. Grade -> detect -> synthesize runs via the same imports;
    flipped is computed identically to replay_fixture.
    """
    t0 = time.time()
    with open(fixture_path, encoding="utf-8") as f:
        fix = json.load(f)
    if fix.get("error"):
        raise ValueError(f"fixture {fixture_path} is marked incomplete: {fix['error']}")

    spec = intake(fix["question"])
    hops = plan_hops(spec["question"], spec["max_hops"])
    docs = fix["docs"]
    qids = fix.get("query_doc_ids", {})
    question = fix["question"]

    steps = [{"kind": "plan", "hops": hops}]
    for q in fix["queries"]:
        steps.append(
            {
                "kind": "retrieve",
                "query": q,
                "doc_ids": qids.get(q, []),
                "frozen": True,
                "followup": q != question,
            }
        )
    grades = grade(docs)
    steps.append({"kind": "grade", "scores": {k: v["score"] for k, v in grades.items()}})
    conts = detect(docs, grades)
    for c in conts:
        steps.append({"kind": "contradict", "topic": c["topic"], "pair": c["pair"], "winner": c["winner"]})
    report = synthesize(spec["question"], docs, grades, conts)
    steps.append({"kind": "synthesize", "cited": report.split("## Citations")[-1].count("[") >= 3})
    flipped = report.split("## Citations")[-1].count("[") >= 3 and all(c.get("winner") for c in conts)
    return {
        "id": row_id,
        "verdict": "report-emitted" if flipped else "missing",
        "flipped": flipped,
        "steps": steps,
        "seconds": round(time.time() - t0, 3),
        "breakage_class": "research",
        "report": report,
        "provenance": {
            "mode": "frozen-replay",
            "fixture": os.path.basename(fixture_path),
            "pipeline": pipeline,
            "at": datetime.datetime.now(datetime.UTC).isoformat(),
        },
    }


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("fixture")
    ap.add_argument("row_id")
    ap.add_argument("pipeline")
    args = ap.parse_args()
    print(json.dumps(replay_fixture(args.fixture, args.row_id, args.pipeline), ensure_ascii=False))
