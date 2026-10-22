"""Merge everyone's result files into the tables for the report. Owner: P1.

    python -m claimcheck.eval.aggregate --split dev --data-dir data/processed --out results/summary

Reads results/<split>/<config>/<owner>.jsonl (preferring <owner>.scored.jsonl), merges owners per config,
excludes runs made on unfrozen data, then writes
  <out>_<split>.md / .csv        one row per config: VSR, constraint accuracy, finish rate, ...
  <out>_<split>_compare.csv      paired comparisons (McNemar on VSR) with Holm-adjusted p
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from .. import config as cfg
from ..data_io import load_catalog, load_personas, load_queries, read_jsonl
from ..schemas import Query, RunLog
from . import metrics as M
from .stats import compare_binary, holm

LADDER = ["L0", "L1", "L2", "L3", "L4", "L5", "L6", "L7", "L8"]


def load_runs(results: Path, split: str, include_unfrozen: bool = False) -> dict:
    """{config: {query_id: RunLog}} merged across owners."""
    out: dict = {}
    root = results / split
    if not root.exists():
        return out
    for cdir in sorted(p for p in root.iterdir() if p.is_dir()):
        merged: dict = {}
        envs: set = set()
        owners = sorted({p.name.split(".")[0] for p in cdir.glob("*.jsonl")})
        for o in owners:
            man = cdir / f"{o}.manifest.json"
            if man.exists():
                mj = json.loads(man.read_text())
                h = mj.get("dataset_hash")
                envs.add((mj.get("git_sha"), mj.get("llm"), mj.get("retriever_override")))
                if h == "unfrozen" and not include_unfrozen:
                    print(f"  skip {cdir.name}/{o}: run on unfrozen data")
                    continue
            f = cdir / f"{o}.scored.jsonl"
            if not f.exists():
                f = cdir / f"{o}.jsonl"
            for r in read_jsonl(f):
                if r["query_id"] in merged:
                    print(f"  warn: duplicate {cdir.name}/{r['query_id']} (kept first)")
                    continue
                merged[r["query_id"]] = RunLog.from_dict(r)
        if len(envs) > 1:
            print(f"  WARNING {cdir.name}: runs by different owners used different (git sha, llm, retriever) {sorted(map(str, envs))}; "
                  "rerun the shard(s) from the frozen commit before reporting this config")
        if merged:
            out[cdir.name] = merged
    return out


def pairs_for(runs: dict, queries: dict) -> list:
    return [(queries[qid], r) for qid, r in runs.items() if qid in queries]


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="results")
    ap.add_argument("--split", default="dev")
    ap.add_argument("--data-dir", default="data/processed")
    ap.add_argument("--out", default="results/summary")
    ap.add_argument("--include-unfrozen", action="store_true")
    a = ap.parse_args(argv)

    cat = load_catalog(a.data_dir)
    personas = load_personas(a.data_dir)
    queries = {q.query_id: q for q in load_queries(a.data_dir, a.split)}
    runs = load_runs(Path(a.results), a.split, a.include_unfrozen)
    if not runs:
        raise SystemExit("no runs found")

    order = [n for n in cfg.names() if n in runs] + [n for n in runs if n not in cfg.names()]
    rows, vec = [], {}
    for name in order:
        pairs = pairs_for(runs[name], queries)
        row = {"config": name, **M.summarize(pairs, cat, personas)}
        rows.append(row)
        vec[name] = M.success_vector(pairs, cat)

    cols = sorted({k for r in rows for k in r}, key=lambda k: (k != "config", k != "n", k != "VSR", k))
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(f"{out}_{a.split}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)

    def fmt(v):
        return "" if v is None else (f"{v:.3f}" if isinstance(v, float) else str(v))

    with open(f"{out}_{a.split}.md", "w") as f:
        f.write("| " + " | ".join(cols) + " |\n|" + "---|" * len(cols) + "\n")
        for r in rows:
            f.write("| " + " | ".join(fmt(r.get(c)) for c in cols) + " |\n")

    # ---- paired comparisons ----
    plan = []
    plan += [(LADDER[i], LADDER[i + 1], "ladder step") for i in range(len(LADDER) - 1)]
    plan += [("L8", "L0", "full vs plain")]
    plan += [("L8", n, "full vs leave-one-out") for n in cfg.names(group="leave-one-out")]
    plan += [("L8", "F-BM25", "dense vs bm25")]
    plan += [(n, "L1", "solo vs L1") for n in cfg.names(group="solo")]
    comps = []
    for x, y, kind in plan:
        if x in vec and y in vec:
            c = compare_binary(vec[x], vec[y])
            comps.append({"A": x, "B": y, "kind": kind, **c})
    adj = holm({f"{c['A']}|{c['B']}": c["p"] for c in comps})
    for c in comps:
        c["p_holm"] = adj[f"{c['A']}|{c['B']}"]
        c["significant_holm_0.05"] = c["p_holm"] < 0.05
    if comps:
        with open(f"{out}_{a.split}_compare.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(comps[0].keys()))
            w.writeheader()
            w.writerows(comps)
    print(f"wrote {out}_{a.split}.md/.csv" + (f" and _compare.csv ({len(comps)} comparisons)" if comps else ""))


if __name__ == "__main__":
    main()
