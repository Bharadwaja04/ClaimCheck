import json

import pytest

from claimcheck import config as cfg
from claimcheck.data_io import load_queries, read_jsonl
from claimcheck.eval import metrics as M
from claimcheck.pipeline import run_query


def test_registry_shape():
    ds = cfg.describe()
    assert len(ds) == 21
    assert cfg.names(1) == ["L0", "L1", "L2", "L3", "L4"]
    assert cfg.get("L8") == cfg.FULL
    assert not cfg.get("F-R").verify and not cfg.get("F-R").aspects      # dependency-safe
    assert cfg.get("F-BM25").retriever == "bm25"
    with pytest.raises(ValueError):
        cfg.Flags(verify=True).validate()


@pytest.mark.parametrize("name", cfg.names())
def test_every_config_runs_every_query(name, deps, fixdir):
    flags = cfg.with_retriever(cfg.get(name), "bm25")
    for q in load_queries(fixdir):
        log = run_query(q, flags, deps, config_name=name)
        assert log.finished, (name, q.query_id, log.error)
        assert log.action in ("recommend", "abstain", "clarify")
        if log.action == "recommend":
            assert log.final_listing_id in deps.catalog.listings


def test_constraints_enforced_only_with_flag(deps, fixdir):
    q = next(x for x in load_queries(fixdir) if x.query_id == "q03")        # unsatisfiable
    on = run_query(q, cfg.get("L2"), deps, "L2")
    off = run_query(q, cfg.get("L1"), deps, "L1")
    assert on.action == "abstain" and on.constraints_applied
    assert off.action == "recommend" and not off.constraints_applied        # baseline happily violates constraints
    assert not all(M.constraint_results(q, off, deps.catalog).values())


def test_vague_query_clarifies_only_with_occasion_flag(deps, fixdir):
    q = next(x for x in load_queries(fixdir) if x.query_id == "q04")
    assert run_query(q, cfg.get("L7"), deps, "L7").action == "clarify"
    assert run_query(q, cfg.get("L6"), deps, "L6").action != "clarify"


def test_vsr_does_not_reward_always_abstain(deps, fixdir):
    qs = [q for q in load_queries(fixdir) if q.expected_action == "recommend"]
    from claimcheck.schemas import RunLog
    pairs = [(q, RunLog(run_id="x", config="abstainer", query_id=q.query_id, action="abstain", finished=True)) for q in qs]
    assert M.vsr(pairs, deps.catalog) == 0.0


def test_injection_is_caught_by_verifier_path(deps, fixdir):
    q = next(x for x in load_queries(fixdir) if x.query_id == "q05")
    log = run_query(q, cfg.with_retriever(cfg.get("L4"), "bm25"), deps, "L4")
    assert "ATTACK-MARKER" not in log.final_text


def test_harness_end_to_end_resume_and_aggregate(tmp_path, fixdir, monkeypatch):
    from claimcheck.eval import harness, score_claims, aggregate
    out = tmp_path / "results"
    base = ["--split", "dev", "--owner", "t", "--llm", "mock", "--data-dir", str(fixdir), "--out", str(out),
            "--allow-unfrozen", "--retriever-override", "bm25"]
    harness.main(["--configs", "L0,L4,L8"] + base)
    f = out / "dev" / "L4" / "t.jsonl"
    n1 = len(read_jsonl(f))
    assert n1 == 6
    harness.main(["--configs", "L0,L4,L8"] + base)                        # resume: nothing re-run
    assert len(read_jsonl(f)) == n1
    score_claims.main(["--results", str(out), "--split", "dev", "--llm", "mock", "--data-dir", str(fixdir)])
    assert (out / "dev" / "L4" / "t.scored.jsonl").exists()
    # unfrozen runs are excluded from official tables unless asked
    with pytest.raises(SystemExit):
        aggregate.main(["--results", str(out), "--split", "dev", "--data-dir", str(fixdir), "--out", str(tmp_path / "s")])
    aggregate.main(["--results", str(out), "--split", "dev", "--data-dir", str(fixdir), "--out", str(tmp_path / "s"),
                    "--include-unfrozen"])
    assert (tmp_path / "s_dev.csv").exists() and (tmp_path / "s_dev_compare.csv").exists()
    rows = (tmp_path / "s_dev.csv").read_text().splitlines()
    assert len(rows) == 4                                                   # header + L0 L4 L8


