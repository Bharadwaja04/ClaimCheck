"""Build the human-labelling sheet for judge-agreement and claim-support accuracy. Owner: P2 labels, P1 runs this.

    python -m claimcheck.eval.make_label_sheet --results results --split dev --data-dir data/processed --n 150
Samples claims from the independently-scored runs, balanced across configs, and writes labels/claim_labels.csv with
columns: claim, listing_id, config, query_id, evidence, human_label.
The judge's own verdict is deliberately NOT in the sheet (annotators must not be anchored by it).
human_label values: supported | unsupported | contradicted. FACT claims (price/brand/colour/material) are judged against the
listing facts shown in `evidence`; EXPERIENCE claims (fit/comfort/durability) ONLY against the reviews shown.
Two people should label the same 30 rows; report their agreement too (it bounds how good any judge can look).
"""
from __future__ import annotations

import argparse
import csv
import random
from collections import defaultdict
from pathlib import Path

from ..bm25 import BM25
from ..data_io import load_catalog, read_jsonl


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="results")
    ap.add_argument("--split", default="dev")
    ap.add_argument("--data-dir", default="data/processed")
    ap.add_argument("--n", type=int, default=150)
    ap.add_argument("--out", default="labels/claim_labels.csv")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    cat = load_catalog(a.data_dir)
    pool = defaultdict(list)
    for f in sorted((Path(a.results) / a.split).glob("*/*.scored.jsonl")):
        for r in read_jsonl(f):
            for c in (r.get("extra") or {}).get("scored_claims") or []:
                pool[r["config"]].append((c["text"], r["final_listing_id"], r["config"], r["query_id"]))
    if not pool:
        raise SystemExit("no scored claims found: run harness then score_claims first")
    rng = random.Random(a.seed)
    per = max(1, a.n // len(pool))
    rows = []
    for cfgname, items in sorted(pool.items()):
        rng.shuffle(items)
        rows += items[:per]
    rng.shuffle(rows)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["claim", "listing_id", "config", "query_id", "evidence", "human_label"])
        for claim, lid, c, qid in rows:
            l = cat.listings.get(lid)
            rs = cat.reviews.get(lid, [])
            hits = []
            if rs:
                bm = BM25([r.text for r in rs], [r.review_id for r in rs])
                by = {r.review_id: r for r in rs}
                hits = [by[i].text[:300] for i, s in bm.topk(claim, 3) if s > 0]
            ev = (f"LISTING: {l.title} | {l.brand} | ${l.price} | {l.colors} | {l.materials}" if l else "LISTING: ?") + \
                 " || REVIEWS: " + " | ".join(hits)
            w.writerow([claim, lid, c, qid, ev, ""])
    print(f"wrote {len(rows)} rows to {a.out}")


if __name__ == "__main__":
    main()
