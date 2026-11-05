"""Live follow-up capture (wave-harness Task 1).

Runs the P2 loop's RETRIEVAL sequence through PUBLIC p2 functions and
archives the resulting doc sets (with per-doc via_query tags) as
trials/fixtures/frozen-followup-q{N}.json for frozen replay.

Mirror of p2_research.loop.research retrieval block (p2 head recorded in
the commit body):
    loop:  spec, steps = intake(question), []
           hops = plan_hops(spec["question"], spec["max_hops"])
           queries = [spec["question"]]
           _tag(got, query, overwrite)  # setdefault on new, overwrite on dup iff flag
           for q in queries: retrieve(q, live) + _tag(overwrite=False)
           explicit = for_question(spec["question"])
           if explicit: for fq in explicit[:2]: retrieve(fq, live) + _tag(overwrite=True)
           else: gap wave via grade/content_terms/excerpt/missing_facets,
                 fq = question + facet, retrieve + _tag(overwrite=True)

Capture runs from p2-research semantics: P2_CACHE=0 forced (fresh bytes,
never cache re-archival), P2_SEARCH_PRIMARY=exa forced. Cap: 3 initial +
6 follow-up live searches + configured enrichment. Transient failure:
retry once per query, then STOP with the error noted; partial fixtures
are NEVER written as complete (failure raises, no file written).

p2 is src-layout, not installed: sys.path-insert to the p2-research src
tree (same as trials/replay_p2.py); p2 code is never copied into p12.
"""

from __future__ import annotations

import datetime
import json
import os
import sys
import time

# Forced capture semantics (plan caps): fresh bytes, exa primary.
os.environ["P2_CACHE"] = "0"
os.environ["P2_SEARCH_PRIMARY"] = "exa"

sys.path.insert(0, "/home/cmr/dev/ai-eng/p2-research/src")

from p2_research.followups import for_question  # noqa: E402
from p2_research.grade import grade  # noqa: E402
from p2_research.intake import intake  # noqa: E402
from p2_research.plan_hops import content_terms, missing_facets, plan_hops  # noqa: E402
from p2_research.retrieve import retrieve  # noqa: E402
from p2_research.synthesize import ANSWER_TOP_N, MIN_CITE_SCORE, excerpt  # noqa: E402

MAX_INITIAL = 3
MAX_FOLLOWUP = 6


def _retrieve_once(query: str) -> list[dict]:
    """One live retrieve with a single retry on transient failure."""
    try:
        return retrieve(query, live=True)
    except RuntimeError:
        time.sleep(2)
        return retrieve(query, live=True)


def capture(question_id: str, question: str) -> dict:
    """Mirror loop.research retrieval block; return the fixture dict."""
    # loop: spec, steps = intake(question), []
    spec = intake(question)
    # loop: hops = plan_hops(spec["question"], spec["max_hops"])
    hops = plan_hops(spec["question"], spec["max_hops"])
    # loop: queries = [spec["question"]]
    queries = [spec["question"]]
    docs: list[dict] = []
    by_id: dict[str, dict] = {}

    # loop: def _tag(got, query, overwrite)
    def _tag(got: list[dict], query: str, overwrite: bool) -> None:
        for d in got:
            if d["id"] not in by_id:
                d.setdefault("via_query", query)
                by_id[d["id"]] = d
                docs.append(d)
            elif overwrite:
                by_id[d["id"]]["via_query"] = query

    query_doc_ids: dict[str, list[str]] = {}
    # loop: for q in queries: got = retrieve(q, live=live); _tag(got, q, overwrite=False)
    for q in queries:
        got = _retrieve_once(q)
        query_doc_ids[q] = [d["id"] for d in got]
        _tag(got, q, overwrite=False)
    # loop: explicit = for_question(spec["question"])
    explicit = for_question(spec["question"])
    fired: list[str] = []
    if explicit:
        # loop: for fq in explicit[:2]: retrieve(fq) + _tag(overwrite=True)
        for fq in explicit[:2]:
            got = _retrieve_once(fq)
            fired.append(fq)
            query_doc_ids[fq] = [d["id"] for d in got]
            _tag(got, fq, overwrite=True)
    else:
        # loop gap wave: grade -> scored blobs -> missing_facets[:2],
        # fq = f"{question} {facet}", retrieve + _tag(overwrite=True)
        grades = grade(docs)
        terms = content_terms(spec["question"])
        scored_now = [d for d in docs if ((grades.get(d["id"], {}) or {}).get("score") or 0) >= MIN_CITE_SCORE]
        scored_now.sort(key=lambda d: -(((grades.get(d["id"], {}) or {}).get("score")) or 0))
        blobs = [excerpt(d["text"], query_terms=tuple(terms)) for d in scored_now[:ANSWER_TOP_N]]
        for f in missing_facets(spec["question"], blobs)[:2]:
            fq = f"{spec['question']} {f}"
            got = _retrieve_once(fq)
            fired.append(fq)
            query_doc_ids[fq] = [d["id"] for d in got]
            _tag(got, fq, overwrite=True)
    return {
        "question_id": question_id,
        "question": spec["question"],
        "captured_at": datetime.datetime.now(datetime.UTC).isoformat(),
        "plan_hops": hops,
        "queries": queries + fired,
        "query_doc_ids": query_doc_ids,
        "docs": docs,
    }


QUESTIONS = [
    ("p2-q1-playwright-sandbox",
     "In playwright-python, does the chromium_sandbox launch option default to False, and what is the practical difference between passing None versus False when running Chromium as root inside Docker?"),
    ("p2-q2-ruff-f821",
     "What does Ruff rule F821 (undefined-name) detect, and what are the documented ways to resolve or suppress it for names that are only defined under TYPE_CHECKING or in a platform-specific branch?"),
    ("p2-q3-mcp-tools",
     "What is the Model Context Protocol (MCP), and how does an MCP server expose tools to an LLM client at the protocol level?"),
]


def main() -> None:
    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")
    assert len(QUESTIONS) <= MAX_INITIAL, "cap: at most 3 initial searches"
    total_followups = 0
    for i, (qid, question) in enumerate(QUESTIONS, start=1):
        fix = capture(qid, question)
        n_follow = len(fix["queries"]) - 1
        total_followups += n_follow
        assert total_followups <= MAX_FOLLOWUP, "cap: at most 6 follow-up searches"
        # Content checks (plan Task 1 step 4).
        assert len(fix["queries"]) >= 2, f"fixture q{i}: need initial + >=1 follow-up"
        assert all(len(q.split()) > 1 for q in fix["queries"]), "zero single-word queries"
        assert set(fix["query_doc_ids"]) == set(fix["queries"]), "query_doc_ids covers all queries"
        for d in fix["docs"]:
            assert d.get("text", "").strip(), f"fixture q{i}: empty doc text: {d.get('id')}"
            assert d.get("via_query"), f"fixture q{i}: via_query unset: {d.get('id')}"
        path = os.path.join(out_dir, f"frozen-followup-q{i}.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(fix, f, ensure_ascii=False, indent=1)
        print(f"q{i}: {len(fix['docs'])} docs, {len(fix['queries'])} queries -> {path}")
        for q in fix["queries"]:
            print(f"  query[{len(q.split())}w]: {q[:100]}")


if __name__ == "__main__":
    main()
