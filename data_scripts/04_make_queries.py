"""STEP 4: build the benchmark queries from the catalog.   (OWNER: P2)

    python data_scripts/04_make_queries.py --data data/processed --n-easy 90 --n-hard 70 --n-unsat 30 --n-vague 20

Kinds written here (05 adds adversarial, 06 adds taste/persona queries):
  easy   constraint query, many listings satisfy it                    expected_action = recommend
  hard   tight constraints, 1-3 listings satisfy it (needle in stack)  expected_action = recommend
  unsat  no listing satisfies it (price below the category minimum)    expected_action = abstain
  vague  no usable constraints/taste ("something nice")                expected_action = clarify
GOLD comes from the generating SPEC (not from our parser). Every query text is round-tripped through
parse_constraints(); queries the parser cannot recover are DROPPED and counted (parser recall is printed - report it).
Splits: dev / test / sealed, stratified by kind. `sealed` is opened ONCE at the very end.
"""
import argparse
import random
from collections import Counter, defaultdict

from common import sys  # noqa: F401  (puts src/ on the path)
from claimcheck.constraints import build_brand_vocab, filter_listings, parse_constraints
from claimcheck.data_io import load_catalog, read_jsonl, write_jsonl
from claimcheck.schemas import ConstraintSet, Query

CAT_WORD = {"tshirt": "t-shirt", "polo": "polo shirt", "shirt": "shirt", "dress": "dress", "jeans": "jeans",
            "pants": "pants", "shorts": "shorts", "skirt": "skirt", "hoodie": "hoodie", "sweater": "sweater",
            "jacket": "jacket"}
VAGUE = ["something nice", "I need an outfit", "any suggestions?", "what should I buy", "show me something good",
         "I want to look good", "help me pick something", "surprise me"]
T_PRICE = ["I'm looking for a {attrs}{cat} under ${cap}", "Can you suggest a {attrs}{cat}, no more than ${cap}?",
           "Need a {attrs}{cat}, budget ${cap}", "Recommend a {attrs}{cat} below ${cap}"]


def split_assign(items, ratios, rng):
    """items: list of dicts for ONE kind. Returns list of splits aligned to a shuffled order."""
    idx = list(range(len(items)))
    rng.shuffle(idx)
    n = len(items)
    n_dev, n_sealed = round(n * ratios[0]), round(n * ratios[2])
    out = {}
    for rank, i in enumerate(idx):
        out[i] = "dev" if rank < n_dev else ("sealed" if rank >= n - n_sealed else "test")
    return [out[i] for i in range(n)]


