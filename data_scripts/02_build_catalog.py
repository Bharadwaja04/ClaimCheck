"""STEP 2: Amazon Reviews 2023 (Clothing_Shoes_and_Jewelry) -> data/processed/listings.jsonl + reviews.jsonl.

    python data_scripts/02_build_catalog.py \
        --meta data/raw/meta_Clothing_Shoes_and_Jewelry.jsonl.gz --reviews data/raw/Clothing_Shoes_and_Jewelry.jsonl.gz \
        --out data/processed --max-listings 4000 --min-reviews 10 --max-reviews 100 --seed 0

Amazon_Fashion was tried first and gives only ~920 listings (8% priced); see docs/SCHEMA_NOTES.md. Any category file works.

Download (verify the URLs/names in a browser first - this workspace could not reach these hosts):
  https://mcauleylab.ucsd.edu/public_datasets/data/amazon_2023/raw/meta_categories/meta_Amazon_Fashion.jsonl.gz
  https://mcauleylab.ucsd.edu/public_datasets/data/amazon_2023/raw/review_categories/Amazon_Fashion.jsonl.gz
  (or Hugging Face: McAuley-Lab/Amazon-Reviews-2023, configs raw_meta_Amazon_Fashion / raw_review_Amazon_Fashion)

Passes (streaming, memory-safe):
  1. meta:    keep clothing listings with a title, a parseable price, and a detectable canonical category,
              minus non-garments that only borrow a clothing word ("dress shoes", "dress watch", "T-Shirt Bra"),
              minus kids' items and non-daywear (sleepwear, swimwear, underwear, costumes, workwear, maternity): our
              shoppers are adults buying everyday clothes; minus titles that name two of our types (except
              T-shirt + shirt) or a type we do not model (jumpsuit, set, vest ...), whose category would be a guess
  2. reviews: count reviews per parent_asin for those listings
  3. select:  listings with >= min-reviews; the max-listings with the lowest seeded hash of parent_asin (a stable
              sample: a later filter change only drops the affected listings instead of reshuffling all of them);
              then collect their reviews
Keys: Listing.listing_id = parent_asin (reviews join on parent_asin, NOT asin: asin is a colour/size variant).
"""
import argparse
import hashlib
import re
from collections import Counter
from pathlib import Path

from common import first_present, iter_records
from claimcheck.data_io import write_jsonl
from claimcheck.schemas import Listing, ReviewPassage
from claimcheck.textutil import COLOR_VOCAB, MATERIAL_VOCAB, detect_categories, find_vocab, is_kids_item, parse_price

# Amazon category path, levels 2-4 (level 1 is the root, e.g. "Clothing, Shoes & Jewelry"). Hand check: 3 of the 4 wrong
# listings in 20 sat under these paths (belts, costume wings, dress shoes). Cheap to over-drop: ~116k listings are eligible.
NON_GARMENT_PATH = ("Shoes", "Watches", "Jewelry", "Accessories", "Handbags", "Luggage", "Wallets")
NON_GARMENT_TITLE = re.compile(r"\b(socks?|stays|bras?|watch(es)?|bracelets?|shoes?|sandals?|sneakers?)\b", re.I)


# Root-cause check 27 Oct: 14% of the catalog was kids' items and 8% sleepwear / swimwear / costumes / workwear; they were the
# only correct answers to 15 hard questions ("white cotton skirt" -> a baby girl's skirt). "halloween" alone is not here: it
# also names ordinary Halloween-print dresses and tees.
NON_DAYWEAR_TITLE = re.compile(r"\b(pajamas?|pyjamas?|pjs|nightgowns?|nightshirts?|sleepwear|robes?|bathrobes?|swim\w*|bikinis?|"
                               r"tankinis?|underwear|lingerie|shapewear|panties|boxers?|briefs|sleep|costumes?|cosplay|uniforms?|"
                               r"scrubs?|lab coats?|chef|hi-?vis|high visibility|safety|maternity|nursing|breastfeeding|"
                               r"diaper\w*)\b", re.I)


# Hand check round 6: the type is read from title words, so a title naming two of our types or a type we do not model lands in
# the wrong category ("Men's Dress Vest" -> dress, "Jeans Jumpsuit" -> jeans, "Sweater Dresses" -> sweater); 6 of 10 hard
# questions had such an answer. "T-shirt" + "shirt" is compatible and kept.
OTHER_TYPE_TITLE = re.compile(r"\b(jumpsuits?|rompers?|overalls?|ponchos?|vests?|scarf|scarves|belts?|sets?|outfits?|2 piece|"
                              r"two piece|\d ?pcs?|tracksuits?|sweatsuits?|bodysuits?)\b", re.I)


