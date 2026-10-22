"""Evaluation harness: run configs x queries -> results/<split>/<config>/<owner>.jsonl. Owner: P1.

    python -m claimcheck.eval.harness --configs L0,L1 --split dev --owner alice --llm vllm
    python -m claimcheck.eval.harness --tier 1 --split dev --owner alice --llm mock --data-dir tests/fixtures --allow-unfrozen

Rules that keep three people's results mergeable:
  * RESUMABLE: queries already in the output file are skipped (Kaggle sessions die; just rerun the same command).
  * FROZEN DATA: refuses to run unless data_dir/FROZEN.json matches the files (use --allow-unfrozen for dev only;
    such runs carry dataset_hash "unfrozen" and the aggregator excludes them from final tables).
  * Every output file has a sibling <owner>.manifest.json (git sha, model, retriever override, dataset hash, seed).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

from .. import config as cfg
from ..data_io import file_sha256, load_catalog, load_queries, read_jsonl
from ..llm import make_llm
from ..pipeline import build_deps, run_query

DATA_FILES = ["listings.jsonl", "reviews.jsonl", "queries.jsonl", "personas.jsonl", "overlay_listings.jsonl",
              "overlay_reviews.jsonl"]


def dataset_hash(data_dir: Path) -> str:
    """Hash of the data files that define an experiment. Stored in FROZEN.json by data_scripts/07_freeze.py."""
    import hashlib
    h = hashlib.sha256()
    for f in DATA_FILES:
        p = data_dir / f
        if p.exists():
            h.update(f.encode())
            h.update(file_sha256(p).encode())
    return h.hexdigest()[:16]


def check_frozen(data_dir: Path, allow_unfrozen: bool) -> str:
    fz = data_dir / "FROZEN.json"
    cur = dataset_hash(data_dir)
    if fz.exists():
        want = json.loads(fz.read_text())["dataset_hash"]
        if want != cur:
            raise SystemExit(f"data in {data_dir} does not match FROZEN.json ({cur} != {want}). "
                             "Someone changed the data after the freeze - pull main, do not edit data locally.")
        return want
    if allow_unfrozen:
        return "unfrozen"
    raise SystemExit(f"{data_dir}/FROZEN.json missing. Data owner must run data_scripts/07_freeze.py, "
                     "or pass --allow-unfrozen for development runs.")


def git_sha() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], stderr=subprocess.DEVNULL).decode().strip()
    except Exception:
        return "nogit"


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--configs", default="", help="comma list, e.g. L0,L1,F-C")
    ap.add_argument("--tier", type=int, default=0, help="all configs with tier <= N (alternative to --configs)")
    ap.add_argument("--split", default="dev", choices=["dev", "test", "sealed"])
    ap.add_argument("--owner", required=True)
    ap.add_argument("--llm", default="mock", choices=["mock", "vllm", "transformers"])
    ap.add_argument("--data-dir", default=None)
    ap.add_argument("--out", default="results")
    ap.add_argument("--limit", type=int, default=0, help="first N queries only (smoke tests)")
    ap.add_argument("--retriever-override", default=None, choices=[None, "bm25", "dense"])
    ap.add_argument("--allow-unfrozen", action="store_true")
    ap.add_argument("--shard", default=None, help="K/N: run only queries i with i %% N == K (split one config across people/accounts; "
                    "use a different --owner per shard)")
    a = ap.parse_args(argv)

    names = [n.strip() for n in a.configs.split(",") if n.strip()] or (cfg.names(a.tier) if a.tier else [])
    if not names:
        raise SystemExit("give --configs or --tier")
    for n in names:
        cfg.get(n)  # KeyError on typos, early

    data_dir = Path(a.data_dir) if a.data_dir else Path("data/processed")
    dhash = check_frozen(data_dir, a.allow_unfrozen)
    if a.split == "sealed":
        print("SEALED split: run this ONCE, at the very end, after all code is frozen.", file=sys.stderr)

    cat = load_catalog(data_dir)
    queries = load_queries(data_dir, a.split)
    if a.limit:
        queries = queries[: a.limit]
    if a.shard:
        k, n = (int(x) for x in a.shard.split("/"))
        if not (n >= 1 and 0 <= k < n):
            raise SystemExit("--shard must be K/N with 0 <= K < N")
        queries = queries[k::n]
        print(f"shard {k}/{n}: {len(queries)} queries", file=sys.stderr)
    llm = make_llm(a.llm)
    deps = build_deps(llm, cat)

    for name in names:
        flags = cfg.with_retriever(cfg.get(name), a.retriever_override)
        outdir = Path(a.out) / a.split / name
        outdir.mkdir(parents=True, exist_ok=True)
        outp = outdir / f"{a.owner}.jsonl"
        done = {r["query_id"] for r in read_jsonl(outp)}
        todo = [q for q in queries if q.query_id not in done]
        print(f"[{name}] {len(done)} done, {len(todo)} to run  ({flags.short()}, retriever={flags.retriever})")
        t0 = time.time()
        with outp.open("a", encoding="utf-8") as f:
            for i, q in enumerate(todo, 1):
                log = run_query(q, flags, deps, config_name=name)
                f.write(json.dumps(log.to_dict(), ensure_ascii=False, sort_keys=True) + "\n")
                f.flush()
                if i % 10 == 0:
                    print(f"  [{name}] {i}/{len(todo)}  {time.time() - t0:.0f}s")
        (outdir / f"{a.owner}.manifest.json").write_text(json.dumps({
            "config": name, "split": a.split, "owner": a.owner, "llm": llm.name, "git_sha": git_sha(),
            "dataset_hash": dhash, "retriever": flags.retriever, "retriever_override": a.retriever_override,
            "n_queries_split": len(queries), "finished_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }, indent=2))


if __name__ == "__main__":
    main()