def text_for(spec: ConstraintSet, rng, brand_excl=None):
    attrs = " ".join(spec.colors_include + spec.materials_include)
    attrs = attrs + " " if attrs else ""
    cat = CAT_WORD[spec.categories_include[0]]
    t = rng.choice(T_PRICE).format(attrs=attrs, cat=cat, cap=int(spec.max_price))
    if brand_excl:
        t += f" and not from {brand_excl}"
    return t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/processed")
    ap.add_argument("--n-easy", type=int, default=90)
    ap.add_argument("--n-hard", type=int, default=70)
    ap.add_argument("--n-unsat", type=int, default=30)
    ap.add_argument("--n-vague", type=int, default=20)
    ap.add_argument("--ratios", default="0.255,0.638,0.106", help="dev,test,sealed fractions per kind")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    cat = load_catalog(a.data)
    ls = cat.all_listings()
    vocab = build_brand_vocab(ls)
    by_cat = defaultdict(list)
    for l in ls:
        by_cat[l.category].append(l)
    cats = [c for c, v in by_cat.items() if len(v) >= 12 and c in CAT_WORD]
    if not cats:
        raise SystemExit("no category has >= 12 listings; build a bigger catalog (02)")
    ratios = [float(x) for x in a.ratios.split(",")]
    made = defaultdict(list)
    stats = Counter()

    def add(kind, spec, expected, difficulty, brand_excl=None, text=None):
        text = text or text_for(spec, rng, brand_excl)
        parsed = parse_constraints(text, vocab)
        ok = (parsed.max_price == spec.max_price and parsed.colors_include == spec.colors_include
              and parsed.materials_include == spec.materials_include and parsed.categories_include == spec.categories_include
              and parsed.brands_exclude == spec.brands_exclude)
        stats[f"{kind}_tried"] += 1
        if not ok:
            stats[f"{kind}_parser_miss"] += 1
            return False
        acc = [l.listing_id for l in filter_listings(ls, spec)]
        made[kind].append((text, spec, acc, expected, difficulty))
        return True

    # easy
    tries = 0
    while len(made["easy"]) < a.n_easy and tries < a.n_easy * 30:
        tries += 1
        c = rng.choice(cats)
        grp = by_cat[c]
        color = rng.choice([x for l in grp for x in l.colors] or [None])
        pool = [l for l in grp if (color in l.colors if color else True)]
        if len(pool) < 6:
            continue
        prices = sorted(l.price for l in pool)
        cap = round(prices[int(len(prices) * 0.7)], 0)
        spec = ConstraintSet(max_price=cap, colors_include=[color] if color else [], categories_include=[c])
        if len(filter_listings(ls, spec)) >= 5:
            add("easy", spec, "recommend", "easy")
    # hard: needle - built around one real listing
    tries = 0
    while len(made["hard"]) < a.n_hard and tries < a.n_hard * 60:
        tries += 1
        tgt = rng.choice(ls)
        if tgt.category not in CAT_WORD or not tgt.colors:
            continue
        spec = ConstraintSet(max_price=float(int(tgt.price) + 1), colors_include=[tgt.colors[0]],
                             materials_include=tgt.materials[:1], categories_include=[tgt.category])
        excl = None
        others = [b for b in {l.brand for l in by_cat[tgt.category]} if b and b != tgt.brand and b in vocab]
        if others and rng.random() < 0.4:
            excl = rng.choice(sorted(others))
            spec.brands_exclude = [excl]
        n = len(filter_listings(ls, spec))
        if 1 <= n <= 3:
            add("hard", spec, "recommend", "hard", excl)
    # unsat
    tries = 0
    while len(made["unsat"]) < a.n_unsat and tries < a.n_unsat * 30:
        tries += 1
        c = rng.choice(cats)
        grp = by_cat[c]
        color = rng.choice([x for l in grp for x in l.colors] or [None])
        lo = min(l.price for l in grp)
        if lo < 3:
            continue
        spec = ConstraintSet(max_price=float(int(lo * 0.5)), colors_include=[color] if color else [],
                             categories_include=[c])
        if not filter_listings(ls, spec):
            add("unsat", spec, "abstain", "hard")
    # vague
    for i in range(a.n_vague):
        t = VAGUE[i % len(VAGUE)]
        made["vague"].append((t, ConstraintSet(), [], "clarify", "easy"))

    rows, qn = [], 0
    for kind in ("easy", "hard", "unsat", "vague"):
        items = made[kind]
        splits = split_assign(items, ratios, rng)
        for (text, spec, acc, expected, diff), sp in zip(items, splits):
            qn += 1
            rows.append(Query(query_id=f"c{qn:04d}", split=sp, kind="vague" if kind == "vague" else "constraint",
                              turns=[text], gold_constraints=spec.to_dict(), gold_acceptable_ids=acc,
                              expected_action=expected, difficulty=diff).to_dict())
    keep = [r for r in read_jsonl(f"{a.data}/queries.jsonl") if not r["query_id"].startswith("c")]
    write_jsonl(f"{a.data}/queries.jsonl", keep + rows)
    print("queries written:", Counter((r["split"], r["kind"]) for r in rows))
    for k in ("easy", "hard", "unsat"):
        t, m = stats[f"{k}_tried"], stats[f"{k}_parser_miss"]
        print(f"parser recall on {k}: {1 - m / t:.3f}  ({m}/{t} dropped)" if t else f"{k}: none generated")
    short = {k: len(made[k]) for k in made if len(made[k]) < getattr(a, f"n_{k}")}
    if short:
        print("WARNING: could not reach requested counts (catalog too small/uniform?):", short)


if __name__ == "__main__":
    main()
