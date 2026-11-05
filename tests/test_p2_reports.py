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