def is_ambiguous_type(cats: list, title: str) -> bool:
    return (len(set(cats)) > 1 and set(cats) != {"tshirt", "shirt"}) or bool(OTHER_TYPE_TITLE.search(title))


def is_non_garment(m: dict, title: str) -> bool:
    path = [str(x) for x in (m.get("categories") or [])][1:4]
    return any(w in p for p in path for w in NON_GARMENT_PATH) or bool(NON_GARMENT_TITLE.search(title))


def build_listing(m: dict, why: Counter | None = None):
    pid = m.get("parent_asin")
    title = (m.get("title") or "").strip()
    price = parse_price(m.get("price"))
    if not pid or not title or price is None:
        return None
    cats = detect_categories(title)
    if not cats:
        return None                                     # not a clothing type we model
    drop = None
    if is_non_garment(m, title):
        drop = "non-garment"                            # e.g. "dress shoes" -> dress, "Polo Ralph Lauren socks" -> polo
    elif is_kids_item(title, ([str(x) for x in (m.get("categories") or [])] + ["", ""])[1]):
        drop = "kids"                                   # department Girls / Boys / Baby, or a kids' word in the title
    elif NON_DAYWEAR_TITLE.search(title):
        drop = "non-daywear"
    elif is_ambiguous_type(cats, title):
        drop = "two types"
    if drop:
        if why is not None:
            why[drop] += 1
        return None
    features = [str(x) for x in (m.get("features") or [])]
    desc = " ".join(str(x) for x in (m.get("description") or []))
    details = m.get("details") if isinstance(m.get("details"), dict) else {}
    brand = (m.get("store") or first_present(details, ["Brand", "Manufacturer"], "") or "").strip()
    blob = " ".join([title] + features[:6])
    return Listing(listing_id=pid, title=title, brand=brand.lower(), price=price,
                   colors=find_vocab(blob, COLOR_VOCAB), materials=find_vocab(blob, MATERIAL_VOCAB),
                   category=cats[0], features=features[:8], description=desc[:1000],
                   avg_rating=m.get("average_rating"), rating_number=m.get("rating_number"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--meta", required=True)
    ap.add_argument("--reviews", required=True)
    ap.add_argument("--out", default="data/processed")
    ap.add_argument("--max-listings", type=int, default=4000)
    ap.add_argument("--min-reviews", type=int, default=10)
    ap.add_argument("--max-reviews", type=int, default=100)
    ap.add_argument("--min-review-chars", type=int, default=30)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--limit", type=int, default=0, help="read only first N rows per file (debug)")
    a = ap.parse_args()

    cand, why = {}, Counter()
    for m in iter_records(a.meta, a.limit or None):
        l = build_listing(m, why)
        if l:
            cand[l.listing_id] = l
    print(f"pass 1: {len(cand)} clothing listings with title+price+category; dropped {dict(why)}")

    counts = Counter()
    for r in iter_records(a.reviews, a.limit or None):
        pid = r.get("parent_asin")
        if pid in cand and len((r.get("text") or "")) >= a.min_review_chars:
            counts[pid] += 1
    eligible = sorted(p for p, c in counts.items() if c >= a.min_reviews)
    print(f"pass 2: {len(eligible)} listings with >= {a.min_reviews} usable reviews")
    rank = lambda p: hashlib.sha256(f"{a.seed}:{p}".encode()).hexdigest()   # noqa: E731  (stable per listing)
    keep = set(sorted(eligible, key=rank)[: a.max_listings])

    reviews = {}
    for r in iter_records(a.reviews, a.limit or None):
        pid = r.get("parent_asin")
        txt = (r.get("text") or "").strip()
        if pid in keep and len(txt) >= a.min_review_chars:
            reviews.setdefault(pid, []).append(ReviewPassage(
                review_id=f"{pid}-{len(reviews.get(pid, []))}", listing_id=pid, text=txt,
                rating=r.get("rating"), helpful_vote=int(r.get("helpful_vote") or 0),
                verified_purchase=bool(r.get("verified_purchase"))))
    rows = []
    for pid in sorted(keep):
        rs = sorted(reviews.get(pid, []), key=lambda x: -x.helpful_vote)[: a.max_reviews]
        rows += [x.to_dict() for x in rs]
    out = Path(a.out)
    nl = write_jsonl(out / "listings.jsonl", [cand[p].to_dict() for p in sorted(keep)])
    nr = write_jsonl(out / "reviews.jsonl", rows)
    cat_mix = Counter(cand[p].category for p in keep)
    print(f"wrote {nl} listings, {nr} reviews -> {out}\ncategory mix: {dict(cat_mix)}")
    print("NEXT: check price/colour/category coverage in the mix above, then run 03/04/05/06, then 07 (freeze).")


if __name__ == "__main__":
    main()
