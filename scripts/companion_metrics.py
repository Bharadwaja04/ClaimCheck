"""Companion numbers for VSR (decision of 11 Nov 2026, docs/DECISIONS.md). Read-only; changes nothing in src/.

    python scripts/companion_metrics.py --results results --split test --data-dir <frozen data dir> --out results/summary

Why: after claim checking, an answer is rebuilt from the supported claims only. If none are left, the answer says only
title, brand and price, and "no unsupported claim" is true for free. VSR keeps its definition (PLAN.md section 6); next
to it we report, for every config:

  rec_no_checked_claim   share of recommended answers where the judge had no claim to check
  vsr_strict             VSR, but a recommendation with no checked claim does not count as a success
                         (same denominator as VSR: all queries, so it can be compared and tested in pairs)

Run it AFTER score_claims, on scored files. Without them the claim check cannot see any claim.
"""
import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from claimcheck.data_io import load_catalog, load_queries  # noqa: E402
from claimcheck.eval import metrics as M  # noqa: E402
from claimcheck.eval.aggregate import load_runs, pairs_for  # noqa: E402


def has_checked_claim(run) -> bool:
    """True if the judge scored at least one claim of this answer."""
    return bool((run.extra or {}).get("scored_claims"))


def is_strict_success(q, run, cat) -> bool:
    if not M.is_success(q, run, cat):
        return False
    return has_checked_claim(run) if run.action == "recommend" else True


def companion(pairs: list, cat) -> dict:
    rec = [(q, r) for q, r in pairs if r.finished and r.action == "recommend"]
    no_claim = sum(not has_checked_claim(r) for _, r in rec)
    n = len(pairs)
    return {
        "n": n,
        "VSR": (sum(M.is_success(q, r, cat) for q, r in pairs) / n) if n else None,
        "vsr_strict": (sum(is_strict_success(q, r, cat) for q, r in pairs) / n) if n else None,
        "n_recommend": len(rec),
        "rec_no_checked_claim": (no_claim / len(rec)) if rec else None,
        "scored_files_missing": sum(1 for _, r in pairs if r.action == "recommend" and (r.extra or {}).get("scored_claims") is None),
    }


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="results")
    ap.add_argument("--split", default="test")
    ap.add_argument("--data-dir", default="data/processed")
    ap.add_argument("--out", default="results/summary")
    a = ap.parse_args(argv)
    cat = load_catalog(a.data_dir)
    queries = {q.query_id: q for q in load_queries(a.data_dir, a.split)}
    runs = load_runs(Path(a.results), a.split)
    rows = [{"config": name, **companion(pairs_for(r, queries), cat)} for name, r in runs.items()]
    out = Path(f"{a.out}_{a.split}_companion")
    cols = ["config", "n", "VSR", "vsr_strict", "n_recommend", "rec_no_checked_claim", "scored_files_missing"]
    with open(f"{out}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    fmt = lambda v: "" if v is None else (f"{v:.3f}" if isinstance(v, float) else str(v))
    with open(f"{out}.md", "w") as f:
        f.write("| " + " | ".join(cols) + " |\n|" + "---|" * len(cols) + "\n")
        for r in rows:
            f.write("| " + " | ".join(fmt(r[c]) for c in cols) + " |\n")
    bad = [r["config"] for r in rows if r["scored_files_missing"]]
    print(f"wrote {out}.md/.csv" + (f"; WARNING no judge scores for: {', '.join(bad)} (run score_claims first)" if bad else ""))


if __name__ == "__main__":
    main()
