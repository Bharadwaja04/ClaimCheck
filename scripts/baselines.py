"""No-LLM baselines for the final report (proposal baseline 2). Read-only for src/; writes only under results/.

    python scripts/baselines.py --results results --split test --data-dir <frozen data dir> --out results/baselines

Two systems that use NO language model at all:
  KW    keyword search only: BM25 over the catalog with the shopper's words, the top product is recommended. It never
        abstains and never asks a question. (Proposal: "the simplest thing a person could build by hand".)
  KW+C  the same, but the plain-code constraint filter (the one in config C) runs first, and the system abstains when
        nothing passes the filter. It still cannot ask a question and writes no claims.
Both print only "I recommend <title> (brand, price)", so they make no claim that could be unsupported. That is why the
strict VSR (a recommendation with no checked claim does not count) is reported next to VSR.

Then the script pairs the full system L8 with these two and with L1 (plain model + search) and L3 (search + constraints +
reviews, no claim checking): exact McNemar tests, Holm over the four comparisons. The main tables are not touched.
"""
import argparse
import csv
import importlib.util
import json
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from claimcheck.candidates import CandidateIndex  # noqa: E402
from claimcheck.constraints import build_brand_vocab, filter_listings, parse_constraints  # noqa: E402
from claimcheck.data_io import load_catalog, load_queries  # noqa: E402
from claimcheck.eval import metrics as M  # noqa: E402
from claimcheck.eval.aggregate import load_runs, pairs_for  # noqa: E402
from claimcheck.eval.stats import compare_binary, holm  # noqa: E402
from claimcheck.schemas import RunLog  # noqa: E402

_spec = importlib.util.spec_from_file_location("companion_metrics", ROOT / "scripts" / "companion_metrics.py")
CM = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CM)


def header(l) -> str:
    return f"I recommend {l.title} (brand: {l.brand}, price: ${l.price})."


def run_baseline(name: str, queries: list, cat, use_filter: bool) -> dict:
    ls = cat.all_listings()
    index, vocab = CandidateIndex(ls), build_brand_vocab(ls)
    out = {}
    for q in queries:
        text = " ".join(q.turns)
        cs = parse_constraints(text, vocab)
        allowed = None
        if use_filter and not cs.is_empty():
            allowed = {l.listing_id for l in filter_listings(ls, cs)}
        pool = index.search(text, 20, allowed)
        r = RunLog(run_id=uuid.uuid4().hex[:12], config=name, query_id=q.query_id, finished=True,
                   constraints_parsed=cs.to_dict(), constraints_applied=use_filter,
                   candidate_ids=[l.listing_id for l in pool])
        if pool:
            r.action, r.final_listing_id, r.final_text = "recommend", pool[0].listing_id, header(pool[0])
        else:
            r.action = "abstain"
        out[q.query_id] = r
    return out


def row(name: str, pairs: list, cat) -> dict:
    c = CM.companion(pairs, cat)
    return {"system": name, "n": c["n"], "VSR": c["VSR"], "vsr_strict": c["vsr_strict"],
            "right_action": M.action_correctness(pairs),
            "no_violation": M.constraint_accuracy(pairs, cat).get("violation_free")}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="results")
    ap.add_argument("--split", default="test")
    ap.add_argument("--data-dir", default="data/processed")
    ap.add_argument("--out", default="results/baselines")
    ap.add_argument("--include-unfrozen", action="store_true", help="only for the offline test on fixtures")
    a = ap.parse_args(argv)
    cat = load_catalog(a.data_dir)
    qlist = load_queries(a.data_dir, a.split)
    queries = {q.query_id: q for q in qlist}
    runs = load_runs(Path(a.results), a.split, a.include_unfrozen)
    need = ["L0", "L1", "L3", "L8"]
    missing = [c for c in need if c not in runs]
    if missing:
        sys.exit(f"missing configs in {a.results}/{a.split}: {missing} (merge the scored results first)")
    systems = {"KW": run_baseline("KW", qlist, cat, False), "KW+C": run_baseline("KW+C", qlist, cat, True)}
    for c in need:
        systems[c] = runs[c]
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    for name in ("KW", "KW+C"):                 # keep the runs, so the numbers can be rechecked
        d = Path(f"{a.out}_runs") / a.split / name.replace("+", "_")
        d.mkdir(parents=True, exist_ok=True)
        with open(d / "p1.jsonl", "w") as f:
            for r in systems[name].values():
                f.write(json.dumps(r.to_dict()) + "\n")
    rows = [row(n, pairs_for(systems[n], queries), cat) for n in ("KW", "KW+C", "L0", "L1", "L3", "L8")]
    vec = {n: M.success_vector(pairs_for(systems[n], queries), cat) for n in systems}
    vec_s = {n: {q.query_id: int(CM.is_strict_success(q, r, cat)) for q, r in pairs_for(systems[n], queries)}
             for n in systems}
    comps = []
    for other in ("KW", "KW+C", "L1", "L3"):
        for kind, v in (("VSR", vec), ("strict VSR", vec_s)):
            c = compare_binary(v["L8"], v[other])
            comps.append({"A": "L8", "B": other, "metric": kind, **c})
    for kind in ("VSR", "strict VSR"):                  # Holm over the four comparisons of each metric
        sub = [c for c in comps if c["metric"] == kind]
        adj = holm({c["B"]: c["p"] for c in sub})
        for c in sub:
            c["p_holm"] = adj[c["B"]]
    with open(f"{a.out}_{a.split}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    with open(f"{a.out}_{a.split}_compare.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(comps[0]))
        w.writeheader(); w.writerows(comps)
    pct = lambda v: "" if v is None else f"{v * 100:.1f}"
    md = ["| system | n | VSR | strict VSR | right action | no violation |", "|---|---|---|---|---|---|"]
    md += [f"| {r['system']} | {r['n']} | {pct(r['VSR'])} | {pct(r['vsr_strict'])} | {pct(r['right_action'])} | {pct(r['no_violation'])} |"
           for r in rows]
    md += ["", "| L8 vs | metric | L8 | other | only L8 right | only other right | p | Holm p |", "|---|---|---|---|---|---|---|---|"]
    md += [f"| {c['B']} | {c['metric']} | {pct(c['a_rate'])} | {pct(c['b_rate'])} | {c['only_a']} | {c['only_b']} | {c['p']:.2g} | {c['p_holm']:.2g} |"
           for c in comps]
    Path(f"{a.out}_{a.split}.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
