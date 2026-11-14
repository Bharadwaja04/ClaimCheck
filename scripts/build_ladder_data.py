"""Join test questions, the nine ladder runs (L0..L8) and catalog titles into one file for the demo and the report.

Reads only committed result files (no model is run). Usage:
  python scripts/build_ladder_data.py --data data/processed --listings /path/to/listings.jsonl --out demo/ladder_test.json
"""
import argparse, glob, json, os, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from claimcheck.constraints import check_listing  # noqa: E402
from claimcheck.data_io import Catalog  # noqa: E402
from claimcheck.eval import metrics as M  # noqa: E402
from claimcheck.schemas import ConstraintSet, Listing, Query, RunLog  # noqa: E402

CONFIGS = ["L0", "L1", "L2", "L3", "L4", "L5", "L6", "L7", "L8"]


def load_jsonl(path):
    with open(path) as f:
        return [json.loads(l) for l in f if l.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/processed")
    ap.add_argument("--listings", default="")
    ap.add_argument("--results", default="results/test")
    ap.add_argument("--out", default="demo/ladder_test.json")
    a = ap.parse_args()
    lst_path = a.listings or os.path.join(a.data, "listings.jsonl")
    cat = {r["listing_id"]: r for r in load_jsonl(lst_path)}
    for r in load_jsonl(os.path.join(a.data, "overlay_listings.jsonl")):
        cat.setdefault(r["listing_id"], r)
    queries = {q["query_id"]: q for q in load_jsonl(os.path.join(a.data, "queries.jsonl")) if q["split"] == "test"}
    runs = {}
    for c in CONFIGS:
        files = glob.glob(f"{a.results}/{c}/*.scored.jsonl") or [
            f for f in glob.glob(f"{a.results}/{c}/*.jsonl") if not f.endswith(".scored.jsonl")]
        assert len(files) == 1, (c, files)
        runs[c] = {r["query_id"]: r for r in load_jsonl(files[0])}
        assert set(runs[c]) == set(queries), (c, len(runs[c]), len(queries))
    stub = Catalog(listings={k: Listing.from_dict(v) for k, v in cat.items()})
    qobj = {qid: Query.from_dict(q) for qid, q in queries.items()}
    out = []
    missing = 0
    for qid in sorted(queries):
        q = queries[qid]
        adv = (q.get("adversarial") or {}).get("type")
        item = {"query_id": qid, "kind": q["kind"], "adversarial": adv, "expected_action": q["expected_action"],
                "turns": q["turns"], "gold": q.get("gold_constraints") or {}, "answers": {}}
        for c in CONFIGS:
            r = runs[c][qid]
            prod = None
            lid = r.get("final_listing_id")
            if r["action"] == "recommend" and lid:
                l = cat.get(lid)
                if l is None:
                    missing += 1
                    prod = {"id": lid, "title": "(title not in local catalog copy)"}
                else:
                    prod = {"id": lid, "title": l["title"], "brand": l.get("brand"), "price": l.get("price"),
                            "rating": l.get("avg_rating"), "colors": l.get("colors", [])}
            checks = {}
            if prod and prod.get("brand") is not None:
                checks = check_listing(stub.listings[lid], ConstraintSet.from_dict(q.get("gold_constraints") or {}))
            sc = (r.get("extra") or {}).get("scored_claims")
            judged = None if sc is None else {k: sum(1 for x in sc if x.get("judged") == k)
                                              for k in ("supported", "unsupported", "contradicted")}
            ok = M.is_success(qobj[qid], RunLog.from_dict(r), stub)
            item["answers"][c] = {
                "checks": checks, "judged": judged, "success": bool(ok),
                "action": r["action"], "product": prod, "text": r.get("final_text") or "",
                "clarify": r.get("clarify_question"),
                "claims": [{"text": x["text"], "verdict": x["verdict"]} for x in (r.get("claims") or [])],
                "limits": {k: v for k, v in (r.get("constraints_parsed") or {}).items() if v},
                "calls": r.get("n_llm_calls"), "candidates": len(r.get("candidate_ids") or [])}
        out.append(item)
    with open(a.out, "w") as f:
        json.dump({"configs": CONFIGS, "n": len(out), "questions": out}, f, indent=1)
    print("wrote", a.out, len(out), "questions; listings missing locally:", missing)


if __name__ == "__main__":
    main()
