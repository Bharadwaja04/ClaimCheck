"""P1: study the processed data before the freeze. Read-only; prints a plain report.

    python scripts/data_profile.py --data data/processed            # print
    python scripts/data_profile.py --data data/processed --out docs/DATA_PROFILE.md

Sections: listings, reviews, queries (by split/kind), how many catalog items satisfy each query's gold constraints,
gold labels recomputed from the catalog, and how well OUR constraint parser reproduces the gold constraints from the
query text (per constraint type). Nothing here reads results or touches queries.jsonl.
"""
import argparse
import io
import statistics as st
import sys
from collections import Counter, defaultdict
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from claimcheck.constraints import build_brand_vocab, filter_listings, parse_constraints  # noqa: E402
from claimcheck.data_io import file_sha256, load_catalog, load_personas, load_queries  # noqa: E402
from claimcheck.schemas import ConstraintSet  # noqa: E402


def pct(n, d):
    return f"{100 * n / d:.0f}%" if d else "n/a"


def quantiles(xs):
    xs = sorted(xs)
    if not xs:
        return "n/a"
    q = lambda p: xs[min(len(xs) - 1, int(p * len(xs)))]
    return f"min {xs[0]:.0f} | p25 {q(.25):.0f} | median {q(.5):.0f} | p75 {q(.75):.0f} | max {xs[-1]:.0f}"


def section(t):
    print(f"\n## {t}\n")


def listings_section(cat):
    ls = cat.all_listings()
    section(f"Listings ({len(ls)})")
    cats = Counter(l.category for l in ls)
    print("category mix: " + ", ".join(f"{c} {n} ({pct(n, len(ls))})" for c, n in cats.most_common()))
    top, n = cats.most_common(1)[0]
    if n / len(ls) > 0.4:
        print(f"WARNING: '{top}' is {pct(n, len(ls))} of the catalog.")
    prices = [l.price for l in ls if l.price]
    print(f"price (USD): {quantiles(prices)}")
    print(f"colour known: {pct(sum(bool(l.colors) for l in ls), len(ls))} | material known: "
          f"{pct(sum(bool(l.materials) for l in ls), len(ls))} | brand known: {pct(sum(bool(l.brand) for l in ls), len(ls))}")
    print("colour known per category: " + ", ".join(
        f"{c} {pct(sum(bool(l.colors) for l in ls if l.category == c), n)}" for c, n in cats.most_common()))
    brands = Counter(l.brand for l in ls if l.brand)
    print(f"distinct brands: {len(brands)}; top: " + ", ".join(f"{b} {n}" for b, n in brands.most_common(8)))
    dup = [t for t, n in Counter(l.title.lower() for l in ls).items() if n > 1]
    print(f"duplicate titles: {len(dup)}")


def reviews_section(cat):
    section("Reviews")
    counts = [len(cat.reviews.get(i, [])) for i in cat.listings]
    lens = [len(r.text) for rs in cat.reviews.values() for r in rs]
    print(f"{sum(counts)} reviews; per listing: {quantiles(counts)}; listings with none: {sum(c == 0 for c in counts)}")
    print(f"review length (chars): {quantiles(lens)}  (long reviews make select/verify prompts slower)")


def queries_section(qs, cat, personas):
    section(f"Queries ({len(qs)})")
    by = Counter((q.split, q.kind) for q in qs)
    kinds = sorted({q.kind for q in qs})
    print("| split | " + " | ".join(kinds) + " | total |\n|---|" + "---|" * (len(kinds) + 1))
    for sp in ("dev", "test", "sealed"):
        row = [by[(sp, k)] for k in kinds]
        print(f"| {sp} | " + " | ".join(map(str, row)) + f" | {sum(row)} |")
    print("\nexpected action: " + str(dict(Counter(q.expected_action for q in qs))))
    print("difficulty: " + str(dict(Counter(q.difficulty for q in qs))))
    adv = Counter((q.split, (q.adversarial or {}).get("type")) for q in qs if q.adversarial)
    print("adversarial by split/type: " + str(dict(sorted(adv.items(), key=str))))
    small = [(sp, t, n) for (sp, t), n in adv.items() if n < 5]
    if small:
        print("NOTE: adversarial cells under 5 queries (too few for a per-type statement): " +
              ", ".join(f"{sp}/{t}={n}" for sp, t, n in sorted(small, key=str)))
    nt = Counter(len(ConstraintSet.from_dict(q.gold_constraints).active_types()) for q in qs if q.kind == "constraint")
    print("active constraint types per constraint query: " + str(dict(sorted(nt.items()))))
    ptypes = Counter(t for q in qs for t in ConstraintSet.from_dict(q.gold_constraints).active_types())
    print("queries using each type: " + str(dict(ptypes)))
    print(f"personas: {len(personas)}; persona queries: {sum(q.kind == 'taste' for q in qs)}")


