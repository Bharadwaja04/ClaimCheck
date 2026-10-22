"""STEP 7: FREEZE the data. Run ONCE, by the data owner (P2), after P1+P3 have reviewed a sample.   (OWNER: P2)

    python data_scripts/07_freeze.py --data data/processed

Writes data/processed/FROZEN.json = hash of listings/reviews/queries/personas/overlays + per-split counts.
After the freeze:
  * the harness refuses to run if the files no longer match (so nobody tunes on a different test set by accident)
  * results made before the freeze are marked 'unfrozen' and excluded from the final tables
  * the hash goes in every results manifest - a result can always be traced to the exact data it was computed on
To change the data later you must re-freeze AND re-run every affected config. Do not do this after 12 Nov.
"""
import argparse
import json
import time
from collections import Counter

from common import sys  # noqa: F401
from claimcheck.data_io import load_queries
from claimcheck.eval.harness import dataset_hash
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/processed")
    a = ap.parse_args()
    d = Path(a.data)
    qs = load_queries(d)
    if not qs:
        raise SystemExit("no queries - run 04/05/06 first")
    missing = [q.query_id for q in qs if not q.split]
    if missing:
        raise SystemExit(f"queries without split: {missing[:5]}")
    info = {"dataset_hash": dataset_hash(d), "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "counts": {f"{s}/{k}": n for (s, k), n in sorted(Counter((q.split, q.kind) for q in qs).items())},
            "per_split": dict(Counter(q.split for q in qs))}
    (d / "FROZEN.json").write_text(json.dumps(info, indent=2))
    print(json.dumps(info, indent=2))
    print("\nCommit FROZEN.json, queries.jsonl, personas.jsonl, overlay_*.jsonl. Upload listings/reviews to a Kaggle "
          "dataset (too big for git) and put its slug in README.")


if __name__ == "__main__":
    main()
