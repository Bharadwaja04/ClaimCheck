"""Build the human claim-label sheet (150 claims, 30 of them also for a second annotator). Owner: P2.

    python data_scripts/08_claim_label_sheet.py --results results --split dev --data-dir data/processed

Same idea as `claimcheck.eval.make_label_sheet`, with three changes so the humans and the judge see the same thing:
  * evidence = exactly what `judge_agreement` gives the judge: `listing_text(l)` and the top-5 BM25 reviews for the
    claim (score > 0, injection-flagged reviews removed), each cut at 500 characters (make_label_sheet showed 3 at 300);
  * claims the v2.5 judge never checks (`claim_kind == "opinion"`) are left out, and duplicates of the same claim on the
    same listing (common between L3 and L4) appear once;
  * at most 2 claims per listing, so a few products do not fill the sheet.
The judge's verdict and the code's fact/experience guess (`claim_kind`) are NOT in the sheet: annotators must not
be anchored by them, and `claim_kind` calls some plain colour or type claims "experience".

Writes labels/claim_labels.csv (150 rows: 30 per config) and labels/claim_labels_second.csv (30 of those rows, 6 per
config, no config column) for the second annotator. human_label: supported | unsupported | contradicted.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from claimcheck.bm25 import BM25  # noqa: E402
from claimcheck.data_io import load_catalog  # noqa: E402
from claimcheck.eval.score_claims import listing_text  # noqa: E402
from claimcheck.verify import claim_kind, flag_injection  # noqa: E402

K = 5            # reviews per claim, as in judge_agreement / judge_run
CUT = 500        # characters per review, as in judge_claim
PER_LISTING = 2


def evidence(cat, claim: str, lid: str) -> str:
    l = cat.listings[lid]
    rs = cat.reviews.get(lid, [])
    hits = []
    if rs:
        bm = BM25([r.text for r in rs], [r.review_id for r in rs])
        by = {r.review_id: r for r in rs}
        hits = [by[i] for i, s in bm.topk(claim, K) if s > 0]
        hits = [h for h in hits if not flag_injection(h.text)]
    revs = "\n".join(f"[R{n}] {h.text[:CUT]}" for n, h in enumerate(hits, 1)) or "(no review mentions it)"
    return f"LISTING: {listing_text(l)}\nREVIEWS:\n{revs}"


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="results")
    ap.add_argument("--split", default="dev")
    ap.add_argument("--data-dir", default="data/processed")
    ap.add_argument("--per-config", type=int, default=30)
    ap.add_argument("--double-per-config", type=int, default=6)
    ap.add_argument("--out", default="labels/claim_labels.csv")
    ap.add_argument("--out-second", default="labels/claim_labels_second.csv")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    if a.split == "sealed":
        raise SystemExit("never label the sealed split")
    cat = load_catalog(a.data_dir)

    pool = defaultdict(list)
    for f in sorted((Path(a.results) / a.split).glob("*/*.scored.jsonl")):
        for line in open(f, encoding="utf-8"):
            r = json.loads(line)
            lid = r.get("final_listing_id")
            if lid not in cat.listings:
                continue
            for c in (r.get("extra") or {}).get("scored_claims") or []:
                text = (c.get("text") or "").strip()
                if text and claim_kind(text) != "opinion":
                    pool[r["config"]].append((text, lid, r["config"], r["query_id"]))
    if not pool:
        raise SystemExit("no scored claims found: run harness then score_claims first")

    # configs take turns (one claim each per round), so no config loses its listings to the ones sorted before it
    rng = random.Random(a.seed)
    queues = {}
    for cfg in sorted(pool):
        queues[cfg] = sorted(set(pool[cfg]))
        rng.shuffle(queues[cfg])
    seen, per_listing, took, rows = set(), Counter(), Counter(), []
    while any(queues[c] and took[c] < a.per_config for c in queues):
        for cfg in sorted(queues):
            while queues[cfg] and took[cfg] < a.per_config:
                text, lid, c, qid = queues[cfg].pop()
                key = (text.lower(), lid)
                if key in seen or per_listing[lid] >= PER_LISTING:
                    continue
                seen.add(key)
                per_listing[lid] += 1
                took[cfg] += 1
                rows.append((text, lid, c, qid))
                break
    for cfg in sorted(queues):
        if took[cfg] < a.per_config:
            print(f"warning: only {took[cfg]} claims for {cfg}")
    rng.shuffle(rows)

    double = set()
    for cfg in sorted(pool):
        idx = [i for i, r in enumerate(rows) if r[2] == cfg]
        double |= set(rng.sample(idx, min(a.double_per_config, len(idx))))

    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "w", newline="", encoding="utf-8") as f, \
         open(a.out_second, "w", newline="", encoding="utf-8") as g:
        w, w2 = csv.writer(f), csv.writer(g)
        w.writerow(["row", "claim", "listing_id", "config", "query_id", "double", "evidence", "human_label"])
        w2.writerow(["row", "claim", "listing_id", "evidence", "human_label"])
        for n, (text, lid, c, qid) in enumerate(rows, 1):
            ev = evidence(cat, text, lid)
            w.writerow([n, text, lid, c, qid, "1" if n - 1 in double else "", ev, ""])
            if n - 1 in double:
                w2.writerow([n, text, lid, ev, ""])
    print(f"wrote {len(rows)} rows to {a.out} and {len(double)} to {a.out_second}")
    print("per config:", dict(Counter(r[2] for r in rows)))
    print("per kind:", dict(Counter(claim_kind(r[0]) for r in rows)))


if __name__ == "__main__":
    main()