def pool_section(qs, cat):
    section("How many catalog items satisfy each query's gold constraints")
    ls = cat.all_listings()
    sizes = defaultdict(list)
    mismatch, recommend_empty, abstain_nonempty = [], [], []
    for q in qs:
        cs = ConstraintSet.from_dict(q.gold_constraints)
        if cs.is_empty():
            continue
        ok = {l.listing_id for l in filter_listings(ls, cs)}
        sizes[(q.kind, q.difficulty)].append(len(ok))
        if q.kind == "constraint" and ok != set(q.gold_acceptable_ids):
            mismatch.append(q.query_id)
        if q.expected_action == "recommend" and q.kind == "constraint" and not q.gold_acceptable_ids:
            recommend_empty.append(q.query_id)
        if q.expected_action == "abstain" and q.kind == "constraint" and ok:
            abstain_nonempty.append(q.query_id)
    for k, v in sorted(sizes.items()):
        print(f"- {k[0]}/{k[1]}: {len(v)} queries; matching items: {quantiles(v)}; "
              f"queries with <= 3 matches: {sum(x <= 3 for x in v)}")
    print(f"\ngold_acceptable_ids differs from recomputing with the CURRENT code: {len(mismatch)} {mismatch[:10]}")
    print(f"'recommend' constraint queries with no acceptable listing: {len(recommend_empty)} {recommend_empty[:10]}")
    print(f"'abstain' constraint queries that DO have satisfying listings: {len(abstain_nonempty)} {abstain_nonempty[:10]}")
    print("(if the first line is > 0, the vocabulary changed after the labels were made: regenerate 04 before freeze)")


def parser_section(qs, cat):
    section("Does our constraint parser reproduce the gold constraints from the query text?")
    bv = build_brand_vocab(cat.all_listings())
    tot, ok = Counter(), Counter()
    bad = defaultdict(list)
    for q in qs:
        if q.kind != "constraint":
            continue
        gold = ConstraintSet.from_dict(q.gold_constraints)
        got = parse_constraints(" ".join(q.turns), bv)
        checks = {
            "price": (gold.max_price, gold.min_price) == (got.max_price, got.min_price),
            "brand": (set(gold.brands_include), set(gold.brands_exclude)) == (set(got.brands_include), set(got.brands_exclude)),
            "colour": (set(gold.colors_include), set(gold.colors_exclude)) == (set(got.colors_include), set(got.colors_exclude)),
            "material": (set(gold.materials_include), set(gold.materials_exclude)) == (set(got.materials_include), set(got.materials_exclude)),
            "category": set(gold.categories_include) == set(got.categories_include),
        }
        for t in gold.active_types():
            tot[t] += 1
            ok[t] += checks[t]
            if not checks[t]:
                bad[t].append(q.query_id)
        for t, good in checks.items():           # false positives: parser finds a type the gold does not have
            if t not in gold.active_types() and not good:
                tot["extra:" + t] += 1
                bad["extra:" + t].append(q.query_id)
    for t in sorted(tot):
        if t.startswith("extra:"):
            print(f"- {t}: parser invents a constraint in {tot[t]} queries {bad[t][:8]}")
        else:
            print(f"- {t}: {ok[t]}/{tot[t]} = {pct(ok[t], tot[t])} exact match"
                  + (f"; misses {bad[t][:8]}" if bad[t] else ""))
    print("\n(gold comes from the generator, the parser from query text: a miss is either a parser gap or a "
          "generator quirk. Read 3 of each before changing anything.)")


def freeze_section(d):
    section("Freeze")
    fz = Path(d) / "FROZEN.json"
    if not fz.exists():
        fz = Path("FROZEN.json")
    print(f"FROZEN.json: {'found at ' + str(fz) if fz.exists() else 'not found (not frozen yet)'}")
    for f in ("listings.jsonl", "reviews.jsonl", "queries.jsonl", "personas.jsonl"):
        p = Path(d) / f
        if p.exists():
            print(f"- {f}: sha256 {file_sha256(p)[:16]}...")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/processed")
    ap.add_argument("--out")
    a = ap.parse_args()
    buf = io.StringIO()
    with redirect_stdout(buf):
        print(f"# Data profile: {a.data}")
        cat = load_catalog(a.data)
        qs = load_queries(a.data)
        personas = load_personas(a.data) if (Path(a.data) / "personas.jsonl").exists() else {}
        listings_section(cat)
        reviews_section(cat)
        queries_section(qs, cat, personas)
        pool_section(qs, cat)
        parser_section(qs, cat)
        freeze_section(a.data)
    text = buf.getvalue()
    print(text)
    if a.out:
        Path(a.out).write_text(text)


if __name__ == "__main__":
    main()
