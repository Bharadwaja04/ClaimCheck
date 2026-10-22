"""Automatic sanity test of the claim verifier using ModCloth/RentTheRunway fit labels. Owner: P3.

data/processed/fit_claim_eval.jsonl (from data_scripts/03) rows: {item_id, claim, gold: support|contradict, reviews:[...]}
    python -m claimcheck.eval.fit_verifier_eval --data-dir data/processed --llm vllm --retriever bm25 --limit 200
Reports accuracy on support-vs-contradict and the rate of 'insufficient' (verifier abstaining on evidence that exists).
NOISY by construction: a review's text does not always repeat its own fit label. Use as a sanity check next to the
human-labelled judge-agreement number, not instead of it.
"""
from __future__ import annotations

import argparse
from collections import Counter

from ..bm25 import BM25
from ..data_io import read_jsonl
from ..llm import make_llm
from ..schemas import ReviewPassage
from ..verify import verify_claim


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data/processed")
    ap.add_argument("--llm", default="mock")
    ap.add_argument("--limit", type=int, default=200)
    ap.add_argument("--k", type=int, default=5)
    a = ap.parse_args(argv)
    llm = make_llm(a.llm)
    rows = read_jsonl(f"{a.data_dir}/fit_claim_eval.jsonl")[: a.limit]
    c = Counter()
    for row in rows:
        rs = [ReviewPassage(review_id=r["review_id"], listing_id=row["item_id"], text=r["text"]) for r in row["reviews"]]
        bm = BM25([r.text for r in rs], [r.review_id for r in rs])
        by = {r.review_id: r for r in rs}
        ev = [by[i] for i, s in bm.topk(row["claim"], a.k) if s > 0]
        verdict, _, _ = verify_claim(llm, row["claim"], ev)
        c[(row["gold"], verdict)] += 1
    n = sum(c.values())
    decided = sum(v for (g, p), v in c.items() if p != "insufficient")
    correct = sum(v for (g, p), v in c.items() if g == p)
    print({"n": n, "accuracy_all": correct / n if n else None,
           "accuracy_when_decided": (correct / decided) if decided else None,
           "insufficient_rate": sum(v for (g, p), v in c.items() if p == "insufficient") / n if n else None,
           "confusion": {f"{g}->{p}": v for (g, p), v in sorted(c.items())}})


if __name__ == "__main__":
    main()
