"""Judge-agreement rate: does the automatic claim judge agree with humans? Owner: P2 (labels) + P1 (script).

labels/claim_labels.csv columns:  claim,listing_id,human_label      human_label in supported|unsupported|contradicted
    python -m claimcheck.eval.judge_agreement --labels labels/claim_labels.csv --llm vllm --data-dir data/processed
Prints agreement + Cohen's kappa; report BOTH in the paper (benchmark analogue: OPC/iPAR/PAR in Shopping Companion Bench).
"""
from __future__ import annotations

import argparse
import csv

from ..data_io import load_catalog
from ..llm import make_llm
from .metrics import agreement
from .score_claims import JUDGE, MAP
from ..bm25 import BM25
from ..verify import flag_injection


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels", default="labels/claim_labels.csv")
    ap.add_argument("--llm", default="mock")
    ap.add_argument("--data-dir", default="data/processed")
    a = ap.parse_args(argv)
    cat = load_catalog(a.data_dir)
    judge = make_llm(a.llm)
    pred, gold = [], []
    with open(a.labels, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if not row.get("human_label"):
                continue
            l = cat.listings.get(row["listing_id"])
            if l is None:
                continue
            rs = cat.reviews.get(l.listing_id, [])
            bm = BM25([r.text for r in rs], [r.review_id for r in rs]) if rs else None
            by_id = {r.review_id: r for r in rs}
            hits = [by_id[i] for i, s in bm.topk(row["claim"], 5) if s > 0] if bm else []
            hits = [h for h in hits if not flag_injection(h.text)]
            body = "\n".join(f"[{h.review_id}] {h.text[:500]}" for h in hits) or "(no reviews retrieved)"
            listing_txt = f"{l.title} | brand {l.brand} | price ${l.price} | colours {l.colors} | materials {l.materials}"
            d = judge.generate_json(JUDGE.format(claim=row["claim"], listing=listing_txt, reviews=body))
            pred.append(MAP.get((d or {}).get("verdict"), "unsupported"))
            gold.append(row["human_label"].strip())
    print(agreement(pred, gold))


if __name__ == "__main__":
    main()
