"""Judge agreement with per-subset lines and the second annotator. Owner: P2.

    python data_scripts/09_judge_agreement.py --llm vllm --data-dir data/processed

Gives the judge exactly the input `claimcheck.eval.judge_agreement` gives it (listing + top-5 BM25 reviews for the claim,
score > 0, injection-flagged reviews removed, `score_claims.judge_claim`), but also keeps one prediction per row so it
can report:
  * judge vs annotator 1 (labels/claim_labels.csv, 150 rows), overall and per subset;
  * judge vs annotator 2 and annotator 1 vs annotator 2 on the doubled rows (labels/claim_labels_second_filled.csv);
  * subsets: rating claims (the judge prompt has no rating threshold, the human rule does: 4.0 / 3.0), shop facts,
    experience claims, other claims about reviews; and how the judge decided (listing code, review majority, model).
Writes the per-row table to labels/judge_agreement_rows.csv and prints a Markdown block for docs/JUDGE_AGREEMENT.md.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from claimcheck.bm25 import BM25  # noqa: E402
from claimcheck.data_io import load_catalog  # noqa: E402
from claimcheck.eval.metrics import agreement  # noqa: E402
from claimcheck.eval.score_claims import judge_claim  # noqa: E402
from claimcheck.llm import make_llm  # noqa: E402
from claimcheck.verify import claim_kind, flag_injection  # noqa: E402

LABELS = ("supported", "unsupported", "contradicted")
RATING = re.compile(r"\b(?:rating|ratings|rated|stars?)\b", re.I)


def subset(claim: str) -> str:
    if RATING.search(claim):
        return "rating"
    return {"fact": "shop fact", "experience": "experience", "reviews": "about reviews"}.get(claim_kind(claim), "other")


def read(path: str) -> list:
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def fmt(a: dict) -> str:
    if not a["n"]:
        return "| – | – | 0 |"
    return f"| {100 * a['agreement']:.1f}% | {a['kappa']:.2f} | {a['n']} |"


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels", default="labels/claim_labels.csv")
    ap.add_argument("--second", default="labels/claim_labels_second_filled.csv")
    ap.add_argument("--llm", default="mock")
    ap.add_argument("--data-dir", default="data/processed")
    ap.add_argument("--out", default="labels/judge_agreement_rows.csv")
    a = ap.parse_args(argv)

    cat = load_catalog(a.data_dir)
    judge = make_llm(a.llm)
    first = read(a.labels)
    second = {r["row"]: r["human_label"].strip() for r in read(a.second)} if Path(a.second).exists() else {}
    by_row = {r["row"]: r for r in first}
    for row, lab in second.items():
        assert row in by_row, f"second-annotator row {row} is not in {a.labels}"
        assert lab in LABELS, f"row {row}: bad label {lab!r}"

    out = []
    for r in first:
        h1 = r["human_label"].strip()
        assert h1 in LABELS, f"row {r['row']}: bad label {h1!r}"
        l = cat.listings.get(r["listing_id"])
        assert l is not None, f"row {r['row']}: listing {r['listing_id']} not in catalog"
        rs = cat.reviews.get(l.listing_id, [])
        bm = BM25([x.text for x in rs], [x.review_id for x in rs]) if rs else None
        by_id = {x.review_id: x for x in rs}
        hits = [by_id[i] for i, s in bm.topk(r["claim"], 5) if s > 0] if bm else []
        hits = [h for h in hits if not flag_injection(h.text)]
        j = judge_claim(judge, r["claim"], l, hits)
        out.append({"row": r["row"], "config": r.get("config", ""), "subset": subset(r["claim"]),
                    "decided_by": j.get("decided_by") or "model", "judge": j["judged"], "human1": h1,
                    "human2": second.get(r["row"], ""), "claim": r["claim"]})

    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)

    def agr(rows, x, y):
        return agreement([r[x] for r in rows], [r[y] for r in rows])

    dbl = [r for r in out if r["human2"]]
    res = {"judge_vs_h1": agr(out, "judge", "human1"), "h1_vs_h2": agr(dbl, "human1", "human2"),
           "judge_vs_h2": agr(dbl, "judge", "human2"), "judge_vs_h1_on_doubled": agr(dbl, "judge", "human1")}
    subs = ["rating", "shop fact", "experience", "about reviews", "other"]
    res["by_subset"] = {s: agr([r for r in out if r["subset"] == s], "judge", "human1") for s in subs}
    nonrating = [r for r in out if r["subset"] != "rating"]
    res["judge_vs_h1_without_rating"] = agr(nonrating, "judge", "human1")
    res["by_decided_by"] = {d: agr([r for r in out if r["decided_by"] == d], "judge", "human1")
                            for d in sorted({r["decided_by"] for r in out})}
    res["by_config"] = {c: agr([r for r in out if r["config"] == c], "judge", "human1")
                        for c in sorted({r["config"] for r in out})}
    conf = Counter((r["human1"], r["judge"]) for r in out)

    print(json.dumps(res, indent=1))
    print("\n----- Markdown for docs/JUDGE_AGREEMENT.md -----\n")
    print("| Comparison | Agreement | Cohen's κ | n |\n|---|---|---|---|")
    print(f"| Human vs human (Charan vs Bharadwaj, doubled rows) {fmt(res['h1_vs_h2'])}")
    print(f"| Judge vs Charan, all rows {fmt(res['judge_vs_h1'])}")
    print(f"| Judge vs Charan, without rating claims {fmt(res['judge_vs_h1_without_rating'])}")
    print(f"| Judge vs Charan, doubled rows only {fmt(res['judge_vs_h1_on_doubled'])}")
    print(f"| Judge vs Bharadwaj, doubled rows {fmt(res['judge_vs_h2'])}")
    print("\n| Judge vs Charan by claim type | Agreement | Cohen's κ | n |\n|---|---|---|---|")
    for s in subs:
        if res["by_subset"][s]["n"]:
            print(f"| {s} {fmt(res['by_subset'][s])}")
    print("\n| Judge vs Charan by how the judge decided | Agreement | Cohen's κ | n |\n|---|---|---|---|")
    for d, v in res["by_decided_by"].items():
        print(f"| {d} {fmt(v)}")
    print("\n| Judge vs Charan by config | Agreement | Cohen's κ | n |\n|---|---|---|---|")
    for c, v in res["by_config"].items():
        print(f"| {c} {fmt(v)}")
    print("\nConfusion (rows = Charan, columns = judge):\n")
    print("| Charan \\ judge | " + " | ".join(LABELS) + " |\n|---|---|---|---|")
    for h in LABELS:
        print(f"| {h} | " + " | ".join(str(conf[(h, p)]) for p in LABELS) + " |")
    print(f"\nPer-row table: {a.out}")


if __name__ == "__main__":
    main()
