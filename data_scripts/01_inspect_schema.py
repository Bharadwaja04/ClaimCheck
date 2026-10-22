"""STEP 1 (do this first, on Kaggle, before anything else): look at the REAL files.

    python data_scripts/01_inspect_schema.py PATH [--n 20000]

Prints, for the first N records: every key, how often it is present/non-null, its Python types, and one example.
For Amazon meta files it also reports how many rows have a parseable price (we need price for budget constraints).
Paste the output into docs/SCHEMA_NOTES.md and fix the aliases in 02/03 if names differ from what the plan assumes.

Expected (from the official Amazon Reviews 2023 page):
  reviews: rating,title,text,images,asin,parent_asin,user_id,timestamp,helpful_vote,verified_purchase
  meta:    main_category,title,average_rating,rating_number,features,description,price,images,videos,store,categories,
           details,parent_asin,bought_together
Expected (UNVERIFIED, from secondary sources) for ModCloth / RentTheRunway: fit, size, review_text, review_summary,
  category, height, bust size/bra size, weight, body type, rented for, item_id, user_id, rating, ...
"""
import argparse
from collections import Counter, defaultdict

from common import iter_records
from claimcheck.textutil import parse_price


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--n", type=int, default=20000)
    a = ap.parse_args()
    present, types, example = Counter(), defaultdict(Counter), {}
    n = priced = 0
    for r in iter_records(a.path, a.n):
        n += 1
        for k, v in r.items():
            if v not in (None, "", [], {}):
                present[k] += 1
                example.setdefault(k, str(v)[:80])
            types[k][type(v).__name__] += 1
        if "price" in r and parse_price(r.get("price")) is not None:
            priced += 1
    print(f"{a.path}: {n} records read\n")
    print(f"{'field':28s} {'non-null %':>10s}  types / example")
    for k in sorted(types, key=lambda k: -present[k]):
        print(f"{k:28s} {100 * present[k] / n:9.1f}%  {dict(types[k])}  e.g. {example.get(k, '')!r}")
    if "price" in types:
        print(f"\nparseable price: {priced}/{n} = {100 * priced / max(n, 1):.1f}%")
        print("-> if this is low, the budget-constraint pool is small: raise --max-listings or filter harder.")


if __name__ == "__main__":
    main()
