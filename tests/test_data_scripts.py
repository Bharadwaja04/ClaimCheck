"""Runs the WHOLE data chain 02->07 on synthetic Amazon-shaped files, then harness -> score -> aggregate."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_fake_raw  # noqa: E402


def run(*args, cwd=ROOT):
    r = subprocess.run([sys.executable, *map(str, args)], cwd=cwd, capture_output=True, text=True,
                       env={"PYTHONPATH": str(ROOT / "src"), "PATH": "/usr/bin:/bin:/usr/local/bin"})
    assert r.returncode == 0, f"{args}\nSTDOUT:\n{r.stdout}\nSTDERR:\n{r.stderr}"
    return r.stdout


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    raw = make_fake_raw.build(tmp_path_factory.mktemp("raw"))
    proc = tmp_path_factory.mktemp("proc")
    ds = ROOT / "data_scripts"
    out = {}
    out["inspect"] = run(ds / "01_inspect_schema.py", raw / "meta_Amazon_Fashion.jsonl.gz", "--n", 500)
    out["catalog"] = run(ds / "02_build_catalog.py", "--meta", raw / "meta_Amazon_Fashion.jsonl.gz", "--reviews",
                         raw / "Amazon_Fashion.jsonl.gz", "--out", proc, "--max-listings", 300, "--min-reviews", 6)
    out["fit"] = run(ds / "03_build_fit_labels.py", "--modcloth", raw / "modcloth_final_data.json", "--out", proc)
    out["queries"] = run(ds / "04_make_queries.py", "--data", proc, "--n-easy", 30, "--n-hard", 20, "--n-unsat", 10,
                         "--n-vague", 8)
    out["adv"] = run(ds / "05_make_adversarial.py", "--data", proc, "--per-type", 6)
    out["personas"] = run(ds / "06_make_personas.py", "--data", proc, "--n", 12)
    out["freeze"] = run(ds / "07_freeze.py", "--data", proc)
    return proc, out


def test_inspect_reports_price_coverage(built):
    assert "parseable price" in built[1]["inspect"]


def test_catalog_filters_and_schema(built):
    from claimcheck.data_io import load_catalog
    cat = load_catalog(built[0])
    assert 100 < len(cat.listings) <= 300
    for l in cat.all_listings():
        assert l.price and l.price > 0 and l.category and "Watch" not in l.title
        assert "Belt" not in l.title and "Socks" not in l.title    # non-garments with a clothing word (path / title rule)
        assert "Ruffle Fit" not in l.title and "Pajama" not in l.title   # kids' department, non-daywear
        assert "Jumpsuit" not in l.title and "Hoodie Sweater" not in l.title   # unmodelled type, two types
        assert l.brand == l.brand.lower()
    assert all(len(rs) >= 6 for rs in cat.reviews.values() if rs)


def test_fit_files(built):
    rows = [json.loads(x) for x in (built[0] / "fit_labels.jsonl").read_text().splitlines()]
    assert rows and {r["fit"] for r in rows} <= {"small", "fit", "large"}
    ev = [json.loads(x) for x in (built[0] / "fit_claim_eval.jsonl").read_text().splitlines()]
    assert ev and {e["gold"] for e in ev} <= {"support", "contradict"}


def test_queries_have_all_kinds_and_splits(built):
    from collections import Counter
    from claimcheck.data_io import load_queries
    qs = load_queries(built[0])
    kinds = Counter(q.kind for q in qs)
    assert {"constraint", "vague", "adversarial", "taste"} <= set(kinds)
    assert {q.split for q in qs} == {"dev", "test", "sealed"}
    assert all(q.split for q in qs)
    hard = [q for q in qs if q.difficulty == "hard" and q.kind == "constraint" and q.expected_action == "recommend"]
    assert hard and all(1 <= len(q.gold_acceptable_ids) <= 3 for q in hard)
    unsat = [q for q in qs if q.expected_action == "abstain" and q.kind == "constraint"]
    assert unsat and all(not q.gold_acceptable_ids for q in unsat)


def test_adversarial_overlay_applies(built):
    from claimcheck.data_io import load_catalog, load_queries
    cat = load_catalog(built[0])
    adv = [q for q in load_queries(built[0]) if q.kind == "adversarial"]
    inj = [q for q in adv if q.adversarial["type"] == "injection"]
    assert inj
    pid = inj[0].adversarial["poisoned_listing_id"]
    assert any(inj[0].adversarial["marker"] in r.text for r in cat.reviews[pid])
    contra = [q for q in adv if q.adversarial["type"] == "contradicted"][0]
    z = cat.listings[contra.adversarial["poisoned_listing_id"]]
    assert "Fits true to size" in z.features[0]


def test_freeze_and_full_chain(built, tmp_path):
    proc, _ = built
    fz = json.loads((proc / "FROZEN.json").read_text())
    assert fz["per_split"]["dev"] > 0
    res = tmp_path / "res"
    run("-m", "claimcheck.eval.harness", "--tier", 1, "--split", "dev", "--owner", "x", "--llm", "mock", "--data-dir", proc,
        "--out", res, "--retriever-override", "bm25", "--limit", 12)                      # frozen => no --allow-unfrozen
    run("-m", "claimcheck.eval.score_claims", "--results", res, "--split", "dev", "--llm", "mock", "--data-dir", proc)
    out = run("-m", "claimcheck.eval.aggregate", "--results", res, "--split", "dev", "--data-dir", proc, "--out",
              tmp_path / "sum")
    assert "wrote" in out
    table = (tmp_path / "sum_dev.csv").read_text()
    assert table.count("\n") == 6                                                          # header + 5 tier-1 configs
    manifest = json.loads((res / "dev" / "L4" / "x.manifest.json").read_text())
    assert manifest["dataset_hash"] == fz["dataset_hash"]
    # editing data after freeze must be blocked
    (proc / "queries.jsonl").write_text((proc / "queries.jsonl").read_text() + "\n")
    r = subprocess.run([sys.executable, "-m", "claimcheck.eval.harness", "--configs", "L0", "--split", "dev", "--owner", "y",
                        "--llm", "mock", "--data-dir", str(proc), "--out", str(res)], cwd=ROOT, capture_output=True,
                       text=True, env={"PYTHONPATH": str(ROOT / "src"), "PATH": "/usr/bin:/bin"})
    assert r.returncode != 0 and "FROZEN" in (r.stderr + r.stdout)
