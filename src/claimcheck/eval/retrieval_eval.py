"""Retrieval quality in isolation: Recall@k and MRR of the review retrievers. Owner: P3.

data/processed/retrieval_labels.jsonl rows: {"listing_id","claim","relevant_review_ids":[...]}
    python -m claimcheck.eval.retrieval_eval --data-dir data/processed --k 5
This decides BM25 vs dense BEFORE the ablations: whichever wins here is the retriever the ladder uses (config F-BM25
then measures what that choice is worth end-to-end).
"""
from __future__ import annotations

import argparse

from ..data_io import load_catalog, read_jsonl
from ..review_retrieval import make_retriever
from .metrics import recall_at_k, reciprocal_rank


def evaluate(kind: str, cat, labels: list, k: int) -> dict:
    ret = make_retriever(kind, cat)
    rec, rr = [], []
    for row in labels:
        rel = set(row["relevant_review_ids"])
        ranked = [r.review_id for r in ret.retrieve(row["listing_id"], row["claim"], k)]
        r1 = recall_at_k(ranked, rel, k)
        if r1 is not None:
            rec.append(r1)
            rr.append(reciprocal_rank(ranked, rel))
    n = len(rec)
    return {"retriever": kind, "n": n, f"recall@{k}": sum(rec) / n if n else None, "MRR": sum(rr) / n if n else None}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data/processed")
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--retrievers", default="bm25,dense")
    a = ap.parse_args(argv)
    cat = load_catalog(a.data_dir)
    labels = read_jsonl(f"{a.data_dir}/retrieval_labels.jsonl")
    for kind in a.retrievers.split(","):
        print(evaluate(kind, cat, labels, a.k))


if __name__ == "__main__":
    main()
