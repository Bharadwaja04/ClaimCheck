"""P1 task 3: look at what the constraint vocabularies do on REAL titles, before the data freeze.

    python scripts/title_check.py                         # 50 random listings from data/processed/listings.jsonl
    python scripts/title_check.py --meta data/raw/meta_Clothing_Shoes_and_Jewelry.jsonl.gz --limit 200000
                                                          # also: what the category vocabulary DROPS from the raw catalog

Why the second mode matters: 02_build_catalog.py discards every title where no category is detected, so a missing
category word (e.g. "tank top") never shows up in listings.jsonl. Only the raw meta file shows what we lose.

Output = a sample to eyeball + counts + the most common words in dropped titles (candidates for new vocabulary).
Vocabulary changes in src/claimcheck/textutil.py must happen BEFORE the freeze: they change gold labels.
"""
import argparse
import json
import random
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data_scripts"))
from common import iter_records  # noqa: E402
from claimcheck.textutil import (COLOR_VOCAB, MATERIAL_VOCAB, STOPWORDS, detect_categories,  # noqa: E402
                                 find_vocab, parse_price, tokenize)


def parse_title(title: str) -> dict:
    return {"category": detect_categories(title), "colors": find_vocab(title, COLOR_VOCAB),
            "materials": find_vocab(title, MATERIAL_VOCAB)}


def sample_listings(path, n, seed):
    with open(path, encoding="utf-8") as f:          # NOT read_text().splitlines(): that also splits on U+2028 inside titles
        rows = [json.loads(x) for x in f if x.strip()]
    random.Random(seed).shuffle(rows)
    print(f"{len(rows)} listings in {path}; showing {min(n, len(rows))}\n")
    miss_color = miss_mat = 0
    for r in rows[:n]:
        p = parse_title(r["title"])
        print(f"- {r['title'][:90]}\n    parsed: cat={p['category']} colors={p['colors']} materials={p['materials']}"
              f"   stored: cat={r.get('category')} price={r.get('price')}")
    for r in rows:
        p = parse_title(r["title"])
        miss_color += not p["colors"]
        miss_mat += not p["materials"]
    print(f"\ncolour found in title: {100 * (1 - miss_color / len(rows)):.0f}% | "
          f"material found in title: {100 * (1 - miss_mat / len(rows)):.0f}%")
    print("(a low share is not a bug: many titles state no colour. Look for words you SEE in the sample but "
          "that were not parsed.)")
    changed, gone = [], []
    for r in rows:
        new = detect_categories(r["title"])
        if not new:
            gone.append(r)
        elif new[0] != r.get("category"):
            changed.append((r, new[0]))
    print(f"\nrecheck with the CURRENT vocabulary: {len(changed)} listings change category, "
          f"{len(gone)} would be dropped (no category) -> rebuild 02 if > 0")
    for r, new in changed[:15]:
        print(f"  {r.get('category')} -> {new}: {r['title'][:80]}")
    for r in gone[:5]:
        print(f"  dropped: {r['title'][:80]}")
    cats = Counter(r.get("category") for r in rows)
    print("category mix:", dict(cats.most_common()))
    top = cats.most_common(1)[0]
    if top[1] / len(rows) > 0.4:
        print(f"WARNING: '{top[0]}' is {100 * top[1] / len(rows):.0f}% of the catalog; queries will be lopsided.")


def dropped_titles(meta, limit):
    kept = dropped = no_price = 0
    words = Counter()
    examples = []
    for m in iter_records(meta, limit or None):
        title = (m.get("title") or "").strip()
        if not title:
            continue
        if parse_price(m.get("price")) is None:
            no_price += 1
            continue
        if detect_categories(title):
            kept += 1
        else:
            dropped += 1
            words.update(t for t in tokenize(title) if t not in STOPWORDS and len(t) > 2 and not t.isdigit())
            if len(examples) < 25:
                examples.append(title[:90])
    tot = kept + dropped
    print(f"with a price: {tot} | kept (category found): {kept} | dropped (no category): {dropped} "
          f"({100 * dropped / max(tot, 1):.0f}%) | no parseable price: {no_price}")
    print("\ncommon words in DROPPED titles (look for clothing types we are missing):")
    print("  " + ", ".join(f"{w}({c})" for w, c in words.most_common(60)))
    print("\nexamples of dropped titles:")
    for e in examples:
        print("  -", e)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--listings", default="data/processed/listings.jsonl")
    ap.add_argument("--meta", help="raw meta_*.jsonl(.gz): also report what the category vocabulary drops")
    ap.add_argument("--limit", type=int, default=0, help="read only the first N raw rows")
    ap.add_argument("-n", type=int, default=50)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    if Path(a.listings).exists():
        sample_listings(a.listings, a.n, a.seed)
    else:
        print(f"(no {a.listings} yet)")
    if a.meta:
        print("\n==== raw catalog: what the category vocabulary keeps and drops ====")
        dropped_titles(a.meta, a.limit)


if __name__ == "__main__":
    main()
