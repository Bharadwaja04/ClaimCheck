"""Gender filter check (no model, no GPU). AFTER-FREEZE extension; the reported results never use it.

For template requests such as "black t-shirt for men", take the top-20 candidate pool (the same pool the pipeline
builds) with the constraint filter on, once WITHOUT and once WITH the gender filter, and count how many pool items
name the OPPOSITE gender in their title.

  python scripts/gender_check.py --listings data/processed/listings.jsonl --out results/gender_check.md
"""
import argparse, itertools, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from claimcheck.candidates import CandidateIndex  # noqa: E402
from claimcheck.constraints import build_brand_vocab, filter_listings, parse_constraints  # noqa: E402
from claimcheck.schemas import Listing  # noqa: E402
from claimcheck.textutil import listing_gender  # noqa: E402

CATS = ["t-shirt", "shirt", "polo shirt", "jacket", "pants", "shorts", "jeans", "sweater", "hoodie", "dress"]
COLOURS = ["black", "blue", "red", "white", "grey"]
OPP = {"men": "women", "women": "men"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--listings", default="data/processed/listings.jsonl")
    ap.add_argument("--out", default="results/gender_check.md")
    a = ap.parse_args()
    ls = [Listing.from_dict(json.loads(l)) for l in open(a.listings) if l.strip()]
    idx, bv = CandidateIndex(ls), build_brand_vocab(ls)
    rows = {"men": [0, 0, 0, 0, 0], "women": [0, 0, 0, 0, 0]}   # requests, pool items off, opposite off, pool on, opposite on
    empty = {"men": 0, "women": 0}
    for g, cat, col in itertools.product(["men", "women"], CATS, COLOURS):
        q = f"{col} {cat} for {g}"
        out = []
        for flag in (False, True):
            cs = parse_constraints(q, bv, genders=flag)
            allowed = {l.listing_id for l in filter_listings(ls, cs)}
            pool = idx.search(q, 20, allowed) if allowed else []
            out.append(pool)
        off, on = out
        if not off:
            continue                                    # nothing exists for this colour+category: skip
        r = rows[g]
        r[0] += 1
        r[1] += len(off); r[2] += sum(listing_gender(l.title) == OPP[g] for l in off)
        r[3] += len(on);  r[4] += sum(listing_gender(l.title) == OPP[g] for l in on)
        empty[g] += (not on)
    lines = ["# Gender filter check (no model, after-freeze extension)", "",
             f"Requests of the form '<colour> <category> for <men|women>' (5 colours x 10 categories; a request is kept if "
             f"the constraint filter alone leaves candidates). Top-20 pool, constraint filter on; the pool items whose title "
             f"names the opposite gender are counted.", "",
             "| Request | requests | pool items, no gender filter | opposite gender | pool items, gender filter | opposite gender | requests left with no candidate |",
             "|---|---|---|---|---|---|---|"]
    for g in ("men", "women"):
        r = rows[g]
        p0 = 100 * r[2] / r[1] if r[1] else 0
        p1 = 100 * r[4] / r[3] if r[3] else 0
        lines.append(f"| for {g} | {r[0]} | {r[1]} | {r[2]} ({p0:.1f}%) | {r[3]} | {r[4]} ({p1:.1f}%) | {empty[g]} |")
    Path(a.out).write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
