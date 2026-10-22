"""Hand-labelling sheet for retrieval (Recall@k / MRR ground truth). Owner: P2 labels, P3 consumes.

    python -m claimcheck.eval.retrieval_sheet make    --data-dir data/processed --n-listings 40 --out labels/retrieval_sheet.csv
    python -m claimcheck.eval.retrieval_sheet collect --sheet labels/retrieval_sheet.csv --out data/processed/retrieval_labels.jsonl

make:    for sampled listings x standard claims, POOLS the top-10 passages from BM25 (+dense if installed) so annotators
         judge a manageable, retriever-neutral set. Column `relevant`: 1 if the passage speaks to the claim (either way:
         supports OR contradicts), else 0/blank.
collect: turns the filled sheet into retrieval_labels.jsonl rows {listing_id, claim, relevant_review_ids}.
Pooling caveat (state it in the paper): passages no retriever surfaced are unjudged, which slightly favours the
retrievers in the pool. Standard practice (TREC); fine at this scale.
"""
from __future__ import annotations

import argparse
import csv
import random
from collections import defaultdict

from ..data_io import load_catalog, write_jsonl
from ..review_retrieval import BM25ReviewRetriever

CLAIMS = ["This item runs small.", "This item runs large.", "This item fits true to size.", "The fabric is soft and comfortable.",
          "The fabric feels cheap or thin.", "This item is durable and holds up after washing.",
          "The colour matches the pictures.", "This item is good value for the price."]


def make(a) -> None:
    cat = load_catalog(a.data_dir)
    rng = random.Random(a.seed)
    ids = sorted(l for l, rs in cat.reviews.items() if len(rs) >= 8)
    rng.shuffle(ids)
    retrievers = [BM25ReviewRetriever(cat)]
    try:
        from ..review_retrieval import DenseReviewRetriever
        retrievers.append(DenseReviewRetriever(cat))
    except Exception:
        print("dense retriever unavailable - pooling BM25 only (install sentence-transformers to pool both)")
    rows = []
    for lid in ids[: a.n_listings]:
        for claim in rng.sample(CLAIMS, min(a.claims_per_listing, len(CLAIMS))):
            pooled = {}
            for r in retrievers:
                for p in r.retrieve(lid, claim, 10):
                    pooled[p.review_id] = p
            for rid in sorted(pooled):
                rows.append([lid, claim, rid, pooled[rid].text[:400].replace("\n", " "), ""])
    rng.shuffle(rows)
    rows.sort(key=lambda r: (r[0], r[1]))
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["listing_id", "claim", "review_id", "review_text", "relevant"])
        w.writerows(rows)
    print(f"wrote {len(rows)} passages to judge -> {a.out}")


def collect(a) -> None:
    rel = defaultdict(list)
    seen = set()
    with open(a.sheet, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            key = (row["listing_id"], row["claim"])
            seen.add(key)
            if str(row.get("relevant", "")).strip() in ("1", "y", "yes", "true"):
                rel[key].append(row["review_id"])
    out = [{"listing_id": k[0], "claim": k[1], "relevant_review_ids": rel.get(k, [])} for k in sorted(seen)]
    out = [o for o in out if o["relevant_review_ids"]]          # queries with no relevant passage can't score recall
    write_jsonl(a.out, out)
    print(f"wrote {len(out)} labelled (listing, claim) rows -> {a.out}")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make")
    m.add_argument("--data-dir", default="data/processed")
    m.add_argument("--n-listings", type=int, default=40)
    m.add_argument("--claims-per-listing", type=int, default=3)
    m.add_argument("--out", default="labels/retrieval_sheet.csv")
    m.add_argument("--seed", type=int, default=0)
    c = sub.add_parser("collect")
    c.add_argument("--sheet", default="labels/retrieval_sheet.csv")
    c.add_argument("--out", default="data/processed/retrieval_labels.jsonl")
    a = ap.parse_args(argv)
    make(a) if a.cmd == "make" else collect(a)


if __name__ == "__main__":
    main()
