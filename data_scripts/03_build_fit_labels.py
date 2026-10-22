"""STEP 3: ModCloth + RentTheRunway -> fit_labels.jsonl and fit_claim_eval.jsonl.   (OWNER: P2)

    python data_scripts/03_build_fit_labels.py --modcloth data/raw/modcloth_final_data.json \
        --rtr data/raw/renttherunway_final_data.json --out data/processed

Kaggle: https://www.kaggle.com/datasets/rmisra/clothing-fit-dataset-for-size-recommendation
Column names below are from SECONDARY sources (a blog, not the paper or the files). Run 01_inspect_schema.py on both
files first and edit FIELD_ALIASES if reality differs. The script is alias-tolerant and prints what it matched.

Outputs
  fit_labels.jsonl      one row per review with a fit label: {source,item_id,fit(small|fit|large),review_text,...}
  fit_claim_eval.jsonl  AUTOMATIC test for the claim verifier, no human labels needed. For every item with >= 8 reviews
                        whose text mentions fit/size and where >= 60% of labels agree:
                           claim = majority label phrase           -> gold "support"
                           claim = the opposite extreme phrase      -> gold "contradict"
                        {item_id, claim, gold, reviews:[{review_id,text}]}
  This is noisy by construction (a review's text may not repeat its own fit label) - report it as a SANITY check on
  the verifier, not as the headline number.
"""
import argparse
from collections import Counter, defaultdict
from pathlib import Path

from common import first_present, iter_records
from claimcheck.data_io import write_jsonl

FIELD_ALIASES = {
    "item_id": ["item_id", "item", "product_id"],
    "fit": ["fit"],
    "review_text": ["review_text", "review", "text"],
    "review_summary": ["review_summary", "summary"],
    "size": ["size"],
    "category": ["category"],
}
FIT_NORM = {"small": "small", "fit": "fit", "large": "large", "slightly small": "small", "slightly large": "large"}
PHRASE = {"small": "This item runs small.", "fit": "This item fits true to size.", "large": "This item runs large."}
OPPOSITE = {"small": "large", "large": "small", "fit": None}
FIT_WORDS = ("small", "large", "tight", "loose", "snug", "true to size", "runs", "size", "fits", "fit ")


def load(path, source):
    rows, seen = [], Counter()
    for r in iter_records(path):
        fit = first_present(r, FIELD_ALIASES["fit"])
        fit = FIT_NORM.get(str(fit).strip().lower()) if fit is not None else None
        item = first_present(r, FIELD_ALIASES["item_id"])
        text = first_present(r, FIELD_ALIASES["review_text"], "") or ""
        if fit is None or item is None:
            seen["dropped_no_fit_or_item"] += 1
            continue
        rows.append({"source": source, "item_id": f"{source}-{item}", "fit": fit, "review_text": str(text),
                     "review_summary": str(first_present(r, FIELD_ALIASES["review_summary"], "") or ""),
                     "size": first_present(r, FIELD_ALIASES["size"]), "category": first_present(r, FIELD_ALIASES["category"])})
        seen["kept"] += 1
    print(f"{source}: {dict(seen)}")
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modcloth")
    ap.add_argument("--rtr")
    ap.add_argument("--out", default="data/processed")
    ap.add_argument("--min-reviews", type=int, default=8)
    ap.add_argument("--agree", type=float, default=0.6)
    a = ap.parse_args()
    rows = []
    if a.modcloth:
        rows += load(a.modcloth, "modcloth")
    if a.rtr:
        rows += load(a.rtr, "rtr")
    if not rows:
        raise SystemExit("give --modcloth and/or --rtr")
    out = Path(a.out)
    write_jsonl(out / "fit_labels.jsonl", rows)

    by_item = defaultdict(list)
    for r in rows:
        if any(w in r["review_text"].lower() for w in FIT_WORDS):
            by_item[r["item_id"]].append(r)
    ev = []
    for item, rs in sorted(by_item.items()):
        if len(rs) < a.min_reviews:
            continue
        c = Counter(r["fit"] for r in rs)
        label, n = c.most_common(1)[0]
        if n / len(rs) < a.agree:
            continue
        revs = [{"review_id": f"{item}-{i}", "text": r["review_text"]} for i, r in enumerate(rs)]
        ev.append({"item_id": item, "claim": PHRASE[label], "gold": "support", "reviews": revs})
        if OPPOSITE[label]:
            ev.append({"item_id": item, "claim": PHRASE[OPPOSITE[label]], "gold": "contradict", "reviews": revs})
    write_jsonl(out / "fit_claim_eval.jsonl", ev)
    print(f"wrote {len(rows)} fit-labelled reviews and {len(ev)} claim-eval rows -> {out}")


if __name__ == "__main__":
    main()
