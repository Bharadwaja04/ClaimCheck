"""Real-model check of the components still to tune: clarify, taste, aspects, trade-off. Owner: P3. Dev data only.

    python -m claimcheck.eval.component_check --data-dir <data> --llm vllm --l4 results/dev/L4/p2.jsonl --out components.jsonl
Saves every result and prints what to read. For tuning prompts (docs/PROMPT_LOG.md), not an official result.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict

from ..aspects import MAX_REVIEWS, extract_aspects
from ..data_io import load_catalog, read_jsonl
from ..llm import make_llm
from ..schemas import TasteProfile
from ..taste import clarify_check, update_taste
from ..tradeoff import explain_tradeoff

N_ASPECT_LISTINGS = 40
N_COVERAGE_LISTINGS = 15
N_TRADEOFFS = 20
_NUMBER = re.compile(r"\d+(?:\.\d+)?")


def check_clarify(llm, queries: list):
    for q in queries:
        vague, question = clarify_check(llm, q["turns"][0], TasteProfile(shopper_id=q["query_id"]))
        yield {"part": "clarify", "query_id": q["query_id"], "kind": q["kind"], "message": q["turns"][0],
               "expected_vague": q["expected_action"] == "clarify", "vague": vague, "question": question}


def check_taste(llm, queries: list):
    for q in queries:
        if not q.get("persona_id"):
            continue
        p = TasteProfile(shopper_id=q["persona_id"])
        for turn in q["turns"]:
            p = update_taste(llm, p, turn)
        yield {"part": "taste", "query_id": q["query_id"], "turns": q["turns"], "profile": p.to_dict()}


def _stable_sample(reviews: list, n: int) -> list:
    """A sample that ignores helpful votes, to see whether the most-helpful reviews tell a different story."""
    return sorted(reviews, key=lambda r: r.review_id)[:: max(1, len(reviews) // n)][:n]


def check_aspects(llm, cat, listing_ids: list):
    rows = [i for i in listing_ids if i in cat.listings][:N_ASPECT_LISTINGS]
    for lid in rows:
        rs = cat.reviews.get(lid, [])
        asp = extract_aspects(llm, lid, rs, None)
        yield {"part": "aspects", "listing_id": lid, "title": cat.listings[lid].title, "avg_rating": cat.listings[lid].avg_rating,
               "n_reviews": len(rs), "stars_used": _mean_stars(rs), "aspects": [a.to_dict() for a in asp]}
    big = sorted((i for i in cat.listings if len(cat.reviews.get(i, [])) >= 100), key=lambda i: i)[:: 1]
    wanted = [i for i in rows if len(cat.reviews.get(i, [])) >= 3 * MAX_REVIEWS] + big
    for lid in list(dict.fromkeys(wanted))[:N_COVERAGE_LISTINGS]:
        rs = cat.reviews[lid]
        helpful = extract_aspects(llm, lid, rs, None)
        other = extract_aspects(llm, lid, _stable_sample(rs, MAX_REVIEWS), None)
        yield {"part": "coverage", "listing_id": lid, "n_reviews": len(rs), "helpful": {a.aspect: a.sentiment for a in helpful},
               "other": {a.aspect: a.sentiment for a in other}}


def _mean_stars(reviews: list):
    stars = [r.rating for r in reviews if r.rating is not None]
    return sum(stars) / len(stars) if stars else None


def invented_numbers(note: str, a, b) -> list:
    known = set(_NUMBER.findall(f"{a.title} {a.price} {a.avg_rating} {a.rating_number} {b.title} {b.price} {b.avg_rating} {b.rating_number}"))
    return [n for n in _NUMBER.findall(note or "") if n not in known]


def check_tradeoff(llm, cat, l4_runs: list):
    done = 0
    for run in l4_runs:
        ids = [i for i in run.get("candidate_ids") or [] if i in cat.listings][:2]
        if len(ids) < 2:
            continue
        a, b = cat.listings[ids[0]], cat.listings[ids[1]]
        asp_a = extract_aspects(llm, a.listing_id, cat.reviews.get(a.listing_id, []), None)
        asp_b = extract_aspects(llm, b.listing_id, cat.reviews.get(b.listing_id, []), None)
        note = explain_tradeoff(llm, a, b, asp_a, asp_b)
        yield {"part": "tradeoff", "query_id": run["query_id"], "a": {"title": a.title, "price": a.price, "rating": a.avg_rating},
               "b": {"title": b.title, "price": b.price, "rating": b.avg_rating}, "note": note,
               "invented_numbers": invented_numbers(note, a, b)}
        done += 1
        if done >= N_TRADEOFFS:
            return


def _correlation(pairs: list):
    if len(pairs) < 2:
        return None
    mx, my = sum(x for x, _ in pairs) / len(pairs), sum(y for _, y in pairs) / len(pairs)
    sx = sum((x - mx) ** 2 for x, _ in pairs) ** 0.5
    sy = sum((y - my) ** 2 for _, y in pairs) ** 0.5
    return round(sum((x - mx) * (y - my) for x, y in pairs) / (sx * sy), 2) if sx and sy else None


def report(rows: list) -> None:
    by = defaultdict(list)
    for r in rows:
        by[r["part"]].append(r)
    c = by["clarify"]
    tp = sum(r["vague"] and r["expected_vague"] for r in c)
    fp = [r for r in c if r["vague"] and not r["expected_vague"]]
    fn = [r for r in c if not r["vague"] and r["expected_vague"]]
    print(f"## Clarify, {len(c)} questions: asked on {tp} of {sum(r['expected_vague'] for r in c)} vague; "
          f"asked wrongly on {len(fp)} of {sum(not r['expected_vague'] for r in c)} others")
    for r in fn:
        print("  MISSED", r["query_id"], "|", r["message"])
    for r in fp:
        print("  WRONG ", r["query_id"], r["kind"], "|", r["message"], "->", r["question"])
    for r in c:
        if r["vague"] and r["expected_vague"]:
            print("  ASKED ", r["query_id"], "|", r["message"], "->", r["question"])
    print(f"\n## Taste, {len(by['taste'])} shoppers")
    for r in by["taste"]:
        print(" ", r["query_id"], r["turns"], "->", json.dumps(r["profile"]))
    a = by["aspects"]
    print(f"\n## Aspects, {len(a)} listings; no aspects on {sum(not r['aspects'] for r in a)}")
    for r in a:
        s = [x["sentiment"] for x in r["aspects"]]
        mean = sum(s) / len(s) if s else None
        print(f"  {r['listing_id']} reviews={r['n_reviews']} rating={r['avg_rating']} mean_sentiment={mean if mean is None else round(mean, 2)} | "
              + "; ".join(f"{x['aspect']} {x['sentiment']:+.1f} ({x['n_mentions']})" for x in r["aspects"]))
    pairs = [(sum(x["sentiment"] for x in r["aspects"]) / len(r["aspects"]), r["avg_rating"]) for r in a
             if r["aspects"] and r["avg_rating"] is not None]
    print(f"  correlation of mean sentiment with star rating: {_correlation(pairs)}; different results: "
          f"{len({json.dumps(sorted((x['aspect'], x['sentiment']) for x in r['aspects'])) for r in a})} of {len(a)}")
    print(f"\n## Most-helpful 15 reviews against another 15, {len(by['coverage'])} listings")
    gaps, opposite = [], 0
    for r in by["coverage"]:
        for k in set(r["helpful"]) & set(r["other"]):
            gaps.append(abs(r["helpful"][k] - r["other"][k]))
            opposite += r["helpful"][k] * r["other"][k] < 0
        print(f"  {r['listing_id']} reviews={r['n_reviews']} helpful={r['helpful']} other={r['other']}")
    if gaps:
        print(f"  aspects in both: {len(gaps)}, mean gap {sum(gaps) / len(gaps):.2f}, opposite sign {opposite}")
    t = by["tradeoff"]
    print(f"\n## Trade-off, {len(t)} pairs; no note on {sum(not r['note'] for r in t)}; numbers not in the facts on "
          f"{sum(bool(r['invented_numbers']) for r in t)}")
    for r in t:
        print(f"  {r['query_id']} A ${r['a']['price']} {r['a']['rating']} | B ${r['b']['price']} {r['b']['rating']} | "
              f"{r['note']} | invented: {r['invented_numbers']}")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data/processed")
    ap.add_argument("--llm", default="mock")
    ap.add_argument("--l4", default="results/dev/L4/p2.jsonl")
    ap.add_argument("--out", default="components.jsonl")
    a = ap.parse_args(argv)
    llm = make_llm(a.llm)
    cat = load_catalog(a.data_dir)
    queries = [q for q in read_jsonl(f"{a.data_dir}/queries.jsonl") if q["split"] == "dev"]
    runs = read_jsonl(a.l4)
    picked = list(dict.fromkeys(r["final_listing_id"] for r in runs if r.get("final_listing_id")))
    rows = []
    with open(a.out, "w", encoding="utf-8") as f:
        for part in (check_clarify(llm, queries), check_taste(llm, queries), check_aspects(llm, cat, picked),
                     check_tradeoff(llm, cat, runs)):
            for row in part:
                rows.append(row)
                f.write(json.dumps(row) + "\n")
                f.flush()
    report(rows)


if __name__ == "__main__":
    main()