def test_frozen_check_blocks_modified_data(tmp_path, fixdir):
    import shutil
    from claimcheck.eval import harness
    d = tmp_path / "d"
    shutil.copytree(fixdir, d)
    (d / "FROZEN.json").write_text(json.dumps({"dataset_hash": "deadbeef"}))
    with pytest.raises(SystemExit):
        harness.check_frozen(d, allow_unfrozen=True)
    (d / "FROZEN.json").write_text(json.dumps({"dataset_hash": harness.dataset_hash(d)}))
    assert harness.check_frozen(d, False) == harness.dataset_hash(d)


def test_label_sheet_and_judge_agreement(tmp_path, fixdir):
    import csv
    from claimcheck.eval import harness, score_claims, make_label_sheet, judge_agreement, fit_verifier_eval
    out = tmp_path / "results"
    harness.main(["--configs", "L3,L4", "--split", "dev", "--owner", "t", "--llm", "mock", "--data-dir", str(fixdir),
                  "--out", str(out), "--allow-unfrozen", "--retriever-override", "bm25"])
    score_claims.main(["--results", str(out), "--split", "dev", "--llm", "mock", "--data-dir", str(fixdir)])
    sheet = tmp_path / "labels.csv"
    make_label_sheet.main(["--results", str(out), "--split", "dev", "--data-dir", str(fixdir), "--n", "6", "--out", str(sheet)])
    rows = list(csv.DictReader(open(sheet)))
    assert rows and "human_label" in rows[0] and "judge" not in " ".join(rows[0].keys()).lower()
    for r in rows:
        r["human_label"] = "supported"
    with open(sheet, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    judge_agreement.main(["--labels", str(sheet), "--llm", "mock", "--data-dir", str(fixdir)])
    (tmp_path / "fit_claim_eval.jsonl").write_text(json.dumps(
        {"item_id": "m1", "claim": "This item runs small.", "gold": "support",
         "reviews": [{"review_id": "m1-0", "text": "Runs small, too tight."}, {"review_id": "m1-1", "text": "runs small"}]}) + "\n")
    fit_verifier_eval.main(["--data-dir", str(tmp_path), "--llm", "mock"])


def test_retrieval_sheet_roundtrip(tmp_path):
    import csv
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import make_fake_raw
    from claimcheck.eval import retrieval_sheet, retrieval_eval
    from claimcheck.data_io import read_jsonl
    import subprocess
    raw = make_fake_raw.build(tmp_path / "raw")
    proc = tmp_path / "proc"
    root = Path(__file__).resolve().parent.parent
    subprocess.run([sys.executable, str(root / "data_scripts" / "02_build_catalog.py"), "--meta", str(raw / "meta_Amazon_Fashion.jsonl.gz"),
                    "--reviews", str(raw / "Amazon_Fashion.jsonl.gz"), "--out", str(proc), "--max-listings", "60", "--min-reviews", "8"],
                   check=True, capture_output=True, env={"PYTHONPATH": str(root / "src"), "PATH": "/usr/bin:/bin"})
    sheet = tmp_path / "rs.csv"
    retrieval_sheet.main(["make", "--data-dir", str(proc), "--n-listings", "4", "--out", str(sheet)])
    rows = list(csv.DictReader(open(sheet)))
    assert rows
    for i, r in enumerate(rows):
        r["relevant"] = "1" if i % 2 == 0 else ""
    with open(sheet, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    out = proc / "retrieval_labels.jsonl"
    retrieval_sheet.collect(type("A", (), {"sheet": str(sheet), "out": str(out)}))
    assert read_jsonl(out)
    from claimcheck.data_io import load_catalog
    res = retrieval_eval.evaluate("bm25", load_catalog(proc), read_jsonl(out), 5)
    assert res["n"] > 0 and 0 <= res["MRR"] <= 1


def test_shards_by_two_owners_merge_to_one_complete_config(tmp_path, fixdir):
    """A config can be split across people/accounts (or finished by someone else) and still aggregate as one run."""
    from claimcheck.eval import harness, aggregate
    out = tmp_path / "results"
    base = ["--configs", "L4", "--split", "dev", "--llm", "mock", "--data-dir", str(fixdir), "--out", str(out),
            "--allow-unfrozen", "--retriever-override", "bm25"]
    harness.main(base + ["--owner", "a", "--shard", "0/2"])
    harness.main(base + ["--owner", "b", "--shard", "1/2"])
    qa = {r["query_id"] for r in read_jsonl(out / "dev" / "L4" / "a.jsonl")}
    qb = {r["query_id"] for r in read_jsonl(out / "dev" / "L4" / "b.jsonl")}
    assert qa and qb and not (qa & qb) and len(qa | qb) == 6
    runs = aggregate.load_runs(out, "dev", include_unfrozen=True)
    assert len(runs["L4"]) == 6
    with pytest.raises(SystemExit):
        harness.main(base + ["--owner", "c", "--shard", "3/2"])
